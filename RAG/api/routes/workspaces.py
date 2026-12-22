from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from api.schemas import SearchRequest, WorkspaceCreate, WorkspaceUpdate
from core.auth import get_owner_id
from core.database import get_db
from retrieval.hybrid_store import HybridWorkspaceStore
from services.document_service import DocumentService
from workspaces.manager import WorkspaceManager

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def _enrich_workspace(ws_dict: dict) -> dict:
    db = get_db()
    with db.connection() as conn:
        doc_row = conn.execute(
            """
            SELECT COUNT(*) AS doc_count,
                   COALESCE(SUM(chunks), 0) AS chunk_count,
                   COALESCE(SUM(word_count), 0) AS word_count,
                   COALESCE(SUM(CASE WHEN ocr_used = 1 THEN 1 ELSE 0 END), 0) AS ocr_count
            FROM documents WHERE workspace_id = ?
            """,
            (ws_dict["id"],),
        ).fetchone()
        conv_row = conn.execute(
            "SELECT COUNT(*) AS conv_count FROM conversations WHERE workspace_id = ?",
            (ws_dict["id"],),
        ).fetchone()
    return {
        "id": ws_dict["id"],
        "name": ws_dict["name"],
        "description": ws_dict.get("description", ""),
        "color": ws_dict.get("color", "#6EE7F9"),
        "created_at": ws_dict.get("created_at", ""),
        "doc_count": int(doc_row["doc_count"]) if doc_row else 0,
        "chunk_count": int(doc_row["chunk_count"]) if doc_row else 0,
        "word_count": int(doc_row["word_count"]) if doc_row else 0,
        "ocr_count": int(doc_row["ocr_count"]) if doc_row else 0,
        "conversation_count": int(conv_row["conv_count"]) if conv_row else 0,
    }


@router.get("")
def list_workspaces(request: Request) -> list[dict]:
    owner_id = get_owner_id(request)
    mgr = WorkspaceManager()
    return [_enrich_workspace(w.to_dict()) for w in mgr.list_workspaces(owner_id=owner_id)]


@router.post("", status_code=201)
def create_workspace(payload: WorkspaceCreate, request: Request) -> dict:
    owner_id = get_owner_id(request)
    mgr = WorkspaceManager()
    try:
        ws = mgr.create_workspace(
            name=payload.name,
            description=payload.description,
            color=payload.color,
            owner_id=owner_id,
        )
        return _enrich_workspace(ws.to_dict())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/{workspace_id}")
def get_workspace(workspace_id: str) -> dict:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return _enrich_workspace(ws.to_dict())


@router.patch("/{workspace_id}")
def update_workspace(workspace_id: str, payload: WorkspaceUpdate) -> dict:
    try:
        ws = WorkspaceManager().update_workspace(
            workspace_id,
            name=payload.name,
            description=payload.description,
            color=payload.color,
        )
        return _enrich_workspace(ws.to_dict())
    except KeyError:
        raise HTTPException(status_code=404, detail="Workspace not found.")


@router.delete("/{workspace_id}")
def delete_workspace(workspace_id: str) -> dict:
    deleted = WorkspaceManager().delete_by_id(workspace_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return {"deleted": True, "id": workspace_id}


@router.get("/{workspace_id}/graph")
def get_workspace_graph(workspace_id: str) -> dict:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return DocumentService().get_knowledge_graph(workspace_id)


@router.post("/{workspace_id}/search")
def hybrid_search(workspace_id: str, payload: SearchRequest) -> dict:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    hits = HybridWorkspaceStore(workspace_id).search(
        query=payload.query,
        k=payload.top_k,
        alpha=payload.alpha,
        page_filter=payload.page_filter,
    )
    return {"query": payload.query, "count": len(hits), "results": hits}
