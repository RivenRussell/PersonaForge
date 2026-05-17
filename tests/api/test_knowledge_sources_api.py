from tests.helpers import create_test_client


def test_create_knowledge_source_requires_persona_and_visibility() -> None:
    client, _ = create_test_client()
    persona_id = client.post(
        "/api/personas",
        json={"label": "russell", "display_name": "Russell"},
    ).json()["persona_id"]

    response = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Russell likes coffee.",
            "filename": None,
        },
    )

    assert response.status_code == 200
    source_id = response.json()["source_id"]
    list_response = client.get(f"/api/knowledge/sources?persona_id={persona_id}")
    assert list_response.json()["sources"][0]["id"] == source_id


def test_knowledge_source_list_is_persona_isolated() -> None:
    client, _ = create_test_client()
    p1 = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    p2 = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": p1,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes tea.",
        },
    )

    response = client.get(f"/api/knowledge/sources?persona_id={p2}")

    assert response.status_code == 200
    assert response.json()["sources"] == []
