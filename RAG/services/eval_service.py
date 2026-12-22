from __future__ import annotations

import re
import time
from collections import Counter
from typing import Any
from uuid import uuid4

from core.database import AuraDatabase, get_db
from core.models import utc_now
from graph.workflow import AURAGraph

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{3,}")
_STOP = {
    "this", "that", "with", "from", "have", "been", "were", "will", "would", "could",
    "should", "about", "there", "their", "which", "when", "where", "while", "these",
    "those", "into", "through", "between", "under", "after", "before", "other", "also",
    "more", "some", "such", "only", "then", "than", "them", "they", "what", "each",
    "page", "file", "document", "using", "used", "based", "make", "makes",
}


class EvalService:
    """
    Real workspace evaluation runner.
    Runs either user-provided benchmark cases OR dynamically generated cases
    derived strictly from the actual uploaded documents inside the workspace.
    """

    def __init__(self, db: AuraDatabase | None = None):
        self.db = db or get_db()
        self.graph = AURAGraph()

    def build_cases_from_workspace(self, workspace_id: str, max_cases: int = 6) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT filename, heading, text FROM chunks WHERE workspace_id = ? ORDER BY chunk_index ASC LIMIT 40",
                (workspace_id,),
            ).fetchall()

        if not rows:
            return []

        # Pick diverse chunks across files
        selected: list[Any] = []
        seen_files: set[str] = set()
        for r in rows:
            if r["filename"] not in seen_files:
                selected.append(r)
                seen_files.add(r["filename"])
            if len(selected) >= max_cases:
                break
        if len(selected) < max_cases:
            for r in rows:
                if r not in selected:
                    selected.append(r)
                if len(selected) >= max_cases:
                    break

        cases: list[dict[str, Any]] = []
        for r in selected:
            words = [w.lower() for w in _WORD_RE.findall(r["text"] or "") if w.lower() not in _STOP]
            top_terms = [w for w, _ in Counter(words).most_common(4)]
            if not top_terms:
                continue
            topic = r["heading"] or " ".join(top_terms[:2])
            query = f"What does {r['filename']} say about {topic}?"
            cases.append(
                {
                    "query": query,
                    "expected_terms": top_terms,
                    "category": r["filename"][:22],
                }
            )
        return cases

    def run_benchmark(
        self,
        workspace_id: str,
        cases: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        eval_cases = cases if cases else self.build_cases_from_workspace(workspace_id)
        if not eval_cases:
            raise ValueError("Upload at least one document to this workspace before running benchmarks.")

        results: list[dict[str, Any]] = []
        for case in eval_cases:
            query = case["query"]
            expected_terms = [t.lower() for t in case.get("expected_terms", [])]
            t0 = time.perf_counter()
            output = self.graph.ask(
                query=query,
                workspace_id=workspace_id,
                mode="workspace",
            )
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            sources = output.get("sources") or []
            answer = output.get("answer") or ""
            cited = output.get("cited_ids") or []
            grounding = float(output.get("grounding_score") or 0.0)

            corpus = " ".join((s.get("text") or "").lower() for s in sources)
            if output.get("provider") != "unconfigured":
                corpus += " " + answer.lower()

            if expected_terms:
                matched = [t for t in expected_terms if t in corpus]
                recall = len(matched) / len(expected_terms)
            else:
                matched = []
                recall = 1.0 if sources else 0.0

            citation_cov = 1.0 if (cited or not sources or output.get("provider") == "unconfigured") else 0.0
            passed = recall >= 0.5 and len(sources) > 0

            results.append(
                {
                    "query": query,
                    "category": case.get("category", "General"),
                    "recall": round(recall, 3),
                    "grounding": round(grounding, 3),
                    "citation_coverage": round(citation_cov, 3),
                    "latency_ms": latency_ms,
                    "sources_count": len(sources),
                    "cited_count": len(cited),
                    "matched_terms": matched,
                    "expected_terms": expected_terms,
                    "retried": bool(output.get("retried")),
                    "intent": output.get("intent"),
                    "passed": passed,
                }
            )

        n = max(1, len(results))
        run_id = uuid4().hex[:12]
        summary = {
            "id": run_id,
            "workspace_id": workspace_id,
            "total_cases": len(results),
            "avg_recall": round(sum(r["recall"] for r in results) / n, 3),
            "avg_grounding": round(sum(r["grounding"] for r in results) / n, 3),
            "avg_citation_coverage": round(sum(r["citation_coverage"] for r in results) / n, 3),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / n, 2),
            "pass_rate": round(sum(1 for r in results if r["passed"]) / n, 3),
            "results": results,
            "created_at": utc_now(),
        }

        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO eval_runs (
                    id, workspace_id, total_cases, avg_recall, avg_grounding,
                    avg_citation_coverage, avg_latency_ms, pass_rate, results_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    workspace_id,
                    summary["total_cases"],
                    summary["avg_recall"],
                    summary["avg_grounding"],
                    summary["avg_citation_coverage"],
                    summary["avg_latency_ms"],
                    summary["pass_rate"],
                    self.db.json_dumps(results),
                    summary["created_at"],
                ),
            )
        return summary

    def list_runs(self, workspace_id: str | None = None, limit: int = 12) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            if workspace_id:
                rows = conn.execute(
                    "SELECT * FROM eval_runs WHERE workspace_id = ? ORDER BY created_at DESC LIMIT ?",
                    (workspace_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [
            {
                "id": r["id"],
                "workspace_id": r["workspace_id"],
                "total_cases": r["total_cases"],
                "avg_recall": r["avg_recall"],
                "avg_grounding": r["avg_grounding"],
                "avg_citation_coverage": r["avg_citation_coverage"],
                "avg_latency_ms": r["avg_latency_ms"],
                "pass_rate": r["pass_rate"],
                "results": self.db.json_loads(r["results_json"], []),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
