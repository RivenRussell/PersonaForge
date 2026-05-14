import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.deletion import delete_persona_data


def test_delete_persona_data_removes_all_persona_owned_rows() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        "insert into authorization(id, persona_id, granted_by, note, source_label, created_at) values('a1', 'p1', 'user', 'ok', 'manual', 'now')"
    )
    connection.execute(
        "insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at) values('j1', 'p1', 'wx-cli', 'completed', 'alice', 1, 'now')"
    )
    connection.execute(
        "insert into message(id, import_job_id, persona_id, source, conversation_id, message_id, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json) values('m1', 'j1', 'p1', 'wx-cli', 'c1', 'raw-1', 'alice', 'Alice', 1, 'private', 'Alice likes tea.', 'text', '{}')"
    )
    connection.execute(
        "insert into wiki_source(id, persona_id, source_type, content_text, metadata_json, created_at) values('ws1', 'p1', 'manual', 'Alice likes tea.', '{}', 'now')"
    )
    connection.execute(
        "insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at) values('we1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1, 'now', 'now')"
    )
    connection.execute(
        "insert into wiki_entry_source(wiki_entry_id, wiki_source_id, quote, location_json) values('we1', 'ws1', 'Alice likes tea.', '{}')"
    )
    connection.execute(
        "insert into style_profile(id, persona_id, status, profile_json, created_at, updated_at) values('sp1', 'p1', 'ready', '{}', 'now', 'now')"
    )
    connection.execute(
        "insert into style_example(id, persona_id, message_id, content, metadata_json, created_at) values('se1', 'p1', 'm1', 'Alice likes tea.', '{}', 'now')"
    )
    connection.execute(
        "insert into chat_session(id, persona_id, provider_id, title, created_at, updated_at) values('cs1', 'p1', null, 'Test chat', 'now', 'now')"
    )
    connection.execute(
        "insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at) values('cm1', 'cs1', 'assistant', 'Alice likes tea.', '[]', '{}', 'now')"
    )
    connection.execute(
        "insert into vector_index_item(id, persona_id, item_type, source_table, source_id, embedding_model, content_hash, embedding_json, created_at) values('vi1', 'p1', 'wiki', 'wiki_entry', 'we1', 'mock', 'hash', '[0.1, 0.2]', 'now')"
    )

    result = delete_persona_data(connection, persona_id="p1")

    assert result.deleted_persona_id == "p1"
    for table in [
        "persona",
        "authorization",
        "import_job",
        "message",
        "wiki_source",
        "wiki_entry",
        "wiki_entry_source",
        "style_profile",
        "style_example",
        "chat_session",
        "chat_message",
        "vector_index_item",
    ]:
        assert connection.execute(f"select count(*) from {table}").fetchone()[0] == 0
