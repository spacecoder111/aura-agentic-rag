from retrieval.workspace_vector_store import WorkspaceVectorStore
from langchain_core.documents import Document


def test_workspace_vector_store_can_index_and_search(tmp_path):
    store = WorkspaceVectorStore(str(tmp_path / "math"))
    try:
        store.add_documents([
            Document(
                page_content="The quadratic reciprocity law is a fundamental theorem of number theory.",
                metadata={"page": 128, "source": "number_theory.pdf"},
            ),
            Document(
                page_content="Prime numbers are integers greater than one with exactly two positive divisors.",
                metadata={"page": 12, "source": "number_theory.pdf"},
            ),
        ])
        results = store.similarity_search("What is quadratic reciprocity?", k=2)
        assert len(results) > 0
        assert any("quadratic reciprocity" in doc.page_content.lower() for doc in results)
    finally:
        store.close()


def test_workspace_vector_store_isolated(tmp_path):
    physics_store = WorkspaceVectorStore(str(tmp_path / "physics"))
    biology_store = WorkspaceVectorStore(str(tmp_path / "biology"))
    try:
        physics_store.add_documents([
            Document(page_content="Physics is the study of matter and energy.", metadata={"source": "physics.pdf"})
        ])
        biology_store.add_documents([
            Document(page_content="Biology is the study of living organisms.", metadata={"source": "biology.pdf"})
        ])
        physics_results = physics_store.similarity_search("What is physics?", k=1)
        biology_results = biology_store.similarity_search("What is biology?", k=1)
        assert physics_results and "physics" in physics_results[0].page_content.lower()
        assert biology_results and "biology" in biology_results[0].page_content.lower()
    finally:
        physics_store.close()
        biology_store.close()
