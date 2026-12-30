"""Finding the docs that best match a question, through titles, aliases,
summaries, bodies and the glossary."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .docs import Doc

QUESTION_WORDS = frozenset("""
    a an the how does do did what where why when which who is are was it its i me my we our you your
    of to in on at for from by with about and or can could should would will be this that there any
""".split())
_SPLIT = re.compile(r"[\s,;/-]+")
_EDGES = "\"'`.?!:()[]{}<>"
SHORT = 3  # terms shorter than this match whole words only
WEIGHTS = {"title": 4, "alias": 4, "summary": 2, "body": 1}


@dataclass(frozen=True)
class Term:
    text: str
    via: str | None = None  # the glossary entry that brought this term in


@dataclass
class Hit:
    term: Term
    field: str  # title, alias, summary or body


@dataclass
class Result:
    doc: Doc
    score: float
    hits: list[Hit] = field(default_factory=list)


def _pattern(text: str, whole: bool) -> re.Pattern:
    whole = whole or len(text) < SHORT
    words = r"\s+".join(re.escape(w) for w in text.split())
    return re.compile(r"(?<!\w)" + words + (r"(?!\w)" if whole else ""), re.IGNORECASE)


def load_glossary(path: Path) -> list[list[str]]:
    """Read ``- a = b = c`` lines into lower-cased groups. A missing file is empty."""
    if not path.exists():
        return []
    groups = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        group = [e.strip().lower() for e in line[2:].split("=") if e.strip()]
        if len(group) > 1:
            groups.append(group)
    return groups


def terms(query: str, glossary: list[list[str]]) -> list[Term]:
    """Typed terms first, in query order, then the glossary terms they bring in."""
    lowered = query.lower()
    typed: list[str] = []
    for word in (w.strip(_EDGES) for w in _SPLIT.split(lowered)):
        if re.search(r"\w", word) and word not in QUESTION_WORDS and word not in typed:
            typed.append(word)
    result = [Term(t) for t in typed]
    seen = set(typed)
    for group in glossary:
        for entry in group:
            if not _pattern(entry, whole=True).search(lowered):
                continue
            for other in group:
                if other != entry and other not in seen:
                    seen.add(other)
                    result.append(Term(other, entry))
    return result


def describe(hit: Hit) -> str:
    text = f'{hit.field} "{hit.term.text}"'
    return text + (f', via glossary from "{hit.term.via}"' if hit.term.via else "")


def _archived(doc: Doc) -> bool:
    return doc.meta.get("status") == "archived" or doc.path.parts[0] == "archive"


def _hits(doc: Doc, term: Term) -> list[Hit]:
    pattern = _pattern(term.text, whole=False)
    hits = []
    if pattern.search(doc.search_title):
        hits.append(Hit(term, "title"))
    elif any(pattern.search(str(a)) for a in doc.list_field("aliases")):
        hits.append(Hit(term, "alias"))
    if pattern.search(str(doc.meta.get("summary") or "")):
        hits.append(Hit(term, "summary"))
    if pattern.search(doc.body):
        hits.append(Hit(term, "body"))
    return hits


def find(docs: list[Doc], query: str, glossary: list[list[str]], include_archived: bool = False) -> list[Result]:
    """Score every doc against the query, best first, then by path. Docs that
    score nothing, can't be read or are archived (unless asked) are left out. A doc
    without valid details is searched by its heading, file name and text."""
    query_terms = terms(query, glossary)
    results = []
    for doc in docs:
        if not doc.readable or (_archived(doc) and not include_archived):
            continue
        hits = [h for t in query_terms for h in _hits(doc, t)]
        score = sum(WEIGHTS[h.field] * (0.5 if h.term.via else 1) for h in hits)
        if score:
            results.append(Result(doc, score, hits))
    results.sort(key=lambda r: (-r.score, r.doc.path.as_posix()))
    return results
