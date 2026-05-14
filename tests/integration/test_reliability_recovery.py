import sqlite3

from personaforge.db.sqlite import open_connection
from personaforge.schemas.providers import ProviderConfig
from personaforge.services.import_commit import ImportCommitRequest, commit_import
from personaforge.services.providers import activate_provider, get_current_provider, save_provider
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index
from personaforge.services.style import rebuild_style_profile
from personaforge.services.wiki import ingest_wiki_source, rebuild_wiki_entries


def test_repeating_import_commit_does_not_duplicate_messages() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    from personaforge.db.schema import initialize_schema

    initialize_schema(connection)
    request = import_request()

    first = commit_import(connection, request)
    second = commit_import(connection, request)

    assert first.inserted_messages == 3
    assert second.inserted_messages == 0
    assert second.skipped_duplicates == 3


def test_wiki_rebuild_style_rebuild_and_vector_rebuild_are_idempotent() -> None:
    connection = seeded_connection()
    persona_id = connection.execute("select id from persona").fetchone()["id"]

    ingest_wiki_source(
        connection, persona_id=persona_id, source_type="manual", filename=None, content="Alice likes tea."
    )
    rebuild_wiki_entries(connection, persona_id=persona_id)
    rebuild_wiki_entries(connection, persona_id=persona_id)
    assert connection.execute("select count(*) from wiki_entry").fetchone()[0] == 1

    rebuild_style_profile(connection, persona_id=persona_id)
    first_examples = connection.execute("select count(*) from style_example").fetchone()[0]
    rebuild_style_profile(connection, persona_id=persona_id)
    second_examples = connection.execute("select count(*) from style_example").fetchone()[0]
    assert first_examples == 3
    assert second_examples == 3

    embedder = HashingEmbeddingProvider(model="mock-embed")
    rebuild_vector_index(connection, persona_id=persona_id, embedding_provider=embedder)
    connection.execute("delete from vector_index_item")
    connection.commit()
    result = rebuild_vector_index(connection, persona_id=persona_id, embedding_provider=embedder)
    assert result.indexed_count >= 1
    assert connection.execute("select count(*) from vector_index_item").fetchone()[0] == result.indexed_count


def test_app_restart_with_same_sqlite_file_preserves_core_data(tmp_path) -> None:
    db_path = tmp_path / "personaforge.sqlite3"
    connection = open_connection(db_path)
    request = import_request()
    result = commit_import(connection, request)
    provider_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="local",
            base_url="http://127.0.0.1:11434/v1",
            chat_model="mock-chat",
            embedding_model="mock-embed",
        ),
    )
    activate_provider(connection, provider_id)
    ingest_wiki_source(
        connection,
        persona_id=result.persona_id,
        source_type="manual",
        filename=None,
        content="Alice likes tea.",
    )
    rebuild_wiki_entries(connection, persona_id=result.persona_id)
    rebuild_style_profile(connection, persona_id=result.persona_id)
    connection.execute(
        "insert into chat_session(id, persona_id, provider_id, title, created_at, updated_at) values('cs1', ?, ?, 'Chat', 'now', 'now')",
        (result.persona_id, provider_id),
    )
    connection.commit()
    connection.close()

    restarted = open_connection(db_path)

    assert get_current_provider(restarted) is not None
    assert restarted.execute("select count(*) from message").fetchone()[0] == 3
    assert restarted.execute("select count(*) from wiki_entry").fetchone()[0] == 1
    assert restarted.execute("select count(*) from style_profile").fetchone()[0] == 1
    assert restarted.execute("select count(*) from chat_session").fetchone()[0] == 1


def seeded_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    from personaforge.db.schema import initialize_schema

    initialize_schema(connection)
    commit_import(connection, import_request())
    return connection


def import_request() -> ImportCommitRequest:
    return ImportCommitRequest(
        target_sender_id="alice",
        persona_display_name="Alice",
        authorization_note="Alice granted permission on 2026-05-13.",
        payload={
            "conversation_id": "chat-1",
            "messages": [
                {
                    "message_id": "1",
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "Alice likes tea.",
                    "message_type": "text",
                },
                {
                    "message_id": "2",
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "Sure!",
                    "message_type": "text",
                },
                {
                    "message_id": "3",
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "I am not sure.",
                    "message_type": "text",
                },
            ],
        },
    )
