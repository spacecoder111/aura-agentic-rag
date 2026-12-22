from __future__ import annotations

import re
from typing import Any

_PRONOUN_FOLLOWUP_RE = re.compile(
    r"\b(it|its|they|them|their|this|that|these|those|he|she|above|previous|earlier|elaborate|more details|explain further|why|how does that)\b",
    re.IGNORECASE,
)


def format_history(messages: list[dict[str, Any]], max_turns: int = 6) -> str:
    """Format recent conversation messages for prompt grounding."""
    if not messages:
        return ""
    recent = messages[-(max_turns * 2) :]
    lines: list[str] = []
    for msg in recent:
        role = "User" if msg.get("role") == "user" else "AURA"
        content = (msg.get("content") or "").strip()
        if content:
            lines.append(f"{role}: {content[:700]}")
    return "\n".join(lines)


def condense_followup_query(query: str, history: list[dict[str, Any]]) -> tuple[str, bool]:
    """
    Lightweight coreference condensation for follow-up queries.
    Resolves short follow-ups like 'Compare it with BM25' using the prior user topic.
    """
    if not history or len(query.split()) > 22:
        return query, False

    if not _PRONOUN_FOLLOWUP_RE.search(query):
        return query, False

    prior_user_msgs = [m.get("content", "") for m in history if m.get("role") == "user"]
    if not prior_user_msgs:
        return query, False

    last_topic = prior_user_msgs[-1].strip().rstrip("?.!")
    if not last_topic or last_topic.lower() == query.strip().lower():
        return query, False

    condensed = f"{query.strip()} (context: {last_topic[:120]})"
    return condensed, True
