# RAG Chatbot

A modern, production-ready Local-First RAG Chatbot with LLM Wiki capabilities, built for 2026.

## Run & Operate

- **RAG Chatbot**: `cd rag-chatbot && streamlit run app.py --server.port 5000` (workflow: `RAG Chatbot`)
- **API Server**: `pnpm --filter @workspace/api-server run dev` (port 8080, path `/api`)
- `pnpm run typecheck` — typecheck all Node.js packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks from OpenAPI spec

## Stack

- **UI**: Python 3.11, Streamlit (dark theme)
- **LLM Framework**: LangChain + LangGraph
- **Local LLMs**: Ollama (Phi-4, Llama 3.2, Gemma2, Qwen3, Mistral, DeepSeek-R1, CodeLlama…)
- **Cloud LLMs**: OpenAI (GPT-4o), Anthropic (Claude), Google (Gemini), Groq
- **Vector Store**: ChromaDB (persistent, local), separate collections for docs and wiki
- **Embeddings**: ChromaDB ONNX MiniLM (offline default), TF-IDF fallback
- **OCR**: pytesseract (Tesseract system binary installed), PIL
- **Analytics**: Plotly (7 chart types, CSV/JSON export)
- **Memory**: Persistent session memory (JSON files, short+long term)
- **API Server**: Node.js 24, Express 5, TypeScript 5.9

## Where things live

- `rag-chatbot/` — main Streamlit application
  - `app.py` — Streamlit entry point, all 5 pages, sidebar, session management
  - `config.py` — all settings, model catalogue, paths (source of truth)
  - `document_processor.py` — file parsing, chunking, ChromaDB ingestion, auto-embedding
  - `rag_core.py` — hybrid retrieval, memory-augmented prompts, streaming LLM generation
  - `wiki_engine.py` — LLM Wiki compilation, semantic search, backlinks, index
  - `agents.py` — ReAct agent with 6 tools (RAG, Wiki, calc, time, web, doc list)
  - `analytics.py` — Plotly dashboard with 7 charts and CSV/JSON export
  - `memory.py` — short-term + long-term session memory, chat export (MD/JSON)
  - `ollama_utils.py` — Ollama ping, model list, availability detection
  - `utils.py` — logging, token counting, analytics records, session helpers
  - `data/chroma_db/` — persistent ChromaDB vector store
  - `data/wiki/` — compiled Markdown wiki pages
  - `data/memory/` — persistent session JSON files
- `artifacts/api-server/` — Node.js/Express API (healthz endpoint)
- `lib/api-spec/openapi.yaml` — OpenAPI spec for Node.js API

## Features (Weeks 1-4 Complete)

### Chat (Week 1-2)
- 4 modes: RAG / Wiki / Agent / Chat
- Streaming responses from all providers
- Source citations with confidence scores
- 👍/👎 feedback per message
- Download individual responses as .md
- Memory context injection (last 6 turns) for continuity

### Documents (Week 2)
- Upload: PDF, DOCX, PPTX, XLSX, TXT, MD, JPG/PNG (Tesseract OCR)
- Progress bars with per-step status
- Document list with chunk count, size, ingestion date
- Document search/filter
- Individual document deletion (removes chunks + wiki pages)
- Duplicate detection via SHA-256 hash

### Wiki (Week 2-3)
- LLM-powered concept extraction and page compilation
- Semantic search over wiki (ChromaDB ONNX vectors)
- Browse all pages, view full Markdown, download .md
- Backlinks and tag system
- Auto-generated index page

### Analytics (Week 3)
- 7 Plotly charts: daily queries, model distribution, mode usage, token usage, latency scatter, provider pie, cumulative cost
- Feedback summary pie
- Recent activity table (last 20 queries)
- CSV + JSON export
- Persists across reruns in session_state

### Session Memory (Week 2)
- Persistent conversation sessions saved to JSON files
- Load previous sessions from sidebar
- New session / Save session / Delete session
- Chat export to Markdown or JSON download

### Settings (Week 3-4)
- Tabbed settings: API Keys, Ollama, Embeddings, Chunking, Tools, System
- Live Ollama status with model list and sizes
- Chunking sliders with live preview
- API key storage in .env (hidden, password fields)
- Tavily web search key for agent mode
- System info, vector DB stats, danger zone

### Agent Mode (Week 3-4)
- ReAct reasoning loop (up to 8 steps)
- 6 tools: rag_search, wiki_search, calculator, current_time, web_search, list_documents
- Step-by-step reasoning display with collapsible tool results
- Proper FINAL: answer extraction

## Architecture decisions

- **Embeddings**: ChromaDB `DefaultEmbeddingFunction` (ONNX MiniLM, ~22MB, offline) — no API key needed.
  Falls back to scikit-learn TF-IDF if ONNX unavailable.
- **Memory**: module-level singleton embedding function, per-session JSON files in `data/memory/`.
- **Hybrid search**: semantic cosine (0.7) + keyword frequency (0.3).
- **Wiki collection**: separate ChromaDB collection `rag_wiki` from `rag_documents`.
- **Session init**: all SESSION_DEFAULTS populated before sidebar render.

## User preferences

- Week-by-week build style: Weeks 1-4 all complete.
- Modular file structure: one responsibility per module.
- License: AGPLv3 with commercial use notice.

## Gotchas

- `sentence-transformers` can't install (Python 3.14 split conflict) — using ChromaDB ONNX instead.
- `onnxruntime` and `tokenizers` are installed — enable ChromaDB's built-in MiniLM.
- Tesseract system binary is installed — OCR works on JPG/PNG.
- Streamlit workflow takes ~8s to open port 5000 (ONNX model loads on first embedding call).
- SESSION_DEFAULTS must include ALL st.session_state keys to avoid AttributeError.

## Pointers

- See `rag-chatbot/README.md` for full setup instructions.
- See `pnpm-workspace` skill for Node.js workspace structure.
