# PersonaForge Backend Full Flow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the backend MVP flow after the import-preview spine: commit selected-target imports to SQLite, manage provider lifecycle, ingest source-backed Wiki data, generate deterministic style profiles, retrieve traceable context, run mocked chat, and delete all persona data.

**Architecture:** Build thin FastAPI routes over small services and repository functions. Keep SQLite as the source of truth; vector index state is rebuildable from SQLite. Keep provider calls behind a mockable OpenAI-compatible client so local and cloud paths are first-version features without requiring real credentials in tests.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, SQLite, pytest, httpx MockTransport, pypdf, LanceDB or a deterministic local vector-index adapter, OpenAI-compatible chat and embeddings APIs.

---

## Prerequisites

- Complete `docs/superpowers/plans/2026-05-13-personaforge-mvp-execution-plan.md` through Task 7.
- The following functions and routes must exist before this plan starts:
  - `parse_wx_cli_json(payload)`
  - `build_import_preview(records)`
  - `normalize_messages(records, target_sender_id)`
  - `export_messages_jsonl(messages)`
  - `initialize_schema(connection)`
  - `POST /api/imports/preview`

## Backend Contracts Added By This Plan

- `POST /api/imports/commit`: parse wx-cli JSON, require `target_sender_id`, create or update the single persona, record authorization metadata, persist normalized messages, and deduplicate repeat imports.
- `GET /api/imports/{import_job_id}/messages.jsonl`: export committed messages in the internal standard format.
- `POST /api/providers`: save provider config after validation.
- `GET /api/providers/current`: return the active provider with `api_key` redacted.
- `POST /api/providers/{provider_id}/activate`: switch the active provider.
- `POST /api/providers/{provider_id}/test`: test local/cloud provider connectivity through a mockable OpenAI-compatible client.
- `POST /api/wiki/sources`: upload or submit Markdown, TXT, PDF, or manual text source content.
- `POST /api/wiki/rebuild`: rebuild Wiki entries from stored sources without duplicating equivalent entries.
- `GET /api/wiki/entries`: list confirmed, pending, and conflict entries with source citations.
- `POST /api/style/rebuild`: build target-only style profile and style examples.
- `GET /api/style/profile`: return style profile plus examples.
- `POST /api/retrieval/rebuild`: rebuild the local vector index for the active embedding provider.
- `GET /api/retrieval/status`: report whether the vector index matches the active embedding provider.
- `POST /api/chat/sessions`: create a local chat session.
- `POST /api/chat/sessions/{session_id}/messages`: retrieve context, call the active provider, store answer metadata, and return answer plus citations.
- `DELETE /api/persona`: delete persona data, uploaded sources, index data, chats, and authorization records.

## Cross-Cutting Backend Decisions

- **CORS:** local development must allow the Vite origins `http://localhost:5173` and `http://127.0.0.1:5173` through FastAPI `CORSMiddleware`. Production keeps same-origin behavior unless a future deployment plan explicitly changes it.
- **SQLite runtime:** file-backed SQLite connections must set `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, and `PRAGMA journal_mode=WAL`. In-memory tests may skip the WAL assertion because SQLite cannot persist WAL for `:memory:` databases.
- **Schema migrations:** first-version migrations use a small `schema_migration(version, applied_at)` table plus ordered Python migration functions. Do not destructively rebuild an existing SQLite file. `initialize_schema(connection)` must be idempotent and must apply any unapplied migrations in order.
- **Message raw field mapping:** `StandardMessage.raw` remains the API/service/JSONL field. SQLite stores the same payload in `message.raw_json` as JSON text; repository code performs the conversion in both directions.
- **Chat provider contract:** `POST /api/chat/sessions` creates an empty local session without requiring an active provider. `chat_session.provider_id` is nullable at creation time. `POST /api/chat/sessions/{session_id}/messages` requires the current active provider unless the test app injects a mock provider dependency, updates `chat_session.provider_id` on the first successful provider-backed send, and always stores used provider metadata with the assistant message.
- **Backend startup:** the documented local command is `uvicorn personaforge.main:create_app --factory --reload --host 127.0.0.1 --port 8000` from the backend import root after activating the `personaforge` Conda environment.

---

## Phase 1: Import Commit And Source Tracking

### Task 1: Complete Core SQLite Schema

**Files:**
- Modify: `backend/personaforge/db/schema.py`
- Create: `tests/integration/test_core_schema_full.py`

- [ ] **Step 1: Write failing schema coverage tests**

Add this test to prove all first-version backend tables exist before services depend on them.

```python
import sqlite3

from personaforge.db.schema import initialize_schema


def test_initialize_schema_creates_all_mvp_tables() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    table_names = {
        row[0]
        for row in connection.execute("select name from sqlite_master where type = 'table'")
    }

    assert {
        "persona",
        "authorization",
        "import_job",
        "message",
        "wiki_source",
        "wiki_entry",
        "wiki_entry_source",
        "style_profile",
        "style_example",
        "model_provider",
        "chat_session",
        "chat_message",
        "vector_index_item",
        "schema_migration",
    } <= table_names
