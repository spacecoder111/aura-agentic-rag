from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.config import WORKSPACES_DIR
from core.database import AuraDatabase, get_db
from core.models import utc_now
from core.security import ensure_within_directory, sanitize_slug, validate_identifier

_PALETTE = ("#6EE7F9", "#A78BFA", "#F5C97B", "#4ADE80", "#FB7185", "#60A5FA")


@dataclass
class Workspace:
    """Isolated AURA workspace with path-safe storage and dict-style compat."""

    id: str
    name: str
    path: str
    documents_path: str
    vector_db_path: str
    description: str = ""
    color: str = "#6EE7F9"
    created_at: str = ""

    def __getitem__(self, key: str) -> Any:
        mapping = {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "documents_path": self.documents_path,
            "vector_db_path": self.vector_db_path,
            "vector_path": self.vector_db_path,
            "description": self.description,
            "color": self.color,
            "created_at": self.created_at,
        }
        if key not in mapping:
            raise KeyError(key)
        return mapping[key]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "documents_path": self.documents_path,
            "vector_db_path": self.vector_db_path,
            "description": self.description,
            "color": self.color,
            "created_at": self.created_at,
        }


class WorkspaceManager:
    """Hardened, SQLite-indexed WorkspaceManager with strict traversal guards."""

    def __init__(self, base_dir: Path | str | None = None, db: AuraDatabase | None = None):
        self.base_dir = Path(base_dir or WORKSPACES_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        # Use isolated DB when custom base_dir is supplied (e.g. pytest tmp_path)
        if db is not None:
            self.db = db
        elif base_dir is not None and Path(base_dir).resolve() != WORKSPACES_DIR.resolve():
            self.db = AuraDatabase(self.base_dir / ".aura_workspaces.db")
        else:
            self.db = get_db()

    def create(self, name: str, description: str = "", color: str | None = None, owner_id: str = "guest") -> Workspace:
        return self.create_workspace(name, description=description, color=color, owner_id=owner_id)

    def create_workspace(
        self,
        name: str,
        description: str = "",
        color: str | None = None,
        owner_id: str = "guest",
    ) -> Workspace:
        if not name or not name.strip():
            raise ValueError("Workspace name cannot be empty.")

        clean_name = name.strip()[:80]
        workspace_id = uuid.uuid4().hex[:12]
        slug = sanitize_slug(clean_name, "workspace")
        chosen_color = color or _PALETTE[hash(workspace_id) % len(_PALETTE)]

        workspace_dir = ensure_within_directory(
            self.base_dir / f"{slug}_{workspace_id}",
            self.base_dir,
        )
        documents_dir = workspace_dir / "documents"
        vector_dir = workspace_dir / "vector_db"
        documents_dir.mkdir(parents=True, exist_ok=True)
        vector_dir.mkdir(parents=True, exist_ok=True)

        now = utc_now()
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO workspaces (id, name, description, color, owner_id, path, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (workspace_id, clean_name, description.strip()[:400], chosen_color, owner_id, str(workspace_dir), now, now),
            )

        return Workspace(
            id=workspace_id,
            name=clean_name,
            description=description.strip()[:400],
            color=chosen_color,
            path=str(workspace_dir),
            documents_path=str(documents_dir),
            vector_db_path=str(vector_dir),
            created_at=now,
        )

    def get(self, workspace_id: str) -> Workspace | None:
        return self.get_workspace(workspace_id)

    def get_workspace(self, workspace_id: str) -> Workspace | None:
        if not workspace_id:
            return None
        try:
            safe_id = validate_identifier(workspace_id, "workspace_id")
        except ValueError:
            return None

        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM workspaces WHERE id = ?",
                (safe_id,),
            ).fetchone()

        if row:
            ws_dir = Path(row["path"])
            return Workspace(
                id=row["id"],
                name=row["name"],
                description=row["description"] or "",
                color=row["color"] or "#6EE7F9",
                path=str(ws_dir),
                documents_path=str(ws_dir / "documents"),
                vector_db_path=str(ws_dir / "vector_db"),
                created_at=row["created_at"],
            )

        # Fallback: exact suffix match on legacy directory names (no substring spoofing!)
        suffix = f"_{safe_id}"
        for directory in self.base_dir.iterdir():
            if not directory.is_dir():
                continue
            if directory.name.endswith(suffix):
                ws_name = directory.name[: -len(suffix)].replace("_", " ").strip() or directory.name
                return Workspace(
                    id=safe_id,
                    name=ws_name,
                    path=str(directory),
                    documents_path=str(directory / "documents"),
                    vector_db_path=str(directory / "vector_db"),
                )
        return None

    def get_by_path(self, workspace_path: str) -> Workspace | None:
        resolved = str(Path(workspace_path).resolve())
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM workspaces WHERE path = ?",
                (resolved,),
            ).fetchone()
        if row:
            return self.get(row["id"])
        # Match by directory suffix
        dir_name = Path(workspace_path).name
        if "_" in dir_name:
            candidate_id = dir_name.rsplit("_", 1)[-1]
            return self.get(candidate_id)
        return None

    def vector_path(self, workspace_id: str) -> Path:
        workspace = self.get(workspace_id)
        if workspace is None:
            raise ValueError(f"Workspace not found: {workspace_id}")
        path = Path(workspace.vector_db_path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def documents_path(self, workspace_id: str) -> Path:
        workspace = self.get(workspace_id)
        if workspace is None:
            raise ValueError(f"Workspace not found: {workspace_id}")
        path = Path(workspace.documents_path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def list_workspaces(self, owner_id: str | None = None) -> list[Workspace]:
        with self.db.connection() as conn:
            if owner_id is not None:
                rows = conn.execute(
                    "SELECT * FROM workspaces WHERE owner_id = ? ORDER BY updated_at DESC, created_at DESC",
                    (owner_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM workspaces ORDER BY updated_at DESC, created_at DESC"
                ).fetchall()

        results: list[Workspace] = []
        seen: set[str] = set()
        for row in rows:
            ws_dir = Path(row["path"])
            results.append(
                Workspace(
                    id=row["id"],
                    name=row["name"],
                    description=row["description"] or "",
                    color=row["color"] or "#6EE7F9",
                    path=str(ws_dir),
                    documents_path=str(ws_dir / "documents"),
                    vector_db_path=str(ws_dir / "vector_db"),
                    created_at=row["created_at"],
                )
            )
            seen.add(row["id"])
        return results

    def update_workspace(
        self,
        workspace_id: str,
        name: str | None = None,
        description: str | None = None,
        color: str | None = None,
    ) -> Workspace:
        ws = self.get(workspace_id)
        if not ws:
            raise KeyError(f"Workspace not found: {workspace_id}")
        new_name = (name.strip()[:80] if name and name.strip() else ws.name)
        new_desc = (description.strip()[:400] if description is not None else ws.description)
        new_color = color or ws.color
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE workspaces SET name=?, description=?, color=?, updated_at=? WHERE id=?",
                (new_name, new_desc, new_color, utc_now(), ws.id),
            )
        return self.get(ws.id)  # type: ignore[return-value]

    def delete_by_id(self, workspace_id: str) -> bool:
        ws = self.get(workspace_id)
        if not ws:
            return False
        with self.db.connection() as conn:
            conn.execute("DELETE FROM chunks_fts WHERE workspace_id = ?", (ws.id,))
            conn.execute("DELETE FROM workspaces WHERE id = ?", (ws.id,))
        self.delete_workspace(ws.path)
        return True

    def delete_workspace(self, workspace_path: str) -> bool:
        path = ensure_within_directory(Path(workspace_path), self.base_dir)
        if not path.exists():
            return False
        shutil.rmtree(path)
        return True
