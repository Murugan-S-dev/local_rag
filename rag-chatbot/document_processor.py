"""
document_processor.py — Ingest, parse, chunk, and embed documents.

Supported: PDF, DOCX, PPTX, XLSX, TXT, MD, JPG/PNG (OCR with Tesseract)
Embeddings: ChromaDB DefaultEmbeddingFunction (ONNX MiniLM — offline, no API key)
            Falls back to scikit-learn TF-IDF if ONNX runtime unavailable.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from pathlib import Path

import streamlit as st

from config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHROMA_COLLECTION_NAME,
    CHROMA_DIR,
    MAX_FILE_SIZE_MB,
    SUPPORTED_EXTENSIONS,
    UPLOAD_DIR,
)
from utils import file_hash, human_size, logger

# ---------------------------------------------------------------------------
# Optional imports — fail gracefully
# ---------------------------------------------------------------------------
try:
    from langchain_community.document_loaders import (
        PyPDFLoader,
        Docx2txtLoader,
        TextLoader,
    )
    LANGCHAIN_LOADERS_OK = True
except ImportError:
    LANGCHAIN_LOADERS_OK = False

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    TEXT_SPLITTER_OK = True
except ImportError:
    try:
        from langchain.text_splitter import RecursiveCharacterTextSplitter  # type: ignore[no-redef]
        TEXT_SPLITTER_OK = True
    except ImportError:
        TEXT_SPLITTER_OK = False

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMADB_OK = True
except ImportError:
    CHROMADB_OK = False

try:
    from PIL import Image
    PIL_OK = True
except ImportError:
    PIL_OK = False

try:
    import pytesseract
    TESSERACT_OK = True
except ImportError:
    TESSERACT_OK = False

# ---------------------------------------------------------------------------
# Embedding function — prefer ChromaDB built-in (ONNX MiniLM), fallback TF-IDF
# ---------------------------------------------------------------------------

def _get_embedding_function():
    """
    Returns a ChromaDB EmbeddingFunction.
    Priority:
      1. chromadb.utils.embedding_functions.DefaultEmbeddingFunction (ONNX MiniLM — fast, local)
      2. scikit-learn TF-IDF wrapper
    """
    # 1. Try ChromaDB's built-in ONNX embedding
    try:
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        ef = DefaultEmbeddingFunction()
        # Quick smoke test
        ef(["test"])
        logger.info("Using ChromaDB DefaultEmbeddingFunction (ONNX MiniLM)")
        return ef
    except Exception as e:
        logger.warning("ChromaDB DefaultEmbeddingFunction unavailable: %s", e)

    # 2. scikit-learn TF-IDF wrapper implementing ChromaDB's EmbeddingFunction interface
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import normalize
        import numpy as np

        class TFIDFEmbeddingFunction:
            """
            ChromaDB-compatible embedding function using scikit-learn TF-IDF.
            Maintains a persistent corpus so query vectors stay in the same space
            as document vectors after indexing.
            """
            DIM = 384

            def __init__(self):
                self._vectorizer = TfidfVectorizer(
                    max_features=self.DIM, sublinear_tf=True, ngram_range=(1, 2),
                    min_df=1, analyzer="word",
                )
                self._corpus: list[str] = []
                self._fitted = False

            def _ensure_fitted(self, texts: list[str]):
                new_texts = [t for t in texts if t not in self._corpus]
                if new_texts or not self._fitted:
                    self._corpus.extend(new_texts)
                    self._vectorizer.fit(self._corpus)
                    self._fitted = True

            def __call__(self, texts: list[str]) -> list[list[float]]:
                if not texts:
                    return []
                self._ensure_fitted(texts)
                matrix = self._vectorizer.transform(texts).toarray()
                # Pad or trim to DIM
                if matrix.shape[1] < self.DIM:
                    pad = np.zeros((matrix.shape[0], self.DIM - matrix.shape[1]))
                    matrix = np.hstack([matrix, pad])
                else:
                    matrix = matrix[:, :self.DIM]
                return normalize(matrix, norm="l2").tolist()

        ef = TFIDFEmbeddingFunction()
        logger.info("Using TF-IDF embeddings (offline fallback)")
        return ef
    except Exception as e:
        logger.error("All embedding providers failed: %s", e)
        return None


# Module-level singleton embedding function
_EMBEDDING_FN = None

def get_embedding_fn():
    global _EMBEDDING_FN
    if _EMBEDDING_FN is None:
        _EMBEDDING_FN = _get_embedding_function()
    return _EMBEDDING_FN


# ---------------------------------------------------------------------------
# ChromaDB client
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def get_chroma_client():
    if not CHROMADB_OK:
        return None
    return chromadb.PersistentClient(
        path=str(CHROMA_DIR),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def get_or_create_collection(name: str = CHROMA_COLLECTION_NAME):
    client = get_chroma_client()
    if client is None:
        return None
    ef = get_embedding_fn()
    kwargs = {"name": name, "metadata": {"hnsw:space": "cosine"}}
    if ef is not None:
        kwargs["embedding_function"] = ef
    return client.get_or_create_collection(**kwargs)


# ---------------------------------------------------------------------------
# Text splitter
# ---------------------------------------------------------------------------

def make_splitter(chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    if not TEXT_SPLITTER_OK:
        raise RuntimeError("langchain text_splitter unavailable")
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""],
    )


# ---------------------------------------------------------------------------
# File loaders
# ---------------------------------------------------------------------------

def load_pdf(path: Path) -> list[dict]:
    if not LANGCHAIN_LOADERS_OK:
        raise RuntimeError("langchain-community not installed")
    loader = PyPDFLoader(str(path))
    pages = loader.load()
    return [{"text": p.page_content, "metadata": {**p.metadata, "source": path.name}} for p in pages]


def load_docx(path: Path) -> list[dict]:
    if not LANGCHAIN_LOADERS_OK:
        raise RuntimeError("langchain-community not installed")
    loader = Docx2txtLoader(str(path))
    docs = loader.load()
    return [{"text": d.page_content, "metadata": {"source": path.name}} for d in docs]


def load_txt(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return [{"text": text, "metadata": {"source": path.name}}]


def load_pptx(path: Path) -> list[dict]:
    try:
        from pptx import Presentation
        prs = Presentation(str(path))
        slides = []
        for i, slide in enumerate(prs.slides, 1):
            texts = [
                shape.text.strip()
                for shape in slide.shapes
                if hasattr(shape, "text") and shape.text.strip()
            ]
            if texts:
                slides.append({
                    "text": "\n".join(texts),
                    "metadata": {"source": path.name, "slide": i},
                })
        return slides
    except Exception as e:
        logger.warning("PPTX load failed: %s", e)
        return [{"text": f"[PPTX parse error: {e}]", "metadata": {"source": path.name}}]


def load_xlsx(path: Path) -> list[dict]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        sheets = []
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            rows = ["\t".join(str(v) for v in row if v is not None)
                    for row in ws.iter_rows(values_only=True)]
            rows = [r for r in rows if r.strip()]
            if rows:
                sheets.append({
                    "text": "\n".join(rows),
                    "metadata": {"source": path.name, "sheet": sheet},
                })
        return sheets
    except Exception as e:
        logger.warning("XLSX load failed: %s", e)
        return [{"text": f"[XLSX parse error: {e}]", "metadata": {"source": path.name}}]


def load_image_ocr(path: Path) -> list[dict]:
    if not PIL_OK:
        return [{"text": "[Image — PIL unavailable]", "metadata": {"source": path.name}}]
    try:
        img = Image.open(str(path))
        if TESSERACT_OK:
            text = pytesseract.image_to_string(img)
            if not text.strip():
                text = "[Image contains no readable text]"
        else:
            text = "[Image OCR unavailable — tesseract not installed]"
        return [{"text": text, "metadata": {"source": path.name, "type": "ocr"}}]
    except Exception as e:
        logger.warning("OCR failed on %s: %s", path.name, e)
        return [{"text": f"[OCR error: {e}]", "metadata": {"source": path.name}}]


def load_file(path: Path) -> list[dict]:
    ext = path.suffix.lower()
    loaders = {
        ".pdf": load_pdf, ".docx": load_docx, ".txt": load_txt, ".md": load_txt,
        ".pptx": load_pptx, ".xlsx": load_xlsx,
        ".jpg": load_image_ocr, ".jpeg": load_image_ocr, ".png": load_image_ocr,
    }
    fn = loaders.get(ext)
    if fn is None:
        raise ValueError(f"Unsupported file type: {ext}")
    return fn(path)


# ---------------------------------------------------------------------------
# Ingestion pipeline
# ---------------------------------------------------------------------------

def ingest_file(
    uploaded_file,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
    progress_callback=None,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> dict:
    """Full pipeline: save → load → chunk → store in ChromaDB."""
    file_bytes = uploaded_file.getvalue()
    file_size_mb = len(file_bytes) / (1024 * 1024)
    if file_size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(f"File too large: {file_size_mb:.1f} MB (max {MAX_FILE_SIZE_MB} MB)")

    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}")

    # Save
    save_path = UPLOAD_DIR / uploaded_file.name
    save_path.write_bytes(file_bytes)
    _prog(progress_callback, 0.10, "File saved ✓")

    # Hash for deduplication
    doc_hash = file_hash(save_path)

    # Load
    _prog(progress_callback, 0.20, "Parsing document…")
    raw_docs = load_file(save_path)
    if not raw_docs:
        raise ValueError("No text extracted from the document")

    # Chunk
    _prog(progress_callback, 0.40, f"Chunking {len(raw_docs)} section(s)…")
    splitter = make_splitter(chunk_size, chunk_overlap)
    chunks: list[dict] = []
    for doc in raw_docs:
        for i, piece in enumerate(splitter.split_text(doc["text"])):
            chunks.append({
                "text": piece,
                "metadata": {
                    **doc["metadata"],
                    "chunk_index": i,
                    "doc_hash": doc_hash,
                    "ingested_at": datetime.utcnow().isoformat(),
                    "file_size_bytes": len(file_bytes),
                },
            })

    _prog(progress_callback, 0.60, f"Storing {len(chunks)} chunks in vector DB…")
    collection = get_or_create_collection(collection_name)
    if collection is None:
        raise RuntimeError("ChromaDB collection unavailable")

    texts = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    ids = [f"{doc_hash}_{i}" for i in range(len(chunks))]

    # Upsert in batches
    batch = 64
    for start in range(0, len(texts), batch):
        collection.upsert(
            documents=texts[start : start + batch],
            metadatas=metadatas[start : start + batch],
            ids=ids[start : start + batch],
        )

    _prog(progress_callback, 1.0, f"Done ✓ — {len(chunks)} chunks stored")
    return {
        "filename": uploaded_file.name,
        "file_size": human_size(len(file_bytes)),
        "doc_hash": doc_hash,
        "num_raw_sections": len(raw_docs),
        "num_chunks": len(chunks),
        "extension": ext,
        "ingested_at": datetime.utcnow().isoformat(),
    }


def _prog(callback, frac, msg):
    if callback:
        callback(frac, msg)


# ---------------------------------------------------------------------------
# Retrieval helpers
# ---------------------------------------------------------------------------

def semantic_search(
    query: str,
    n_results: int = 6,
    collection_name: str = CHROMA_COLLECTION_NAME,
    where_filter: dict | None = None,
) -> list[dict]:
    collection = get_or_create_collection(collection_name)
    if collection is None or collection.count() == 0:
        return []
    kw = {
        "query_texts": [query],
        "n_results": min(n_results, collection.count()),
        "include": ["documents", "metadatas", "distances"],
    }
    if where_filter:
        kw["where"] = where_filter
    try:
        r = collection.query(**kw)
    except Exception as e:
        logger.warning("semantic_search failed: %s", e)
        return []
    docs = []
    for text, meta, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
        score = max(0.0, 1.0 - dist)
        docs.append({"text": text, "metadata": {**(meta or {}), "score": round(score, 3)}, "score": round(score, 3)})
    return sorted(docs, key=lambda x: x["score"], reverse=True)


def hybrid_retrieve(
    query: str,
    n_results: int = 5,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> list[dict]:
    """Semantic search + keyword frequency boost."""
    docs = semantic_search(query, n_results=n_results * 2, collection_name=collection_name)
    if not docs:
        return []
    query_terms = set(query.lower().split())
    for doc in docs:
        kw = sum(1 for t in query_terms if t in doc["text"].lower()) / max(len(query_terms), 1)
        doc["combined"] = 0.7 * doc["score"] + 0.3 * kw
    return sorted(docs, key=lambda x: x["combined"], reverse=True)[:n_results]


# ---------------------------------------------------------------------------
# Document management
# ---------------------------------------------------------------------------

def list_documents(collection_name: str = CHROMA_COLLECTION_NAME) -> list[dict]:
    collection = get_or_create_collection(collection_name)
    if collection is None:
        return []
    try:
        result = collection.get(include=["metadatas"])
        seen: dict[str, dict] = {}
        for meta in (result.get("metadatas") or []):
            src = meta.get("source", "unknown")
            if src not in seen:
                seen[src] = {
                    "filename": src,
                    "doc_hash": meta.get("doc_hash", ""),
                    "ingested_at": meta.get("ingested_at", ""),
                    "file_size_bytes": meta.get("file_size_bytes", 0),
                    "chunk_count": 0,
                }
            seen[src]["chunk_count"] += 1
        return sorted(seen.values(), key=lambda x: x.get("ingested_at", ""), reverse=True)
    except Exception as e:
        logger.warning("list_documents failed: %s", e)
        return []


def delete_document(filename: str, collection_name: str = CHROMA_COLLECTION_NAME) -> int:
    collection = get_or_create_collection(collection_name)
    if collection is None:
        return 0
    try:
        result = collection.get(where={"source": filename})
        ids = result.get("ids", [])
        if ids:
            collection.delete(ids=ids)
        disk = UPLOAD_DIR / filename
        if disk.exists():
            disk.unlink()
        return len(ids)
    except Exception as e:
        logger.warning("delete_document failed: %s", e)
        return 0


def collection_stats(collection_name: str = CHROMA_COLLECTION_NAME) -> dict:
    collection = get_or_create_collection(collection_name)
    if collection is None:
        return {"total_chunks": 0, "status": "unavailable"}
    return {"total_chunks": collection.count(), "status": "ok"}