```

- [ ] **Step 2: Extend `initialize_schema`**

Add idempotent `create table if not exists` SQL for the missing tables. Use text IDs so tests can insert deterministic values. Store complex payloads as JSON text in columns named `*_json`.

Required table fields:

```text
schema_migration: version, applied_at
persona: id, display_name, target_sender_id, created_at, updated_at
authorization: id, persona_id, granted_by, note, source_label, created_at
import_job: id, persona_id, source, status, target_sender_id, message_count, created_at
message: id, import_job_id, persona_id, source, conversation_id, message_id, timestamp, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json
wiki_source: id, persona_id, source_type, filename, content_text, metadata_json, created_at, deleted_at
wiki_entry: id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at
wiki_entry_source: wiki_entry_id, wiki_source_id, quote, location_json
style_profile: id, persona_id, status, profile_json, created_at, updated_at
style_example: id, persona_id, message_id, content, metadata_json, created_at
model_provider: id, provider_type, base_url, api_key, chat_model, embedding_model, timeout_seconds, cloud_privacy_confirmed, is_active, created_at, updated_at
chat_session: id, persona_id, provider_id, title, created_at, updated_at
chat_message: id, session_id, role, content, citations_json, provider_metadata_json, created_at
vector_index_item: id, persona_id, item_type, source_table, source_id, embedding_model, content_hash, embedding_json, deleted_at, created_at
```

Add unique indexes:

```sql
create unique index if not exists ux_message_identity
on message(source, conversation_id, message_id);

create unique index if not exists ux_active_provider
on model_provider(is_active)
where is_active = 1;

