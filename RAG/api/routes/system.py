from __future__ import annotations

import sys

from fastapi import APIRouter

from api.schemas import SettingsUpdate
from core.config import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    HYBRID_ALPHA,
    REPO_ROOT,
    SUPPORTED_EXTENSIONS,
    TOP_K,
)
from core.database import get_db
from graph.llm_client import MultiProviderLLM, runtime_llm_config

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "app": APP_NAME,
        "tagline": APP_TAGLINE,
        "version": APP_VERSION,
        "provider": runtime_llm_config.active_provider(),
        "llm_ready": runtime_llm_config.is_ready(),
    }


@router.get("/status")
def system_status() -> dict:
    ocr_ready = False
    ocr_ver = None
    try:
        from OCR.ocr import is_ocr_available, tesseract_version

        ocr_ready = is_ocr_available()
        ocr_ver = tesseract_version()
    except Exception:
        ocr_ready = False

    db = get_db()
    with db.connection() as conn:
        ws_count = conn.execute("SELECT COUNT(*) FROM workspaces").fetchone()[0]
        doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        chunk_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        conv_count = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
        query_count = conn.execute("SELECT COUNT(*) FROM query_logs").fetchone()[0]
        avg_lat = conn.execute("SELECT AVG(latency_ms) FROM query_logs").fetchone()[0]
        avg_grd = conn.execute(
            "SELECT AVG(grounding_score) FROM query_logs WHERE grounding_score IS NOT NULL AND provider != 'unconfigured'"
        ).fetchone()[0]

    return {
        "app": APP_NAME,
        "tagline": APP_TAGLINE,
        "version": APP_VERSION,
        "llm": runtime_llm_config.public_status(),
        "ocr_available": ocr_ready,
        "ocr_version": ocr_ver,
        "supported_formats": sorted(SUPPORTED_EXTENSIONS.keys()),
        "defaults": {
            "top_k": TOP_K,
            "hybrid_alpha": HYBRID_ALPHA,
            "chunk_size": CHUNK_SIZE,
            "chunk_overlap": CHUNK_OVERLAP,
        },
        "metrics": {
            "workspaces": int(ws_count),
            "documents": int(doc_count),
            "chunks": int(chunk_count),
            "conversations": int(conv_count),
            "total_queries": int(query_count),
            "avg_latency_ms": round(float(avg_lat), 2) if avg_lat else 0.0,
            "avg_grounding": round(float(avg_grd), 3) if avg_grd else 0.0,
        },
    }


@router.post("/settings")
def update_settings(payload: SettingsUpdate) -> dict:
    if payload.provider is not None:
        runtime_llm_config.provider = payload.provider
    if payload.gemini_api_key is not None:
        runtime_llm_config.gemini_api_key = payload.gemini_api_key.strip()
    if payload.gemini_model is not None and payload.gemini_model.strip():
        runtime_llm_config.gemini_model = payload.gemini_model.strip()
    if payload.openai_api_key is not None:
        runtime_llm_config.openai_api_key = payload.openai_api_key.strip()
    if payload.openai_model is not None and payload.openai_model.strip():
        runtime_llm_config.openai_model = payload.openai_model.strip()
    if payload.openai_base_url is not None and payload.openai_base_url.strip():
        runtime_llm_config.openai_base_url = payload.openai_base_url.strip()
    return {"updated": True, "llm": runtime_llm_config.public_status()}


@router.post("/settings/test")
def test_settings() -> dict:
    return MultiProviderLLM().test_connection()


@router.get("/analytics")
def analytics(workspace_id: str | None = None) -> dict:
    db = get_db()
    with db.connection() as conn:
        if workspace_id:
            logs = conn.execute(
                "SELECT * FROM query_logs WHERE workspace_id = ? ORDER BY created_at DESC LIMIT 40",
                (workspace_id,),
            ).fetchall()
        else:
            logs = conn.execute(
                "SELECT * FROM query_logs ORDER BY created_at DESC LIMIT 40"
            ).fetchall()
    return {"logs": [dict(r) for r in logs]}
