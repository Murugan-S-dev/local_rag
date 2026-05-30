"""
server.py — FastAPI backend for RAG Terminal v2.
Projects → Chats hierarchy. Per-project ChromaDB collections and wiki dirs.
All routes prefixed /rag-api/.
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

sys.path.insert(0, str(Path(__file__).parent))

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="RAG Terminal API v2", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
PROJECTS_DIR = DATA_DIR / "projects"
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_PROJECT_ID = "default"

# ── Project helpers ────────────────────────────────────────────────────────────

def _project_dir(project_id: str) -> Path:
    return PROJECTS_DIR / project_id

def _wiki_dir(project_id: str) -> Path:
    d = _project_dir(project_id) / "wiki"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _chats_dir(project_id: str) -> Path:
    d = _project_dir(project_id) / "chats"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _docs_collection(project_id: str) -> str:
    return f"rag_docs_{project_id}"

def _wiki_collection(project_id: str) -> str:
    return f"rag_wiki_{project_id}"

def _load_project(project_id: str) -> dict | None:
    meta = _project_dir(project_id) / "meta.json"
    if not meta.exists():
        return None
    try:
        return json.loads(meta.read_text())
    except Exception:
        return None

def _save_project(data: dict):
    d = _project_dir(data["id"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps(data, indent=2))

def _ensure_default_project():
    if not _load_project(DEFAULT_PROJECT_ID):
        _save_project({"id": DEFAULT_PROJECT_ID, "name": "Default Project",
                        "created_at": datetime.utcnow().isoformat(), "color": "green"})

def _list_projects() -> list[dict]:
    _ensure_default_project()
    projects = []
    for d in sorted(PROJECTS_DIR.iterdir()):
        if d.is_dir():
            p = _load_project(d.name)
            if p:
                # Enrich with stats
                try:
                    from document_processor import collection_stats
                    stats = collection_stats(_docs_collection(p["id"]))
                    p["doc_chunks"] = stats.get("total_chunks", 0)
                except Exception:
                    p["doc_chunks"] = 0
                wd = _wiki_dir(p["id"])
                p["wiki_page_count"] = len([f for f in wd.glob("*.md") if f.name != "index.md"])
                cd = _chats_dir(p["id"])
                p["chat_count"] = len(list(cd.glob("*.json")))
                projects.append(p)
    return projects

def _load_chat(project_id: str, chat_id: str) -> dict | None:
    path = _chats_dir(project_id) / f"{chat_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except Exception:
        return None

def _save_chat(chat: dict):
    project_id = chat["project_id"]
    chat_id = chat["id"]
    path = _chats_dir(project_id) / f"{chat_id}.json"
    path.write_text(json.dumps(chat, indent=2))

def _list_chats(project_id: str) -> list[dict]:
    cd = _chats_dir(project_id)
    chats = []
    for f in sorted(cd.glob("*.json"), reverse=True):
        try:
            data = json.loads(f.read_text())
            msgs = data.get("messages", [])
            chats.append({
                "id": data["id"],
                "project_id": project_id,
                "title": data.get("title", "New Chat"),
                "created_at": data.get("created_at", ""),
                "updated_at": data.get("updated_at", ""),
                "message_count": len(msgs),
                "preview": msgs[-1]["content"][:80] if msgs else "",
                "mode": data.get("mode", "rag"),
            })
        except Exception:
            pass
    return chats

# ── Models ─────────────────────────────────────────────────────────────────────

class ProjectCreate(BaseModel):
    name: str
    color: str = "green"

class ProjectUpdate(BaseModel):
    name: str | None = None
    color: str | None = None

class ChatCreate(BaseModel):
    title: str = "New Chat"
    mode: str = "rag"

class ChatUpdate(BaseModel):
    messages: list[dict]
    title: str | None = None
    mode: str | None = None

class ChatRequest(BaseModel):
    query: str
    project_id: str = DEFAULT_PROJECT_ID
    chat_id: str | None = None
    model_id: str = "phi4"
    mode: str = "rag"
    memory_enabled: bool = True
    chunk_count: int = 5
    memory_context_size: int = 6

class WikiImportRequest(BaseModel):
    source_project_id: str
    target_project_id: str
    page_slugs: list[str] | None = None  # None = import all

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

    projects = _list_projects()
    return {
        "status": "ok",
        "ollama": {"running": ollama_ok, "model_count": len(models)},
        "projects": len(projects),
    }

# ── Models ─────────────────────────────────────────────────────────────────────

@app.get("/rag-api/models")
async def list_models():
    from config import ALL_MODELS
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

# ── Projects ───────────────────────────────────────────────────────────────────

@app.get("/rag-api/projects")
async def get_projects():
    return {"projects": _list_projects()}

@app.post("/rag-api/projects")
async def create_project(req: ProjectCreate):
    project_id = re.sub(r"[^\w\-]", "_", req.name.lower().strip())[:32]
    # ensure unique
    if _load_project(project_id):
        project_id = f"{project_id}_{uuid.uuid4().hex[:6]}"
    data = {"id": project_id, "name": req.name,
            "created_at": datetime.utcnow().isoformat(), "color": req.color}
    _save_project(data)
    return data

@app.patch("/rag-api/projects/{project_id}")
async def update_project(project_id: str, body: ProjectUpdate):
    p = _load_project(project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    if body.name is not None:
        p["name"] = body.name.strip()
    if body.color is not None:
        p["color"] = body.color
    _save_project(p)
    return p

@app.delete("/rag-api/projects/{project_id}")
async def delete_project(project_id: str):
    if project_id == DEFAULT_PROJECT_ID:
        raise HTTPException(400, "Cannot delete the default project")
    import shutil
    pd = _project_dir(project_id)
    if pd.exists():
        shutil.rmtree(pd)
    return {"ok": True}

@app.get("/rag-api/projects/{project_id}/export")
async def export_project(project_id: str):
    import io
    import zipfile
    p = _load_project(project_id)
    if not p:
        raise HTTPException(404, "Project not found")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("meta.json", json.dumps(p, indent=2))
        zf.writestr("export.json", json.dumps({
            "version": "2.0",
            "exported_at": datetime.utcnow().isoformat(),
            "project_id": project_id,
            "project_name": p["name"],
        }, indent=2))
        cd = _chats_dir(project_id)
        for f in cd.glob("*.json"):
            zf.write(f, f"chats/{f.name}")
        wd = _wiki_dir(project_id)
        for f in wd.glob("*.md"):
            zf.write(f, f"wiki/{f.name}")

    buf.seek(0)
    safe_name = re.sub(r"[^\w\-]", "_", p["name"])
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={safe_name}.zip"},
    )

@app.post("/rag-api/projects/import")
async def import_project(file: UploadFile = File(...)):
    import io
    import zipfile
    content = await file.read()
    buf = io.BytesIO(content)
    try:
        with zipfile.ZipFile(buf, "r") as zf:
            names = zf.namelist()
            if "meta.json" not in names:
                raise HTTPException(400, "Invalid project export: missing meta.json")
            meta = json.loads(zf.read("meta.json"))
            new_id = f"import_{uuid.uuid4().hex[:8]}"
            meta["id"] = new_id
            meta["name"] = f"{meta.get('name', 'Imported')} (imported)"
            meta["created_at"] = datetime.utcnow().isoformat()
            _save_project(meta)
            for name in names:
                if name.startswith("chats/") and name.endswith(".json"):
                    try:
                        chat_data = json.loads(zf.read(name))
                        chat_data["project_id"] = new_id
                        path = _chats_dir(new_id) / Path(name).name
                        path.write_text(json.dumps(chat_data))
                    except Exception:
                        pass
            for name in names:
                if name.startswith("wiki/") and name.endswith(".md"):
                    try:
                        page_bytes = zf.read(name)
                        path = _wiki_dir(new_id) / Path(name).name
                        path.write_bytes(page_bytes)
                    except Exception:
                        pass
        return {"project": _load_project(new_id), "ok": True}
    except zipfile.BadZipFile:
        raise HTTPException(400, "Invalid zip file")

# ── Chats ──────────────────────────────────────────────────────────────────────

@app.get("/rag-api/projects/{project_id}/chats")
async def list_chats(project_id: str):
    return {"chats": _list_chats(project_id)}

@app.post("/rag-api/projects/{project_id}/chats")
async def create_chat(project_id: str, req: ChatCreate):
    chat_id = f"chat_{uuid.uuid4().hex[:12]}"
    now = datetime.utcnow().isoformat()
    chat = {"id": chat_id, "project_id": project_id, "title": req.title,
            "mode": req.mode, "created_at": now, "updated_at": now, "messages": []}
    _save_chat(chat)
    return {**chat, "message_count": 0, "preview": ""}

@app.get("/rag-api/projects/{project_id}/chats/{chat_id}")
async def get_chat(project_id: str, chat_id: str):
    chat = _load_chat(project_id, chat_id)
    if not chat:
        raise HTTPException(404, "Chat not found")
    return chat

@app.patch("/rag-api/projects/{project_id}/chats/{chat_id}")
async def update_chat(project_id: str, chat_id: str, req: ChatUpdate):
    chat = _load_chat(project_id, chat_id)
    if not chat:
        raise HTTPException(404, "Chat not found")
    chat["messages"] = req.messages
    chat["updated_at"] = datetime.utcnow().isoformat()
    if req.title:
        chat["title"] = req.title
    if req.mode:
        chat["mode"] = req.mode
    _save_chat(chat)
    return {"ok": True}

@app.delete("/rag-api/projects/{project_id}/chats/{chat_id}")
async def delete_chat(project_id: str, chat_id: str):
    path = _chats_dir(project_id) / f"{chat_id}.json"
    if path.exists():
        path.unlink()
    return {"ok": True}

# ── Chat Streaming ─────────────────────────────────────────────────────────────

@app.post("/rag-api/chat")
async def chat(req: ChatRequest):
    async def event_stream() -> AsyncGenerator[str, None]:
        try:
            # Load chat history for memory
            history: list[dict] = []
            if req.chat_id and req.memory_enabled:
                try:
                    chat_data = _load_chat(req.project_id, req.chat_id)
                    if chat_data:
                        history = chat_data.get("messages", [])
                except Exception:
                    pass

            memory_ctx = ""
            if req.memory_enabled and len(history) >= 2:
                try:
                    from memory import build_memory_context
                    memory_ctx = build_memory_context(history, max_turns=req.memory_context_size)
                except Exception:
                    pass

            col = _docs_collection(req.project_id)
            wiki_col = _wiki_collection(req.project_id)
            wiki_d = _wiki_dir(req.project_id)

            if req.mode == "agent":
                from agents import run_agent
                for chunk in run_agent(req.query, req.model_id):
                    yield f"data: {json.dumps({'token': chunk})}\n\n"
                yield f"data: {json.dumps({'done': True})}\n\n"

            elif req.mode == "wiki":
                from wiki_engine import search_wiki
                from rag_core import build_rag_messages, build_llm
                from langchain_core.messages import HumanMessage, SystemMessage
                from config import get_model
                wiki_docs = search_wiki(req.query, n_results=req.chunk_count, collection_name=wiki_col)
                if wiki_docs:
                    context = "\n\n---\n\n".join(d["text"] for d in wiki_docs[:5])
                    sources = [{"title": d.get("metadata", {}).get("title", "Wiki"),
                                "score": d.get("score", 0)} for d in wiki_docs]
                    msgs = build_rag_messages(req.query, context, memory_ctx=memory_ctx)
                    model_cfg = get_model(req.model_id)
                    if model_cfg is None:
                        raise ValueError(f"Model {req.model_id} not found")
                    llm = build_llm(model_cfg, streaming=True)
                    lc_msgs = [(SystemMessage if m["role"] == "system" else HumanMessage)(content=m["content"])
                               for m in msgs]
                    full = ""
                    for chunk in llm.stream(lc_msgs):
                        tok = chunk.content if hasattr(chunk, "content") else str(chunk)
                        full += tok
                        yield f"data: {json.dumps({'token': tok})}\n\n"
                    yield f"data: {json.dumps({'sources': sources, 'done': True})}\n\n"
                else:
                    msg = "No wiki pages found for this project. Upload documents with wiki compilation enabled."
                    yield f"data: {json.dumps({'token': msg, 'done': True})}\n\n"

            elif req.mode == "rag":
                from document_processor import hybrid_retrieve
                from rag_core import build_rag_messages, build_llm, build_context
                from langchain_core.messages import HumanMessage, SystemMessage
                from config import get_model
                docs = hybrid_retrieve(req.query, n_results=req.chunk_count, collection_name=col)
                if docs:
                    context = build_context(docs)
                else:
                    context = "No relevant documents found in this project. Upload documents on the Knowledge page."
                msgs = build_rag_messages(req.query, context, memory_ctx=memory_ctx)
                model_cfg = get_model(req.model_id)
                if model_cfg is None:
                    raise ValueError(f"Model {req.model_id} not found")
                llm = build_llm(model_cfg, streaming=True)
                from langchain_core.messages import AIMessage
                lc_msgs = []
                for m in msgs:
                    if m["role"] == "system":
                        lc_msgs.append(SystemMessage(content=m["content"]))
                    elif m["role"] == "user":
                        lc_msgs.append(HumanMessage(content=m["content"]))
                    elif m["role"] == "assistant":
                        lc_msgs.append(AIMessage(content=m["content"]))
                full = ""
                for chunk in llm.stream(lc_msgs):
                    tok = chunk.content if hasattr(chunk, "content") else str(chunk)
                    full += tok
                    yield f"data: {json.dumps({'token': tok})}\n\n"
                sources = [{"name": d.get("metadata", {}).get("source", ""),
                            "score": d.get("score", 0),
                            "page": d.get("metadata", {}).get("page", "")} for d in docs[:5]]
                yield f"data: {json.dumps({'sources': sources, 'done': True})}\n\n"

            else:  # chat mode
                from rag_core import build_chat_messages, build_llm
                from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
                from config import get_model
                msgs = build_chat_messages(req.query, history)
                model_cfg = get_model(req.model_id)
                if model_cfg is None:
                    raise ValueError(f"Model {req.model_id} not found")
                llm = build_llm(model_cfg, streaming=True)
                lc_msgs = []
                for m in msgs:
                    if m["role"] == "system":
                        lc_msgs.append(SystemMessage(content=m["content"]))
                    elif m["role"] == "user":
                        lc_msgs.append(HumanMessage(content=m["content"]))
                    elif m["role"] == "assistant":
                        lc_msgs.append(AIMessage(content=m["content"]))
                for chunk in llm.stream(lc_msgs):
                    tok = chunk.content if hasattr(chunk, "content") else str(chunk)
                    yield f"data: {json.dumps({'token': tok})}\n\n"
                yield f"data: {json.dumps({'done': True})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e), 'done': True})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                              headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

# ── Documents ──────────────────────────────────────────────────────────────────

@app.get("/rag-api/projects/{project_id}/documents")
async def get_documents(project_id: str):
    try:
        from document_processor import list_documents, collection_stats
        col = _docs_collection(project_id)
        return {"documents": list_documents(col), "stats": collection_stats(col)}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/rag-api/projects/{project_id}/documents/upload")
async def upload_document(
    project_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    compile_wiki: bool = True,
    wiki_model_id: str = "phi4",
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
):
    try:
        from document_processor import ingest_file, get_or_create_collection
        col = _docs_collection(project_id)
        file_bytes = await file.read()
        uf = _MockFile(file.filename or "file", file_bytes)
        result = ingest_file(uf, chunk_size=chunk_size, chunk_overlap=chunk_overlap,
                             collection_name=col)

        if compile_wiki:
            background_tasks.add_task(
                _bg_compile_wiki, project_id, result["filename"], wiki_model_id, col
            )

        return {**result, "wiki_compiling": compile_wiki}
    except Exception as e:
        raise HTTPException(400, str(e))

def _bg_compile_wiki(project_id: str, filename: str, model_id: str, doc_collection: str):
    try:
        from document_processor import get_or_create_collection
        from wiki_engine import compile_wiki_for_document
        col = get_or_create_collection(doc_collection)
        if col:
            raw = col.get(where={"source": filename}, include=["documents", "metadatas"])
            chunks = [{"text": t, "metadata": m}
                      for t, m in zip(raw.get("documents", []), raw.get("metadatas", []))]
            if chunks:
                compile_wiki_for_document(
                    chunks, filename, model_id,
                    wiki_dir=_wiki_dir(project_id),
                    collection_name=_wiki_collection(project_id),
                )
    except Exception as e:
        pass  # background task — swallow errors

@app.delete("/rag-api/projects/{project_id}/documents/{filename}")
async def delete_document_ep(project_id: str, filename: str):
    try:
        from document_processor import delete_document
        from wiki_engine import delete_wiki_pages_for_source
        col = _docs_collection(project_id)
        n = delete_document(filename, collection_name=col)
        w = delete_wiki_pages_for_source(filename, wiki_dir=_wiki_dir(project_id),
                                          collection_name=_wiki_collection(project_id))
        return {"deleted_chunks": n, "deleted_wiki_pages": w}
    except Exception as e:
        raise HTTPException(500, str(e))

class _MockFile:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data
    def getvalue(self):
        return self._data

# ── Wiki ───────────────────────────────────────────────────────────────────────

@app.get("/rag-api/projects/{project_id}/wiki")
async def get_wiki(project_id: str):
    try:
        from wiki_engine import list_wiki_pages, wiki_stats
        wd = _wiki_dir(project_id)
        wc = _wiki_collection(project_id)
        return {"pages": list_wiki_pages(wd), "stats": wiki_stats(wd, wc)}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/rag-api/projects/{project_id}/wiki/search")
async def wiki_search_ep(project_id: str, q: str = Query(...), n: int = 6):
    try:
        from wiki_engine import search_wiki
        return {"results": search_wiki(q, n_results=n,
                                       collection_name=_wiki_collection(project_id))}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/rag-api/projects/{project_id}/wiki/{slug}")
async def get_wiki_page(project_id: str, slug: str):
    from wiki_engine import read_wiki_page
    content = read_wiki_page(slug, wiki_dir=_wiki_dir(project_id))
    if content is None:
        raise HTTPException(404, "Wiki page not found")
    return {"slug": slug, "content": content}

@app.post("/rag-api/wiki/import")
async def import_wiki(req: WikiImportRequest):
    """Copy wiki pages from one project into another (as separate entity)."""
    src_dir = _wiki_dir(req.source_project_id)
    tgt_dir = _wiki_dir(req.target_project_id)
    tgt_col = _wiki_collection(req.target_project_id)
    tgt_dir.mkdir(parents=True, exist_ok=True)

    if not src_dir.exists():
        raise HTTPException(404, "Source project wiki not found")

    md_files = [f for f in src_dir.glob("*.md") if f.name != "index.md"]
    if req.page_slugs:
        md_files = [f for f in md_files if f.stem in req.page_slugs]

    imported = 0
    from document_processor import get_or_create_collection
    collection = get_or_create_collection(tgt_col)

    for src_file in md_files:
        content = src_file.read_text(encoding="utf-8")
        slug = f"imported_{req.source_project_id}_{src_file.stem}"[:64]
        dest = tgt_dir / f"{slug}.md"
        dest.write_text(content, encoding="utf-8")
        if collection:
            try:
                collection.upsert(
                    documents=[content[:2000]],
                    metadatas=[{"title": src_file.stem, "source_project": req.source_project_id,
                                "imported": True}],
                    ids=[slug],
                )
            except Exception:
                pass
        imported += 1

    return {"imported": imported}

# ── Settings ───────────────────────────────────────────────────────────────────

@app.get("/rag-api/settings")
async def get_settings():
    from config import API_KEY_ENV_VARS, OLLAMA_BASE_URL
    keys = {}
    for provider, env_var in API_KEY_ENV_VARS.items():
        val = os.getenv(env_var, "")
        hint = f"...{val[-4:]}" if len(val) >= 8 else None
        keys[provider] = {"env_var": env_var, "set": bool(val), "hint": hint}
    return {
        "api_keys": keys,
        "ollama_url": os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL),
        "tavily_set": bool(os.getenv("TAVILY_API_KEY")),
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

@app.delete("/rag-api/settings/{key_name}")
async def delete_setting_key(key_name: str):
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        lines = [l for l in env_path.read_text().splitlines() if not l.startswith(f"{key_name}=")]
        env_path.write_text("\n".join(lines) + "\n")
    os.environ.pop(key_name, None)
    return {"ok": True}

@app.get("/rag-api/ollama/status")
async def ollama_status():
    try:
        from ollama_utils import ollama_status as _status
        return _status()
    except Exception as e:
        return {"running": False, "error": str(e)}
