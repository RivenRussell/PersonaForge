import sqlite3

import pytest

from personaforge.db.schema import initialize_schema
from personaforge.services.import_commit import ImportCommitRequest, commit_import


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    return connection


class FailingMessageInsertConnection(sqlite3.Connection):
    def execute(self, sql: str, parameters=(), /):  # type: ignore[override]
        if "insert or ignore into message" in sql.lower():
            raise sqlite3.OperationalError("forced message insert failure")
        return super().execute(sql, parameters)


def create_failing_message_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:", factory=FailingMessageInsertConnection)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    return connection


def test_commit_import_requires_target_sender() -> None:
    connection = create_connection()

    with pytest.raises(ValueError, match="target_sender_id"):
        commit_import(
            connection,
            ImportCommitRequest(
                payload={"messages": []},
                target_sender_id="",
                persona_display_name="Alice",
                authorization_note="authorized",
            ),
        )


def test_commit_import_persists_persona_authorization_job_and_messages() -> None:
    connection = create_connection()

    result = commit_import(
        connection,
        ImportCommitRequest(
            payload={
                "conversation_id": "chat-1",
                "messages": [
                    {
                        "message_id": "1",
                        "sender_id": "alice",
                        "sender_name": "Alice",
                        "content": "hello",
                        "message_type": "text",
                    },
                    {
                        "message_id": "2",
                        "sender_id": "bob",
                        "sender_name": "Bob",
                        "content": "hi",
                        "message_type": "text",
                    },
                ],
            },
            target_sender_id="alice",
            persona_display_name="Alice",
            authorization_note="Alice granted permission on 2026-05-13.",
        ),
    )

    assert result.inserted_messages == 2
    assert connection.execute("select count(*) from persona").fetchone()[0] == 1
    assert connection.execute("select count(*) from authorization").fetchone()[0] == 1
    assert connection.execute("select count(*) from import_job").fetchone()[0] == 1
    assert connection.execute("select count(*) from message where is_target = 1").fetchone()[0] == 1


def test_commit_import_is_idempotent_for_duplicate_messages() -> None:
    connection = create_connection()
    request = ImportCommitRequest(
        payload={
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
        },
        target_sender_id="alice",
        persona_display_name="Alice",
        authorization_note="authorized",
    )

    first = commit_import(connection, request)
    second = commit_import(connection, request)

    assert first.inserted_messages == 1
    assert second.inserted_messages == 0
    assert connection.execute("select count(*) from message").fetchone()[0] == 1


def test_commit_actual_wx_cli_export_shape_is_idempotent_at_10k_scale() -> None:
    connection = create_connection()
    payload = {
        "username": "xc",
        "chat_type": "private",
        "messages": [
            {
                "local_id": str(index),
                "sender": "xc",
                "type": "text",
                "time": "2026-05-13 20:51:40",
                "timestamp": 1778676700000 + index,
                "content": f"redacted sample {index}",
            }
            for index in range(10_000)
        ],
    }
    request = ImportCommitRequest(
        payload=payload,
        target_sender_id="xc",
        persona_display_name="Liu",
        authorization_note="authorized release test sample",
    )

    first = commit_import(connection, request)
    second = commit_import(connection, request)

    assert first.inserted_messages == 10_000
    assert second.inserted_messages == 0
    assert second.skipped_duplicates == 10_000
    assert connection.execute("select count(*) from message").fetchone()[0] == 10_000
    assert connection.execute("select count(*) from message where is_target = 1").fetchone()[0] == 10_000


def test_failed_commit_records_retryable_failed_job_without_messages() -> None:
    connection = create_connection()

    with pytest.raises(ValueError):
        commit_import(
            connection,
            ImportCommitRequest(
                payload={
                    "messages": [{"message_id": "1", "sender_id": "alice", "content": "hello"}]
                },
                target_sender_id="alice",
                persona_display_name="Alice",
                authorization_note="authorized",
            ),
        )

    row = connection.execute("select status from import_job order by created_at desc limit 1").fetchone()
    assert row["status"] == "failed"
    assert connection.execute("select count(*) from message").fetchone()[0] == 0


def test_message_write_failure_preserves_failed_job_without_messages() -> None:
    connection = create_failing_message_connection()

    with pytest.raises(sqlite3.Error):
        commit_import(
            connection,
            ImportCommitRequest(
                payload={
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
                },
                target_sender_id="alice",
                persona_display_name="Alice",
                authorization_note="authorized",
            ),
        )

    row = connection.execute("select status from import_job order by created_at desc limit 1").fetchone()
    assert row["status"] == "failed"
    assert connection.execute("select count(*) from message").fetchone()[0] == 0
