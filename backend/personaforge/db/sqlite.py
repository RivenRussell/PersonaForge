import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any

from fastapi import Request

from personaforge.core.config import Settings
from personaforge.db.schema import configure_file_connection, initialize_schema


class LockedConnection:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._lock = RLock()

    def execute(self, *args: Any, **kwargs: Any) -> sqlite3.Cursor:
        with self._lock:
            return self._connection.execute(*args, **kwargs)

    def executescript(self, *args: Any, **kwargs: Any) -> sqlite3.Cursor:
        with self._lock:
            return self._connection.executescript(*args, **kwargs)

    def commit(self) -> None:
        with self._lock:
            self._connection.commit()

    def rollback(self) -> None:
        with self._lock:
            self._connection.rollback()

    def __enter__(self) -> sqlite3.Connection:
        self._lock.acquire()
        return self._connection.__enter__()

    def __exit__(self, *args: Any) -> bool | None:
        try:
            return self._connection.__exit__(*args)
        finally:
            self._lock.release()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)


def open_connection(path: Path) -> LockedConnection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    configure_file_connection(connection)
    initialize_schema(connection)
    return LockedConnection(connection)


def get_connection(request: Request) -> sqlite3.Connection:
    connection = getattr(request.app.state, "connection", None)
    if connection is not None:
        return connection

    settings = Settings()
    connection = open_connection(Path(settings.database_path))
    request.app.state.connection = connection
    return connection
