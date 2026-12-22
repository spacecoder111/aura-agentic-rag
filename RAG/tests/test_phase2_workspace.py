from pathlib import Path
from langchain_core.documents import Document

from workspaces.manager import WorkspaceManager
from retrieval.workspace_vector_store import WorkspaceVectorStore


def test_workspace_vector_isolation(tmp_path):
    manager = WorkspaceManager(tmp_path)
    workspace = manager.create_workspace("Physics")
    store = WorkspaceVectorStore(workspace["path"])
    try:
        store.add_documents([
            Document(
                page_content="Newton's laws describe the relationship between force, mass and acceleration.",
                metadata={"source": "physics.txt", "workspace": "Physics"},
            )
        ])
        results = store.similarity_search("What is Newton's second law?", k=1)
        assert len(results) == 1
        assert "Newton" in results[0].page_content
    finally:
        store.close()


def test_workspace_has_separate_vector_directory(tmp_path):
    manager = WorkspaceManager(tmp_path)
    first = manager.create_workspace("Book One")
    second = manager.create_workspace("Book Two")
    assert Path(first["path"]) / "vector_db" != Path(second["path"]) / "vector_db"
