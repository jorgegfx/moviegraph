"""Minimal client for a local Ollama server (or any OpenAI-compatible server later)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx

from .prompts import Prompt


@dataclass
class Completion:
    text: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0   # server-side generation time (prompt eval + output)


class OllamaClient:
    """Calls /api/generate. `tag_options` (config/models.yaml `llm.tag_options`) adds per-tag request fields,
    e.g. `think: false` for Qwen3, which otherwise spends the token budget on hidden reasoning. `prompt_options`
    (`llm.prompt_options`) adds per-prompt fields after them, e.g. `think: true` for judge_reason only."""

    def __init__(self, model_tags: dict[str, str], host: str | None = None, timeout: float = 600.0,
                 tag_options: dict[str, dict[str, Any]] | None = None, num_ctx: int | None = None,
                 prompt_options: dict[str, dict[str, Any]] | None = None):
        self.model_tags = model_tags  # prompt model key -> Ollama tag, from config/models.yaml
        self.tag_options = tag_options or {}
        self.prompt_options = prompt_options or {}
        self.num_ctx = num_ctx
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self._http = httpx.Client(base_url=self.host, timeout=timeout)

    def body(self, prompt: Prompt, rendered: str) -> dict[str, Any]:
        tag = self.model_tags[prompt.model]
        options: dict[str, Any] = {"temperature": prompt.temperature, "num_predict": prompt.max_tokens}
        if self.num_ctx:
            options["num_ctx"] = self.num_ctx
        body: dict[str, Any] = {"model": tag, "prompt": rendered, "stream": False, "options": options}
        if prompt.output == "json":
            body["format"] = prompt.schema or "json"  # Ollama structured outputs
        body.update(self.tag_options.get(tag, {}))
        extra = dict(self.prompt_options.get(prompt.id, {}))
        if "num_ctx" in extra:  # a model option, not a request field: a larger context for one prompt (F39)
            options["num_ctx"] = extra.pop("num_ctx")
        body.update(extra)
        return body

    def generate(self, prompt: Prompt, rendered: str) -> Completion:
        resp = self._http.post("/api/generate", json=self.body(prompt, rendered))
        resp.raise_for_status()
        data = resp.json()
        ns = (data.get("prompt_eval_duration") or 0) + (data.get("eval_duration") or 0)
        return Completion(data["response"], data.get("prompt_eval_count") or 0, data.get("eval_count") or 0, ns / 1e9)

    def server_info(self, tag: str) -> dict[str, Any]:
        """Ollama version and the model's digest and quantization, recorded with benchmark runs."""
        info: dict[str, Any] = {"ollama_version": self._http.get("/api/version").json().get("version")}
        for m in self._http.get("/api/tags").json().get("models", []):
            if m.get("name") == tag:
                info |= {"model_digest": m.get("digest"), "quantization": (m.get("details") or {}).get("quantization_level"),
                         "parameter_size": (m.get("details") or {}).get("parameter_size")}
        return info

    def complete(self, prompt: Prompt, rendered: str) -> str:
        return self.generate(prompt, rendered).text
