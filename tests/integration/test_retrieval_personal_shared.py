import json

from personaforge.services.retrieval import (
    HashingEmbeddingProvider,
    rebuild_vector_index,
    retrieve_context,
    retrieve_knowledge_context,
    retrieve_style_examples_for_chat,
)
from tests.helpers import create_test_client


HELLO = "\u4f60\u597d"
HI_REPLY = "\u55ef\uff0c\u6765\u4e86\u3002"
FOOD_QUESTION = "\u665a\u4e0a\u5403\u4ec0\u4e48\uff1f"
FOOD_REPLY = "\u968f\u4fbf\u5403\u70b9\u5427\u3002"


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


def test_retrieval_scope_includes_personal_and_shared_without_private_cross_leak() -> None:
    client, connection = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    rows = [
        ("alice-private", alice, "private", "Alice private coffee fact."),
        ("bob-private", bob, "private", "Bob private tea fact."),
        ("bob-shared", bob, "shared", "Bob shared music fact."),
    ]
    for source_id, persona_id, visibility, text in rows:
        connection.execute(
            """
            insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
            values(?, ?, 'manual', 'manual', ?, ?, ?, '{}', 'now')
            """,
            (source_id, persona_id, visibility, text, source_id),
        )
        connection.execute(
            """
            insert into wiki_claim(
                id, persona_id, source_id, claim_type, status, text,
                subject_text, predicate, object_text, confidence,
                evidence_quote, location_json, created_at, updated_at
            )
            values(?, ?, ?, 'fact', 'confirmed', ?, 'subject', 'predicate', 'object', 1.0, ?, '{}', 'now', 'now')
            """,
            (f"claim-{source_id}", persona_id, source_id, text, text),
        )
    connection.commit()

    personal = retrieve_knowledge_context(connection, persona_id=alice, query="fact", scope="personal")
    personal_shared = retrieve_knowledge_context(connection, persona_id=alice, query="fact", scope="personal_shared")

    assert "Alice private coffee fact" in personal.text
    assert "Bob shared music fact" not in personal.text
    assert "Bob private tea fact" not in personal_shared.text
    assert "Bob shared music fact" in personal_shared.text


def test_vector_context_indexes_confirmed_claims_and_style_examples() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    connection.execute(
        """
        insert into style_example(id, persona_id, message_id, content, metadata_json, created_at)
        values('style-espresso', ?, 'm1', 'espresso style reply', '{}', 'now')
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('source-espresso', ?, 'manual', 'manual', 'private', 'Alice keeps espresso notes.', 'source-espresso', '{}', 'now')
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
            'claim-espresso', ?, 'source-espresso', 'fact', 'confirmed', 'Alice keeps espresso notes.',
            'Alice', 'keeps', 'espresso notes', 1.0, 'Alice keeps espresso notes.', '{}', 'now', 'now'
        )
        """,
        (persona_id,),
    )
    connection.commit()
    provider = HashingEmbeddingProvider(model="BAAI/bge-m3")

    rebuilt = rebuild_vector_index(connection, persona_id=persona_id, embedding_provider=provider)
    retrieved = retrieve_context(
        connection,
        persona_id=persona_id,
        query="espresso",
        embedding_provider=provider,
        limit=10,
    )

    assert rebuilt.indexed_count == 2
    assert retrieved.needs_rebuild is False
    assert {result.source_table for result in retrieved.results} == {"style_example", "wiki_claim"}


def test_retrieve_style_examples_prioritizes_matching_previous_message() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    insert_style_example(connection, persona_id=persona_id, example_id="style-hi", content=HI_REPLY, previous_message=HELLO)
    insert_style_example(connection, persona_id=persona_id, example_id="style-food", content=FOOD_REPLY, previous_message=FOOD_QUESTION)
    connection.commit()

    examples = retrieve_style_examples_for_chat(
        connection,
        persona_id=persona_id,
        query=HELLO,
        limit=2,
    )

    assert [example["source_id"] for example in examples] == ["style-hi", "style-food"]
    assert examples[0]["previous_message"] == HELLO
    assert examples[0]["target_reply"] == HI_REPLY
    assert examples[0]["reply_length"] == len(HI_REPLY)
    assert examples[0]["punctuation"] == {"\u3002": 1}
    assert examples[0]["source_table"] == "style_example"


def test_retrieve_style_examples_is_persona_scoped() -> None:
    client, connection = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    insert_style_example(connection, persona_id=alice, example_id="alice-style", content=HI_REPLY, previous_message=HELLO)
    insert_style_example(connection, persona_id=bob, example_id="bob-style", content="Bob private style leak.", previous_message=HELLO)
    connection.commit()

    examples = retrieve_style_examples_for_chat(
        connection,
        persona_id=alice,
        query=HELLO,
        limit=8,
    )

    assert [example["source_id"] for example in examples] == ["alice-style"]
    assert "Bob private style leak" not in str(examples)
