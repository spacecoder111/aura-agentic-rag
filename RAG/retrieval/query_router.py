from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum


class QueryIntent(str, Enum):
    GENERAL = "general"
    DOCUMENT_QA = "document_qa"
    EXACT_LOOKUP = "exact_lookup"
    SUMMARY = "summary"
    COMPARISON = "comparison"
    PAGE_LOOKUP = "page_lookup"
    MULTI_HOP = "multi_hop"


@dataclass
class RouteDecision:
    intent: QueryIntent
    page_filter: int | None = None
    sub_queries: list[str] = field(default_factory=list)
    confidence: float = 0.8
    reason: str = ""


_CASUAL_RE = re.compile(
    r"^(hi|hello|hey|yo|sup|good\s+(morning|afternoon|evening)|thanks|thank\s+you|bye|goodbye|how\s+are\s+you|who\s+are\s+you|what\s+can\s+you\s+do|help)[\s!?.]*$",
    re.IGNORECASE,
)
_PAGE_RE = re.compile(r"\b(?:page|p\.?|pg\.?)\s*(\d+)\b", re.IGNORECASE)
_QUOTED_RE = re.compile(r'"([^"]{3,})"')


class QueryRouter:
    """Upgraded multi-intent router with page detection and multi-hop decomposition."""

    DOCUMENT_HINTS = (
        "document", "pdf", "book", "chapter", "page", "section",
        "according to", "in the file", "in this paper", "uploaded",
        "this file", "workspace", "source", "sources", "cite", "citation",
        "notes", "paper", "report", "knowledge base", "context", "chunk",
    )

    SUMMARY_HINTS = (
        "summarize", "summary", "summarise", "key points", "main points",
        "overview", "tldr", "tl;dr", "takeaways", "executive summary", "recap",
    )

    COMPARISON_HINTS = (
        "compare", "comparison", "difference between", "differences between",
        "contrast", "versus", " vs ", " vs.", "tradeoff", "trade-off",
        "pros and cons", "better than", "how do .* differ",
    )

    MULTI_HOP_HINTS = (
        " and also ", " and how ", " and why ", " relationship between ",
        " combine ", " connect ", " synthesize ", " across ", " both ",
    )

    def analyze(self, query: str, has_documents: bool) -> RouteDecision:
        q = (query or "").strip()
        ql = q.lower()

        if not q:
            return RouteDecision(QueryIntent.GENERAL, reason="Empty query")

        if _CASUAL_RE.match(q):
            return RouteDecision(
                QueryIntent.GENERAL,
                confidence=0.98,
                reason="Conversational greeting or capability prompt",
            )

        if not has_documents:
            return RouteDecision(
                QueryIntent.GENERAL,
                confidence=0.95,
                reason="No workspace documents available",
            )

        # Page lookup
        page_match = _PAGE_RE.search(q)
        if page_match:
            page_num = int(page_match.group(1))
            return RouteDecision(
                QueryIntent.PAGE_LOOKUP,
                page_filter=page_num,
                confidence=0.94,
                reason=f"Explicit reference to page {page_num}",
            )

        # Comparison / multi-entity synthesis
        if any(p in ql for p in self.COMPARISON_HINTS) or re.search(r"how do .+ differ", ql):
            sub_queries = self._decompose_comparison(q)
            return RouteDecision(
                QueryIntent.COMPARISON,
                sub_queries=sub_queries,
                confidence=0.9,
                reason="Comparison intent detected",
            )

        # Summary
        if any(p in ql for p in self.SUMMARY_HINTS):
            return RouteDecision(
                QueryIntent.SUMMARY,
                confidence=0.91,
                reason="Summary / overview intent detected",
            )

        # Exact quoted phrase lookup
        if _QUOTED_RE.search(q):
            return RouteDecision(
                QueryIntent.EXACT_LOOKUP,
                confidence=0.89,
                reason="Quoted phrase exact lookup",
            )

        # Multi-hop question decomposition
        if any(p in ql for p in self.MULTI_HOP_HINTS) or q.count("?") >= 2:
            sub_queries = self._decompose_multihop(q)
            if len(sub_queries) > 1:
                return RouteDecision(
                    QueryIntent.MULTI_HOP,
                    sub_queries=sub_queries,
                    confidence=0.86,
                    reason=f"Decomposed into {len(sub_queries)} sub-queries",
                )

        if any(p in ql for p in self.DOCUMENT_HINTS):
            return RouteDecision(
                QueryIntent.DOCUMENT_QA,
                confidence=0.92,
                reason="Explicit workspace/document reference",
            )

        return RouteDecision(
            QueryIntent.DOCUMENT_QA,
            confidence=0.78,
            reason="Default workspace-grounded retrieval",
        )

    def route(self, query: str, has_documents: bool) -> QueryIntent:
        """Backward-compatible intent method."""
        return self.analyze(query, has_documents).intent

    @staticmethod
    def _decompose_comparison(query: str) -> list[str]:
        cleaned = re.sub(
            r"^(please\s+)?(compare|contrast|what is the difference between|differences between)\s+",
            "",
            query.strip(),
            flags=re.IGNORECASE,
        ).rstrip("?.!")
        parts = re.split(r"\b(?:and|vs\.?|versus|with|to)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and all(len(p.strip()) >= 2 for p in parts):
            a, b = parts[0].strip(), parts[1].strip()
            return [query, a, b]
        return [query]

    @staticmethod
    def _decompose_multihop(query: str) -> list[str]:
        if query.count("?") >= 2:
            parts = [p.strip() + "?" for p in query.split("?") if len(p.strip()) > 6]
            if len(parts) >= 2:
                return parts[:3]
        parts = re.split(r"\band\s+(?:also|how|why|what)\b", query, flags=re.IGNORECASE)
        cleaned = [p.strip().rstrip("?.!") for p in parts if len(p.strip()) > 8]
        return cleaned[:3] if len(cleaned) >= 2 else [query]
