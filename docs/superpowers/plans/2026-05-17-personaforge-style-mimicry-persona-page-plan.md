# PersonaForge Style Mimicry And Persona Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make uploaded chat records drive persona-specific style mimicry, then reorganize the persona management page so chat import sits under persona management and the right panel shows language traits for the selected persona.

**Architecture:** Keep the current FastAPI, SQLite, React, and Vite architecture. Do not add a database table in this pass; enrich `style_example.metadata_json`, add a provider-free style retrieval boundary, use one prompt assembly boundary for chat payloads, and expose selected-persona style traits through the existing `getStyleProfile(persona_id)` frontend API. Preserve V2 privacy rules: style examples are persona-specific and never shared across personas.

**Tech Stack:** Python 3.12, FastAPI, SQLite, pytest, Pydantic, React, TypeScript, Vite, Vitest, Testing Library.

---

## Current Known Problems

These are the concrete problems observed before this plan was written. Keep this section intact until all linked tasks are implemented and verified.

- Chat replies do not yet convincingly mimic the uploaded chat records. The current payload includes persona identity and some style data, but the generation instruction is still too generic and does not make the uploaded records the primary mimicry source. Fixed by Tasks 2-4.
- `style_example.content` currently stores only the target reply. `metadata_json` stores a small amount of context, but it does not yet consistently expose `target_reply`, reply length, punctuation habits, or sentence shape as first-class fields for prompt assembly and UI display. Fixed by Task 1.
- Style examples are selected mostly by recency or vector index side effects, not by similarity between the current user message and the historical message that triggered the target reply. This means a user saying `你好` may not retrieve the historical `你好 -> target reply` pattern. Fixed by Task 2.
- `assemble_chat_context` exists but the chat route still assembles major parts of the provider payload itself. This splits the prompt contract across `backend/personaforge/services/chat.py` and `backend/personaforge/api/chat.py`, making it easy for baseline and hybrid paths to drift. Fixed by Tasks 3-4.
- The current prompt does not explicitly say that the core job is to imitate the uploaded records' language habits, tone, sentence patterns, punctuation, reply length, and turn-taking. It also does not sufficiently demote generic assistant behavior when style samples exist. Fixed by Task 3.
- Hybrid generation currently formats style examples too weakly in the rewrite stage. It may preserve factual constraints while still losing the concrete `user said -> persona replied` style pattern. Fixed by Task 4.
- Existing tests mainly prove that some persona/style strings appear in the provider payload. They do not yet prove that similar uploaded chat examples are retrieved, that the prompt prioritizes mimicry, or that other personas' private style examples are excluded from the payload. Fixed by Tasks 1-4 and Task 6.
- The persona management UI currently uses the right panel for chat import. The requested layout is left column `人物画像管理` above `聊天记录导入`, with the right panel dedicated to selected-persona language traits. Fixed by Task 5.
- The UI has no dedicated selected-persona language traits panel. Users cannot inspect the same language features that should influence chat generation, such as common expressions, endings, punctuation habits, repeated phrases, and sample replies. Fixed by Task 5.
- Empty and failure states around language traits are not represented in the persona page because the panel does not exist yet. The implementation must handle no selected persona, no style profile, and insufficient data in Chinese without blocking chat import. Fixed by Task 5.

## Scope And Order

Implement in this order:

1. Enrich style examples generated from imported chat records.
2. Retrieve similar style examples for the current user message and feed them into chat prompt assembly.
3. Update hybrid generation so style examples survive both enhanced and fallback paths.
4. Reorganize the persona page UI and add the selected-persona language traits panel.
5. Run focused backend, frontend, privacy, typecheck, and build verification.

This order matters because the UI language-traits panel should display the same style data that chat generation actually uses. Avoid starting with the UI only; that would make the page look better while leaving the core mimicry behavior broken.

## File Map

- Modify `backend/personaforge/services/style_context.py`: build richer context-aware `style_example.metadata_json`.
- Modify `backend/personaforge/services/retrieval.py`: add persona-scoped style example retrieval for chat.
- Modify `backend/personaforge/services/chat.py`: make `assemble_chat_context` the single provider-free chat prompt assembly boundary.
- Modify `backend/personaforge/api/chat.py`: call the new retrieval and assembly boundaries from the chat route.
- Modify `backend/personaforge/services/hybrid_enhancement.py`: preserve style examples in enhanced and fallback generation.
- Modify `tests/integration/test_style_context_examples.py`: cover enriched style metadata and persona isolation.
- Modify `tests/api/test_chat_knowledge_scope.py`: cover similar style example payload use and privacy.
- Modify `tests/api/test_hybrid_chat.py`: cover style examples through hybrid and fallback paths.
- Modify `frontend/src/pages/PersonaPage.tsx`: move import under persona management and add right-side language traits panel.
- Modify `frontend/src/pages/PersonaPage.test.tsx`: cover layout, selected-persona style profile loading, populated states, and empty states.
- Modify `frontend/src/styles.css`: add left-column stack and language trait panel styling.

Do not modify database migrations in this plan. Use the existing `style_example.metadata_json` storage boundary. Do not modify model provider settings. Do not make chat imports automatically become factual knowledge.

## Review Hardening Log

This plan was reviewed and corrected in four `check -> find problems -> fix` rounds before implementation:

