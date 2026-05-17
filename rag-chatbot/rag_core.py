"""
rag_core.py — Core RAG pipeline: retrieval, reranking, and LLM generation.

Supports:
  - Local Ollama models (phi4, llama3.2, gemma2, qwen3, …)
  - Cloud: OpenAI, Anthropic, Google Gemini, Groq
  - Hybrid search (semantic + keyword)
  - Source citations with confidence scores
  - Streaming responses
"""

from __future__ import annotations

import logging
import time
from typing import Generator, Iterator

from config import (
    CHROMA_COLLECTION_NAME,
    OLLAMA_BASE_URL,
    ModelConfig,
    get_api_key,
    get_model,
)
from document_processor import get_or_create_collection, _build_embedding_fn, DEFAULT_EMBEDDING
from utils import estimate_tokens, format_sources, logger

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------
RAG_SYSTEM_PROMPT = """You are a helpful, precise, and knowledgeable AI assistant integrated into a RAG (Retrieval-Augmented Generation) system.

When answering:
1. Base your answer primarily on the provided context documents.
2. If the context is insufficient, say so clearly and offer what you do know.
3. Always cite sources when referencing specific information.
4. Be concise but thorough. Use markdown formatting for clarity.
5. If asked for a summary or analysis, structure your response with headers.

Today's date: {date}
"""

CHAT_SYSTEM_PROMPT = """You are a helpful, knowledgeable AI assistant. 
Answer clearly and concisely. Use markdown for code blocks, lists, and formatting.
Today's date: {date}
"""

# ---------------------------------------------------------------------------
# LLM builder
# ---------------------------------------------------------------------------

def build_llm(model_cfg: ModelConfig, streaming: bool = True):
    """Instantiate the right LangChain LLM based on provider."""
    provider = model_cfg.provider
    model_id = model_cfg.id

    if provider == "ollama":
        try:
            from langchain_ollama import ChatOllama
            return ChatOllama(
                model=model_id,
                base_url=OLLAMA_BASE_URL,
                temperature=0.1,
                streaming=streaming,
            )
        except Exception as e:
            raise RuntimeError(f"Ollama unavailable ({OLLAMA_BASE_URL}): {e}") from e

    if provider == "openai":
        key = get_api_key("openai")
        if not key:
            raise RuntimeError("OpenAI API key not set. Go to Settings to add it.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=model_id,
            api_key=key,
            temperature=0.1,
            streaming=streaming,
        )

    if provider == "anthropic":
        key = get_api_key("anthropic")
        if not key:
            raise RuntimeError("Anthropic API key not set. Go to Settings to add it.")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model_id,
            api_key=key,
            temperature=0.1,
            streaming=streaming,
        )

    if provider == "google":
        key = get_api_key("google")
        if not key:
            raise RuntimeError("Google API key not set. Go to Settings to add it.")
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=model_id,
            google_api_key=key,
            temperature=0.1,
            streaming=streaming,
        )

    if provider == "groq":
        key = get_api_key("groq")
        if not key:
            raise RuntimeError("Groq API key not set. Go to Settings to add it.")
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=model_id,
            api_key=key,
            temperature=0.1,
            streaming=streaming,
        )

    raise ValueError(f"Unknown provider: {provider}")


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def retrieve_documents(
    query: str,
    n_results: int = 5,
    collection_name: str = CHROMA_COLLECTION_NAME,
    embedding_cfg=None,
    where_filter: dict | None = None,
) -> list[dict]:
    """
    Semantic search over ChromaDB.
    Returns list of {text, metadata, score} dicts sorted by relevance.
    """
    collection = get_or_create_collection(collection_name)
    if collection is None:
        return []

    if collection.count() == 0:
        return []

    embed_fn = _build_embedding_fn(embedding_cfg or DEFAULT_EMBEDDING)
    query_vec = embed_fn([query])[0]

    kwargs: dict = {
        "query_embeddings": [query_vec],
        "n_results": min(n_results, collection.count()),
        "include": ["documents", "metadatas", "distances"],
    }
    if where_filter:
        kwargs["where"] = where_filter

    try:
        results = collection.query(**kwargs)
    except Exception as e:
        logger.warning("ChromaDB query failed: %s", e)
        return []

    docs = []
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for text, meta, dist in zip(documents, metadatas, distances):
        # Cosine distance → similarity score (0–1)
        score = max(0.0, 1.0 - dist)
        docs.append({
            "text": text,
            "metadata": {**(meta or {}), "score": round(score, 3)},
            "score": round(score, 3),
        })

    return sorted(docs, key=lambda x: x["score"], reverse=True)


