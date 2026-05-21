"""
wiki_engine.py — LLM Wiki System (Karpathy-style compiled knowledge base).

Auto-compiles structured Markdown wiki pages from ingested documents.
Supports semantic search over the compiled wiki via a separate ChromaDB collection.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from config import (
    WIKI_DIR, WIKI_MIN_CHUNKS_FOR_CONCEPT, WIKI_MAX_CONCEPTS_PER_DOC,
    CHROMA_WIKI_COLLECTION, get_model,
)
from document_processor import get_or_create_collection, semantic_search
from utils import logger, estimate_tokens

# ---------------------------------------------------------------------------
# WikiPage
# ---------------------------------------------------------------------------

class WikiPage:
    def __init__(self, title, content, source_files, page_type="concept",
                 backlinks=None, created_at=None, tags=None):
        self.title = title
        self.content = content
        self.source_files = source_files
        self.page_type = page_type
        self.backlinks = backlinks or []
        self.tags = tags or []
        self.created_at = created_at or datetime.utcnow().isoformat()
        self.slug = _slugify(title)

    def to_markdown(self) -> str:
        tag_str = "  ".join(f"`{t}`" for t in self.tags) if self.tags else ""
        backlink_str = ", ".join(f"[[{b}]]" for b in self.backlinks) if self.backlinks else ""
        meta = (
            f"| Field | Value |\n|-------|-------|\n"
            f"| Type | {self.page_type} |\n"
            f"| Sources | {', '.join(self.source_files)} |\n"
            f"| Created | {self.created_at[:10]} |\n"
        )
        if self.tags:
            meta += f"| Tags | {tag_str} |\n"
        if self.backlinks:
            meta += f"| See also | {backlink_str} |\n"
        return f"# {self.title}\n\n{meta}\n---\n\n{self.content}\n"

    def to_dict(self) -> dict:
        return {
            "title": self.title, "content": self.content,
            "source_files": self.source_files, "page_type": self.page_type,
            "backlinks": self.backlinks, "tags": self.tags,
            "created_at": self.created_at, "slug": self.slug,
        }


def _slugify(text: str) -> str:
    return re.sub(r"[^\w\-]", "_", text.lower().strip())[:64]


# ---------------------------------------------------------------------------
# LLM concept extraction
# ---------------------------------------------------------------------------

EXTRACTION_PROMPT = """You are a knowledge compiler. Analyze these document chunks and extract structured knowledge.

Return ONLY valid JSON (no prose before or after):
{{
  "concepts": [
    {{
      "title": "Short concept title (3-6 words)",
      "summary": "Comprehensive explanation (100-250 words). Include key facts, definitions, relationships.",
      "tags": ["tag1", "tag2"],
      "related": ["Other Concept Title"]
    }}
  ],
  "document_summary": "One clear paragraph summarizing the entire document.",
  "key_entities": ["Entity1", "Entity2"]
}}

Extract 3-{max_concepts} of the most important, reusable concepts.
Focus on domain knowledge that would be useful for future queries.

