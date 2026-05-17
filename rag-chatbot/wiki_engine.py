"""
wiki_engine.py — LLM Wiki System (Karpathy-style compiled knowledge base).

During document ingestion, the wiki engine:
  1. Extracts key concepts, entities, and summaries from chunks.
  2. Creates structured Markdown pages per concept.
  3. Builds an index.md with backlinks between pages.
  4. Stores wiki pages in a separate ChromaDB collection for hybrid search.

This enables "Wiki Mode": users can query compiled, structured knowledge
rather than raw document chunks.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from config import (
    WIKI_DIR,
    WIKI_MIN_CHUNKS_FOR_CONCEPT,
    WIKI_MAX_CONCEPTS_PER_DOC,
    CHROMA_WIKI_COLLECTION,
    get_model,
)
from document_processor import get_or_create_collection, _build_embedding_fn, DEFAULT_EMBEDDING
from utils import logger, estimate_tokens

# ---------------------------------------------------------------------------
# Wiki page dataclass
# ---------------------------------------------------------------------------

class WikiPage:
    def __init__(
        self,
        title: str,
        content: str,
        source_files: list[str],
        page_type: str = "concept",  # concept | entity | summary | index
        backlinks: list[str] | None = None,
        created_at: str | None = None,
    ):
        self.title = title
        self.content = content
        self.source_files = source_files
        self.page_type = page_type
        self.backlinks = backlinks or []
        self.created_at = created_at or datetime.utcnow().isoformat()
        self.slug = _slugify(title)

    def to_markdown(self) -> str:
        header = f"# {self.title}\n\n"
        meta_block = (
            f"**Type:** {self.page_type}  \n"
            f"**Sources:** {', '.join(self.source_files)}  \n"
            f"**Created:** {self.created_at[:10]}  \n\n"
        )
        backlinks_block = ""
        if self.backlinks:
            bl = ", ".join(f"[[{b}]]" for b in self.backlinks)
            backlinks_block = f"**See also:** {bl}\n\n---\n\n"
        return header + meta_block + backlinks_block + self.content

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "content": self.content,
            "source_files": self.source_files,
            "page_type": self.page_type,
            "backlinks": self.backlinks,
            "created_at": self.created_at,
            "slug": self.slug,
        }


def _slugify(text: str) -> str:
    return re.sub(r"[^\w\-]", "_", text.lower().strip())[:64]


# ---------------------------------------------------------------------------
# Concept extraction via LLM
# ---------------------------------------------------------------------------

CONCEPT_EXTRACTION_PROMPT = """You are a knowledge compiler. Given document chunks, extract the most important concepts, entities, and topics.

For each concept, provide:
- A short title (2-5 words)
- A comprehensive summary (100-200 words)
- Related concepts (for backlinks)

Return valid JSON with this structure:
{
  "concepts": [
    {
      "title": "Concept Name",
      "summary": "Detailed explanation...",
      "related": ["Other Concept", "Another Topic"]
    }
  ],
  "document_summary": "One-paragraph summary of the entire document."
}

Extract at most {max_concepts} concepts. Focus on the most significant and reusable knowledge.

