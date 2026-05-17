import pytest

from tests.helpers import create_test_client


@pytest.mark.performance
def test_large_graph_is_capped_and_marked_truncated() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    for index in range(2_000):
        connection.execute(
            """
            insert into wiki_entity(id, persona_id, entity_type, name, normalized_name, metadata_json, created_at, updated_at)
            values(?, ?, 'topic', ?, ?, '{}', 'now', 'now')
            """,
            (f"entity-{index}", persona_id, f"Topic {index}", f"topic-{index}"),
        )
    connection.commit()

    response = client.get(f"/api/knowledge/graph?persona_id={persona_id}&limit=300")

    assert response.status_code == 200
    assert response.json()["truncated"] is True
    assert len(response.json()["nodes"]) <= 300