create unique index if not exists ux_vector_source
on vector_index_item(source_table, source_id, embedding_model);
```

Add migration and connection behavior:

```python
def initialize_schema(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")
    connection.execute(
        "create table if not exists schema_migration(version integer primary key, applied_at text not null)"
    )
    for version, migration in MIGRATIONS:
        already_applied = connection.execute(
            "select 1 from schema_migration where version = ?", (version,)
        ).fetchone()
        if already_applied is None:
            migration(connection)
            connection.execute(
                "insert into schema_migration(version, applied_at) values(?, ?)",
                (version, datetime.now(tz=UTC).isoformat()),
            )
    connection.commit()


def configure_file_connection(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")
    connection.execute("PRAGMA journal_mode=WAL")
```

`MIGRATIONS` starts with a single version `1` migration that creates the MVP tables and indexes above. Future schema changes add new ordered migrations; never change an already-applied migration in a way that would break existing local databases.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_core_schema_full.py -v
```

Expected: the schema test passes.

### Task 2: Import Commit Service

**Files:**
- Create: `backend/personaforge/services/import_commit.py`
- Modify: `backend/personaforge/db/sqlite.py`
- Create: `tests/integration/test_import_commit.py`

- [ ] **Step 1: Write failing import commit tests**

```python
import sqlite3

import pytest

from personaforge.db.schema import initialize_schema
from personaforge.services.import_commit import ImportCommitRequest, commit_import


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    return connection


def test_commit_import_requires_target_sender() -> None:
    connection = create_connection()

    with pytest.raises(ValueError, match="target_sender_id"):
        commit_import(
            connection,
            ImportCommitRequest(
                payload={"messages": []},
                target_sender_id="",
                persona_display_name="Alice",
                authorization_note="authorized",
            ),
        )


def test_commit_import_persists_persona_authorization_job_and_messages() -> None:
    connection = create_connection()

    result = commit_import(
        connection,
        ImportCommitRequest(
            payload={
                "conversation_id": "chat-1",
                "messages": [
                    {"message_id": "1", "sender_id": "alice", "sender_name": "Alice", "content": "hello", "message_type": "text"},
                    {"message_id": "2", "sender_id": "bob", "sender_name": "Bob", "content": "hi", "message_type": "text"},
                ],
            },
            target_sender_id="alice",
            persona_display_name="Alice",
            authorization_note="Alice granted permission on 2026-05-13.",
        ),
    )

    assert result.inserted_messages == 2
    assert connection.execute("select count(*) from persona").fetchone()[0] == 1
    assert connection.execute("select count(*) from authorization").fetchone()[0] == 1
    assert connection.execute("select count(*) from import_job").fetchone()[0] == 1
    assert connection.execute("select count(*) from message where is_target = 1").fetchone()[0] == 1


def test_commit_import_is_idempotent_for_duplicate_messages() -> None:
    connection = create_connection()
    request = ImportCommitRequest(
        payload={
            "conversation_id": "chat-1",
            "messages": [
                {"message_id": "1", "sender_id": "alice", "sender_name": "Alice", "content": "hello", "message_type": "text"}
            ],
        },
        target_sender_id="alice",
        persona_display_name="Alice",
        authorization_note="authorized",
    )

    first = commit_import(connection, request)
    second = commit_import(connection, request)

    assert first.inserted_messages == 1
    assert second.inserted_messages == 0
    assert connection.execute("select count(*) from message").fetchone()[0] == 1


def test_failed_commit_records_retryable_failed_job_without_messages() -> None:
    connection = create_connection()

    # Missing message_type is the intended validation failure. Empty sender_id and content
    # are not used here so the test has exactly one reason to fail.
    with pytest.raises(ValueError):
        commit_import(
            connection,
            ImportCommitRequest(
                payload={"messages": [{"message_id": "1", "sender_id": "alice", "content": "hello"}]},
                target_sender_id="alice",
                persona_display_name="Alice",
                authorization_note="authorized",
            ),
        )

    row = connection.execute("select status from import_job order by created_at desc limit 1").fetchone()
    assert row["status"] == "failed"
    assert connection.execute("select count(*) from message").fetchone()[0] == 0
```

- [ ] **Step 2: Implement request and result models**

`ImportCommitRequest` fields:

```python
payload: dict | list
target_sender_id: str
persona_display_name: str
authorization_note: str
authorization_granted_by: str = "local-user"
source_label: str = "wx-cli"
```

`ImportCommitResult` fields:

```python
persona_id: str
import_job_id: str
inserted_messages: int
skipped_duplicates: int
status: Literal["completed", "failed"]
```

- [ ] **Step 3: Implement `commit_import`**

Implementation rules:
- Reject blank `target_sender_id`.
- Parse records with `parse_wx_cli_json`.
- Normalize with `normalize_messages`.
- Create the single persona when no persona exists; reuse it on repeat imports.
- Insert one authorization row per commit request.
- Insert one import job with status `pending` before parsing and normalization work starts.
- Insert messages with `insert or ignore` against `ux_message_identity`.
- Mark the import job `completed` only after all normalized messages are written.
- If parsing or normalization fails after the job row exists, mark the job `failed`, store no messages, commit that failed state, and raise a user-safe `ValueError`.
- Retrying the same payload must be safe: repeat commits rely on `ux_message_identity` and return duplicate counts instead of inserting duplicate messages.
- Return inserted and skipped counts plus final status.
- Commit message writes only when all inserts succeed.

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/integration/test_import_commit.py -v
```

Expected: all import commit tests pass.

### Task 3: Import Commit And JSONL API

**Files:**
- Modify: `backend/personaforge/api/imports.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_import_commit_api.py`

- [ ] **Step 1: Write failing API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_import_commit_requires_target_sender_id() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/imports/commit",
        json={
            "target_sender_id": "",
            "persona_display_name": "Alice",
            "authorization_note": "authorized",
            "payload": {"messages": []},
        },
    )

    assert response.status_code == 400


def test_import_commit_returns_job_and_jsonl_export() -> None:
    client = TestClient(create_app())

    commit_response = client.post(
        "/api/imports/commit",
        json={
            "target_sender_id": "alice",
            "persona_display_name": "Alice",
            "authorization_note": "Alice granted permission on 2026-05-13.",
            "payload": {
                "conversation_id": "chat-1",
                "messages": [
                    {"message_id": "1", "sender_id": "alice", "sender_name": "Alice", "content": "hello", "message_type": "text"}
                ],
            },
        },
    )

    assert commit_response.status_code == 200
    import_job_id = commit_response.json()["import_job_id"]

    export_response = client.get(f"/api/imports/{import_job_id}/messages.jsonl")

    assert export_response.status_code == 200
    assert '"message_id":"1"' in export_response.text.replace(" ", "")
```

- [ ] **Step 2: Implement routes**

Add:
- `POST /api/imports/commit`
- `GET /api/imports/{import_job_id}/messages.jsonl`

Use the app's SQLite connection dependency. If no dependency exists yet, add a `get_connection()` function in `backend/personaforge/db/sqlite.py` that opens a database path from config and initializes schema. Tests may use an in-memory test app override.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_import_commit_api.py -v
```

Expected: import commit and export API tests pass.

---

## Phase 2: Provider Lifecycle

### Task 4: Provider Repository And Redaction

**Files:**
- Modify: `backend/personaforge/services/providers.py`
- Modify: `backend/personaforge/schemas/providers.py`
- Create: `tests/integration/test_provider_repository.py`

- [ ] **Step 1: Write failing provider repository tests**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.schemas.providers import ProviderConfig
from personaforge.services.providers import activate_provider, get_current_provider, save_provider


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    return connection


def test_save_provider_redacts_api_key_on_read() -> None:
    connection = create_connection()
    provider_id = save_provider(
        connection,
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.example.com/v1",
            api_key="sk-secret",
            chat_model="chat",
            embedding_model="embed",
            cloud_privacy_confirmed=True,
        ),
    )

    activate_provider(connection, provider_id)
    current = get_current_provider(connection)

    assert current is not None
    assert current.api_key == "********"


def test_only_one_provider_is_active() -> None:
    connection = create_connection()
    first_id = save_provider(
        connection,
        ProviderConfig(provider_type="local", base_url="http://localhost:11434/v1", chat_model="a", embedding_model="b"),
    )
    second_id = save_provider(
        connection,
        ProviderConfig(provider_type="local", base_url="http://localhost:11435/v1", chat_model="c", embedding_model="d"),
    )

    activate_provider(connection, first_id)
    activate_provider(connection, second_id)

    active_count = connection.execute("select count(*) from model_provider where is_active = 1").fetchone()[0]
    assert active_count == 1
```

- [ ] **Step 2: Implement provider persistence**

Add functions:
- `save_provider(connection, config) -> str`
- `activate_provider(connection, provider_id) -> None`
- `get_current_provider(connection) -> ProviderConfigView | None`
- `get_provider_secret(connection, provider_id) -> ProviderSecret`

`ProviderConfigView` must never expose the real API key. Use `"********"` for any non-empty saved key and `None` for local providers without keys.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_provider_repository.py -v
```

Expected: provider repository tests pass.

### Task 5: OpenAI-Compatible Connection Tester

**Files:**
- Modify: `backend/personaforge/services/providers.py`
- Create: `tests/unit/test_provider_connection.py`

- [ ] **Step 1: Write failing mocked connection tests**

```python
import httpx
import pytest

from personaforge.schemas.providers import ProviderConfig
from personaforge.services.providers import ProviderConnectionTester


@pytest.mark.asyncio
async def test_connection_tester_reports_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/models")
        return httpx.Response(200, json={"data": [{"id": "chat"}, {"id": "embed"}]})

    tester = ProviderConnectionTester(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://api.example.com/v1")
    )
    result = await tester.test(
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.example.com/v1",
            api_key="sk-test",
            chat_model="chat",
            embedding_model="embed",
            cloud_privacy_confirmed=True,
        )
    )

    assert result.ok is True


@pytest.mark.asyncio
async def test_connection_tester_sanitizes_401() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "bad key sk-secret"}})

    tester = ProviderConnectionTester(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://api.example.com/v1")
    )
    result = await tester.test(
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.example.com/v1",
            api_key="sk-secret",
            chat_model="chat",
            embedding_model="embed",
            cloud_privacy_confirmed=True,
        )
    )

    assert result.ok is False
    assert "sk-secret" not in result.message
    assert "authentication" in result.message.lower()