| Round | Check | Problems Found | Fix Applied |
| --- | --- | --- | --- |
| 1 | Checked task boundaries and local consistency. | Task 2 added chat route tests but only implemented retrieval, so it could not pass independently. Several steps used uncertain conditional wording and delayed validation. | Moved chat route payload tests to Task 3, made Task 2 a focused retrieval red-green loop, and changed uncertain expected results to concrete pass/fail expectations. |
| 2 | Checked backend contracts against current `retrieval.py`, `api/chat.py`, and existing tests. | The plan risked duplicate imports in `test_retrieval_personal_shared.py`; `style_examples_used` could be overwritten by `_retrieval_metadata`; the new prompt could drop the existing `不要自称` behavior. | Rewrote the retrieval test import instruction, moved `style_examples_used` assignment after retrieval metadata merge, and added the no-self-identification instruction to the new prompt text. |
| 3 | Checked frontend contracts against current `PersonaPage.tsx`, `PersonaPage.test.tsx`, and `api/client.ts`. | Tests did not wait for async language-trait loading; empty-state coverage only used a null profile and did not cover load failure; JSX layout snippet used vague placeholder dots. | Added async `findByText` expectations, added a style-profile failure test, and replaced placeholder dots with explicit instructions to move existing complete card contents unchanged. |
| 4 | Ran final placeholder, command, and acceptance scan. | Found remaining conditional phrasing around migrations and a provider-message-list wording that looked like a placeholder. | Locked the plan to no migration changes and replaced the placeholder-like wording with a precise reference to the existing provider message list construction. |

---

### Task 1: Enrich Contextual Style Examples

**Files:**
- Modify: `backend/personaforge/services/style_context.py`
- Test: `tests/integration/test_style_context_examples.py`

- [ ] **Step 1: Extend the style context metadata tests**

Replace `tests/integration/test_style_context_examples.py` with tests that cover the richer metadata and persona isolation:

```python
import json

from personaforge.services.style_context import build_contextual_style_examples
from tests.helpers import create_test_client


def insert_message(connection, *, persona_id: str, message_id: str, sender_id: str, sender_name: str, is_target: int, content: str, conversation_id: str = "c1") -> None:
    connection.execute(
        """
        insert into message(
            id, import_job_id, persona_id, source, conversation_id, message_id,
            timestamp, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json
        )
        values(?, null, ?, 'wx-cli', ?, ?, '2026-05-14T00:00:00Z', ?, ?, ?, 'private', ?, 'text', '{}')
        """,
        (f"{persona_id}-{message_id}", persona_id, conversation_id, message_id, sender_id, sender_name, is_target, content),
    )


def test_contextual_style_examples_store_prompt_response_shape_and_scenario() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    insert_message(connection, persona_id=persona_id, message_id="m1", sender_id="friend", sender_name="Friend", is_target=0, content="你今天还好吗？")
    insert_message(connection, persona_id=persona_id, message_id="m2", sender_id="russell_sender", sender_name="Russell", is_target=1, content="还行，就是有点累。")
    insert_message(connection, persona_id=persona_id, message_id="m3", sender_id="friend", sender_name="Friend", is_target=0, content="要不要休息一下")
    connection.commit()

    result = build_contextual_style_examples(connection, persona_id=persona_id)

    assert result.created_count == 1
    row = connection.execute("select content, metadata_json from style_example where persona_id = ?", (persona_id,)).fetchone()
    metadata = json.loads(row["metadata_json"])
    assert row["content"] == "还行，就是有点累。"
    assert metadata["previous_message"] == "你今天还好吗？"
    assert metadata["target_reply"] == "还行，就是有点累。"
    assert metadata["next_message"] == "要不要休息一下"
    assert metadata["source_message_ids"] == [f"{persona_id}-m1", f"{persona_id}-m2", f"{persona_id}-m3"]
    assert metadata["scenario"] == "comfort"
    assert metadata["reply_length"] == len("还行，就是有点累。")
    assert metadata["punctuation"] == {"。": 1, "，": 1}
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
    insert_message(connection, persona_id=alice, message_id="a1", sender_id="friend", sender_name="Friend", is_target=0, content="你好")
    insert_message(connection, persona_id=alice, message_id="a2", sender_id="alice_sender", sender_name="Alice", is_target=1, content="嗯，来了")
    insert_message(connection, persona_id=bob, message_id="b1", sender_id="friend", sender_name="Friend", is_target=0, content="你好")
    insert_message(connection, persona_id=bob, message_id="b2", sender_id="bob_sender", sender_name="Bob", is_target=1, content="Bob private style reply")
    connection.commit()

    result = build_contextual_style_examples(connection, persona_id=alice)

    assert result.created_count == 1
    rows = connection.execute("select persona_id, content from style_example order by persona_id").fetchall()
    assert [(row["persona_id"], row["content"]) for row in rows] == [(alice, "嗯，来了")]
```

- [ ] **Step 2: Run the focused test and confirm failure**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/integration/test_style_context_examples.py -v
```

Expected: fail because `target_reply`, `reply_length`, `punctuation`, and `sentence_shape` are not all present in `metadata_json`, and `scenario` may not classify the sample as `comfort`.

- [ ] **Step 3: Implement enriched style metadata**

Update `backend/personaforge/services/style_context.py` minimally:

```python
_PUNCTUATION_MARKS = ("。", "，", "？", "！", "～", "~", "…", ".", ",", "?", "!")


def _punctuation_counts(content: str) -> dict[str, int]:
    return {mark: count for mark in _PUNCTUATION_MARKS if (count := content.count(mark))}


def _sentence_shape(content: str) -> dict[str, object]:
    stripped = content.strip()
    return {
        "starts_with_interjection": stripped.startswith(("嗯", "呃", "诶", "欸", "啊", "哦", "哈哈")),
        "ends_with_question": stripped.endswith(("?", "？")),
        "has_emoji_like_text": any(token in stripped for token in ("[", "]", "😂", "🤣", "…")),
        "line_count": max(1, stripped.count("\n") + 1) if stripped else 0,
    }
