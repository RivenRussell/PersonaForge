from typing import Literal

from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    title: str = "Chat"
    persona_id: str
    knowledge_scope: Literal["personal", "personal_shared"] = "personal"


class ChatSessionResponse(BaseModel):
    session_id: str
    knowledge_scope: Literal["personal", "personal_shared"]


class ChatMessageCreate(BaseModel):
    content: str
    knowledge_scope: Literal["personal", "personal_shared"] | None = None
    context_mode: Literal["privacy", "enhanced"] = "privacy"
    retrieval_limit: int | None = Field(default=None, ge=1, le=100)
    history_limit: int | None = Field(default=None, ge=0, le=60)


class ChatAnswer(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)
    model_metadata: dict = Field(default_factory=dict)