```

- [ ] **Step 2: Implement tester**

`ProviderConnectionTester.test(config)` should:
- call `{base_url}/models` with `Authorization: Bearer <api_key>` only when an API key exists;
- enforce `timeout`;
- return `ProviderConnectionResult(ok=True, message="Provider connection succeeded.")` when both configured model IDs are present;
- return sanitized messages for 401, 429, 5xx, timeout, invalid JSON, missing model, and network errors;
- never include API keys or local absolute paths in messages.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/unit/test_provider_connection.py -v
```

Expected: mocked provider connection tests pass.

### Task 6: Provider API Lifecycle

**Files:**
- Modify: `backend/personaforge/api/providers.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_provider_lifecycle_api.py`

- [ ] **Step 1: Write failing lifecycle API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_save_activate_and_read_current_provider_redacts_key() -> None:
    client = TestClient(create_app())

    save_response = client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-secret",
            "chat_model": "chat",
            "embedding_model": "embed",
            "cloud_privacy_confirmed": True,
        },
    )
    assert save_response.status_code == 200
    provider_id = save_response.json()["provider_id"]

    activate_response = client.post(f"/api/providers/{provider_id}/activate")
    assert activate_response.status_code == 200

    current_response = client.get("/api/providers/current")
    assert current_response.status_code == 200
    assert current_response.json()["api_key"] == "********"
```

- [ ] **Step 2: Implement lifecycle routes**

Add:
- `POST /api/providers`
- `GET /api/providers/current`
- `POST /api/providers/{provider_id}/activate`
- `POST /api/providers/{provider_id}/test`

Keep `POST /api/providers/validate` as a pure validation endpoint. Connection tests must be mockable through dependency injection in API tests.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_provider_lifecycle_api.py -v
```

Expected: provider lifecycle API tests pass.

---

## Phase 3: Wiki Sources And Entries

### Task 7: Wiki Source Ingestion Including PDF

**Files:**
- Create: `backend/personaforge/schemas/wiki.py`
- Create: `backend/personaforge/services/wiki.py`
- Create: `tests/fixtures/wiki_profile.md`
- Create: `tests/fixtures/wiki_notes.txt`
- Create: `tests/integration/test_wiki_sources.py`

- [ ] **Step 1: Write failing source ingestion tests**

```python
import sqlite3

import pytest

from personaforge.db.schema import initialize_schema
from personaforge.services.wiki import ingest_wiki_source


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    return connection


def test_ingest_markdown_txt_and_manual_sources() -> None:
    connection = create_connection()

    md_id = ingest_wiki_source(connection, persona_id="p1", source_type="markdown", filename="profile.md", content=b"# Alice\nLikes tea.")
    txt_id = ingest_wiki_source(connection, persona_id="p1", source_type="txt", filename="notes.txt", content=b"Alice lives in Hangzhou.")
    manual_id = ingest_wiki_source(connection, persona_id="p1", source_type="manual", filename=None, content="Alice dislikes spoilers.")

    assert {md_id, txt_id, manual_id}
    assert connection.execute("select count(*) from wiki_source").fetchone()[0] == 3


def test_ingest_pdf_extracts_text() -> None:
    connection = create_connection()
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<<>>endobj\n"
        b"2 0 obj<< /Length 44 >>stream\nBT /F1 12 Tf 72 720 Td (Alice likes jazz.) Tj ET\nendstream endobj\n"
        b"trailer<<>>\n%%EOF"
    )

    source_id = ingest_wiki_source(connection, persona_id="p1", source_type="pdf", filename="profile.pdf", content=minimal_pdf)
    row = connection.execute("select content_text from wiki_source where id = ?", (source_id,)).fetchone()

    assert "Alice" in row["content_text"]


def test_ingest_pdf_rejects_encrypted_pdf() -> None:
    connection = create_connection()

    encrypted_pdf = b"%PDF-1.4\n1 0 obj<< /Encrypt 2 0 R >>endobj\ntrailer<<>>\n%%EOF"

    with pytest.raises(ValueError, match="encrypted"):
        ingest_wiki_source(connection, persona_id="p1", source_type="pdf", filename="locked.pdf", content=encrypted_pdf)
```

- [ ] **Step 2: Implement source ingestion**

