# PersonaForge MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local-first, single-user PersonaForge MVP that imports authorized `wx-cli` JSON, normalizes messages, configures OpenAI-compatible local/cloud providers, and grows into Wiki, style, retrieval, chat, source display, and deletion flows without fine-tuning.

**Architecture:** This file is the top-level execution index. It establishes the repository skeleton and early import spine, then hands off to narrower execution plans for persistence/provider lifecycle, Wiki/style/retrieval/chat/deletion, frontend UX, E2E, security, performance, and release gates. Store structured state in SQLite, keep vector access behind a small local interface, and treat OpenAI-compatible providers as explicit user-configured dependencies with mockable clients. Use subagents only on disjoint write scopes or review tasks, with a spec review and code quality review after each implementation task.

**Tech Stack:** Python 3.12, Conda, FastAPI, Pydantic, SQLite, pytest, httpx, React, Vite, TypeScript, Vitest, Playwright, LanceDB or equivalent local vector store, OpenAI-compatible API.

---

## Execution Rules

- Start execution on a non-`master` branch, for example `feature/personaforge-mvp`, because the repo currently has no commits and all files are untracked.
- Use TDD for every behavior-bearing task: write or update tests first, run the targeted test to see it fail when feasible, implement the smallest passing code, then run targeted and relevant aggregate tests. If a task must create packaging files before imports can resolve, create only the minimum scaffolding needed for the failing test to import.
- Do not implement WeChat database decryption, process scanning, key extraction, fine-tuning, LoRA, model distillation, multi-user permissions, cloud sync, public deployment, or multimodal generation.
- Keep worker write scopes disjoint. Good parallelization: backend import core vs frontend static shell after contracts are stable; reviewer agents are always safe. Avoid parallel workers touching shared package config, schema files, or API contracts.
- Do not log complete chat text, complete authorization material, complete prompts, API keys, or local absolute paths in normal error responses.
- Use mock providers for cloud/local model tests unless the user explicitly supplies real credentials.

## Split Plan Index

Use this file directly for Tasks 1-7 only: repository skeleton, pure import parser/preview/normalization, JSONL export, baseline SQLite schema, and the first preview API. After Task 7 passes, execute the split plans below in order. Later plans may be reviewed while earlier implementation runs, but workers must not edit shared API/schema contracts in parallel.

1. `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`
   - Owns import commit, authorization/source tracking, provider save/load/select/connect lifecycle, Wiki ingestion including PDF, style profile, retrieval/vector index, chat engine, and deletion backend.
2. `docs/superpowers/plans/2026-05-13-personaforge-frontend-e2e-release-plan.md`
   - Owns frontend workflows, Playwright E2E, security/privacy tests, performance/reliability checks, golden question evaluation, and release gates.

The Phase 5 sections in this file are non-executable historical milestones. Do not copy their old snippets or commands into implementation; use the referenced split plan tasks instead.

## Subagent Work Packages

- **Single-writer tasks:** package manifests, `backend/personaforge/main.py`, database schema, API route contracts, generated frontend route wiring, and final release gate edits.
- **Safe parallel tasks after contracts exist:** backend service implementation vs frontend presentational components; unit-test-only additions in disjoint files; reviewer agents for spec compliance and code quality.
- **Review checkpoints:** after each phase, run a spec reviewer against the relevant plan, then a code quality reviewer against the changed files. Do not start the next phase while a high-severity review item is open.
- **Handoff artifact:** every worker returns changed files, tests run, failing tests not addressed, and any assumptions made.

## Target Repository Layout

This is the final expected MVP layout across all split plans, not only the early skeleton from this file.