```

In `build_contextual_style_examples`, add:

```python
response_content = str(message["content"])
metadata = {
    "previous_message": None if previous_message is None else str(previous_message["content"]),
    "target_reply": response_content,
    "next_message": None if next_message is None else str(next_message["content"]),
    "source_message_ids": [
        str(row["id"])
        for row in (previous_message, message, next_message)
        if row is not None
    ],
    "scenario": _scenario_label(
        previous_content=None if previous_message is None else str(previous_message["content"]),
        response_content=response_content,
        next_content=None if next_message is None else str(next_message["content"]),
    ),
    "reply_length": len(response_content),
    "punctuation": _punctuation_counts(response_content),
    "sentence_shape": _sentence_shape(response_content),
}
```

Also update `_scenario_label` so the Chinese tokens are real UTF-8 strings and the test sample maps to `comfort`:

```python
if any(token in combined for token in ("累", "休息", "还好吗", "难过", "抱抱", "辛苦")):
    return "comfort"
if any(token in combined for token in ("哈哈", "笑死", "玩笑", "hh", "lol")):
    return "banter"
if any(token in combined for token in ("不行", "不能", "不要", "没空", "拒绝")):
    return "refusal"
if any(token in combined for token in ("因为", "所以", "解释", "原因", "怎么")):
    return "explanation"
```

- [ ] **Step 4: Run the focused test and confirm pass**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/integration/test_style_context_examples.py -v
```

Expected: both tests pass.

---

### Task 2: Retrieve Similar Persona Style Examples For Chat

**Files:**
- Modify: `backend/personaforge/services/retrieval.py`
- Test: `tests/integration/test_retrieval_personal_shared.py`

- [ ] **Step 1: Add focused style example retrieval tests**

Update the top of `tests/integration/test_retrieval_personal_shared.py` exactly like this, then append the helper and two tests below the existing tests:

```python
import json

from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index, retrieve_context, retrieve_knowledge_context, retrieve_style_examples_for_chat


def insert_style_example(connection, *, persona_id: str, example_id: str, content: str, previous_message: str) -> None:
    metadata = {
        "previous_message": previous_message,
        "target_reply": content,
        "next_message": None,
        "source_message_ids": [example_id],
        "scenario": "casual",
        "reply_length": len(content),
        "punctuation": {"。": content.count("。")} if "。" in content else {},
        "sentence_shape": {
            "starts_with_interjection": content.startswith(("嗯", "哈哈")),
            "ends_with_question": content.endswith(("?", "？")),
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


def test_retrieve_style_examples_prioritizes_matching_previous_message() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    insert_style_example(connection, persona_id=persona_id, example_id="style-hi", content="嗯，来了。", previous_message="你好")
    insert_style_example(connection, persona_id=persona_id, example_id="style-food", content="随便吃点吧。", previous_message="晚上吃什么")
    connection.commit()

    examples = retrieve_style_examples_for_chat(
        connection,
        persona_id=persona_id,
        query="你好",
        limit=2,
    )

    assert [example["source_id"] for example in examples] == ["style-hi", "style-food"]
    assert examples[0]["previous_message"] == "你好"
    assert examples[0]["target_reply"] == "嗯，来了。"
    assert examples[0]["reply_length"] == len("嗯，来了。")
    assert examples[0]["punctuation"] == {"。": 1}
    assert examples[0]["source_table"] == "style_example"


def test_retrieve_style_examples_is_persona_scoped() -> None:
    client, connection = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    insert_style_example(connection, persona_id=alice, example_id="alice-style", content="嗯，来了。", previous_message="你好")
    insert_style_example(connection, persona_id=bob, example_id="bob-style", content="Bob private style leak.", previous_message="你好")
    connection.commit()

    examples = retrieve_style_examples_for_chat(
        connection,
        persona_id=alice,
        query="你好",
        limit=8,
    )

    assert [example["source_id"] for example in examples] == ["alice-style"]
    assert "Bob private style leak" not in str(examples)
```

- [ ] **Step 2: Run the focused test and confirm failure**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/integration/test_retrieval_personal_shared.py::test_retrieve_style_examples_prioritizes_matching_previous_message tests/integration/test_retrieval_personal_shared.py::test_retrieve_style_examples_is_persona_scoped -v
```

Expected: fail because `retrieve_style_examples_for_chat` does not exist yet.

- [ ] **Step 3: Add style example retrieval boundary**

In `backend/personaforge/services/retrieval.py`, add:

```python
def retrieve_style_examples_for_chat(
    connection: sqlite3.Connection,
    *,
    persona_id: str,
    query: str,
    limit: int = 8,
) -> list[dict]:
    rows = connection.execute(
        """
        select id, content, metadata_json, created_at
        from style_example
        where persona_id = ?
        order by created_at desc, id desc
        limit 200
        """,
        (persona_id,),
    ).fetchall()
    query_tokens = _style_tokens(query)
    scored: list[tuple[float, dict]] = []
    for row in rows:
        metadata = _safe_json_object(row["metadata_json"])
        previous_message = str(metadata.get("previous_message") or "")
        target_reply = str(metadata.get("target_reply") or row["content"] or "")
        score = _style_similarity_score(query_tokens, query, previous_message, target_reply)
        scored.append(
            (
                score,
                {
                    "source_table": "style_example",
                    "source_id": str(row["id"]),
                    "content": str(row["content"]),
                    "previous_message": previous_message,
                    "target_reply": target_reply,
                    "scenario": metadata.get("scenario"),
                    "reply_length": metadata.get("reply_length"),
                    "punctuation": metadata.get("punctuation") if isinstance(metadata.get("punctuation"), dict) else {},
                    "sentence_shape": metadata.get("sentence_shape") if isinstance(metadata.get("sentence_shape"), dict) else {},
                    "score": score,
                },
            )
        )
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item for _, item in scored[:limit]]


