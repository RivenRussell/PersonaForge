import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_test_client


@pytest.fixture()
def client_with_db() -> Iterator[tuple[TestClient, sqlite3.Connection]]:
    client, connection = create_test_client()
    try:
        yield client, connection
    finally:
        connection.close()
