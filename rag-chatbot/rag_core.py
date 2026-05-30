"""
rag_core.py — Core RAG pipeline: retrieval, context building, LLM generation.

Supports streaming from all 5 providers. Memory-augmented prompts.
"""

from __future__ import annotations

import time
from typing import Generator

from config import ModelConfig, OLLAMA_BASE_URL, get_api_key, get_model
from document_processor import hybrid_retrieve
from utils import estimate_tokens, format_sources, logger

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

RAG_SYSTEM = """You are a helpful, precise AI assistant with access to a knowledge base.

Rules:
1. Ground your answer in the provided context documents. Quote or cite when specific.
2. If the context is insufficient, say so clearly — do not hallucinate.
3. Use markdown formatting: headers, bullets, code blocks where appropriate.
4. Be concise but complete.
5. Always cite sources by their [Source N] label.

Today: {date}
"""

WIKI_SYSTEM = """You are a knowledgeable AI assistant answering from a curated knowledge wiki.

The wiki pages below were automatically compiled from user documents.
Answer based on this structured knowledge, noting which wiki pages you drew from.

Today: {date}
"""

CHAT_SYSTEM = """You are a helpful, knowledgeable AI assistant.
Answer clearly. Use markdown for code blocks, lists, headers.
Today: {date}
"""

# ---------------------------------------------------------------------------
# LLM builder
# ---------------------------------------------------------------------------

def build_llm(model_cfg: ModelConfig, streaming: bool = True):
    p = model_cfg.provider

    if p == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=model_cfg.id, base_url=OLLAMA_BASE_URL,
                          temperature=0.1, streaming=streaming)
    if p == "openai":
        key = get_api_key("openai")
        if not key:
            raise RuntimeError("OpenAI API key missing — add it in Settings.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_cfg.id, api_key=key, temperature=0.1, streaming=streaming)
    if p == "anthropic":
        key = get_api_key("anthropic")
        if not key:
            raise RuntimeError("Anthropic API key missing — add it in Settings.")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model_cfg.id, api_key=key, temperature=0.1, streaming=streaming)
    if p == "google":
        key = get_api_key("google")
        if not key:
            raise RuntimeError("Google API key missing — add it in Settings.")
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=model_cfg.id, google_api_key=key,
                                      temperature=0.1, streaming=streaming)
    if p == "xai":
        key = get_api_key("xai")
        if not key:
            raise RuntimeError("xAI (Grok) API key missing — add it in Settings.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_cfg.id, api_key=key,
                          base_url="https://api.x.ai/v1",
                          temperature=0.1, streaming=streaming)

    if p == "deepseek":
        key = get_api_key("deepseek")
        if not key:
            raise RuntimeError("DeepSeek API key missing — add it in Settings.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_cfg.id, api_key=key,
                          base_url="https://api.deepseek.com",
                          temperature=0.1, streaming=streaming)

    if p == "moonshot":
        key = get_api_key("moonshot")
        if not key:
            raise RuntimeError("Moonshot (Kimi) API key missing — add it in Settings.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_cfg.id, api_key=key,
                          base_url="https://api.moonshot.cn/v1",
                          temperature=0.1, streaming=streaming)

    if p == "qwen":
        key = get_api_key("qwen")
        if not key:
            raise RuntimeError("DashScope (Qwen) API key missing — add it in Settings.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_cfg.id, api_key=key,
                          base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                          temperature=0.1, streaming=streaming)

    if p == "openrouter":
        key = get_api_key("openrouter")
        if not key:
            raise RuntimeError("OpenRouter API key missing — add it in Settings.")
        model_id = model_cfg.id.replace("openrouter/", "")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_id, api_key=key,
                          base_url="https://openrouter.ai/api/v1",
                          temperature=0.1, streaming=streaming,
                          default_headers={
                              "HTTP-Referer": "https://rag-terminal.replit.app",
                              "X-Title": "RAG Terminal",
                          })

    if p == "huggingface":
        key = get_api_key("huggingface")
        if not key:
            raise RuntimeError("HuggingFace API key missing — add it in Settings.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_cfg.id, api_key=key,
                          base_url="https://api-inference.huggingface.co/v1",
                          temperature=0.1, streaming=streaming)

    raise ValueError(f"Unknown provider: {p}")


