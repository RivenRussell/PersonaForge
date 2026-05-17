import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import LockedConnection, get_connection
from personaforge.main import create_app


def create_test_client() -> tuple[TestClient, sqlite3.Connection]:
    """Return a TestClient backed by an isolated in-memory database."""
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    app = create_app()
    locked_connection = LockedConnection(connection)
    app.dependency_overrides[get_connection] = lambda: locked_connection
    return TestClient(app), connection
