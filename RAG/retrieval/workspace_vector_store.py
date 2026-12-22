from __future__ import annotations

from pathlib import Path
from typing import List
from uuid import uuid4

from langchain_core.documents import Document

from core.database import AuraDatabase
from retrieval.hybrid_store import HybridWorkspaceStore


class WorkspaceVectorStore:
    """
    Backward-compatible workspace-isolated vector store backed by
    HybridWorkspaceStore (Dense + SQLite FTS5 BM25 + RRF + MMR).
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.vector_path = self.workspace_path / "vector_db"
        self.vector_path.mkdir(parents=True, exist_ok=True)
        self.workspace_id = self.workspace_path.name
        self.db = AuraDatabase(self.vector_path / "aura_hybrid.db")
        self.store = HybridWorkspaceStore(workspace_id=self.workspace_id, db=self.db)

    def create(self, documents: List[Document]) -> "WorkspaceVectorStore":
        if not documents:
            raise ValueError("Cannot create vector store from empty documents.")
        self.add_documents(documents)
        return self

    def load(self) -> "WorkspaceVectorStore":
        return self

    def add_documents(self, documents: List[Document]) -> int:
        if not documents:
            return 0
        doc_id = uuid4().hex[:12]
        self.store.add_chunks(document_id=doc_id, chunks=documents)
        return len(documents)

    def search(self, query: str, k: int = 5) -> List[Document]:
        hits = self.store.search(query=query, k=k)
        return [
            Document(
                page_content=h["text"],
                metadata={
                    **(h.get("metadata") or {}),
                    "filename": h["filename"],
                    "page": h["page"],
                    "score": h["score"],
                    "chunk_id": h["chunk_id"],
                },
            )
            for h in hits
        ]

    def similarity_search(self, query: str, k: int = 5) -> List[Document]:
        return self.search(query, k=k)

    def close(self) -> None:
        return None
