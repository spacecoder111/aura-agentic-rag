from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter
from typing import Any
from uuid import uuid4

import httpx
import numpy as np
from langchain_core.documents import Document

from core.config import GEMINI_EMBEDDING_MODEL, HYBRID_ALPHA
from core.database import AuraDatabase, get_db
from core.models import utc_now

_TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_+-]*")
_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "in",
    "on", "at", "to", "for", "of", "with", "by", "from", "as", "into", "like",
    "through", "after", "over", "between", "out", "against", "during", "without",
    "before", "under", "around", "among", "and", "or", "but", "if", "then",
    "than", "so", "yet", "both", "this", "that", "these", "those", "it", "its",
    "they", "them", "their", "we", "our", "you", "your", "he", "she", "what",
    "which", "who", "whom", "whose", "where", "when", "why", "how", "do", "does",
    "did", "can", "could", "should", "would", "will", "shall", "may", "might",
    "must", "have", "has", "had", "not", "no", "also", "very", "just", "about",
    "tell", "me", "give", "show", "explain", "describe", "please", "summarize",
}

HASH_DIM = 384


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 1]


def _content_tokens(text: str) -> list[str]:
    return [t for t in _tokenize(text) if t not in _STOPWORDS]


def local_semantic_embed(text: str, dim: int = HASH_DIM) -> list[float]:
    """
    Fast, deterministic, zero-PyTorch dense semantic embedding using signed
    random-projection feature hashing over unigrams, bigrams, and character
    4-grams. Runs in sub-millisecond time and requires zero model downloads,
    making Railway builds tiny and cold starts instant.
    """
    vec = np.zeros(dim, dtype=np.float32)
    tokens = _tokenize(text)
    if not tokens:
        return vec.tolist()

    features: list[tuple[str, float]] = []
    counts = Counter(tokens)
    for tok, c in counts.items():
        w = 0.25 if tok in _STOPWORDS else (1.0 + math.log(1.0 + c))
        features.append((f"w:{tok}", w))
        # Character n-grams for morphological / acronym / typo resilience
        if len(tok) >= 4 and tok not in _STOPWORDS:
            padded = f"<{tok}>"
            for i in range(len(padded) - 3):
                features.append((f"c:{padded[i:i+4]}", 0.35))

    # Word bigrams capture phrase semantics
    content = [t for t in tokens if t not in _STOPWORDS]
    for i in range(len(content) - 1):
        features.append((f"b:{content[i]}_{content[i+1]}", 0.85))

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest[:4], "little")
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        idx = h % dim
        vec[idx] += sign * weight

    norm = float(np.linalg.norm(vec))
    if norm > 1e-8:
        vec /= norm
    return vec.tolist()


def gemini_embed_batch(texts: list[str], api_key: str, model: str = GEMINI_EMBEDDING_MODEL) -> list[list[float]] | None:
    """Call Gemini batchEmbedContents REST API cleanly without heavy SDK overhead."""
    if not api_key or not texts:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents?key={api_key}"
    results: list[list[float]] = []
    batch_size = 50
    try:
        with httpx.Client(timeout=20.0) as client:
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                payload = {
                    "requests": [
                        {
                            "model": f"models/{model}",
                            "content": {"parts": [{"text": t[:4000]}]},
                        }
                        for t in batch
                    ]
                }
                resp = client.post(url, json=payload)
                if resp.status_code != 200:
                    return None
                data = resp.json()
                for emb in data.get("embeddings", []):
                    vals = emb.get("values") or []
                    if vals:
                        v = np.array(vals, dtype=np.float32)
                        n = float(np.linalg.norm(v))
                        if n > 1e-8:
                            v /= n
                        results.append(v.tolist())
        return results if len(results) == len(texts) else None
    except Exception:
        return None


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape or a.size == 0:
        return 0.0
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-8 or nb < 1e-8:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