def hybrid_retrieve(
    query: str,
    n_results: int = 5,
    collection_name: str = CHROMA_COLLECTION_NAME,
    embedding_cfg=None,
) -> list[dict]:
    """
    Hybrid: semantic search + simple keyword boost.
    Returns reranked list.
    """
    semantic_docs = retrieve_documents(
        query, n_results=n_results * 2, collection_name=collection_name,
        embedding_cfg=embedding_cfg
    )
    if not semantic_docs:
        return []

    query_terms = set(query.lower().split())

    def keyword_boost(doc: dict) -> float:
        text_lower = doc["text"].lower()
        matches = sum(1 for term in query_terms if term in text_lower)
        return matches / max(len(query_terms), 1)

    for doc in semantic_docs:
        kw_score = keyword_boost(doc)
        doc["combined_score"] = 0.7 * doc["score"] + 0.3 * kw_score

    reranked = sorted(semantic_docs, key=lambda x: x["combined_score"], reverse=True)
    return reranked[:n_results]


# ---------------------------------------------------------------------------
# Context builder
# ---------------------------------------------------------------------------

def build_context(docs: list[dict], max_tokens: int = 3000) -> str:
    """Assemble retrieved chunks into a context block, respecting token budget."""
    parts = []
    used_tokens = 0
    for i, doc in enumerate(docs, 1):
        chunk_text = doc["text"]
        meta = doc.get("metadata", {})
        source = meta.get("source", "unknown")
        page = meta.get("page", "")
        page_str = f" (page {page})" if page else ""
        header = f"[Source {i}: {source}{page_str}]"
        block = f"{header}\n{chunk_text}\n"
        tokens = estimate_tokens(block)
        if used_tokens + tokens > max_tokens:
            break
        parts.append(block)
        used_tokens += tokens
    return "\n---\n".join(parts)


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

def build_rag_messages(query: str, context: str) -> list[dict]:
    from datetime import date
    system = RAG_SYSTEM_PROMPT.format(date=date.today().isoformat())
    user_msg = f"""Context documents:
{context}

---

Question: {query}

Please answer based on the context above. If the context doesn't contain enough information, say so."""
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_msg},
    ]


def build_chat_messages(query: str, history: list[dict]) -> list[dict]:
    from datetime import date
    system = CHAT_SYSTEM_PROMPT.format(date=date.today().isoformat())
    messages = [{"role": "system", "content": system}]
    for msg in history[-10:]:  # last 10 turns
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": query})
    return messages


# ---------------------------------------------------------------------------
# Main RAG runner
# ---------------------------------------------------------------------------

class RAGResponse:
    def __init__(
        self,
        answer: str,
        sources: list[dict],
        model_id: str,
        latency_ms: float,
        tokens_estimated: int,
    ):
        self.answer = answer
        self.sources = sources
        self.model_id = model_id
        self.latency_ms = latency_ms
        self.tokens_estimated = tokens_estimated
        self.sources_text = format_sources(
            [type("Doc", (), {"metadata": d["metadata"], "page_content": d["text"]})() for d in sources]
        )


def run_rag(
    query: str,
    model_id: str,
    history: list[dict] | None = None,
    mode: str = "rag",
    n_results: int = 5,
    embedding_cfg=None,
) -> Generator[str, None, RAGResponse]:
    """
    Generator that yields streaming tokens, then returns a RAGResponse.

    Usage:
        gen = run_rag(query, model_id)
        for token in gen:
            display(token)
        response = gen.value  # final RAGResponse (after StopIteration)
    """
    t0 = time.perf_counter()
    model_cfg = get_model(model_id)
    if model_cfg is None:
        raise ValueError(f"Unknown model: {model_id}")

    # Retrieve
    sources: list[dict] = []
    if mode == "rag":
        sources = hybrid_retrieve(query, n_results=n_results, embedding_cfg=embedding_cfg)
        context = build_context(sources) if sources else "No relevant documents found in the knowledge base."
        messages = build_rag_messages(query, context)
    else:
        messages = build_chat_messages(query, history or [])

    # Build LLM
    llm = build_llm(model_cfg, streaming=True)

    # Stream
    from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

    lc_messages = []
    for m in messages:
        if m["role"] == "system":
            lc_messages.append(SystemMessage(content=m["content"]))
        elif m["role"] == "user":
            lc_messages.append(HumanMessage(content=m["content"]))
        elif m["role"] == "assistant":
            lc_messages.append(AIMessage(content=m["content"]))

    full_answer = ""
    for chunk in llm.stream(lc_messages):
        token = chunk.content if hasattr(chunk, "content") else str(chunk)
        full_answer += token
        yield token

    latency_ms = (time.perf_counter() - t0) * 1000
    tokens_est = estimate_tokens(full_answer)

    return RAGResponse(
        answer=full_answer,
        sources=sources,
        model_id=model_id,
        latency_ms=latency_ms,
        tokens_estimated=tokens_est,
    )


# ---------------------------------------------------------------------------
# Non-streaming wrapper (for batch use)
# ---------------------------------------------------------------------------

def run_rag_sync(query: str, model_id: str, **kwargs) -> RAGResponse:
    gen = run_rag(query, model_id, **kwargs)
    full_text = ""
    try:
        while True:
            full_text += next(gen)
    except StopIteration as e:
        return e.value
