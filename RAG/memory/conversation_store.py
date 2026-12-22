from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from core.config import CONVERSATIONS_DIR
from core.database import AuraDatabase, get_db
from core.models import ChatMessage, utc_now
from core.security import validate_identifier


class ConversationStore:
    """
    Workspace-scoped conversation store.

    Defaults to SQLite persistence; if initialized with a custom directory path
    (legacy tests), uses an isolated SQLite DB inside that directory while keeping
    the exact same public API (`create`, `get`, `add_message`, `list`).
    """

    def __init__(self, root: Path | str | None = None, db: AuraDatabase | None = None):
        if db is not None:
            self.db = db
        elif root is not None and Path(root).resolve() != CONVERSATIONS_DIR.resolve():
            self.root = Path(root)
            self.root.mkdir(parents=True, exist_ok=True)
            self.db = AuraDatabase(self.root / "conversations.db")
        else:
            self.root = CONVERSATIONS_DIR
            self.db = get_db()

    def create(
        self,
        title: str = "New conversation",
        workspace_id: str | None = None,
        mode: str = "workspace",
    ) -> str:
        conversation_id = uuid4().hex[:16]
        now = utc_now()
        clean_title = (title or "New conversation").strip()[:120]
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO conversations (id, workspace_id, title, mode, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conversation_id, workspace_id, clean_title, mode, now, now),
            )
        return conversation_id

    def get(self, conversation_id: str) -> dict[str, Any]:
        safe_id = validate_identifier(conversation_id, "conversation_id")
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?",
                (safe_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Conversation not found: {conversation_id}")
            msg_rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC, rowid ASC",
                (safe_id,),
            ).fetchall()

        messages = [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "sources": self.db.json_loads(m["sources_json"], []),
                "trace": self.db.json_loads(m["trace_json"], []),
                "intent": m["intent"],
                "grounding_score": m["grounding_score"],
                "provider": m["provider"],
                "latency_ms": m["latency_ms"],
                "feedback": m["feedback"],
                "created_at": m["created_at"],
            }
            for m in msg_rows
        ]
        return {
            "id": row["id"],
            "workspace_id": row["workspace_id"],
            "title": row["title"],
            "mode": row["mode"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "messages": messages,
        }

    def add_message(self, conversation_id: str, message: ChatMessage) -> dict[str, Any]:
        safe_id = validate_identifier(conversation_id, "conversation_id")
        now = utc_now()
        sources_data = [
            s.to_dict() if hasattr(s, "to_dict") else (s.__dict__ if hasattr(s, "__dict__") else s)
            for s in message.sources
        ]
        msg_id = message.id or uuid4().hex[:12]

        with self.db.connection() as conn:
            exists = conn.execute(
                "SELECT id, title FROM conversations WHERE id = ?",
                (safe_id,),
            ).fetchone()
            if not exists:
                raise KeyError(f"Conversation not found: {conversation_id}")

            conn.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, sources_json, trace_json,
                    intent, grounding_score, provider, latency_ms, feedback, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    safe_id,
                    message.role,
                    message.content,
                    json.dumps(sources_data, ensure_ascii=False),
                    json.dumps(message.trace, ensure_ascii=False),
                    message.intent,
                    message.grounding_score,
                    message.provider,
                    message.latency_ms,
                    message.feedback,
                    message.created_at or now,
                ),
            )

            # Auto-title new conversations from first user message
            new_title = exists["title"]
            if message.role == "user" and new_title in ("New conversation", "Untitled"):
                raw = " ".join(message.content.split())
                new_title = (raw[:56] + "…") if len(raw) > 56 else raw

            conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (new_title, now, safe_id),
            )

        return {
            "id": msg_id,
            "role": message.role,
            "content": message.content,
            "sources": sources_data,
            "trace": message.trace,
            "intent": message.intent,
            "grounding_score": message.grounding_score,
            "provider": message.provider,
            "latency_ms": message.latency_ms,
            "feedback": message.feedback,
            "created_at": message.created_at or now,
        }

    def list(self, workspace_id: str | None = None, search: str | None = None) -> list[dict[str, Any]]:
        params: list[Any] = []
        clauses: list[str] = []
        if workspace_id:
            clauses.append("c.workspace_id = ?")
            params.append(workspace_id)
        if search and search.strip():
            clauses.append("c.title LIKE ?")
            params.append(f"%{search.strip()}%")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT c.*, COUNT(m.id) AS message_count
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                {where}
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                """,
                params,
            ).fetchall()

        return [
            {
                "id": r["id"],
                "workspace_id": r["workspace_id"],
                "title": r["title"],
                "mode": r["mode"],
                "message_count": r["message_count"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]

    def rename(self, conversation_id: str, title: str) -> dict[str, Any]:
        safe_id = validate_identifier(conversation_id, "conversation_id")
        clean_title = (title or "").strip()[:120]
        if not clean_title:
            raise ValueError("Title cannot be empty.")
        with self.db.connection() as conn:
            cur = conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (clean_title, utc_now(), safe_id),
            )
            if cur.rowcount == 0:
                raise KeyError(f"Conversation not found: {conversation_id}")
        return self.get(safe_id)

    def delete(self, conversation_id: str) -> bool:
        safe_id = validate_identifier(conversation_id, "conversation_id")
        with self.db.connection() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (safe_id,))
        return cur.rowcount > 0

    def set_feedback(self, message_id: str, feedback: int) -> bool:
        val = 1 if feedback > 0 else (-1 if feedback < 0 else 0)
        with self.db.connection() as conn:
            cur = conn.execute(
                "UPDATE messages SET feedback = ? WHERE id = ?",
                (val, message_id),
            )
        return cur.rowcount > 0
