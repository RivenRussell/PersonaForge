import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def create_test_app():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    return app


def test_import_commit_requires_target_sender_id() -> None:
    client = TestClient(create_test_app())

    response = client.post(
        "/api/imports/commit",
        json={
            "target_sender_id": "",
            "persona_display_name": "Alice",
            "authorization_note": "authorized",
            "payload": {"messages": []},
        },
    )

    assert response.status_code == 400


def test_import_commit_returns_job_and_jsonl_export() -> None:
    client = TestClient(create_test_app())

    commit_response = client.post(
        "/api/imports/commit",
        json={
            "target_sender_id": "alice",
            "persona_display_name": "Alice",
            "authorization_note": "Alice granted permission on 2026-05-13.",
            "payload": {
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
        },
    )

    assert commit_response.status_code == 200
    import_job_id = commit_response.json()["import_job_id"]

    export_response = client.get(f"/api/imports/{import_job_id}/messages.jsonl")

    assert export_response.status_code == 200
    assert '"message_id":"1"' in export_response.text.replace(" ", "")


def test_import_commit_reports_duplicate_skips_for_existing_messages() -> None:
    client = TestClient(create_test_app())
    request_body = {
        "target_sender_id": "alice",
        "persona_display_name": "Alice",
        "authorization_note": "Alice granted permission on 2026-05-13.",
        "payload": {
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
    }

    first_response = client.post("/api/imports/commit", json=request_body)
    second_response = client.post("/api/imports/commit", json=request_body)

    assert first_response.status_code == 200
    assert first_response.json()["inserted_messages"] == 1
    assert second_response.status_code == 200
    assert second_response.json()["inserted_messages"] == 0
    assert second_response.json()["skipped_duplicates"] == 1
