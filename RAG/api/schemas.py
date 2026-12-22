from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=400)
    color: str | None = Field(default=None, max_length=20)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=400)
    color: str | None = Field(default=None, max_length=20)


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", max_length=120)
    workspace_id: str | None = None
    mode: Literal["workspace", "general"] = "workspace"


class ConversationRename(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    workspace_id: str | None = None
    conversation_id: str | None = None
    mode: Literal["workspace", "general"] = "workspace"
    top_k: int = Field(default=6, ge=1, le=20)
    alpha: float = Field(default=0.62, ge=0.0, le=1.0)


class FeedbackRequest(BaseModel):
    feedback: int = Field(..., ge=-1, le=1)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(default=8, ge=1, le=30)
    alpha: float = Field(default=0.62, ge=0.0, le=1.0)
    page_filter: int | None = None


class SettingsUpdate(BaseModel):
    provider: Literal["auto", "gemini", "openai", "local"] | None = None
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    openai_api_key: str | None = None
    openai_model: str | None = None
    openai_base_url: str | None = None


class EvalRunRequest(BaseModel):
    workspace_id: str
    custom_cases: list[dict[str, Any]] | None = None
