"""
document_processor.py — Ingest, parse, chunk, and embed documents.

Supported formats: PDF, DOCX, PPTX, XLSX, TXT, MD, JPG/PNG (OCR)
OCR stack: pytesseract (primary) with graceful degradation if unavailable.
PaddleOCR can be added by setting USE_PADDLE=True in .env.
"""

from __future__ import annotations

import io
import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Generator

import streamlit as st

from config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHROMA_COLLECTION_NAME,
    CHROMA_DIR,
    MAX_FILE_SIZE_MB,
    SUPPORTED_EXTENSIONS,
    UPLOAD_DIR,
    DEFAULT_EMBEDDING,
)
from utils import file_hash, human_size, logger

# ---------------------------------------------------------------------------
# Optional heavy imports — fail gracefully so the app still starts
# ---------------------------------------------------------------------------
try:
    from langchain_community.document_loaders import (
        PyPDFLoader,
        Docx2txtLoader,
        TextLoader,
        UnstructuredPowerPointLoader,
        UnstructuredExcelLoader,
    )
    LANGCHAIN_LOADERS_OK = True
except ImportError:
    LANGCHAIN_LOADERS_OK = False
    logger.warning("langchain-community loaders not available")

try:
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    TEXT_SPLITTER_OK = True
except ImportError:
    TEXT_SPLITTER_OK = False

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_OK = True
except ImportError:
    CHROMADB_OK = False
    logger.warning("chromadb not available — vector store disabled")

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
    logger.warning("pytesseract not available — image OCR disabled")

# ---------------------------------------------------------------------------
# Embedding backend selection
# ---------------------------------------------------------------------------

def _build_embedding_fn(embedding_cfg=None):
    """Return a callable(texts) -> list[list[float]] for the chosen backend."""
    cfg = embedding_cfg or DEFAULT_EMBEDDING

    if cfg.provider == "sentence-transformers":
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(cfg.model)
            def embed(texts):
                return model.encode(texts, show_progress_bar=False).tolist()
            return embed
        except Exception as e:
            logger.warning("sentence-transformers failed: %s", e)

    if cfg.provider == "ollama":
        try:
            from langchain_ollama import OllamaEmbeddings
            from config import OLLAMA_BASE_URL
            emb = OllamaEmbeddings(model=cfg.model, base_url=OLLAMA_BASE_URL)
            def embed(texts):
                return [emb.embed_query(t) for t in texts]
            return embed
        except Exception as e:
            logger.warning("Ollama embeddings failed: %s", e)

    if cfg.provider == "openai":
        try:
            from langchain_openai import OpenAIEmbeddings
            emb = OpenAIEmbeddings(model=cfg.model)
            def embed(texts):
                return emb.embed_documents(texts)
            return embed
        except Exception as e:
            logger.warning("OpenAI embeddings failed: %s", e)

    # Fallback: scikit-learn TF-IDF (deterministic, works offline without any API key)
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import normalize
        import numpy as np

        _TFIDF_CACHE: dict = {}

        def embed_tfidf(texts: list[str]) -> list[list[float]]:
            # Use a shared fitted vectorizer stored in module-level cache
            vec_key = "tfidf_vectorizer"
            if vec_key not in _TFIDF_CACHE:
                _TFIDF_CACHE[vec_key] = TfidfVectorizer(
                    max_features=384, sublinear_tf=True, ngram_range=(1, 2)
                )
                # Bootstrap with passed texts to fit the vectorizer
                _TFIDF_CACHE[vec_key].fit(texts)

            vectorizer = _TFIDF_CACHE[vec_key]
            try:
                matrix = vectorizer.transform(texts)
            except Exception:
                # Re-fit if vocabulary mismatch
                vectorizer.fit(texts)
                matrix = vectorizer.transform(texts)

            dense = matrix.toarray()
            # Pad/trim to exactly 384 dims
            target_dim = 384
            if dense.shape[1] < target_dim:
                pad = np.zeros((dense.shape[0], target_dim - dense.shape[1]))
                dense = np.hstack([dense, pad])
            else:
                dense = dense[:, :target_dim]

            normed = normalize(dense, norm="l2")
            return normed.tolist()

        logger.info("Using TF-IDF embeddings (offline fallback, no API key needed)")
        return embed_tfidf

    except Exception as e:
        logger.error("TF-IDF fallback failed: %s — using random fallback", e)
        import random
        def embed(texts):
            return [[random.random() for _ in range(384)] for _ in texts]
        return embed