Document chunks:
{chunks}
"""


def extract_concepts_with_llm(
    chunks: list[str],
    model_id: str,
    source_file: str,
    max_concepts: int = WIKI_MAX_CONCEPTS_PER_DOC,
) -> dict:
    """
    Call the LLM to extract structured concepts from document chunks.
    Returns a dict with 'concepts' list and 'document_summary'.
    Falls back to simple extraction if LLM fails.
    """
    # Sample chunks to fit in context window
    sample_text = "\n\n---\n\n".join(chunks[:8])
    if estimate_tokens(sample_text) > 3000:
        sample_text = sample_text[:12000]  # hard truncate

    prompt = CONCEPT_EXTRACTION_PROMPT.format(
        chunks=sample_text,
        max_concepts=max_concepts,
    )

    model_cfg = get_model(model_id)
    if model_cfg is None:
        return _fallback_extraction(chunks, source_file)

    try:
        from rag_core import build_llm
        from langchain_core.messages import HumanMessage
        llm = build_llm(model_cfg, streaming=False)
        response = llm.invoke([HumanMessage(content=prompt)])
        text = response.content if hasattr(response, "content") else str(response)

        # Parse JSON from response (LLMs sometimes add prose around it)
        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return _fallback_extraction(chunks, source_file)

    except Exception as e:
        logger.warning("LLM concept extraction failed: %s", e)
        return _fallback_extraction(chunks, source_file)


def _fallback_extraction(chunks: list[str], source_file: str) -> dict:
    """Simple keyword-based fallback when LLM is unavailable."""
    import re
    # Very naive: treat first chunk as summary, extract capitalized phrases as concepts
    summary = chunks[0][:500] if chunks else "No content available."
    # Find capitalized multi-word phrases as potential concept titles
    concept_matches = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", " ".join(chunks[:3]))
    unique_concepts = list(dict.fromkeys(concept_matches))[:5]
    concepts = [
        {
            "title": c,
            "summary": f"Term mentioned in {source_file}. See source document for details.",
            "related": [],
        }
        for c in unique_concepts
    ]
    if not concepts:
        concepts = [{"title": f"Summary of {source_file}", "summary": summary, "related": []}]
    return {"concepts": concepts, "document_summary": summary}


# ---------------------------------------------------------------------------
# Wiki compilation
# ---------------------------------------------------------------------------

def compile_wiki_for_document(
    doc_chunks: list[dict],
    source_file: str,
    model_id: str,
    progress_callback=None,
) -> list[WikiPage]:
    """
    Full wiki compilation pipeline for one document.
    Returns list of WikiPage objects.
    """
    if len(doc_chunks) < WIKI_MIN_CHUNKS_FOR_CONCEPT:
        return _quick_summary_page(doc_chunks, source_file)

    _prog(progress_callback, 0.1, "Extracting concepts via LLM...")
    chunk_texts = [c["text"] for c in doc_chunks]
    extracted = extract_concepts_with_llm(chunk_texts, model_id, source_file)

    concepts_data = extracted.get("concepts", [])
    doc_summary = extracted.get("document_summary", "")

    pages: list[WikiPage] = []
    all_concept_titles = [c["title"] for c in concepts_data]

    _prog(progress_callback, 0.4, f"Building {len(concepts_data)} wiki pages...")
    for i, concept in enumerate(concepts_data):
        related = [r for r in concept.get("related", []) if r in all_concept_titles and r != concept["title"]]
        page = WikiPage(
            title=concept["title"],
            content=concept["summary"],
            source_files=[source_file],
            page_type="concept",
            backlinks=related,
        )
        pages.append(page)

    # Document summary page
    if doc_summary:
        summary_page = WikiPage(
            title=f"Summary: {source_file}",
            content=doc_summary,
            source_files=[source_file],
            page_type="summary",
            backlinks=all_concept_titles[:5],
        )
        pages.append(summary_page)

    _prog(progress_callback, 0.7, "Saving wiki pages...")
    _save_pages(pages)
    _prog(progress_callback, 0.9, "Storing in wiki vector database...")
    _store_pages_in_chroma(pages)
    _rebuild_index()

    return pages


def _quick_summary_page(chunks: list[dict], source_file: str) -> list[WikiPage]:
    """For very short docs, just make a summary page."""
    text = " ".join(c["text"] for c in chunks)[:1000]
    page = WikiPage(
        title=f"Summary: {source_file}",
        content=text,
        source_files=[source_file],
        page_type="summary",
    )
    _save_pages([page])
    _store_pages_in_chroma([page])
    return [page]


def _save_pages(pages: list[WikiPage]) -> None:
    for page in pages:
        path = WIKI_DIR / f"{page.slug}.md"
        path.write_text(page.to_markdown(), encoding="utf-8")


def _store_pages_in_chroma(pages: list[WikiPage]) -> None:
    collection = get_or_create_collection(CHROMA_WIKI_COLLECTION)
    if collection is None:
        return
    embed_fn = _build_embedding_fn(DEFAULT_EMBEDDING)
    texts = [p.content for p in pages]
    embeddings = embed_fn(texts)
    collection.upsert(
        documents=texts,
        embeddings=embeddings,
        metadatas=[p.to_dict() for p in pages],
        ids=[p.slug for p in pages],
    )


def _rebuild_index() -> None:
    """Regenerate index.md from all wiki pages in the directory."""
    md_files = sorted(WIKI_DIR.glob("*.md"))
    if not md_files:
        return

    lines = ["# Knowledge Wiki Index\n\n", f"*Last updated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC*\n\n"]
    lines.append("## Pages\n\n")
    for f in md_files:
        if f.name == "index.md":
            continue
        title = f.stem.replace("_", " ").title()
        lines.append(f"- [{title}]({f.name})\n")

    (WIKI_DIR / "index.md").write_text("".join(lines), encoding="utf-8")


def _prog(callback, frac: float, msg: str):
    if callback:
        callback(frac, msg)


# ---------------------------------------------------------------------------
# Wiki search
# ---------------------------------------------------------------------------

def search_wiki(query: str, n_results: int = 5) -> list[dict]:
    """Semantic search over wiki pages."""
    collection = get_or_create_collection(CHROMA_WIKI_COLLECTION)
    if collection is None or collection.count() == 0:
        return []

    embed_fn = _build_embedding_fn(DEFAULT_EMBEDDING)
    query_vec = embed_fn([query])[0]

    try:
        results = collection.query(
            query_embeddings=[query_vec],
            n_results=min(n_results, collection.count()),
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        logger.warning("Wiki search failed: %s", e)
        return []

    pages = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        pages.append({
            "text": doc,
            "metadata": {**(meta or {}), "score": round(max(0, 1 - dist), 3)},
            "score": round(max(0, 1 - dist), 3),
        })

    return sorted(pages, key=lambda x: x["score"], reverse=True)


# ---------------------------------------------------------------------------
# Wiki listing
# ---------------------------------------------------------------------------

def list_wiki_pages() -> list[dict]:
    md_files = sorted(WIKI_DIR.glob("*.md"))
    pages = []
    for f in md_files:
        if f.name == "index.md":
            continue
        pages.append({
            "slug": f.stem,
            "filename": f.name,
            "title": f.stem.replace("_", " ").title(),
            "size_bytes": f.stat().st_size,
            "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
        })
    return pages


def read_wiki_page(slug: str) -> str | None:
    path = WIKI_DIR / f"{slug}.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return None


def wiki_stats() -> dict:
    collection = get_or_create_collection(CHROMA_WIKI_COLLECTION)
    page_count = len(list(WIKI_DIR.glob("*.md")))
    vector_count = collection.count() if collection else 0
    return {
        "page_count": page_count,
        "vector_count": vector_count,
        "wiki_dir": str(WIKI_DIR),
    }