def _safe_json_object(value: object) -> dict:
    try:
        parsed = json.loads(str(value or "{}"))
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _style_tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w\u4e00-\u9fff]+", text.lower()))


def _style_similarity_score(query_tokens: set[str], query: str, previous_message: str, target_reply: str) -> float:
    previous_tokens = _style_tokens(previous_message)
    target_tokens = _style_tokens(target_reply)
    score = 0.0
    if previous_message and query.strip() == previous_message.strip():
        score += 3.0
    if query_tokens and previous_tokens:
        score += len(query_tokens & previous_tokens) / max(len(query_tokens), 1)
    if query_tokens and target_tokens:
        score += 0.25 * len(query_tokens & target_tokens) / max(len(query_tokens), 1)
    return score
```

- [ ] **Step 4: Run style retrieval tests and confirm pass**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/integration/test_retrieval_personal_shared.py::test_retrieve_style_examples_prioritizes_matching_previous_message tests/integration/test_retrieval_personal_shared.py::test_retrieve_style_examples_is_persona_scoped -v
```

Expected: both tests pass.

---

### Task 3: Use Style Examples In Provider-Free Chat Assembly

**Files:**
- Modify: `backend/personaforge/services/chat.py`
- Modify: `backend/personaforge/api/chat.py`
- Test: `tests/api/test_chat_knowledge_scope.py`
- Test: `tests/api/test_hybrid_chat.py`
- Test: `tests/performance/test_chat_latency.py`

- [ ] **Step 1: Strengthen assembly and chat payload tests**

In `tests/api/test_hybrid_chat.py`, update `test_assemble_chat_context_baseline_is_provider_free` so it checks the new prompt shape:

```python
def test_assemble_chat_context_baseline_is_provider_free() -> None:
    context = assemble_chat_context(
        persona_name="Russell",
        user_message="你好",
        wiki_claims=[],
        style_examples=[
            {
                "previous_message": "你好",
                "target_reply": "嗯，来了。",
                "scenario": "casual",
                "reply_length": 5,
                "punctuation": {"。": 1},
            }
        ],
        recent_messages=[],
        context_mode="privacy",
    )

    payload = str(context.messages)
    assert context.user_message == "你好"
    assert context.messages[-1]["content"] == "你好"
    assert "当前模拟对象：Russell" in payload
    assert "相似聊天风格样例" in payload
    assert "用户说：你好" in payload
    assert "该人物回复：嗯，来了。" in payload
    assert "语言习惯、语气、句式、标点、回复长度" in payload
```

Update `tests/performance/test_chat_latency.py` to pass the new required arguments:

```python
context = assemble_chat_context(
    persona_name="Alice",
    user_message="hello",
    wiki_claims=[],
    style_examples=[],
    recent_messages=[],
    context_mode="privacy",
)
```

Append these tests to `tests/api/test_chat_knowledge_scope.py`:

```python
import json


def insert_style_example(connection, *, persona_id: str, example_id: str, content: str, previous_message: str) -> None:
    metadata = {
        "previous_message": previous_message,
        "target_reply": content,
        "next_message": None,
        "source_message_ids": [example_id],
        "scenario": "casual",
        "reply_length": len(content),
        "punctuation": {"。": content.count("。")} if "。" in content else {},
        "sentence_shape": {
            "starts_with_interjection": content.startswith(("嗯", "哈哈")),
            "ends_with_question": content.endswith(("?", "？")),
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


def test_chat_payload_prioritizes_similar_uploaded_style_examples() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    persona_id = client.post("/api/personas", json={"label": "russell", "display_name": "Russell"}).json()["persona_id"]
    insert_style_example(connection, persona_id=persona_id, example_id="style-hi", content="嗯，来了。", previous_message="你好")
    insert_style_example(connection, persona_id=persona_id, example_id="style-food", content="随便吃点吧。", previous_message="晚上吃什么")
    connection.commit()

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": persona_id, "title": "默认会话", "knowledge_scope": "personal"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "你好"},
    )

    assert response.status_code == 200
    payload = str(provider.messages)
    assert "相似聊天风格样例" in payload
    assert "用户说：你好" in payload
    assert "该人物回复：嗯，来了。" in payload
    assert "上传聊天记录" in payload
    assert "语言习惯、语气、句式、标点、回复长度" in payload
    assert response.json()["model_metadata"]["style_examples_used"] >= 1


def test_chat_payload_does_not_include_other_persona_private_style_examples() -> None:
    client, connection = create_test_client()
    provider = RecordingProvider()
    client.app.dependency_overrides[get_chat_provider] = lambda: provider
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    insert_style_example(connection, persona_id=alice, example_id="alice-style", content="嗯，来了。", previous_message="你好")
    insert_style_example(connection, persona_id=bob, example_id="bob-style", content="Bob private style leak.", previous_message="你好")
    connection.commit()

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": alice, "title": "默认会话", "knowledge_scope": "personal_shared"},
    ).json()
    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "你好", "knowledge_scope": "personal_shared"},
    )

    assert response.status_code == 200
    assert "Bob private style leak" not in str(provider.messages)
    assert "Bob private style leak" not in str(response.json())
    assert "嗯，来了。" in str(provider.messages)
```