Rules:
- Accept `source_type` values `markdown`, `txt`, `pdf`, and `manual`.
- Reject filenames containing path separators, `..`, control characters, or more than 160 characters.
- Reject file content over the configured maximum upload size; default to 10 MB.
- Decode Markdown and TXT as UTF-8.
- Parse PDF with `pypdf.PdfReader` from bytes.
- Reject encrypted PDFs before text extraction.
- Do not inspect or execute embedded JavaScript, attachments, launch actions, external references, or embedded files. Only extract page text.
- Limit PDF parsing to 100 pages and 2 MB of extracted text by default. Return a safe validation error if either limit is exceeded.
- Wrap PDF parsing in a timeout guard where the platform allows it; otherwise cap work by page count and byte limits and fail safely on parser exceptions.
- Store extracted text in `wiki_source.content_text` and metadata in `metadata_json`.
- Return user-safe `ValueError` messages for unsupported file type, empty content, invalid filename, oversized content, or PDF parse failure.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_wiki_sources.py -v
```

Expected: source ingestion tests pass.

### Task 8: Wiki Entry Builder

**Files:**
- Modify: `backend/personaforge/services/wiki.py`
- Create: `tests/integration/test_wiki_entries.py`

- [ ] **Step 1: Write failing Wiki entry tests**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.wiki import ingest_wiki_source, rebuild_wiki_entries


def create_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    return connection


def test_rebuild_creates_source_backed_confirmed_entries() -> None:
    connection = create_connection()
    ingest_wiki_source(connection, persona_id="p1", source_type="manual", filename=None, content="Alice likes tea.")

    result = rebuild_wiki_entries(connection, persona_id="p1")

    assert result.confirmed_count == 1
    row = connection.execute("select status, content from wiki_entry").fetchone()
    assert row["status"] == "confirmed"
    assert "Alice likes tea" in row["content"]
    assert connection.execute("select count(*) from wiki_entry_source").fetchone()[0] == 1


def test_rebuild_marks_conflicting_facts_for_review() -> None:
    connection = create_connection()
    ingest_wiki_source(connection, persona_id="p1", source_type="manual", filename="a.txt", content="Alice lives in Hangzhou.")
    ingest_wiki_source(connection, persona_id="p1", source_type="manual", filename="b.txt", content="Alice lives in Shanghai.")

    rebuild_wiki_entries(connection, persona_id="p1")

    statuses = {row["status"] for row in connection.execute("select status from wiki_entry")}
    assert "conflict" in statuses


def test_rebuild_covers_required_persona_wiki_categories() -> None:
    connection = create_connection()
    ingest_wiki_source(
        connection,
        persona_id="p1",
        source_type="manual",
        filename="profile.txt",
        content=(
            "Alice met Bob in 2020. "
            "Alice thinks remote work is useful. "
            "Alice does not discuss private family details. "
            "Alice joined the design team on 2021-06-01."
        ),
    )

    rebuild_wiki_entries(connection, persona_id="p1")

    entry_types = {row["entry_type"] for row in connection.execute("select entry_type from wiki_entry")}
    assert {"relationship", "opinion", "boundary", "timeline"} <= entry_types


def test_rebuild_is_idempotent() -> None:
    connection = create_connection()
    ingest_wiki_source(connection, persona_id="p1", source_type="manual", filename=None, content="Alice likes tea.")

    rebuild_wiki_entries(connection, persona_id="p1")
    rebuild_wiki_entries(connection, persona_id="p1")

    assert connection.execute("select count(*) from wiki_entry").fetchone()[0] == 1
```

- [ ] **Step 2: Implement deterministic entry builder**

Add this return type in `backend/personaforge/services/wiki.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class WikiRebuildResult:
    confirmed_count: int
    pending_count: int
    conflict_count: int
    skipped_duplicate_count: int
    source_count: int
```

`rebuild_wiki_entries(connection, persona_id) -> WikiRebuildResult` returns counts for entries created during the current rebuild, duplicate entries skipped because their content hash already exists, and source rows considered.

For the first pass, use deterministic sentence extraction:
- Split source text into sentences ending with `.`, `!`, or `?`.
- Create confirmed entries only for sentences containing the persona display name or target sender label.
- Classify entry type with keyword heuristics:
  - `likes`, `喜欢`, `dislikes`, `讨厌` -> `preference`
  - `lives in`, `住在`, `works as`, `职业` -> `fact`
  - `met`, `friend`, `partner`, `colleague`, `认识`, `朋友`, `同事` -> `relationship`
  - date patterns such as `YYYY-MM-DD`, `in 2020`, `on 2021-06-01`, `时间线` -> `timeline`
  - `thinks`, `believes`, `prefers`, `认为`, `观点` -> `opinion`
  - `does not discuss`, `private`, `boundary`, `不讨论`, `隐私`, `边界` -> `boundary`
  - otherwise -> `note`
- Detect simple conflicts when two entries for the same persona use `lives in` with different location values.
- Store conflict entries with `status="conflict"`.
- Store uncertain sentences containing `maybe`, `可能`, `seems`, or `疑似` with `status="pending"`.
- Never create a confirmed entry without at least one `wiki_entry_source` row.
- Use a content hash to avoid duplicate entries on rebuild.

This deterministic builder is the MVP baseline. A later LLM extractor may replace the sentence classifier behind the same source-backed contract, but LLM output must not enter `confirmed` status without citations and review or deterministic validation.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_wiki_entries.py -v
```

Expected: Wiki entry builder tests pass.

### Task 9: Wiki API

**Files:**
- Create: `backend/personaforge/api/wiki.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_wiki_api.py`

- [ ] **Step 1: Write failing Wiki API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_wiki_manual_source_rebuild_and_list_entries() -> None:
    client = TestClient(create_app())

    source_response = client.post(
        "/api/wiki/sources",
        json={"source_type": "manual", "content": "Alice likes tea.", "filename": None},
    )
    assert source_response.status_code == 200

    rebuild_response = client.post("/api/wiki/rebuild")
    assert rebuild_response.status_code == 200

    entries_response = client.get("/api/wiki/entries")
    assert entries_response.status_code == 200
    assert entries_response.json()["entries"][0]["sources"]


def test_wiki_file_upload_accepts_pdf_and_rejects_path_traversal() -> None:
    client = TestClient(create_app())
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<<>>endobj\n"
        b"2 0 obj<< /Length 44 >>stream\nBT /F1 12 Tf 72 720 Td (Alice likes jazz.) Tj ET\nendstream endobj\n"
        b"trailer<<>>\n%%EOF"
    )

    upload_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "pdf"},
        files={"file": ("profile.pdf", minimal_pdf, "application/pdf")},
    )
    assert upload_response.status_code == 200

    bad_response = client.post(
        "/api/wiki/sources",
        data={"source_type": "txt"},
        files={"file": ("../../secret.txt", b"secret", "text/plain")},
    )
    assert bad_response.status_code == 400
```