```text
G:/Code/PersonaForge/
  AGENTS.md
  environment.yml
  pyproject.toml
  README.md
  backend/
    personaforge/
      __init__.py
      main.py
      api/
        __init__.py
        chat.py
        imports.py
        personas.py
        providers.py
        retrieval.py
        style.py
        wiki.py
      core/
        __init__.py
        config.py
        errors.py
        logging.py
        paths.py
      db/
        __init__.py
        schema.py
        sqlite.py
      importers/
        __init__.py
        wx_cli.py
      schemas/
        __init__.py
        chat.py
        imports.py
        messages.py
        providers.py
        style.py
        wiki.py
      services/
        __init__.py
        chat.py
        deletion.py
        import_commit.py
        import_preview.py
        jsonl.py
        normalization.py
        providers.py
        retrieval.py
        style.py
        wiki.py
  frontend/
    package.json
    tsconfig.json
    vite.config.ts
    vitest.config.ts
    playwright.config.ts
    index.html
    e2e/
      personaforge-mvp.spec.ts
    src/
      App.tsx
      main.tsx
      api/client.ts
      test/setup.ts
      pages/ChatPage.tsx
      pages/DeletePage.tsx
      pages/ImportPage.tsx
      pages/ProviderPage.tsx
      pages/StylePage.tsx
      pages/WikiPage.tsx
  tests/
    fixtures/
      wiki_notes.txt
      wiki_profile.md
      wx_cli_group_chat.json
      wx_cli_private_chat.json
    unit/
    api/
    integration/
    performance/
    security/
  scripts/
    verify.ps1
  docs/
    release/checklist.md
```

---

## Phase 1: Backend Foundation And Import Spine

### Task 1: Project Foundation

**Files:**
- Create: `environment.yml`
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `backend/personaforge/__init__.py`
- Create: `backend/personaforge/main.py`
- Create: `backend/personaforge/core/config.py`
- Create: `backend/personaforge/core/errors.py`
- Create: `tests/unit/test_health.py`

- [ ] **Step 1: Create the backend package and dependency manifests**

Create a minimal Conda environment and Python project config. The environment must be named `personaforge`.

```yaml
name: personaforge
channels:
  - conda-forge
dependencies:
  - python=3.12
  - pip
  - pip:
      - fastapi
      - uvicorn[standard]
      - pydantic
      - pydantic-settings
      - httpx
      - pytest
      - pytest-asyncio
      - pytest-cov
      - pypdf
      - python-multipart
      - ruff
```

```toml
[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "personaforge"
version = "0.1.0"
requires-python = ">=3.12"

[tool.setuptools.packages.find]
where = ["backend"]

[tool.pytest.ini_options]
pythonpath = ["backend"]
testpaths = ["tests"]
asyncio_mode = "auto"
markers = [
  "performance: performance smoke tests",
]

[tool.ruff]
line-length = 100
target-version = "py312"
```

- [ ] **Step 2: Add the minimal FastAPI app**

