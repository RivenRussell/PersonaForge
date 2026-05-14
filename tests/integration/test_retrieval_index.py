import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.retrieval import (
    HashingEmbeddingProvider,
    rebuild_vector_index,
    retrieve_context,
)


def test_retrieval_returns_traceable_sources_and_hides_deleted_items() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        "insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at) values('w1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1, 'now', 'now')"
    )
    connection.execute(
        "insert into style_example(id, persona_id, message_id, content, metadata_json, created_at) values('s1', 'p1', 'm1', 'Sure!', '{}', 'now')"
    )

    embedder = HashingEmbeddingProvider(model="mock-embed")
    rebuild_vector_index(connection, persona_id="p1", embedding_provider=embedder)
    response = retrieve_context(
        connection, persona_id="p1", query="tea", embedding_provider=embedder
    )

    assert any(result.source_table == "wiki_entry" and result.source_id == "w1" for result in response.results)

    connection.execute("update vector_index_item set deleted_at = 'now' where source_id = 'w1'")
    results_after_delete = retrieve_context(
        connection, persona_id="p1", query="tea", embedding_provider=embedder
    )

    assert all(result.source_id != "w1" for result in results_after_delete.results)


def test_embedding_provider_switch_marks_index_stale() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        "insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at) values('w1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1, 'now', 'now')"
    )

    rebuild_vector_index(
        connection, persona_id="p1", embedding_provider=HashingEmbeddingProvider(model="embed-a")
    )
    stale_response = retrieve_context(
        connection,
        persona_id="p1",
        query="tea",
        embedding_provider=HashingEmbeddingProvider(model="embed-b"),
    )

    assert stale_response.needs_rebuild is True


def test_retrieval_marks_index_stale_when_indexed_source_is_missing() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        "insert into style_example(id, persona_id, message_id, content, metadata_json, created_at) values('s1', 'p1', 'm1', 'Sure!', '{}', 'now')"
    )

    embedder = HashingEmbeddingProvider(model="mock-embed")
    rebuild_vector_index(connection, persona_id="p1", embedding_provider=embedder)
    connection.execute("delete from style_example where id = 's1'")

    response = retrieve_context(
        connection,
        persona_id="p1",
        query="sure",
        embedding_provider=embedder,
    )

    assert response.needs_rebuild is True
    assert response.results == []
