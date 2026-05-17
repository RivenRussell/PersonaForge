from personaforge.importers.wx_cli import parse_wx_cli_json


def test_parse_wx_cli_json_accepts_common_records_wrapper_and_field_aliases() -> None:
    records = parse_wx_cli_json(
        {
            "records": [
                {
                    "msg_id": "1001",
                    "talker": "alice",
                    "text": "hello",
                    "msg_type": "text",
                    "create_time": "2026-05-13T10:00:00+08:00",
                }
            ],
            "conversation_id": "chat-1",
            "chat_type": "private",
        }
    )

    assert len(records) == 1
    record = records[0]
    assert record.conversation_id == "chat-1"
    assert record.message_id == "1001"
    assert record.sender_id == "alice"
    assert record.content == "hello"
    assert record.message_type == "text"
    assert record.chat_type == "private"
