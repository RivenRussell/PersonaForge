import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def test_delete_persona_endpoint_is_idempotent() -> None:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.commit()

    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    client = TestClient(app)

    first = client.delete("/api/persona")
    second = client.delete("/api/persona")

    assert first.status_code in {200, 204}
    assert second.status_code in {200, 204}
