from datetime import UTC, datetime

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.normalization import normalize_messages


def test_target_sender_selection_marks_only_target_messages() -> None:
    records = parse_wx_cli_json(
        {
            "conversation_id": "chat-1",
            "chat_type": "private",
            "messages": [
                {
                    "message_id": "1",
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "A",
                    "message_type": "text",
                },
                {
                    "message_id": "2",
                    "sender_id": "bob",
                    "sender_name": "Bob",
                    "content": "B",
                    "message_type": "text",
                },
            ],
        }
    )

    messages = normalize_messages(records, target_sender_id="bob")

    assert [message.is_target for message in messages] == [False, True]


def test_missing_message_id_uses_stable_hash() -> None:
    records = parse_wx_cli_json(
        {
            "conversation_id": "chat-1",
            "messages": [
                {
                    "timestamp": 1778624523,
                    "sender_id": "alice",
                    "content": "same",
                    "message_type": "text",
                },
                {
                    "timestamp": 1778624523,
                    "sender_id": "alice",
                    "content": "same",
                    "message_type": "text",
                },
            ],
        }
    )

    first = normalize_messages(records, target_sender_id="alice")[0]
    second = normalize_messages(records, target_sender_id="alice")[0]

    assert first.message_id == second.message_id


def test_timestamp_seconds_milliseconds_and_iso_strings_normalize() -> None:
    records = parse_wx_cli_json(
        [
            {"timestamp": 1778624523, "sender_id": "a", "content": "one", "message_type": "text"},
            {
                "timestamp": 1778624523000,
                "sender_id": "a",
                "content": "two",
                "message_type": "text",
            },
            {
                "timestamp": "2026-05-13T10:00:00+08:00",
                "sender_id": "a",
                "content": "three",
                "message_type": "text",
            },
        ]
    )

    messages = normalize_messages(records, target_sender_id="a")

    assert all(message.timestamp is None or message.timestamp.tzinfo is not None for message in messages)
    assert messages[0].timestamp == datetime.fromtimestamp(1778624523, tz=UTC)
    assert messages[1].timestamp == datetime.fromtimestamp(1778624523, tz=UTC)


def test_non_text_messages_are_preserved_but_marked_non_text() -> None:
    records = parse_wx_cli_json(
        [
            {"message_id": "1", "sender_id": "a", "content": "[image]", "message_type": "image"},
            {"message_id": "2", "sender_id": "a", "content": "hello", "message_type": "text"},
        ]
    )

    messages = normalize_messages(records, target_sender_id="a")

    assert [message.message_type for message in messages] == ["image", "text"]
    assert messages[0].content == "[image]"


def test_unknown_types_and_missing_sender_name_fallback() -> None:
    records = parse_wx_cli_json(
        {
            "chat_type": "channel",
            "messages": [
                {
                    "message_id": "1",
                    "sender_id": "alice",
                    "content": "hello",
                    "message_type": "sticker",
                }
            ],
        }
    )

    [message] = normalize_messages(records, target_sender_id="alice")

    assert message.chat_type == "unknown"
    assert message.message_type == "unknown"
    assert message.sender_name == "alice"
