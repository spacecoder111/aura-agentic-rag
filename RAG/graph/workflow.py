from __future__ import annotations

import re
import time
from typing import Any, Iterator

from core.config import HYBRID_ALPHA, MAX_REWRITE_RETRIES, RELEVANCE_THRESHOLD, TOP_K
from core.models import TraceStep
from graph.llm_client import MultiProviderLLM, runtime_llm_config
from memory.conversation import condense_followup_query, format_history
from retrieval.hybrid_store import HybridWorkspaceStore
from retrieval.query_router import QueryIntent, QueryRouter

_CITATION_TAG_RE = re.compile(r"\[(S\d+)(?:[^\]]*)\]")
_WORD_RE = re.compile(r"[a-zA-Z0-9]{3,}")

SYSTEM_PROMPT = """You are AURA — Intelligence, Grounded.
You are a rigorous, lucid research assistant.
Rules:
1. Ground every factual claim strictly in the provided workspace sources when sources are supplied.
2. Cite sources inline using exact bracket tags like [S1] or [S2, p.4]. Never invent citations.
3. If the context does not contain enough evidence, say so transparently and state what is missing.
4. Structure answers clearly with concise headings, bullet points, or comparison tables where helpful.
5. Maintain an authoritative, crisp, helpful tone.
"""


