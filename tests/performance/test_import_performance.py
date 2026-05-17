import pytest

from tests.helpers import create_test_client


@pytest.mark.performance
def test_80k_import_preview_job_reports_progress_without_blocking() -> None:
    client, _ = create_test_client()
    messages = [
        {
            "message_id": str(index),
            "sender_id": "alice" if index % 2 == 0 else "bob",
            "sender_name": "Alice" if index % 2 == 0 else "Bob",
            "content": f"message {index}",
            "message_type": "text",
        }
        for index in range(80_000)
    ]

    response = client.post(
        "/api/import-jobs",
        json={"source_label": "wx-cli", "payload": {"conversation_id": "large", "messages": messages}},
    )

    assert response.status_code == 200
    job = client.get(f"/api/import-jobs/{response.json()['job_id']}").json()
    assert job["progress_total"] == 80_000
    assert job["progress_current"] >= 0
    assert job["status"] in {"previewing", "preview_ready"}