- [ ] **Step 2: Implement routes**

Add:
- `POST /api/wiki/sources`
- `POST /api/wiki/rebuild`
- `GET /api/wiki/entries`

`POST /api/wiki/sources` must support two request shapes:
- JSON for manual sources: `{"source_type": "manual", "content": "...", "filename": null}`.
- Multipart for Markdown/TXT/PDF uploads: form field `source_type` plus file field `file`.

Routes may assume the single MVP persona. If no persona exists, return HTTP 409 with a user-safe message telling the UI to import and select a target first.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_wiki_api.py -v
```

Expected: Wiki API tests pass.

---

## Phase 4: Style, Retrieval, And Vector Index

### Task 10: Style Profile And Style Examples

**Files:**
- Create: `backend/personaforge/schemas/style.py`
- Create: `backend/personaforge/services/style.py`
- Create: `tests/integration/test_style_profile.py`

- [ ] **Step 1: Write failing style tests**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.style import rebuild_style_profile


def create_connection_with_messages() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    connection.execute("insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at) values('j1', 'p1', 'wx-cli', 'completed', 'alice', 4, 'now')")
    rows = [
        ("m1", "alice", "Alice", 1, "Sure!"),
        ("m2", "alice", "Alice", 1, "I am not sure about that."),
        ("m3", "bob", "Bob", 0, "Sure!"),
        ("m4", "alice", "Alice", 1, "Wait, I will check."),
    ]
    for message_id, sender_id, sender_name, is_target, content in rows:
        connection.execute(
            "insert into message(id, import_job_id, persona_id, source, conversation_id, message_id, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json) values(?, 'j1', 'p1', 'wx-cli', 'c1', ?, ?, ?, ?, 'private', ?, 'text', '{}')",
            (message_id, message_id, sender_id, sender_name, is_target, content),
        )
    return connection


def test_style_profile_uses_only_target_text_messages() -> None:
    connection = create_connection_with_messages()

    result = rebuild_style_profile(connection, persona_id="p1", min_messages=3)

    assert result.status == "ready"
    assert result.message_count == 3
    assert connection.execute("select count(*) from style_example").fetchone()[0] == 3


def test_style_profile_reports_insufficient_data() -> None:
    connection = create_connection_with_messages()

    result = rebuild_style_profile(connection, persona_id="p1", min_messages=5)

    assert result.status == "insufficient_data"
    assert connection.execute("select count(*) from style_example").fetchone()[0] == 0
```

- [ ] **Step 2: Implement deterministic style service**

Compute:
- `message_count`
- `average_length`
- `short_reply_ratio`
- punctuation counts for `!`, `?`, `.`, `~`
- top repeated phrases by exact message content
- refusal examples containing `not`, `cannot`, `can't`, `unable`, or `refuse`
- up to 20 style examples from target text messages only

Store one `style_profile` row per rebuild and replace prior examples for the persona.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_style_profile.py -v
```

Expected: style profile tests pass.

### Task 11: Style Profile API

**Files:**
- Create: `backend/personaforge/api/style.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_style_api.py`

- [ ] **Step 1: Write failing style API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_style_rebuild_and_profile_endpoints_return_profile() -> None:
    client = TestClient(create_app())

    rebuild_response = client.post("/api/style/rebuild")
    assert rebuild_response.status_code in {200, 409}

    profile_response = client.get("/api/style/profile")
    assert profile_response.status_code in {200, 404, 409}
```

- [ ] **Step 2: Implement style routes**

Add:
- `POST /api/style/rebuild`
- `GET /api/style/profile`

If no persona or target messages exist, return HTTP 409 with a user-safe message. If a persona exists but the style profile has not been built, `GET /api/style/profile` returns HTTP 404.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_style_api.py -v
```

Expected: style API tests pass.

### Task 12: Traceable Retrieval And Rebuildable Vector Index

**Files:**
- Create: `backend/personaforge/services/retrieval.py`
- Create: `backend/personaforge/api/retrieval.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/integration/test_retrieval_index.py`
- Create: `tests/api/test_retrieval_api.py`

- [ ] **Step 1: Write failing retrieval tests**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index, retrieve_context


def test_retrieval_returns_traceable_sources_and_hides_deleted_items() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    connection.execute("insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at) values('w1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1, 'now', 'now')")
    connection.execute("insert into style_example(id, persona_id, message_id, content, metadata_json, created_at) values('s1', 'p1', 'm1', 'Sure!', '{}', 'now')")

    embedder = HashingEmbeddingProvider(model="mock-embed")
    rebuild_vector_index(connection, persona_id="p1", embedding_provider=embedder)
    response = retrieve_context(connection, persona_id="p1", query="tea", embedding_provider=embedder)

    assert any(result.source_table == "wiki_entry" and result.source_id == "w1" for result in response.results)

    connection.execute("update vector_index_item set deleted_at = 'now' where source_id = 'w1'")
    results_after_delete = retrieve_context(connection, persona_id="p1", query="tea", embedding_provider=embedder)

    assert all(result.source_id != "w1" for result in results_after_delete.results)


def test_embedding_provider_switch_marks_index_stale() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    connection.execute("insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at) values('w1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1, 'now', 'now')")

    rebuild_vector_index(connection, persona_id="p1", embedding_provider=HashingEmbeddingProvider(model="embed-a"))
    stale_response = retrieve_context(connection, persona_id="p1", query="tea", embedding_provider=HashingEmbeddingProvider(model="embed-b"))

    assert stale_response.needs_rebuild is True
```

