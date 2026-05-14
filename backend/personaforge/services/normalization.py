from datetime import UTC, datetime
from hashlib import sha256

from personaforge.schemas.imports import WxCliRecord
from personaforge.schemas.messages import ChatType, MessageType, StandardMessage


_CHAT_TYPES = {"private", "group", "unknown"}
_MESSAGE_TYPES = {"text", "image", "voice", "file", "system", "unknown"}


def normalize_messages(records: list[WxCliRecord], target_sender_id: str) -> list[StandardMessage]:
    messages: list[StandardMessage] = []
    seen: set[tuple[str, str, str]] = set()

    for record in records:
        conversation_id = record.conversation_id or "default"
        timestamp = _normalize_timestamp(record.timestamp)
        chat_type = _known_chat_type(record.chat_type)
        message_type = _known_message_type(record.message_type)
        message_id = record.message_id or _stable_message_id(
            source="wx-cli",
            conversation_id=conversation_id,
            timestamp=timestamp,
            sender_id=record.sender_id,
            content=record.content,
            message_type=message_type,
        )
        identity = ("wx-cli", conversation_id, message_id)
        if identity in seen:
            continue
        seen.add(identity)

        messages.append(
            StandardMessage(
                source="wx-cli",
                conversation_id=conversation_id,
                message_id=message_id,
                timestamp=timestamp,
                sender_id=record.sender_id,
                sender_name=record.sender_name or record.sender_id,
                is_target=record.sender_id == target_sender_id,
                chat_type=chat_type,
                content=record.content,
                message_type=message_type,
                raw=record.raw,
            )
        )

    return messages


def _normalize_timestamp(value: int | float | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, int | float):
        seconds = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(seconds, tz=UTC)
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _known_chat_type(value: str) -> ChatType:
    if value in _CHAT_TYPES:
        return value  # type: ignore[return-value]
    return "unknown"


def _known_message_type(value: str) -> MessageType:
    if value in _MESSAGE_TYPES:
        return value  # type: ignore[return-value]
    return "unknown"


def _stable_message_id(
    *,
    source: str,
    conversation_id: str,
    timestamp: datetime | None,
    sender_id: str,
    content: str,
    message_type: str,
) -> str:
    timestamp_value = timestamp.isoformat() if timestamp is not None else ""
    seed = "\n".join([source, conversation_id, timestamp_value, sender_id, content, message_type])
    return sha256(seed.encode("utf-8")).hexdigest()[:32]
