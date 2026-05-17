import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.knowledge_graph import rebuild_graph_for_persona


def test_confirmed_claim_derives_persona_entity_and_preference_relation() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, label, display_name, created_at, updated_at) values('p1', 'russell', 'Russell', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, claim_type, status, text, subject_text, predicate, object_text,
            confidence, evidence_quote, location_json, created_at, updated_at
        )
        values('c1', 'p1', 'preference', 'confirmed', 'Russell likes coffee.', 'Russell', 'prefers', 'coffee', 1.0, 'Russell likes coffee.', '{}', 'now', 'now')
        """
    )

    result = rebuild_graph_for_persona(connection, persona_id="p1")

    assert result.entity_count >= 2
    assert result.relation_count == 1
    relation = connection.execute("select relation_type, source_claim_id from wiki_relation").fetchone()
    assert relation["relation_type"] == "prefers"
    assert relation["source_claim_id"] == "c1"
