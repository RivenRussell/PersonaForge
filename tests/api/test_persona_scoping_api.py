from tests.helpers import create_test_client


def create_two_persona_app():
    client, connection = create_test_client()
    connection.execute(
        """
        insert into persona(id, label, display_name, target_sender_id, created_at, updated_at)
        values('p1', 'alice', 'Alice', 'alice_sender', 'now', 'now')
        """
    )
    connection.execute(
        """
        insert into persona(id, label, display_name, target_sender_id, created_at, updated_at)
        values('p2', 'bob', 'Bob', 'bob_sender', 'now', 'now')
        """
    )
    connection.commit()
    return client, connection


def test_legacy_single_persona_delete_rejects_ambiguous_multi_persona_state() -> None:
    client, _ = create_two_persona_app()

    response = client.delete("/api/persona")

    assert response.status_code == 409


def test_style_rebuild_requires_explicit_persona_id_in_multi_persona_state() -> None:
    client, _ = create_two_persona_app()

    response = client.post("/api/style/rebuild")

    assert response.status_code == 422 or response.status_code == 409
