import sqlite3

from personaforge.db.schema import initialize_schema


def columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"pragma table_info({table})")}


def test_v2_schema_adds_persona_label_aliases_and_async_import_fields() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    assert {"label", "display_name", "target_sender_id"} <= columns(connection, "persona")
    assert {
        "id",
        "persona_id",
        "alias_type",
        "alias_value",
        "source_label",
        "created_at",
    } <= columns(connection, "persona_alias")
    assert {
        "progress_current",
        "progress_total",
        "error_summary",
        "staging_path",
        "preview_json",
        "updated_at",
    } <= columns(connection, "import_job")


def test_v2_schema_adds_knowledge_compiler_tables() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    table_names = {
        row[0]
        for row in connection.execute("select name from sqlite_master where type = 'table'")
    }
    assert {"wiki_claim", "wiki_entity", "wiki_relation"} <= table_names
    assert {
        "persona_id",
        "source_id",
        "claim_type",
        "status",
        "text",
        "subject_text",
        "predicate",
        "object_text",
        "confidence",
        "evidence_quote",
        "location_json",
    } <= columns(connection, "wiki_claim")
    assert {
        "persona_id",
        "entity_type",
        "name",
        "normalized_name",
        "metadata_json",
    } <= columns(connection, "wiki_entity")
    assert {
        "persona_id",
        "source_claim_id",
        "from_entity_id",
        "to_entity_id",
        "relation_type",
        "confidence",
        "status",
        "metadata_json",
    } <= columns(connection, "wiki_relation")


def test_wiki_source_has_v2_binding_visibility_and_hash_columns() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    assert {
        "persona_id",
        "visibility",
        "source_kind",
        "content_hash",
        "linked_import_job_id",
    } <= columns(connection, "wiki_source")


def test_v2_schema_is_idempotent() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)
    initialize_schema(connection)

    migrations = connection.execute("select version from schema_migration order by version").fetchall()
    assert len(migrations) == len({row[0] for row in migrations})
