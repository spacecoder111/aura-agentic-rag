from __future__ import annotations

import re
from collections import Counter
from itertools import combinations

_STOP_TERMS = {
    "The", "This", "That", "These", "Those", "When", "Where", "Which", "While",
    "With", "From", "Into", "About", "After", "Before", "Between", "Through",
    "During", "Under", "Above", "However", "Therefore", "Because", "Although",
    "Summary", "Overview", "Introduction", "Conclusion", "Example", "Note",
    "Section", "Chapter", "Page", "Table", "Figure", "Source", "Document",
    "True", "False", "None", "Null", "Also", "First", "Second", "Third",
    "More", "Most", "Some", "Many", "Each", "Every", "Such", "Both", "Only",
    "Used", "Using", "Make", "Makes", "Based", "Given", "Since", "Within",
}

_CAP_PHRASE_RE = re.compile(
    r"\b([A-Z][a-zA-Z0-9+-]*(?:\s+[A-Z][a-zA-Z0-9+-]*){0,2})\b"
)
_ACRONYM_RE = re.compile(r"\b([A-Z]{2,6}(?:-[A-Z0-9]+)?)\b")


def classify_entity(name: str) -> str:
    if name.isupper() and len(name) >= 2:
        return "acronym"
    low = name.lower()
    if any(k in low for k in ("model", "llm", "transformer", "bert", "gpt", "gemini", "claude", "neural", "net")):
        return "model"
    if any(k in low for k in ("rag", "search", "retrieval", "index", "bm25", "rrf", "mmr", "embedding", "vector", "graph", "ocr", "crag")):
        return "technique"
    if any(k in low for k in ("score", "metric", "latency", "recall", "precision", "f1", "faithfulness", "accuracy")):
        return "metric"
    if any(k in low for k in ("api", "sql", "sqlite", "chroma", "fastapi", "react", "python", "docker", "railway")):
        return "system"
    return "concept"


def extract_entities_and_edges(
    texts: list[str],
    max_entities: int = 28,
) -> tuple[list[tuple[str, str, int]], list[tuple[str, str, int]]]:
    """Extract key concepts/entities and co-occurrence edges for the Knowledge Graph."""
    freq: Counter[str] = Counter()
    edge_weights: Counter[tuple[str, str]] = Counter()

    for text in texts:
        chunk_terms: set[str] = set()
        for m in _CAP_PHRASE_RE.finditer(text):
            term = m.group(1).strip()
            if len(term) < 3 or term in _STOP_TERMS:
                continue
            words = term.split()
            if all(w in _STOP_TERMS for w in words):
                continue
            if words[0] in _STOP_TERMS and len(words) == 1:
                continue
            if len(term) <= 36:
                chunk_terms.add(term)

        for m in _ACRONYM_RE.finditer(text):
            term = m.group(1).strip()
            if term not in {"THE", "AND", "FOR", "NOT", "BUT", "ALL", "CAN", "HAS", "ARE", "WAS", "PDF", "TXT"}:
                chunk_terms.add(term)

        for t in chunk_terms:
            freq[t] += 1

        # Co-occurrence edges (bounded per chunk to stay fast)
        limited = sorted(chunk_terms)[:14]
        for a, b in combinations(limited, 2):
            pair = (a, b) if a < b else (b, a)
            edge_weights[pair] += 1

    # Filter low-signal singletons if we have plenty of recurring entities
    candidates = [item for item in freq.most_common(max_entities * 2)]
    top_entities = [
        (name, classify_entity(name), count)
        for name, count in candidates[:max_entities]
    ]
    kept = {name for name, _, _ in top_entities}

    top_edges = [
        (a, b, w)
        for (a, b), w in edge_weights.most_common(80)
        if a in kept and b in kept
    ]
    return top_entities, top_edges