- [ ] **Step 2: Implement retrieval abstraction**

Implement a deterministic semantic-style local index:
- `EmbeddingProvider.embed(text: str) -> list[float]`.
- `HashingEmbeddingProvider(model: str)` returns a stable bag-of-token hashing vector for deterministic tests, CI, and explicit mock/development mode only. It is not the production semantic retrieval path.
- `OpenAICompatibleEmbeddingProvider` calls the active provider's embeddings endpoint through a mockable HTTP client.
- Production local and cloud retrieval should use `OpenAICompatibleEmbeddingProvider` against the configured active provider's embedding model. Local providers such as Ollama, LM Studio, or vLLM still go through the OpenAI-compatible embeddings contract.
- `rebuild_vector_index(connection, persona_id, embedding_provider)` inserts one index row per confirmed `wiki_entry` and one per `style_example`, storing `embedding_model` and `embedding_json`.
- `retrieve_context(connection, persona_id, query, embedding_provider, limit=6)` returns `RetrievalResponse(results, needs_rebuild)`.
- Score with cosine similarity between query embedding and stored embeddings.
- Exclude rows with `deleted_at is not null`.
- If stored rows do not match `embedding_provider.model`, return `needs_rebuild=True` and no stale results.
- Keep storage behind `VectorIndexStore` so a LanceDB implementation can replace SQLite JSON vectors without changing chat or API code.

- [ ] **Step 3: Write retrieval API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_retrieval_status_reports_needs_rebuild_flag() -> None:
    client = TestClient(create_app())

    response = client.get("/api/retrieval/status")

    assert response.status_code in {200, 409}
    assert "needs_rebuild" in response.json()
```

- [ ] **Step 4: Implement retrieval routes**

Add:
- `POST /api/retrieval/rebuild`
- `GET /api/retrieval/status`

Routes must use the active provider's `embedding_model`. If no active provider exists, return HTTP 409 with `needs_rebuild=true` and a user-safe message.

- [ ] **Step 5: Verify**

Run:

```powershell
pytest tests/integration/test_retrieval_index.py tests/api/test_retrieval_api.py -v
```

Expected: retrieval index and API tests pass.

---

## Phase 5: Chat And Deletion

### Task 13: Chat Engine With Current Provider

**Files:**
- Create: `backend/personaforge/schemas/chat.py`
- Create: `backend/personaforge/services/chat.py`
- Create: `backend/personaforge/api/chat.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_chat_api.py`

- [ ] **Step 1: Write failing chat API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app
from personaforge.services.chat import get_chat_provider


class MockChatProvider:
    provider_type = "mock"

    def chat(self, messages):
        return {
            "answer": "Alice likes tea.",
            "metadata": {"provider_type": "mock"},
        }


def test_chat_returns_answer_and_citations_with_mock_provider() -> None:
    app = create_app()
    app.dependency_overrides[get_chat_provider] = lambda: MockChatProvider()
    client = TestClient(app)

    session_response = client.post("/api/chat/sessions", json={"title": "Test chat"})
    assert session_response.status_code == 200
    session_id = session_response.json()["session_id"]

    message_response = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "What does Alice like?"},
    )

    assert message_response.status_code == 200
    body = message_response.json()
    assert "answer" in body
    assert "citations" in body
    assert body["model_metadata"]["provider_type"] in {"local", "cloud", "mock"}


def test_chat_requires_active_provider() -> None:
    client = TestClient(create_app())
    session_response = client.post("/api/chat/sessions", json={"title": "No provider"})
    assert session_response.status_code == 200
    session_id = session_response.json()["session_id"]

    response = client.post(f"/api/chat/sessions/{session_id}/messages", json={"content": "hello"})

    assert response.status_code == 409
```

- [ ] **Step 2: Implement chat service**

Add this dependency contract in `backend/personaforge/services/chat.py`:

```python
from typing import Protocol


class ChatProvider(Protocol):
    provider_type: str

    def chat(self, messages: list[dict[str, str]]) -> dict:
        ...


def get_chat_provider() -> ChatProvider | None:
    """FastAPI dependency used by chat routes.

    Return an OpenAI-compatible provider for the active saved provider, or None
    when no provider is active. Tests may override this dependency with a mock.
    """
```

Rules:
- Create chat sessions for the single persona without requiring an active provider.
- Treat `chat_session.provider_id` as nullable until the first successful provider-backed send.
- When sending a user message, call `get_chat_provider()`. Require a provider object unless tests inject a mock provider dependency.
- If no active provider exists while sending a message, return HTTP 409 and do not store a partial assistant message.
- On the first successful provider-backed send, update `chat_session.provider_id` to the active provider ID. For mock providers, leave `chat_session.provider_id` null and store `{"provider_type": "mock"}` in assistant message metadata.
- Retrieve Wiki and style context with `retrieve_context`.
- Assemble a system prompt that states:
  - this is an AI simulation;
  - do not invent confirmed facts without source context;
  - reduce persona imitation for privacy, illegal, medical, or financial topics;
  - include only context needed for the current answer.
