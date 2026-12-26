"use client";
// The similar-movies list with weight sliders. Untouched sliders show the pipeline's stored order (what the evals
// measured); moving one re-ranks the 50 stored candidates in the browser (lib/reweight.ts), which with a film's
// missing blocks can differ slightly from the pipeline's own ranking (docs/pipeline.md).
import Link from "next/link";
import { useMemo, useState } from "react";
import { DEFAULTS, GROUPS, isDefault, toWeights, type GroupValues } from "@/lib/blocks";
import { reweight } from "@/lib/reweight";
import type { Candidate } from "@/lib/types";

const SHOWN = 20;

export default function Similars({ candidates, directorCap }: { candidates: Candidate[]; directorCap: number | null }) {
  const [values, setValues] = useState<GroupValues>(DEFAULTS);
  const untouched = isDefault(values);
  const list = useMemo(
    () => (untouched ? candidates.slice(0, SHOWN) : reweight(candidates, toWeights(values), SHOWN, directorCap)),
    [candidates, values, untouched, directorCap],
  );

  return (
    <section className="similars">
      <div className="similars-head">
        <h2>Similar movies</h2>
        {!untouched && <button className="link-button" onClick={() => setValues(DEFAULTS)}>Reset weights</button>}
      </div>
      <details className="weights" open={!untouched}>
        <summary>Adjust what counts as similar</summary>
        {GROUPS.map((g) => (
          <label key={g.id} className="slider">
            <span className="slider-label">{g.label}<small>{g.hint}</small></span>
            <input type="range" min={0} max={100} step={5} value={values[g.id]}
                   onChange={(e) => setValues({ ...values, [g.id]: Number(e.target.value) })} />
            <output>{values[g.id]}</output>
          </label>
        ))}
        <p className="muted">Weights are relative: only their proportions matter. The list re-ranks the 50 stored candidates.</p>
      </details>
      <ol className="candidates">
        {list.map((c) => (
          <li key={c.qid}>
            <div className="cand-title">
              <Link href={`/movie/${c.qid}`}>{c.title}</Link> <span className="muted">({c.year})</span>
              <span className="score" title="cosine similarity under the current weights">{c.score.toFixed(2)}</span>
            </div>
            {c.reason_text ? <p className="reason">{c.reason_text}</p> : null}
            {c.reason_labels.length > 0 && (
              <ul className="chips">{c.reason_labels.map((l) => <li key={l}>{l}</li>)}</ul>
            )}
          </li>
        ))}
      </ol>
      {list.length === 0 && <p className="muted">Every weight is zero: move a slider up.</p>}
    </section>
  );
}
