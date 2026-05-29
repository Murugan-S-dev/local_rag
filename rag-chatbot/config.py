"""
config.py — Central configuration for the RAG Chatbot.

All runtime settings, model definitions, paths, and feature flags live here.
Import this module everywhere instead of hard-coding values.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
CHROMA_DIR = DATA_DIR / "chroma_db"
WIKI_DIR = DATA_DIR / "wiki"

for _d in (UPLOAD_DIR, CHROMA_DIR, WIKI_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# ChromaDB
# ---------------------------------------------------------------------------
CHROMA_COLLECTION_NAME = "rag_documents"
CHROMA_WIKI_COLLECTION = "rag_wiki"

# ---------------------------------------------------------------------------
# Chunking defaults
# ---------------------------------------------------------------------------
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# ---------------------------------------------------------------------------
# Supported file types
# ---------------------------------------------------------------------------
SUPPORTED_EXTENSIONS = {
    ".pdf": "PDF Document",
    ".docx": "Word Document",
    ".pptx": "PowerPoint Presentation",
    ".xlsx": "Excel Spreadsheet",
    ".txt": "Plain Text",
    ".md": "Markdown",
    ".jpg": "JPEG Image",
    ".jpeg": "JPEG Image",
    ".png": "PNG Image",
}
MAX_FILE_SIZE_MB = 50

# ---------------------------------------------------------------------------
# Embedding models
# ---------------------------------------------------------------------------
@dataclass
class EmbeddingConfig:
    provider: str          # "ollama" | "openai" | "sentence-transformers"
    model: str
    label: str

EMBEDDING_OPTIONS: list[EmbeddingConfig] = [
    EmbeddingConfig("chromadb", "onnx-miniLM-l6-v2", "ChromaDB ONNX MiniLM (Default, Offline)"),
    EmbeddingConfig("ollama", "nomic-embed-text", "Nomic Embed (Ollama, Local)"),
    EmbeddingConfig("openai", "text-embedding-3-small", "OpenAI Embed Small (Cloud)"),
    EmbeddingConfig("openai", "text-embedding-3-large", "OpenAI Embed Large (Cloud)"),
    EmbeddingConfig("tfidf", "tfidf-384", "TF-IDF 384-dim (Offline Fallback)"),
]

DEFAULT_EMBEDDING = EMBEDDING_OPTIONS[0]

# ---------------------------------------------------------------------------
# LLM model catalogue
# ---------------------------------------------------------------------------
@dataclass
class ModelConfig:
    id: str
    label: str
    provider: str          # "ollama" | "openai" | "anthropic" | "google" | "groq"
    tags: list[str] = field(default_factory=list)
    context_window: int = 4096
    requires_key: bool = False  # False for local models

LOCAL_MODELS: list[ModelConfig] = [
    ModelConfig("phi4",          "Phi-4 (3.8B)",       "ollama", ["Local", "Fast"],            4096),
    ModelConfig("llama3.2",      "Llama 3.2 (3B)",     "ollama", ["Local", "Fast"],            4096),
    ModelConfig("llama3.2:1b",   "Llama 3.2 (1B)",     "ollama", ["Local", "Tiny"],            4096),
    ModelConfig("gemma2",        "Gemma 2 (9B)",        "ollama", ["Local", "Balanced"],        8192),
    ModelConfig("qwen3",         "Qwen3 (7B)",          "ollama", ["Local", "Multilingual"],    8192),
    ModelConfig("mistral",       "Mistral (7B)",        "ollama", ["Local", "Balanced"],        8192),
    ModelConfig("deepseek-r1",   "DeepSeek-R1 (7B)",   "ollama", ["Local", "Reasoning"],       8192),
    ModelConfig("codellama",     "CodeLlama (7B)",      "ollama", ["Local", "Code"],            4096),
]

CLOUD_MODELS: list[ModelConfig] = [
    # OpenAI
    ModelConfig("gpt-4o",                  "GPT-4o",              "openai",      ["Cloud", "Best Quality"], 128000, True),
    ModelConfig("gpt-4o-mini",             "GPT-4o Mini",         "openai",      ["Cloud", "Fast"],         128000, True),
    ModelConfig("gpt-3.5-turbo",           "GPT-3.5 Turbo",       "openai",      ["Cloud", "Economy"],      16385,  True),
    # Anthropic
    ModelConfig("claude-opus-4-5",         "Claude Opus 4.5",     "anthropic",   ["Cloud", "Best Quality"], 200000, True),
    ModelConfig("claude-sonnet-4-5",       "Claude Sonnet 4.5",   "anthropic",   ["Cloud", "Balanced"],     200000, True),
    ModelConfig("claude-haiku-3-5",        "Claude Haiku 3.5",    "anthropic",   ["Cloud", "Fast"],         200000, True),
    # Google
    ModelConfig("gemini-2.0-flash",        "Gemini 2.0 Flash",    "google",      ["Cloud", "Fast"],         1048576, True),
    ModelConfig("gemini-2.0-pro",          "Gemini 2.0 Pro",      "google",      ["Cloud", "Best Quality"], 1048576, True),
    # Groq
    ModelConfig("llama-3.3-70b-versatile", "Llama 3.3 70B (Groq)","groq",        ["Cloud", "Fast"],         32768,  True),
    ModelConfig("mixtral-8x7b-32768",      "Mixtral 8x7B (Groq)", "groq",        ["Cloud", "Fast"],         32768,  True),
    # DeepSeek
    ModelConfig("deepseek-chat",           "DeepSeek Chat",       "deepseek",    ["Cloud", "Reasoning"],    64000,  True),
    ModelConfig("deepseek-reasoner",       "DeepSeek Reasoner",   "deepseek",    ["Cloud", "Reasoning"],    64000,  True),
    # Kimi (Moonshot)
    ModelConfig("moonshot-v1-8k",          "Kimi 8K",             "moonshot",    ["Cloud", "Fast"],         8000,   True),
    ModelConfig("moonshot-v1-32k",         "Kimi 32K",            "moonshot",    ["Cloud", "Balanced"],     32000,  True),
    ModelConfig("moonshot-v1-128k",        "Kimi 128K",           "moonshot",    ["Cloud", "Long Context"], 128000, True),
    # Qwen (Alibaba DashScope)
    ModelConfig("qwen-turbo",              "Qwen Turbo",          "qwen",        ["Cloud", "Fast"],         8000,   True),
    ModelConfig("qwen-plus",               "Qwen Plus",           "qwen",        ["Cloud", "Balanced"],     32000,  True),
    ModelConfig("qwen-max",                "Qwen Max",            "qwen",        ["Cloud", "Best Quality"], 32000,  True),
    # OpenRouter
    ModelConfig("openrouter/anthropic/claude-3.5-sonnet",             "Claude 3.5 (OpenRouter)",      "openrouter", ["Cloud", "Balanced"],     200000, True),
    ModelConfig("openrouter/meta-llama/llama-3.3-70b-instruct",       "Llama 3.3 70B (OpenRouter)",   "openrouter", ["Cloud", "Fast"],         128000, True),
    ModelConfig("openrouter/google/gemma-3-27b-it",                   "Gemma 3 27B (OpenRouter)",     "openrouter", ["Cloud", "Balanced"],     128000, True),
    ModelConfig("openrouter/mistralai/mistral-nemo",                  "Mistral Nemo (OpenRouter)",    "openrouter", ["Cloud", "Fast"],          128000, True),
    # HuggingFace Inference API
    ModelConfig("meta-llama/Meta-Llama-3-8B-Instruct",  "Llama 3 8B (HF)",      "huggingface", ["Cloud", "Open Source"], 8192,  True),
    ModelConfig("mistralai/Mistral-7B-Instruct-v0.3",   "Mistral 7B (HF)",      "huggingface", ["Cloud", "Open Source"], 8192,  True),
    ModelConfig("Qwen/Qwen2.5-7B-Instruct",             "Qwen 2.5 7B (HF)",     "huggingface", ["Cloud", "Open Source"], 32000, True),
]

ALL_MODELS = LOCAL_MODELS + CLOUD_MODELS

def get_model(model_id: str) -> ModelConfig | None:
    return next((m for m in ALL_MODELS if m.id == model_id), None)

# ---------------------------------------------------------------------------
# RAG modes
# ---------------------------------------------------------------------------
RAG_MODES = {
    "rag":   {"label": "RAG Mode",    "icon": "🔍", "desc": "Retrieve from your documents"},
    "wiki":  {"label": "Wiki Mode",   "icon": "📚", "desc": "Search compiled knowledge wiki"},
    "agent": {"label": "Agent Mode",  "icon": "🤖", "desc": "Agentic reasoning with tools"},
    "chat":  {"label": "Chat Mode",   "icon": "💬", "desc": "Direct LLM conversation"},
}

# ---------------------------------------------------------------------------
# Session state defaults (used by app.py)
# ---------------------------------------------------------------------------
SESSION_DEFAULTS: dict = {
    "messages": [],
    "selected_model": LOCAL_MODELS[0].id,
    "selected_mode": "rag",
    "rag_mode": "rag",
    "current_page": "chat",
    "feedback": {},
    "analytics": {
        "queries": [],
        "token_usage": [],
    },
    "chunk_size": CHUNK_SIZE,
    "chunk_overlap": CHUNK_OVERLAP,
    "embedding_label": EMBEDDING_OPTIONS[0].label if True else "",
    "memory_enabled": True,
    "show_sources": True,
    "session_id": "",
    "export_fmt": "Markdown",
    "wiki_filter": "",
    "wiki_model_select": LOCAL_MODELS[0].id,
}

# ---------------------------------------------------------------------------
# API key env-var names
# ---------------------------------------------------------------------------
API_KEY_ENV_VARS = {
    "openai":       "OPENAI_API_KEY",
    "anthropic":    "ANTHROPIC_API_KEY",
    "google":       "GOOGLE_API_KEY",
    "groq":         "GROQ_API_KEY",
    "deepseek":     "DEEPSEEK_API_KEY",
    "moonshot":     "MOONSHOT_API_KEY",
    "qwen":         "DASHSCOPE_API_KEY",
    "openrouter":   "OPENROUTER_API_KEY",
    "huggingface":  "HF_API_KEY",
}

def get_api_key(provider: str) -> str | None:
    env_var = API_KEY_ENV_VARS.get(provider)
    return os.getenv(env_var) if env_var else None

def has_api_key(provider: str) -> bool:
    return bool(get_api_key(provider))

# ---------------------------------------------------------------------------
# Ollama settings
# ---------------------------------------------------------------------------
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# ---------------------------------------------------------------------------
# Wiki engine settings
# ---------------------------------------------------------------------------
WIKI_MIN_CHUNKS_FOR_CONCEPT = 3
WIKI_MAX_CONCEPTS_PER_DOC = 20
