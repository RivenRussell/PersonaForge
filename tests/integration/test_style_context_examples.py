import json

from personaforge.services.style_context import build_contextual_style_examples
from tests.helpers import create_test_client


PREVIOUS_COMFORT = "\u4f60\u4eca\u5929\u8fd8\u597d\u5417\uff1f"
REPLY_COMFORT = "\u8fd8\u884c\uff0c\u5c31\u662f\u6709\u70b9\u7d2f\u3002"
NEXT_COMFORT = "\u8981\u4e0d\u8981\u4f11\u606f\u4e00\u4e0b\uff1f"
HELLO = "\u4f60\u597d"
ALICE_REPLY = "\u55ef\uff0c\u6765\u4e86"


def insert_message(
    connection,
    *,
    persona_id: str,
    message_id: str,
    sender_id: str,
    sender_name: str,
    is_target: int,
    content: str,
    conversation_id: str = "c1",
) -> None:
    connection.execute(
        """
        insert into message(
            id, import_job_id, persona_id, source, conversation_id, message_id,
            timestamp, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json
        )
        values(?, null, ?, 'wx-cli', ?, ?, '2026-05-14T00:00:00Z', ?, ?, ?, 'private', ?, 'text', '{}')
        """,
        (
            f"{persona_id}-{message_id}",
            persona_id,
            conversation_id,
            message_id,
            sender_id,
            sender_name,
            is_target,
            content,
        ),
    )


def test_contextual_style_examples_store_prompt_response_shape_and_scenario() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    insert_message(connection, persona_id=persona_id, message_id="m1", sender_id="friend", sender_name="Friend", is_target=0, content=PREVIOUS_COMFORT)
    insert_message(connection, persona_id=persona_id, message_id="m2", sender_id="russell_sender", sender_name="Russell", is_target=1, content=REPLY_COMFORT)
    insert_message(connection, persona_id=persona_id, message_id="m3", sender_id="friend", sender_name="Friend", is_target=0, content=NEXT_COMFORT)
    connection.commit()

    result = build_contextual_style_examples(connection, persona_id=persona_id)

    assert result.created_count == 1
    row = connection.execute("select content, metadata_json from style_example where persona_id = ?", (persona_id,)).fetchone()
    metadata = json.loads(row["metadata_json"])
    assert row["content"] == REPLY_COMFORT
    assert metadata["previous_message"] == PREVIOUS_COMFORT
    assert metadata["target_reply"] == REPLY_COMFORT
    assert metadata["next_message"] == NEXT_COMFORT
    assert metadata["source_message_ids"] == [f"{persona_id}-m1", f"{persona_id}-m2", f"{persona_id}-m3"]
    assert metadata["scenario"] == "comfort"
    assert metadata["reply_length"] == len(REPLY_COMFORT)
    assert metadata["punctuation"] == {"\u3002": 1, "\uff0c": 1}
    assert metadata["sentence_shape"] == {
        "starts_with_interjection": False,
        "ends_with_question": False,
        "has_emoji_like_text": False,
        "line_count": 1,
    }


def test_contextual_style_examples_are_persona_scoped() -> None:
    client, connection = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    insert_message(connection, persona_id=alice, message_id="a1", sender_id="friend", sender_name="Friend", is_target=0, content=HELLO)
    insert_message(connection, persona_id=alice, message_id="a2", sender_id="alice_sender", sender_name="Alice", is_target=1, content=ALICE_REPLY)
    insert_message(connection, persona_id=bob, message_id="b1", sender_id="friend", sender_name="Friend", is_target=0, content=HELLO)
    insert_message(connection, persona_id=bob, message_id="b2", sender_id="bob_sender", sender_name="Bob", is_target=1, content="Bob private style reply")
    connection.commit()

    result = build_contextual_style_examples(connection, persona_id=alice)

    assert result.created_count == 1
    rows = connection.execute("select persona_id, content from style_example order by persona_id").fetchall()
    assert [(row["persona_id"], row["content"]) for row in rows] == [(alice, ALICE_REPLY)]
