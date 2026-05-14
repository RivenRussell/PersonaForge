from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WxCliRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    conversation_id: str | None = None
    chat_type: str = "unknown"
    message_id: str | None = None
    timestamp: int | float | str | None = None
    sender_id: str
    sender_name: str | None = None
    content: str
    message_type: str
    raw: dict[str, Any] = Field(default_factory=dict)


class SenderStat(BaseModel):
    sender_id: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    message_count: int = 0


class ImportPreview(BaseModel):
    total_messages: int
    sender_stats: dict[str, SenderStat]
    message_type_stats: dict[str, int]
