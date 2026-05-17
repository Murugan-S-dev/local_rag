"""
utils.py — Shared helpers: logging, formatting, token counting, error handling.
"""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("rag_chatbot")


# ---------------------------------------------------------------------------
# Token estimation (rough, model-agnostic)
# ---------------------------------------------------------------------------
def estimate_tokens(text: str) -> int:
    """Rough estimate: ~4 characters per token (GPT-style)."""
    return max(1, len(text) // 4)


def estimate_cost(tokens: int, provider: str, model_id: str) -> float:
    """Return estimated USD cost. Very rough approximation."""
    rates: dict[str, float] = {
        "gpt-4o": 0.005,
        "gpt-4o-mini": 0.00015,
        "gpt-3.5-turbo": 0.002,
        "claude-opus-4-5": 0.015,
        "claude-sonnet-4-5": 0.003,
        "claude-haiku-3-5": 0.00025,
        "gemini-2.0-flash": 0.000075,
        "gemini-2.0-pro": 0.00125,
        "llama-3.3-70b-versatile": 0.00059,
        "mixtral-8x7b-32768": 0.00027,
    }
    rate_per_1k = rates.get(model_id, 0.0)
    return (tokens / 1000) * rate_per_1k


# ---------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------
def file_hash(path: Path | str) -> str:
    """SHA-256 hex digest of a file, for deduplication."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def human_size(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes //= 1024
    return f"{num_bytes:.1f} TB"


def safe_filename(name: str) -> str:
    """Strip characters unsafe for filenames."""
    import re
    return re.sub(r"[^\w\-_. ]", "_", name).strip()


# ---------------------------------------------------------------------------
# Streamlit helpers
# ---------------------------------------------------------------------------
def init_session_defaults(defaults: dict) -> None:
    """Set session_state keys that are missing."""
    for key, value in defaults.items():
        if key not in st.session_state:
            if isinstance(value, dict):
                st.session_state[key] = dict(value)
            elif isinstance(value, list):
                st.session_state[key] = list(value)
            else:
                st.session_state[key] = value


def show_error(msg: str, *, icon: str = "🚨") -> None:
    st.error(f"{icon} {msg}")
    logger.error(msg)


def show_warning(msg: str, *, icon: str = "⚠️") -> None:
    st.warning(f"{icon} {msg}")
    logger.warning(msg)


def show_success(msg: str, *, icon: str = "✅") -> None:
    st.success(f"{icon} {msg}")


# ---------------------------------------------------------------------------
# Analytics helpers
# ---------------------------------------------------------------------------
def record_query(
    query: str,
    model_id: str,
    provider: str,
    mode: str,
    response_tokens: int,
    latency_ms: float,
    feedback: str | None = None,
) -> dict:
    """Build a structured query record for analytics."""
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "query": query[:120],
        "model_id": model_id,
        "provider": provider,
        "mode": mode,
        "response_tokens": response_tokens,
        "cost_usd": estimate_cost(response_tokens, provider, model_id),
        "latency_ms": round(latency_ms, 1),
        "feedback": feedback,
    }


def append_query_record(record: dict) -> None:
    if "analytics" not in st.session_state:
        st.session_state["analytics"] = {"queries": [], "token_usage": []}
    st.session_state["analytics"]["queries"].append(record)


# ---------------------------------------------------------------------------
# Retry helper
# ---------------------------------------------------------------------------
def with_retry(fn, retries: int = 3, delay: float = 1.0) -> Any:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            logger.warning("Attempt %d/%d failed: %s", attempt + 1, retries, exc)
            time.sleep(delay * (attempt + 1))
    raise RuntimeError(f"All {retries} attempts failed") from last_exc


# ---------------------------------------------------------------------------
# Source formatting
# ---------------------------------------------------------------------------
def format_sources(docs: list) -> str:
    """Turn a list of LangChain Documents into a readable citations block."""
    if not docs:
        return ""
    lines = ["**Sources:**"]
    seen: set[str] = set()
    for i, doc in enumerate(docs, 1):
        meta = doc.metadata or {}
        source = meta.get("source", "Unknown")
        page = meta.get("page", "")
        score = meta.get("score", "")
        key = f"{source}:{page}"
        if key in seen:
            continue
        seen.add(key)
        page_str = f" · Page {page}" if page else ""
        score_str = f" · Score {score:.2f}" if isinstance(score, float) else ""
        lines.append(f"{i}. `{source}`{page_str}{score_str}")
    return "\n".join(lines)


def format_wiki_sources(pages: list[dict]) -> str:
    if not pages:
        return ""
    lines = ["**Wiki Pages:**"]
    for i, p in enumerate(pages, 1):
        lines.append(f"{i}. 📄 [{p.get('title', 'Untitled')}]")
    return "\n".join(lines)
