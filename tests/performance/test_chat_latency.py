from time import perf_counter
import sqlite3

import pytest

from personaforge.services.chat import ConfiguredMockChatProvider
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index, retrieve_context
from personaforge.db.schema import initialize_schema


@pytest.mark.performance
def test_retrieval_and_mock_chat_under_1_second() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    seed_persona_context(connection)
    embedder = HashingEmbeddingProvider(model="mock-embed")
    rebuild_vector_index(connection, persona_id="p1", embedding_provider=embedder)
    provider = ConfiguredMockChatProvider(provider_type="mock", model="mock-chat")

    started = perf_counter()
    retrieval = retrieve_context(
        connection,
        persona_id="p1",
        query="What does Alice like?",
        embedding_provider=embedder,
    )
    response = provider.chat(
        [
            {"role": "system", "content": "\n".join(result.content for result in retrieval.results)},
            {"role": "user", "content": "What does Alice like?"},
        ]
    )
    elapsed = perf_counter() - started

    print(f"retrieval_mock_chat_seconds={elapsed:.4f}")
    assert retrieval.needs_rebuild is False
    assert response["answer"]
    assert elapsed < 1.0


def seed_persona_context(connection: sqlite3.Connection) -> None:
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
        values('we1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1.0, 'now', 'now')
        """
    )
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values('se1', 'p1', null, 'Sure!', '{}', 'now')
        """
    )
    connection.commit()
