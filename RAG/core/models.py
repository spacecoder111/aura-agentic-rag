from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Workspace:
    id: str
    name: str
    description: str = ""
    created_at: str = field(default_factory=utc_now)
    documents: list[str] = field(default_factory=list)
    color: str = "#6EE7F9"

    @classmethod
    def create(cls, name: str, description: str = "", color: str = "#6EE7F9") -> "Workspace":
        return cls(
            id=uuid4().hex[:12],
            name=name.strip(),
            description=description.strip(),
            color=color,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DocumentRecord:
    id: str
    workspace_id: str
    filename: str
    file_type: str
    size_bytes: int
    status: Literal["queued", "processing", "ready", "error"] = "queued"
    chunks: int = 0
    pages: int | None = None
    ocr_used: bool = False
    word_count: int = 0
    sha256: str = ""
    error: str | None = None
    created_at: str = field(default_factory=utc_now)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Source:
    document_id: str
    filename: str
    page: int | None
    text: str
    score: float | None = None
    chunk_id: str | None = None
    dense_score: float | None = None
    lexical_score: float | None = None
    citation_id: str | None = None
    heading: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TraceStep:
    node: str
    label: str
    status: Literal["running", "completed", "skipped", "error"]
    duration_ms: float
    summary: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChatMessage:
    role: Literal["user", "assistant", "system"]
    content: str
    id: str = field(default_factory=lambda: uuid4().hex[:12])
    created_at: str = field(default_factory=utc_now)
    sources: list[Source] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    intent: str | None = None
    grounding_score: float | None = None
    provider: str | None = None
    latency_ms: float | None = None
    feedback: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "created_at": self.created_at,
            "sources": [s.to_dict() if hasattr(s, "to_dict") else s for s in self.sources],
            "trace": self.trace,
            "intent": self.intent,
            "grounding_score": self.grounding_score,
            "provider": self.provider,
            "latency_ms": self.latency_ms,
            "feedback": self.feedback,
        }
