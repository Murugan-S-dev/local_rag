"""
app.py — Main Streamlit entry point for the RAG Chatbot.

Pages:
  - 💬 Chat       — RAG / Wiki / Agent / Chat modes
  - 📁 Documents  — Upload, manage, and inspect ingested files
  - 📚 Wiki       — Browse compiled knowledge wiki pages
  - 📊 Analytics  — Usage trends, model distribution, cost tracking
  - ⚙️ Settings   — API keys, embedding model, chunking params

Run: streamlit run app.py
"""

from __future__ import annotations

import time

import streamlit as st

from config import (
    ALL_MODELS,
    LOCAL_MODELS,
    CLOUD_MODELS,
    RAG_MODES,
    SESSION_DEFAULTS,
    API_KEY_ENV_VARS,
    OLLAMA_BASE_URL,
    get_model,
    has_api_key,
    get_api_key,
)
from utils import init_session_defaults, show_error, show_success, show_warning, record_query, append_query_record

# ---------------------------------------------------------------------------
# Page config (must be first Streamlit call)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="RAG Chatbot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Init session state
# ---------------------------------------------------------------------------
init_session_defaults(SESSION_DEFAULTS)

# ---------------------------------------------------------------------------
# Custom CSS — minimal, on top of the dark theme
# ---------------------------------------------------------------------------
st.markdown("""
<style>
.rag-tag {
    display: inline-block;
    padding: 1px 7px;
    border-radius: 99px;
    font-size: 0.68rem;
    font-weight: 600;
    margin-left: 4px;
    vertical-align: middle;
}
.tag-local   { background: #065f46; color: #6ee7b7; }
.tag-fast    { background: #1e3a5f; color: #93c5fd; }
.tag-cloud   { background: #4c1d95; color: #c4b5fd; }
.tag-best    { background: #7c2d12; color: #fdba74; }
.tag-balance { background: #134e4a; color: #5eead4; }
.tag-reason  { background: #1e1b4b; color: #a5b4fc; }
.source-box {
    background: rgba(108,99,255,0.08);
    border-left: 3px solid #6C63FF;
    padding: 8px 12px;
    border-radius: 4px;
    font-size: 0.82rem;
    margin-top: 8px;
}
.wiki-card {
    background: rgba(255,255,255,0.04);
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 8px;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

def render_sidebar():
    with st.sidebar:
        st.markdown("## 🤖 RAG Chatbot")
        st.markdown("*Local-First · Wiki-Powered · Agentic*")
        st.divider()

        # --- Mode selector ---
        st.markdown("### Mode")
        mode_labels = {k: f"{v['icon']} {v['label']}" for k, v in RAG_MODES.items()}
        current_mode = st.session_state.get("selected_mode", "rag")
        mode_keys = list(mode_labels.keys())
        mode_index = mode_keys.index(current_mode) if current_mode in mode_keys else 0
        selected_mode = st.radio(
            "Mode",
            options=mode_keys,
            format_func=lambda k: mode_labels[k],
            index=mode_index,
            label_visibility="collapsed",
        )
        st.session_state.selected_mode = selected_mode
        st.caption(RAG_MODES[selected_mode]["desc"])
        st.divider()

        # --- Model selector ---
        st.markdown("### Model")
        _render_model_selector()
        st.divider()

        # --- Quick stats ---
        _render_quick_stats()
        st.divider()

        # --- Navigation ---
        st.markdown("### Navigation")
        pages = {
            "💬 Chat": "chat",
            "📁 Documents": "documents",
            "📚 Wiki": "wiki",
            "📊 Analytics": "analytics",
            "⚙️ Settings": "settings",
        }
        if "current_page" not in st.session_state:
            st.session_state.current_page = "chat"

        for label, page_key in pages.items():
            if st.button(label, use_container_width=True,
                         type="primary" if st.session_state.current_page == page_key else "secondary"):
                st.session_state.current_page = page_key
                st.rerun()

        st.divider()
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()


def _render_model_selector():
    current_model_id = st.session_state.get("selected_model", LOCAL_MODELS[0].id)

    st.markdown("**Local Models (Ollama)**")
    for m in LOCAL_MODELS:
        is_selected = m.id == current_model_id
        tag_html = " ".join(f'<span class="rag-tag tag-{_tag_css(t)}">{t}</span>' for t in m.tags)
        prefix = "✅ " if is_selected else ""
        btn_label = f"{prefix}{m.label}"
        if st.button(btn_label, key=f"model_{m.id}", use_container_width=True,
                     type="primary" if is_selected else "secondary"):
            st.session_state.selected_model = m.id
            st.rerun()

    st.markdown("**Cloud Models**")
    for m in CLOUD_MODELS:
        is_selected = m.id == current_model_id
        key_ok = has_api_key(m.provider) if m.requires_key else True
        prefix = "✅ " if is_selected else ("🔑 " if not key_ok else "")
        btn_label = f"{prefix}{m.label}"
        if st.button(btn_label, key=f"model_{m.id}", use_container_width=True,
                     type="primary" if is_selected else "secondary",
                     disabled=not key_ok):
            st.session_state.selected_model = m.id
            st.rerun()
        if not key_ok:
            st.caption(f"⚙️ Add {m.provider.title()} key in Settings")


def _tag_css(tag: str) -> str:
    mapping = {
        "Local": "local", "Fast": "fast", "Cloud": "cloud",
        "Best Quality": "best", "Balanced": "balance", "Reasoning": "reason",
    }
    return mapping.get(tag, "local")


def _render_quick_stats():
    st.markdown("### Quick Stats")
    try:
        from document_processor import collection_stats, list_documents
        stats = collection_stats()
        docs = list_documents()
        col1, col2 = st.columns(2)
        col1.metric("Docs", len(docs))
        col2.metric("Chunks", stats.get("total_chunks", 0))
    except Exception:
        st.caption("Stats unavailable")
    n_queries = len(st.session_state.get("analytics", {}).get("queries", []))
    st.caption(f"Session queries: {n_queries}")


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def render_chat_page():
    mode = st.session_state.selected_mode
    model_id = st.session_state.selected_model
    model_cfg = get_model(model_id)
    mode_info = RAG_MODES.get(mode, {})

    st.header(f"{mode_info.get('icon', '💬')} {mode_info.get('label', 'Chat')}")
    if model_cfg:
        provider_badge = "🖥️ Local" if model_cfg.provider == "ollama" else "☁️ Cloud"
        st.caption(f"Model: **{model_cfg.label}** · {provider_badge} · Mode: **{mode_info.get('label', mode)}**")

    # Chat history
    for i, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander("📎 Sources", expanded=False):
                    st.markdown(f'<div class="source-box">{msg["sources"]}</div>', unsafe_allow_html=True)
            if msg["role"] == "assistant":
                _render_feedback(i)

    # Input
    if prompt := st.chat_input(f"Ask anything ({mode_info.get('label', 'Chat')} mode)..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            _handle_query(prompt, model_id, mode, model_cfg)


def _handle_query(prompt: str, model_id: str, mode: str, model_cfg):
    t0 = time.perf_counter()
    sources_text = ""

    if model_cfg is None:
        st.error("Selected model not found.")
        return

    # Check API key for cloud models
    if model_cfg.requires_key and not has_api_key(model_cfg.provider):
        st.error(f"🔑 {model_cfg.provider.title()} API key required. Go to **Settings** to add it.")
        return

    try:
        if mode == "agent":
            # Agent mode
            full_text = ""
            response_container = st.empty()
            from agents import run_agent
            for chunk in run_agent(prompt, model_id):
                full_text += chunk
                response_container.markdown(full_text + "▌")
            response_container.markdown(full_text)

        elif mode in ("rag", "wiki", "chat"):
            # Streaming RAG / Wiki / Chat
            full_text = ""
            response_container = st.empty()

            if mode == "wiki":
                # Use wiki retrieval
                from wiki_engine import search_wiki
                wiki_docs = search_wiki(prompt, n_results=5)
                if wiki_docs:
                    context_parts = [d["text"] for d in wiki_docs]
                    sources_text = "\n".join(
                        f"- {d.get('metadata', {}).get('title', 'Wiki page')} (score: {d.get('score', '?')})"
                        for d in wiki_docs
                    )
                    # Inject wiki context into RAG pipeline
                    from rag_core import build_rag_messages, build_llm
                    from langchain_core.messages import HumanMessage, SystemMessage
                    context = "\n\n---\n\n".join(context_parts[:5])
                    messages_raw = build_rag_messages(prompt, context)
                    lc_messages = []
                    for m in messages_raw:
                        if m["role"] == "system":
                            lc_messages.append(SystemMessage(content=m["content"]))
                        else:
                            lc_messages.append(HumanMessage(content=m["content"]))
                    llm = build_llm(model_cfg, streaming=True)
                    for chunk in llm.stream(lc_messages):
                        token = chunk.content if hasattr(chunk, "content") else str(chunk)
                        full_text += token
                        response_container.markdown(full_text + "▌")
                else:
                    full_text = "No relevant wiki pages found. Try uploading and processing documents first, then wiki pages will be compiled automatically."
                    sources_text = ""
                response_container.markdown(full_text)

            else:
                # RAG or Chat mode — use run_rag generator
                from rag_core import run_rag
                history = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.messages[:-1]
                ]
                gen = run_rag(prompt, model_id, history=history, mode=mode)
                rag_response = None
                try:
                    while True:
                        token = next(gen)
                        full_text += token
                        response_container.markdown(full_text + "▌")
                except StopIteration as e:
                    rag_response = e.value
                response_container.markdown(full_text)
                if rag_response:
                    sources_text = rag_response.sources_text

        else:
            full_text = "Unknown mode."
            st.markdown(full_text)

    except Exception as e:
        full_text = f"❌ Error: {e}\n\nCheck that the selected model is available and any required API keys are set in **Settings**."
        st.error(full_text)

    # Show sources
    if sources_text:
        with st.expander("📎 Sources", expanded=False):
            st.markdown(f'<div class="source-box">{sources_text}</div>', unsafe_allow_html=True)

    # Save to history
    st.session_state.messages.append({
        "role": "assistant",
        "content": full_text,
        "sources": sources_text,
    })

    # Record analytics
    latency_ms = (time.perf_counter() - t0) * 1000
    from utils import estimate_tokens
    record = record_query(
        query=prompt,
        model_id=model_id,
        provider=model_cfg.provider if model_cfg else "unknown",
        mode=mode,
        response_tokens=estimate_tokens(full_text),
        latency_ms=latency_ms,
    )
    append_query_record(record)


def _render_feedback(msg_idx: int):
    feedback_key = f"feedback_{msg_idx}"
    current = st.session_state.feedback.get(feedback_key)
    col1, col2, col3 = st.columns([1, 1, 8])
    with col1:
        if st.button("👍", key=f"up_{msg_idx}", help="Good response",
                     type="primary" if current == "positive" else "secondary"):
            st.session_state.feedback[feedback_key] = "positive"
    with col2:
        if st.button("👎", key=f"dn_{msg_idx}", help="Poor response",
                     type="primary" if current == "negative" else "secondary"):
            st.session_state.feedback[feedback_key] = "negative"


def render_documents_page():
    st.header("📁 Document Management")

    # Upload
    st.subheader("Upload Documents")
    from config import SUPPORTED_EXTENSIONS
    ext_list = ", ".join(SUPPORTED_EXTENSIONS.keys())
    uploaded = st.file_uploader(
        f"Drag and drop files here ({ext_list})",
        accept_multiple_files=True,
        type=[e.lstrip(".") for e in SUPPORTED_EXTENSIONS.keys()],
    )

    # Wiki compilation toggle
    compile_wiki = st.checkbox("🧠 Compile LLM Wiki after ingestion", value=True)
    wiki_model = None
    if compile_wiki:
        wiki_model = st.selectbox(
            "Wiki model (for concept extraction)",
            options=[m.id for m in ALL_MODELS],
            format_func=lambda mid: next((m.label for m in ALL_MODELS if m.id == mid), mid),
            index=0,
        )

    if uploaded and st.button("⬆️ Ingest Documents", type="primary"):
        from document_processor import ingest_file
        from wiki_engine import compile_wiki_for_document

        for uf in uploaded:
            st.markdown(f"**Processing:** `{uf.name}`")
            prog_bar = st.progress(0)
            status_text = st.empty()

            def update_progress(frac, msg, _bar=prog_bar, _txt=status_text):
                _bar.progress(frac)
                _txt.text(msg)

            try:
                result = ingest_file(uf, progress_callback=update_progress)
                show_success(
                    f"`{result['filename']}` — {result['num_chunks']} chunks ingested "
                    f"({result['file_size']})"
                )

                if compile_wiki and wiki_model and result["num_chunks"] > 0:
                    status_text.text("Compiling wiki pages...")
                    from document_processor import get_or_create_collection
                    collection = get_or_create_collection()
                    if collection:
                        raw = collection.get(
                            where={"source": result["filename"]},
                            include=["documents", "metadatas"],
                        )
                        chunks = [
                            {"text": doc, "metadata": meta}
                            for doc, meta in zip(raw.get("documents", []), raw.get("metadatas", []))
                        ]
                        pages = compile_wiki_for_document(
                            chunks, result["filename"], wiki_model
                        )
                        st.info(f"📚 Compiled {len(pages)} wiki pages for `{result['filename']}`")

            except Exception as e:
                show_error(f"Failed to ingest `{uf.name}`: {e}")
            finally:
                prog_bar.empty()
                status_text.empty()

    st.divider()

    # Document list
    st.subheader("Ingested Documents")
    try:
        from document_processor import list_documents, delete_document
        docs = list_documents()
        if not docs:
            st.info("No documents ingested yet. Upload files above to get started.")
        else:
            for doc in docs:
                col1, col2, col3 = st.columns([4, 2, 1])
                with col1:
                    st.markdown(f"📄 **{doc['filename']}**")
                    st.caption(
                        f"Chunks: {doc.get('chunk_count', '?')} · "
                        f"Ingested: {doc.get('ingested_at', '')[:10]}"
                    )
                with col2:
                    size_bytes = doc.get("file_size_bytes", 0)
                    if size_bytes:
                        from utils import human_size
                        st.caption(human_size(size_bytes))
                with col3:
                    if st.button("🗑️", key=f"del_{doc['filename']}", help="Delete document"):
                        n = delete_document(doc["filename"])
                        show_success(f"Deleted `{doc['filename']}` ({n} chunks)")
                        st.rerun()
                st.divider()
    except Exception as e:
        show_error(f"Could not load documents: {e}")


def render_wiki_page():
    st.header("📚 Knowledge Wiki")

    try:
        from wiki_engine import list_wiki_pages, read_wiki_page, wiki_stats
        stats = wiki_stats()
        col1, col2 = st.columns(2)
        col1.metric("Wiki Pages", stats.get("page_count", 0))
        col2.metric("Wiki Vectors", stats.get("vector_count", 0))

        pages = list_wiki_pages()
        if not pages:
            st.info(
                "No wiki pages yet. Upload documents and enable **Compile LLM Wiki** "
                "on the Documents page to auto-generate a knowledge wiki."
            )
            return

        # Search within wiki
        wiki_query = st.text_input("🔍 Search wiki pages", placeholder="Type to search...")
        if wiki_query:
            from wiki_engine import search_wiki
            results = search_wiki(wiki_query, n_results=8)
            st.subheader(f"Search results for: '{wiki_query}'")
            for r in results:
                meta = r.get("metadata", {})
                with st.expander(f"📄 {meta.get('title', 'Untitled')} (score: {r.get('score', '?')})"):
                    st.markdown(r["text"])
                    src_files = meta.get("source_files", [])
                    if src_files:
                        st.caption(f"From: {', '.join(src_files)}")
        else:
            st.subheader("All Wiki Pages")
            for page in pages:
                with st.expander(f"📄 {page['title']}", expanded=False):
                    content = read_wiki_page(page["slug"])
                    if content:
                        st.markdown(content)
                    st.caption(f"Modified: {page['modified'][:10]}")

    except Exception as e:
        show_error(f"Wiki unavailable: {e}")


def render_analytics_page():
    from analytics import render_analytics
    render_analytics()


def render_settings_page():
    st.header("⚙️ Settings")

    st.subheader("🔑 API Keys")
    st.caption("Keys are saved to `.env` in the project directory. They persist across restarts.")

    import os

    for provider, env_var in API_KEY_ENV_VARS.items():
        current_val = os.getenv(env_var, "")
        has_key = bool(current_val)
        label = f"{'✅' if has_key else '❌'} {provider.title()} API Key (`{env_var}`)"
        new_val = st.text_input(
            label,
            value=current_val,
            type="password",
            key=f"api_key_{provider}",
            placeholder=f"Enter your {provider.title()} API key...",
        )
        if new_val != current_val:
            _save_env_key(env_var, new_val)
            os.environ[env_var] = new_val
            show_success(f"{provider.title()} key updated")

    st.divider()
    st.subheader("🖥️ Ollama Settings")
    ollama_url = st.text_input(
        "Ollama Base URL",
        value=OLLAMA_BASE_URL,
        help="Default: http://localhost:11434. Change if Ollama runs on a different host.",
    )
    if ollama_url != OLLAMA_BASE_URL:
        _save_env_key("OLLAMA_BASE_URL", ollama_url)
        show_success("Ollama URL updated — restart the app to apply.")

    st.divider()
    st.subheader("🧩 Embedding Model")
    from config import EMBEDDING_OPTIONS, DEFAULT_EMBEDDING
    emb_labels = [e.label for e in EMBEDDING_OPTIONS]
    selected_emb = st.selectbox(
        "Embedding model for new ingestions",
        options=emb_labels,
        index=0,
        help="Sentence-Transformers runs locally. OpenAI requires an API key.",
    )
    st.session_state["embedding_label"] = selected_emb

    st.divider()
    st.subheader("✂️ Chunking Settings")
    chunk_size = st.slider("Chunk Size (tokens)", min_value=200, max_value=2000, value=1000, step=100)
    chunk_overlap = st.slider("Chunk Overlap", min_value=0, max_value=500, value=200, step=50)
    st.session_state["chunk_size"] = chunk_size
    st.session_state["chunk_overlap"] = chunk_overlap

    st.divider()
    st.subheader("🌐 Web Search (Agent Mode)")
    tavily_key = os.getenv("TAVILY_API_KEY", "")
    new_tavily = st.text_input(
        "Tavily API Key (for web search tool)",
        value=tavily_key,
        type="password",
        placeholder="tvly-...",
    )
    if new_tavily != tavily_key:
        _save_env_key("TAVILY_API_KEY", new_tavily)
        os.environ["TAVILY_API_KEY"] = new_tavily
        show_success("Tavily key updated")

    st.divider()
    st.subheader("ℹ️ System Info")
    import sys
    col1, col2, col3 = st.columns(3)
    col1.info(f"Python {sys.version[:6]}")
    try:
        import streamlit
        col2.info(f"Streamlit {streamlit.__version__}")
    except Exception:
        pass
    try:
        import chromadb
        col3.info(f"ChromaDB {chromadb.__version__}")
    except Exception:
        pass

    try:
        from document_processor import collection_stats
        stats = collection_stats()
        st.success(f"Vector DB: {stats['status']} · {stats['total_chunks']} chunks stored")
    except Exception as e:
        st.warning(f"Vector DB: {e}")


def _save_env_key(key: str, value: str):
    """Persist a key=value pair to .env file."""
    from pathlib import Path
    env_path = Path(__file__).parent / ".env"
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text().splitlines()
    updated = False
    for i, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[i] = f"{key}={value}"
            updated = True
            break
    if not updated:
        lines.append(f"{key}={value}")
    env_path.write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main router
# ---------------------------------------------------------------------------

def main():
    render_sidebar()

    page = st.session_state.get("current_page", "chat")
    if page == "chat":
        render_chat_page()
    elif page == "documents":
        render_documents_page()
    elif page == "wiki":
        render_wiki_page()
    elif page == "analytics":
        render_analytics_page()
    elif page == "settings":
        render_settings_page()
    else:
        render_chat_page()


if __name__ == "__main__":
    main()