`backend/personaforge/main.py` should expose `create_app()` and a module-level `app`.

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def create_app() -> FastAPI:
    app = FastAPI(title="PersonaForge", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
```

Add this startup section to `README.md`:

````markdown
## Local Development

```powershell
conda env create -f environment.yml
conda activate personaforge
uvicorn personaforge.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

The backend allows Vite dev origins `http://localhost:5173` and `http://127.0.0.1:5173` in local development.
````

- [ ] **Step 3: Add a health test**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/unit/test_health.py -v
```

Expected: one passing test.

### Task 2: Message Schemas

**Files:**
- Create: `backend/personaforge/schemas/messages.py`
- Create: `tests/unit/test_message_schemas.py`

- [ ] **Step 1: Write schema tests**

```python
from datetime import UTC, datetime

from personaforge.schemas.messages import StandardMessage


def test_standard_message_has_required_fields() -> None:
    message = StandardMessage(
        source="wx-cli",
        conversation_id="chat-1",
        message_id="msg-1",
        timestamp=datetime(2026, 5, 13, 1, 2, 3, tzinfo=UTC),
        sender_id="alice",
        sender_name="Alice",
        is_target=True,
        chat_type="private",
        content="hello",
        message_type="text",
        raw={"id": "msg-1"},
    )

    assert message.source == "wx-cli"
    assert message.is_target is True
    assert message.raw == {"id": "msg-1"}
```

- [ ] **Step 2: Implement schemas**

```python
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ChatType = Literal["private", "group", "unknown"]
MessageType = Literal["text", "image", "voice", "file", "system", "unknown"]


class StandardMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    conversation_id: str
    message_id: str
    timestamp: datetime | None
    sender_id: str
    sender_name: str
    is_target: bool
    chat_type: ChatType
    content: str
    message_type: MessageType
    raw: dict[str, Any] = Field(default_factory=dict)
```

`StandardMessage.raw` is the canonical API, service, and JSONL field because it matches AGENTS.md. SQLite must store that value in the `message.raw_json` column as serialized JSON; repositories are responsible for converting `raw` <-> `raw_json`.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/unit/test_message_schemas.py -v
```

Expected: schema test passes.

### Task 3: wx-cli Parser And Import Preview

**Files:**
- Create: `backend/personaforge/schemas/imports.py`
- Create: `backend/personaforge/importers/wx_cli.py`
- Create: `backend/personaforge/services/import_preview.py`
- Create: `tests/fixtures/wx_cli_private_chat.json`
- Create: `tests/fixtures/wx_cli_group_chat.json`
- Create: `tests/unit/test_wx_cli_import_preview.py`

- [ ] **Step 1: Add fixtures**

`tests/fixtures/wx_cli_private_chat.json`:

```json
{
  "conversation_id": "private-1",
  "chat_type": "private",
  "messages": [
    {
      "message_id": "m1",
      "timestamp": 1778624523,
      "sender_id": "alice",
      "sender_name": "Alice",
      "content": "hello",
      "message_type": "text"
    },
    {
      "message_id": "m2",
      "timestamp": 1778624583000,
      "sender_id": "bob",
      "sender_name": "Bob",
      "content": "hi",
      "message_type": "text"
    }
  ]
}
```

`tests/fixtures/wx_cli_group_chat.json`:

```json
{
  "conversation_id": "group-1",
  "chat_type": "group",
  "messages": [
    {
      "message_id": "g1",
      "timestamp": "2026-05-13T10:00:00+08:00",
      "sender_id": "alice",
      "sender_name": "Alice",
      "content": "group hello",
      "message_type": "text"
    },
    {
      "message_id": "g2",
      "timestamp": "2026-05-13T10:01:00+08:00",
      "sender_id": "charlie",
      "sender_name": "Charlie",
      "content": "[image]",
      "message_type": "image"
    }
  ]
}
```

- [ ] **Step 2: Write preview tests**

```python
import json
from pathlib import Path

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.import_preview import build_import_preview


FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_private_chat_preview_counts_senders_and_message_types() -> None:
    payload = json.loads((FIXTURES / "wx_cli_private_chat.json").read_text(encoding="utf-8"))

    records = parse_wx_cli_json(payload)
    preview = build_import_preview(records)

    assert preview.total_messages == 2
    assert preview.sender_stats["alice"].message_count == 1
    assert preview.sender_stats["bob"].message_count == 1
    assert preview.message_type_stats == {"text": 2}


def test_group_chat_preview_distinguishes_multiple_senders() -> None:
    payload = json.loads((FIXTURES / "wx_cli_group_chat.json").read_text(encoding="utf-8"))

    records = parse_wx_cli_json(payload)
    preview = build_import_preview(records)

    assert preview.total_messages == 2
    assert set(preview.sender_stats) == {"alice", "charlie"}
    assert preview.message_type_stats == {"text": 1, "image": 1}
```

- [ ] **Step 3: Implement parser and preview models**

Define `WxCliRecord`, `SenderStat`, and `ImportPreview` Pydantic models. `parse_wx_cli_json(payload)` must accept either a list of messages or an object with `messages`, `conversation_id`, and `chat_type`. `build_import_preview(records)` must count senders by `sender_id`, preserve the first display name, collect aliases, count message types, and report total messages.

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/unit/test_wx_cli_import_preview.py -v
```

Expected: both tests pass.

### Task 4: Message Normalization

**Files:**
- Create: `backend/personaforge/services/normalization.py`
- Create: `tests/unit/test_message_normalization.py`

- [ ] **Step 1: Write normalization tests**

```python
from datetime import UTC, datetime

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.normalization import normalize_messages


def test_target_sender_selection_marks_only_target_messages() -> None:
    records = parse_wx_cli_json(
        {
            "conversation_id": "chat-1",
            "chat_type": "private",
            "messages": [
                {"message_id": "1", "sender_id": "alice", "sender_name": "Alice", "content": "A", "message_type": "text"},
                {"message_id": "2", "sender_id": "bob", "sender_name": "Bob", "content": "B", "message_type": "text"},
            ],
        }
    )

    messages = normalize_messages(records, target_sender_id="bob")

    assert [message.is_target for message in messages] == [False, True]


def test_missing_message_id_uses_stable_hash() -> None:
    records = parse_wx_cli_json(
        {
            "conversation_id": "chat-1",
            "messages": [
                {"timestamp": 1778624523, "sender_id": "alice", "content": "same", "message_type": "text"},
                {"timestamp": 1778624523, "sender_id": "alice", "content": "same", "message_type": "text"},
            ],
        }
    )

    first = normalize_messages(records, target_sender_id="alice")[0]
    second = normalize_messages(records, target_sender_id="alice")[0]

    assert first.message_id == second.message_id


def test_timestamp_seconds_milliseconds_and_iso_strings_normalize() -> None:
    records = parse_wx_cli_json(
        [
            {"timestamp": 1778624523, "sender_id": "a", "content": "one", "message_type": "text"},
            {"timestamp": 1778624523000, "sender_id": "a", "content": "two", "message_type": "text"},
            {"timestamp": "2026-05-13T10:00:00+08:00", "sender_id": "a", "content": "three", "message_type": "text"},
        ]
    )

    messages = normalize_messages(records, target_sender_id="a")

    assert all(message.timestamp is None or message.timestamp.tzinfo is not None for message in messages)
    assert messages[0].timestamp == datetime.fromtimestamp(1778624523, tz=UTC)
    assert messages[1].timestamp == datetime.fromtimestamp(1778624523, tz=UTC)


def test_non_text_messages_are_preserved_but_marked_non_text() -> None:
    records = parse_wx_cli_json(
        [
            {"message_id": "1", "sender_id": "a", "content": "[image]", "message_type": "image"},
            {"message_id": "2", "sender_id": "a", "content": "hello", "message_type": "text"},
        ]
    )

    messages = normalize_messages(records, target_sender_id="a")

    assert [message.message_type for message in messages] == ["image", "text"]
    assert messages[0].content == "[image]"
```

- [ ] **Step 2: Implement normalization**

`normalize_messages(records, target_sender_id)` must:
- output `StandardMessage` instances;
- set `source="wx-cli"`;
- use record `conversation_id` or `"default"`;
- map unknown chat/message types to `"unknown"`;
- fallback missing `sender_name` to `sender_id`;
- generate stable IDs from source, conversation, timestamp, sender, content, and message type;
- deduplicate by `(source, conversation_id, message_id)`;
- preserve raw input;
- keep non-text messages in normalized storage for provenance and deletion, but downstream style, retrieval, and prompt-building services must ignore non-text messages.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/unit/test_message_normalization.py -v
```

Expected: all normalization tests pass.

### Task 5: JSONL Export

**Files:**
- Create: `backend/personaforge/services/jsonl.py`
- Create: `tests/unit/test_jsonl_export.py`

- [ ] **Step 1: Write JSONL test**

```python
import json

from personaforge.importers.wx_cli import parse_wx_cli_json
from personaforge.services.jsonl import export_messages_jsonl
from personaforge.services.normalization import normalize_messages


def test_jsonl_export_contains_required_standard_fields() -> None:
    records = parse_wx_cli_json(
        {
            "conversation_id": "chat-1",
            "messages": [
                {"message_id": "1", "sender_id": "alice", "sender_name": "Alice", "content": "hello", "message_type": "text"}
            ],
        }
    )
    messages = normalize_messages(records, target_sender_id="alice")

    line = export_messages_jsonl(messages).strip()
    exported = json.loads(line)

    assert set(exported) == {
        "source",
        "conversation_id",
        "message_id",
        "timestamp",
        "sender_id",
        "sender_name",
        "is_target",
        "chat_type",
        "content",
        "message_type",
        "raw",
    }
```

- [ ] **Step 2: Implement JSONL export**

`export_messages_jsonl(messages)` must produce UTF-8 compatible JSON Lines text with one standard message per line. Datetimes must be ISO 8601 strings or `null`.

- [ ] **Step 3: Verify Phase 1**

Run:

```powershell
pytest tests/unit -v
```

Expected: all Phase 1 unit tests pass.

---

## Phase 2: SQLite Persistence And Import API

### Task 6: SQLite Schema

**Files:**
- Create: `backend/personaforge/db/sqlite.py`
- Create: `backend/personaforge/db/schema.py`
- Create: `tests/integration/test_sqlite_schema.py`

- [ ] **Step 1: Write schema integration test**

```python
import sqlite3

from personaforge.db.schema import initialize_schema


def test_initialize_schema_creates_core_tables() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    table_names = {
        row[0]
        for row in connection.execute("select name from sqlite_master where type = 'table'")
    }
    assert {"persona", "authorization", "import_job", "message", "model_provider"} <= table_names
```

- [ ] **Step 2: Implement schema**

Create idempotent SQL for:
- `persona(id, display_name, created_at)`;
- `authorization(id, persona_id, granted_by, note, created_at)`;
- `import_job(id, source, status, target_sender_id, created_at)`;
- `message(id, import_job_id, source, conversation_id, message_id, timestamp, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json)`;
- `model_provider(id, provider_type, base_url, api_key, chat_model, embedding_model, timeout_seconds, cloud_privacy_confirmed, created_at, updated_at)`.

Add a unique index for message deduplication on `(source, conversation_id, message_id)`.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_sqlite_schema.py -v
```

Expected: schema test passes.

### Task 7: Import API

**Files:**
- Create: `backend/personaforge/api/imports.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_import_api.py`

- [ ] **Step 1: Write API tests**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_import_preview_returns_sender_stats() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/imports/preview",
        json={
            "conversation_id": "chat-1",
            "messages": [
                {"message_id": "1", "sender_id": "alice", "sender_name": "Alice", "content": "hello", "message_type": "text"}
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_messages"] == 1
    assert body["sender_stats"]["alice"]["message_count"] == 1


def test_import_preview_rejects_bad_payload() -> None:
    client = TestClient(create_app())

    response = client.post("/api/imports/preview", json={"messages": "not-a-list"})

    assert response.status_code == 400
```

- [ ] **Step 2: Implement route**

Add `POST /api/imports/preview` that parses JSON through `parse_wx_cli_json`, returns `ImportPreview`, and maps malformed import input to HTTP 400 without leaking local paths.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_import_api.py -v
```

Expected: API tests pass.

---

## Phase 3: Model Provider Configuration

### Task 8: Provider Models And Validation

**Files:**
- Create: `backend/personaforge/schemas/providers.py`
- Create: `backend/personaforge/services/providers.py`
- Create: `tests/unit/test_provider_config.py`

- [ ] **Step 1: Write provider tests**

```python
import pytest
from pydantic import ValidationError

from personaforge.schemas.providers import ProviderConfig


def test_cloud_provider_requires_api_key_and_privacy_confirmation() -> None:
    with pytest.raises(ValidationError):
        ProviderConfig(
            provider_type="cloud",
            base_url="https://api.openai.com/v1",
            chat_model="gpt-test",
            embedding_model="embed-test",
            cloud_privacy_confirmed=False,
        )


def test_local_provider_allows_missing_api_key() -> None:
    provider = ProviderConfig(
        provider_type="local",
        base_url="http://localhost:11434/v1",
        chat_model="local-chat",
        embedding_model="local-embed",
    )

    assert provider.api_key is None
```

- [ ] **Step 2: Implement provider config**

`ProviderConfig` must include `provider_type`, `base_url`, `api_key`, `chat_model`, `embedding_model`, `timeout`, and `cloud_privacy_confirmed`. Cloud providers require an API key and privacy confirmation before saving/enabling.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/unit/test_provider_config.py -v
```

Expected: provider validation tests pass.

### Task 9: Mock Provider Connection Test API

**Files:**
- Create: `backend/personaforge/api/providers.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_provider_api.py`

- [ ] **Step 1: Write API tests with mocked transport**

```python
from fastapi.testclient import TestClient

from personaforge.main import create_app


def test_provider_validation_rejects_cloud_without_confirmation() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/providers/validate",
        json={
            "provider_type": "cloud",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-test",
            "chat_model": "chat",
            "embedding_model": "embed",
            "cloud_privacy_confirmed": False,
        },
    )

    assert response.status_code == 422
```

- [ ] **Step 2: Implement route**

Add `POST /api/providers/validate` that validates provider config and returns a sanitized success/error payload. Actual remote calls can remain behind `ProviderConnectionTester`, which is mocked in tests and never uses real credentials by default.

- [ ] **Step 3: Verify Phase 3**

Run:

```powershell
pytest tests/unit/test_provider_config.py tests/api/test_provider_api.py -v
```

Expected: provider tests pass.

---

## Phase 4: Frontend MVP Shell

### Task 10: Vite React Shell

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/pages/ProviderPage.tsx`
- Create: `frontend/src/pages/ImportPage.tsx`

- [ ] **Step 1: Create React/Vite scaffold**

Use TypeScript with scripts:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "typecheck": "tsc --noEmit"
  },
  "dependencies": {
    "vite": "latest",
    "typescript": "latest",
    "react": "latest",
    "react-dom": "latest",
    "lucide-react": "latest"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "latest"
  }
}
```

Create `frontend/tsconfig.json` and `frontend/vite.config.ts` using the canonical versions in `docs/superpowers/plans/2026-05-13-personaforge-frontend-e2e-release-plan.md`, Task 1. Do not keep a second divergent TypeScript config in this MVP plan.

- [ ] **Step 2: Build first-screen app experience**

The first screen must be the actual tool, not a marketing page. Include tabs or segmented navigation for provider configuration and import preview. The cloud provider form must display the privacy notice before validation.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run typecheck
npm run build
```

Expected: typecheck and build pass.

### Task 11: Frontend Import Preview Flow

**Files:**
- Modify: `frontend/src/pages/ImportPage.tsx`
- Modify: `frontend/src/api/client.ts`

- [ ] **Step 1: Add preview request behavior**

Let users paste or upload JSON text, call `POST /api/imports/preview`, show sender stats, message type stats, and allow selecting the target sender.

- [ ] **Step 2: Add user-facing error states**

Bad JSON, bad import shape, and API failure must show concise errors without local paths or stack traces.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run typecheck
npm run build
```

Expected: frontend still builds.

---

## Phase 5: Wiki, Style, Retrieval, Chat, And Deletion

### Task 12: Wiki Source And Entry Storage

Non-executable historical milestone. Execute `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`, Tasks 7-9, for the full source ingestion, PDF safety, Wiki rebuild, and API contract.

### Task 13: Style Profile And Examples

Non-executable historical milestone. Execute `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`, Task 10, for the target-only style profile and style examples.

### Task 14: Retrieval Interface

Non-executable historical milestone. Execute `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`, Task 12, for embedding-provider-aware local vector indexing, retrieval status, and stale-index handling.

### Task 15: Chat Engine

Non-executable historical milestone. Execute `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`, Task 13, for backend chat orchestration, and `docs/superpowers/plans/2026-05-13-personaforge-frontend-e2e-release-plan.md`, Task 7, for the chat UI.

### Task 16: Data Deletion Closure

Non-executable historical milestone. Execute `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`, Task 14, for deletion backend closure, and `docs/superpowers/plans/2026-05-13-personaforge-frontend-e2e-release-plan.md`, Tasks 8-9, for deletion UI and E2E verification.

---

## Final Verification Gates

This top-level plan does not define an independent release gate. Use these canonical gates:

- Backend completion: `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`, **Backend Verification Gate**.
- Full MVP completion: `docs/superpowers/plans/2026-05-13-personaforge-frontend-e2e-release-plan.md`, **Final Release Gate**, preferably through `scripts/verify.ps1`.

Minimum acceptance remains:
- Import preview works for private and group chat JSON.
- Target sender selection marks only target messages.
- JSONL export includes all internal standard fields.
- Local and cloud provider configs validate through mock tests.
- Chat responses expose expandable citations in API data.
- Deleting the persona removes all local data and retrieval results.
