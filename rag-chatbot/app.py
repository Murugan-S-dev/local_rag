"""
app.py — RAG Chatbot main entry point.

Pages: Chat · Documents · Wiki · Analytics · Settings
Features (Weeks 1-4):
  - Streaming RAG / Wiki / Agent / Chat modes
  - ChromaDB ONNX embeddings (offline, no API key)
  - LLM Wiki auto-compilation
  - Persistent session memory (JSON files)
  - Ollama live detection and model availability
  - Chat export (Markdown / JSON)
  - Analytics with Plotly (persistent in session)
  - Full Settings: API keys, Ollama URL, chunking, embedding, web search
  - 👍/👎 feedback, source citations, response copy
"""

from __future__ import annotations

import io
import time
from datetime import datetime

import streamlit as st

from config import (
    ALL_MODELS, LOCAL_MODELS, CLOUD_MODELS, RAG_MODES,
    SESSION_DEFAULTS, API_KEY_ENV_VARS, OLLAMA_BASE_URL,
    get_model, has_api_key, get_api_key,
)
from utils import (
    init_session_defaults, show_error, show_warning, show_success,
    record_query, append_query_record, estimate_tokens,
)

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="RAG Chatbot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session init ─────────────────────────────────────────────────────────────
init_session_defaults(SESSION_DEFAULTS)
if "session_id" not in st.session_state:
    from memory import new_session_id
    st.session_state["session_id"] = new_session_id()
if "memory_enabled" not in st.session_state:
    st.session_state["memory_enabled"] = True
if "show_sources" not in st.session_state:
    st.session_state["show_sources"] = True

# ── CSS ──────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Tag pills */
.tag { display:inline-block; padding:1px 8px; border-radius:99px;
       font-size:.68rem; font-weight:600; margin-left:3px; vertical-align:middle; }