class HybridWorkspaceStore:
    """
    Production Hybrid Retrieval Engine per workspace:
      1. Dense Vector Search (Gemini Embeddings when key configured, else
         fast signed feature-hashed subword+bigram embeddings)
      2. Lexical BM25 Search via SQLite FTS5 (Porter stemming)
      3. Reciprocal Rank Fusion (RRF) with tunable alpha
      4. Maximal Marginal Relevance (MMR) diversity re-ranking
      5. Exact page-number filtering
    """

    def __init__(self, workspace_id: str, db: AuraDatabase | None = None):
        self.workspace_id = workspace_id
        self.db = db or get_db()

    def _embed_texts(self, texts: list[str], api_key: str | None = None) -> tuple[list[list[float]], str]:
        key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        if key and os.getenv("EMBEDDING_PROVIDER", "auto").lower() in ("auto", "gemini"):
            vecs = gemini_embed_batch(texts, key)
            if vecs is not None:
                return vecs, f"gemini:{GEMINI_EMBEDDING_MODEL}"
        return [local_semantic_embed(t) for t in texts], "local:hash-ngram-384"

    def _embed_query(self, query: str, preferred_model: str, api_key: str | None = None) -> tuple[np.ndarray, str]:
        key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        if preferred_model.startswith("gemini:") and key:
            model_name = preferred_model.split(":", 1)[1]
            vecs = gemini_embed_batch([query], key, model=model_name)
            if vecs:
                return np.array(vecs[0], dtype=np.float32), preferred_model
        return np.array(local_semantic_embed(query), dtype=np.float32), "local:hash-ngram-384"

    def add_chunks(
        self,
        document_id: str,
        chunks: list[Document],
        api_key: str | None = None,
    ) -> list[str]:
        if not chunks:
            return []

        texts = [c.page_content for c in chunks]
        embeddings, model_name = self._embed_texts(texts, api_key=api_key)
        now = utc_now()
        chunk_ids: list[str] = []

        with self.db.connection() as conn:
            # Ensure parent workspace & document rows exist for standalone vector store usage
            conn.execute(
                """
                INSERT OR IGNORE INTO workspaces (id, name, path, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (self.workspace_id, self.workspace_id, "", now, now),
            )
            first_meta = dict(chunks[0].metadata or {})
            first_file = str(first_meta.get("filename", "document"))
            conn.execute(
                """
                INSERT OR IGNORE INTO documents (
                    id, workspace_id, filename, file_type, file_path, size_bytes, status, chunks, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    self.workspace_id,
                    first_file,
                    str(first_meta.get("file_type", ".txt")),
                    str(first_meta.get("source", "")),
                    0,
                    "ready",
                    len(chunks),
                    now,
                ),
            )
            for idx, (chunk, emb) in enumerate(zip(chunks, embeddings)):
                cid = f"{document_id}_{idx}_{uuid4().hex[:6]}"
                chunk_ids.append(cid)
                meta = dict(chunk.metadata or {})
                filename = str(meta.get("filename", "document"))
                heading = meta.get("heading")
                page = meta.get("page")
                if page is not None:
                    try:
                        page = int(page)
                    except (TypeError, ValueError):
                        page = None
                token_count = int(meta.get("token_count") or max(1, int(len(chunk.page_content.split()) * 1.33)))

                conn.execute(
                    """
                    INSERT INTO chunks (
                        id, workspace_id, document_id, filename, page, chunk_index,
                        heading, text, token_count, embedding_json, embedding_dim,
                        embedding_model, metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        self.workspace_id,
                        document_id,
                        filename,
                        page,
                        idx,
                        heading,
                        chunk.page_content,
                        token_count,
                        self.db.json_dumps(emb),
                        len(emb),
                        model_name,
                        self.db.json_dumps(meta),
                        now,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO chunks_fts (chunk_id, workspace_id, document_id, filename, heading, text)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (cid, self.workspace_id, document_id, filename, heading or "", chunk.page_content),
                )
        return chunk_ids

    def delete_document_chunks(self, document_id: str) -> int:
        with self.db.connection() as conn:
            conn.execute("DELETE FROM chunks_fts WHERE document_id = ?", (document_id,))
            cur = conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
        return cur.rowcount

    def search(
        self,
        query: str,
        k: int = 6,
        alpha: float = HYBRID_ALPHA,
        page_filter: int | None = None,
        use_mmr: bool = True,
        mmr_lambda: float = 0.72,
        api_key: str | None = None,
    ) -> list[dict[str, Any]]:
        if not query or not query.strip():
            return []

        with self.db.connection() as conn:
            if page_filter is not None:
                rows = conn.execute(
                    "SELECT * FROM chunks WHERE workspace_id = ? AND page = ?",
                    (self.workspace_id, int(page_filter)),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM chunks WHERE workspace_id = ?",
                    (self.workspace_id,),
                ).fetchall()

            if not rows:
                return []

            # Lexical BM25 via SQLite FTS5
            bm25_scores = self._fts_search(conn, query, page_filter=page_filter, limit=max(40, k * 6))

        # Dense similarity scoring
        query_terms = set(_content_tokens(query))
        embed_model_hint = rows[0]["embedding_model"] or "local:hash-ngram-384"
        q_vec, q_model = self._embed_query(query, embed_model_hint, api_key=api_key)

        dense_map: dict[str, float] = {}
        vec_cache: dict[str, np.ndarray] = {}
        row_map: dict[str, Any] = {}

        for row in rows:
            cid = row["id"]
            row_map[cid] = row
            row_model = row["embedding_model"] or "local:hash-ngram-384"
            if row_model == q_model and row["embedding_json"]:
                vec = np.array(self.db.json_loads(row["embedding_json"], []), dtype=np.float32)
            else:
                # Dimension/model mismatch fallback: compute fast local vector on the fly
                vec = np.array(local_semantic_embed(row["text"]), dtype=np.float32)
                if q_model != "local:hash-ngram-384":
                    q_vec = np.array(local_semantic_embed(query), dtype=np.float32)
                    q_model = "local:hash-ngram-384"
            vec_cache[cid] = vec
            sim = max(0.0, _cosine(q_vec, vec))
            # Mild exact-keyword overlap boost for domain terminology precision
            doc_tokens = set(_content_tokens(row["text"]))
            overlap = (len(query_terms & doc_tokens) / max(1, len(query_terms))) if query_terms else 0.0
            dense_map[cid] = min(1.0, 0.78 * sim + 0.22 * overlap)

        # Normalize lexical BM25 scores to [0, 1]
        lex_map: dict[str, float] = {}
        if bm25_scores:
            max_b = max(bm25_scores.values()) or 1.0
            for cid, s in bm25_scores.items():
                if cid in row_map:
                    lex_map[cid] = min(1.0, max(0.0, s / max_b))

        # Reciprocal Rank Fusion (RRF)
        rrf_k = 60.0
        dense_ranked = [cid for cid, _ in sorted(dense_map.items(), key=lambda x: x[1], reverse=True)]
        lex_ranked = [cid for cid, _ in sorted(lex_map.items(), key=lambda x: x[1], reverse=True)]

        dense_rank = {cid: r for r, cid in enumerate(dense_ranked, start=1)}
        lex_rank = {cid: r for r, cid in enumerate(lex_ranked, start=1)}

        fused_scores: dict[str, float] = {}
        for cid in row_map:
            dr = dense_rank.get(cid, len(row_map) + 50)
            lr = lex_rank.get(cid, len(row_map) + 50)
            rrf = alpha * (1.0 / (rrf_k + dr)) + (1.0 - alpha) * (1.0 / (rrf_k + lr))
            # Combine normalized RRF with raw weighted relevance for interpretable 0..1 confidence score
            raw = alpha * dense_map.get(cid, 0.0) + (1.0 - alpha) * lex_map.get(cid, 0.0)
            fused_scores[cid] = 0.55 * (rrf * (rrf_k + 1.0)) + 0.45 * raw

        ordered_ids = sorted(fused_scores.keys(), key=lambda c: fused_scores[c], reverse=True)

        # MMR Diversity Selection
        if use_mmr and len(ordered_ids) > k:
            pool = ordered_ids[: min(len(ordered_ids), k * 4)]
            selected: list[str] = []
            while len(selected) < k and pool:
                best_id = None
                best_mmr = -1e9
                for cid in pool:
                    rel = fused_scores[cid]
                    max_sim = max(
                        (_cosine(vec_cache[cid], vec_cache[s]) for s in selected),
                        default=0.0,
                    )
                    mmr_val = mmr_lambda * rel - (1.0 - mmr_lambda) * max_sim
                    if mmr_val > best_mmr:
                        best_mmr = mmr_val
                        best_id = cid
                if best_id is None:
                    break
                selected.append(best_id)
                pool.remove(best_id)
        else:
            selected = ordered_ids[:k]

        results: list[dict[str, Any]] = []
        for cid in selected:
            r = row_map[cid]
            results.append(
                {
                    "chunk_id": cid,
                    "document_id": r["document_id"],
                    "filename": r["filename"],
                    "page": r["page"],
                    "heading": r["heading"],
                    "text": r["text"],
                    "score": round(float(min(0.99, max(0.01, fused_scores[cid]))), 4),
                    "dense_score": round(float(dense_map.get(cid, 0.0)), 4),
                    "lexical_score": round(float(lex_map.get(cid, 0.0)), 4),
                    "token_count": r["token_count"],
                    "metadata": self.db.json_loads(r["metadata_json"], {}),
                }
            )
        return results

    def _fts_search(
        self,
        conn: Any,
        query: str,
        page_filter: int | None = None,
        limit: int = 30,
    ) -> dict[str, float]:
        tokens = _content_tokens(query) or _tokenize(query)
        if not tokens:
            return {}
        safe_terms = [f'"{t}"' for t in tokens[:10]]
        fts_query = " OR ".join(safe_terms)
        try:
            if page_filter is not None:
                rows = conn.execute(
                    """
                    SELECT f.chunk_id, bm25(chunks_fts) AS rank
                    FROM chunks_fts f
                    JOIN chunks c ON c.id = f.chunk_id
                    WHERE f.workspace_id = ? AND c.page = ? AND chunks_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (self.workspace_id, int(page_filter), fts_query, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT chunk_id, bm25(chunks_fts) AS rank
                    FROM chunks_fts
                    WHERE workspace_id = ? AND chunks_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (self.workspace_id, fts_query, limit),
                ).fetchall()
            # SQLite bm25() returns negative scores where lower is better
            return {r["chunk_id"]: abs(float(r["rank"])) + 0.01 for r in rows}
        except Exception:
            return {}

    def get_document_chunks(self, document_id: str) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, document_id, filename, page, chunk_index, heading, text, token_count, embedding_model
                FROM chunks WHERE document_id = ? ORDER BY chunk_index ASC
                """,
                (document_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def count_chunks(self) -> int:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM chunks WHERE workspace_id = ?",
                (self.workspace_id,),
            ).fetchone()
        return int(row["cnt"]) if row else 0
