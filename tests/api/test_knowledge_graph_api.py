from tests.helpers import create_test_client


def create_persona(client, label: str) -> str:
    return client.post(
        "/api/personas",
        json={"label": label, "display_name": label.title()},
    ).json()["persona_id"]


def insert_entity(connection, persona_id: str, entity_id: str, name: str) -> None:
    connection.execute(
        """
        insert into wiki_entity(id, persona_id, entity_type, name, normalized_name, metadata_json, created_at, updated_at)
        values(?, ?, 'person', ?, lower(?), '{}', 'now', 'now')
        """,
        (entity_id, persona_id, name, name),
    )


def test_graph_returns_cytoscape_shape_and_respects_persona_scope() -> None:
    client, connection = create_test_client()
    alice = create_persona(client, "alice")
    bob = create_persona(client, "bob")
    insert_entity(connection, alice, "alice-entity", "Alice")
    insert_entity(connection, bob, "bob-entity", "Bob Private")
    connection.commit()

    response = client.get(f"/api/knowledge/graph?persona_id={alice}&scope=personal")

    assert response.status_code == 200
    payload = response.json()
    assert payload["nodes"][0]["data"]["id"] == "alice-entity"
    assert "Bob Private" not in str(payload)
    assert "edges" in payload
    assert payload["truncated"] is False


def test_personal_shared_graph_includes_shared_but_not_private_other_persona_data() -> None:
    client, connection = create_test_client()
    alice = create_persona(client, "alice")
    bob = create_persona(client, "bob")
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('shared-source', ?, 'manual', 'manual', 'shared', 'Bob shared fact.', 'hash-shared', '{}', 'now')
        """,
        (bob,),
    )
    insert_entity(connection, alice, "alice-entity", "Alice")
    insert_entity(connection, bob, "bob-shared-entity", "Bob Shared")
    connection.commit()

    response = client.get(f"/api/knowledge/graph?persona_id={alice}&scope=personal_shared")

    assert response.status_code == 200
    assert "Bob Shared" in str(response.json())
    assert "Bob Private" not in str(response.json())
