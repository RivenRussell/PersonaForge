from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ChatType = Literal["private", "group", "unknown"]
MessageType = Literal["text", "image", "voice", "file", "system", "unknown"]


class StandardMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    conversation_id: str
    message_id: str
    timestamp: datetime | None
    sender_id: str
    sender_name: str
    is_target: bool
    chat_type: ChatType
    content: str
    message_type: MessageType
    raw: dict[str, Any] = Field(default_factory=dict)
