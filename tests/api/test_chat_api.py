from fastapi.testclient import TestClient
import httpx
import json
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app
from personaforge.services.chat import get_chat_http_client, get_chat_provider
from personaforge.services.embeddings import EmbeddingProviderError
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index


class MockChatProvider:
    provider_type = "mock"

    def chat(self, messages):
        return {
            "answer": "Alice likes tea.",
            "metadata": {"provider_type": "mock"},
        }


def test_chat_returns_answer_and_citations_with_mock_provider() -> None:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_provider] = lambda: MockChatProvider()
    client = TestClient(app)

    session_response = client.post("/api/chat/sessions", json={"title": "Test chat"})
    assert session_response.status_code == 200
    session_id = session_response.json()["session_id"]

    message_response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert message_response.status_code == 200
    body = message_response.json()
    assert "answer" in body
    assert "citations" in body
    assert body["model_metadata"]["provider_type"] in {"local", "cloud", "mock"}


def test_chat_requires_active_provider() -> None:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    client = TestClient(app)
    session_response = client.post("/api/chat/sessions", json={"title": "No provider"})
    assert session_response.status_code == 200
    session_id = session_response.json()["session_id"]

    response = client.post(f"/api/chat/sessions/{session_id}/messages", json={"content": "hello"})

    assert response.status_code == 409


def test_chat_test_mode_uses_explicit_mock_provider(monkeypatch) -> None:
    monkeypatch.setenv("PERSONAFORGE_TEST_MODE", "1")
    app = create_app()
    client = TestClient(app)
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "local",
            "base_url": "http://127.0.0.1:11434/v1",
            "chat_model": "mock-chat",
            "embedding_model": "mock-embed",
        },
    ).json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    session_id = client.post("/api/chat/sessions", json={"title": "Test mode"}).json()[
        "session_id"
    ]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "hello"},
    )

    assert response.status_code == 200
    assert response.json()["answer"] == "AI simulation answer: hello"
    assert response.json()["model_metadata"] == {"provider_type": "mock", "model": "mock-chat"}


def test_chat_uses_active_provider_with_retrieved_context() -> None:
    captured_body: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"id": "chatcmpl-test", "choices": [{"message": {"content": "Alice likes tea."}}]},
        )

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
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
        insert into style_profile(id, persona_id, status, profile_json, created_at, updated_at)
        values('sp1', 'p1', 'ready', '{"status":"ready","message_count":3,"average_length":12,"short_reply_ratio":0.33,"punctuation":{"!":2,"。":1},"common_endings":["哈"],"common_expressions":["sure","哈哈哈哈"],"top_repeated_phrases":["sure"],"refusal_examples":["not sure"]}', 'now', 'now')
        """
    )
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values('se1', 'p1', 'm1', 'Sure!', '{}', 'now')
        """
    )
    rebuild_vector_index(
        connection,
        persona_id="p1",
        embedding_provider=HashingEmbeddingProvider(model="mock-embed"),
    )
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.deepseek.com",
    )
    client = TestClient(app)

    save_response = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.deepseek.com",
            "api_key": "sk-secret",
            "chat_model": "deepseek-v4-flash",
            "embedding_model": "mock-embed",
            "cloud_privacy_confirmed": True,
        },
    )
    provider_id = save_response.json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    session_id = client.post("/api/chat/sessions", json={"title": "Real provider"}).json()["session_id"]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Alice likes tea."
    assert body["model_metadata"] == {
        "provider_type": "cloud",
        "model": "deepseek-v4-flash",
        "response_id": "chatcmpl-test",
    }
    assert body["citations"] == [
        {
            "source_table": "wiki_entry",
            "source_id": "we1",
            "quote": "Alice likes tea.",
        },
        {
            "source_table": "style_example",
            "source_id": "se1",
            "quote": "Sure!",
        },
    ]
    assert captured_body["thinking"] == {"type": "disabled"}
    prompt_text = "\n".join(message["content"] for message in captured_body["messages"])
    assert "Alice likes tea." in prompt_text
    assert "Average reply length: 12.0" in prompt_text
    assert "Common expressions: sure, 哈哈哈哈" in prompt_text
    assert "Common endings: 哈" in prompt_text
    assert "Retrieved style examples:\nSure!" in prompt_text
    assert "What does Alice like?" in prompt_text


def test_chat_enhanced_context_sends_more_retrieved_sources_and_history() -> None:
    captured_body: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "ok"}}]},
        )

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    for index in range(8):
        connection.execute(
            """
            insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
            values(?, 'p1', 'preference', 'confirmed', ?, ?, 1.0, ?, ?)
            """,
            (
                f"we{index}",
                f"Tea {index}",
                f"Alice likes tea detail {index}.",
                f"now-{index}",
                f"now-{index}",
            ),
        )
    rebuild_vector_index(
        connection,
        persona_id="p1",
        embedding_provider=HashingEmbeddingProvider(model="mock-embed"),
    )
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.deepseek.com",
    )
    client = TestClient(app)
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.deepseek.com",
            "api_key": "sk-secret",
            "chat_model": "deepseek-v4-flash",
            "embedding_model": "mock-embed",
            "cloud_privacy_confirmed": True,
        },
    ).json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    session_id = client.post("/api/chat/sessions", json={"title": "Enhanced"}).json()[
        "session_id"
    ]
    for index in range(4):
        connection.execute(
            """
            insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at)
            values(?, ?, 'user', ?, '[]', '{}', ?)
            """,
            (f"user-{index}", session_id, f"previous user turn {index}", f"now-{index}"),
        )
        connection.execute(
            """
            insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at)
            values(?, ?, 'assistant', ?, '[]', '{}', ?)
            """,
            (
                f"assistant-{index}",
                session_id,
                f"previous assistant turn {index}",
                f"now-{index}-a",
            ),
        )
    connection.commit()

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "tea", "context_mode": "enhanced"},
    )

    assert response.status_code == 200
    assert len(response.json()["citations"]) == 8
    prompt_text = "\n".join(message["content"] for message in captured_body["messages"])
    assert "Enhanced context mode is enabled" in prompt_text
    assert "Alice likes tea detail 7." in prompt_text
    assert "previous user turn 0" in prompt_text
    assert "previous assistant turn 0" in prompt_text