- [ ] **Step 2: Run assembly tests and confirm failure**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api/test_hybrid_chat.py::test_assemble_chat_context_baseline_is_provider_free tests/api/test_chat_knowledge_scope.py::test_chat_payload_prioritizes_similar_uploaded_style_examples tests/api/test_chat_knowledge_scope.py::test_chat_payload_does_not_include_other_persona_private_style_examples tests/performance/test_chat_latency.py -v
```

Expected: fail because `assemble_chat_context` does not accept `persona_name` or `context_mode`, does not format style examples as required, and the chat route does not call the new style retrieval boundary.

- [ ] **Step 3: Update `AssembledChatContext` and `assemble_chat_context`**

In `backend/personaforge/services/chat.py`, change `assemble_chat_context` to:

```python
def assemble_chat_context(
    *,
    persona_name: str,
    user_message: str,
    wiki_claims: list[dict],
    style_examples: list[dict],
    recent_messages: list[dict[str, str]],
    context_mode: str = "privacy",
) -> AssembledChatContext:
    context_instruction = (
        "增强上下文模式：可以参考更多检索片段和最近对话，但不要把它们当作完整聊天记录。"
        if context_mode == "enhanced"
        else "隐私优先模式：只使用有限检索片段、相似风格样例和最近对话。"
    )
    lines = [
        "这是 PersonaForge 的 AI 模拟对话，不是真实本人。",
        f"当前模拟对象：{persona_name}",
        context_instruction,
        "核心任务：模仿该人物上传聊天记录中的语言习惯、语气、句式、标点、回复长度和接话方式。",
        "优先参考相似聊天风格样例；不要输出通用客服式寒暄；不要自称 OpenAI、DeepSeek、语言模型或原生 AI 助手；不要编造没有来源支撑的确定事实。",
        "当用户询问模型身份时，说明这是 PersonaForge 的 AI 模拟，并继续保持该人物的说话边界。",
        _format_style_examples(style_examples),
        _format_knowledge_claims(wiki_claims),
    ]
    messages = [
        {"role": "system", "content": "\n".join(line for line in lines if line)},
        *recent_messages,
        {"role": "user", "content": user_message},
    ]
    return AssembledChatContext(user_message=user_message, messages=messages)
```

Add helpers in the same file:

```python
def _format_style_examples(style_examples: list[dict]) -> str:
    if not style_examples:
        return "相似聊天风格样例：暂无。样例不足时降低模仿强度，不要假装已经学到充分风格。"
    lines = ["相似聊天风格样例:"]
    for index, example in enumerate(style_examples[:8], start=1):
        previous = str(example.get("previous_message") or "").strip()
        reply = str(example.get("target_reply") or example.get("content") or "").strip()
        scenario = example.get("scenario")
        reply_length = example.get("reply_length")
        punctuation = example.get("punctuation")
        lines.append(f"{index}. 用户说：{previous}")
        lines.append(f"   该人物回复：{reply}")
        details = []
        if scenario:
            details.append(f"场景={scenario}")
        if reply_length is not None:
            details.append(f"长度={reply_length}")
        if isinstance(punctuation, dict) and punctuation:
            details.append(f"标点={json.dumps(punctuation, ensure_ascii=False)}")
        if details:
            lines.append("   特征：" + "；".join(details))
    return "\n".join(lines)


def _format_knowledge_claims(wiki_claims: list[dict]) -> str:
    snippets = [str(claim.get("text") or claim.get("quote") or "").strip() for claim in wiki_claims]
    snippets = [snippet for snippet in snippets if snippet]
    if not snippets:
        return "知识片段：暂无。"
    return "知识片段:\n" + "\n".join(snippets[:12])
```

Add `import json` at the top of `backend/personaforge/services/chat.py`.

- [ ] **Step 4: Wire retrieval and assembly into the chat route**

In `backend/personaforge/api/chat.py`, import:

```python
from personaforge.services.chat import assemble_chat_context
from personaforge.services.retrieval import retrieve_style_examples_for_chat
```

Replace the existing manual `provider_messages` list construction in `send_chat_message` with:

```python
style_examples = retrieve_style_examples_for_chat(
    connection,
    persona_id=str(persona_id),
    query=request.content,
    limit=8,
)
assembled_context = assemble_chat_context(
    persona_name=_persona_display_name(connection, persona_id),
    user_message=request.content,
    wiki_claims=citations,
    style_examples=style_examples,
    recent_messages=_recent_history(connection, session_id, limit=history_limit),
    context_mode=request.context_mode,
)
provider_messages = assembled_context.messages
```

Update hybrid call to pass the retrieved style examples:

```python
style_examples=style_examples,
base_messages=provider_messages[:-1],
```

Update metadata after `metadata.update(_retrieval_metadata(chat_context))` so the new style example count cannot be overwritten by the older citation-derived count:

```python
metadata.update(_retrieval_metadata(chat_context))
metadata["style_examples_used"] = len(style_examples)
```

After this edit, remove `_system_prompt`, `_style_summary`, `_style_examples`, `_style_examples_for_generation`, `_profile_list`, `_unique_prompt_values`, `_retrieved_style_examples`, and `_citation_snippets` from `backend/personaforge/api/chat.py`; they are replaced by `assemble_chat_context`. Keep `_persona_display_name`, `_recent_history`, `_retrieval_metadata`, and provider helpers.

- [ ] **Step 5: Run chat and assembly tests**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api/test_chat_knowledge_scope.py tests/api/test_hybrid_chat.py tests/performance/test_chat_latency.py -v
```

Expected: all pass.

---

### Task 4: Preserve Style Examples In Hybrid Generation

**Files:**
- Modify: `backend/personaforge/services/hybrid_enhancement.py`
- Test: `tests/api/test_hybrid_chat.py`

