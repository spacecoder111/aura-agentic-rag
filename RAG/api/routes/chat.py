from __future__ import annotations

import json
from typing import Iterator
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from api.schemas import ChatRequest, FeedbackRequest
from aura_engine import AURAEngine
from core.database import get_db
from core.models import ChatMessage, utc_now
from memory.conversation_store import ConversationStore

router = APIRouter(prefix="/api/chat", tags=["chat"])
_engine = AURAEngine()


def _log_query(workspace_id: str | None, result: dict) -> None:
    try:
        db = get_db()
        with db.connection() as conn:
            conn.execute(
                """
                INSERT INTO query_logs (
                    id, workspace_id, intent, latency_ms, grounding_score,
                    retrieved_count, retried, provider, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid4().hex[:12],
                    workspace_id,
                    result.get("intent"),
                    result.get("latency_ms"),
                    result.get("grounding_score"),
                    len(result.get("sources") or []),
                    1 if result.get("retried") else 0,
                    result.get("provider"),
                    utc_now(),
                ),
            )
    except Exception:
        pass


@router.post("/stream")
def stream_chat(payload: ChatRequest) -> StreamingResponse:
    conv_store = ConversationStore()

    # Ensure conversation exists
    conversation_id = payload.conversation_id
    history: list[dict] = []
    if conversation_id:
        try:
            conv = conv_store.get(conversation_id)
            history = conv.get("messages", [])
        except KeyError:
            conversation_id = conv_store.create(
                workspace_id=payload.workspace_id,
                mode=payload.mode,
            )
    else:
        conversation_id = conv_store.create(
            workspace_id=payload.workspace_id,
            mode=payload.mode,
        )

    # Persist user message immediately
    user_msg = conv_store.add_message(
        conversation_id,
        ChatMessage(role="user", content=payload.query.strip()),
    )

    def sse_generator() -> Iterator[str]:
        meta = json.dumps({"conversation_id": conversation_id, "user_message_id": user_msg["id"]})
        yield f"event: meta\ndata: {meta}\n\n"

        try:
            for item in _engine.stream_ask(
                query=payload.query.strip(),
                workspace_id=payload.workspace_id,
                history=history,
                mode=payload.mode,
                top_k=payload.top_k,
                alpha=payload.alpha,
            ):
                event_name = item["event"]
                data = item["data"]

                if event_name == "done":
                    assistant_msg = conv_store.add_message(
                        conversation_id,
                        ChatMessage(
                            role="assistant",
                            content=data["answer"],
                            sources=data.get("sources") or [],
                            trace=data.get("trace") or [],
                            intent=data.get("intent"),
                            grounding_score=data.get("grounding_score"),
                            provider=data.get("provider"),
                            latency_ms=data.get("latency_ms"),
                        ),
                    )
                    _log_query(payload.workspace_id, data)
                    data["conversation_id"] = conversation_id
                    data["message_id"] = assistant_msg["id"]

                yield f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        except Exception as exc:
            err_payload = json.dumps({"error": str(exc)}, ensure_ascii=False)
            yield f"event: error\ndata: {err_payload}\n\n"

    return StreamingResponse(
        sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("")
def chat_sync(payload: ChatRequest) -> dict:
    conv_store = ConversationStore()
    conversation_id = payload.conversation_id
    history: list[dict] = []
    if conversation_id:
        try:
            history = conv_store.get(conversation_id).get("messages", [])
        except KeyError:
            conversation_id = conv_store.create(workspace_id=payload.workspace_id, mode=payload.mode)
    else:
        conversation_id = conv_store.create(workspace_id=payload.workspace_id, mode=payload.mode)

    conv_store.add_message(conversation_id, ChatMessage(role="user", content=payload.query.strip()))
    result = _engine.ask(
        query=payload.query.strip(),
        workspace_id=payload.workspace_id,
        history=history,
        mode=payload.mode,
    )
    msg = conv_store.add_message(
        conversation_id,
        ChatMessage(
            role="assistant",
            content=result.get("answer", ""),
            sources=result.get("sources") or [],
            trace=result.get("trace") or [],
            intent=result.get("intent"),
            grounding_score=result.get("grounding_score"),
            provider=result.get("provider"),
            latency_ms=result.get("latency_ms"),
        ),
    )
    _log_query(payload.workspace_id, result)
    result["conversation_id"] = conversation_id
    result["message_id"] = msg["id"]
    return result


@router.post("/messages/{message_id}/feedback")
def submit_feedback(message_id: str, payload: FeedbackRequest) -> dict:
    ok = ConversationStore().set_feedback(message_id, payload.feedback)
    if not ok:
        raise HTTPException(status_code=404, detail="Message not found.")
    return {"updated": True, "message_id": message_id, "feedback": payload.feedback}
