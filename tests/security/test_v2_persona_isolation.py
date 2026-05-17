from personaforge.services.chat import get_chat_provider
from tests.helpers import create_test_client


class RecordingProvider:
    provider_type = "mock"

    def __init__(self) -> None:
        self.messages: list[list[dict[str, str]]] = []

    def chat(self, messages: list[dict[str, str]]) -> dict:
        self.messages.append(messages)
        return {"answer": "ok", "metadata": {"provider_type": "mock", "model": "fake"}}


def test_other_persona_private_knowledge_never_leaks_to_api_graph_or_chat_payload() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]

    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('bob-source', ?, 'manual', 'manual', 'private', 'Bob private secret phrase.', 'bob-source', '{}', 'now')
        """,
        (bob,),
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values(
            'claim-bob-secret', ?, 'bob-source', 'fact', 'confirmed', 'Bob private secret phrase.',
            'Bob', 'secret', 'private phrase', 1.0,
            'Bob private secret phrase.', '{}', 'now', 'now'
        )
        """,
        (bob,),
    )
    connection.execute(
        """
        insert into wiki_entity(id, persona_id, entity_type, name, normalized_name, metadata_json, created_at, updated_at)
        values('bob-private-entity', ?, 'topic', 'Bob private secret phrase.', 'bob private secret phrase.', '{}', 'now', 'now')
        """,
        (bob,),
    )
    connection.commit()

    sources = client.get(f"/api/knowledge/sources?persona_id={alice}").text
    graph = client.get(f"/api/knowledge/graph?persona_id={alice}&scope=personal").text
    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": alice, "title": "默认会话", "knowledge_scope": "personal_shared"},
    ).json()
    chat = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "hello", "knowledge_scope": "personal_shared"},
    ).text

    assert "Bob private secret phrase" not in sources
    assert "Bob private secret phrase" not in graph
    assert "Bob private secret phrase" not in chat
    assert "Bob private secret phrase" not in str(provider.messages)
