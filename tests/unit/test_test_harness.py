from tests.helpers import create_test_client


def test_test_harness_uses_in_memory_database() -> None:
    client, connection = create_test_client()

    assert client.get("/health").json() == {"status": "ok"}
    database_rows = connection.execute("pragma database_list").fetchall()
    assert database_rows[0]["file"] == ""