- [ ] **Step 1: Strengthen hybrid style tests**

Append to `tests/api/test_hybrid_chat.py`:

```python
def test_hybrid_generation_rewrite_stage_includes_style_examples() -> None:
    provider = RecordingProvider()
    enhancer = HybridEnhancer(enabled=True)

    result = run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message="你好",
        retrieved_candidates=[],
        style_examples=[
            {
                "previous_message": "你好",
                "target_reply": "嗯，来了。",
                "reply_length": 5,
                "punctuation": {"。": 1},
            }
        ],
        base_messages=[{"role": "system", "content": "当前模拟对象：Russell。"}],
    )

    assert result.answer == "answer-2"
    assert len(provider.calls) == 2
    assert "用户说：你好" in str(provider.calls[1])
    assert "该人物回复：嗯，来了。" in str(provider.calls[1])
    assert "不得新增事实" in str(provider.calls[1])


def test_hybrid_fallback_preserves_assembled_style_prompt() -> None:
    provider = RecordingProvider()
    enhancer = HybridEnhancer(enabled=True, force_failure_for_tests=True)

    run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message="你好",
        retrieved_candidates=[],
        style_examples=[{"previous_message": "你好", "target_reply": "嗯，来了。"}],
        base_messages=[{"role": "system", "content": "相似聊天风格样例:\n用户说：你好\n该人物回复：嗯，来了。"}],
    )

    assert len(provider.calls) == 1
    assert "相似聊天风格样例" in str(provider.calls[0])
    assert "嗯，来了。" in str(provider.calls[0])
```

- [ ] **Step 2: Run hybrid tests and confirm failure**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api/test_hybrid_chat.py -v
```

Expected: fail because `run_hybrid_generation` currently formats style examples as raw content only and does not preserve previous-message context in the rewrite stage.

- [ ] **Step 3: Format hybrid style examples with context**

In `backend/personaforge/services/hybrid_enhancement.py`, add:

```python
def _style_example_text(style_examples: list[dict]) -> str:
    if not style_examples:
        return "相似聊天风格样例：暂无。"
    lines = ["相似聊天风格样例:"]
    for index, example in enumerate(style_examples[:8], start=1):
        previous = str(example.get("previous_message") or "").strip()
        reply = str(example.get("target_reply") or example.get("content") or example.get("text") or "").strip()
        lines.append(f"{index}. 用户说：{previous}")
        lines.append(f"   该人物回复：{reply}")
    return "\n".join(lines)
```

In `rewrite_messages`, replace the raw style example spread with:

```python
_style_example_text(style_examples),
```

Also update the rewrite system content to:

```python
"按相似聊天风格样例改写草稿；模仿语言习惯、语气、句式、标点和回复长度；不得新增事实。"
```

- [ ] **Step 4: Run hybrid tests**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api/test_hybrid_chat.py -v
```

Expected: pass.

---

### Task 5: Reorganize Persona Page And Add Language Traits Panel

**Files:**
- Modify: `frontend/src/pages/PersonaPage.tsx`
- Modify: `frontend/src/styles.css`
- Test: `frontend/src/pages/PersonaPage.test.tsx`

- [ ] **Step 1: Update frontend tests for the new layout and language traits**

Modify `frontend/src/pages/PersonaPage.test.tsx`:

1. Import `type StyleProfile`:

```typescript
import type { PersonaView, StyleProfile } from "../api/client";
```

2. Add a base style profile:

```typescript
const baseStyleProfile: StyleProfile = {
  status: "ready",
  message_count: 8,
  average_length: 6.5,
  short_reply_ratio: 0.75,
  punctuation: { "。": 3, "～": 2 },
  common_endings: ["。", "～"],
  common_expressions: ["嗯", "行吧"],
  top_repeated_phrases: ["哈哈"],
  refusal_examples: ["不太行"],
  examples: [
    { id: "style-1", message_id: "m1", content: "嗯，来了。" },
    { id: "style-2", message_id: "m2", content: "行吧～" }
  ]
};
```

3. Extend `makeApi`:

```typescript
function makeApi(personas = basePersonas, styleProfile: StyleProfile | null = baseStyleProfile) {
  return {
    listPersonas: vi.fn(async () => ({ personas })),
    createPersona: vi.fn(async () => ({ persona_id: "p3" })),
    updatePersona: vi.fn(async () => undefined),
    deletePersonaById: vi.fn(async () => ({
      deleted: true,
      counts: {
        persona_alias: 2,
        message: 8,
        wiki_source: 3
      }
    })),
    listPersonaAliases: vi.fn(async () => ({ aliases: [] })),
    getStyleProfile: vi.fn(async () => styleProfile)
  };
}
```

4. Replace the first layout test with:

```typescript
it("places chat import below persona management and shows language traits on the right", async () => {
  render(<PersonaPage api={makeApi()} />);

  const page = await screen.findByTestId("persona-page-container");
  expect(page).toHaveClass("persona-page-container");

  const leftColumn = screen.getByTestId("persona-left-column");
  expect(within(leftColumn).getByTestId("persona-list-panel")).toBeInTheDocument();
  expect(within(leftColumn).getByTestId("persona-import-panel")).toBeInTheDocument();
  expect(within(leftColumn).getByRole("heading", { name: "人物画像管理" })).toBeInTheDocument();
  expect(within(leftColumn).getByRole("heading", { name: "聊天记录导入" })).toBeInTheDocument();

  const languagePanel = screen.getByTestId("persona-language-panel");
  expect(within(languagePanel).getByRole("heading", { name: "语言特征" })).toBeInTheDocument();
  expect(await within(languagePanel).findByText("常用表达")).toBeInTheDocument();
  expect(within(languagePanel).getByText("嗯")).toBeInTheDocument();
  expect(within(languagePanel).getByText("行吧")).toBeInTheDocument();
  expect(within(languagePanel).getByText("嗯，来了。")).toBeInTheDocument();
});
```

