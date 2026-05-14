import sqlite3
from pathlib import Path

from fastapi import Request

from personaforge.core.config import Settings
from personaforge.db.schema import configure_file_connection, initialize_schema


def open_connection(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    configure_file_connection(connection)
    initialize_schema(connection)
    return connection


def get_connection(request: Request) -> sqlite3.Connection:
    connection = getattr(request.app.state, "connection", None)
    if connection is not None:
        return connection

    settings = Settings()
    connection = open_connection(Path(settings.database_path))
    request.app.state.connection = connection
    return connection
