from datetime import UTC, datetime

from personaforge.schemas.messages import StandardMessage


def test_standard_message_has_required_fields() -> None:
    message = StandardMessage(
        source="wx-cli",
        conversation_id="chat-1",
        message_id="msg-1",
        timestamp=datetime(2026, 5, 13, 1, 2, 3, tzinfo=UTC),
        sender_id="alice",
        sender_name="Alice",
        is_target=True,
        chat_type="private",
        content="hello",
        message_type="text",
        raw={"id": "msg-1"},
    )

    assert message.source == "wx-cli"
    assert message.is_target is True
    assert message.raw == {"id": "msg-1"}