# ---------------------------------------------------------------------------
# ChromaDB client (singleton via st.cache_resource)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_chroma_client():
    if not CHROMADB_OK:
        return None
    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR),
        settings=Settings(anonymized_telemetry=False),
    )
    return client


def get_or_create_collection(collection_name: str = CHROMA_COLLECTION_NAME):
    client = get_chroma_client()
    if client is None:
        return None
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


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
    """Return list of {text, metadata} dicts."""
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
            texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    texts.append(shape.text.strip())
            if texts:
                slides.append({
                    "text": "\n".join(texts),
                    "metadata": {"source": path.name, "slide": i},
                })
        return slides
    except Exception as e:
        logger.warning("PPTX load failed: %s", e)
        return []


def load_xlsx(path: Path) -> list[dict]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        sheets = []
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            rows = []
            for row in ws.iter_rows(values_only=True):
                row_vals = [str(v) for v in row if v is not None]
                if row_vals:
                    rows.append("\t".join(row_vals))
            if rows:
                sheets.append({
                    "text": "\n".join(rows),
                    "metadata": {"source": path.name, "sheet": sheet},
                })
        return sheets
    except Exception as e:
        logger.warning("XLSX load failed: %s", e)
        return []


def load_image_ocr(path: Path) -> list[dict]:
    """Extract text from image via Tesseract OCR."""
    if not PIL_OK:
        return [{"text": "[Image — PIL not available for OCR]", "metadata": {"source": path.name}}]
    try:
        img = Image.open(str(path))
        if TESSERACT_OK:
            text = pytesseract.image_to_string(img)
        else:
            text = "[Image — tesseract not available. Install tesseract-ocr system package for OCR.]"
        return [{"text": text or "[Empty image]", "metadata": {"source": path.name, "type": "ocr"}}]
    except Exception as e:
        logger.warning("OCR failed on %s: %s", path.name, e)
        return [{"text": f"[OCR error: {e}]", "metadata": {"source": path.name}}]


def load_file(path: Path) -> list[dict]:
    """Dispatch to the right loader based on extension."""
    ext = path.suffix.lower()
    loaders = {
        ".pdf": load_pdf,
        ".docx": load_docx,
        ".txt": load_txt,
        ".md": load_txt,
        ".pptx": load_pptx,
        ".xlsx": load_xlsx,
        ".jpg": load_image_ocr,
        ".jpeg": load_image_ocr,
        ".png": load_image_ocr,
    }
    loader_fn = loaders.get(ext)
    if loader_fn is None:
        raise ValueError(f"Unsupported file type: {ext}")
    return loader_fn(path)


# ---------------------------------------------------------------------------
# Main ingestion pipeline
# ---------------------------------------------------------------------------

