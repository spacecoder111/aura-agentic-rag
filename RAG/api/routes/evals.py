from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from api.schemas import EvalRunRequest
from services.eval_service import EvalService
from workspaces.manager import WorkspaceManager

router = APIRouter(prefix="/api/evals", tags=["evals"])


@router.get("")
def list_eval_runs(workspace_id: str | None = Query(default=None)) -> list[dict]:
    return EvalService().list_runs(workspace_id=workspace_id)


@router.post("/run")
def run_eval(payload: EvalRunRequest) -> dict:
    ws = WorkspaceManager().get(payload.workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    try:
        return EvalService().run_benchmark(
            workspace_id=payload.workspace_id,
            cases=payload.custom_cases,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
