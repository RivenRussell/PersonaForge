import json

from personaforge.services.chat import get_chat_provider
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index
from tests.helpers import create_test_client


HELLO = "\u4f60\u597d"
HI_REPLY = "\u55ef\uff0c\u6765\u4e86\u3002"
FOOD_QUESTION = "\u665a\u4e0a\u5403\u4ec0\u4e48\uff1f"
FOOD_REPLY = "\u968f\u4fbf\u5403\u70b9\u5427\u3002"
SIMILAR_STYLE = "\u76f8\u4f3c\u804a\u5929\u98ce\u683c\u6837\u4f8b"
USER_SAID = "\u7528\u6237\u8bf4\uff1a"
PERSONA_REPLIED = "\u8be5\u4eba\u7269\u56de\u590d\uff1a"
UPLOADED_CHAT_RECORDS = "\u4e0a\u4f20\u804a\u5929\u8bb0\u5f55"
STYLE_TRAITS = "\u8bed\u8a00\u4e60\u60ef\u3001\u8bed\u6c14\u3001\u53e5\u5f0f\u3001\u6807\u70b9\u3001\u56de\u590d\u957f\u5ea6"


class RecordingProvider:
    provider_type = "mock"

    def __init__(self) -> None:
        self.messages: list[list[dict[str, str]]] = []

    def chat(self, messages: list[dict[str, str]]) -> dict:
        self.messages.append(messages)
        return {"answer": "ok", "metadata": {"provider_type": "mock", "model": "fake"}}


def activate_local_provider(connection, *, embedding_model: str = "BAAI/bge-m3") -> None:
    connection.execute(
        """
        insert into model_provider(
            id, provider_type, base_url, api_key, chat_model,
            embedding_provider_type, embedding_base_url, embedding_api_key, embedding_model,
            timeout_seconds, cloud_privacy_confirmed, is_active, created_at, updated_at
        )
        values(
            'provider-local-bge', 'local', 'http://127.0.0.1:11434/v1', null, 'chat-model',
            'local', null, null, ?, 30, 0, 1, 'now', 'now'
        )
        """,
        (embedding_model,),
    )
    connection.commit()