5. Add selected-persona loading test:

```typescript
it("loads language traits for the selected persona", async () => {
  const api = makeApi();
  render(<PersonaPage api={api} />);

  await screen.findByTestId("persona-list-item-p1");
  await waitFor(() => expect(api.getStyleProfile).toHaveBeenCalledWith("p1"));

  await userEvent.click(screen.getByTestId("persona-list-item-p2"));
  await waitFor(() => expect(api.getStyleProfile).toHaveBeenCalledWith("p2"));
});
```

6. Add empty state test:

```typescript
it("shows a Chinese empty state when the selected persona has no language traits", async () => {
  render(<PersonaPage api={makeApi(basePersonas, null)} />);

  const languagePanel = await screen.findByTestId("persona-language-panel");
  expect(await within(languagePanel).findByText("暂无语言特征")).toBeInTheDocument();
  expect(within(languagePanel).getByText("导入聊天记录并重建风格画像后，这里会显示语言习惯、标点和样例。")).toBeInTheDocument();
});
```

7. Add API failure empty state test:

```typescript
it("shows the language traits empty state when loading the style profile fails", async () => {
  const api = makeApi();
  api.getStyleProfile.mockRejectedValueOnce(new Error("not found"));

  render(<PersonaPage api={api} />);

  const languagePanel = await screen.findByTestId("persona-language-panel");
  expect(await within(languagePanel).findByText("暂无语言特征")).toBeInTheDocument();
});
```

- [ ] **Step 2: Run PersonaPage test and confirm failure**

Run:

```powershell
cd frontend
npm run test -- PersonaPage.test.tsx
```

Expected: fail because `getStyleProfile` is not part of `PersonaPageApi`, left column test ids do not exist, and language panel is not implemented.

- [ ] **Step 3: Update PersonaPage API and state**

In `frontend/src/pages/PersonaPage.tsx`, import:

```typescript
getStyleProfile,
type StyleProfile
```

Extend `PersonaPageApi`:

```typescript
getStyleProfile: (personaId: string) => Promise<StyleProfile | null>;
```

Extend `realApi`:

```typescript
getStyleProfile
```

Add state:

```typescript
const [styleProfile, setStyleProfile] = useState<StyleProfile | null>(null);
const [styleProfileMissing, setStyleProfileMissing] = useState(false);
```

Add effect:

```typescript
useEffect(() => {
  if (!selectedPersona) {
    setStyleProfile(null);
    setStyleProfileMissing(true);
    return;
  }
  let cancelled = false;
  setStyleProfileMissing(false);
  api
    .getStyleProfile(selectedPersona.id)
    .then((profile) => {
      if (!cancelled) {
        setStyleProfile(profile);
        setStyleProfileMissing(profile === null);
      }
    })
    .catch(() => {
      if (!cancelled) {
        setStyleProfile(null);
        setStyleProfileMissing(true);
      }
    });
  return () => {
    cancelled = true;
  };
}, [api, selectedPersona?.id]);
```

- [ ] **Step 4: Reorganize JSX layout**

Change the main layout to:

```tsx
<div className="persona-panels-grid">
  <div className="persona-left-column" data-testid="persona-left-column">
    <Card className="persona-list-panel" data-testid="persona-list-panel">
      {/* Move the existing complete persona list CardHeader and CardContent here unchanged. */}
    </Card>

    <Card className="persona-import-panel" data-testid="persona-import-panel">
      {/* Move the existing complete chat import CardHeader and CardContent here unchanged. */}
    </Card>
  </div>

  <LanguageTraitsPanel
    persona={selectedPersona}
    profile={styleProfile}
    missing={styleProfileMissing}
  />
</div>
```

Add component in the same file:

```tsx
function LanguageTraitsPanel({
  persona,
  profile,
  missing
}: {
  persona: PersonaView | null;
  profile: StyleProfile | null;
  missing: boolean;
}) {
  return (
    <Card className="persona-language-panel" data-testid="persona-language-panel">
      <CardHeader>
        <CardTitle>语言特征</CardTitle>
      </CardHeader>
      <CardContent>
        {!persona ? (
          <div className="empty-state">
            <p>请先选择人物画像。</p>
          </div>
        ) : missing || !profile ? (
          <div className="empty-state">
            <p>暂无语言特征</p>
            <p className="muted">导入聊天记录并重建风格画像后，这里会显示语言习惯、标点和样例。</p>
          </div>
        ) : (
          <div className="language-traits-grid">
            <div className="language-metric-grid">
              <Metric label="消息数" value={`${profile.message_count}`} />
              <Metric label="平均回复长度" value={`${profile.average_length}`} />
              <Metric label="短回复比例" value={`${Math.round(profile.short_reply_ratio * 100)}%`} />
            </div>
            <TokenSection title="常用表达" values={profile.common_expressions} />
            <TokenSection title="常见句尾" values={profile.common_endings} />
            <KeyValueSection title="标点习惯" values={profile.punctuation} />
            <TokenSection title="高频重复短语" values={profile.top_repeated_phrases} />
            <TokenSection title="拒绝/边界表达" values={profile.refusal_examples} />
            <div className="language-example-list">
              <h3>风格样例</h3>
              {profile.examples.length === 0 ? <p className="muted">暂无样例。</p> : null}
              {profile.examples.slice(0, 6).map((example) => (
                <blockquote key={example.id}>{example.content}</blockquote>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}


function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="language-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}


function TokenSection({ title, values }: { title: string; values: string[] }) {
  return (
    <section className="language-section">
      <h3>{title}</h3>
      {values.length === 0 ? <p className="muted">暂无。</p> : null}
      <div className="token-list">
        {values.map((value) => (
          <Badge key={value} variant="secondary">{value}</Badge>
        ))}
      </div>
    </section>
  );
}


function KeyValueSection({ title, values }: { title: string; values: Record<string, number> }) {
  const entries = Object.entries(values);
  return (
    <section className="language-section">
      <h3>{title}</h3>
      {entries.length === 0 ? <p className="muted">暂无。</p> : null}
      <div className="token-list">
        {entries.map(([mark, count]) => (
          <Badge key={mark} variant="outline">{mark} × {count}</Badge>
        ))}
      </div>
    </section>
  );
}
```

