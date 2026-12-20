"""Lead paragraph, Plot and Reception text from English Wikipedia.

Fetches each article as plain text (TextExtracts, one article per request) and splits it on its
``== Heading ==`` lines. Wikipedia text is CC BY-SA 4.0 (ADR 0001).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ..fetch import CachedClient, parallel_map

API_URL = "https://en.wikipedia.org/w/api.php"
HEADING = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$", re.MULTILINE)

PLOT_HEADINGS = {"plot", "plot summary", "synopsis", "story", "summary", "premise"}
RECEPTION_HEADINGS = {"reception", "critical reception", "critical response", "release and reception",
                      "reception and legacy", "critical reaction"}
CRITICAL_SUB = ("critical", "critics", "reviews")
NOT_CRITICAL_SUB = ("box office", "accolade", "award", "home media", "audience", "commercial", "ratings")


@dataclass
class Section:
    level: int
    heading: str
    text: str  # own text, without subsections


def split_sections(extract: str) -> tuple[str, list[Section]]:
    """Return (lead text, sections in document order)."""
    matches = list(HEADING.finditer(extract))
    lead = extract[: matches[0].start()] if matches else extract
    sections = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(extract)
        sections.append(Section(len(m.group(1)), m.group(2).strip(), extract[m.end():end].strip()))
    return lead.strip(), sections


def _subtree(sections: list[Section], i: int) -> list[Section]:
    out = [sections[i]]
    for s in sections[i + 1:]:
        if s.level <= sections[i].level:
            break
        out.append(s)
    return out


def _norm(heading: str) -> str:
    return re.sub(r"\s+", " ", heading.lower()).strip()


def _join(parts: list[Section]) -> str:
    return "\n\n".join(p.text for p in parts if p.text).strip()


def find_plot(sections: list[Section]) -> str:
    for i, s in enumerate(sections):
        if s.level == 2 and _norm(s.heading) in PLOT_HEADINGS:
            return _join(_subtree(sections, i))
    return ""


def find_reception(sections: list[Section]) -> str:
    """Critical reception text. Prefers a 'Critical response'-style subsection; otherwise the
    Reception section without its box office, awards and home media subsections."""
    for i, s in enumerate(sections):
        if _norm(s.heading) not in RECEPTION_HEADINGS:
            continue
        tree = _subtree(sections, i)
        subs = tree[1:]
        critical = [k for k, sub in enumerate(subs) if any(w in _norm(sub.heading) for w in CRITICAL_SUB)]
        if critical:
            k = critical[0]
            return _join(_subtree(subs, k))
        kept = [tree[0]] + [sub for sub in subs if not any(w in _norm(sub.heading) for w in NOT_CRITICAL_SUB)]
        return _join(kept)
    return ""


def first_paragraph(lead: str) -> str:
    for para in lead.split("\n"):
        if len(para.split()) >= 5:
            return para.strip()
    return lead.strip()


def words(text: str) -> int:
    return len(text.split())


def truncate_words(text: str, n: int) -> str:
    tokens = text.split()
    return text if len(tokens) <= n else " ".join(tokens[:n])


def parse_article(extract: str, reception_max_words: int) -> dict[str, Any]:
    lead, sections = split_sections(extract)
    plot = find_plot(sections)
    reception = find_reception(sections)
    return {
        "overview": first_paragraph(lead),
        "plot": plot,
        "plot_words": words(plot),
        "reception": truncate_words(reception, reception_max_words),
        "reception_words": words(reception),  # before truncation
    }


def fetch(client: CachedClient, titles: list[str], workers: int, reception_max_words: int) -> list[dict[str, Any]]:
    def one(title: str) -> dict[str, Any]:
        params = {"action": "query", "prop": "extracts", "explaintext": "1", "exsectionformat": "wiki",
                  "titles": title, "redirects": "1", "format": "json", "formatversion": "2", "maxlag": "5"}
        _, body = client.get_json(API_URL, params=params)
        page = (body.get("query", {}).get("pages") or [{}])[0]
        extract = page.get("extract") or ""
        row = {"wikipedia_title": title, "resolved_title": page.get("title", title), "missing": not extract}
        row.update(parse_article(extract, reception_max_words))
        return row

    return parallel_map(one, titles, workers, "wikipedia", every=500)
