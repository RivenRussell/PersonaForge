from tests.helpers import create_test_client


def test_async_import_job_creates_preview_and_commits_to_persona() -> None:
    client, connection = create_test_client()
    persona_id = client.post(
        "/api/personas",
        json={"label": "russell", "display_name": "Russell"},
    ).json()["persona_id"]
    connection.execute(
        """
        insert into model_provider(
            id, provider_type, base_url, api_key, chat_model,
            embedding_provider_type, embedding_base_url, embedding_api_key, embedding_model,
            timeout_seconds, cloud_privacy_confirmed, is_active, created_at, updated_at
        )
        values(
            'provider-local-bge', 'local', 'http://127.0.0.1:11434/v1', null, 'chat-model',
            'local', null, null, 'BAAI/bge-m3', 30, 0, 1, 'now', 'now'
        )
        """
    )
    connection.commit()

    create_response = client.post(
        "/api/import-jobs",
        json={
            "source_label": "wx-cli",
            "payload": {
                "conversation_id": "chat-1",
                "messages": [
                    {
                        "message_id": "0",
                        "sender_id": "user_sender",
                        "sender_name": "User",
                        "content": "how are you?",
                        "message_type": "text",
                    },
                    {
                        "message_id": "1",
                        "sender_id": "russell_sender",
                        "sender_name": "Russell",
                        "content": "hello",
                        "message_type": "text",
                    }
                ],
            },
        },
    )

    assert create_response.status_code == 200
    job_id = create_response.json()["job_id"]

    status_response = client.get(f"/api/import-jobs/{job_id}")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "preview_ready"
    assert status_response.json()["preview"]["sender_stats"]["russell_sender"]["message_count"] == 1

    commit_response = client.post(
        f"/api/import-jobs/{job_id}/commit",
        json={
            "persona_id": persona_id,
            "target_sender_id": "russell_sender",
            "authorization_note": "已授权",
        },
    )

    assert commit_response.status_code == 200
    assert commit_response.json()["inserted_messages"] == 2
    assert commit_response.json()["style_status"] == "insufficient_data"
    assert commit_response.json()["style_examples_created"] == 1
    assert commit_response.json()["retrieval_indexed_count"] == 1
    assert commit_response.json()["retrieval_embedding_model"] == "BAAI/bge-m3"
    assert connection.execute("select count(*) from style_example where persona_id = ?", (persona_id,)).fetchone()[0] == 1
    assert connection.execute("select count(*) from vector_index_item where persona_id = ?", (persona_id,)).fetchone()[0] == 1


def test_async_import_job_allows_empty_debug_preview() -> None:
    client, _ = create_test_client()

    create_response = client.post(
        "/api/import-jobs",
        json={
            "source_label": "paste-json",
            "payload": {"conversation_id": "c1", "messages": []},
        },
    )

    assert create_response.status_code == 200
    job_id = create_response.json()["job_id"]
    status_response = client.get(f"/api/import-jobs/{job_id}")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "preview_ready"
    assert status_response.json()["progress_current"] == 0
    assert status_response.json()["progress_total"] == 0
    assert status_response.json()["preview"]["total_messages"] == 0
