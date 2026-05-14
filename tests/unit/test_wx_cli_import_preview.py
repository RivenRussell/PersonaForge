import json
from pathlib import Path

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.import_preview import build_import_preview


FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_private_chat_preview_counts_senders_and_message_types() -> None:
    payload = json.loads((FIXTURES / "wx_cli_private_chat.json").read_text(encoding="utf-8"))

    records = parse_wx_cli_json(payload)
    preview = build_import_preview(records)

    assert preview.total_messages == 2
    assert preview.sender_stats["alice"].message_count == 1
    assert preview.sender_stats["bob"].message_count == 1
    assert preview.message_type_stats == {"text": 2}


def test_group_chat_preview_distinguishes_multiple_senders() -> None:
    payload = json.loads((FIXTURES / "wx_cli_group_chat.json").read_text(encoding="utf-8"))

    records = parse_wx_cli_json(payload)
    preview = build_import_preview(records)

    assert preview.total_messages == 2
    assert set(preview.sender_stats) == {"alice", "charlie"}
    assert preview.message_type_stats == {"text": 1, "image": 1}


def test_preview_preserves_first_display_name_and_collects_aliases() -> None:
    records = parse_wx_cli_json(
        {
            "messages": [
                {
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "one",
                    "message_type": "text",
                },
                {
                    "sender_id": "alice",
                    "sender_name": "Alicia",
                    "content": "two",
                    "message_type": "text",
                },
            ]
        }
    )

    preview = build_import_preview(records)

    assert preview.sender_stats["alice"].display_name == "Alice"
    assert preview.sender_stats["alice"].aliases == ["Alicia"]


def test_actual_wx_cli_export_shape_maps_sender_type_and_local_id() -> None:
    records = parse_wx_cli_json(
        {
            "username": "xc",
            "chat_type": "private",
            "chat": {"name": "Liu"},
            "messages": [
                {
                    "local_id": "1001",
                    "sender": "xc",
                    "type": "text",
                    "time": "2026-05-13 20:51:40",
                    "timestamp": 1778676700000,
                    "content": "redacted sample",
                }
            ],
        }
    )

    assert len(records) == 1
    assert records[0].conversation_id == "xc"
    assert records[0].message_id == "1001"
    assert records[0].sender_id == "xc"
    assert records[0].sender_name == "xc"
    assert records[0].message_type == "text"

    preview = build_import_preview(records)

    assert preview.total_messages == 1
    assert preview.sender_stats["xc"].message_count == 1
    assert preview.message_type_stats == {"text": 1}


def test_actual_wx_cli_export_shape_maps_empty_sender_to_chat_identity() -> None:
    records = parse_wx_cli_json(
        {
            "username": "wxid_target",
            "chat_type": "private",
            "chat": "Liu",
            "messages": [
                {
                    "local_id": "1001",
                    "sender": "",
                    "type": "文本",
                    "timestamp": 1778676700000,
                    "content": "redacted target sample",
                },
                {
                    "local_id": "1002",
                    "sender": "Russell",
                    "type": "图片",
                    "timestamp": 1778676700001,
                    "content": "[image]",
                },
            ],
        }
    )

    assert records[0].conversation_id == "wxid_target"
    assert records[0].sender_id == "wxid_target"
    assert records[0].sender_name == "Liu"
    assert records[0].message_type == "text"
    assert records[1].sender_id == "Russell"
    assert records[1].message_type == "image"