def ingest_file(
    uploaded_file,
    embedding_cfg=None,
    progress_callback=None,
) -> dict:
    """
    Full pipeline:
      1. Save → 2. Load → 3. Chunk → 4. Embed → 5. Store in ChromaDB.

    Returns a summary dict with counts and metadata.
    """
    # --- validate ---
    file_size_mb = len(uploaded_file.getvalue()) / (1024 * 1024)
    if file_size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(f"File too large: {file_size_mb:.1f} MB (max {MAX_FILE_SIZE_MB} MB)")

    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}")

    # --- save to disk ---
    save_path = UPLOAD_DIR / uploaded_file.name
    with open(save_path, "wb") as f:
        f.write(uploaded_file.getvalue())

    _progress(progress_callback, 0.1, "File saved")

    # --- check for duplicates ---
    doc_hash = file_hash(save_path)

    # --- load ---
    _progress(progress_callback, 0.2, "Parsing document...")
    raw_docs = load_file(save_path)
    if not raw_docs:
        raise ValueError("No text extracted from the document")

    _progress(progress_callback, 0.4, "Chunking...")
    splitter = make_splitter()
    chunks: list[dict] = []
    for doc in raw_docs:
        pieces = splitter.split_text(doc["text"])
        for i, piece in enumerate(pieces):
            chunk_meta = {
                **doc["metadata"],
                "chunk_index": i,
                "doc_hash": doc_hash,
                "ingested_at": datetime.utcnow().isoformat(),
                "file_size_bytes": int(file_size_mb * 1024 * 1024),
            }
            chunks.append({"text": piece, "metadata": chunk_meta})

    _progress(progress_callback, 0.6, f"Embedding {len(chunks)} chunks...")

    # --- embed & store ---
    collection = get_or_create_collection()
    if collection is None:
        raise RuntimeError("ChromaDB collection unavailable")

    embed_fn = _build_embedding_fn(embedding_cfg)
    texts = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    ids = [f"{doc_hash}_{i}" for i in range(len(chunks))]

    # Batch embed to avoid memory spikes
    batch_size = 32
    all_embeddings = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        all_embeddings.extend(embed_fn(batch))

    _progress(progress_callback, 0.85, "Storing in vector database...")
    collection.upsert(
        documents=texts,
        embeddings=all_embeddings,
        metadatas=metadatas,
        ids=ids,
    )

    _progress(progress_callback, 1.0, "Done!")

    return {
        "filename": uploaded_file.name,
        "file_size": human_size(int(file_size_mb * 1024 * 1024)),
        "doc_hash": doc_hash,
        "num_raw_sections": len(raw_docs),
        "num_chunks": len(chunks),
        "extension": ext,
        "ingested_at": datetime.utcnow().isoformat(),
    }


def _progress(callback, frac: float, msg: str):
    if callback:
        callback(frac, msg)
    else:
        logger.info("[%.0f%%] %s", frac * 100, msg)


# ---------------------------------------------------------------------------
# Document listing / deletion
# ---------------------------------------------------------------------------

def list_documents() -> list[dict]:
    """Return metadata for all ingested documents."""
    collection = get_or_create_collection()
    if collection is None:
        return []
    try:
        result = collection.get(include=["metadatas"])
        seen: dict[str, dict] = {}
        for meta in (result.get("metadatas") or []):
            source = meta.get("source", "unknown")
            if source not in seen:
                seen[source] = {
                    "filename": source,
                    "doc_hash": meta.get("doc_hash", ""),
                    "ingested_at": meta.get("ingested_at", ""),
                    "file_size_bytes": meta.get("file_size_bytes", 0),
                    "chunk_count": 0,
                }
            seen[source]["chunk_count"] += 1
        return list(seen.values())
    except Exception as e:
        logger.warning("list_documents failed: %s", e)
        return []


def delete_document(filename: str) -> int:
    """Remove all chunks for a given filename from ChromaDB. Returns deleted count."""
    collection = get_or_create_collection()
    if collection is None:
        return 0
    try:
        result = collection.get(where={"source": filename}, include=["metadatas"])
        ids = result.get("ids", [])
        if ids:
            collection.delete(ids=ids)
        # Also remove from disk
        disk_path = UPLOAD_DIR / filename
        if disk_path.exists():
            disk_path.unlink()
        return len(ids)
    except Exception as e:
        logger.warning("delete_document failed: %s", e)
        return 0


def collection_stats() -> dict:
    collection = get_or_create_collection()
    if collection is None:
        return {"total_chunks": 0, "status": "unavailable"}
    return {"total_chunks": collection.count(), "status": "ok"}