def insert_style_example(connection, *, persona_id: str, example_id: str, content: str, previous_message: str) -> None:
    metadata = {
        "previous_message": previous_message,
        "target_reply": content,
        "next_message": None,
        "source_message_ids": [example_id],
        "scenario": "casual",
        "reply_length": len(content),
        "punctuation": {"\u3002": content.count("\u3002")} if "\u3002" in content else {},
        "sentence_shape": {
            "starts_with_interjection": content.startswith(("\u55ef", "\u54c8\u54c8")),
            "ends_with_question": content.endswith(("?", "\uff1f")),
            "has_emoji_like_text": False,
            "line_count": 1,
        },
    }
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values(?, ?, ?, ?, ?, 'now')
        """,
        (example_id, persona_id, example_id, content, json.dumps(metadata, ensure_ascii=False)),
    )


def assert_provider_payload_contains_similar_uploaded_style(payload: str) -> None:
    assert SIMILAR_STYLE in payload
    assert f"{USER_SAID}{HELLO}" in payload
    assert f"{PERSONA_REPLIED}{HI_REPLY}" in payload
    assert UPLOADED_CHAT_RECORDS in payload
    assert STYLE_TRAITS in payload


def test_chat_payload_prioritizes_similar_uploaded_style_examples() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    insert_style_example(connection, persona_id=persona_id, example_id="style-hi", content=HI_REPLY, previous_message=HELLO)
    insert_style_example(connection, persona_id=persona_id, example_id="style-food", content=FOOD_REPLY, previous_message=FOOD_QUESTION)
    connection.commit()

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": persona_id, "title": "\u9ed8\u8ba4\u4f1a\u8bdd", "knowledge_scope": "personal"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": HELLO},
    )

    assert response.status_code == 200
    assert_provider_payload_contains_similar_uploaded_style(str(provider.messages))
    assert response.json()["model_metadata"]["style_examples_used"] >= 1


def test_chat_payload_does_not_include_other_persona_private_style_examples() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    insert_style_example(connection, persona_id=alice, example_id="alice-style", content=HI_REPLY, previous_message=HELLO)
    insert_style_example(connection, persona_id=bob, example_id="bob-style", content="Bob private style leak.", previous_message=HELLO)
    connection.commit()

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": alice, "title": "\u9ed8\u8ba4\u4f1a\u8bdd", "knowledge_scope": "personal_shared"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": HELLO, "knowledge_scope": "personal_shared"},
    )

    assert response.status_code == 200
    assert "Bob private style leak" not in str(provider.messages)
    assert "Bob private style leak" not in str(response.json())
    assert HI_REPLY in str(provider.messages)


def test_chat_uses_vector_index_for_style_examples_and_confirmed_claims() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    activate_local_provider(connection)
    connection.execute(
        """
        insert into style_profile(id, persona_id, status, profile_json, created_at, updated_at)
        values(
            'style-profile-vector',
            ?,
            'ready',
            '{"average_length":12,"short_reply_ratio":0.5,"common_expressions":["yeah"],"common_endings":["~"],"punctuation":{"~":2},"refusal_examples":[]}',
            'now',
            'now'
        )
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values('style-espresso', ?, 'm-style', 'espresso banter reply: yeah, easy~', '{}', 'now')
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('source-espresso', ?, 'manual', 'manual', 'private', 'Russell likes espresso.', 'source-espresso', '{}', 'now')
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values(
            'claim-espresso', ?, 'source-espresso', 'fact', 'confirmed', 'Russell likes espresso.',
            'Russell', 'likes', 'espresso', 1.0, 'Russell likes espresso.', '{}', 'now', 'now'
        )
        """,
        (persona_id,),
    )
    connection.commit()
    rebuild_vector_index(
        connection,
        persona_id=persona_id,
        embedding_provider=HashingEmbeddingProvider(model="BAAI/bge-m3"),
    )

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": persona_id, "title": "default", "knowledge_scope": "personal"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "espresso", "retrieval_limit": 4},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_metadata"]["retrieval_mode"] == "vector"
    assert payload["model_metadata"]["embedding_model"] == "BAAI/bge-m3"
    assert payload["model_metadata"]["style_examples_used"] >= 1
    assert payload["model_metadata"]["knowledge_items_used"] >= 1
    assert any(citation["source_table"] == "style_example" and citation["scope"] == "style" for citation in payload["citations"])
    assert any(citation["source_table"] == "wiki_claim" for citation in payload["citations"])
    provider_payload = str(provider.messages)
    assert "espresso banter reply" in provider_payload
    assert "Russell likes espresso" in provider_payload


def test_chat_session_requires_persona_id_and_persists_knowledge_scope() -> None:
    client, _ = create_test_client()

    missing = client.post("/api/chat/sessions", json={"title": "默认会话"})
    assert missing.status_code == 422

    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    created = client.post(
        "/api/chat/sessions",
        json={"persona_id": persona_id, "title": "默认会话", "knowledge_scope": "personal_shared"},
    )

    assert created.status_code == 200
    assert created.json()["knowledge_scope"] == "personal_shared"


def test_chat_provider_payload_never_contains_other_persona_private_knowledge() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('alice-source', ?, 'manual', 'manual', 'private', 'Alice personal payload fact.', 'alice-source', '{}', 'now')
        """,
        (alice,),
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values('alice-private', ?, 'alice-source', 'fact', 'confirmed', 'Alice personal payload fact.',
               'Alice', 'fact', 'payload fact', 1.0, 'Alice personal payload fact.', '{}', 'now', 'now')
        """,
        (alice,),
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values('bob-private', ?, null, 'fact', 'confirmed', 'Bob private payload leak.',
               'Bob', 'secret', 'payload leak', 1.0, 'Bob private payload leak.', '{}', 'now', 'now')
        """,
        (bob,),
    )
    connection.commit()

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": alice, "title": "默认会话", "knowledge_scope": "personal_shared"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "hello", "knowledge_scope": "personal_shared"},
    )

    assert response.status_code == 200
    assert "Bob private payload leak" not in str(response.json())
    assert "Bob private payload leak" not in str(provider.messages)
    assert "Alice personal payload fact" in str(provider.messages)


def test_chat_provider_payload_includes_persona_identity_and_style_examples() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    connection.execute(
        """
        insert into style_profile(id, persona_id, status, profile_json, created_at, updated_at)
        values(
            'style-profile-1',
            ?,
            'ready',
            '{"average_length":8,"short_reply_ratio":0.8,"common_expressions":["行吧","哈哈"],"common_endings":["～"],"punctuation":{"～":3},"refusal_examples":[]}',
            'now',
            'now'
        )
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values('style-example-1', ?, 'm1', '行吧，那就这样～', '{}', 'now')
        """,
        (persona_id,),
    )
    connection.commit()

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": persona_id, "title": "默认会话", "knowledge_scope": "personal"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "你现在是什么模型？"},
    )

    assert response.status_code == 200
    provider_payload = str(provider.messages)
    assert "Russell" in provider_payload
    assert "不要自称" in provider_payload
    assert "行吧，那就这样～" in provider_payload
