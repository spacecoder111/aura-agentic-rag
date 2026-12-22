from __future__ import annotations

from typing import Any, Iterator

from graph.workflow import AURAGraph


class AURAEngine:
    """Unified facade for AURA's 7-stage Agentic CRAG Pipeline."""

    def __init__(self) -> None:
        self.graph = AURAGraph()

    def ask(
        self,
        query: str,
        workspace_path: str | None = None,
        workspace_id: str | None = None,
        history: list[dict[str, Any]] | None = None,
        mode: str = "workspace",
    ) -> dict[str, Any]:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")
        return self.graph.ask(
            query=query,
            workspace_path=workspace_path,
            workspace_id=workspace_id,
            history=history,
            mode=mode,
        )

    def stream_ask(
        self,
        query: str,
        workspace_path: str | None = None,
        workspace_id: str | None = None,
        history: list[dict[str, Any]] | None = None,
        mode: str = "workspace",
        top_k: int = 6,
        alpha: float = 0.62,
    ) -> Iterator[dict[str, Any]]:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")
        yield from self.graph.stream_ask(
            query=query,
            workspace_path=workspace_path,
            workspace_id=workspace_id,
            history=history,
            mode=mode,
            top_k=top_k,
            alpha=alpha,
        )
