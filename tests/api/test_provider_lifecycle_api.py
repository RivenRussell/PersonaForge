import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def create_test_app():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    return app


def test_save_activate_and_read_current_provider_redacts_key() -> None:
    client = TestClient(create_test_app())

    save_response = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-secret",
            "chat_model": "chat",
            "embedding_model": "embed",
            "cloud_privacy_confirmed": True,
        },
    )
    assert save_response.status_code == 200
    provider_id = save_response.json()["provider_id"]

    activate_response = client.post(f"/api/providers/{provider_id}/activate")
    assert activate_response.status_code == 200

    current_response = client.get("/api/providers/current")
    assert current_response.status_code == 200
    assert current_response.json()["api_key"] == "********"


def test_save_provider_supports_separate_cloud_embedding_provider() -> None:
    client = TestClient(create_test_app())

    save_response = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://pixel.try-chatapi.com",
            "api_key": "sk-chat-secret",
            "chat_model": "gpt5.4",
            "embedding_provider_type": "cloud",
            "embedding_base_url": "https://api.siliconflow.cn/v1",
            "embedding_api_key": "sk-embedding-secret",
            "embedding_model": "BAAI/bge-m3",
            "cloud_privacy_confirmed": True,
        },
    )
    assert save_response.status_code == 200
    provider_id = save_response.json()["provider_id"]
    client.post(f"/api/providers/{provider_id}/activate")

    current_response = client.get("/api/providers/current")

    assert current_response.status_code == 200
    body = current_response.json()
    assert body["base_url"] == "https://pixel.try-chatapi.com"
    assert body["api_key"] == "********"
    assert body["embedding_base_url"] == "https://api.siliconflow.cn/v1"
    assert body["embedding_api_key"] == "********"
    assert body["embedding_model"] == "BAAI/bge-m3"
