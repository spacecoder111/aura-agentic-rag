from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from api.schemas import ConversationCreate, ConversationRename
from memory.conversation_store import ConversationStore

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("")
def list_conversations(
    workspace_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict]:
    return ConversationStore().list(workspace_id=workspace_id, search=search)


@router.post("", status_code=201)
def create_conversation(payload: ConversationCreate) -> dict:
    store = ConversationStore()
    cid = store.create(
        title=payload.title,
        workspace_id=payload.workspace_id,
        mode=payload.mode,
    )
    return store.get(cid)


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str) -> dict:
    try:
        return ConversationStore().get(conversation_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/{conversation_id}")
def rename_conversation(conversation_id: str, payload: ConversationRename) -> dict:
    try:
        return ConversationStore().rename(conversation_id, payload.title)
    except KeyError:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: str) -> dict:
    try:
        ok = ConversationStore().delete(conversation_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True, "id": conversation_id}


@router.get("/{conversation_id}/export")
def export_conversation(conversation_id: str, format: str = Query(default="md")):
    try:
        conv = ConversationStore().get(conversation_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    if format == "json":
        return conv

    lines = [
        f"# {conv['title']}",
        "",
        f"*Exported from AURA — Intelligence, Grounded.*",
        "",
        "---",
        "",
    ]
    for m in conv.get("messages", []):
        role_label = "**You**" if m["role"] == "user" else "**AURA**"
        lines.append(f"### {role_label}")
        lines.append(m["content"])
        if m.get("sources"):
            lines.append("")
            lines.append("**Sources:**")
            for s in m["sources"]:
                pg = f", p.{s['page']}" if s.get("page") is not None else ""
                lines.append(f"- `[{s.get('citation_id', 'S?')}]` {s.get('filename')}{pg}")
        lines.append("")
    return PlainTextResponse("\n".join(lines), media_type="text/markdown")
