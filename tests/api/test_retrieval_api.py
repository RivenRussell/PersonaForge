from fastapi.testclient import TestClient

from personaforge.api.retrieval import _get_active_embedding_provider
from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app
from personaforge.schemas.providers import ProviderConfig
from personaforge.services.embeddings import OpenAICompatibleEmbeddingProvider
from personaforge.services.providers import activate_provider, save_provider
from personaforge.services.retrieval import HashingEmbeddingProvider

import sqlite3


def test_retrieval_status_reports_needs_rebuild_flag() -> None:
    client = TestClient(create_app())

    response = client.get("/api/retrieval/status")

    assert response.status_code in {200, 409}
    assert "needs_rebuild" in response.json()


def test_active_cloud_embedding_provider_uses_openai_compatible_client() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    provider_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="cloud",
            base_url="https://chat.example.com/v1",
            api_key="sk-chat",
            chat_model="gpt5.4",
            embedding_provider_type="cloud",
            embedding_base_url="https://api.siliconflow.cn/v1",
            embedding_api_key="sk-embed",
            embedding_model="BAAI/bge-m3",
            cloud_privacy_confirmed=True,
        ),
    )
    activate_provider(connection, provider_id)

    provider = _get_active_embedding_provider(connection)

    assert isinstance(provider, OpenAICompatibleEmbeddingProvider)
    assert provider.model == "BAAI/bge-m3"


def test_active_local_embedding_provider_uses_hashing_provider() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    provider_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="local",
            base_url="http://127.0.0.1:11434/v1",
            chat_model="local-chat",
            embedding_model="local-embed",
        ),
    )
    activate_provider(connection, provider_id)

    provider = _get_active_embedding_provider(connection)

    assert isinstance(provider, HashingEmbeddingProvider)
    assert provider.model == "local-embed"


def test_retrieval_status_reports_stale_when_indexed_source_is_missing() -> None:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        "insert into style_example(id, persona_id, message_id, content, metadata_json, created_at) values('s1', 'p1', 'm1', 'Sure!', '{}', 'now')"
    )
    provider_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="local",
            base_url="http://127.0.0.1:11434/v1",
            chat_model="local-chat",
            embedding_model="local-embed",
        ),
    )
    activate_provider(connection, provider_id)
    connection.execute(
        """
        insert into vector_index_item(
            id, persona_id, item_type, source_table, source_id,
            embedding_model, content_hash, embedding_json, created_at
        )
        values('v1', 'p1', 'style', 'style_example', 's1', 'local-embed', 'hash', '[0.1]', 'now')
        """
    )
    connection.execute("delete from style_example where id = 's1'")
    connection.commit()
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    client = TestClient(app)

    response = client.get("/api/retrieval/status")

    assert response.status_code == 200
    assert response.json()["needs_rebuild"] is True
    assert "rebuild" in response.json()["message"].lower()
