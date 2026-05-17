from tests.helpers import create_test_client


def create_persona(client, label: str) -> str:
    return client.post(
        "/api/personas",
        json={"label": label, "display_name": label.title()},
    ).json()["persona_id"]


def create_source(client, persona_id: str, content: str) -> str:
    return client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": content,
        },
    ).json()["source_id"]


def test_compile_list_confirm_reject_and_conflict_claims() -> None:
    client, _ = create_test_client()
    persona_id = create_persona(client, "russell")
    source_id = create_source(client, persona_id, "Russell likes coffee.")

    compile_response = client.post(
        "/api/knowledge/compile",
        json={"persona_id": persona_id, "source_id": source_id},
    )
    assert compile_response.status_code == 200
    assert compile_response.json()["created_claim_count"] == 1

    claims_response = client.get(f"/api/knowledge/claims?persona_id={persona_id}")
    assert claims_response.status_code == 200
    claim_id = claims_response.json()["claims"][0]["id"]
    assert claims_response.json()["claims"][0]["status"] == "pending"

    confirm_response = client.patch(
        f"/api/knowledge/claims/{claim_id}",
        json={"persona_id": persona_id, "status": "confirmed"},
    )
    assert confirm_response.status_code == 200

    conflict_response = client.patch(
        f"/api/knowledge/claims/{claim_id}",
        json={"persona_id": persona_id, "status": "conflict"},
    )
    assert conflict_response.status_code == 200

    delete_response = client.delete(f"/api/knowledge/claims/{claim_id}?persona_id={persona_id}")
    assert delete_response.status_code == 200


def test_persona_cannot_update_other_personas_claim() -> None:
    client, connection = create_test_client()
    alice = create_persona(client, "alice")
    bob = create_persona(client, "bob")
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values('claim-bob', ?, null, 'fact', 'pending', 'Bob likes tea.',
               'Bob', 'likes', 'tea', 1.0, 'Bob likes tea.', '{}', 'now', 'now')
        """,
        (bob,),
    )
    connection.commit()

    response = client.patch(
        "/api/knowledge/claims/claim-bob",
        json={"persona_id": alice, "status": "confirmed"},
    )

    assert response.status_code == 404