# ---------------------------------------------------------------------------
# Context builder
# ---------------------------------------------------------------------------

def build_context(docs: list[dict], max_chars: int = 12000) -> str:
    parts, used = [], 0
    for i, doc in enumerate(docs, 1):
        meta = doc.get("metadata", {})
        src = meta.get("source", "unknown")
        page = meta.get("page", "")
        score = meta.get("score", "")
        loc = f" p.{page}" if page else ""
        sc = f" [{score:.2f}]" if isinstance(score, float) else ""
        block = f"[Source {i}: {src}{loc}{sc}]\n{doc['text']}\n"
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n---\n".join(parts)


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

def _date() -> str:
    from datetime import date
    return date.today().isoformat()


def build_rag_messages(query: str, context: str, memory_ctx: str = "") -> list[dict]:
    mem_block = f"\n\n{memory_ctx}\n" if memory_ctx else ""
    user_content = (
        f"Context documents:\n{context}\n"
        f"{mem_block}"
        f"---\n\nQuestion: {query}\n\n"
        "Answer based on the context. Cite [Source N] references."
    )
    return [
        {"role": "system", "content": RAG_SYSTEM.format(date=_date())},
        {"role": "user", "content": user_content},
    ]


def build_chat_messages(query: str, history: list[dict]) -> list[dict]:
    msgs = [{"role": "system", "content": CHAT_SYSTEM.format(date=_date())}]
    for m in history[-12:]:
        msgs.append({"role": m["role"], "content": m["content"]})
    msgs.append({"role": "user", "content": query})
    return msgs


# ---------------------------------------------------------------------------
# Response object
# ---------------------------------------------------------------------------

class RAGResponse:
    def __init__(self, answer, sources, model_id, latency_ms, tokens_est):
        self.answer = answer
        self.sources = sources
        self.model_id = model_id
        self.latency_ms = latency_ms
        self.tokens_estimated = tokens_est
        self.sources_text = _format_sources(sources)


def _format_sources(docs: list[dict]) -> str:
    if not docs:
        return ""
    lines = ["**Sources:**"]
    seen: set = set()
    for i, doc in enumerate(docs, 1):
        meta = doc.get("metadata", {})
        src = meta.get("source", "Unknown")
        page = meta.get("page", "")
        score = meta.get("score", "")
        key = f"{src}:{page}"
        if key in seen:
            continue
        seen.add(key)
        pg = f" · p.{page}" if page else ""
        sc = f" · {score:.2f}" if isinstance(score, float) else ""
        lines.append(f"{i}. `{src}`{pg}{sc}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Streaming RAG runner (generator)
# ---------------------------------------------------------------------------

def run_rag(
    query: str,
    model_id: str,
    history: list[dict] | None = None,
    mode: str = "rag",
    n_results: int = 5,
    memory_context: str = "",
) -> Generator[str, None, RAGResponse]:
    """
    Generator — yields streaming tokens, returns RAGResponse on StopIteration.
    Usage:
        gen = run_rag(query, model_id)
        for token in gen:  display(token)
        resp = gen.value   # available after StopIteration
    """
    t0 = time.perf_counter()
    model_cfg = get_model(model_id)
    if model_cfg is None:
        raise ValueError(f"Unknown model: {model_id}")

    sources: list[dict] = []
    if mode == "rag":
        sources = hybrid_retrieve(query, n_results=n_results)
        context = build_context(sources) if sources else "No relevant documents found in the knowledge base. Please upload documents first."
        messages = build_rag_messages(query, context, memory_ctx=memory_context)
    else:
        messages = build_chat_messages(query, history or [])

    llm = build_llm(model_cfg, streaming=True)

    from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
    lc_msgs = []
    for m in messages:
        if m["role"] == "system":
            lc_msgs.append(SystemMessage(content=m["content"]))
        elif m["role"] == "user":
            lc_msgs.append(HumanMessage(content=m["content"]))
        elif m["role"] == "assistant":
            lc_msgs.append(AIMessage(content=m["content"]))

    full = ""
    for chunk in llm.stream(lc_msgs):
        token = chunk.content if hasattr(chunk, "content") else str(chunk)
        full += token
        yield token

    latency = (time.perf_counter() - t0) * 1000
    return RAGResponse(full, sources, model_id, latency, estimate_tokens(full))
