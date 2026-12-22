from __future__ import annotations

from typing import Any, Literal, TypedDict


class AURAState(TypedDict, total=False):
    query: str
    condensed_query: str
    workspace_id: str | None
    workspace_path: str | None
    history: list[dict[str, Any]]
    mode: Literal["workspace", "general", "auto"]

    intent: str
    page_filter: int | None
    sub_queries: list[str]
    retried: bool

    documents: list[dict[str, Any]]
    context: str

    answer: str
    sources: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    grounding_score: float
    provider: str
    latency_ms: float
    error: str | None
