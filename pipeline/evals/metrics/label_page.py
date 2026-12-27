"""A local page for labelling reasons by hand (`moviegraph label-page`): one self-contained HTML file, opened in a
browser from disk, no server and no network. Nothing is sent anywhere; progress is kept in the browser's
localStorage, and "Export CSV" downloads the labels, which `merge` writes into evals/datasets/reason_labels.csv.

The page shows, per row, the two films, the evidence and the sentence, and nothing else: no judge verdict and no
AI label (llm-findings F25: the AI-labelled copy, movie_similarity_validated.csv, is not read). Its one aid is
mechanical: each word of the sentence is shaded by whose evidence line holds its stem (first 5 letters): both films
or a shared line (green), only film A (blue), only film B (purple), or none (amber); stop words and "film(s)",
"both", "A", "B" stay plain. From 2026-12-26 (v2) the page states the rule that a claim about both films needs
evidence for both: the first pass had read `y` as "the words are in the evidence" (journal 2026-12-26). The aid
directs attention and decides nothing.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import polars as pl

from .reason_labels import LABELS

PLAIN = {"a", "an", "and", "the", "of", "in", "on", "with", "for", "to", "by", "as", "at", "or", "is", "are", "be",
         "both", "film", "films", "movie", "movies", "their", "its", "it", "that", "this", "these", "while", "also",
         "each", "other", "one", "two", "share", "shares", "sharing", "similar", "they", "them", "from", "which",
         "about", "into", "have", "has", "being", "set", "like", "where", "there", "s", "tone", "tones", "style",
         "styles", "premise", "premises", "theme", "themes", "genre", "genres", "feature", "features", "featuring"}


def stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z0-9]+", text.lower())}


def film_stems(evidence: str) -> dict[str, set[str]]:
    """Stems of the evidence by whose line they are on: "a" ("… of A: …"), "b" ("… of B: …"), "shared"
    ("Shared …: …"; "none" left out)."""
    out: dict[str, set[str]] = {"a": set(), "b": set(), "shared": set()}
    for line in evidence.splitlines():
        head, _, value = line.partition(":")
        who = "a" if re.search(r"\bof A$", head) else "b" if re.search(r"\bof B$", head) else \
            "shared" if head.startswith("Shared") else None
        if who and value.strip().lower() != "none":
            out[who] |= stems(value)
    return out


def marks(sentence: str, evidence: str) -> list[tuple[str, str]]:
    """The sentence as (text, class) runs, by whose evidence line holds the word's stem: "both" (a shared line, or
    lines of both films), "a" or "b" (only that film's lines), "miss" (no line), "" (plain or punctuation). A word
    shaded "a" in a sentence about both films is the case the rule rejects (2026-12-26, datasets README)."""
    ev = film_stems(evidence)
    out = []
    for tok in re.findall(r"[A-Za-z0-9]+|[^A-Za-z0-9]+", sentence):
        if not tok[0].isalnum() or tok.lower() in PLAIN or (len(tok) == 1 and tok in "AB"):
            out.append((tok, ""))
            continue
        st = tok.lower()[:5]
        a, b = st in ev["a"], st in ev["b"]
        out.append((tok, "both" if st in ev["shared"] or (a and b) else "a" if a else "b" if b else "miss"))
    return out


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Reason labels</title>
<style>
 body{font:16px/1.5 system-ui,sans-serif;max-width:860px;margin:24px auto;padding:0 16px;color:#1d1d1f;background:#fafaf8}
 h1{font-size:18px;margin:0 0 4px} .muted{color:#6b6b6b;font-size:13px}
 .bar{height:6px;background:#e4e4e0;border-radius:3px;margin:10px 0 18px}.bar>div{height:6px;background:#3a7d44;border-radius:3px}
 .films{font-weight:600;margin-bottom:8px} pre{white-space:pre-wrap;background:#fff;border:1px solid #e4e4e0;border-radius:6px;padding:12px;font:14px/1.5 ui-monospace,Consolas,monospace;margin:0 0 14px}
 .sentence{font-size:19px;background:#fff;border:1px solid #e4e4e0;border-radius:6px;padding:14px;margin-bottom:14px}
 .judge{background:#eef1f8;border:1px solid #d5dbea;border-radius:6px;padding:10px 14px;margin-bottom:14px;font-size:15px}.judge:empty{display:none}
 .both{background:#d9efd9;border-radius:3px} .a{background:#d8e6fb;border-radius:3px} .b{background:#ead9f7;border-radius:3px} .miss{background:#fbe3c2;border-radius:3px}
 .rule{background:#fff8e1;border:1px solid #ecd9a0;border-radius:6px;padding:8px 12px;margin:8px 0;font-size:15px}
 .state{font-weight:700;font-size:15px;margin:6px 0} .y{color:#2e6b36} .n{color:#a3372b}
 input[type=text]{width:100%;padding:8px;font:inherit;border:1px solid #c9c9c4;border-radius:6px;box-sizing:border-box}
 button{font:inherit;padding:6px 12px;margin-right:6px;border:1px solid #c9c9c4;border-radius:6px;background:#fff;cursor:pointer}
 kbd{border:1px solid #c9c9c4;border-bottom-width:2px;border-radius:4px;padding:0 5px;font-size:12px;background:#fff}
</style></head><body>
<h1>__TITLE__</h1>
__INTRO__
<div class="muted">Is every claim in the sentence stated by the evidence? <kbd>Y</kbd> supported, <kbd>N</kbd> not (then type a note, <kbd>Enter</kbd> to go on), <kbd>&larr;</kbd> <kbd>&rarr;</kbd> move, <kbd>J</kbd> next unlabelled. Shading is word matching only, by whose evidence line the word is on: <span class="both">both films or shared</span>, <span class="a">only film A</span>, <span class="b">only film B</span>, <span class="miss">no line</span>. It does not judge the claim.</div>
<div class="rule"><b>Rule:</b> <kbd>Y</kbd> only if the evidence states every claim <i>for the film or films the sentence says it of</i>. "Both films are X" needs X for both films: a word shaded only A or only B in a claim about both makes it <kbd>N</kbd>. Words may differ in form ("thriller" / "thrillers") but not in meaning.</div>
<div class="bar"><div id="bar"></div></div>
<div class="muted" id="pos"></div>
<div class="films" id="films"></div>
<pre id="evidence"></pre>
<div class="sentence" id="sentence"></div>
<div class="judge" id="judge"></div>
<div class="state" id="state"></div>
<input type="text" id="note" placeholder="note (optional; for N: which claim is not in the evidence)">
<p><button id="exp">Export CSV</button><button id="clear">Clear this label</button><span class="muted" id="saved"></span></p>
<script>
const ROWS = __ROWS__;
const KEY = __KEY__;
let labels = JSON.parse(localStorage.getItem(KEY) || "{}"), i = 0;
const $ = id => document.getElementById(id);
function save(){ localStorage.setItem(KEY, JSON.stringify(labels)); $("saved").textContent = " saved"; }
function done(){ return ROWS.filter(r => labels[r.item_id] && labels[r.item_id].supported).length; }
function show(){
  const r = ROWS[i], l = labels[r.item_id] || {};
  $("pos").textContent = `Row ${i+1} of ${ROWS.length} · ${done()} labelled`;
  $("bar").style.width = (100*done()/ROWS.length) + "%";
  $("films").textContent = `A: ${r.film_a}   ·   B: ${r.film_b}`;
  $("evidence").textContent = r.evidence;
  const s = $("sentence"); s.textContent = "";
  for (const [t, c] of r.marks){ const e = document.createElement("span"); e.textContent = t; if (c) e.className = c; s.appendChild(e); }
  $("state").innerHTML = l.supported === "y" ? '<span class="y">Y: supported</span>' : l.supported === "n" ? '<span class="n">N: not supported</span>' : '<span class="muted">not labelled</span>';
  $("judge").textContent = r.judge ? "The judge said: " + r.judge : "";
  $("note").value = l.note || ""; $("saved").textContent = "";
}
function set(v){ const r = ROWS[i]; labels[r.item_id] = {supported: v, note: $("note").value}; save(); show(); }
function go(d){ i = Math.max(0, Math.min(ROWS.length-1, i+d)); show(); }
function nextOpen(){ for (let k = 1; k <= ROWS.length; k++){ const j = (i+k) % ROWS.length; if (!(labels[ROWS[j].item_id]||{}).supported){ i = j; show(); return; } } }
document.addEventListener("keydown", e => {
  if (document.activeElement === $("note")){
    if (e.key === "Enter"){ const r = ROWS[i]; labels[r.item_id] = {...(labels[r.item_id]||{}), note: $("note").value}; save(); $("note").blur(); go(1); }
    if (e.key === "Escape") $("note").blur();
    return;
  }
  const k = e.key.toLowerCase();
  if (k === "y"){ set("y"); go(1); }
  else if (k === "n"){ set("n"); $("note").focus(); e.preventDefault(); }
  else if (e.key === "ArrowRight") go(1);
  else if (e.key === "ArrowLeft") go(-1);
  else if (k === "j") nextOpen();
});
$("note").addEventListener("input", () => { const r = ROWS[i]; if (labels[r.item_id]){ labels[r.item_id].note = $("note").value; save(); } });
$("clear").onclick = () => { delete labels[ROWS[i].item_id]; save(); show(); };
$("exp").onclick = () => {
  const q = v => '"' + String(v ?? "").replace(/"/g, '""') + '"';
  const lines = ["item_id,supported,note"].concat(ROWS.map(r => [r.item_id, (labels[r.item_id]||{}).supported, (labels[r.item_id]||{}).note].map(q).join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\\ufeff" + lines.join("\\r\\n")], {type: "text/csv"}));
  a.download = __EXPORT__; a.click();
};
i = Math.max(0, ROWS.findIndex(r => !(labels[r.item_id]||{}).supported)); show();
</script></body></html>
"""


RECHECK_SEED = 20261226
RECHECK_INTRO = ('<p class="muted"><b>Recheck, slowly.</b> For each sentence, find the line of the evidence that '
                 "states each of its claims (each genre, theme, tone, style, person) and that it is said of the "
                 "right film. Answer <kbd>N</kbd> if any claim has no such line.</p>")


JUDGED_INTRO = ('<p class="muted"><b>The judge rejected these.</b> Its reason is shown under each sentence. Decide '
                'yourself: <kbd>Y</kbd> if the evidence does state every claim (the judge is wrong), <kbd>N</kbd> if '
                "it does not (the judge is right). A note on why helps.</p>")


def judge_rejections(judge_runs: list[Path]) -> dict[str, str]:
    """item id -> the judge's unsupported claims, for every sentence the judge rejected in `judge_runs`."""
    from .reason_labels import _rows

    out: dict[str, str] = {}
    for run in judge_runs:
        for r in _rows(run):
            if r.get("ok") and not r["output"]["supported"]:
                claims = r["output"].get("unsupported_claims") or []
                out[r["qid"]] = "unsupported: " + "; ".join(map(str, claims)) if claims else "not supported"
            elif r.get("ok"):
                out.pop(r["qid"], None)  # a later run's verdict wins, as in judge_verdicts
    return out


def write_page(out: Path, path: Path = LABELS, recheck: int | None = None,
               judged: dict[str, str] | None = None) -> int:
    """The page for the rows of `path`; returns the row count. Refuses a file that already has labels. With
    `recheck`, a blind random `recheck` rows (seed RECHECK_SEED, their own order), with their own saved progress and
    export file, so no earlier answer is shown."""
    import random

    df = pl.read_csv(path, infer_schema=False)
    if df["supported"].fill_null("").str.strip_chars().ne("").any():
        raise SystemExit(f"{path} already has labels; the page is for a blank file")
    rows = [{"item_id": r["item_id"], "film_a": r["film_a"], "film_b": r["film_b"], "evidence": r["evidence"],
             "marks": marks(r["sentence"], r["evidence"])} for r in df.iter_rows(named=True)]
    # v2 (2026-12-26): the "both films" rule and per-film shading. v3 (2026-12-26, later): the same page with fresh
    # saved progress and export, so neither earlier pass (v1 not merged; v2 200 `y` in 94 s, not merged) is loaded.
    # v4 (2026-12-27): fresh progress and export again; the v3 pass (200 `y`, merged, E41) is kept in
    # data/labels/reason_labels_v3_merged.csv
    title, key, export, intro = ("Reason labels", f"reason-labels-v4:{path.name}", "reason_labels_v4_export.csv", "")
    if judged is not None:  # the judge's rejections, each with its reason: labelled with the verdict in view
        rows = [r | {"judge": judged[r["item_id"]]} for r in rows if r["item_id"] in judged]
        title, key, export, intro = (f"Reason labels: the judge's {len(rows)} rejections",
                                     f"reason-labels-judged:{path.name}", "reason_labels_judged_export.csv",
                                     JUDGED_INTRO)
    elif recheck:
        rows = random.Random(RECHECK_SEED).sample(rows, recheck)
        title, key, export, intro = (f"Reason labels: recheck of {recheck}", f"reason-labels-recheck:{path.name}",
                                     "reason_labels_recheck_export.csv", RECHECK_INTRO)
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    out.parent.mkdir(parents=True, exist_ok=True)
    page = (PAGE.replace("__ROWS__", data).replace("__KEY__", json.dumps(key)).replace("__EXPORT__", json.dumps(export))
            .replace("__TITLE__", title).replace("__INTRO__", intro))
    out.write_text(page, encoding="utf-8")
    return len(rows)


def compare(first: Path, second: Path) -> dict[str, Any]:
    """Two exports of the same rows (the full pass and the blind recheck): agreement on the recheck's rows, and the
    rows that changed."""
    a = dict(pl.read_csv(first, infer_schema=False).select("item_id", "supported").iter_rows())
    b = pl.read_csv(second, infer_schema=False).filter(pl.col("supported").fill_null("") != "")
    changed = [(i, a.get(i), v, n) for i, v, n in b.select("item_id", "supported", "note").iter_rows() if a.get(i) != v]
    return {"rechecked": b.height, "same": b.height - len(changed), "changed": changed}


def merge(export: Path, path: Path = LABELS) -> dict[str, Any]:
    """Writes the exported `supported` and `note` into `path`, matched on item_id; every row must be in the export
    with `y` or `n`. Returns the counts."""
    ex = pl.read_csv(export, infer_schema=False).with_columns(
        pl.col("supported").fill_null("").str.strip_chars().str.to_lowercase(), pl.col("note").fill_null(""))
    df = pl.read_csv(path, infer_schema=False)
    if set(ex["item_id"]) != set(df["item_id"]):
        raise SystemExit("the export's rows are not the label file's rows")
    if bad := ex.filter(~pl.col("supported").is_in(["y", "n"])).height:
        raise SystemExit(f"{bad} rows are not labelled y or n yet")
    out = df.drop("supported", "note").join(ex.select("item_id", "supported", "note"), on="item_id", how="left")
    out = out.select(df.columns)
    out.write_csv(path, include_bom=True)
    return {"rows": out.height, "y": int((out["supported"] == "y").sum()), "n": int((out["supported"] == "n").sum())}
