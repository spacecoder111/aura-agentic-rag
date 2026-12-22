from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.config import MAX_UPLOAD_BYTES
from core.security import ensure_within_directory, sanitize_filename, validate_upload
from retrieval.hybrid_store import HybridWorkspaceStore
from services.document_service import DocumentService
from services.web_scraper import scrape_url
from workspaces.manager import WorkspaceManager


class ScrapePayload(BaseModel):
    url: str = Field(..., min_length=4, max_length=2000)


class PasteNotePayload(BaseModel):
    title: str = Field(default="Untitled note", max_length=120)
    content: str = Field(..., min_length=10, max_length=200000)

router = APIRouter(prefix="/api/workspaces/{workspace_id}/documents", tags=["documents"])


@router.get("")
def list_documents(workspace_id: str) -> list[dict]:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return DocumentService().list_documents(workspace_id)


@router.post("/upload", status_code=201)
async def upload_documents(workspace_id: str, files: list[UploadFile] = File(...)) -> dict:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    if not files:
        raise HTTPException(status_code=400, detail="No files were provided.")

    docs_dir = Path(ws.documents_path)
    docs_dir.mkdir(parents=True, exist_ok=True)
    service = DocumentService()

    results: list[dict] = []
    errors: list[dict] = []

    for upload in files:
        raw_name = upload.filename or "document.txt"
        try:
            content = await upload.read(MAX_UPLOAD_BYTES + 1)
            safe_name = validate_upload(raw_name, len(content))
            dest = ensure_within_directory(docs_dir / safe_name, docs_dir)
            dest.write_bytes(content)

            ingested = service.ingest_for_workspace(
                workspace_id=workspace_id,
                file_path=dest,
                original_filename=safe_name,
            )
            results.append(ingested)
        except Exception as exc:
            errors.append({"filename": raw_name, "error": str(exc)})

    if not results and errors:
        raise HTTPException(status_code=400, detail=errors[0]["error"])

    return {"uploaded": results, "errors": errors}


@router.post("/scrape", status_code=201)
def scrape_web_url(workspace_id: str, payload: ScrapePayload) -> dict:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    try:
        scraped = scrape_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to scrape URL: {exc}")

    docs_dir = Path(ws.documents_path)
    docs_dir.mkdir(parents=True, exist_ok=True)
    safe_name = sanitize_filename(scraped["filename"])
    dest = ensure_within_directory(docs_dir / safe_name, docs_dir)
    dest.write_text(scraped["markdown"], encoding="utf-8")

    ingested = DocumentService().ingest_for_workspace(
        workspace_id=workspace_id,
        file_path=dest,
        original_filename=safe_name,
    )
    ingested["source_url"] = scraped["url"]
    ingested["source_title"] = scraped["title"]
    return ingested


@router.post("/paste", status_code=201)
def paste_text_note(workspace_id: str, payload: PasteNotePayload) -> dict:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    docs_dir = Path(ws.documents_path)
    docs_dir.mkdir(parents=True, exist_ok=True)
    raw_title = (payload.title or "note").strip()
    safe_stem = "".join(c if c.isalnum() or c in " _-" else "_" for c in raw_title).strip() or "note"
    safe_name = sanitize_filename(f"{safe_stem}.md")
    dest = ensure_within_directory(docs_dir / safe_name, docs_dir)
    markdown = f"# {raw_title}\n\n{payload.content.strip()}\n"
    dest.write_text(markdown, encoding="utf-8")

    return DocumentService().ingest_for_workspace(
        workspace_id=workspace_id,
        file_path=dest,
        original_filename=safe_name,
    )


@router.get("/{document_id}/download")
def download_document(workspace_id: str, document_id: str) -> FileResponse:
    ws = WorkspaceManager().get(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    doc = DocumentService().get_document(workspace_id, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    fpath = ensure_within_directory(Path(doc["file_path"]), Path(ws.documents_path))
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="File not found on disk.")
    return FileResponse(str(fpath), filename=doc["filename"])


@router.get("/{document_id}/chunks")
def get_document_chunks(workspace_id: str, document_id: str) -> dict:
    service = DocumentService()
    doc = service.get_document(workspace_id, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    chunks = HybridWorkspaceStore(workspace_id).get_document_chunks(document_id)
    return {"document": doc, "chunks": chunks}


@router.post("/{document_id}/reindex")
def reindex_document(workspace_id: str, document_id: str) -> dict:
    service = DocumentService()
    doc = service.get_document(workspace_id, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    fpath = Path(doc["file_path"])
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="Source file no longer exists on disk.")
    return service.ingest_for_workspace(
        workspace_id=workspace_id,
        file_path=fpath,
        original_filename=doc["filename"],
        replace_duplicate=True,
    )


@router.delete("/{document_id}")
def delete_document(workspace_id: str, document_id: str) -> dict:
    deleted = DocumentService().delete_document(workspace_id, document_id, remove_file=True)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True, "id": document_id}
