import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.style import rebuild_style_profile


def create_connection_with_messages() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        "insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at) values('j1', 'p1', 'wx-cli', 'completed', 'alice', 4, 'now')"
    )
    rows = [
        ("m1", "alice", "Alice", 1, "Sure!"),
        ("m2", "alice", "Alice", 1, "I am not sure about that."),
        ("m3", "bob", "Bob", 0, "Sure!"),
        ("m4", "alice", "Alice", 1, "Wait, I will check."),
    ]
    for message_id, sender_id, sender_name, is_target, content in rows:
        connection.execute(
            "insert into message(id, import_job_id, persona_id, source, conversation_id, message_id, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json) values(?, 'j1', 'p1', 'wx-cli', 'c1', ?, ?, ?, ?, 'private', ?, 'text', '{}')",
            (message_id, message_id, sender_id, sender_name, is_target, content),
        )
    return connection


def test_style_profile_uses_only_target_text_messages() -> None:
    connection = create_connection_with_messages()

    result = rebuild_style_profile(connection, persona_id="p1", min_messages=3)

    assert result.status == "ready"
    assert result.message_count == 3
    assert connection.execute("select count(*) from style_example").fetchone()[0] == 3


def test_style_profile_reports_insufficient_data() -> None:
    connection = create_connection_with_messages()

    result = rebuild_style_profile(connection, persona_id="p1", min_messages=5)

    assert result.status == "insufficient_data"
    assert connection.execute("select count(*) from style_example").fetchone()[0] == 0


def test_style_profile_extracts_chinese_chat_style_signals() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', '小林', 'lin', 'now', 'now')"
    )
    connection.execute(
        "insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at) values('j1', 'p1', 'wx-cli', 'completed', 'lin', 6, 'now')"
    )
    rows = [
        ("m1", "lin", "这个可以呀"),
        ("m2", "lin", "我先看看哈"),
        ("m3", "lin", "不太行，今天没空。"),
        ("m4", "lin", "哈哈哈哈"),
        ("m5", "lin", "[引用] 之前那个\n可以"),
        ("m6", "lin", "收到～"),
    ]
    for message_id, sender_id, content in rows:
        connection.execute(
            "insert into message(id, import_job_id, persona_id, source, conversation_id, message_id, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json) values(?, 'j1', 'p1', 'wx-cli', 'c1', ?, ?, '小林', 1, 'private', ?, 'text', '{}')",
            (message_id, message_id, sender_id, content),
        )

    result = rebuild_style_profile(connection, persona_id="p1", min_messages=3)

    assert result.status == "ready"
    assert result.punctuation["。"] == 1
    assert result.punctuation["～"] == 1
    assert "哈" in result.common_endings
    assert "不太行，今天没空。" in result.refusal_examples
    assert "哈哈哈哈" in result.common_expressions
    stored_examples = [
        row["content"]
        for row in connection.execute("select content from style_example order by rowid").fetchall()
    ]
    assert not any("[引用]" in example for example in stored_examples)
    assert "可以" in stored_examples