def test_chat_respects_custom_context_limits() -> None:
    captured_body: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    for index in range(6):
        connection.execute(
            """
            insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
            values(?, 'p1', 'preference', 'confirmed', ?, ?, 1.0, ?, ?)
            """,
            (
                f"we{index}",
                f"Tea {index}",
                f"Alice custom tea detail {index}.",
                f"now-{index}",
                f"now-{index}",
            ),
        )
    rebuild_vector_index(
        connection,
        persona_id="p1",
        embedding_provider=HashingEmbeddingProvider(model="mock-embed"),
    )
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.deepseek.com",
    )
    client = TestClient(app)
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.deepseek.com",
            "api_key": "sk-secret",
            "chat_model": "deepseek-v4-flash",
            "embedding_model": "mock-embed",
            "cloud_privacy_confirmed": True,
        },
    ).json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    session_id = client.post("/api/chat/sessions", json={"title": "Custom"}).json()[
        "session_id"
    ]
    for index in range(5):
        connection.execute(
            """
            insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at)
            values(?, ?, 'user', ?, '[]', '{}', ?)
            """,
            (f"user-custom-{index}", session_id, f"custom user turn {index}", f"now-{index}"),
        )
    connection.commit()

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={
            "content": "custom tea",
            "context_mode": "enhanced",
            "retrieval_limit": 3,
            "history_limit": 2,
        },
    )

    assert response.status_code == 200
    assert len(response.json()["citations"]) == 3
    prompt_text = "\n".join(message["content"] for message in captured_body["messages"])
    assert "Alice custom tea detail 0." in prompt_text
    assert "Alice custom tea detail 5." not in prompt_text
    assert "custom user turn 3" in prompt_text
    assert "custom user turn 2" not in prompt_text


def test_chat_rejects_unsafe_context_limits() -> None:
    app = create_app()
    client = TestClient(app)
    session_id = client.post("/api/chat/sessions", json={"title": "Limits"}).json()["session_id"]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "hello", "retrieval_limit": 101, "history_limit": 61},
    )

    assert response.status_code == 422


def test_chat_requires_retrieval_rebuild_before_real_provider_call() -> None:
    called = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
        values('we1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1.0, 'now', 'now')
        """
    )
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.example.com/v1",
    )
    client = TestClient(app)
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "local",
            "base_url": "https://api.example.com/v1",
            "chat_model": "chat",
            "embedding_model": "mock-embed",
        },
    ).json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    session_id = client.post("/api/chat/sessions", json={"title": "Needs retrieval"}).json()[
        "session_id"
    ]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert response.status_code == 409
    assert "rebuild retrieval" in response.json()["detail"].lower()
    assert called is False


def test_chat_uses_cloud_embedding_provider_for_retrieval_staleness() -> None:
    called = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
        values('we1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1.0, 'now', 'now')
        """
    )
    rebuild_vector_index(
        connection,
        persona_id="p1",
        embedding_provider=HashingEmbeddingProvider(model="local-embed"),
    )
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.example.com/v1",
    )
    client = TestClient(app)
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-chat",
            "chat_model": "chat",
            "embedding_provider_type": "cloud",
            "embedding_base_url": "https://embed.example.com/v1",
            "embedding_api_key": "sk-embed",
            "embedding_model": "cloud-embed",
            "cloud_privacy_confirmed": True,
        },
    ).json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    session_id = client.post("/api/chat/sessions", json={"title": "Cloud embed"}).json()[
        "session_id"
    ]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert response.status_code == 409
    assert "rebuild retrieval" in response.json()["detail"].lower()
    assert called is False


def test_chat_reports_embedding_provider_failure_before_chat_provider_call(monkeypatch) -> None:
    called = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    def fail_embed(_, __: str) -> list[float]:
        raise EmbeddingProviderError("Embedding provider network error.")

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values('se1', 'p1', 'm1', 'Sure!', '{}', 'now')
        """
    )
    rebuild_vector_index(
        connection,
        persona_id="p1",
        embedding_provider=HashingEmbeddingProvider(model="cloud-embed"),
    )
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_http_client] = lambda: httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://api.example.com/v1",
    )
    client = TestClient(app)
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-chat",
            "chat_model": "chat",
            "embedding_provider_type": "cloud",
            "embedding_base_url": "https://embed.example.com/v1",
            "embedding_api_key": "sk-embed",
            "embedding_model": "cloud-embed",
            "cloud_privacy_confirmed": True,
        },
    ).json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")
    monkeypatch.setattr(
        "personaforge.services.embeddings.OpenAICompatibleEmbeddingProvider.embed",
        fail_embed,
    )
    session_id = client.post("/api/chat/sessions", json={"title": "Embed failure"}).json()[
        "session_id"
    ]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "Embedding provider network error."
    assert called is False
