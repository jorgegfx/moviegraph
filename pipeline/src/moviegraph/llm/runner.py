"""Run an LLM job from the work queue, or benchmark a prompt on a sample, against the local Ollama server."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor
from types import ModuleType
from typing import Any

import polars as pl

from ..settings import CATALOG, DATA, PIPELINE, load_config, load_env
from .jobs import call_with_validation
from .jobs import cluster_names as cluster_names_job
from .jobs import judge_cluster_names as judge_cluster_names_job
from .jobs import judge_reasons as judge_reasons_job
from .jobs import premise as premise_job
from .jobs import reasons as reasons_job
from .jobs import reception_summary as reception_summary_job
from .jobs import themes as themes_job
from .ollama_client import OllamaClient
from .prompts import Prompt, PromptError, load_prompt
from .queue import WorkQueue

SPOTCHECK = PIPELINE / "evals" / "datasets" / "spotcheck_50.csv"

log = logging.getLogger("moviegraph.llm")

QUEUE = DATA / "llm" / "queue.db"
BENCHMARKS = DATA / "llm" / "benchmarks"
JOBS: dict[str, ModuleType] = {"themes": themes_job, "reception_summary": reception_summary_job,
                               "premise": premise_job, "cluster_name": cluster_names_job,
                               "judge_cluster_name": judge_cluster_names_job, "reason": reasons_job,
                               "judge_reason": judge_reasons_job}  # prompt id -> job


def job_module(job: str) -> ModuleType:
    if job not in JOBS:
        raise NotImplementedError(f"LLM job {job!r} is not implemented yet (have: {sorted(JOBS)})")
    return JOBS[job]


def model_tag(prompt: Prompt, override: str | None = None) -> str:
    tag = override or load_config("models")["llm"]["models"][prompt.model]
    if not tag or tag.startswith("<"):
        raise SystemExit(f"config/models.yaml has no model for {prompt.model!r} yet; pass --model <ollama tag>")
    return tag


def client_for(prompt: Prompt, tag: str) -> OllamaClient:
    load_env()
    llm = load_config("models")["llm"]
    return OllamaClient({prompt.model: tag}, tag_options=llm.get("tag_options") or {}, num_ctx=llm.get("num_ctx"),
                        prompt_options=llm.get("prompt_options") or {})


def queue_fingerprint(prompt: Prompt, tag: str) -> str:
    """The prompt fingerprint names a model key, not a tag; switching models must re-queue too. A per-prompt
    request option (`llm.prompt_options`, e.g. judge_reason's `think: true`) changes the outputs, so it counts;
    prompts without one keep their old fingerprint."""
    extra = (load_config("models")["llm"].get("prompt_options") or {}).get(prompt.id)
    key = f"{prompt.fingerprint}:{tag}" + (f":{json.dumps(extra, sort_keys=True)}" if extra else "")
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def check_output(mod: Any, output: Any, inputs: dict[str, Any]) -> None:
    """A job's optional `check(output, inputs)`: a rule that needs the inputs (reasons: mixed-up evidence lines).
    It raises ValueError, which the queue counts as a failed attempt and retries."""
    if hasattr(mod, "check"):
        mod.check(output, inputs)


def run_job(job: str, hours: float, model: str | None = None, recheck: bool = False) -> dict[str, float]:
    mod = job_module(job)
    prompt = load_prompt(mod.PROMPT)
    tag = model_tag(prompt, model)
    client = client_for(prompt, tag)
    fp = queue_fingerprint(prompt, tag)
    workers = int(load_config("models")["llm"].get("parallel", 1))
    films = pl.read_parquet(CATALOG / "films.parquet")
    queue = WorkQueue(QUEUE)
    added = queue.enqueue(job, fp, mod.build_items(films))
    if recheck:
        if not hasattr(mod, "check"):
            raise SystemExit(f"job {job} has no check() to recheck its outputs with")
        log.info("recheck: %d done items fail %s.check and are queued again", queue.recheck(job, fp, mod.check), job)
    log.info("%s v%d on %s, fingerprint %s: %d new items, %s; %d workers, %.2f h budget",
             prompt.id, prompt.version, tag, fp, added, queue.counts(job, fp), workers, hours)

    def handler(inputs: dict[str, Any]) -> Any:
        out = mod.postprocess(call_with_validation(client, prompt, inputs))
        check_output(mod, out, inputs)
        return out

    def progress(s: dict[str, float]) -> None:
        log.info("  %s: %d done, %d failed, %d left, %.0f/h, ~%.1f h left",
                 job, s["done"], s["failed"], s["remaining"], s["per_hour"], s["eta_hours"])

    start = time.monotonic()
    stats = queue.run(job, fp, handler, hours, batch=max(8 * workers, 16), workers=workers, progress=progress)
    df = mod.export(queue.outputs(job, fp))
    for _ in range(3):  # jobs whose items depend on earlier outputs (cluster_name: sub-clusters after parents)
        left = hours - (time.monotonic() - start) / 3600
        if stats["remaining"] or left <= 0:
            break
        added = queue.enqueue(job, fp, mod.build_items(films))
        if not added:
            break
        log.info("%s: %d new items from the outputs so far", job, added)
        stats = queue.run(job, fp, handler, left, batch=max(8 * workers, 16), workers=workers, progress=progress)
        df = mod.export(queue.outputs(job, fp))
    log.info("%s session: %d done, %d failed, %d left (%.0f/h, ~%.1f h left); %d results in %s",
             job, stats["done"], stats["failed"], stats["remaining"], stats["per_hour"], stats["eta_hours"],
             df.height, mod.OUTPUT)
    return stats


def benchmark(job: str, n: int, model: str | None = None, seed: int = 0, spotcheck: bool = False,
              source: str | None = None, think: bool | None = None, max_tokens: int | None = None) -> dict[str, Any]:
    """Time N calls on a random sample (no queue, no retries) and save every output for review. With `spotcheck`,
    the sample is the fixed 50 spot-check films instead, so outputs can be read next to their similar lists. With
    `source`, the job builds its items from that file (judge_reason: a saved reason benchmark). `think` overrides
    the tag's `think` option (qwen3: reasoning on or off) and `max_tokens` the prompt's budget, for this run only;
    both are recorded in the summary and the file name."""
    import dataclasses

    mod = job_module(job)
    prompt = load_prompt(mod.PROMPT)
    if max_tokens:
        prompt = dataclasses.replace(prompt, max_tokens=max_tokens)
    tag = model_tag(prompt, model)
    client = client_for(prompt, tag)
    if think is not None:  # overrides models.yaml prompt_options too
        client.prompt_options = {**client.prompt_options, prompt.id: {**client.prompt_options.get(prompt.id, {}),
                                                                      "think": think}}
    workers = int(load_config("models")["llm"].get("parallel", 1))
    films = pl.read_parquet(CATALOG / "films.parquet")
    if source:
        items = mod.benchmark_items(films, source)
    else:
        items = mod.benchmark_items(films) if hasattr(mod, "benchmark_items") else mod.build_items(films)
    if spotcheck:
        wanted = set(pl.read_csv(SPOTCHECK)["qid"].drop_nulls().to_list())
        sample = [it for it in items if it[0] in wanted]
    else:
        sample = random.Random(seed).sample(items, min(n, len(items)))

    def one(item):
        qid, _, inputs = item
        t0 = time.monotonic()
        try:
            c = client.generate(prompt, prompt.render(**inputs))
        except Exception as exc:  # noqa: BLE001 - count transport errors as failures
            return {"qid": qid, "title": inputs.get("title"), "ok": False, "error": f"request: {exc}",
                    "seconds": time.monotonic() - t0}
        row = {"qid": qid, "title": inputs.get("title") or inputs.get("titles"), "seconds": time.monotonic() - t0,
               "prompt_tokens": c.prompt_tokens, "output_tokens": c.output_tokens, "raw": c.text, "inputs": inputs}
        try:
            out = mod.postprocess(prompt.validate(c.text))
            check_output(mod, out, inputs)
            row |= {"ok": True, "output": out}
        except (PromptError, ValueError) as exc:
            row |= {"ok": False, "error": str(exc)}
        return row

    log.info("benchmark %s v%d on %s: %d items, %d workers", prompt.id, prompt.version, tag, len(sample), workers)
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, sample))
    wall = time.monotonic() - start
    ok = [r for r in rows if r["ok"]]
    llm = load_config("models")["llm"]
    summary = {
        "prompt": prompt.id, "version": prompt.version, "fingerprint": prompt.fingerprint, "model": tag,
        "temperature": prompt.temperature, "max_tokens": prompt.max_tokens, "num_ctx": llm.get("num_ctx"),
        "tag_options": client.tag_options.get(tag, {}), "prompt_options": client.prompt_options.get(prompt.id, {}),
        "seed": seed,
        "sample": "spotcheck_50" if spotcheck else f"random {n}", "source": source,
        "started": dt.datetime.fromtimestamp(time.time() - wall).isoformat(timespec="seconds"),
        **client.server_info(tag),
        "items": len(rows), "workers": workers,
        "wall_seconds": round(wall, 1), "per_hour": round(len(rows) / wall * 3600) if wall else 0,
        "valid_share": round(len(ok) / len(rows), 3) if rows else 0.0,
        "mean_output_tokens": round(sum(r.get("output_tokens", 0) for r in rows) / max(len(rows), 1), 1),
        "max_output_tokens": max((r.get("output_tokens", 0) for r in rows), default=0),
        "hit_token_limit": sum(r.get("output_tokens", 0) >= prompt.max_tokens for r in rows),
    }
    if prompt.output == "text" and ok:
        summary["mean_words"] = round(sum(len(r["output"].split()) for r in ok) / len(ok), 1)
    BENCHMARKS.mkdir(parents=True, exist_ok=True)
    name = (f"{prompt.id}{'-spotcheck' if spotcheck else ''}-{re.sub(r'[^A-Za-z0-9.]+', '_', tag)}"
            f"{'' if think is None else ('-think' if think else '-nothink')}")
    path = BENCHMARKS / f"{name}-{dt.datetime.now():%Y%m%d-%H%M%S}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        f.write(json.dumps({"summary": summary}) + "\n")
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for k, v in summary.items():
        log.info("  %-20s %s", k, v)
    log.info("outputs: %s", path)
    return summary
