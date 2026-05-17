import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.knowledge_compile import compile_source_to_claims


def test_compile_source_creates_pending_claims_with_evidence() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, label, display_name, created_at, updated_at) values('p1', 'russell', 'Russell', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('s1', 'p1', 'manual', 'manual', 'private', 'Russell likes coffee.', 'hash', '{}', 'now')
        """
    )

    result = compile_source_to_claims(connection, persona_id="p1", source_id="s1")

    assert result.created_claim_count == 1
    row = connection.execute("select status, evidence_quote from wiki_claim").fetchone()
    assert row["status"] == "pending"
    assert row["evidence_quote"] == "Russell likes coffee."
