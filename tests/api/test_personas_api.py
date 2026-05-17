from tests.helpers import create_test_client


def test_create_and_list_personas() -> None:
    client, _ = create_test_client()

    create_response = client.post(
        "/api/personas",
        json={"label": "russell", "display_name": "Russell"},
    )

    assert create_response.status_code == 200
    persona_id = create_response.json()["persona_id"]

    list_response = client.get("/api/personas")
    assert list_response.status_code == 200
    assert list_response.json()["personas"][0]["id"] == persona_id
    assert list_response.json()["personas"][0]["label"] == "russell"


def test_create_persona_rejects_duplicate_label() -> None:
    client, _ = create_test_client()
    payload = {"label": "russell", "display_name": "Russell"}

    assert client.post("/api/personas", json=payload).status_code == 200
    duplicate = client.post("/api/personas", json=payload)

    assert duplicate.status_code == 409


def test_delete_specific_persona_does_not_delete_other_persona() -> None:
    client, _ = create_test_client()
    first = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()
    second = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()

    response = client.delete(f"/api/personas/{first['persona_id']}")

    assert response.status_code == 200
    labels = [persona["label"] for persona in client.get("/api/personas").json()["personas"]]
    assert labels == ["bob"]
    assert second["persona_id"]
