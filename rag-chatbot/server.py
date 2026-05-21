"""
server.py — FastAPI backend for RAG Terminal.
All routes are prefixed with /rag-api/.
Streaming chat via Server-Sent Events (SSE).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import AsyncGenerator

sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI, File, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="RAG Terminal API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Models ─────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    query: str
    model_id: str = "phi4"
    mode: str = "rag"
    session_id: str | None = None
    memory_enabled: bool = True

class SaveSessionRequest(BaseModel):
    session_id: str
    messages: list[dict]
    metadata: dict = {}

class SettingsUpdate(BaseModel):
    key: str
    value: str

# ── Health ─────────────────────────────────────────────────────────────────────

@app.get("/rag-api/health")
async def health():
    try:
        from ollama_utils import ping_ollama, list_local_models
        ollama_ok = ping_ollama(timeout=1.5)
        models = list_local_models() if ollama_ok else []
    except Exception:
        ollama_ok = False
        models = []

    try:
        from document_processor import collection_stats
        stats = collection_stats()
    except Exception:
        stats = {"total_chunks": 0}

    try:
        from wiki_engine import wiki_stats
        ws = wiki_stats()
    except Exception:
        ws = {"page_count": 0}

    return {
        "status": "ok",
        "ollama": {"running": ollama_ok, "model_count": len(models)},
        "docs": {"total_chunks": stats.get("total_chunks", 0)},
        "wiki": {"page_count": ws.get("page_count", 0)},
    }

# ── Models ─────────────────────────────────────────────────────────────────────

@app.get("/rag-api/models")
async def list_models():
    from config import ALL_MODELS, LOCAL_MODELS
    try:
        from ollama_utils import get_available_ollama_ids, ping_ollama
        ollama_running = ping_ollama(timeout=1.5)
        available = get_available_ollama_ids() if ollama_running else set()
    except Exception:
        ollama_running = False
        available = set()

    result = []
    for m in ALL_MODELS:
        if m.provider == "ollama":
            is_available = m.id in available or m.id.split(":")[0] in available
            status = "available" if is_available else ("pending" if ollama_running else "offline")
        else:
            from config import has_api_key
            status = "available" if has_api_key(m.provider) else "no_key"

        result.append({
            "id": m.id,
            "label": m.label,
            "provider": m.provider,
            "tags": m.tags,
            "context_window": m.context_window,
            "requires_key": m.requires_key,
            "status": status,
        })
    return {"models": result, "ollama_running": ollama_running}

# ── Chat (SSE streaming) ────────────────────────────────────────────────────────

@app.post("/rag-api/chat")
async def chat(req: ChatRequest):
    async def event_stream() -> AsyncGenerator[str, None]:
        try:
            history: list[dict] = []
            if req.session_id and req.memory_enabled:
                try:
                    from memory import load_session
                    sess = load_session(req.session_id)
                    if sess:
                        history = sess.get("messages", [])
                except Exception:
                    pass

            memory_ctx = ""
            if req.memory_enabled and len(history) >= 2:
                try:
                    from memory import build_memory_context
                    memory_ctx = build_memory_context(history, max_turns=6)
                except Exception:
                    pass

            if req.mode == "agent":
                from agents import run_agent
                for chunk in run_agent(req.query, req.model_id):
                    yield f"data: {json.dumps({'token': chunk})}\n\n"
            elif req.mode == "wiki":
                from wiki_engine import search_wiki
                from rag_core import build_rag_messages, build_llm
                from langchain_core.messages import HumanMessage, SystemMessage
                from config import get_model
                wiki_docs = search_wiki(req.query, n_results=5)
                if wiki_docs:
                    context = "\n\n---\n\n".join(d["text"] for d in wiki_docs[:5])
                    sources = [
                        {
                            "title": d.get("metadata", {}).get("title", "Wiki page"),
                            "score": d.get("score", 0),
                        }
                        for d in wiki_docs
                    ]
                    msgs = build_rag_messages(req.query, context)
                    model_cfg = get_model(req.model_id)
                    if model_cfg is None:
                        raise ValueError(f"Model {req.model_id} not found")
                    llm = build_llm(model_cfg, streaming=True)
                    lc_msgs = [
                        (SystemMessage if m["role"] == "system" else HumanMessage)(content=m["content"])
                        for m in msgs
                    ]
                    full = ""
                    for chunk in llm.stream(lc_msgs):
                        tok = chunk.content if hasattr(chunk, "content") else str(chunk)
                        full += tok
                        yield f"data: {json.dumps({'token': tok})}\n\n"
                    yield f"data: {json.dumps({'sources': sources, 'done': True})}\n\n"
                else:
                    msg = "No wiki pages found. Upload documents and enable wiki compilation first."
                    yield f"data: {json.dumps({'token': msg, 'done': True})}\n\n"
            else:
                from rag_core import run_rag
                sources = []
                gen = run_rag(req.query, req.model_id, history=history, mode=req.mode,
                              memory_context=memory_ctx)
                rag_resp = None
                try:
                    while True:
                        token = next(gen)
                        yield f"data: {json.dumps({'token': token})}\n\n"
                except StopIteration as e:
                    rag_resp = e.value
                if rag_resp and rag_resp.sources:
                    src = [
                        {
                            "name": s.get("metadata", {}).get("source", ""),
                            "score": s.get("score", 0),
                            "page": s.get("metadata", {}).get("page", ""),
                        }
                        for s in rag_resp.sources[:5]
                    ]
                    yield f"data: {json.dumps({'sources': src, 'done': True})}\n\n"
                else:
                    yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e), 'done': True})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

# ── Documents ──────────────────────────────────────────────────────────────────

@app.get("/rag-api/documents")
async def get_documents():
    try:
        from document_processor import list_documents, collection_stats
        return {"documents": list_documents(), "stats": collection_stats()}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/rag-api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    compile_wiki: bool = True,
    wiki_model_id: str = "phi4",
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
):
    import io
    try:
        from document_processor import ingest_file
        file_bytes = await file.read()
        uf = _MockUploadedFile(file.filename or "file", file_bytes)
        result = ingest_file(uf, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        wiki_pages_count = 0
        if compile_wiki:
            try:
                from document_processor import get_or_create_collection
                from wiki_engine import compile_wiki_for_document
                col = get_or_create_collection()
                if col:
                    raw = col.get(where={"source": result["filename"]},
                                  include=["documents", "metadatas"])
                    chunks = [
                        {"text": t, "metadata": m}
                        for t, m in zip(raw.get("documents", []), raw.get("metadatas", []))
                    ]
                    pages = compile_wiki_for_document(chunks, result["filename"], wiki_model_id)
                    wiki_pages_count = len(pages)
            except Exception as we:
                result["wiki_warning"] = str(we)

        result["wiki_pages_compiled"] = wiki_pages_count
        return result
    except Exception as e:
        raise HTTPException(400, str(e))

@app.delete("/rag-api/documents/{filename}")
async def delete_document(filename: str):
    try:
        from document_processor import delete_document as _del
        from wiki_engine import delete_wiki_pages_for_source
        n = _del(filename)
        w = delete_wiki_pages_for_source(filename)
        return {"deleted_chunks": n, "deleted_wiki_pages": w}
    except Exception as e:
        raise HTTPException(500, str(e))

class _MockUploadedFile:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data
    def getvalue(self):
        return self._data

# ── Wiki ───────────────────────────────────────────────────────────────────────

@app.get("/rag-api/wiki/pages")
async def wiki_pages():
    try:
        from wiki_engine import list_wiki_pages, wiki_stats
        return {"pages": list_wiki_pages(), "stats": wiki_stats()}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/rag-api/wiki/search")
async def wiki_search(q: str = Query(...), n: int = 6):
    try:
        from wiki_engine import search_wiki
        return {"results": search_wiki(q, n_results=n)}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/rag-api/wiki/{slug}")
async def get_wiki_page(slug: str):
    from wiki_engine import read_wiki_page
    content = read_wiki_page(slug)
    if content is None:
        raise HTTPException(404, "Wiki page not found")
    return {"slug": slug, "content": content}

# ── Sessions ───────────────────────────────────────────────────────────────────

@app.get("/rag-api/sessions")
async def list_sessions():
    try:
        from memory import list_sessions as _ls
        return {"sessions": _ls()}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/rag-api/sessions")
async def save_session(req: SaveSessionRequest):
    try:
        from memory import save_session
        save_session(req.session_id, req.messages, req.metadata)
        return {"ok": True}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/rag-api/sessions/{session_id}")
async def get_session(session_id: str):
    from memory import load_session
    data = load_session(session_id)
    if data is None:
        raise HTTPException(404, "Session not found")
    return data

@app.delete("/rag-api/sessions/{session_id}")
async def delete_session_endpoint(session_id: str):
    from memory import delete_session
    ok = delete_session(session_id)
    return {"ok": ok}

# ── Settings ───────────────────────────────────────────────────────────────────

@app.get("/rag-api/settings")
async def get_settings():
    from config import API_KEY_ENV_VARS, OLLAMA_BASE_URL
    keys = {}
    for provider, env_var in API_KEY_ENV_VARS.items():
        val = os.getenv(env_var, "")
        keys[provider] = {"env_var": env_var, "set": bool(val)}
    tavily = bool(os.getenv("TAVILY_API_KEY"))
    return {
        "api_keys": keys,
        "ollama_url": os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL),
        "tavily_set": tavily,
    }

@app.post("/rag-api/settings")
async def update_setting(req: SettingsUpdate):
    env_path = Path(__file__).parent / ".env"
    lines = env_path.read_text().splitlines() if env_path.exists() else []
    updated = False
    for i, line in enumerate(lines):
        if line.startswith(f"{req.key}="):
            lines[i] = f"{req.key}={req.value}"
            updated = True
            break
    if not updated:
        lines.append(f"{req.key}={req.value}")
    env_path.write_text("\n".join(lines) + "\n")
    os.environ[req.key] = req.value
    return {"ok": True}

@app.get("/rag-api/ollama/status")
async def ollama_status():
    try:
        from ollama_utils import ollama_status as _status
        return _status()
    except Exception as e:
        return {"running": False, "error": str(e)}