Document chunks:
{chunks}
"""


def extract_concepts(chunks: list[str], model_id: str, source_file: str,
                     max_concepts: int = WIKI_MAX_CONCEPTS_PER_DOC) -> dict:
    sample = "\n\n---\n\n".join(chunks[:10])
    if len(sample) > 14000:
        sample = sample[:14000]

    model_cfg = get_model(model_id)
    if model_cfg is None:
        return _fallback_extraction(chunks, source_file)

    try:
        from rag_core import build_llm
        from langchain_core.messages import HumanMessage
        llm = build_llm(model_cfg, streaming=False)
        prompt = EXTRACTION_PROMPT.format(chunks=sample, max_concepts=max_concepts)
        response = llm.invoke([HumanMessage(content=prompt)])
        text = response.content if hasattr(response, "content") else str(response)

        # Extract JSON from response
        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            if "concepts" in parsed:
                return parsed
    except Exception as e:
        logger.warning("LLM concept extraction failed: %s", e)

    return _fallback_extraction(chunks, source_file)


def _fallback_extraction(chunks: list[str], source_file: str) -> dict:
    """Extract capitalized phrases as concepts when LLM is unavailable."""
    text = " ".join(chunks[:5])
    matches = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", text)
    freq: dict[str, int] = {}
    for m in matches:
        freq[m] = freq.get(m, 0) + 1
    top = sorted(freq.items(), key=lambda x: -x[1])[:6]
    concepts = [
        {"title": t, "summary": f"Key term from {source_file}. Frequency: {c}.", "tags": [], "related": []}
        for t, c in top if c >= 1
    ]
    if not concepts:
        concepts = [{"title": f"Overview: {source_file[:30]}", "summary": chunks[0][:300] if chunks else "N/A",
                     "tags": [], "related": []}]
    return {
        "concepts": concepts,
        "document_summary": chunks[0][:500] if chunks else "",
        "key_entities": [t for t, _ in top[:5]],
    }


# ---------------------------------------------------------------------------
# Wiki compilation
# ---------------------------------------------------------------------------

def compile_wiki_for_document(
    doc_chunks: list[dict],
    source_file: str,
    model_id: str,
    progress_callback=None,
    wiki_dir: Path | None = None,
    collection_name: str | None = None,
) -> list[WikiPage]:
    _wiki_dir = wiki_dir or WIKI_DIR
    _collection_name = collection_name or CHROMA_WIKI_COLLECTION
    _wiki_dir.mkdir(parents=True, exist_ok=True)

    if not doc_chunks:
        return []

    chunk_texts = [c["text"] for c in doc_chunks]

    if len(chunk_texts) < WIKI_MIN_CHUNKS_FOR_CONCEPT:
        return _make_summary_page_only(chunk_texts, source_file,
                                        wiki_dir=_wiki_dir, collection_name=_collection_name)

    _prog(progress_callback, 0.1, "Extracting concepts with LLM…")
    extracted = extract_concepts(chunk_texts, model_id, source_file)

    concepts_data = extracted.get("concepts", [])
    doc_summary = extracted.get("document_summary", "")
    all_titles = [c["title"] for c in concepts_data]

    _prog(progress_callback, 0.5, f"Building {len(concepts_data)} wiki pages…")
    pages: list[WikiPage] = []

    for concept in concepts_data:
        related = [r for r in concept.get("related", []) if r in all_titles and r != concept["title"]]
        page = WikiPage(
            title=concept["title"],
            content=concept["summary"],
            source_files=[source_file],
            page_type="concept",
            backlinks=related,
            tags=concept.get("tags", []),
        )
        pages.append(page)

    if doc_summary:
        summary_page = WikiPage(
            title=f"Summary: {Path(source_file).stem}",
            content=doc_summary,
            source_files=[source_file],
            page_type="summary",
            backlinks=all_titles[:5],
        )
        pages.append(summary_page)

    _prog(progress_callback, 0.8, "Saving wiki pages to disk…")
    _save_pages(pages, wiki_dir=_wiki_dir)
    _prog(progress_callback, 0.95, "Storing in wiki vector database…")
    _store_in_chroma(pages, collection_name=_collection_name)
    _rebuild_index(wiki_dir=_wiki_dir)
    _prog(progress_callback, 1.0, "Wiki compiled ✓")
    return pages


def _make_summary_page_only(chunks: list[str], source_file: str,
                             wiki_dir: Path | None = None,
                             collection_name: str | None = None) -> list[WikiPage]:
    _wiki_dir = wiki_dir or WIKI_DIR
    _collection_name = collection_name or CHROMA_WIKI_COLLECTION
    content = " ".join(chunks)[:800]
    page = WikiPage(title=f"Summary: {Path(source_file).stem}", content=content,
                    source_files=[source_file], page_type="summary")
    _save_pages([page], wiki_dir=_wiki_dir)
    _store_in_chroma([page], collection_name=_collection_name)
    return [page]


def _save_pages(pages: list[WikiPage], wiki_dir: Path | None = None):
    _wiki_dir = wiki_dir or WIKI_DIR
    _wiki_dir.mkdir(parents=True, exist_ok=True)
    for page in pages:
        (_wiki_dir / f"{page.slug}.md").write_text(page.to_markdown(), encoding="utf-8")


def _store_in_chroma(pages: list[WikiPage], collection_name: str | None = None):
    _collection_name = collection_name or CHROMA_WIKI_COLLECTION
    collection = get_or_create_collection(_collection_name)
    if collection is None:
        return
    collection.upsert(
        documents=[p.content for p in pages],
        metadatas=[p.to_dict() for p in pages],
        ids=[p.slug for p in pages],
    )


def _rebuild_index(wiki_dir: Path | None = None):
    _wiki_dir = wiki_dir or WIKI_DIR
    md_files = sorted(_wiki_dir.glob("*.md"))
    lines = [
        "# Knowledge Wiki Index\n\n",
        f"*Last updated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC*\n\n",
        "| Page | Type | Sources |\n|------|------|--------|\n",
    ]
    for f in md_files:
        if f.name == "index.md":
            continue
        title = f.stem.replace("_", " ").title()
        lines.append(f"| [{title}]({f.name}) | — | — |\n")
    (_wiki_dir / "index.md").write_text("".join(lines), encoding="utf-8")


def _prog(callback, frac, msg):
    if callback:
        callback(frac, msg)


# ---------------------------------------------------------------------------
# Wiki search & management
# ---------------------------------------------------------------------------

def search_wiki(query: str, n_results: int = 5,
                collection_name: str | None = None) -> list[dict]:
    _collection_name = collection_name or CHROMA_WIKI_COLLECTION
    collection = get_or_create_collection(_collection_name)
    if collection is None or collection.count() == 0:
        return []
    try:
        r = collection.query(
            query_texts=[query],
            n_results=min(n_results, collection.count()),
            include=["documents", "metadatas", "distances"],
        )
        pages = []
        for doc, meta, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
            pages.append({
                "text": doc,
                "metadata": {**(meta or {}), "score": round(max(0, 1 - dist), 3)},
                "score": round(max(0, 1 - dist), 3),
            })
        return sorted(pages, key=lambda x: x["score"], reverse=True)
    except Exception as e:
        logger.warning("search_wiki failed: %s", e)
        return []


def list_wiki_pages(wiki_dir: Path | None = None) -> list[dict]:
    _wiki_dir = wiki_dir or WIKI_DIR
    if not _wiki_dir.exists():
        return []
    md_files = sorted(_wiki_dir.glob("*.md"), reverse=True)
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


def read_wiki_page(slug: str, wiki_dir: Path | None = None) -> str | None:
    _wiki_dir = wiki_dir or WIKI_DIR
    path = _wiki_dir / f"{slug}.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def delete_wiki_pages_for_source(source_file: str,
                                  wiki_dir: Path | None = None,
                                  collection_name: str | None = None) -> int:
    _wiki_dir = wiki_dir or WIKI_DIR
    _collection_name = collection_name or CHROMA_WIKI_COLLECTION
    collection = get_or_create_collection(_collection_name)
    deleted = 0
    if collection:
        try:
            r = collection.get(include=["metadatas"])
            ids_to_delete = [
                rid for rid, meta in zip(r.get("ids", []), r.get("metadatas", []) or [])
                if source_file in (meta or {}).get("source_files", [])
            ]
            if ids_to_delete:
                collection.delete(ids=ids_to_delete)
                deleted = len(ids_to_delete)
        except Exception as e:
            logger.warning("delete_wiki_pages_for_source failed: %s", e)
    if _wiki_dir.exists():
        for path in _wiki_dir.glob("*.md"):
            try:
                content = path.read_text(encoding="utf-8")
                if source_file in content:
                    path.unlink()
            except Exception:
                pass
    return deleted


def wiki_stats(wiki_dir: Path | None = None, collection_name: str | None = None) -> dict:
    _wiki_dir = wiki_dir or WIKI_DIR
    _collection_name = collection_name or CHROMA_WIKI_COLLECTION
    collection = get_or_create_collection(_collection_name)
    page_count = len([f for f in _wiki_dir.glob("*.md") if f.name != "index.md"]) if _wiki_dir.exists() else 0
    vector_count = collection.count() if collection else 0
    return {"page_count": page_count, "vector_count": vector_count}