- Store user and assistant messages in `chat_message`.
- Return `answer`, `citations`, and `model_metadata`.
- Do not return the full prompt.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_chat_api.py -v
```

Expected: chat API tests pass with mocked provider behavior.

### Task 14: Data Deletion Backend Closure

**Files:**
- Create: `backend/personaforge/services/deletion.py`
- Create: `backend/personaforge/api/personas.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/integration/test_persona_deletion.py`
- Create: `tests/api/test_persona_delete_api.py`

- [ ] **Step 1: Write failing deletion integration test**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.deletion import delete_persona_data


def test_delete_persona_data_removes_all_persona_owned_rows() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    connection.execute("insert into authorization(id, persona_id, granted_by, note, source_label, created_at) values('a1', 'p1', 'user', 'ok', 'manual', 'now')")
    connection.execute("insert into import_job(id, persona_id, source, status, target_sender_id, message_count, created_at) values('j1', 'p1', 'wx-cli', 'completed', 'alice', 1, 'now')")
    connection.execute("insert into message(id, import_job_id, persona_id, source, conversation_id, message_id, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json) values('m1', 'j1', 'p1', 'wx-cli', 'c1', 'raw-1', 'alice', 'Alice', 1, 'private', 'Alice likes tea.', 'text', '{}')")
    connection.execute("insert into wiki_source(id, persona_id, source_type, content_text, metadata_json, created_at) values('ws1', 'p1', 'manual', 'Alice likes tea.', '{}', 'now')")
    connection.execute("insert into wiki_entry(id, persona_id, entry_type, status, title, content, confidence, created_at, updated_at) values('we1', 'p1', 'preference', 'confirmed', 'Tea', 'Alice likes tea.', 1, 'now', 'now')")
    connection.execute("insert into wiki_entry_source(wiki_entry_id, wiki_source_id, quote, location_json) values('we1', 'ws1', 'Alice likes tea.', '{}')")
    connection.execute("insert into style_profile(id, persona_id, status, profile_json, created_at, updated_at) values('sp1', 'p1', 'ready', '{}', 'now', 'now')")
    connection.execute("insert into style_example(id, persona_id, message_id, content, metadata_json, created_at) values('se1', 'p1', 'm1', 'Alice likes tea.', '{}', 'now')")
    connection.execute("insert into chat_session(id, persona_id, provider_id, title, created_at, updated_at) values('cs1', 'p1', null, 'Test chat', 'now', 'now')")
    connection.execute("insert into chat_message(id, session_id, role, content, citations_json, provider_metadata_json, created_at) values('cm1', 'cs1', 'assistant', 'Alice likes tea.', '[]', '{}', 'now')")
    connection.execute("insert into vector_index_item(id, persona_id, item_type, source_table, source_id, embedding_model, content_hash, embedding_json, created_at) values('vi1', 'p1', 'wiki', 'wiki_entry', 'we1', 'mock', 'hash', '[0.1, 0.2]', 'now')")

    result = delete_persona_data(connection, persona_id="p1")

    assert result.deleted_persona_id == "p1"
    for table in ["persona", "authorization", "import_job", "message", "wiki_source", "wiki_entry", "wiki_entry_source", "style_profile", "style_example", "chat_session", "chat_message", "vector_index_item"]:
        assert connection.execute(f"select count(*) from {table}").fetchone()[0] == 0
```

- [ ] **Step 2: Write failing delete API test**

```python
import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def test_delete_persona_endpoint_is_idempotent() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute("insert into persona(id, display_name, target_sender_id, created_at, updated_at) values('p1', 'Alice', 'alice', 'now', 'now')")
    connection.commit()

    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    client = TestClient(app)

    first = client.delete("/api/persona")
    second = client.delete("/api/persona")

    assert first.status_code in {200, 204}
    assert second.status_code in {200, 204}
```

- [ ] **Step 3: Implement deletion service and route**

Rules:
- Delete in a transaction.
- Delete rows from child tables before `persona`.
- Remove uploaded source files only from the configured project upload directory.
- Mark vector index cleanup as part of the same operation for SQLite rows.
- Return counts per deleted table.
- Make `DELETE /api/persona` idempotent.

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/integration/test_persona_deletion.py tests/api/test_persona_delete_api.py -v
```

Expected: deletion tests pass.

---

## Backend Verification Gate

- [ ] Run all backend tests:

```powershell
pytest -v
```

- [ ] Run focused privacy checks:

```powershell
pytest tests/api/test_provider_lifecycle_api.py tests/api/test_chat_api.py tests/api/test_import_commit_api.py -v
```

- [ ] Confirm the backend exposes these routes through tests or route inspection:

```text
GET /health
POST /api/imports/preview
POST /api/imports/commit
GET /api/imports/{import_job_id}/messages.jsonl
POST /api/providers
GET /api/providers/current
POST /api/providers/{provider_id}/activate
POST /api/providers/{provider_id}/test
POST /api/wiki/sources
POST /api/wiki/rebuild
GET /api/wiki/entries
POST /api/style/rebuild
GET /api/style/profile
POST /api/retrieval/rebuild
GET /api/retrieval/status
POST /api/chat/sessions
POST /api/chat/sessions/{session_id}/messages
DELETE /api/persona
```

- [ ] Confirm local backend startup documentation exists:

```powershell
uvicorn personaforge.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

- [ ] Confirm app setup includes `CORSMiddleware` for local Vite origins and SQLite file connections use `journal_mode=WAL`, `foreign_keys=ON`, and `busy_timeout=5000`.
