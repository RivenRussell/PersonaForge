import logging
import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app
from personaforge.schemas.providers import ProviderConfig
from personaforge.services.chat import get_chat_provider
from personaforge.services.import_commit import ImportCommitRequest, commit_import
from personaforge.services.providers import ProviderConnectionResult, activate_provider, save_provider
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index


def create_test_client() -> TestClient:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
    )
    connection.commit()
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    return TestClient(app)


def test_wiki_upload_rejects_path_traversal_empty_oversized_and_bad_extension() -> None:
    client = create_test_client()

    path_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "txt"},
        files={"file": ("../../secret.txt", b"Alice likes tea.", "text/plain")},
    )
    empty_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "txt"},
        files={"file": ("notes.txt", b"", "text/plain")},
    )
    oversized_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "txt"},
        files={"file": ("notes.txt", b"x" * (10 * 1024 * 1024 + 1), "text/plain")},
    )
    extension_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "txt"},
        files={"file": ("notes.exe", b"Alice likes tea.", "text/plain")},
    )

    assert path_response.status_code == 400
    assert empty_response.status_code == 400
    assert oversized_response.status_code == 400
    assert extension_response.status_code == 400


def test_provider_validation_errors_redact_api_key_and_paths() -> None:
    client = create_test_client()

    response = client.post(
        "/api/providers/validate",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1/G:/Code/PersonaForge",
            "api_key": "sk-secret",
            "chat_model": "chat",
            "embedding_model": "embed",
            "cloud_privacy_confirmed": False,
        },
    )

    assert response.status_code == 422
    text = response.text
    assert "sk-secret" not in text
    assert "G:\\Code\\PersonaForge" not in text


def test_chat_api_does_not_return_full_prompt() -> None:
    class StaticProvider:
        provider_type = "mock"

        def chat(self, _):
            return {"answer": "ok", "metadata": {"provider_type": "mock"}}

    client = create_test_client()
    client.app.dependency_overrides[get_chat_provider] = lambda: StaticProvider()
    session_id = client.post("/api/chat/sessions", json={"title": "Privacy"}).json()["session_id"]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "FULL PRIVATE CHAT TEXT SHOULD NOT APPEAR"},
    )

    assert response.status_code == 200
    body = response.json()
    assert "messages" not in body
    assert "prompt" not in body
    assert "Do not invent confirmed facts" not in response.text


def test_cloud_chat_provider_payload_uses_snippets_and_current_message_only() -> None:
    captured_messages = []

    class RecordingProvider:
        provider_type = "mock"

        def chat(self, messages):
            captured_messages.extend(messages)
            return {"answer": "ok", "metadata": {"provider_type": "mock"}}

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    commit_import(
        connection,
        ImportCommitRequest(
            target_sender_id="alice",
            persona_display_name="Alice",
            authorization_note="FULL AUTHORIZATION NOTE SHOULD NOT APPEAR",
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
                        "content": "FULL PRIVATE DATABASE MESSAGE SHOULD NOT APPEAR",
                        "message_type": "text",
                    },
                ],
            },
        ),
    )
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, filename, content_text, metadata_json, created_at, deleted_at)
        values('ws1', (select id from persona limit 1), 'manual', null, 'Alice likes tea.', '{}', 'now', null)
        """
    )
    connection.execute(
        """
        insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at)
        values('we1', (select id from persona limit 1), 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1.0, 'now', 'now')
        """
    )
    connection.execute(
        """
        insert into wiki_entry_source(wiki_entry_id, wiki_source_id, quote, location_json)
        values('we1', 'ws1', 'Alice likes tea.', '{}')
        """
    )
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
    rebuild_vector_index(
        connection,
        persona_id=connection.execute("select id from persona limit 1").fetchone()["id"],
        embedding_provider=HashingEmbeddingProvider(model="mock-embed"),
    )
    connection.commit()
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    app.dependency_overrides[get_chat_provider] = lambda: RecordingProvider()
    client = TestClient(app)
    session_id = client.post("/api/chat/sessions", json={"title": "Payload"}).json()["session_id"]

    response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert response.status_code == 200
    payload_text = "\n".join(message["content"] for message in captured_messages)
    assert "What does Alice like?" in payload_text
    assert "Alice likes tea." in payload_text
    assert "FULL PRIVATE DATABASE MESSAGE SHOULD NOT APPEAR" not in payload_text
    assert "FULL AUTHORIZATION NOTE SHOULD NOT APPEAR" not in payload_text


def test_sensitive_content_is_not_written_to_backend_logs(caplog) -> None:
    client = create_test_client()
    secret_chat = "FULL PRIVATE CHAT TEXT SHOULD NOT APPEAR"
    secret_prompt = "FULL PROMPT SHOULD NOT APPEAR"
    secret_key = "sk-secret"

    with caplog.at_level(logging.INFO):
        client.post(
            "/api/providers/validate",
            json={
                "provider_type": "cloud",
                "base_url": "https://api.example.com/v1",
                "api_key": secret_key,
                "chat_model": "chat",
                "embedding_model": "embed",
                "cloud_privacy_confirmed": True,
            },
        )
        client.post(
            "/api/wiki/sources",
            json={"source_type": "manual", "content": secret_prompt, "filename": None},
        )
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
        session_id = client.post("/api/chat/sessions", json={"title": "Log privacy"}).json()["session_id"]
        client.post(f"/api/chat/sessions/{session_id}/messages", json={"content": secret_chat})

    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert secret_chat not in logged
    assert secret_prompt not in logged
    assert secret_key not in logged
    assert "G:\\Code\\PersonaForge" not in logged


def test_provider_test_error_message_is_sanitized() -> None:
    class LeakyTester:
        async def test(self, _):
            return ProviderConnectionResult(
                ok=False,
                message="Failed at G:\\Code\\PersonaForge\\secret.txt with sk-secret",
            )

    client = create_test_client()
    provider_id = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-secret",
            "chat_model": "chat",
            "embedding_model": "embed",
            "cloud_privacy_confirmed": True,
        },
    ).json()["provider_id"]

    from personaforge.api.providers import get_provider_connection_tester

    client.app.dependency_overrides[get_provider_connection_tester] = lambda: LeakyTester()
    response = client.post(f"/api/providers/{provider_id}/test")

    assert response.status_code == 200
    assert "sk-secret" not in response.text
    assert "G:\\Code\\PersonaForge" not in response.text
