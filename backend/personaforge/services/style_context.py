from dataclasses import dataclass
from datetime import UTC, datetime
import json
import sqlite3
from uuid import uuid4


_PUNCTUATION_MARKS = ("\u3002", "\uff0c", "\uff1f", "\uff01", "\uff1b", "~", "\u2026", ".", ",", "?", "!")


@dataclass(frozen=True)
class ContextualStyleBuildResult:
    created_count: int


def build_contextual_style_examples(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
) -> ContextualStyleBuildResult:
    messages = connection.execute(
        """
        select id, conversation_id, message_id, is_target, content, message_type
        from message
        where persona_id = ? and message_type = 'text'
        order by conversation_id, timestamp, rowid
        """,
        (persona_id,),
    ).fetchall()
    connection.execute("delete from style_example where persona_id = ?", (persona_id,))

    now = datetime.now(tz=UTC).isoformat()
    created_count = 0
    for index, message in enumerate(messages):
        if int(message["is_target"]) != 1:
            continue
        previous_message = _neighbor_message(messages, index, -1)
        next_message = _neighbor_message(messages, index, 1)
        response_content = str(message["content"])
        metadata = {
            "previous_message": None if previous_message is None else str(previous_message["content"]),
            "target_reply": response_content,
            "next_message": None if next_message is None else str(next_message["content"]),
            "source_message_ids": [
                str(row["id"])
                for row in (previous_message, message, next_message)
                if row is not None
            ],
            "scenario": _scenario_label(
                previous_content=None if previous_message is None else str(previous_message["content"]),
                response_content=response_content,
                next_content=None if next_message is None else str(next_message["content"]),
            ),
            "reply_length": len(response_content),
            "punctuation": _punctuation_counts(response_content),
            "sentence_shape": _sentence_shape(response_content),
        }
        connection.execute(
            """
            insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
            values(?, ?, ?, ?, ?, ?)
            """,
            (
                f"style_example_{uuid4().hex}",
                persona_id,
                message["message_id"],
                response_content,
                json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
                now,
            ),
        )
        created_count += 1
    connection.commit()
    return ContextualStyleBuildResult(created_count=created_count)


def _neighbor_message(messages: list[sqlite3.Row], index: int, direction: int) -> sqlite3.Row | None:
    neighbor_index = index + direction
    if neighbor_index < 0 or neighbor_index >= len(messages):
        return None
    neighbor = messages[neighbor_index]
    if neighbor["conversation_id"] != messages[index]["conversation_id"]:
        return None
    return neighbor


def _punctuation_counts(content: str) -> dict[str, int]:
    return {mark: count for mark in _PUNCTUATION_MARKS if (count := content.count(mark))}


def _sentence_shape(content: str) -> dict[str, object]:
    stripped = content.strip()
    return {
        "starts_with_interjection": stripped.startswith(("\u55ef", "\u5443", "\u8bf6", "\u6b38", "\u554a", "\u54e6", "\u54c8\u54c8")),
        "ends_with_question": stripped.endswith(("?", "\uff1f")),
        "has_emoji_like_text": any(token in stripped for token in ("[", "]", "\U0001f602", "\U0001f923", "\u2026")),
        "line_count": max(1, stripped.count("\n") + 1) if stripped else 0,
    }


def _scenario_label(
    *,
    previous_content: str | None,
    response_content: str,
    next_content: str | None,
) -> str:
    combined = " ".join(part for part in (previous_content, response_content, next_content) if part).lower()
    if any(token in combined for token in ("\u7d2f", "\u4f11\u606f", "\u8fd8\u597d\u5417", "\u96be\u8fc7", "\u62b1\u62b1", "\u8f9b\u82e6")):
        return "comfort"
    if any(token in combined for token in ("\u54c8\u54c8", "\u7b11\u6b7b", "\u73a9\u7b11", "hh", "lol")):
        return "banter"
    if any(token in combined for token in ("\u4e0d\u884c", "\u4e0d\u80fd", "\u4e0d\u8981", "\u6ca1\u7a7a", "\u62d2\u7edd")):
        return "refusal"
    if any(token in combined for token in ("\u56e0\u4e3a", "\u6240\u4ee5", "\u89e3\u91ca", "\u539f\u56e0", "\u600e\u4e48")):
        return "explanation"
    if combined.strip():
        return "casual"
    return "unknown"
