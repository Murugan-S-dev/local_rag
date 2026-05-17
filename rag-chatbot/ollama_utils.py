"""
ollama_utils.py — Utilities for detecting and managing local Ollama models.

Provides:
  - ping_ollama(): check if Ollama server is reachable
  - list_local_models(): list models actually downloaded on this machine
  - pull_model(): trigger a model pull (background)
  - model_info(): get size/parameter info for a model
"""

from __future__ import annotations

import json
from typing import Any

import requests

from config import OLLAMA_BASE_URL, LOCAL_MODELS, ModelConfig
from utils import logger


def ping_ollama(timeout: float = 3.0) -> bool:
    """Return True if Ollama server is reachable."""
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


def list_local_models() -> list[dict]:
    """
    Return list of models actually pulled on this machine.
    Each dict: {name, size, modified_at, details}
    """
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        if r.status_code != 200:
            return []
        data = r.json()
        return data.get("models", [])
    except Exception as e:
        logger.warning("list_local_models failed: %s", e)
        return []


def get_available_ollama_ids() -> set[str]:
    """Return set of model names actually available on Ollama."""
    models = list_local_models()
    names: set[str] = set()
    for m in models:
        full_name = m.get("name", "")
        base = full_name.split(":")[0]
        names.add(full_name)
        names.add(base)
    return names


def check_model_available(model_id: str) -> bool:
    """
    Returns True if a model is available:
    - Cloud models: always True (checked separately by API key)
    - Local (Ollama) models: True if pulled on this machine
    """
    cfg_model = next((m for m in LOCAL_MODELS if m.id == model_id), None)
    if cfg_model is None:
        return True  # Not an Ollama model — let caller handle

    available = get_available_ollama_ids()
    model_base = model_id.split(":")[0]
    return model_id in available or model_base in available


def model_size_gb(model_entry: dict) -> float:
    """Return model size in GB from Ollama API response."""
    size_bytes = model_entry.get("size", 0)
    return round(size_bytes / (1024 ** 3), 1)


def ollama_status() -> dict:
    """
    Full status dict for display in the UI.
    """
    if not ping_ollama():
        return {
            "running": False,
            "available_models": [],
            "model_count": 0,
            "install_hint": f"Ollama not found at {OLLAMA_BASE_URL}. Install: curl -fsSL https://ollama.com/install.sh | sh",
        }

    models = list_local_models()
    available_ids = get_available_ollama_ids()
    catalogue_models = [m for m in LOCAL_MODELS if m.id in available_ids or m.id.split(":")[0] in available_ids]

    return {
        "running": True,
        "available_models": models,
        "model_count": len(models),
        "catalogue_available": [m.id for m in catalogue_models],
        "install_hint": None,
    }
