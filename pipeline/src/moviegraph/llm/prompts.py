"""Prompt loader.

Every prompt is one Markdown file in ``llm/prompts/``: a YAML header with settings
and a Jinja2 body that is exactly what the model sees. No prompt text lives in Python.

Rules enforced here:
- required header keys are present;
- every variable the template uses is declared in ``inputs`` and vice versa;
- rendering with a missing variable raises (StrictUndefined);
- ``output: json`` prompts have a ``<id>.schema.json`` next to them, used by ``validate``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import frontmatter
import jsonschema
from jinja2 import Environment, StrictUndefined, meta

PROMPTS_DIR = Path(__file__).parent / "prompts"
REQUIRED_KEYS = {"id", "version", "model", "temperature", "max_tokens", "inputs", "output"}
OUTPUT_TYPES = {"text", "json"}

_env = Environment(undefined=StrictUndefined, keep_trailing_newline=False, autoescape=False)


class PromptError(ValueError):
    """A prompt file is malformed, or rendering/validation failed."""


@dataclass(frozen=True)
class Prompt:
    id: str
    version: int
    model: str  # key into config/models.yaml, not a model name
    temperature: float
    max_tokens: int
    inputs: tuple[str, ...]
    output: str
    body: str
    path: Path
    schema: dict[str, Any] | None = field(default=None, compare=False)

    @property
    def fingerprint(self) -> str:
        """Stable hash of settings + body. Part of every cache key and recorded in pipeline_runs."""
        payload = json.dumps(
            {
                "id": self.id,
                "version": self.version,
                "model": self.model,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "body": self.body,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def render(self, **variables: Any) -> str:
        extra = set(variables) - set(self.inputs)
        if extra:
            raise PromptError(f"{self.id}: unexpected inputs {sorted(extra)}")
        try:
            return _env.from_string(self.body).render(**variables).strip()
        except Exception as exc:  # jinja2.UndefinedError and friends
            raise PromptError(f"{self.id}: render failed: {exc}") from exc

    def validate(self, raw_output: str) -> Any:
        """Parse and validate a model response. Returns text, or the parsed JSON object."""
        if self.output == "text":
            text = raw_output.strip()
            if not text:
                raise PromptError(f"{self.id}: empty output")
            return text
        try:
            data = json.loads(_strip_code_fence(raw_output))
        except json.JSONDecodeError as exc:
            raise PromptError(f"{self.id}: output is not JSON: {exc}") from exc
        try:
            jsonschema.validate(data, self.schema or {})
        except jsonschema.ValidationError as exc:
            raise PromptError(f"{self.id}: output fails schema: {exc.message}") from exc
        return data


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def _parse(path: Path) -> Prompt:
    post = frontmatter.load(path)
    meta_ = dict(post.metadata)
    missing = REQUIRED_KEYS - meta_.keys()
    if missing:
        raise PromptError(f"{path.name}: missing header keys {sorted(missing)}")
    if meta_["id"] != path.stem:
        raise PromptError(f"{path.name}: id '{meta_['id']}' must match the file name")
    if meta_["output"] not in OUTPUT_TYPES:
        raise PromptError(f"{path.name}: output must be one of {sorted(OUTPUT_TYPES)}")

    body = post.content.strip()
    declared = set(meta_["inputs"])
    used = meta.find_undeclared_variables(_env.parse(body))
    if used != declared:
        raise PromptError(
            f"{path.name}: inputs {sorted(declared)} do not match template variables {sorted(used)}"
        )

    schema = None
    if meta_["output"] == "json":
        schema_path = path.with_name(f"{path.stem}.schema.json")
        if not schema_path.exists():
            raise PromptError(f"{path.name}: output is json but {schema_path.name} is missing")
        schema = json.loads(schema_path.read_text(encoding="utf-8"))

    return Prompt(
        id=meta_["id"],
        version=int(meta_["version"]),
        model=str(meta_["model"]),
        temperature=float(meta_["temperature"]),
        max_tokens=int(meta_["max_tokens"]),
        inputs=tuple(meta_["inputs"]),
        output=meta_["output"],
        body=body,
        path=path,
        schema=schema,
    )


@lru_cache(maxsize=None)
def load_prompt(prompt_id: str, prompts_dir: Path = PROMPTS_DIR) -> Prompt:
    path = prompts_dir / f"{prompt_id}.md"
    if not path.exists():
        raise PromptError(f"no prompt file {path}")
    return _parse(path)


def list_prompts(prompts_dir: Path = PROMPTS_DIR) -> list[str]:
    return sorted(p.stem for p in prompts_dir.glob("*.md"))
