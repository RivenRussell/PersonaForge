import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def create_test_app(seed_persona: bool = True):
    app, _ = create_test_app_with_connection(seed_persona=seed_persona)
    return app


def create_test_app_with_connection(seed_persona: bool = True):
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    if seed_persona:
        connection.execute(
            "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
        )
        connection.commit()
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    return app, connection


def test_style_rebuild_and_profile_endpoints_return_profile() -> None:
    client = TestClient(create_test_app())

    rebuild_response = client.post("/api/style/rebuild")
    assert rebuild_response.status_code == 200

    profile_response = client.get("/api/style/profile")
    assert profile_response.status_code == 200


def test_style_profile_response_includes_examples_and_insufficient_count() -> None:
    app, connection = create_test_app_with_connection()
    connection.execute(
        "insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at) values('j1', 'p1', 'wx-cli', 'completed', 'alice', 2, 'now')"
    )
    for index, content in enumerate(["Sure!", "Not now."], start=1):
        connection.execute(
            "insert into message(id, import_job_id, persona_id, source, conversation_id, message_id, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json) values(?, 'j1', 'p1', 'wx-cli', 'c1', ?, 'alice', 'Alice', 1, 'private', ?, 'text', '{}')",
            (f"m{index}", f"m{index}", content),
        )
    connection.commit()
    client = TestClient(app)

    response = client.post("/api/style/rebuild")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "insufficient_data"
    assert body["message_count"] == 2
    assert body["examples"] == []


def test_style_rebuild_requires_persona() -> None:
    client = TestClient(create_test_app(seed_persona=False))

    response = client.post("/api/style/rebuild")

    assert response.status_code == 409
