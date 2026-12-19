"""Minimal client for a local Ollama server (or any OpenAI-compatible server later)."""

from __future__ import annotations

import os

import httpx

from .prompts import Prompt


class OllamaClient:
    def __init__(self, model_tags: dict[str, str], host: str | None = None, timeout: float = 120.0):
        self.model_tags = model_tags  # prompt model key -> Ollama tag, from config/models.yaml
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self._http = httpx.Client(base_url=self.host, timeout=timeout)

    def complete(self, prompt: Prompt, rendered: str) -> str:
        tag = self.model_tags[prompt.model]
        body = {
            "model": tag,
            "prompt": rendered,
            "stream": False,
            "options": {"temperature": prompt.temperature, "num_predict": prompt.max_tokens},
        }
        if prompt.output == "json":
            body["format"] = prompt.schema or "json"  # Ollama structured outputs
        resp = self._http.post("/api/generate", json=body)
        resp.raise_for_status()
        return resp.json()["response"]
