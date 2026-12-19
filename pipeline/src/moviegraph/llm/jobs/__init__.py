"""LLM jobs: each builds queue items from pipeline data and handles one item.

Every handler renders its prompt, calls the model, validates the output and
retries once on a validation failure (the queue retries again on the next run).
"""

from __future__ import annotations

from typing import Any

from ..prompts import Prompt, PromptError


def call_with_validation(client, prompt: Prompt, inputs: dict[str, Any], retries: int = 1) -> Any:
    rendered = prompt.render(**inputs)
    last: PromptError | None = None
    for _ in range(retries + 1):
        raw = client.complete(prompt, rendered)
        try:
            return prompt.validate(raw)
        except PromptError as exc:
            last = exc
    raise last  # type: ignore[misc]
