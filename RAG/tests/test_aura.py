from pathlib import Path

from core.database import AuraDatabase
from core.security import (
    ensure_within_directory,
    sanitize_filename,
    validate_identifier,
    validate_upload,
)
from retrieval.hybrid_store import HybridWorkspaceStore
from retrieval.query_router import QueryIntent, QueryRouter
from services.document_service import DocumentService
from services.eval_service import EvalService
from workspaces.manager import WorkspaceManager
from graph.workflow import AURAGraph
from memory.conversation_store import ConversationStore
from langchain_core.documents import Document


def test_security_guards(tmp_path):
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("my weird*file?.md") == "my weird_file.md"
    assert validate_identifier("abc_123-def") == "abc_123-def"

    try:
        validate_identifier("../evil")
        assert False, "Should reject traversal"
    except ValueError:
        pass

    base = tmp_path / "ws"
    base.mkdir()
    try:
        ensure_within_directory(tmp_path / "outside.txt", base)
        assert False, "Should reject escape"
    except ValueError:
        pass

    assert validate_upload("paper.pdf", 1024) == "paper.pdf"
    try:
        validate_upload("malware.exe", 100)
        assert False, "Should reject unsupported extension"
    except ValueError:
        pass


def test_query_router_intents():
    router = QueryRouter()
    assert router.route("hello", True) == QueryIntent.GENERAL
    assert router.route("What is gravity?", False) == QueryIntent.GENERAL
    assert router.route("What does page 12 say?", True) == QueryIntent.PAGE_LOOKUP
    assert router.route("Compare BM25 vs Dense embeddings", True) == QueryIntent.COMPARISON
    assert router.route("Summarize the architecture", True) == QueryIntent.SUMMARY
    decision = router.analyze("Compare BM25 and Dense", True)
    assert len(decision.sub_queries) == 3


def test_workspace_isolation_and_no_substring_spoof(tmp_path):
    mgr = WorkspaceManager(base_dir=tmp_path)
    ws = mgr.create_workspace("Quantum Physics")
    assert mgr.get(ws.id) is not None
    # Substring of workspace name must NOT spoof workspace lookup
    assert mgr.get("Quantum") is None
    assert mgr.get(ws.id[:4]) is None
    assert mgr.delete_by_id(ws.id) is True
    assert mgr.get(ws.id) is None


def test_hybrid_store_rrf_and_page_filter(tmp_path):
    db = AuraDatabase(tmp_path / "test.db")
    with db.connection() as conn:
        conn.execute(
            "INSERT INTO workspaces (id, name, path, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            ("ws1", "Test", str(tmp_path), "2026-01-01", "2026-01-01"),
        )
    store = HybridWorkspaceStore("ws1", db=db)
    store.add_chunks(
        "doc1",
        [
            Document(
                page_content="Reciprocal Rank Fusion (RRF) merges BM25 lexical rankings with dense vector search using k=60.",
                metadata={"filename": "rag.md", "page": 1, "heading": "RRF"},
            ),
            Document(
                page_content="Tesseract OCR extracts text from scanned PDF pages after grayscale autocontrast preprocessing.",
                metadata={"filename": "ocr.md", "page": 2, "heading": "OCR"},
            ),
        ],
    )
    hits = store.search("How does RRF combine BM25 and vector search?", k=2)
    assert len(hits) == 2
    assert "Reciprocal Rank Fusion" in hits[0]["text"]
    assert hits[0]["score"] >= hits[1]["score"]

    page_hits = store.search("OCR", k=5, page_filter=2)
    assert len(page_hits) == 1
    assert page_hits[0]["page"] == 2


def test_document_dedup_graph_and_agent_pipeline(tmp_path, monkeypatch):
    import core.database as db_mod
    import core.config as cfg
    import retrieval.hybrid_store as hs_mod
    import graph.workflow as wf_mod

    db = AuraDatabase(tmp_path / "aura.db")
    monkeypatch.setattr(db_mod, "_default_db", db)
    monkeypatch.setattr(db_mod, "DB_PATH", tmp_path / "aura.db")
    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "aura.db")
    monkeypatch.setattr(hs_mod, "get_db", lambda: db)
    monkeypatch.setattr(wf_mod, "HybridWorkspaceStore", lambda ws_id, **kw: HybridWorkspaceStore(ws_id, db=db))

    mgr = WorkspaceManager(base_dir=tmp_path / "workspaces", db=db)
    ws = mgr.create_workspace("Research")
    doc_path = Path(ws.documents_path) / "rag_notes.md"
    doc_path.write_text(
        "# Hybrid RAG\n\nReciprocal Rank Fusion (RRF) blends BM25 with Dense Embeddings.\n\n"
        "# CRAG Grading\n\nAgentic CRAG grades chunk relevance and triggers query rewrite if needed.\n",
        encoding="utf-8",
    )

    service = DocumentService(db=db)
    first = service.ingest_for_workspace(ws.id, doc_path)
    assert first["chunks"] >= 2
    assert first["duplicate"] is False

    second = service.ingest_for_workspace(ws.id, doc_path, replace_duplicate=False)
    assert second["duplicate"] is True

    graph_data = service.get_knowledge_graph(ws.id)
    assert len(graph_data["nodes"]) >= 2

    aura = AURAGraph()
    result = aura.ask("How does RRF work?", workspace_id=ws.id)
    assert result["answer"]
    assert result["sources"]
    assert len(result["trace"]) == 7
    assert "No LLM API key is configured" in result["answer"] or result["grounding_score"] > 0.0

    eval_res = EvalService(db=db).run_benchmark(
        ws.id,
        cases=[
            {
                "query": "What does Hybrid RAG blend?",
                "expected_terms": ["bm25", "rrf"],
                "category": "RAG",
            }
        ],
    )
    assert eval_res["total_cases"] == 1
    assert eval_res["avg_recall"] == 1.0


def test_conversation_store_crud(tmp_path):
    store = ConversationStore(root=tmp_path)
    cid = store.create(title="My Thread", mode="workspace")
    loaded = store.get(cid)
    assert loaded["title"] == "My Thread"
    store.rename(cid, "Renamed Thread")
    assert store.get(cid)["title"] == "Renamed Thread"
    assert store.delete(cid) is True