class AURAGraph:
    """
    7-Stage Agentic CRAG Pipeline with live SSE trace streaming:
      1. intent_analyze  — route intent, detect page refs, resolve follow-ups
      2. decompose       — split comparison / multi-hop queries into sub-queries
      3. retrieve        — parallel hybrid BM25 + dense vector + RRF + MMR search
      4. grade           — score relevance & decide CRAG retry
      5. rewrite         — adaptive query expansion retry if relevance is below threshold
      6. synthesize      — streaming citation-grounded generation
      7. verify          — compute claim-to-source grounding score & citation coverage
    """

    def __init__(self, llm: MultiProviderLLM | None = None):
        self.router = QueryRouter()
        self.llm = llm or MultiProviderLLM()

    def stream_ask(
        self,
        query: str,
        workspace_id: str | None = None,
        workspace_path: str | None = None,
        history: list[dict[str, Any]] | None = None,
        mode: str = "workspace",
        top_k: int = TOP_K,
        alpha: float = HYBRID_ALPHA,
    ) -> Iterator[dict[str, Any]]:
        pipeline_start = time.perf_counter()
        trace: list[dict[str, Any]] = []
        history = history or []

        def emit_step(step: TraceStep) -> dict[str, Any]:
            d = step.to_dict()
            trace.append(d)
            return {"event": "trace", "data": d}

        # Resolve workspace_id from workspace_path if called via legacy interface
        resolved_ws_id = workspace_id
        if not resolved_ws_id and workspace_path:
            from workspaces.manager import WorkspaceManager

            ws = WorkspaceManager().get_by_path(workspace_path)
            resolved_ws_id = ws.id if ws else None

        has_workspace = bool(resolved_ws_id) and mode != "general"

        # ------------------------------------------------------------------
        # Stage 1: Intent Analysis & Follow-up Condensation
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        condensed_query, was_condensed = condense_followup_query(query, history)
        decision = self.router.analyze(query, has_documents=has_workspace)
        if mode == "general":
            decision.intent = QueryIntent.GENERAL
            decision.reason = "General Chat mode selected"
        intent = decision.intent.value

        yield emit_step(
            TraceStep(
                node="intent_analyze",
                label="Analyze Intent",
                status="completed",
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                summary=f"Routed to {intent}" + (" (follow-up resolved)" if was_condensed else ""),
                details={
                    "intent": intent,
                    "confidence": decision.confidence,
                    "reason": decision.reason,
                    "page_filter": decision.page_filter,
                    "condensed_query": condensed_query if was_condensed else None,
                },
            )
        )

        # ------------------------------------------------------------------
        # Stage 2: Query Decomposition
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        if intent == "general":
            sub_queries: list[str] = []
            yield emit_step(
                TraceStep(
                    node="decompose",
                    label="Query Planning",
                    status="skipped",
                    duration_ms=0.1,
                    summary="Direct response path — no retrieval required",
                )
            )
        else:
            sub_queries = decision.sub_queries or [condensed_query]
            yield emit_step(
                TraceStep(
                    node="decompose",
                    label="Query Planning",
                    status="completed",
                    duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                    summary=f"{len(sub_queries)} retrieval quer{'y' if len(sub_queries) == 1 else 'ies'} planned",
                    details={"sub_queries": sub_queries},
                )
            )

        # ------------------------------------------------------------------
        # Stage 3 & 4 & 5: Hybrid Retrieve -> CRAG Grade -> Adaptive Rewrite
        # ------------------------------------------------------------------
        sources: list[dict[str, Any]] = []
        retried = False

        if intent != "general" and resolved_ws_id:
            store = HybridWorkspaceStore(resolved_ws_id)
            api_key = runtime_llm_config.gemini_api_key or None

            t0 = time.perf_counter()
            hits = self._multi_retrieve(
                store, sub_queries, k=top_k, alpha=alpha, page_filter=decision.page_filter, api_key=api_key
            )
            yield emit_step(
                TraceStep(
                    node="retrieve",
                    label="Hybrid Retrieve",
                    status="completed",
                    duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                    summary=f"Fused {len(hits)} chunk(s) via BM25 + Vector RRF + MMR",
                    details={
                        "top_k": top_k,
                        "alpha": alpha,
                        "page_filter": decision.page_filter,
                        "top_score": round(hits[0]["score"], 3) if hits else 0.0,
                    },
                )
            )

            # Grade retrieval relevance
            t0 = time.perf_counter()
            avg_score = sum(h["score"] for h in hits) / len(hits) if hits else 0.0
            relevant = [h for h in hits if h["score"] >= RELEVANCE_THRESHOLD]
            needs_retry = (len(relevant) == 0 or avg_score < RELEVANCE_THRESHOLD + 0.05) and MAX_REWRITE_RETRIES > 0

            yield emit_step(
                TraceStep(
                    node="grade",
                    label="CRAG Relevance Grade",
                    status="completed",
                    duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                    summary=(
                        f"{len(relevant)}/{len(hits)} passed threshold (avg {avg_score:.2f})"
                        + (" · triggering rewrite" if needs_retry else "")
                    ),
                    details={
                        "passed": len(relevant),
                        "total": len(hits),
                        "avg_score": round(avg_score, 3),
                        "threshold": RELEVANCE_THRESHOLD,
                        "needs_retry": needs_retry,
                    },
                )
            )

            # Adaptive query rewrite retry
            if needs_retry:
                retried = True
                t0 = time.perf_counter()
                expanded = self._expand_query(condensed_query)
                retry_hits = self._multi_retrieve(
                    store, [expanded], k=top_k + 2, alpha=max(0.25, alpha - 0.15), page_filter=None, api_key=api_key
                )
                merged = self._dedupe_merge(hits, retry_hits, k=top_k)
                hits = merged
                yield emit_step(
                    TraceStep(
                        node="rewrite",
                        label="Adaptive Rewrite",
                        status="completed",
                        duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                        summary=f"Broadened query & relaxed page/lexical weights ({len(hits)} sources)",
                        details={"rewritten_query": expanded},
                    )
                )
            else:
                yield emit_step(
                    TraceStep(
                        node="rewrite",
                        label="Adaptive Rewrite",
                        status="skipped",
                        duration_ms=0.05,
                        summary="Evidence sufficient — no retry needed",
                    )
                )

            # Assign stable citation IDs [S1], [S2], ...
            for idx, h in enumerate(hits, start=1):
                sources.append(
                    {
                        "citation_id": f"S{idx}",
                        "chunk_id": h["chunk_id"],
                        "document_id": h["document_id"],
                        "filename": h["filename"],
                        "page": h["page"],
                        "heading": h.get("heading"),
                        "text": h["text"][:900],
                        "score": h["score"],
                        "dense_score": h.get("dense_score"),
                        "lexical_score": h.get("lexical_score"),
                    }
                )
        else:
            for node, label in (
                ("retrieve", "Hybrid Retrieve"),
                ("grade", "CRAG Relevance Grade"),
                ("rewrite", "Adaptive Rewrite"),
            ):
                yield emit_step(
                    TraceStep(
                        node=node,
                        label=label,
                        status="skipped",
                        duration_ms=0.05,
                        summary="General chat mode",
                    )
                )

        # Send sources immediately so UI Evidence panel lights up while streaming!
        yield {"event": "sources", "data": sources}

        # ------------------------------------------------------------------
        # Stage 6: Grounded Streaming Synthesis
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        prompt = self._build_prompt(query, sources, history, intent)
        answer_parts: list[str] = []
        provider = self.llm.active_provider

        for token in self.llm.stream_text(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
            query=query,
            sources=sources,
            intent=intent,
        ):
            answer_parts.append(token)
            yield {"event": "token", "data": token}

        answer = "".join(answer_parts).strip()
        yield emit_step(
            TraceStep(
                node="synthesize",
                label="Grounded Synthesis",
                status="completed",
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                summary=f"Generated {len(answer.split())} words via {provider}",
                details={"provider": provider, "word_count": len(answer.split())},
            )
        )

        # ------------------------------------------------------------------
        # Stage 7: Citation & Grounding Verification
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        if provider == "unconfigured":
            grounding_score, cited_ids = 0.0, []
            verify_summary = "Skipped — no LLM API key configured (passages retrieved)"
        else:
            grounding_score, cited_ids = self._verify_grounding(answer, sources, intent)
            verify_summary = (
                f"Grounding {int(grounding_score * 100)}% · {len(cited_ids)} citation(s) verified"
                if sources
                else "General response"
            )
        total_ms = round((time.perf_counter() - pipeline_start) * 1000, 2)

        yield emit_step(
            TraceStep(
                node="verify",
                label="Verify Citations",
                status="skipped" if provider == "unconfigured" else "completed",
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                summary=verify_summary,
                details={"grounding_score": grounding_score, "cited_ids": cited_ids},
            )
        )

        yield {
            "event": "done",
            "data": {
                "answer": answer,
                "sources": sources,
                "trace": trace,
                "intent": intent,
                "grounding_score": grounding_score,
                "cited_ids": cited_ids,
                "retried": retried,
                "provider": provider,
                "latency_ms": total_ms,
            },
        }

    def ask(
        self,
        query: str,
        workspace_path: str | None = None,
        workspace_id: str | None = None,
        history: list[dict[str, Any]] | None = None,
        mode: str = "workspace",
    ) -> dict[str, Any]:
        final: dict[str, Any] = {}
        for event in self.stream_ask(
            query=query,
            workspace_id=workspace_id,
            workspace_path=workspace_path,
            history=history,
            mode=mode,
        ):
            if event["event"] == "done":
                final = event["data"]
        return final

    @staticmethod
    def _multi_retrieve(
        store: HybridWorkspaceStore,
        queries: list[str],
        k: int,
        alpha: float,
        page_filter: int | None,
        api_key: str | None,
    ) -> list[dict[str, Any]]:
        best_by_chunk: dict[str, dict[str, Any]] = {}
        for q in queries[:3]:
            hits = store.search(query=q, k=k, alpha=alpha, page_filter=page_filter, api_key=api_key)
            for h in hits:
                cid = h["chunk_id"]
                if cid not in best_by_chunk or h["score"] > best_by_chunk[cid]["score"]:
                    best_by_chunk[cid] = h
        ordered = sorted(best_by_chunk.values(), key=lambda x: x["score"], reverse=True)
        return ordered[:k]

    @staticmethod
    def _dedupe_merge(
        primary: list[dict[str, Any]],
        secondary: list[dict[str, Any]],
        k: int,
    ) -> list[dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        for item in primary + secondary:
            cid = item["chunk_id"]
            if cid not in merged or item["score"] > merged[cid]["score"]:
                merged[cid] = item
        return sorted(merged.values(), key=lambda x: x["score"], reverse=True)[:k]

    @staticmethod
    def _expand_query(query: str) -> str:
        tokens = [w for w in re.findall(r"[a-zA-Z0-9]+", query) if len(w) > 3]
        return " ".join(tokens) if tokens else query

    @staticmethod
    def _build_prompt(
        query: str,
        sources: list[dict[str, Any]],
        history: list[dict[str, Any]],
        intent: str,
    ) -> str:
        hist_text = format_history(history, max_turns=4)
        hist_block = f"RECENT CONVERSATION\n{hist_text}\n\n" if hist_text else ""

        if not sources or intent == "general":
            return f"{hist_block}USER QUESTION\n{query}"

        ctx_parts = []
        for s in sources:
            page_str = f" | Page {s['page']}" if s.get("page") is not None else ""
            head_str = f" | Section: {s['heading']}" if s.get("heading") else ""
            ctx_parts.append(
                f"[{s['citation_id']}] Source: {s['filename']}{page_str}{head_str}\n{s['text']}"
            )
        context = "\n\n---\n\n".join(ctx_parts)

        return (
            f"{hist_block}"
            f"VERIFIED WORKSPACE SOURCES\n{context}\n\n"
            f"USER QUESTION ({intent})\n{query}\n\n"
            f"Provide a clear, accurate, well-structured answer citing sources inline as [S1], [S2, p.X], etc."
        )

    @staticmethod
    def _verify_grounding(
        answer: str,
        sources: list[dict[str, Any]],
        intent: str,
    ) -> tuple[float, list[str]]:
        if not sources or intent == "general":
            return 1.0, []

        valid_ids = {s["citation_id"] for s in sources}
        cited_raw = _CITATION_TAG_RE.findall(answer)
        cited_valid = sorted({c for c in cited_raw if c in valid_ids})
        citation_ratio = min(1.0, len(cited_valid) / max(1, min(3, len(sources))))

        source_vocab: set[str] = set()
        for s in sources:
            source_vocab.update(w.lower() for w in _WORD_RE.findall(s.get("text", "")))

        ans_tokens = [w.lower() for w in _WORD_RE.findall(answer)]
        if not ans_tokens:
            return 0.0, cited_valid

        overlap_hits = sum(1 for t in ans_tokens if t in source_vocab)
        lexical_grounding = min(1.0, overlap_hits / max(1, len(ans_tokens)) * 1.25)

        score = round(min(0.99, 0.55 * lexical_grounding + 0.45 * citation_ratio), 3)
        return score, cited_valid
