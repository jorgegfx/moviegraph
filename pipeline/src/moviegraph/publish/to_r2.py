"""Sync the static JSON (data/site/<variant>/: movie, cluster and graph files and map.json) to Cloudflare R2.

Each run goes under its own prefix, `<run_id>/`, so a publish never changes what the live site reads: the site
switches when NEXT_PUBLIC_CDN_BASE is pointed at the new prefix and Vercel redeploys, and older prefixes stay as a
rollback. Files are stored gzipped (`Content-Encoding: gzip`, about a fifth of the size) with a one-year immutable
cache header, since a prefix never changes once written.

Resumable: a rerun lists the prefix and skips every file whose stored ETag (the MD5 of the gzipped bytes, for a
single PUT) matches. `<run_id>/_manifest.json` is written last, after the object count is checked, and marks the
upload complete; the Neon step refuses to run without it.

Settings come from the repo-root .env: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from ..settings import SITE, load_env

MANIFEST = "_manifest.json"
CACHE_CONTROL = "public, max-age=31536000, immutable"


def client() -> Any:
    """An S3 client for the account's R2 endpoint."""
    import boto3
    from botocore.config import Config

    load_env()
    return boto3.client(
        "s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
        # Send checksums only when an operation requires them; R2 has rejected some of boto3's newer defaults.
        config=Config(request_checksum_calculation="when_required", response_checksum_validation="when_required",
                      retries={"max_attempts": 8, "mode": "adaptive"}, max_pool_connections=32),
    )


def bucket() -> str:
    load_env()
    return os.environ.get("R2_BUCKET") or "moviegraph"


def local_files(site: Path) -> list[tuple[str, Path]]:
    """(key below the run prefix, path) for every JSON file of the site folder, sorted."""
    return sorted((p.relative_to(site).as_posix(), p) for p in site.rglob("*.json"))


def gz(data: bytes) -> bytes:
    """Deterministic gzip (no timestamp), so unchanged files keep their MD5 across runs."""
    return gzip.compress(data, compresslevel=9, mtime=0)


def stored(s3: Any, bkt: str, prefix: str) -> dict[str, str]:
    """Key -> ETag (quotes stripped) of every object under the prefix."""
    out: dict[str, str] = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bkt, Prefix=prefix):
        for o in page.get("Contents", []):
            out[o["Key"]] = o["ETag"].strip('"')
    return out


def manifest(run_id: str, s3: Any | None = None, bkt: str | None = None) -> dict[str, Any] | None:
    """The run's manifest, or None if the upload never finished."""
    s3, bkt = s3 or client(), bkt or bucket()
    try:
        body = s3.get_object(Bucket=bkt, Key=f"{run_id}/{MANIFEST}")["Body"].read()
    except s3.exceptions.NoSuchKey:
        return None
    return json.loads(body)


def upload(variant: str, run_id: str, s3: Any | None = None, bkt: str | None = None, workers: int = 16,
           progress: Callable[[int, int], None] | None = None) -> dict[str, Any]:
    """Upload data/site/<variant>/ to <bucket>/<run_id>/ and write the manifest. Returns counts."""
    s3, bkt = s3 or client(), bkt or bucket()
    site = SITE / variant
    files = local_files(site)
    if not files:
        raise SystemExit(f"no JSON files in {site}; run `moviegraph graph` and `moviegraph site-json` first")
    prefix = f"{run_id}/"
    have = stored(s3, bkt, prefix)

    def one(item: tuple[str, Path]) -> tuple[str, str, int, int]:
        key, path = item
        raw = path.read_bytes()
        body = gz(raw)
        md5 = hashlib.md5(body).hexdigest()
        if have.get(prefix + key) == md5:
            return key, md5, len(raw), 0
        s3.put_object(Bucket=bkt, Key=prefix + key, Body=body, ContentType="application/json",
                      ContentEncoding="gzip", CacheControl=CACHE_CONTROL)
        return key, md5, len(raw), len(body)

    done: list[tuple[str, str, int, int]] = []
    with ThreadPoolExecutor(workers) as pool:
        for r in pool.map(one, files):
            done.append(r)
            if progress and len(done) % 500 == 0:
                progress(len(done), len(files))
    keys = set(stored(s3, bkt, prefix)) - {prefix + MANIFEST}
    missing = {prefix + k for k, _ in files} - keys
    if missing:
        raise SystemExit(f"{len(missing)} files missing from {bkt}/{prefix} after upload, e.g. {sorted(missing)[:3]}; rerun")
    digest = hashlib.sha256("\n".join(f"{k} {m}" for k, m, _, _ in done).encode()).hexdigest()
    put = [d for d in done if d[3]]
    man = {"run_id": run_id, "variant": variant, "files": len(done), "bytes": sum(d[2] for d in done),
           "digest": digest, "counts": {top: sum(1 for k, *_ in done if k.split("/")[0] == top)
                                        for top in sorted({k.split("/")[0] for k, *_ in done})}}
    s3.put_object(Bucket=bkt, Key=prefix + MANIFEST, Body=json.dumps(man, indent=2).encode(),
                  ContentType="application/json", CacheControl="no-cache")
    return {**man, "uploaded": len(put), "skipped": len(done) - len(put), "gzip_bytes_sent": sum(d[3] for d in put)}
