import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.wiki import ingest_wiki_source, rebuild_wiki_entries


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    return connection


def test_rebuild_creates_source_backed_confirmed_entries() -> None:
    connection = create_connection()
    ingest_wiki_source(
        connection, persona_id="p1", source_type="manual", filename=None, content="Alice likes tea."
    )

    result = rebuild_wiki_entries(connection, persona_id="p1")

    assert result.confirmed_count == 1
    row = connection.execute("select status, content from wiki_entry").fetchone()
    assert row["status"] == "confirmed"
    assert "Alice likes tea" in row["content"]
    assert connection.execute("select count(*) from wiki_entry_source").fetchone()[0] == 1


def test_rebuild_marks_conflicting_facts_for_review() -> None:
    connection = create_connection()
    ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="manual",
        filename="a.txt",
        content="Alice lives in Hangzhou.",
    )
    ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="manual",
        filename="b.txt",
        content="Alice lives in Shanghai.",
    )

    rebuild_wiki_entries(connection, persona_id="p1")

    statuses = {row["status"] for row in connection.execute("select status from wiki_entry")}
    assert "conflict" in statuses


def test_rebuild_covers_required_persona_wiki_categories() -> None:
    connection = create_connection()
    ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="manual",
        filename="profile.txt",
        content=(
            "Alice met Bob in 2020. "
            "Alice thinks remote work is useful. "
            "Alice does not discuss private family details. "
            "Alice joined the design team on 2021-06-01."
        ),
    )

    rebuild_wiki_entries(connection, persona_id="p1")

    entry_types = {row["entry_type"] for row in connection.execute("select entry_type from wiki_entry")}
    assert {"relationship", "opinion", "boundary", "timeline"} <= entry_types


def test_rebuild_is_idempotent() -> None:
    connection = create_connection()
    ingest_wiki_source(
        connection, persona_id="p1", source_type="manual", filename=None, content="Alice likes tea."
    )

    rebuild_wiki_entries(connection, persona_id="p1")
    rebuild_wiki_entries(connection, persona_id="p1")

    assert connection.execute("select count(*) from wiki_entry").fetchone()[0] == 1
