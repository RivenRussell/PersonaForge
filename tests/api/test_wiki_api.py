import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def create_test_app(seed_persona: bool = True):
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    if seed_persona:
        connection.execute(
            "insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')"
        )
        connection.commit()
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    return app


def test_wiki_manual_source_rebuild_and_list_entries() -> None:
    client = TestClient(create_test_app())

    source_response = client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice likes tea.", "filename": None},
    )
    assert source_response.status_code == 200

    rebuild_response = client.post("/api/wiki/rebuild")
    assert rebuild_response.status_code == 200

    entries_response = client.get("/api/wiki/entries")
    assert entries_response.status_code == 200
    assert entries_response.json()["entries"][0]["sources"]


def test_wiki_lists_sources_with_entry_count_and_deletes_source() -> None:
    client = TestClient(create_test_app())

    source_id = client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice likes tea.", "filename": "profile.txt"},
    ).json()["source_id"]
    client.post("/api/wiki/rebuild")

    sources_response = client.get("/api/wiki/sources")

    assert sources_response.status_code == 200
    assert sources_response.json()["sources"] == [
        {
            "id": source_id,
            "source_type": "manual",
            "filename": "profile.txt",
            "created_at": sources_response.json()["sources"][0]["created_at"],
            "entry_count": 1,
        }
    ]

    delete_response = client.delete(f"/api/wiki/sources/{source_id}")
    assert delete_response.status_code == 200

    sources_after_delete = client.get("/api/wiki/sources")
    entries_after_delete = client.get("/api/wiki/entries")

    assert sources_after_delete.json()["sources"] == []
    assert entries_after_delete.json()["entries"] == []


def test_wiki_source_delete_preserves_entries_with_remaining_citations() -> None:
    client = TestClient(create_test_app())

    first_source_id = client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice likes tea.", "filename": "one.txt"},
    ).json()["source_id"]
    second_source_id = client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice likes tea.", "filename": "two.txt"},
    ).json()["source_id"]
    client.post("/api/wiki/rebuild")
    entry_id = client.get("/api/wiki/entries").json()["entries"][0]["id"]

    delete_response = client.delete(f"/api/wiki/sources/{first_source_id}")

    assert delete_response.status_code == 200
    entries = client.get("/api/wiki/entries").json()["entries"]
    sources = client.get("/api/wiki/sources").json()["sources"]
    assert entries[0]["id"] == entry_id
    assert entries[0]["sources"] == [
        {
            "source_table": "wiki_source",
            "source_id": second_source_id,
            "quote": "Alice likes tea.",
        }
    ]
    assert [source["id"] for source in sources] == [second_source_id]


def test_wiki_entry_status_change_and_delete() -> None:
    client = TestClient(create_test_app())

    client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice maybe likes tea.", "filename": None},
    )
    client.post("/api/wiki/rebuild")
    entry_id = client.get("/api/wiki/entries").json()["entries"][0]["id"]

    status_response = client.patch(f"/api/wiki/entries/{entry_id}", json={"status": "confirmed"})

    assert status_response.status_code == 200
    assert client.get("/api/wiki/entries").json()["entries"][0]["status"] == "confirmed"

    delete_response = client.delete(f"/api/wiki/entries/{entry_id}")

    assert delete_response.status_code == 200
    assert client.get("/api/wiki/entries").json()["entries"] == []


def test_wiki_file_upload_accepts_pdf_and_rejects_path_traversal() -> None:
    client = TestClient(create_test_app())
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<<>>endobj\n"
        b"2 0 obj<< /Length 44 >>stream\nBT /F1 12 Tf 72 720 Td (Alice likes jazz.) Tj ET\nendstream endobj\n"
        b"trailer<<>>\n%%EOF"
    )

    upload_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "pdf"},
        files={"file": ("profile.pdf", minimal_pdf, "application/pdf")},
    )
    assert upload_response.status_code == 200

    bad_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "txt"},
        files={"file": ("../../secret.txt", b"secret", "text/plain")},
    )
    assert bad_response.status_code == 400


def test_wiki_source_requires_persona() -> None:
    client = TestClient(create_test_app(seed_persona=False))

    response = client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice likes tea.", "filename": None},
    )

    assert response.status_code == 409