.tag-local   { background:#065f46; color:#6ee7b7; }
.tag-fast    { background:#1e3a5f; color:#93c5fd; }
.tag-cloud   { background:#4c1d95; color:#c4b5fd; }
.tag-best    { background:#7c2d12; color:#fdba74; }
.tag-balance { background:#134e4a; color:#5eead4; }
.tag-reason  { background:#1e1b4b; color:#a5b4fc; }
.tag-code    { background:#1c1917; color:#d6d3d1; }
.tag-multi   { background:#4a1d96; color:#e9d5ff; }

/* Source citations */
.src-box { background:rgba(108,99,255,.1); border-left:3px solid #6C63FF;
           padding:8px 12px; border-radius:4px; font-size:.82rem; margin-top:6px; }

/* Status dots */
.dot-green { display:inline-block; width:8px; height:8px;
             border-radius:50%; background:#22c55e; margin-right:4px; }
.dot-red   { display:inline-block; width:8px; height:8px;
             border-radius:50%; background:#ef4444; margin-right:4px; }
.dot-yellow{ display:inline-block; width:8px; height:8px;
             border-radius:50%; background:#f59e0b; margin-right:4px; }

/* Model button active */
div[data-testid="stButton"] > button[kind="primary"] {
    border-left: 3px solid #6C63FF !important;
}
</style>
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar():
    with st.sidebar:
        st.markdown("## 🤖 RAG Chatbot")
        st.markdown("*Local-First · Wiki-Powered · Agentic*")

        # Ollama status indicator
        _render_ollama_status()
        st.divider()

        # Mode selector
        st.markdown("### ⚙️ Mode")
        _render_mode_selector()
        st.divider()

        # Model selector
        st.markdown("### 🧠 Model")
        _render_model_selector()
        st.divider()

        # Session controls
        _render_session_controls()
        st.divider()

        # Quick stats
        _render_quick_stats()
        st.divider()

        # Navigation
        _render_nav()


def _render_ollama_status():
    try:
        from ollama_utils import ping_ollama, list_local_models
        running = ping_ollama(timeout=1.5)
        if running:
            models = list_local_models()
            st.markdown(
                f'<span class="dot-green"></span>**Ollama** — {len(models)} model(s) loaded',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<span class="dot-red"></span>**Ollama** not running — local models unavailable',
                unsafe_allow_html=True,
            )
    except Exception:
        st.markdown('<span class="dot-yellow"></span>Ollama status unknown', unsafe_allow_html=True)


def _render_mode_selector():
    mode_labels = {k: f"{v['icon']} {v['label']}" for k, v in RAG_MODES.items()}
    current = st.session_state.get("selected_mode", "rag")
    keys = list(mode_labels.keys())
    idx = keys.index(current) if current in keys else 0
    mode = st.radio(
        "Mode", options=keys, format_func=lambda k: mode_labels[k],
        index=idx, label_visibility="collapsed",
    )
    st.session_state.selected_mode = mode
    st.caption(RAG_MODES[mode]["desc"])

    # Memory toggle
    if mode in ("rag", "chat"):
        st.session_state.memory_enabled = st.checkbox(
            "🧠 Include conversation memory", value=st.session_state.get("memory_enabled", True)
        )


@st.cache_data(ttl=10, show_spinner=False)
def _get_ollama_available_ids():
    try:
        from ollama_utils import get_available_ollama_ids
        return get_available_ollama_ids()
    except Exception:
        return set()


def _render_model_selector():
    current = st.session_state.get("selected_model", LOCAL_MODELS[0].id)
    ollama_ids = _get_ollama_available_ids()

    with st.expander("🖥️ Local (Ollama)", expanded=True):
        for m in LOCAL_MODELS:
            is_sel = m.id == current
            available = bool(ollama_ids) and (m.id in ollama_ids or m.id.split(":")[0] in ollama_ids)
            status = "✅ " if is_sel else ("" if not ollama_ids else ("" if available else "⬇️ "))
            label = f"{status}{m.label}"
            col1, col2 = st.columns([4, 1])
            with col1:
                if st.button(label, key=f"m_{m.id}", use_container_width=True,
                             type="primary" if is_sel else "secondary"):
                    st.session_state.selected_model = m.id
                    st.rerun()
            with col2:
                tag_label = m.tags[0] if m.tags else ""
                css = {"Fast": "fast", "Tiny": "fast", "Balanced": "balance",
                       "Reasoning": "reason", "Code": "code", "Multilingual": "multi"}.get(tag_label, "local")
                st.markdown(f'<span class="tag tag-{css}">{tag_label}</span>', unsafe_allow_html=True)

    with st.expander("☁️ Cloud", expanded=False):
        for m in CLOUD_MODELS:
            is_sel = m.id == current
            key_ok = has_api_key(m.provider)
            status = "✅ " if is_sel else ("" if key_ok else "🔑 ")
            label = f"{status}{m.label}"
            if st.button(label, key=f"m_{m.id}", use_container_width=True,
                         type="primary" if is_sel else "secondary",
                         disabled=not key_ok):
                st.session_state.selected_model = m.id
                st.rerun()
            if not key_ok:
                st.caption(f"  Add {m.provider.title()} key in Settings")


def _render_session_controls():
    st.markdown("### 💬 Session")
    sid = st.session_state.get("session_id", "")
    st.caption(f"ID: `{sid[-12:]}`")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("💾 Save", use_container_width=True, help="Save current chat"):
            _save_current_session()
    with col2:
        if st.button("🆕 New", use_container_width=True, help="Start new chat"):
            _save_current_session()
            from memory import new_session_id
            st.session_state.session_id = new_session_id()
            st.session_state.messages = []
            st.rerun()

    # Load previous sessions
    with st.expander("📂 Load session", expanded=False):
        try:
            from memory import list_sessions
            sessions = list_sessions()[:8]
            if not sessions:
                st.caption("No saved sessions")
            for s in sessions:
                label = f"{s['updated_at']} — {s['preview'][:30]}"
                if st.button(label, key=f"sess_{s['session_id']}", use_container_width=True):
                    _load_session(s["session_id"])
        except Exception as e:
            st.caption(f"Sessions unavailable: {e}")

    # Export chat
    if st.session_state.get("messages"):
        with st.expander("📤 Export chat", expanded=False):
            fmt = st.radio("Format", ["Markdown", "JSON"], horizontal=True, key="export_fmt")
            if st.button("Download", use_container_width=True):
                _trigger_export(fmt)


def _save_current_session():
    try:
        from memory import save_session
        msgs = st.session_state.get("messages", [])
        sid = st.session_state.get("session_id", "unknown")
        save_session(sid, msgs, metadata={"model": st.session_state.get("selected_model")})
    except Exception as e:
        logger_warn(f"save session: {e}")


def _load_session(session_id: str):
    try:
        from memory import load_session
        data = load_session(session_id)
        if data:
            st.session_state.session_id = session_id
            st.session_state.messages = data.get("messages", [])
            show_success(f"Session loaded: {session_id[-12:]}")
            st.rerun()
    except Exception as e:
        show_error(f"Load session failed: {e}")


def _trigger_export(fmt: str):
    try:
        from memory import export_chat_markdown, export_chat_json
        msgs = st.session_state.get("messages", [])
        sid = st.session_state.get("session_id", "session")
        if fmt == "Markdown":
            content = export_chat_markdown(msgs, sid)
            fname = f"{sid[-12:]}_chat.md"
            mime = "text/markdown"
        else:
            content = export_chat_json(msgs)
            fname = f"{sid[-12:]}_chat.json"
            mime = "application/json"
        st.download_button("⬇️ Download", data=content, file_name=fname, mime=mime)
    except Exception as e:
        show_error(f"Export failed: {e}")


def _render_quick_stats():
    st.markdown("### 📊 Quick Stats")
    try:
        from document_processor import collection_stats, list_documents
        stats = collection_stats()
        docs = list_documents()
        col1, col2 = st.columns(2)
        col1.metric("Docs", len(docs))
        col2.metric("Chunks", stats.get("total_chunks", 0))
    except Exception:
        st.caption("Stats unavailable")
    n = len(st.session_state.get("analytics", {}).get("queries", []))
    st.caption(f"Queries this session: **{n}**")


def _render_nav():
    st.markdown("### 🗂️ Navigation")
    nav = {
        "💬 Chat": "chat",
        "📁 Documents": "documents",
        "📚 Wiki": "wiki",
        "📊 Analytics": "analytics",
        "⚙️ Settings": "settings",
    }
    cur = st.session_state.get("current_page", "chat")
    for label, key in nav.items():
        if st.button(label, key=f"nav_{key}", use_container_width=True,
                     type="primary" if cur == key else "secondary"):
            st.session_state.current_page = key
            st.rerun()

    st.divider()
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()


def logger_warn(msg):
    import logging
    logging.getLogger("rag_chatbot").warning(msg)


# ── Chat page ─────────────────────────────────────────────────────────────────

def render_chat():
    mode = st.session_state.get("selected_mode", "rag")
    model_id = st.session_state.get("selected_model", LOCAL_MODELS[0].id)
    model_cfg = get_model(model_id)
    mode_info = RAG_MODES.get(mode, {})

    # Header
    col_h, col_opt = st.columns([5, 1])
    with col_h:
        provider = model_cfg.provider if model_cfg else "?"
        badge = "🖥️ Local" if provider == "ollama" else "☁️ Cloud"
        st.markdown(f"## {mode_info.get('icon','💬')} {mode_info.get('label','Chat')}")
        st.caption(f"**{model_cfg.label if model_cfg else model_id}** · {badge} · Mode: {mode_info.get('label','?')}")
    with col_opt:
        st.session_state.show_sources = st.checkbox(
            "Sources", value=st.session_state.get("show_sources", True), key="src_toggle"
        )

    # Chat history
    messages = st.session_state.get("messages", [])
    for i, msg in enumerate(messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources") and st.session_state.get("show_sources"):
                st.markdown(
                    f'<div class="src-box">{msg["sources"]}</div>',
                    unsafe_allow_html=True,
                )
            if msg["role"] == "assistant":
                _render_msg_actions(i, msg["content"])

    # Input
    if prompt := st.chat_input(f"{mode_info.get('icon','💬')} {mode_info.get('label','Ask anything')}…"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            _handle_query(prompt, model_id, mode, model_cfg)
        # Auto-save session every 5 messages
        if len(st.session_state.messages) % 5 == 0:
            _save_current_session()


def _handle_query(prompt, model_id, mode, model_cfg):
    t0 = time.perf_counter()
    sources_text = ""
    full_text = ""

    if model_cfg is None:
        st.error("❌ Selected model not found.")
        return

    if model_cfg.requires_key and not has_api_key(model_cfg.provider):
        st.error(f"🔑 **{model_cfg.provider.title()} API key required.** Go to **Settings** to add it.")
        return

    response_box = st.empty()

    try:
        if mode == "agent":
            from agents import run_agent
            for chunk in run_agent(prompt, model_id):
                full_text += chunk
                response_box.markdown(full_text + "▌")
            response_box.markdown(full_text)

        elif mode == "wiki":
            from wiki_engine import search_wiki
            wiki_docs = search_wiki(prompt, n_results=5)
            if wiki_docs:
                context = "\n\n---\n\n".join(d["text"] for d in wiki_docs[:5])
                sources_text = "\n".join(
                    f"- 📄 {d.get('metadata', {}).get('title', 'Wiki page')} (score: {d.get('score', '?')})"
                    for d in wiki_docs
                )
                from rag_core import build_rag_messages, build_llm
                from langchain_core.messages import HumanMessage, SystemMessage
                msgs_raw = build_rag_messages(prompt, context)
                lc_msgs = [
                    (SystemMessage if m["role"] == "system" else HumanMessage)(content=m["content"])
                    for m in msgs_raw
                ]
                llm = build_llm(model_cfg, streaming=True)
                for chunk in llm.stream(lc_msgs):
                    token = chunk.content if hasattr(chunk, "content") else str(chunk)
                    full_text += token
                    response_box.markdown(full_text + "▌")
            else:
                full_text = (
                    "📚 No relevant wiki pages found yet.\n\n"
                    "Upload documents on the **Documents** page and enable **Compile LLM Wiki** to build your knowledge base."
                )
            response_box.markdown(full_text)

        else:  # rag / chat
            from rag_core import run_rag
            history = [{"role": m["role"], "content": m["content"]}
                       for m in st.session_state.get("messages", [])[:-1]]

            # Build memory context
            memory_ctx = ""
            if st.session_state.get("memory_enabled") and len(history) >= 2:
                from memory import build_memory_context
                memory_ctx = build_memory_context(history, max_turns=6)

            gen = run_rag(prompt, model_id, history=history, mode=mode, memory_context=memory_ctx)
            rag_resp = None
            try:
                while True:
                    token = next(gen)
                    full_text += token
                    response_box.markdown(full_text + "▌")
            except StopIteration as e:
                rag_resp = e.value
            response_box.markdown(full_text)
            if rag_resp:
                sources_text = rag_resp.sources_text

    except Exception as e:
        full_text = (
            f"❌ **Error:** {e}\n\n"
            "**Common fixes:**\n"
            "- For local models: ensure Ollama is running (`ollama serve`)\n"
            "- For cloud models: add your API key in **Settings**\n"
            "- Try a different model from the sidebar"
        )
        response_box.markdown(full_text)

    # Show sources
    if sources_text and st.session_state.get("show_sources"):
        st.markdown(f'<div class="src-box">{sources_text}</div>', unsafe_allow_html=True)

    # Save message
    st.session_state.messages.append({
        "role": "assistant",
        "content": full_text,
        "sources": sources_text,
        "timestamp": datetime.utcnow().isoformat(),
    })

    # Analytics
    latency_ms = (time.perf_counter() - t0) * 1000
    if model_cfg:
        rec = record_query(
            query=prompt, model_id=model_id, provider=model_cfg.provider,
            mode=mode, response_tokens=estimate_tokens(full_text), latency_ms=latency_ms,
        )
        append_query_record(rec)


def _render_msg_actions(idx: int, content: str):
    """Feedback + copy buttons below each assistant message."""
    fb = st.session_state.get("feedback", {})
    current_fb = fb.get(f"fb_{idx}")
    c1, c2, c3, _ = st.columns([1, 1, 2, 6])
    with c1:
        if st.button("👍", key=f"up_{idx}", type="primary" if current_fb == "positive" else "secondary"):
            st.session_state.feedback[f"fb_{idx}"] = "positive"
    with c2:
        if st.button("👎", key=f"dn_{idx}", type="primary" if current_fb == "negative" else "secondary"):
            st.session_state.feedback[f"fb_{idx}"] = "negative"
    with c3:
        st.download_button(
            "📋 Copy", data=content, file_name=f"response_{idx}.md",
            mime="text/markdown", key=f"copy_{idx}",
        )


# ── Documents page ────────────────────────────────────────────────────────────

def render_documents():
    st.header("📁 Document Management")

    # Upload section
    with st.container(border=True):
        st.subheader("⬆️ Upload Documents")
        from config import SUPPORTED_EXTENSIONS
        ext_list = ", ".join(SUPPORTED_EXTENSIONS.keys())
        uploaded = st.file_uploader(
            f"Supported: {ext_list}",
            accept_multiple_files=True,
            type=[e.lstrip(".") for e in SUPPORTED_EXTENSIONS],
        )

        col_opt1, col_opt2 = st.columns(2)
        with col_opt1:
            compile_wiki = st.checkbox("🧠 Compile LLM Wiki after ingestion", value=True)
        with col_opt2:
            wiki_model_id = st.selectbox(
                "Wiki model",
                options=[m.id for m in ALL_MODELS],
                format_func=lambda mid: next((m.label for m in ALL_MODELS if m.id == mid), mid),
                key="wiki_model_select",
            ) if compile_wiki else None

        cs_col, co_col = st.columns(2)
        with cs_col:
            chunk_size = st.number_input("Chunk size", 200, 3000,
                                          st.session_state.get("chunk_size", 1000), 100)
        with co_col:
            chunk_overlap = st.number_input("Overlap", 0, 500,
                                             st.session_state.get("chunk_overlap", 200), 50)

        if uploaded and st.button("🚀 Ingest All", type="primary", use_container_width=True):
            _ingest_files(uploaded, compile_wiki, wiki_model_id, chunk_size, chunk_overlap)

    st.divider()

    # Document list
    st.subheader("📋 Indexed Documents")
    try:
        from document_processor import list_documents, delete_document, collection_stats
        stats = collection_stats()
        docs = list_documents()

        if not docs:
            st.info("No documents yet. Upload files above to start building your knowledge base.")
            _render_upload_hints()
        else:
            st.caption(f"**{len(docs)} documents** · **{stats.get('total_chunks',0):,} chunks** in vector DB")
            # Search filter
            filter_text = st.text_input("🔍 Filter documents", placeholder="Type to filter…", label_visibility="collapsed")
            filtered = [d for d in docs if not filter_text or filter_text.lower() in d["filename"].lower()]

            for doc in filtered:
                with st.container(border=True):
                    col_info, col_del = st.columns([5, 1])
                    with col_info:
                        ext = doc["filename"].rsplit(".", 1)[-1].upper() if "." in doc["filename"] else "?"
                        st.markdown(f"**📄 {doc['filename']}** `{ext}`")
                        size_str = ""
                        if doc.get("file_size_bytes"):
                            from utils import human_size
                            size_str = f" · {human_size(doc['file_size_bytes'])}"
                        st.caption(
                            f"Chunks: **{doc.get('chunk_count','?')}**{size_str} · "
                            f"Ingested: {doc.get('ingested_at','')[:10]}"
                        )
                    with col_del:
                        if st.button("🗑️", key=f"del_{doc['filename']}", help="Delete"):
                            n = delete_document(doc["filename"])
                            from wiki_engine import delete_wiki_pages_for_source
                            delete_wiki_pages_for_source(doc["filename"])
                            show_success(f"Deleted `{doc['filename']}` ({n} chunks)")
                            st.rerun()
    except Exception as e:
        show_error(f"Document list unavailable: {e}")


def _ingest_files(uploaded, compile_wiki, wiki_model_id, chunk_size, chunk_overlap):
    from document_processor import ingest_file
    for uf in uploaded:
        with st.expander(f"📄 {uf.name}", expanded=True):
            prog = st.progress(0.0)
            status = st.empty()

            def update(frac, msg, _p=prog, _s=status):
                _p.progress(frac)
                _s.text(msg)

            try:
                result = ingest_file(uf, chunk_size=chunk_size,
                                     chunk_overlap=chunk_overlap, progress_callback=update)
                show_success(
                    f"✅ `{result['filename']}` — **{result['num_chunks']} chunks** "
                    f"({result['file_size']})"
                )

                if compile_wiki and wiki_model_id:
                    status.text("Compiling wiki…")
                    from document_processor import get_or_create_collection
                    col = get_or_create_collection()
                    if col:
                        raw = col.get(where={"source": result["filename"]},
                                      include=["documents", "metadatas"])
                        chunks = [
                            {"text": t, "metadata": m}
                            for t, m in zip(raw.get("documents", []), raw.get("metadatas", []))
                        ]
                        from wiki_engine import compile_wiki_for_document
                        wiki_pages = compile_wiki_for_document(
                            chunks, result["filename"], wiki_model_id,
                            progress_callback=update,
                        )
                        if wiki_pages:
                            st.info(f"📚 Compiled **{len(wiki_pages)} wiki pages** for `{result['filename']}`")
                        else:
                            st.caption("Wiki compilation produced no pages (model may be unavailable)")
            except Exception as e:
                show_error(f"Ingestion failed: {e}")
            finally:
                prog.empty()
                status.empty()


def _render_upload_hints():
    with st.expander("💡 Getting started"):
        st.markdown("""
**To use RAG Mode:**
1. Upload any PDF, DOCX, PPTX, XLSX, TXT, or image file above.
2. Optionally enable **Compile LLM Wiki** to auto-extract concepts.
3. Go to **Chat** and select **RAG Mode** — the chatbot will search your documents.

**For best results:**
- Use PDFs or Word docs with clear text (not scanned images without OCR).
- Larger documents get chunked automatically — tune chunk size in Settings.
- Enable wiki compilation for richer, more structured answers.
        """)


# ── Wiki page ─────────────────────────────────────────────────────────────────

def render_wiki():
    st.header("📚 Knowledge Wiki")

    try:
        from wiki_engine import list_wiki_pages, read_wiki_page, wiki_stats, search_wiki
        stats = wiki_stats()

        col1, col2, col3 = st.columns(3)
        col1.metric("Wiki Pages", stats.get("page_count", 0))
        col2.metric("Wiki Vectors", stats.get("vector_count", 0))
        col3.metric("Status", "✅ Active" if stats.get("page_count", 0) > 0 else "⚠️ Empty")

        if stats.get("page_count", 0) == 0:
            st.info(
                "No wiki pages yet. Upload documents on the **Documents** page and enable "
                "**Compile LLM Wiki** to auto-generate a structured knowledge base."
            )
            return

        # Tabs: Search / Browse / Index
        tab_search, tab_browse, tab_index = st.tabs(["🔍 Search", "📖 Browse", "📑 Index"])

        with tab_search:
            q = st.text_input("Search wiki", placeholder="Enter a concept, term, or question…")
            if q:
                results = search_wiki(q, n_results=8)
                if results:
                    st.caption(f"{len(results)} results for **{q}**")
                    for r in results:
                        meta = r.get("metadata", {})
                        title = meta.get("title", "Untitled")
                        score = r.get("score", 0)
                        score_badge = "🟢" if score > 0.7 else ("🟡" if score > 0.4 else "🔴")
                        with st.expander(f"{score_badge} {title} ({score:.2f})"):
                            st.markdown(r["text"])
                            src = meta.get("source_files", [])
                            tags = meta.get("tags", [])
                            if src:
                                st.caption(f"From: {', '.join(src)}")
                            if tags:
                                st.caption(f"Tags: {', '.join(tags)}")
                else:
                    st.info(f"No results for '{q}'. Try different keywords.")

        with tab_browse:
            pages = list_wiki_pages()
            filter_t = st.text_input("Filter pages", placeholder="Filter by title…", key="wiki_filter")
            filtered = [p for p in pages if not filter_t or filter_t.lower() in p["title"].lower()]

            for page in filtered:
                with st.expander(f"📄 {page['title']}", expanded=False):
                    content = read_wiki_page(page["slug"])
                    if content:
                        st.markdown(content)
                        st.download_button(
                            "⬇️ Download .md", data=content,
                            file_name=f"{page['slug']}.md", mime="text/markdown",
                            key=f"dl_wiki_{page['slug']}",
                        )
                    st.caption(f"Modified: {page['modified'][:10]}")

        with tab_index:
            index_path = __import__("config").WIKI_DIR / "index.md"
            if index_path.exists():
                st.markdown(index_path.read_text())
            else:
                st.info("Index not generated yet.")

    except Exception as e:
        show_error(f"Wiki unavailable: {e}")


# ── Analytics page ────────────────────────────────────────────────────────────

def render_analytics():
    from analytics import render_analytics as _render
    _render()


# ── Settings page ─────────────────────────────────────────────────────────────

def render_settings():
    st.header("⚙️ Settings")

    tab_keys, tab_ollama, tab_embed, tab_chunk, tab_tools, tab_system = st.tabs([
        "🔑 API Keys", "🖥️ Ollama", "🧩 Embeddings", "✂️ Chunking", "🌐 Tools", "ℹ️ System"
    ])

    with tab_keys:
        st.subheader("Cloud LLM API Keys")
        st.caption("Keys are saved to `.env` in the project directory and loaded on restart.")
        import os
        for provider, env_var in API_KEY_ENV_VARS.items():
            cur = os.getenv(env_var, "")
            icon = "✅" if cur else "❌"
            new_val = st.text_input(
                f"{icon} {provider.title()} — `{env_var}`",
                value=cur, type="password",
                placeholder=f"Enter {provider.title()} API key…",
                key=f"key_{provider}",
            )
            if new_val != cur:
                _save_env(env_var, new_val)
                os.environ[env_var] = new_val
                show_success(f"{provider.title()} key updated")

    with tab_ollama:
        st.subheader("Ollama Configuration")
        import os
        cur_url = os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL)
        new_url = st.text_input("Ollama Base URL", value=cur_url)
        if new_url != cur_url:
            _save_env("OLLAMA_BASE_URL", new_url)
            os.environ["OLLAMA_BASE_URL"] = new_url
            show_success("Ollama URL updated — restart the app to apply.")

        st.divider()
        st.subheader("Available Models")
        try:
            from ollama_utils import ollama_status, model_size_gb
            status = ollama_status()
            if status["running"]:
                st.success(f"✅ Ollama running at `{cur_url}`")
                models = status["available_models"]
                if models:
                    import pandas as pd
                    df = pd.DataFrame([
                        {"Name": m.get("name",""), "Size (GB)": model_size_gb(m),
                         "Modified": str(m.get("modified_at",""))[:10]}
                        for m in models
                    ])
                    st.dataframe(df, use_container_width=True, hide_index=True)
                else:
                    st.warning("Ollama is running but no models are downloaded.")
                    st.code("ollama pull phi4\nollama pull llama3.2\nollama pull gemma2")
            else:
                st.error(status.get("install_hint", "Ollama not reachable"))
        except Exception as e:
            st.warning(f"Could not query Ollama: {e}")

    with tab_embed:
        st.subheader("Embedding Model")
        from config import EMBEDDING_OPTIONS
        opts = [e.label for e in EMBEDDING_OPTIONS]
        cur_label = st.session_state.get("embedding_label", opts[0])
        sel = st.selectbox("Active embedding model", opts,
                           index=opts.index(cur_label) if cur_label in opts else 0)
        st.session_state.embedding_label = sel

        st.info(
            "**ChromaDB ONNX MiniLM** (default) runs fully offline — no API key needed. "
            "Falls back to TF-IDF if ONNX is unavailable. "
            "OpenAI embedding requires an API key."
        )
        if st.button("🔄 Reset embedding cache", use_container_width=True):
            import document_processor as dp
            dp._EMBEDDING_FN = None
            show_success("Embedding function cache cleared — will reinitialize on next query.")

    with tab_chunk:
        st.subheader("Chunking Settings")
        st.caption("Applied to new ingestions. Existing chunks are not re-chunked.")
        chunk_size = st.slider("Chunk size (chars)", 200, 3000,
                                st.session_state.get("chunk_size", 1000), 100)
        chunk_overlap = st.slider("Overlap (chars)", 0, 800,
                                   st.session_state.get("chunk_overlap", 200), 50)
        st.session_state.chunk_size = chunk_size
        st.session_state.chunk_overlap = chunk_overlap
        st.caption(f"Effective: **{chunk_size} chars** per chunk, **{chunk_overlap} char** overlap")

    with tab_tools:
        st.subheader("Agent Tools")
        import os
        tv_key = os.getenv("TAVILY_API_KEY", "")
        new_tv = st.text_input(
            f"{'✅' if tv_key else '❌'} Tavily API Key (web search)",
            value=tv_key, type="password", placeholder="tvly-…",
        )
        if new_tv != tv_key:
            _save_env("TAVILY_API_KEY", new_tv)
            os.environ["TAVILY_API_KEY"] = new_tv
            show_success("Tavily key updated")
        st.caption(
            "Tavily enables real-time web search in Agent Mode. "
            "Get a free key at [tavily.com](https://tavily.com)."
        )

    with tab_system:
        st.subheader("System Information")
        import sys
        col1, col2, col3 = st.columns(3)
        col1.info(f"Python {sys.version[:6]}")
        try:
            import streamlit as _st
            col2.info(f"Streamlit {_st.__version__}")
        except Exception:
            pass
        try:
            import chromadb as _ch
            col3.info(f"ChromaDB {_ch.__version__}")
        except Exception:
            pass

        st.divider()
        try:
            from document_processor import collection_stats, list_documents
            from wiki_engine import wiki_stats
            from memory import list_sessions, MEMORY_DIR
            docs = list_documents()
            stats = collection_stats()
            ws = wiki_stats()
            sessions = list_sessions()

            col_a, col_b, col_c, col_d = st.columns(4)
            col_a.metric("Documents", len(docs))
            col_b.metric("Chunks", stats.get("total_chunks", 0))
            col_c.metric("Wiki pages", ws.get("page_count", 0))
            col_d.metric("Saved sessions", len(sessions))

            st.success(f"Vector DB: {stats['status']} · Memory dir: `{MEMORY_DIR}`")
        except Exception as e:
            st.warning(f"System stats unavailable: {e}")

        st.divider()
        st.subheader("🗑️ Danger Zone")
        col_da, col_db = st.columns(2)
        with col_da:
            if st.button("Clear All Chat Sessions", use_container_width=True):
                try:
                    from memory import list_sessions, delete_session
                    for s in list_sessions():
                        delete_session(s["session_id"])
                    show_success("All sessions deleted.")
                except Exception as e:
                    show_error(str(e))
        with col_db:
            if st.button("🔴 Reset Vector DB", use_container_width=True,
                         help="Deletes all indexed documents and wiki vectors!"):
                st.warning("⚠️ This will delete ALL indexed documents and wiki pages. Use the Documents page to delete individual files instead.")


def _save_env(key: str, value: str):
    from pathlib import Path
    env_path = Path(__file__).parent / ".env"
    lines = env_path.read_text().splitlines() if env_path.exists() else []
    updated = False
    for i, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[i] = f"{key}={value}"
            updated = True
            break
    if not updated:
        lines.append(f"{key}={value}")
    env_path.write_text("\n".join(lines) + "\n")


# ── Router ────────────────────────────────────────────────────────────────────

def main():
    render_sidebar()
    page = st.session_state.get("current_page", "chat")
    {
        "chat": render_chat,
        "documents": render_documents,
        "wiki": render_wiki,
        "analytics": render_analytics,
        "settings": render_settings,
    }.get(page, render_chat)()


if __name__ == "__main__":
    main()
