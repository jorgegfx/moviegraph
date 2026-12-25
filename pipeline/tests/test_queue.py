from moviegraph.llm.queue import WorkQueue


def test_queue_resumes_and_skips_done(tmp_path):
    q = WorkQueue(tmp_path / "q.db")
    items = [(f"Q{i}", float(i), {"n": i}) for i in range(10)]
    assert q.enqueue("reason", "fp1", items) == 10
    assert q.enqueue("reason", "fp1", items) == 0  # idempotent

    calls = []
    def handler(inp):
        calls.append(inp["n"])
        return {"ok": inp["n"]}
    stats = q.run("reason", "fp1", handler, hours=1)
    assert stats["done"] == 10 and stats["remaining"] == 0
    assert calls[0] == 9  # most popular first

    # new prompt version -> new fingerprint -> requeued
    assert q.enqueue("reason", "fp2", items) == 10


def test_queue_retries_then_fails(tmp_path):
    q = WorkQueue(tmp_path / "q.db")
    q.enqueue("themes", "fp", [("Q1", 1.0, {})])
    def boom(_):
        raise ValueError("bad output")
    q.run("themes", "fp", boom, hours=1, max_attempts=2)
    row = q.db.execute("SELECT status, attempts FROM jobs").fetchone()
    assert row == ("failed", 2)


def test_queue_recheck_requeues_done_items_that_fail_a_new_check(tmp_path):
    q = WorkQueue(tmp_path / "q.db")
    q.enqueue("reason", "fp", [(f"Q{i}", float(i), {"n": i}) for i in range(4)])
    q.run("reason", "fp", lambda inp: inp["n"], hours=1)

    def odd_fails(out, inputs):
        assert out == inputs["n"]
        if out % 2:
            raise ValueError("odd")
    assert q.recheck("reason", "fp", odd_fails) == 2
    assert q.counts("reason", "fp") == {"done": 2, "pending": 2}
    assert q.db.execute("SELECT MAX(attempts) FROM jobs WHERE status='pending'").fetchone()[0] == 0
    q.run("reason", "fp", lambda inp: inp["n"] * 10, hours=1)
    assert dict(q.outputs("reason", "fp")) == {"Q0": 0, "Q1": 10, "Q2": 2, "Q3": 30}