- [ ] **Step 5: Add CSS for the new layout**

In `frontend/src/styles.css`, update persona layout:

```css
.persona-panels-grid {
  display: grid;
  grid-template-columns: minmax(18rem, 1fr) minmax(24rem, 1.5fr);
  gap: 1.25rem;
  align-items: start;
}

.persona-left-column {
  display: grid;
  gap: 1.25rem;
  min-width: 0;
}

.persona-list-panel,
.persona-import-panel,
.persona-language-panel {
  min-width: 0;
}

.persona-language-panel {
  min-height: 34rem;
}

.language-traits-grid {
  display: grid;
  gap: 1rem;
}

.language-metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem;
}

.language-metric {
  display: grid;
  gap: 0.25rem;
  border: 1px solid var(--border);
  border-radius: 0.625rem;
  background: color-mix(in srgb, var(--card) 88%, var(--muted));
  padding: 0.875rem;
}

.language-metric span {
  color: var(--muted-foreground);
  font-size: 0.75rem;
  font-weight: 700;
}

.language-metric strong {
  font-size: 1.2rem;
}

.language-section {
  display: grid;
  gap: 0.625rem;
  min-width: 0;
}

.language-section h3,
.language-example-list h3 {
  margin: 0;
  font-size: 0.95rem;
}

.language-example-list {
  display: grid;
  gap: 0.625rem;
}

.language-example-list blockquote {
  margin: 0;
  border-left: 3px solid var(--border);
  color: var(--foreground);
  background: color-mix(in srgb, var(--card) 82%, var(--muted));
  border-radius: 0.5rem;
  padding: 0.75rem 0.875rem;
  overflow-wrap: anywhere;
}
```

In the mobile media query, ensure `.persona-panels-grid` remains `grid-template-columns: 1fr;`; no separate mobile override is needed if it already includes `.persona-panels-grid`.

- [ ] **Step 6: Run frontend focused tests**

Run:

```powershell
cd frontend
npm run test -- PersonaPage.test.tsx PersonaImportSection.test.tsx
```

Expected: pass.

---

### Task 6: Focused Integration And Privacy Verification

**Files:**
- No production changes expected.
- Do not edit tests in this task. Verification failures must be routed back to the task that owns the failing behavior; fix production code or the earlier task's test snippet there.

- [ ] **Step 1: Run backend focused tests**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/integration/test_style_context_examples.py -v
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api/test_chat_knowledge_scope.py -v
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api/test_hybrid_chat.py -v
```

Expected: all pass.

- [ ] **Step 2: Run privacy isolation tests**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/security/test_v2_persona_isolation.py tests/security/test_privacy_guards.py -v
```

Expected: pass. A failure mentioning style examples in another persona's payload means Task 2 retrieval scoping or Task 3 chat assembly is wrong; return to that task and fix the production code before continuing.

- [ ] **Step 3: Run frontend tests, typecheck, and build**

Run:

```powershell
cd frontend
npm run test -- PersonaPage.test.tsx PersonaImportSection.test.tsx ChatScope.test.tsx
npm run typecheck
npm run build
```

Expected: all pass.

- [ ] **Step 4: Run broader backend checks if focused tests pass**

Run:

```powershell
D:\Anaconda\envs\personaforge\python.exe -m pytest tests/api tests/integration -v
```

Expected: pass or report only pre-existing unrelated failures. Do not claim full backend pass unless this command succeeds.

---

## Acceptance Criteria

- Uploaded chat records create style examples containing previous user message, target reply, next message, reply length, punctuation, sentence shape, and scenario.
- Chat provider payload includes similar current-persona style examples for the current user message.
- Chat prompt explicitly prioritizes mimicking uploaded chat record language habits, tone, sentence shape, punctuation, reply length, and turn-taking.
- Other personas' private style examples never appear in chat payloads, chat responses, citations, or metadata.
- Hybrid generation and baseline fallback both preserve the assembled style prompt.
- Persona management page left column contains `人物画像管理` above `聊天记录导入`.
- Persona management page right column shows `语言特征` for the selected persona.
- The language traits panel handles populated, missing, and no-selected-persona states in Chinese.
- Focused backend tests, privacy tests, frontend tests, frontend typecheck, and frontend build pass before reporting completion.

## Assumptions

- This plan does not add fine-tuning, LoRA, model distillation, training, or external LLM-wiki code.
- This plan does not make imported chat records factual knowledge; they remain style examples unless the user explicitly compiles them as knowledge sources.
- This plan does not add a new database table; `style_example.metadata_json` is the storage boundary.
- This plan keeps existing provider configuration behavior unchanged.
- This plan uses the existing `getStyleProfile(persona_id)` API for the right-side language traits panel.
