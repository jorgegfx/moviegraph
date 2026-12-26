"""Publish: the R2 sync against a fake S3 client, the gate and freshness checks, the schema rewrite."""
import datetime as dt
import gzip
import hashlib
import json
import os

import pytest

from moviegraph.publish import release, to_postgres, to_r2


class NoSuchKey(Exception):
    pass


class FakeS3:
    """The few S3 calls to_r2 makes, over a dict; ETag is the MD5 of the body, as R2 gives for a single PUT."""

    class exceptions:
        NoSuchKey = NoSuchKey

    def __init__(self):
        self.objects, self.puts = {}, []

    def put_object(self, Bucket, Key, Body, **kw):
        self.objects[Key] = (Body, kw)
        self.puts.append(Key)

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise NoSuchKey(Key)
        body = self.objects[Key][0]
        return {"Body": type("B", (), {"read": lambda self: body})()}

    def get_paginator(self, name):
        objs = self.objects

        class P:
            def paginate(self, Bucket, Prefix):
                yield {"Contents": [{"Key": k, "ETag": f'"{hashlib.md5(b).hexdigest()}"'}
                                    for k, (b, _) in objs.items() if k.startswith(Prefix)]}
        return P()


@pytest.fixture
def site(tmp_path, monkeypatch):
    s = tmp_path / "site" / "v"
    for sub, n in [("movie", 3), ("graph", 3), ("cluster", 2)]:
        (s / sub).mkdir(parents=True)
        for i in range(n):
            (s / sub / f"Q{i}.json").write_text(json.dumps({"qid": f"Q{i}", "sub": sub}))
    (s / "map.json").write_text('{"nodes": []}')
    monkeypatch.setattr(to_r2, "SITE", tmp_path / "site")
    return s


def test_r2_upload_gzips_resumes_and_writes_manifest(site):
    s3 = FakeS3()
    out = to_r2.upload("v", "run1", s3=s3, bkt="b", workers=2)
    assert out["files"] == 9 and out["uploaded"] == 9 and out["counts"] == {"cluster": 2, "graph": 3, "map.json": 1, "movie": 3}
    body, kw = s3.objects["run1/movie/Q0.json"]
    assert json.loads(gzip.decompress(body)) == {"qid": "Q0", "sub": "movie"}
    assert kw["ContentEncoding"] == "gzip" and kw["ContentType"] == "application/json" and "immutable" in kw["CacheControl"]
    assert s3.puts[-1] == "run1/_manifest.json"  # last, after the count check
    assert to_r2.manifest("run1", s3=s3, bkt="b")["digest"] == out["digest"]
    # A rerun sends only what changed; the manifest digest is the same when nothing did.
    s3.puts.clear()
    (site / "movie" / "Q1.json").write_text('{"changed": true}')
    again = to_r2.upload("v", "run1", s3=s3, bkt="b", workers=2)
    assert again["uploaded"] == 1 and again["skipped"] == 8 and "run1/movie/Q1.json" in s3.puts
    assert again["digest"] != out["digest"]
    assert to_r2.manifest("other", s3=s3, bkt="b") is None


def test_gzip_is_deterministic():
    assert to_r2.gz(b'{"a": 1}') == to_r2.gz(b'{"a": 1}')


def test_schema_keeps_pipeline_runs_history():
    sql = to_postgres.schema_sql()
    assert "CREATE TABLE IF NOT EXISTS pipeline_runs (" in sql
    assert "CREATE TABLE movies (" in sql  # the data tables are recreated


GOOD = {"co_rating_vs_random": 3.9, "genre_coherence": 0.95, "coverage": 1.0, "dbcv": 0.44,
        "largest_cluster_share_max": 0.07, "cluster_name_false_claims_max": 0, "reason_faithfulness": 0.954,
        "judge_human_agreement": 0.92, "search_ndcg10": 0.63, "search_grounding": 1.0}


@pytest.fixture
def world(tmp_path, monkeypatch, site):
    """Measured inputs older than the run, and site JSON newer than them."""
    data = tmp_path / "data"
    inputs = []
    for p in ["similars/v.parquet", "clusters/v/assignments.parquet", "llm/reasons.parquet",
              "features/v/movie_docs.parquet", "features/v/movie_doc.parquet"]:
        f = data / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")
        inputs.append(f)
    old = (dt.datetime.now() - dt.timedelta(hours=2)).timestamp()
    for f in inputs:
        os.utime(f, (old, old))
    monkeypatch.setattr(release, "DATA", data)
    monkeypatch.setattr(release, "measured_inputs", lambda v: inputs)
    monkeypatch.setattr(release.run_registry, "config_hashes", lambda: {"weights": "abc"})
    record = {"run_id": "r", "started_at": (dt.datetime.now() - dt.timedelta(hours=1)).astimezone().isoformat(),
              "config_hashes": {"weights": "abc"}, "movie_count": 3, "eval_scores": dict(GOOD)}
    return record, inputs, site


def test_publish_checks_pass_on_a_fresh_passing_run(world):
    record, _, site = world
    assert release.problems(record, "v", site) == []


def test_publish_refuses_a_failing_or_missing_gate_check(world):
    record, _, site = world
    del record["eval_scores"]["judge_human_agreement"]
    record["eval_scores"]["search_ndcg10"] = 0.5
    found = release.problems(record, "v", site)
    assert "gate: judge_human_agreement: missing" in found
    assert any(f.startswith("gate: search_ndcg10") for f in found)


def test_publish_refuses_stale_inputs_or_incomplete_site(world, monkeypatch):
    record, inputs, site = world
    os.utime(inputs[0], None)  # rewritten after the run started
    monkeypatch.setattr(release.run_registry, "config_hashes", lambda: {"weights": "changed"})
    (site / "movie" / "Q2.json").unlink()
    found = release.problems(record, "v", site)
    assert any("similars/v.parquet changed after the run" in f for f in found)
    assert any("config/weights.yaml changed" in f for f in found)
    assert any("2 files in movie/, expected 3" in f for f in found)
    assert any("map.json is older than the inputs" in f for f in found)
