# 🤖 RAG Chatbot — Local-First · Wiki-Powered · Agentic

A modern, production-ready RAG (Retrieval-Augmented Generation) chatbot with LLM Wiki capabilities, built for 2026.

**License:** AGPLv3 — Free for open-source use. Commercial use requires a separate license.

---

## ✨ Features

| Feature | Status |
|---------|--------|
| Local LLM via Ollama (Phi-4, Llama 3.2, Gemma2, Qwen3) | ✅ Week 1 |
| Cloud LLMs (OpenAI, Anthropic, Google, Groq) | ✅ Week 1 |
| PDF, DOCX, PPTX, XLSX, TXT ingestion | ✅ Week 1 |
| Image OCR via Tesseract | ✅ Week 1 |
| ChromaDB persistent vector store | ✅ Week 1 |
| Hybrid search (semantic + keyword) | ✅ Week 1 |
| LLM Wiki auto-compilation | ✅ Week 1 |
| Streaming responses | ✅ Week 1 |
| Source citations with scores | ✅ Week 1 |
| Analytics Dashboard | ✅ Week 1 |
| Feedback system (👍/👎) | ✅ Week 1 |
| Agentic mode (LangGraph) | ✅ Week 1 |
| PaddleOCR integration | 🔜 Week 2 |
| Long-term memory | 🔜 Week 2 |
| Multi-modal (images in chat) | 🔜 Week 3 |

---

## 🚀 Quick Start

### 1. Prerequisites

```bash
# System packages (Ubuntu/Debian)
sudo apt install tesseract-ocr tesseract-ocr-eng

# For local LLMs — install Ollama
curl -fsSL https://ollama.com/install.sh | sh
ollama pull phi4          # or: llama3.2, gemma2, qwen3, mistral
```

### 2. Python setup

```bash
cd rag-chatbot
pip install -r requirements.txt
```

### 3. Configure API keys (optional — local Ollama works out of the box)

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 4. Run

```bash
streamlit run app.py
```

Open [http://localhost:5000](http://localhost:5000)

---

## 📁 Project Structure

```
rag-chatbot/
├── app.py                  # Streamlit main app + page router
├── config.py               # All settings, model catalogue, paths
├── document_processor.py   # File parsing, chunking, embedding, ChromaDB
├── rag_core.py             # Retrieval, reranking, LLM generation, streaming
├── wiki_engine.py          # LLM Wiki compilation & search
├── agents.py               # LangGraph ReAct agent with tools
├── analytics.py            # Plotly analytics dashboard
├── utils.py                # Logging, token counting, helpers
├── requirements.txt
├── .env.example
├── .streamlit/
│   └── config.toml         # Streamlit dark theme config
└── data/
    ├── uploads/            # Raw uploaded files
    ├── chroma_db/          # Persistent ChromaDB vector store
    └── wiki/               # Compiled Markdown wiki pages
```

---

## 🧠 LLM Wiki System

During document ingestion, the Wiki Engine automatically:
1. Extracts key concepts and entities using the LLM
2. Creates structured Markdown pages per concept
3. Builds an `index.md` with backlinks
4. Stores wiki pages in a separate ChromaDB collection

**Wiki Mode** lets users query this compiled, structured knowledge instead of raw document chunks — giving cleaner, more organized answers.

---

## 🔧 Tech Stack

- **UI**: Streamlit
- **LLM Framework**: LangChain + LangGraph
- **Local LLMs**: Ollama
- **Cloud LLMs**: OpenAI, Anthropic, Google Gemini, Groq
- **Vector Store**: ChromaDB (persistent)
- **Embeddings**: Sentence-Transformers (local) or OpenAI
- **OCR**: Tesseract (primary) + PaddleOCR (optional)
- **Analytics**: Plotly
- **Python**: 3.11+

---

## 📜 License

This software is licensed under the **GNU Affero General Public License v3.0 (AGPLv3)**.

For **commercial use** (SaaS, internal enterprise tools, or any revenue-generating deployment), a separate commercial license is required. Contact the author.

Copyright © 2026 — All Rights Reserved for Commercial Use
