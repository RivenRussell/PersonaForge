import sqlite3

from personaforge.db.schema import initialize_schema


def test_initialize_schema_creates_core_tables() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    table_names = {
        row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")
    }
    assert {"persona", "authorization", "import_job", "message", "model_provider"} <= table_names


def test_initialize_schema_enforces_message_identity_unique_index() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)
    connection.execute(
        """
        insert into message(
            id, source, conversation_id, message_id, sender_id, sender_name,
            is_target, chat_type, content, message_type, raw_json
        )
        values('m1', 'wx-cli', 'c1', 'raw-1', 'alice', 'Alice', 1, 'private', 'hello', 'text', '{}')
        """
    )

    try:
        connection.execute(
            """
            insert into message(
                id, source, conversation_id, message_id, sender_id, sender_name,
                is_target, chat_type, content, message_type, raw_json
            )
            values('m2', 'wx-cli', 'c1', 'raw-1', 'alice', 'Alice', 1, 'private', 'hello again', 'text', '{}')
            """
        )
    except sqlite3.IntegrityError:
        duplicate_rejected = True
    else:
        duplicate_rejected = False

    assert duplicate_rejected is True
