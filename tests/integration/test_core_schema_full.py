import sqlite3

from personaforge.db.schema import initialize_schema


def test_initialize_schema_creates_all_mvp_tables() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    table_names = {
        row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")
    }

    assert {
        "persona",
        "authorization",
        "import_job",
        "message",
        "wiki_source",
        "wiki_entry",
        "wiki_entry_source",
        "style_profile",
        "style_example",
        "model_provider",
        "chat_session",
        "chat_message",
        "vector_index_item",
        "schema_migration",
    } <= table_names
