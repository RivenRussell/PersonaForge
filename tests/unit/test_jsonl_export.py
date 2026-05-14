import json

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.jsonl import export_messages_jsonl
from personaforge.services.normalization import normalize_messages


def test_jsonl_export_contains_required_standard_fields() -> None:
    records = parse_wx_cli_json(
        {
            "conversation_id": "chat-1",
            "messages": [
                {
                    "message_id": "1",
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "hello",
                    "message_type": "text",
                }
            ],
        }
    )
    messages = normalize_messages(records, target_sender_id="alice")

    line = export_messages_jsonl(messages).strip()
    exported = json.loads(line)

    assert set(exported) == {
        "source",
        "conversation_id",
        "message_id",
        "timestamp",
        "sender_id",
        "sender_name",
        "is_target",
        "chat_type",
        "content",
        "message_type",
        "raw",
    }


def test_jsonl_export_serializes_datetime_as_iso_string() -> None:
    records = parse_wx_cli_json(
        [
            {
                "timestamp": "2026-05-13T10:00:00+08:00",
                "sender_id": "alice",
                "content": "hello",
                "message_type": "text",
            }
        ]
    )
    messages = normalize_messages(records, target_sender_id="alice")

    exported = json.loads(export_messages_jsonl(messages).strip())

    assert exported["timestamp"] == "2026-05-13T02:00:00Z"
