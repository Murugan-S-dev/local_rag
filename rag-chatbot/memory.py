"""
memory.py — Short-term + Long-term memory for the RAG Chatbot.

Short-term: In-session st.session_state conversation buffer (last N turns).
Long-term:  Persistent JSON file per session_id — survives server restarts.

Also provides:
  - Memory-augmented context injection into prompts
  - Session listing / loading / deleting from the UI
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from config import DATA_DIR
from utils import logger

MEMORY_DIR = DATA_DIR / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)

MAX_SHORT_TERM_TURNS = 20      # kept in session_state
MAX_LONG_TERM_TURNS = 200     # kept in JSON file
MEMORY_SUMMARY_THRESHOLD = 50  # trigger summarization after this many turns


# ---------------------------------------------------------------------------
# Session ID helpers
# ---------------------------------------------------------------------------

def new_session_id() -> str:
    return f"session_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"


def session_file(session_id: str) -> Path:
    return MEMORY_DIR / f"{session_id}.json"


# ---------------------------------------------------------------------------
# Message model
# ---------------------------------------------------------------------------

def make_message(role: str, content: str, metadata: dict | None = None) -> dict:
    return {
        "role": role,
        "content": content,
        "timestamp": datetime.utcnow().isoformat(),
        "metadata": metadata or {},
    }


# ---------------------------------------------------------------------------
# Long-term memory (JSON persistence)
# ---------------------------------------------------------------------------

def save_session(session_id: str, messages: list[dict], metadata: dict | None = None) -> None:
    """Persist session messages to disk."""
    data = {
        "session_id": session_id,
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
        "metadata": metadata or {},
        "messages": messages[-MAX_LONG_TERM_TURNS:],
    }
    try:
        session_file(session_id).write_text(json.dumps(data, ensure_ascii=False, indent=2))
    except Exception as e:
        logger.warning("save_session failed: %s", e)


def load_session(session_id: str) -> dict | None:
    """Load a saved session from disk. Returns None if not found."""
    path = session_file(session_id)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except Exception as e:
        logger.warning("load_session failed: %s", e)
        return None


def delete_session(session_id: str) -> bool:
    path = session_file(session_id)
    if path.exists():
        path.unlink()
        return True
    return False


def list_sessions() -> list[dict]:
    """Return metadata for all saved sessions, newest first."""
    sessions = []
    for path in sorted(MEMORY_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(path.read_text())
            msg_count = len(data.get("messages", []))
            first_user_msg = next(
                (m["content"][:80] for m in data.get("messages", []) if m["role"] == "user"),
                "Empty session",
            )
            sessions.append({
                "session_id": data.get("session_id", path.stem),
                "updated_at": data.get("updated_at", "")[:16].replace("T", " "),
                "message_count": msg_count,
                "preview": first_user_msg,
            })
        except Exception:
            continue
    return sessions


# ---------------------------------------------------------------------------
# Memory-augmented context
# ---------------------------------------------------------------------------

def build_memory_context(messages: list[dict], max_turns: int = 8) -> str:
    """
    Build a concise conversation history string for inclusion in prompts.
    Uses the last `max_turns` exchange pairs.
    """
    if not messages:
        return ""
    recent = messages[-max_turns * 2:]  # rough: user + assistant pairs
    lines = ["Recent conversation history:"]
    for msg in recent:
        role = "User" if msg["role"] == "user" else "Assistant"
        content = msg["content"][:300]
        if len(msg["content"]) > 300:
            content += "…"
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def extract_entities(messages: list[dict]) -> list[str]:
    """Simple entity extraction — find capitalized terms across messages."""
    import re
    text = " ".join(m["content"] for m in messages if m["role"] == "user")
    matches = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b", text)
    seen: dict[str, int] = {}
    for m in matches:
        seen[m] = seen.get(m, 0) + 1
    return [k for k, v in sorted(seen.items(), key=lambda x: -x[1]) if v >= 2][:10]


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------

def export_chat_markdown(messages: list[dict], session_id: str) -> str:
    """Format conversation as Markdown for export."""
    lines = [
        f"# Chat Export — {session_id}",
        f"*Exported: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC*\n",
        "---\n",
    ]
    for msg in messages:
        ts = msg.get("timestamp", "")[:16].replace("T", " ")
        role_label = "**You**" if msg["role"] == "user" else "**Assistant**"
        lines.append(f"{role_label} _{ts}_\n\n{msg['content']}\n")
        if msg.get("sources"):
            lines.append(f"*Sources: {msg['sources']}*\n")
        lines.append("---\n")
    return "\n".join(lines)


def export_chat_json(messages: list[dict]) -> str:
    """Format conversation as JSON for export."""
    return json.dumps(messages, indent=2, ensure_ascii=False)
