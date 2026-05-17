# RAG Chatbot

A modern, production-ready Local-First RAG Chatbot with LLM Wiki capabilities, built for 2026.

## Run & Operate

- **RAG Chatbot**: `cd rag-chatbot && streamlit run app.py --server.port 5000` (workflow: `RAG Chatbot`)
- **API Server**: `pnpm --filter @workspace/api-server run dev` (port 8080, path `/api`)
- `pnpm run typecheck` — typecheck all Node.js packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks from OpenAPI spec

## Stack

- **UI**: Python 3.11, Streamlit
- **LLM Framework**: LangChain + LangGraph
- **Local LLMs**: Ollama (Phi-4, Llama 3.2, Gemma2, Qwen3, Mistral, …)
- **Cloud LLMs**: OpenAI, Anthropic (Claude), Google Gemini, Groq
- **Vector Store**: ChromaDB (persistent, local)
- **Embeddings**: scikit-learn TF-IDF (offline fallback), Ollama, OpenAI
- **OCR**: pytesseract (Tesseract), optional PaddleOCR
- **Analytics**: Plotly
- **API Server**: Node.js 24, Express 5, TypeScript 5.9

## Where things live

- `rag-chatbot/` — main Streamlit application
  - `app.py` — Streamlit entry point, page router
  - `config.py` — all settings, model catalogue, paths (source of truth)
  - `document_processor.py` — file parsing, chunking, embedding, ChromaDB storage
  - `rag_core.py` — retrieval, reranking, LLM generation, streaming
  - `wiki_engine.py` — LLM Wiki compilation & semantic search
  - `agents.py` — LangGraph ReAct agent with tools
  - `analytics.py` — Plotly analytics dashboard
  - `utils.py` — logging, token counting, helpers
  - `data/chroma_db/` — persistent ChromaDB vector store
  - `data/wiki/` — compiled Markdown wiki pages
- `artifacts/api-server/` — Node.js/Express API (healthz endpoint)
- `lib/api-spec/openapi.yaml` — OpenAPI spec for Node.js API

## Architecture decisions

- **Local-first embedding**: scikit-learn TF-IDF used as offline fallback (no API key, no network) — Ollama/OpenAI embeddings switchable in Settings.
- **Modular file structure**: each Python module has a single responsibility for easy extension in later weeks.
- **Hybrid search**: semantic cosine similarity (ChromaDB) + keyword frequency boost, combined with 0.7/0.3 weights.
- **Wiki as separate ChromaDB collection**: wiki pages stored separately from raw chunks so Wiki Mode can query compiled knowledge independently.
- **Session state initialized before sidebar render**: all `SESSION_DEFAULTS` populated at startup to prevent Streamlit KeyError on first load.

## Product

5-page Streamlit app:
- **Chat** — RAG / Wiki / Agent / Chat mode, streaming responses, source citations, 👍/👎 feedback
- **Documents** — upload PDF/DOCX/PPTX/XLSX/TXT/images, LLM Wiki compilation toggle, doc management
- **Wiki** — browse and search compiled LLM knowledge wiki pages
- **Analytics** — Plotly charts: daily queries, model distribution, token usage, latency, cost, activity table
- **Settings** — API keys for all cloud providers, Ollama URL, embedding model, chunking params

## User preferences

- Week-by-week build style: Week 1 = Environment + Ollama + basic RAG (done)
- Modular file structure: config.py, document_processor.py, rag_core.py, wiki_engine.py, agents.py, utils.py, app.py
- License: AGPLv3 with commercial use notice

## Gotchas

- `sentence-transformers` can't install in this environment (Python 3.14 split resolution conflict) — using scikit-learn TF-IDF fallback instead.
- PaddleOCR not installed (heavy) — pytesseract is the OCR backend. Requires `tesseract-ocr` system package: `sudo apt install tesseract-ocr`.
- Streamlit workflow takes ~5 seconds to open port 5000 due to heavy imports on first run.
- `SESSION_DEFAULTS` in config.py must include ALL keys accessed by `st.session_state.key` (not just `.get(key, default)`) to avoid Streamlit AttributeError.
- Always run codegen after changing `lib/api-spec/openapi.yaml`.

## Pointers

- See `rag-chatbot/README.md` for full setup instructions
- See `pnpm-workspace` skill for Node.js workspace structure
