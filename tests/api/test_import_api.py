from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_import_preview_returns_sender_stats() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/imports/preview",
        json={
            "conversation_id": "chat-1",
            "messages": [
                {
                    "message_id": "1",
                    "sender_id": "alice",
                    "sender_name": "Alice",
                    "content": "hello",
                    "message_type": "text",
                }
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_messages"] == 1
    assert body["sender_stats"]["alice"]["message_count"] == 1


def test_import_preview_rejects_bad_payload() -> None:
    client = TestClient(create_app())

    response = client.post("/api/imports/preview", json={"messages": "not-a-list"})

    assert response.status_code == 400


def test_import_preview_accepts_actual_wx_cli_export_shape() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/imports/preview",
        json={
            "username": "xc",
            "chat_type": "private",
            "messages": [
                {
                    "local_id": "1001",
                    "sender": "xc",
                    "type": "text",
                    "time": "2026-05-13 20:51:40",
                    "timestamp": 1778676700000,
                    "content": "redacted sample",
                }
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_messages"] == 1
    assert body["sender_stats"]["xc"]["message_count"] == 1
    assert body["message_type_stats"] == {"text": 1}
