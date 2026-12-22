from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

from core.config import CHUNK_OVERLAP, CHUNK_SIZE
from core.database import AuraDatabase, get_db
from core.models import utc_now
from core.security import compute_sha256, sanitize_filename
from graph.llm_client import runtime_llm_config
from ingestion.document_chunker import DocumentChunker
from ingestion.document_loader import UniversalDocumentLoader
from ingestion.entity_extractor import extract_entities_and_edges
from retrieval.hybrid_store import HybridWorkspaceStore
from retrieval.workspace_vector_store import WorkspaceVectorStore
from workspaces.manager import WorkspaceManager


class DocumentService:
    """
    End-to-end document ingestion service for AURA 2.0:
      Validate -> Deduplicate (SHA-256) -> Load (native + OCR) ->
      Structure-aware Chunk -> Hybrid Embed + FTS5 Index -> Knowledge Graph Extraction
    """

    def __init__(self, db: AuraDatabase | None = None):
        self.db = db or get_db()
        self.loader = UniversalDocumentLoader()
        self.chunker = DocumentChunker(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )

    def ingest_for_workspace(
        self,
        workspace_id: str,
        file_path: str | Path,
        original_filename: str | None = None,
        replace_duplicate: bool = True,
    ) -> dict[str, Any]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        filename = sanitize_filename(original_filename or path.name)
        raw_bytes = path.read_bytes()
        sha256 = compute_sha256(raw_bytes)
        size_bytes = len(raw_bytes)

        # Deduplication check
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id, filename, chunks, pages, ocr_used, word_count, created_at FROM documents WHERE workspace_id = ? AND sha256 = ?",
                (workspace_id, sha256),
            ).fetchone()

        if existing and not replace_duplicate:
            return {
                "id": existing["id"],
                "filename": existing["filename"],
                "file_type": path.suffix.lower(),
                "chunks": existing["chunks"],
                "pages": existing["pages"],
                "ocr_used": bool(existing["ocr_used"]),
                "word_count": existing["word_count"],
                "duplicate": True,
                "indexed": existing["chunks"],
            }

        if existing and replace_duplicate:
            self.delete_document(workspace_id, existing["id"], remove_file=False)

        # Load + chunk
        documents = self.loader.load(str(path))
        chunks = self.chunker.split(documents)

        doc_id = uuid4().hex[:12]
        ocr_pages_set = {
            d.metadata.get("page")
            for d in documents
            if d.metadata.get("ocr_used") and d.metadata.get("page") is not None
        }
        ocr_used = any(bool(d.metadata.get("ocr_used")) for d in documents)
        ocr_pages_count = len(ocr_pages_set) if ocr_pages_set else (1 if ocr_used else 0)
        pages_set = {d.metadata.get("page") for d in documents if d.metadata.get("page") is not None}
        pages_count = max(pages_set) if pages_set else len(documents)
        word_count = sum(len((d.page_content or "").split()) for d in documents)

        for idx, chunk in enumerate(chunks):
            chunk.metadata["filename"] = filename
            chunk.metadata["document_id"] = doc_id
            chunk.metadata["workspace_id"] = workspace_id
            chunk.metadata["file_type"] = path.suffix.lower()
            chunk.metadata["chunk_index"] = idx
            chunk.metadata["total_chunks"] = len(chunks)

        now = utc_now()
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, workspace_id, filename, file_type, file_path, size_bytes,
                    sha256, status, chunks, pages, ocr_used, word_count, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    workspace_id,
                    filename,
                    path.suffix.lower(),
                    str(path),
                    size_bytes,
                    sha256,
                    "ready",
                    len(chunks),
                    pages_count,
                    1 if ocr_used else 0,
                    word_count,
                    self.db.json_dumps(
                        {
                            "source_type": documents[0].metadata.get("source_type", "document"),
                            "ocr_pages": ocr_pages_count,
                        }
                    ),
                    now,
                ),
            )
            conn.execute("UPDATE workspaces SET updated_at = ? WHERE id = ?", (now, workspace_id))

        store = HybridWorkspaceStore(workspace_id, db=self.db)
        api_key = runtime_llm_config.gemini_api_key or None
        chunk_ids = store.add_chunks(doc_id, chunks, api_key=api_key)

        # Update knowledge graph entities incrementally
        self._rebuild_graph(workspace_id)

        return {
            "id": doc_id,
            "workspace_id": workspace_id,
            "filename": filename,
            "file_type": path.suffix.lower(),
            "size_bytes": size_bytes,
            "status": "ready",
            "documents": len(documents),
            "pages": pages_count,
            "ocr_used": ocr_used,
            "ocr_pages": ocr_pages_count,
            "word_count": word_count,
            "chunks": len(chunks),
            "indexed": len(chunk_ids),
            "duplicate": False,
            "created_at": now,
        }

    def ingest(self, file_path: str, workspace_path: str) -> dict[str, Any]:
        """Backward-compatible ingestion method for legacy callers/tests."""
        file = Path(file_path)
        if not file.exists():
            raise FileNotFoundError(f"File not found: {file}")

        documents = self.loader.load(str(file), workspace_path=workspace_path)
        chunks = self.chunker.split(documents)
        for idx, chunk in enumerate(chunks):
            chunk.metadata["workspace_path"] = str(workspace_path)
            chunk.metadata["filename"] = file.name
            chunk.metadata["file_type"] = file.suffix.lower()
            chunk.metadata["chunk_index"] = idx
            chunk.metadata["total_chunks"] = len(chunks)

        store = WorkspaceVectorStore(workspace_path)
        try:
            count = store.add_documents(chunks)
        finally:
            store.close()

        # Also mirror into central DB if this workspace is registered
        ws = WorkspaceManager().get_by_path(workspace_path)
        if ws:
            try:
                self.ingest_for_workspace(ws.id, file_path)
            except Exception:
                pass

        return {
            "filename": file.name,
            "file_type": file.suffix.lower(),
            "documents": len(documents),
            "chunks": len(chunks),
            "indexed": count,
        }

    def list_documents(self, workspace_id: str) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, workspace_id, filename, file_type, size_bytes, status,
                       chunks, pages, ocr_used, word_count, error, metadata_json, created_at
                FROM documents WHERE workspace_id = ?
                ORDER BY created_at DESC
                """,
                (workspace_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "workspace_id": r["workspace_id"],
                "filename": r["filename"],
                "file_type": r["file_type"],
                "size_bytes": r["size_bytes"],
                "status": r["status"],
                "chunks": r["chunks"],
                "pages": r["pages"],
                "ocr_used": bool(r["ocr_used"]),
                "word_count": r["word_count"],
                "error": r["error"],
                "metadata": self.db.json_loads(r["metadata_json"], {}),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_document(self, workspace_id: str, document_id: str) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            r = conn.execute(
                "SELECT * FROM documents WHERE workspace_id = ? AND id = ?",
                (workspace_id, document_id),
            ).fetchone()
        if not r:
            return None
        return {
            "id": r["id"],
            "workspace_id": r["workspace_id"],
            "filename": r["filename"],
            "file_type": r["file_type"],
            "file_path": r["file_path"],
            "size_bytes": r["size_bytes"],
            "status": r["status"],
            "chunks": r["chunks"],
            "pages": r["pages"],
            "ocr_used": bool(r["ocr_used"]),
            "word_count": r["word_count"],
            "metadata": self.db.json_loads(r["metadata_json"], {}),
            "created_at": r["created_at"],
        }

    def delete_document(self, workspace_id: str, document_id: str, remove_file: bool = True) -> bool:
        doc = self.get_document(workspace_id, document_id)
        if not doc:
            return False

        HybridWorkspaceStore(workspace_id, db=self.db).delete_document_chunks(document_id)
        with self.db.connection() as conn:
            conn.execute(
                "DELETE FROM documents WHERE workspace_id = ? AND id = ?",
                (workspace_id, document_id),
            )
        if remove_file and doc.get("file_path"):
            p = Path(doc["file_path"])
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass
        self._rebuild_graph(workspace_id)
        return True

    def _rebuild_graph(self, workspace_id: str) -> None:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT document_id, text FROM chunks WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchall()

        if not rows:
            with self.db.connection() as conn:
                conn.execute("DELETE FROM entities WHERE workspace_id = ?", (workspace_id,))
                conn.execute("DELETE FROM entity_edges WHERE workspace_id = ?", (workspace_id,))
            return

        texts = [r["text"] for r in rows]
        entities, edges = extract_entities_and_edges(texts, max_entities=30)

        doc_map: dict[str, set[str]] = {}
        for name, _, _ in entities:
            low = name.lower()
            doc_map[name] = {r["document_id"] for r in rows if low in r["text"].lower()}

        with self.db.connection() as conn:
            conn.execute("DELETE FROM entities WHERE workspace_id = ?", (workspace_id,))
            conn.execute("DELETE FROM entity_edges WHERE workspace_id = ?", (workspace_id,))
            for name, etype, freq in entities:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO entities (id, workspace_id, name, entity_type, frequency, doc_ids_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uuid4().hex[:10],
                        workspace_id,
                        name,
                        etype,
                        freq,
                        self.db.json_dumps(sorted(doc_map.get(name, set()))),
                    ),
                )
            for src, tgt, weight in edges:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO entity_edges (workspace_id, source_name, target_name, weight)
                    VALUES (?, ?, ?, ?)
                    """,
                    (workspace_id, src, tgt, weight),
                )

    def get_knowledge_graph(self, workspace_id: str) -> dict[str, Any]:
        docs = self.list_documents(workspace_id)
        with self.db.connection() as conn:
            entities = conn.execute(
                "SELECT name, entity_type, frequency, doc_ids_json FROM entities WHERE workspace_id = ? ORDER BY frequency DESC",
                (workspace_id,),
            ).fetchall()
            edges = conn.execute(
                "SELECT source_name, target_name, weight FROM entity_edges WHERE workspace_id = ? ORDER BY weight DESC LIMIT 90",
                (workspace_id,),
            ).fetchall()

        nodes: list[dict[str, Any]] = []
        links: list[dict[str, Any]] = []
        doc_ids_present = {d["id"] for d in docs}

        for d in docs:
            nodes.append(
                {
                    "id": f"doc:{d['id']}",
                    "label": d["filename"],
                    "group": "document",
                    "weight": max(4, d["chunks"]),
                    "meta": {"pages": d["pages"], "chunks": d["chunks"], "ocr_used": d["ocr_used"]},
                }
            )

        for e in entities:
            nid = f"ent:{e['name']}"
            nodes.append(
                {
                    "id": nid,
                    "label": e["name"],
                    "group": e["entity_type"],
                    "weight": int(e["frequency"]),
                    "meta": {"frequency": int(e["frequency"])},
                }
            )
            for doc_id in self.db.json_loads(e["doc_ids_json"], []):
                if doc_id in doc_ids_present:
                    links.append(
                        {
                            "source": f"doc:{doc_id}",
                            "target": nid,
                            "weight": 1,
                            "kind": "mentions",
                        }
                    )

        for edge in edges:
            links.append(
                {
                    "source": f"ent:{edge['source_name']}",
                    "target": f"ent:{edge['target_name']}",
                    "weight": int(edge["weight"]),
                    "kind": "co_occurs",
                }
            )

        return {"nodes": nodes, "links": links}
