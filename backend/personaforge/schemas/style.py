from typing import Literal

from pydantic import BaseModel, Field


class StyleExampleView(BaseModel):
    id: str
    content: str
    message_id: str | None = None


class StyleProfileResult(BaseModel):
    status: Literal["ready", "insufficient_data"]
    message_count: int
    average_length: float = 0.0
    short_reply_ratio: float = 0.0
    punctuation: dict[str, int] = Field(default_factory=dict)
    common_endings: list[str] = Field(default_factory=list)
    common_expressions: list[str] = Field(default_factory=list)
    top_repeated_phrases: list[str] = Field(default_factory=list)
    refusal_examples: list[str] = Field(default_factory=list)
    examples: list[StyleExampleView] = Field(default_factory=list)
