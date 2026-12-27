import Link from "next/link";

export const metadata = { title: "About · MovieGraph" };

// The eval numbers below are copied from docs/eval-runs.md (E44, 2026-12-27). Update them with each published run.
const CHECKS: [string, string, string, string][] = [
  ["Users who liked one film liked its similar films too (MovieLens co-rating)", "3.97× random", "≥ 3×", "pass"],
  ["Similar films share a genre", "94.7%", "≥ 80%", "pass"],
  ["Films with a full list of similar films", "100%", "≥ 99%", "pass"],
  ["Clusters are well separated (DBCV)", "0.44", "≥ 0.30", "pass"],
  ["Largest cluster's share of all films", "7.4%", "≤ 10%", "pass"],
  ["Cluster names that make false claims about their films", "0", "0", "pass"],
  ["Reasons supported by their evidence (LLM judge, 1,000 sampled, 95% lower bound)", "95.8%", "≥ 95%", "pass"],
  ["Search relevance, nDCG@10 (60 AI-drafted queries)", "0.63", "≥ 0.60", "pass"],
  ["Search results that exist in the catalog", "100%", "100%", "pass"],
  ["The reason judge agrees with reference labels (200 sentences, labelled by an AI assistant)", "97.5%", "≥ 90%", "pass"],
];

export default function About() {
  return (
    <main className="about">
      <h1>About MovieGraph</h1>
      <p className="lede muted">Similar movies for 10,000 films, each with a one-sentence reason, grouped into clusters and
        drawn as a map. Everything is computed offline from open data with local open models; the site only serves the
        results.</p>

      <h2>How similar films are found</h2>
      <p>Each film is described by several blocks of numbers, and two films are similar when their blocks are close.
        The weights below are the defaults; the sliders on each movie page change them.</p>
      <ul>
        <li><strong>Movie document (60%):</strong> one text per film (genres, director, writers and stars, themes, a
          summary of the critics&apos; reception and the plot) embedded with the open model bge-small.</li>
        <li><strong>Premise (25%):</strong> a short premise, kind and tone written by a local LLM from the plot and the
          critics&apos; reception, embedded on its own, so films with the same setup match even when their plots are told
          differently.</li>
        <li><strong>Style (10%):</strong> the film movement or national tradition the same LLM names, such as &ldquo;Hong
          Kong wuxia&rdquo;, when a film clearly belongs to one.</li>
        <li><strong>Era (5%):</strong> the release year.</li>
      </ul>
      <p>Films in the same series are listed apart, and at most two films by the same director appear in the main list.
        This combination was picked from 20 variants because MovieLens users who liked one film liked its matches most
        often. On 112 held-out pairs of films that should match, it finds 55% in the top 20, against 33% for a hand-built
        mix of genre, crew and plot features.</p>

      <h2>Reasons</h2>
      <p>For each film&apos;s top 5 matches, a local open model (Llama 3.1 8B) writes one sentence of at most 25 words. It
        sees only evidence about the pair: the two kinds of similarity that stand out most and the themes, genres and
        people the films share. A different model (Qwen3 8B) then checks a random 1,000 sentences against that evidence.
        Pairs without a sentence show short labels such as &ldquo;same director&rdquo;.</p>

      <h2>Clusters and the map</h2>
      <p>The films are grouped in two levels (66 broad clusters and their sub-clusters) with UMAP and HDBSCAN, over the
        same similarity. Each cluster&apos;s name and description were written by the local model from its films and
        checked by the second model. The <Link href="/graph">map</Link> places the 2,000 most-viewed films in two
        dimensions; <em>bridge films</em> are linked into three or more clusters.</p>

      <h2>Search</h2>
      <p>Search reads &ldquo;like &lt;title&gt;&rdquo;, genre words and years from the query, then ranks the films whose
        movie document is closest in meaning to the rest of the query. No LLM runs when you search.</p>

      <h2>How it is checked</h2>
      <p>A set of checks must all pass before results are published. Latest run, 27 December 2026:</p>
      <table className="checks">
        <thead><tr><th>Check</th><th>Result</th><th>Needed</th><th /></tr></thead>
        <tbody>
          {CHECKS.map(([what, value, bar, state]) => (
            <tr key={what}><td>{what}</td><td>{value}</td><td>{bar}</td><td className={state}>{state}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">Limits worth knowing: the search queries and their grades were drafted by an AI assistant,
        and grading a system&apos;s own results tends to be lenient (counting only the grades written before any search
        gives 0.24). The reason check uses an LLM judge; its reference labels were written by an AI assistant, not a
        person, and only 4 of the 200 sentences were unsupported, so it says more about false alarms than about
        missed errors. MovieLens ratings measure what people watch and like together, which is not the same as
        similarity.</p>

      <h2>Data and credits</h2>
      <p>
        Film data comes from <a href="https://www.wikidata.org">Wikidata</a> (CC0) and{" "}
        <a href="https://en.wikipedia.org">Wikipedia</a>. Text derived from Wikipedia articles, including overviews,
        summaries, themes, premises, cluster descriptions and similarity reasons, is shared under{" "}
        <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. Each movie page links its source
        article. Popularity is Wikipedia pageviews over the last 12 months. MovieLens ratings
        (<a href="https://grouplens.org/datasets/movielens/">GroupLens</a>) were used only to evaluate, offline; none are
        shown or published.
      </p>
      <p>Links to TMDB and IMDb pages are provided for convenience; no data or images from those sites are used. The
        site shows no posters, because film posters are copyrighted and no free source covers most films.</p>
      <h2>Source code</h2>
      <p>The pipeline, the evals and this site are open source on{" "}
        <a href="https://github.com/jorgegfx/moviegraph">GitHub (jorgegfx/moviegraph)</a>.</p>
      <h2>Privacy</h2>
      <p>Visits are counted with{" "}
        <a href="https://www.cloudflare.com/web-analytics/">Cloudflare Web Analytics</a>, which sets no cookies and
        stores nothing in your browser. The site has no accounts and keeps no record of
        who searched for what; the hosting provider (Vercel) keeps its usual short-lived request logs.</p>
      <p>This is a non-commercial portfolio project.</p>
    </main>
  );
}
