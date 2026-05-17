# PersonaForge V2 Knowledge Compiler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build PersonaForge V2: multi-persona management, async large chat import, isolated persona-aware knowledge management, an LLM-wiki-inspired knowledge compiler, Cytoscape.js graph browsing, hybrid-enhanced persona simulation, and full Chinese UI.

**Architecture:** Keep FastAPI, SQLite, React, and Vite as the core stack. Replace single-persona assumptions with explicit `persona_id` across APIs, services, retrieval, chat sessions, and UI. Treat knowledge as a compiled pipeline: source -> claim -> review -> entity/relation -> graph/retrieval. Use Cytoscape.js only in the frontend for analysis and browsing; SQLite remains the source of truth.

**Tech Stack:** Python 3.12, FastAPI, SQLite, Pydantic, pytest, httpx, React, Vite, TypeScript, Vitest, Playwright, Cytoscape.js, OpenAI-compatible chat/embedding providers.

---

## Execution Rules

- Do not implement this as one giant patch. Execute phase by phase.
- Before Task 1, execute Task 0. The repository was intentionally cleaned of old tests and test configs; Task 0 recreates the V2 test/release harness from a clean baseline.
- Use TDD for every behavior-bearing task: write failing tests, run them, implement the smallest passing code, then rerun targeted and aggregate checks.
- Keep worker write scopes disjoint. Do not let parallel workers edit the same schema, API contracts, package config, app route entry files, or shared client types at the same time.
- Do not send full chat logs, full prompts, API keys, local absolute paths, or other personas' private knowledge to any cloud provider.
- Keep all user-facing UI strings in Chinese. Internal identifiers, function names, database columns, enum values, and tests may remain English.
- Do not integrate an external LLM-wiki CLI and do not copy or port LLM-wiki source modules. Borrow the architecture only.
- Do not introduce Neo4j or a separate graph database in V2.
- Keep chat-record knowledge extraction manual. Imported chat logs default to style/example usage only; they become knowledge sources only when the user explicitly selects an import job and compiles it.
- In knowledge management UI, default to strict persona isolation. Shared knowledge is still owned by a persona and does not appear in another persona's management view by default.

## Canonical Execution Baseline

This plan assumes the current cleaned repository state:

- Old `tests/**`, `frontend/e2e/**`, frontend `*.test.*`, Vitest config, Playwright config, and old release scripts have been removed.
- `frontend/package.json` currently has only `dev`, `build`, and `typecheck` scripts.
- `frontend/tsconfig.json` may still mention test-only types until Task 0 reconciles it.
- `docs/superpowers/plans/2026-05-14-personaforge-v2-knowledge-compiler-plan.md` is the only retained executable plan.

Task 0 is therefore not optional. It restores only the V2 test harness needed to execute this plan; it must not resurrect old MVP tests or old MVP release plans.

## Global Test Contract

All backend API tests must use an in-memory SQLite database. Do not call `TestClient(create_app())` directly in tests, because that can open `data/personaforge.sqlite3` and contaminate local user data.

Use this helper in every backend API/integration/security/performance test:

```python
from tests.helpers import create_test_client


def test_example() -> None:
    client, connection = create_test_client()
    assert client.get("/health").status_code == 200
```

The helper is created in Task 0 and has this contract:

```python
def create_test_client() -> tuple[TestClient, sqlite3.Connection]:
    """Return a TestClient backed by an isolated in-memory database."""
```

Frontend component tests must use Vitest + Testing Library. E2E tests must use Playwright and must not require real cloud provider credentials. Cloud-provider behavior is tested through mocks or local OpenAI-compatible fakes.

## Canonical V2 API Decisions

- `persona_id` is required for every V2 mutation that reads, writes, compiles, deletes, retrieves, or chats against persona-bound data.
- Legacy routes may remain only as guarded compatibility routes. If more than one persona exists and a legacy route omits `persona_id`, return HTTP 409.
- New knowledge endpoints live under `/api/knowledge/*`. Existing `/api/wiki/*` endpoints may remain as compatibility wrappers, but the V2 frontend must call `/api/knowledge/*`.
- `wiki_source.source_type` is the legacy storage field. `source_kind` is the V2 API field. Services must map `source_kind` into `wiki_source.source_kind` when the column exists and into `source_type` for backward compatibility.
- `visibility` values are `private` and `shared`. Private data is visible only to its owner persona. Shared data is excluded from other personas' management UI by default, but can be included in chat retrieval when the user selects `personal_shared` scope.
- Import jobs never auto-compile chat records into knowledge. A chat import becomes a knowledge source only through an explicit user action on the knowledge page.

## Plan Hardening Review Log

This section records the required "check plan -> find problems -> modify plan" loops. Stop after five loops or after two consecutive loops find no new problems.

| Loop | Problems Found | Plan Modifications |
| --- | --- | --- |
| 1 | Test harness was removed during cleanup; final gate referenced missing `npm run test`, `npm run e2e`, Vitest, Playwright, and pytest config. Several backend tests used `TestClient(create_app())`, which can touch the real local SQLite database. Task 21 referenced deleted `frontend/e2e/personaforge-mvp.spec.ts`. | Added Task 0, Global Test Contract, canonical API decisions, restored test/release scripts as V2-only work, and changed E2E to create a new V2 spec instead of modifying deleted MVP specs. |
| 2 | New `/api/knowledge/*` routes were planned but `backend/personaforge/main.py` was not in the write scope, so the router could be implemented but never mounted. V2 deletion requirements did not explicitly include new `persona_alias`, `wiki_claim`, `wiki_entity`, and `wiki_relation` tables. SQLite migration wording did not spell out safe nullable/default additions. E2E/security/performance tasks were checklist-only and lacked executable test skeletons. | Added router mounting to Task 7, expanded Task 3 deletion scope, tightened Task 1 migration rules, and replaced checklist-only release tasks with concrete Playwright/pytest skeletons. |
| 3 | Several tasks still used abstract `Cover:` / `Assert:` / `Test should` instructions. New security/performance examples referenced `personaforge.api.client_redaction` and `assemble_chat_context` without defining when those modules/functions are created. Golden evaluation had metrics but no fixture or test body. | Replaced abstract task text with concrete test skeletons, moved redaction helper creation into Task 22, added `assemble_chat_context` to Task 18 files and contract, and made Task 24 define fixture shape plus assertions. |
| 4 | No new executable-plan problems found. Placeholder scan hits were limited to this review log's historical descriptions. Mojibake scan found no corrupted Chinese in the plan body. | No task changes required. |
| 5 | No new executable-plan problems found. Final consistency scan confirmed Task 0 exists, V2 test harness restoration is explicit, `/api/knowledge` router mounting is covered, required provider-free retrieval/chat boundaries are defined, and no old MVP E2E modify path remains. | No task changes required. Terminated after two consecutive clean review loops. |

## Target Navigation

Final left navigation:

```text
聊天
人物画像管理
知识库管理
设置
```

Removed as top-level tabs:

```text
Import
Wiki
Style
Delete
Provider
```

Mapped locations:

```text
Import -> 人物画像管理 / 聊天记录导入
Style -> 人物画像管理 / 风格画像
Delete -> 人物画像管理 / 删除画像
Wiki -> 知识库管理
Provider -> 设置
```

## Target Repository Layout

This is the expected V2 layout after all phases. Existing files may be modified rather than recreated.

```text
G:/Code/PersonaForge/
  backend/personaforge/
    api/
      chat.py
      imports.py
      knowledge.py
      personas.py
      providers.py
      retrieval.py
      style.py
    schemas/
      chat.py
      imports.py
      knowledge.py
      messages.py
      personas.py
      providers.py
      style.py
    services/
      chat.py
      deletion.py
      hybrid_enhancement.py
      import_jobs.py
      knowledge_compile.py
      knowledge_graph.py
      knowledge_sources.py
      personas.py
      retrieval.py
      style.py
      style_context.py
  frontend/src/
    api/client.ts
    components/
      KnowledgeGraph.tsx
    pages/
      ChatPage.tsx
      KnowledgePage.tsx
      PersonaPage.tsx
      SettingsPage.tsx
  tests/
    helpers.py
    conftest.py
    api/
    integration/
    performance/
    security/
  frontend/e2e/
    personaforge-v2.spec.ts
```

---

## Phase 0: V2 Test And Release Harness

### Task 0: Restore V2-Only Test Infrastructure

**Files:**
- Modify: `pyproject.toml`
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`
- Modify: `frontend/tsconfig.json`
- Create: `tests/helpers.py`
- Create: `tests/conftest.py`
- Create: `tests/unit/test_test_harness.py`
- Create: `frontend/vitest.config.ts`
- Create: `frontend/src/test/setup.ts`
- Create: `frontend/src/test/harness.test.tsx`
- Create: `frontend/playwright.config.ts`
- Create: `scripts/verify.ps1`

- [ ] **Step 1: Restore backend pytest configuration**

Add this section to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["backend"]
asyncio_mode = "auto"
markers = [
  "performance: performance and large-data checks",
  "security: privacy, redaction, deletion, and isolation checks",
  "e2e: browser-level end-to-end checks"
]
```

- [ ] **Step 2: Create isolated backend test helper**

Create `tests/helpers.py`:

```python
import sqlite3

from fastapi.testclient import TestClient

from personaforge.db.schema import initialize_schema
from personaforge.db.sqlite import get_connection
from personaforge.main import create_app


def create_test_client() -> tuple[TestClient, sqlite3.Connection]:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: connection
    return TestClient(app), connection
```

Create `tests/conftest.py`:

```python
import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_test_client


@pytest.fixture()
def client_with_db() -> Iterator[tuple[TestClient, sqlite3.Connection]]:
    client, connection = create_test_client()
    try:
        yield client, connection
    finally:
        connection.close()
```

Create `tests/unit/test_test_harness.py`:

```python
from tests.helpers import create_test_client


def test_test_harness_uses_in_memory_database() -> None:
    client, connection = create_test_client()

    assert client.get("/health").json() == {"status": "ok"}
    database_rows = connection.execute("pragma database_list").fetchall()
    assert database_rows[0]["file"] == ""
```

- [ ] **Step 3: Restore frontend test dependencies and scripts**

Modify `frontend/package.json` so it contains these scripts:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build --configLoader runner",
    "typecheck": "tsc --noEmit",
    "test": "vitest run",
    "test:watch": "vitest",
    "e2e": "playwright test"
  }
}
```

Add these dev dependencies:

```json
{
  "devDependencies": {
    "@playwright/test": "^1.60.0",
    "@testing-library/jest-dom": "latest",
    "@testing-library/react": "latest",
    "@testing-library/user-event": "latest",
    "jsdom": "latest",
    "vitest": "latest"
  }
}
```

Run:

```powershell
cd frontend
npm.cmd install
```

Expected: `frontend/package-lock.json` is updated and no install errors occur.

- [ ] **Step 4: Restore Vitest config and smoke test**

Create `frontend/vitest.config.ts`:

```ts
import react from "@vitejs/plugin-react";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  cacheDir: ".vite-cache",
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(dirname, "./src")
    }
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts"
  }
});
```

Create `frontend/src/test/setup.ts`:

```ts
import "@testing-library/jest-dom/vitest";
```

Create `frontend/src/test/harness.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

function HarnessButton() {
  return <button type="button">测试按钮</button>;
}

describe("frontend test harness", () => {
  it("renders with Testing Library matchers", () => {
    render(<HarnessButton />);

    expect(screen.getByRole("button", { name: "测试按钮" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 5: Restore Playwright config**

Create `frontend/playwright.config.ts`:

```ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: {
    timeout: 10_000
  },
  fullyParallel: false,
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure"
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] }
    }
  ],
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 5173",
    url: "http://127.0.0.1:5173",
    reuseExistingServer: true,
    timeout: 120_000
  }
});
```

- [ ] **Step 6: Reconcile TypeScript config**

Modify `frontend/tsconfig.json` so test files and configs are included after Task 0:

```json
{
  "compilerOptions": {
    "types": ["vitest/globals", "@testing-library/jest-dom", "node"]
  },
  "include": ["src", "e2e", "vite.config.ts", "vitest.config.ts", "playwright.config.ts"]
}
```

- [ ] **Step 7: Restore canonical verification script**

Create `scripts/verify.ps1`:

```powershell
$ErrorActionPreference = "Stop"

python -m pytest -v

Push-Location frontend
try {
  npm run test
  npm run typecheck
  npm run build
  npm run e2e
}
finally {
  Pop-Location
}
```

- [ ] **Step 8: Verify harness**

Run:

```powershell
python -m pytest tests/unit/test_test_harness.py -v
cd frontend
npm run test -- src/test/harness.test.tsx
npm run typecheck
```

Expected: backend harness test passes, frontend harness test passes, and TypeScript typecheck passes.

Commit:

```powershell
git add pyproject.toml frontend/package.json frontend/package-lock.json frontend/tsconfig.json frontend/vitest.config.ts frontend/playwright.config.ts frontend/src/test tests scripts/verify.ps1
git commit -m "test: restore v2 verification harness"
```

## Phase 1: Schema And Data Boundary Upgrade

### Task 1: Add V2 Schema Migrations

**Files:**
- Modify: `backend/personaforge/db/schema.py`
- Create: `tests/integration/test_v2_schema.py`

- [ ] **Step 1: Write failing schema tests**

Create tests that assert V2 fields and tables exist after `initialize_schema`.

```python
import sqlite3

from personaforge.db.schema import initialize_schema


def columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"pragma table_info({table})")}


def test_v2_schema_adds_persona_label_aliases_and_async_import_fields() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    assert {"label", "display_name", "target_sender_id"} <= columns(connection, "persona")
    assert {
        "id",
        "persona_id",
        "alias_type",
        "alias_value",
        "source_label",
        "created_at",
    } <= columns(connection, "persona_alias")
    assert {
        "progress_current",
        "progress_total",
        "error_summary",
        "staging_path",
        "preview_json",
        "updated_at",
    } <= columns(connection, "import_job")


def test_v2_schema_adds_knowledge_compiler_tables() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    table_names = {
        row[0]
        for row in connection.execute("select name from sqlite_master where type = 'table'")
    }
    assert {"wiki_claim", "wiki_entity", "wiki_relation"} <= table_names
    assert {
        "persona_id",
        "source_id",
        "claim_type",
        "status",
        "text",
        "subject_text",
        "predicate",
        "object_text",
        "confidence",
        "evidence_quote",
        "location_json",
    } <= columns(connection, "wiki_claim")
    assert {
        "persona_id",
        "entity_type",
        "name",
        "normalized_name",
        "metadata_json",
    } <= columns(connection, "wiki_entity")
    assert {
        "persona_id",
        "source_claim_id",
        "from_entity_id",
        "to_entity_id",
        "relation_type",
        "confidence",
        "status",
        "metadata_json",
    } <= columns(connection, "wiki_relation")


def test_wiki_source_has_v2_binding_visibility_and_hash_columns() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)

    assert {
        "persona_id",
        "visibility",
        "source_kind",
        "content_hash",
        "linked_import_job_id",
    } <= columns(connection, "wiki_source")


def test_v2_schema_is_idempotent() -> None:
    connection = sqlite3.connect(":memory:")

    initialize_schema(connection)
    initialize_schema(connection)

    migrations = connection.execute("select version from schema_migration order by version").fetchall()
    assert len(migrations) == len({row[0] for row in migrations})
```

- [ ] **Step 2: Implement migrations**

Add a new ordered migration after the existing migrations. Do not edit already-applied migrations in a way that breaks existing local databases.

Required schema intent:

```text
persona:
  id, label, display_name, target_sender_id, created_at, updated_at

persona_alias:
  id, persona_id, alias_type, alias_value, source_label, created_at

import_job:
  id, persona_id, source, status, target_sender_id, message_count,
  progress_current, progress_total, error_summary, staging_path,
  preview_json, created_at, updated_at

wiki_source:
  id, persona_id, source_type, source_kind, visibility, filename,
  content_text, content_hash, linked_import_job_id,
  metadata_json, created_at, deleted_at

wiki_claim:
  id, persona_id, source_id, claim_type, status, text,
  subject_text, predicate, object_text,
  confidence, evidence_quote, location_json,
  created_at, updated_at

wiki_entity:
  id, persona_id, entity_type, name, normalized_name,
  metadata_json, created_at, updated_at

wiki_relation:
  id, persona_id, source_claim_id,
  from_entity_id, to_entity_id, relation_type,
  confidence, status, metadata_json, created_at, updated_at
```

Use additive `alter table` statements for existing tables and `create table if not exists` for new tables. SQLite cannot safely add a non-null column without a default to an existing populated table, so every added existing-table column must be nullable or have a deterministic default. Backfill `persona.label` from existing `display_name` or `id` using a stable safe label, then create the unique label index only after labels are populated.

Required indexes:

```sql
create unique index if not exists ux_persona_label on persona(label);

create unique index if not exists ux_persona_alias_value
on persona_alias(persona_id, alias_type, alias_value);

create unique index if not exists ux_wiki_claim_source_text
on wiki_claim(persona_id, source_id, text);

create unique index if not exists ux_wiki_entity_normalized
on wiki_entity(persona_id, entity_type, normalized_name);

create unique index if not exists ux_wiki_relation_claim_type
on wiki_relation(persona_id, source_claim_id, relation_type, from_entity_id, to_entity_id);
```

Update vector uniqueness to include `persona_id`. If SQLite cannot drop the existing unique index safely in one migration, create a new V2 index and keep retrieval writes using the stricter V2 identity.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_v2_schema.py -v
```

Expected: all V2 schema tests pass.

### Task 2: Replace Single-Persona Helpers

**Files:**
- Modify: `backend/personaforge/api/wiki.py`
- Modify: `backend/personaforge/api/style.py`
- Modify: `backend/personaforge/api/retrieval.py`
- Modify: `backend/personaforge/api/chat.py`
- Modify: `backend/personaforge/api/personas.py`
- Create: `tests/api/test_persona_scoping_api.py`

- [ ] **Step 1: Write failing scoping tests**

Create tests that insert two personas and verify routes do not silently pick the first persona.

```python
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
```

- [ ] **Step 2: Update API contracts**

Rules:
- All V2 routes must accept explicit `persona_id` in path, query, or request body.
- Compatibility endpoints may exist only when zero or one persona exists.
- If multiple personas exist and a legacy route has no `persona_id`, return HTTP 409 with a Chinese-safe detail string after UI translation.
- Do not delete or mutate any persona based on `order by created_at limit 1`.

- [ ] **Step 3: Verify no accidental first-persona selection remains**

Run:

```powershell
rg "select id from persona" backend/personaforge
pytest tests/api/test_persona_scoping_api.py -v
```

Expected: remaining `select id from persona` occurrences are either gone or limited to explicit compatibility helpers guarded by multi-persona checks.

---

## Phase 2: Persona Management

### Task 3: Persona Service And API

**Files:**
- Create: `backend/personaforge/services/personas.py`
- Modify: `backend/personaforge/api/personas.py`
- Create: `backend/personaforge/schemas/personas.py`
- Create: `tests/api/test_personas_api.py`

- [ ] **Step 1: Write failing API tests**

```python
from tests.helpers import create_test_client


def test_create_and_list_personas() -> None:
    client, _ = create_test_client()

    create_response = client.post(
        "/api/personas",
        json={"label": "russell", "display_name": "Russell"},
    )

    assert create_response.status_code == 200
    persona_id = create_response.json()["persona_id"]

    list_response = client.get("/api/personas")
    assert list_response.status_code == 200
    assert list_response.json()["personas"][0]["id"] == persona_id
    assert list_response.json()["personas"][0]["label"] == "russell"


def test_create_persona_rejects_duplicate_label() -> None:
    client, _ = create_test_client()
    payload = {"label": "russell", "display_name": "Russell"}

    assert client.post("/api/personas", json=payload).status_code == 200
    duplicate = client.post("/api/personas", json=payload)

    assert duplicate.status_code == 409


def test_delete_specific_persona_does_not_delete_other_persona() -> None:
    client, _ = create_test_client()
    first = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()
    second = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()

    response = client.delete(f"/api/personas/{first['persona_id']}")

    assert response.status_code == 200
    labels = [persona["label"] for persona in client.get("/api/personas").json()["personas"]]
    assert labels == ["bob"]
    assert second["persona_id"]
```

- [ ] **Step 2: Implement schemas**

Define:

```python
class PersonaCreateRequest(BaseModel):
    label: str
    display_name: str
    target_sender_id: str | None = None


class PersonaUpdateRequest(BaseModel):
    label: str | None = None
    display_name: str | None = None


class PersonaView(BaseModel):
    id: str
    label: str
    display_name: str
    target_sender_id: str | None = None
    alias_count: int = 0
    message_count: int = 0
    source_count: int = 0
    created_at: str
    updated_at: str | None = None
```

Label validation:
- trim whitespace;
- require 1-64 characters;
- allow letters, digits, `_`, `-`, and CJK characters;
- reject path separators and control characters.

- [ ] **Step 3: Implement service and routes**

Required routes:

```text
GET    /api/personas
POST   /api/personas
PATCH  /api/personas/{persona_id}
GET    /api/personas/{persona_id}/aliases
DELETE /api/personas/{persona_id}
```

Deletion must call the existing deletion service with explicit `persona_id`.

Update `backend/personaforge/services/deletion.py` so deleting a persona removes V2-owned rows from:

```text
persona_alias
wiki_relation
wiki_entity
wiki_claim
wiki_entry_source
wiki_entry
wiki_source
style_example
style_profile
vector_index_item
message
import_job
authorization
chat_session
chat_message
persona
```

The response `counts` must include the V2 tables even when the count is zero.

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/api/test_personas_api.py -v
```

Expected: persona API tests pass.

### Task 4: Persona Management UI

**Files:**
- Create: `frontend/src/pages/PersonaPage.tsx`
- Create: `frontend/src/pages/PersonaPage.test.tsx`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/api/client.ts`

- [ ] **Step 1: Write failing UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PersonaPage } from "./PersonaPage";


describe("PersonaPage", () => {
  it("creates a persona and shows it in the list", async () => {
    const api = {
      listPersonas: vi.fn(async () => ({ personas: [] })),
      createPersona: vi.fn(async () => ({ persona_id: "p1" })),
      updatePersona: vi.fn(async () => undefined),
      deletePersonaById: vi.fn(async () => ({ deleted: true, counts: {} })),
      listPersonaAliases: vi.fn(async () => ({ aliases: [] })),
    };

    render(<PersonaPage api={api} />);

    await userEvent.type(screen.getByLabelText("人物标签"), "russell");
    await userEvent.type(screen.getByLabelText("显示名称"), "Russell");
    await userEvent.click(screen.getByRole("button", { name: "创建画像" }));

    expect(api.createPersona).toHaveBeenCalledWith({
      label: "russell",
      display_name: "Russell",
    });
  });
});
```

- [ ] **Step 2: Implement page**

Chinese UI sections:

```text
人物画像管理
画像列表
创建画像
聊天记录导入
风格画像
删除画像
```

Rules:
- Show persona list.
- Allow create persona with label and display name.
- Show aliases and data counts when selected.
- Move existing import/style/delete UI behavior under this page in later phases.
- Delete requires typing `DELETE` or a Chinese confirmation phrase chosen consistently across tests.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- PersonaPage.test.tsx
npm run typecheck
```

Expected: Persona page tests and typecheck pass.

---

## Phase 3: Async Large Import

### Task 5: Async Import Job Backend

**Files:**
- Create: `backend/personaforge/services/import_jobs.py`
- Modify: `backend/personaforge/api/imports.py`
- Create: `tests/api/test_async_import_jobs_api.py`
- Create: `tests/performance/test_async_import_performance.py`

- [ ] **Step 1: Write failing async job tests**

```python
from tests.helpers import create_test_client


def test_async_import_job_creates_preview_and_commits_to_persona() -> None:
    client, _ = create_test_client()
    persona_id = client.post(
        "/api/personas",
        json={"label": "russell", "display_name": "Russell"},
    ).json()["persona_id"]

    create_response = client.post(
        "/api/import-jobs",
        json={
            "source_label": "wx-cli",
            "payload": {
                "conversation_id": "chat-1",
                "messages": [
                    {
                        "message_id": "1",
                        "sender_id": "russell_sender",
                        "sender_name": "Russell",
                        "content": "hello",
                        "message_type": "text",
                    }
                ],
            },
        },
    )

    assert create_response.status_code == 200
    job_id = create_response.json()["job_id"]

    status_response = client.get(f"/api/import-jobs/{job_id}")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "preview_ready"
    assert status_response.json()["preview"]["sender_stats"]["russell_sender"]["message_count"] == 1

    commit_response = client.post(
        f"/api/import-jobs/{job_id}/commit",
        json={"persona_id": persona_id, "target_sender_id": "russell_sender", "authorization_note": "已授权"},
    )

    assert commit_response.status_code == 200
    assert commit_response.json()["inserted_messages"] == 1
```

- [ ] **Step 2: Implement service**

Required statuses:

```text
pending
previewing
preview_ready
committing
completed
failed
cancelled
```

Rules:
- Create import preview job from uploaded JSON or pasted JSON.
- Store staging content in a controlled local staging directory for large files.
- Persist preview summary into `import_job.preview_json`.
- Track `progress_current`, `progress_total`, and `status`.
- Commit selected sender into explicit `persona_id`.
- Add persona aliases from sender name, sender id, file name, and source label.
- Support retry after failed job when safe.
- Deduplicate repeated message imports.

Required routes:

```text
POST /api/import-jobs
GET  /api/import-jobs/{job_id}
POST /api/import-jobs/{job_id}/commit
GET  /api/import-jobs/{job_id}/messages.jsonl
```

- [ ] **Step 3: Add performance test**

Create a synthetic 80,000-message payload and assert the preview job reaches `preview_ready` and exposes progress fields. The test may run in-process, but it must exercise the V2 job service rather than the old synchronous preview-only route.

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/api/test_async_import_jobs_api.py -v
pytest tests/performance/test_async_import_performance.py -v -m performance
```

Expected: async import API and performance smoke tests pass.

### Task 6: Async Import UI

**Files:**
- Modify: `frontend/src/pages/PersonaPage.tsx`
- Create: `frontend/src/pages/PersonaImportSection.tsx`
- Create: `frontend/src/pages/PersonaImportSection.test.tsx`
- Modify: `frontend/src/api/client.ts`

- [ ] **Step 1: Write failing UI test**

Create `frontend/src/pages/PersonaImportSection.test.tsx`:

```tsx
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PersonaImportSection } from "./PersonaImportSection";


describe("PersonaImportSection", () => {
  it("uploads a chat file, shows progress, shows sender preview, and commits to selected persona", async () => {
    const api = {
      createImportJob: vi.fn(async () => ({ job_id: "job-1" })),
      getImportJob: vi.fn(async () => ({
        job_id: "job-1",
        status: "preview_ready",
        progress_current: 1,
        progress_total: 1,
        preview: {
          total_messages: 1,
          sender_stats: {
            russell_sender: {
              sender_id: "russell_sender",
              display_name: "Russell",
              aliases: [],
              message_count: 1,
            },
          },
          message_type_stats: { text: 1 },
        },
      })),
      commitImportJob: vi.fn(async () => ({
        persona_id: "p1",
        import_job_id: "job-1",
        inserted_messages: 1,
        skipped_duplicates: 0,
        status: "completed",
      })),
    };
    const file = new File(
      [JSON.stringify({ conversation_id: "c1", messages: [] })],
      "russell-chat.json",
      { type: "application/json" },
    );

    render(<PersonaImportSection api={api} selectedPersonaId="p1" />);

    await userEvent.upload(screen.getByLabelText("聊天记录文件"), file);
    await waitFor(() => expect(api.createImportJob).toHaveBeenCalled());

    expect(await screen.findByText("预览完成")).toBeInTheDocument();
    expect(screen.getByText("Russell")).toBeInTheDocument();
    expect(screen.getByText("1 / 1")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("radio", { name: "Russell" }));
    await userEvent.type(screen.getByLabelText("授权说明"), "已获得授权");
    await userEvent.click(screen.getByRole("button", { name: "提交导入" }));

    expect(api.commitImportJob).toHaveBeenCalledWith("job-1", {
      persona_id: "p1",
      target_sender_id: "russell_sender",
      authorization_note: "已获得授权",
    });
    expect(await screen.findByText("已导入 1 条，跳过 0 条")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement import section**

Rules:
- Replace textarea-first large JSON flow with file-first import.
- Keep paste JSON only for small test payloads and manual debugging.
- Create job on upload.
- Poll job status.
- Render progress bar and current status in Chinese.
- Show sender preview after `preview_ready`.
- Commit to selected persona.
- Show inserted/skipped counts.
- Provide JSONL export link after completion.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- PersonaImportSection.test.tsx
npm run typecheck
```

Expected: async import UI tests and typecheck pass.

---

## Phase 4: Knowledge Compiler Backend

### Task 7: Knowledge Source API With Persona Isolation

**Files:**
- Create: `backend/personaforge/api/knowledge.py`
- Create: `backend/personaforge/services/knowledge_sources.py`
- Create: `backend/personaforge/schemas/knowledge.py`
- Modify: `backend/personaforge/main.py`
- Create: `tests/api/test_knowledge_sources_api.py`

- [ ] **Step 1: Write failing tests**

```python
from tests.helpers import create_test_client


def test_create_knowledge_source_requires_persona_and_visibility() -> None:
    client, _ = create_test_client()
    persona_id = client.post(
        "/api/personas",
        json={"label": "russell", "display_name": "Russell"},
    ).json()["persona_id"]

    response = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Russell likes coffee.",
            "filename": None,
        },
    )

    assert response.status_code == 200
    source_id = response.json()["source_id"]
    list_response = client.get(f"/api/knowledge/sources?persona_id={persona_id}")
    assert list_response.json()["sources"][0]["id"] == source_id


def test_knowledge_source_list_is_persona_isolated() -> None:
    client, _ = create_test_client()
    p1 = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    p2 = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    client.post(
        "/api/knowledge/sources",
        json={"persona_id": p1, "source_kind": "manual", "visibility": "private", "content": "Alice likes tea."},
    )

    response = client.get(f"/api/knowledge/sources?persona_id={p2}")

    assert response.status_code == 200
    assert response.json()["sources"] == []
```

- [ ] **Step 2: Implement schemas and service**

Supported `source_kind` values:

```text
manual
markdown
txt
pdf
chat_import
```

Supported `visibility` values:

```text
private
shared
```

Rules:
- Adding a source requires `persona_id`.
- Chat import source requires explicit `linked_import_job_id`.
- Chat import sources are never auto-compiled.
- Management list defaults to selected persona only.
- Shared knowledge remains owned by its persona.

Required routes:

```text
GET    /api/knowledge/sources?persona_id=...
POST   /api/knowledge/sources
DELETE /api/knowledge/sources/{source_id}?persona_id=...
```

Mount the new router in `backend/personaforge/main.py`:

```python
from personaforge.api.knowledge import router as knowledge_router

app.include_router(knowledge_router)
```

Keep `wiki_router` mounted for compatibility unless a later task explicitly removes all `/api/wiki/*` callers.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_knowledge_sources_api.py -v
```

Expected: knowledge source API tests pass.

### Task 8: Claim Extraction And Review

**Files:**
- Create: `backend/personaforge/services/knowledge_compile.py`
- Create: `tests/integration/test_knowledge_compile.py`

- [ ] **Step 1: Write failing compile tests**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.knowledge_compile import compile_source_to_claims


def test_compile_source_creates_pending_claims_with_evidence() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, label, display_name, created_at, updated_at) values('p1', 'russell', 'Russell', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_source(id, persona_id, source_type, source_kind, visibility, content_text, content_hash, metadata_json, created_at)
        values('s1', 'p1', 'manual', 'manual', 'private', 'Russell likes coffee.', 'hash', '{}', 'now')
        """
    )

    result = compile_source_to_claims(connection, persona_id="p1", source_id="s1")

    assert result.created_claim_count == 1
    row = connection.execute("select status, evidence_quote from wiki_claim").fetchone()
    assert row["status"] == "pending"
    assert row["evidence_quote"] == "Russell likes coffee."
```

- [ ] **Step 2: Implement deterministic baseline compiler**

Rules:
- Extract atom claims from source text.
- Store generated claims as `pending` by default.
- Mark obvious conflicts as `conflict`.
- Never create `confirmed` automatically.
- Preserve evidence quote and source location.
- Rebuild from unchanged source idempotently.
- Delete or reject stale derived data when source is deleted.

Claim types:

```text
fact
timeline
relationship
preference
opinion
boundary
note
```

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_knowledge_compile.py -v
```

Expected: compiler tests pass.

### Task 9: Claim API

**Files:**
- Modify: `backend/personaforge/api/knowledge.py`
- Create: `tests/api/test_knowledge_claims_api.py`

- [ ] **Step 1: Write failing API tests**

Create `tests/api/test_knowledge_claims_api.py`:

```python
from tests.helpers import create_test_client


def create_persona(client, label: str) -> str:
    return client.post("/api/personas", json={"label": label, "display_name": label.title()}).json()["persona_id"]


def create_source(client, persona_id: str, content: str) -> str:
    return client.post(
        "/api/knowledge/sources",
        json={"persona_id": persona_id, "source_kind": "manual", "visibility": "private", "content": content},
    ).json()["source_id"]


def test_compile_list_confirm_reject_and_conflict_claims() -> None:
    client, _ = create_test_client()
    persona_id = create_persona(client, "russell")
    source_id = create_source(client, persona_id, "Russell likes coffee.")

    compile_response = client.post("/api/knowledge/compile", json={"persona_id": persona_id, "source_id": source_id})
    assert compile_response.status_code == 200
    assert compile_response.json()["created_claim_count"] == 1

    claims_response = client.get(f"/api/knowledge/claims?persona_id={persona_id}")
    assert claims_response.status_code == 200
    claim_id = claims_response.json()["claims"][0]["id"]
    assert claims_response.json()["claims"][0]["status"] == "pending"

    confirm_response = client.patch(
        f"/api/knowledge/claims/{claim_id}",
        json={"persona_id": persona_id, "status": "confirmed"},
    )
    assert confirm_response.status_code == 200

    conflict_response = client.patch(
        f"/api/knowledge/claims/{claim_id}",
        json={"persona_id": persona_id, "status": "conflict"},
    )
    assert conflict_response.status_code == 200

    delete_response = client.delete(f"/api/knowledge/claims/{claim_id}?persona_id={persona_id}")
    assert delete_response.status_code == 200


def test_persona_cannot_update_other_personas_claim() -> None:
    client, connection = create_test_client()
    alice = create_persona(client, "alice")
    bob = create_persona(client, "bob")
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values('claim-bob', ?, null, 'fact', 'pending', 'Bob likes tea.',
               'Bob', 'likes', 'tea', 1.0, 'Bob likes tea.', '{}', 'now', 'now')
        """,
        (bob,),
    )
    connection.commit()

    response = client.patch(
        "/api/knowledge/claims/claim-bob",
        json={"persona_id": alice, "status": "confirmed"},
    )

    assert response.status_code == 404
```

- [ ] **Step 2: Implement routes**

Required routes:

```text
POST   /api/knowledge/compile
GET    /api/knowledge/claims?persona_id=...
PATCH  /api/knowledge/claims/{claim_id}
DELETE /api/knowledge/claims/{claim_id}
```

Patch request fields:

```json
{
  "persona_id": "persona_1",
  "status": "confirmed"
}
```

Allowed status transitions:

```text
pending -> confirmed
pending -> rejected
pending -> conflict
conflict -> pending
confirmed -> pending
```

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_knowledge_claims_api.py -v
```

Expected: claim API tests pass.

### Task 10: Entity And Relation Derivation

**Files:**
- Create: `backend/personaforge/services/knowledge_graph.py`
- Create: `tests/integration/test_knowledge_graph_derivation.py`

- [ ] **Step 1: Write failing graph derivation tests**

```python
import sqlite3

from personaforge.db.schema import initialize_schema
from personaforge.services.knowledge_graph import rebuild_graph_for_persona


def test_confirmed_claim_derives_persona_entity_and_preference_relation() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_schema(connection)
    connection.execute(
        "insert into persona(id, label, display_name, created_at, updated_at) values('p1', 'russell', 'Russell', 'now', 'now')"
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, claim_type, status, text, subject_text, predicate, object_text,
            confidence, evidence_quote, location_json, created_at, updated_at
        )
        values('c1', 'p1', 'preference', 'confirmed', 'Russell likes coffee.', 'Russell', 'prefers', 'coffee', 1.0, 'Russell likes coffee.', '{}', 'now', 'now')
        """
    )

    result = rebuild_graph_for_persona(connection, persona_id="p1")

    assert result.entity_count >= 2
    assert result.relation_count == 1
    relation = connection.execute("select relation_type, source_claim_id from wiki_relation").fetchone()
    assert relation["relation_type"] == "prefers"
    assert relation["source_claim_id"] == "c1"
```

- [ ] **Step 2: Implement graph derivation**

Core node types:

```text
persona
source
claim
person
place
organization
preference
event
boundary
topic
```

Core relation types:

```text
has_claim
cited_by
prefers
dislikes
knows
works_at
lives_in
has_boundary
mentions
conflicts_with
```

Rules:
- Derive person node from persona.
- Derive source nodes.
- Derive claim nodes.
- Derive entity nodes for relationship objects, places, organizations, preferences, boundaries, events.
- Derive relation edges from claim predicates.
- Every relation must reference `source_claim_id`.
- Deleting or rejecting a claim removes derived relations.
- Conflict claims appear visually as conflict nodes/edges but do not count as confirmed facts.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_knowledge_graph_derivation.py -v
```

Expected: graph derivation tests pass.

### Task 11: Cytoscape Graph API

**Files:**
- Modify: `backend/personaforge/api/knowledge.py`
- Create: `tests/api/test_knowledge_graph_api.py`

- [ ] **Step 1: Write failing graph API tests**

Create `tests/api/test_knowledge_graph_api.py`:

```python
from tests.helpers import create_test_client


def create_persona(client, label: str) -> str:
    return client.post("/api/personas", json={"label": label, "display_name": label.title()}).json()["persona_id"]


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
```

- [ ] **Step 2: Implement route**

Required route:

```text
GET /api/knowledge/graph?persona_id=...&scope=personal&status=confirmed&type=preference&source_id=...
```

Response shape:

```json
{
  "nodes": [
    {
      "data": {
        "id": "entity_1",
        "label": "Russell",
        "type": "persona",
        "status": "confirmed",
        "persona_id": "persona_1",
        "source_id": null,
        "claim_id": null
      }
    }
  ],
  "edges": [
    {
      "data": {
        "id": "edge_1",
        "source": "persona_1",
        "target": "entity_1",
        "label": "prefers",
        "relation_type": "prefers",
        "claim_id": "claim_1",
        "status": "confirmed"
      }
    }
  ],
  "truncated": false,
  "counts": {
    "nodes": 1,
    "edges": 1,
    "confirmed": 1,
    "pending": 0,
    "conflict": 0
  }
}
```

Graph API rules:
- Return Cytoscape-compatible elements.
- Filter by persona.
- Filter by claim status, type, and source.
- Support `scope=personal|personal_shared`.
- In management mode, default to personal only.
- Limit graph size and return `truncated=true` when capped.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_knowledge_graph_api.py -v
```

Expected: graph API tests pass.

---

## Phase 5: Knowledge Management UI

### Task 12: Knowledge Page Skeleton

**Files:**
- Create: `frontend/src/pages/KnowledgePage.tsx`
- Create: `frontend/src/pages/KnowledgePage.test.tsx`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/api/client.ts`

- [ ] **Step 1: Write failing page skeleton test**

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { KnowledgePage } from "./KnowledgePage";


describe("KnowledgePage", () => {
  it("shows persona-isolated knowledge management tabs", async () => {
    const api = {
      listPersonas: vi.fn(async () => ({
        personas: [{ id: "p1", label: "russell", display_name: "Russell" }],
      })),
      listKnowledgeSources: vi.fn(async () => ({ sources: [] })),
      listKnowledgeClaims: vi.fn(async () => ({ claims: [] })),
      getKnowledgeGraph: vi.fn(async () => ({ nodes: [], edges: [], truncated: false, counts: {} })),
    };

    render(<KnowledgePage api={api} />);

    expect(await screen.findByText("知识库管理")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "来源库" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "断言库" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "审核队列" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "知识图谱" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "编译记录" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement page skeleton**

Rules:
- Add top-level `知识库管理`.
- Add persona selector.
- Default view strictly scoped to selected persona.
- Add tabs: `来源库`, `断言库`, `审核队列`, `知识图谱`, `编译记录`.
- Show empty state when no persona selected.
- Do not show an all-person mixed list.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- KnowledgePage.test.tsx
npm run typecheck
```

Expected: knowledge page skeleton tests and typecheck pass.

### Task 13: Source And Claim Management UI

**Files:**
- Modify: `frontend/src/pages/KnowledgePage.tsx`
- Create: `frontend/src/pages/KnowledgeSourceClaim.test.tsx`

- [ ] **Step 1: Write failing source/claim test**

Create `frontend/src/pages/KnowledgeSourceClaim.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { KnowledgePage } from "./KnowledgePage";


describe("Knowledge source and claim management", () => {
  it("binds added knowledge and claim actions to the selected persona", async () => {
    const api = {
      listPersonas: vi.fn(async () => ({ personas: [{ id: "p1", label: "russell", display_name: "Russell" }] })),
      listKnowledgeSources: vi.fn(async () => ({ sources: [] })),
      listKnowledgeClaims: vi.fn(async () => ({
        claims: [{ id: "c1", text: "Russell likes coffee.", status: "pending", evidence_quote: "Russell likes coffee." }],
      })),
      getKnowledgeGraph: vi.fn(async () => ({ nodes: [], edges: [], truncated: false, counts: {} })),
      createKnowledgeSource: vi.fn(async () => ({ source_id: "s1" })),
      compileKnowledgeSource: vi.fn(async () => ({ created_claim_count: 1 })),
      updateKnowledgeClaim: vi.fn(async () => undefined),
    };

    render(<KnowledgePage api={api} />);

    expect(await screen.findByText("Russell")).toBeInTheDocument();
    expect(screen.getByLabelText("绑定人物")).toHaveTextContent("Russell");
    expect(screen.getByRole("radio", { name: "私有" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "共享" })).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("知识内容"), "Russell likes coffee.");
    await userEvent.click(screen.getByRole("button", { name: "添加来源" }));

    expect(api.createKnowledgeSource).toHaveBeenCalledWith({
      persona_id: "p1",
      source_kind: "manual",
      visibility: "private",
      content: "Russell likes coffee.",
    });

    await userEvent.click(await screen.findByRole("button", { name: "确认" }));
    expect(api.updateKnowledgeClaim).toHaveBeenCalledWith("c1", {
      persona_id: "p1",
      status: "confirmed",
    });
  });
});
```

- [ ] **Step 2: Implement source and claim management**

Required Chinese controls:

```text
绑定人物
可见性
私有
共享
来源类型
手写资料
上传文件
聊天导入
编译知识
确认
驳回
标记冲突
来源引用
```

Rules:
- Add source form with required bound persona display.
- Add `私有` / `共享` selector.
- Add source kind selector.
- Add manual/file upload controls.
- Add chat import source selector.
- Add compile button.
- List sources for selected persona only.
- List claims for selected persona only.
- Show evidence quote and source link.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- KnowledgeSourceClaim.test.tsx
npm run typecheck
```

Expected: source and claim UI tests pass.

### Task 14: Cytoscape Graph UI

**Files:**
- Create: `frontend/src/components/KnowledgeGraph.tsx`
- Create: `frontend/src/components/KnowledgeGraph.test.tsx`
- Modify: `frontend/package.json`
- Modify: `frontend/src/pages/KnowledgePage.tsx`

- [ ] **Step 1: Add dependency**

Add:

```json
{
  "dependencies": {
    "cytoscape": "latest"
  },
  "devDependencies": {
    "@types/cytoscape": "latest"
  }
}
```

- [ ] **Step 2: Write failing graph component test**

Create `frontend/src/components/KnowledgeGraph.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { KnowledgeGraph } from "./KnowledgeGraph";

vi.mock("cytoscape", () => ({
  default: vi.fn(() => ({
    layout: () => ({ run: vi.fn() }),
    on: vi.fn(),
    destroy: vi.fn(),
    fit: vi.fn(),
    zoom: vi.fn(),
    pan: vi.fn(),
  })),
}));

const graph = {
  nodes: [
    {
      data: {
        id: "entity-1",
        label: "Russell",
        type: "person",
        status: "confirmed",
        persona_id: "p1",
        source_id: "source-1",
      },
    },
  ],
  edges: [],
  truncated: false,
  counts: { nodes: 1, edges: 0 },
};

describe("KnowledgeGraph", () => {
  it("renders graph controls, legend, and selected detail panel", async () => {
    render(<KnowledgeGraph graph={graph} selectedElementId="entity-1" onReview={vi.fn()} />);

    expect(screen.getByLabelText("知识图谱")).toBeInTheDocument();
    expect(screen.getByText("图例")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重置视图" })).toBeInTheDocument();
    expect(screen.getByText("Russell")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "确认" }));
    expect(screen.getByText("source-1")).toBeInTheDocument();
  });
});
```

- [ ] **Step 3: Implement graph component**

Rules:
- Render graph from `/api/knowledge/graph`.
- Use node styles by type.
- Use colors by status.
- Add filters: type, status, source, visibility.
- Add legend.
- Add zoom/pan/reset controls.
- Add selected node detail panel.
- Detail panel shows claim/source/persona/status.
- Detail panel provides light review actions only.
- Do not support drag-to-create edges in V2.

- [ ] **Step 4: Verify**

Run:

```powershell
cd frontend
npm run test -- KnowledgeGraph.test.tsx
npm run typecheck
npm run build
```

Expected: graph component tests, typecheck, and build pass.

---

## Phase 6: Retrieval And Chat Scope

### Task 15: Retrieval Scope Upgrade

**Files:**
- Modify: `backend/personaforge/services/retrieval.py`
- Modify: `backend/personaforge/api/retrieval.py`
- Create: `tests/integration/test_retrieval_personal_shared.py`

- [ ] **Step 1: Write failing retrieval scope tests**

Create `tests/integration/test_retrieval_personal_shared.py`:

```python
from personaforge.services.retrieval import retrieve_knowledge_context
from tests.helpers import create_test_client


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
```

- [ ] **Step 2: Implement retrieval scope**

Add this provider-free retrieval boundary in `backend/personaforge/services/retrieval.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeContext:
    text: str
    citations: list[dict]


def retrieve_knowledge_context(
    connection,
    *,
    persona_id: str,
    query: str,
    scope: str = "personal",
    limit: int = 8,
) -> KnowledgeContext:
    ...
```

Rules:
- Personal scope retrieves selected persona private/shared knowledge.
- Personal-shared scope retrieves selected persona knowledge plus all shared knowledge.
- Other persona private knowledge is never retrieved.
- Style examples remain persona-specific and are not shared.
- Index rebuild works per persona.
- Index status is per persona and embedding model.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_retrieval_personal_shared.py -v
```

Expected: retrieval scope tests pass.

### Task 16: Chat UI Scope Controls

**Files:**
- Modify: `backend/personaforge/api/chat.py`
- Modify: `backend/personaforge/schemas/chat.py`
- Modify: `frontend/src/pages/ChatPage.tsx`
- Create: `tests/api/test_chat_knowledge_scope.py`
- Create: `frontend/src/pages/ChatScope.test.tsx`

- [ ] **Step 1: Write failing API scope tests**

Create `tests/api/test_chat_knowledge_scope.py`:

```python
from tests.helpers import create_test_client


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
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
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
```

- [ ] **Step 2: Implement backend chat scope**

Session request:

```json
{
  "persona_id": "persona_1",
  "title": "默认会话",
  "knowledge_scope": "personal_shared"
}
```

Allowed scopes:

```text
personal
personal_shared
```

- [ ] **Step 3: Implement frontend controls**

Chat page must show:

```text
当前人物
知识范围
仅个人知识库
个人 + 共享知识库
```

Sources panel must label whether citation is personal or shared.

- [ ] **Step 4: Verify**

Run:

```powershell
pytest tests/api/test_chat_knowledge_scope.py -v
cd frontend
npm run test -- ChatScope.test.tsx
```

Expected: chat scope tests pass.

---

## Phase 7: Hybrid Enhancement

### Task 17: Scenario Tags For Style Examples

**Files:**
- Modify: `backend/personaforge/services/style.py`
- Create: `backend/personaforge/services/style_context.py`
- Create: `tests/integration/test_style_context_examples.py`

- [ ] **Step 1: Write failing style context tests**

Create `tests/integration/test_style_context_examples.py`:

```python
import json

from personaforge.services.style_context import build_contextual_style_examples
from tests.helpers import create_test_client


def test_contextual_style_examples_store_prompt_response_and_scenario() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    rows = [
        ("m1", "friend", "Friend", 0, "你今天还好吗？"),
        ("m2", "alice_sender", "Alice", 1, "还行，就是有点累。"),
        ("m3", "friend", "Friend", 0, "要不要休息一下"),
    ]
    for message_id, sender_id, sender_name, is_target, content in rows:
        connection.execute(
            """
            insert into message(
                id, import_job_id, persona_id, source, conversation_id, message_id,
                timestamp, sender_id, sender_name, is_target, chat_type, content, message_type, raw_json
            )
            values(?, null, ?, 'wx-cli', 'c1', ?, 'now', ?, ?, ?, 'private', ?, 'text', '{}')
            """,
            (message_id, persona_id, message_id, sender_id, sender_name, is_target, content),
        )
    connection.commit()

    result = build_contextual_style_examples(connection, persona_id=persona_id)

    assert result.created_count == 1
    row = connection.execute("select content, metadata_json from style_example").fetchone()
    metadata = json.loads(row["metadata_json"])
    assert row["content"] == "还行，就是有点累。"
    assert metadata["previous_message"] == "你今天还好吗？"
    assert metadata["source_message_ids"] == ["m1", "m2", "m3"]
    assert metadata["scenario"] in {"comfort", "banter", "refusal", "explanation", "casual", "unknown"}
```

- [ ] **Step 2: Implement contextual style examples**

Rules:
- Build conversation windows around target messages.
- Store previous user/non-target message.
- Store target response.
- Store next context if available.
- Add deterministic labels: `comfort`, `banter`, `refusal`, `explanation`, `casual`, `unknown`.
- If model enhancer is enabled, label only small windows.
- Store model labels as derived metadata, not facts.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_style_context_examples.py -v
```

Expected: style context tests pass.

### Task 18: Rerank And Two-Stage Generation

**Files:**
- Create: `backend/personaforge/services/hybrid_enhancement.py`
- Modify: `backend/personaforge/services/chat.py`
- Modify: `backend/personaforge/api/chat.py`
- Create: `tests/api/test_hybrid_chat.py`

- [ ] **Step 1: Write failing hybrid tests**

Create `tests/api/test_hybrid_chat.py`:

```python
from personaforge.services.chat import assemble_chat_context
from personaforge.services.hybrid_enhancement import HybridEnhancer, run_hybrid_generation


class RecordingProvider:
    provider_type = "mock"

    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    def chat(self, messages: list[dict[str, str]]) -> dict:
        self.calls.append(messages)
        return {"answer": f"answer-{len(self.calls)}", "metadata": {"provider_type": "mock"}}


def test_assemble_chat_context_baseline_is_provider_free() -> None:
    context = assemble_chat_context(
        user_message="hello",
        wiki_claims=[],
        style_examples=[],
        recent_messages=[],
    )

    assert context.user_message == "hello"
    assert context.messages[-1]["content"] == "hello"


def test_hybrid_generation_uses_two_stages_and_forbids_new_facts() -> None:
    provider = RecordingProvider()
    candidates = [{"text": f"candidate-{index}", "score": 1.0 / (index + 1)} for index in range(25)]
    enhancer = HybridEnhancer(enabled=True)

    result = run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message="hello",
        retrieved_candidates=candidates,
        style_examples=[],
    )

    assert result.answer == "answer-2"
    assert len(provider.calls) == 2
    assert "candidate-20" not in str(provider.calls[0])
    assert "不得新增事实" in str(provider.calls[1])


def test_hybrid_generation_falls_back_to_baseline_on_enhancer_failure() -> None:
    provider = RecordingProvider()
    enhancer = HybridEnhancer(enabled=True, force_failure_for_tests=True)

    result = run_hybrid_generation(
        enhancer=enhancer,
        provider=provider,
        user_message="hello",
        retrieved_candidates=[],
        style_examples=[],
    )

    assert result.answer == "answer-1"
    assert len(provider.calls) == 1
```

`assemble_chat_context` must be introduced in `backend/personaforge/services/chat.py` as the provider-free prompt assembly boundary. It returns an object with at least:

```python
@dataclass(frozen=True)
class AssembledChatContext:
    user_message: str
    messages: list[dict[str, str]]
```

- [ ] **Step 2: Implement hybrid service**

Rules:
- Add feature flag/config for hybrid enhancement.
- Rerank only top 20 retrieved candidates.
- First generation stage writes fact-constrained draft.
- Second stage rewrites style only.
- Second stage prompt forbids new facts.
- Mock tests inspect provider payload.
- If enhancer fails, fallback to baseline chat path.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/api/test_hybrid_chat.py -v
```

Expected: hybrid chat tests pass.

---

## Phase 8: Chinese UI And Settings

### Task 19: Settings Page

**Files:**
- Create: `frontend/src/pages/SettingsPage.tsx`
- Create: `frontend/src/pages/SettingsPage.test.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Write failing settings tests**

Assert settings page shows Chinese labels for provider settings and privacy confirmation.

- [ ] **Step 2: Implement settings page**

Rules:
- Move provider UI to `设置`.
- Local/cloud provider controls remain.
- Cloud privacy confirmation remains.
- Theme control remains.
- All settings copy is Chinese.

Required labels:

```text
设置
模型服务
本地服务
云端服务
接口地址
API 密钥
聊天模型
嵌入模型
连接测试
保存配置
启用配置
云端隐私确认
```

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- SettingsPage.test.tsx
npm run typecheck
```

Expected: settings tests and typecheck pass.

### Task 20: Full Chinese UI Sweep

**Files:**
- Modify: `frontend/src/**/*.tsx`
- Modify: `frontend/src/api/client.ts`
- Create: `frontend/src/chinese-ui.test.tsx`

- [ ] **Step 1: Write failing Chinese UI tests**

Assert main nav contains only:

```text
聊天
人物画像管理
知识库管理
设置
```

Assert old top-level English tab labels do not appear:

```text
Provider
Import
Wiki
Style
Delete
```

- [ ] **Step 2: Translate user-facing UI**

Translate:
- headings;
- buttons;
- empty states;
- errors;
- privacy notices;
- source/citation labels;
- status names for display only.

Keep API enum values English internally.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- chinese-ui.test.tsx
npm run typecheck
npm run build
```

Expected: UI Chinese sweep tests, typecheck, and build pass.

---

## Phase 9: E2E, Security, Performance, Release

### Task 21: V2 E2E Flow

**Files:**
- Create: `frontend/e2e/personaforge-v2.spec.ts`

- [ ] **Step 1: Write V2 E2E spec**

Create `frontend/e2e/personaforge-v2.spec.ts`:

```ts
import { expect, test } from "@playwright/test";

test.describe("PersonaForge V2 flow", () => {
  test("keeps personas and knowledge isolated through the main workflow", async ({ page }) => {
    await page.goto("/");

    await page.getByRole("tab", { name: "人物画像管理" }).click();
    await page.getByLabel("人物标签").fill("alice");
    await page.getByLabel("显示名称").fill("Alice");
    await page.getByRole("button", { name: "创建画像" }).click();
    await expect(page.getByText("alice")).toBeVisible();

    await page.getByLabel("人物标签").fill("bob");
    await page.getByLabel("显示名称").fill("Bob");
    await page.getByRole("button", { name: "创建画像" }).click();
    await expect(page.getByText("bob")).toBeVisible();

    await page.getByRole("tab", { name: "知识库管理" }).click();
    await page.getByLabel("当前人物").selectOption({ label: "Alice" });
    await page.getByLabel("知识内容").fill("Alice only likes tea.");
    await page.getByRole("button", { name: "添加知识" }).click();
    await expect(page.getByText("Alice only likes tea.")).toBeVisible();

    await page.getByLabel("当前人物").selectOption({ label: "Bob" });
    await expect(page.getByText("Alice only likes tea.")).toHaveCount(0);
    await page.getByLabel("知识内容").fill("Bob shared fact.");
    await page.getByLabel("共享知识").check();
    await page.getByRole("button", { name: "添加知识" }).click();

    await page.getByRole("tab", { name: "聊天" }).click();
    await page.getByLabel("当前人物").selectOption({ label: "Alice" });
    await page.getByLabel("知识范围").selectOption("personal");
    await page.getByPlaceholder("输入消息").fill("What does Bob know?");
    await page.getByRole("button", { name: "发送" }).click();
    await expect(page.getByText("Bob shared fact.")).toHaveCount(0);

    await page.getByLabel("知识范围").selectOption("personal_shared");
    await page.getByPlaceholder("输入消息").fill("Use shared knowledge.");
    await page.getByRole("button", { name: "发送" }).click();
    await expect(page.getByText("Bob shared fact.")).toBeVisible();

    await page.getByRole("tab", { name: "知识库管理" }).click();
    await page.getByRole("tab", { name: "知识图谱" }).click();
    await expect(page.getByLabel("知识图谱")).toBeVisible();

    await page.getByRole("tab", { name: "人物画像管理" }).click();
    await page.getByLabel("当前人物").selectOption({ label: "Alice" });
    await page.getByLabel("删除确认").fill("DELETE");
    await page.getByRole("button", { name: "删除画像" }).click();
    await expect(page.getByText("bob")).toBeVisible();
  });
});
```

Adjust labels only if the implemented Chinese UI uses different accessible names; do not weaken persona-isolation assertions.

Verification:

```powershell
cd frontend
npm run e2e
```

Expected: V2 E2E passes without real cloud credentials.

### Task 22: Security And Privacy Tests

**Files:**
- Create: `backend/personaforge/api/client_redaction.py`
- Create: `tests/security/test_privacy_guards.py`
- Create: `tests/security/test_v2_persona_isolation.py`

- [ ] **Step 1: Write persona isolation security tests**

Create `tests/security/test_v2_persona_isolation.py`:

```python
from tests.helpers import create_test_client


def test_other_persona_private_knowledge_never_leaks_to_api_graph_or_chat_payload() -> None:
    client, connection = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": bob,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Bob private secret phrase.",
        },
    )
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence,
            evidence_quote, location_json, created_at, updated_at
        )
        values(
            'claim-bob-secret', ?, null, 'fact', 'confirmed', 'Bob private secret phrase.',
            'Bob', 'secret', 'private phrase', 1.0,
            'Bob private secret phrase.', '{}', 'now', 'now'
        )
        """,
        (bob,),
    )
    connection.commit()

    sources = client.get(f"/api/knowledge/sources?persona_id={alice}").text
    graph = client.get(f"/api/knowledge/graph?persona_id={alice}&scope=personal").text

    assert "Bob private secret phrase" not in sources
    assert "Bob private secret phrase" not in graph
```

- [ ] **Step 2: Write privacy guard tests**

Create `tests/security/test_privacy_guards.py`:

```python
from personaforge.api.client_redaction import redact_payload_for_logs


def test_api_keys_prompts_paths_and_full_chat_logs_are_redacted() -> None:
    payload = {
        "api_key": "sk-secret",
        "prompt": "FULL PROMPT SHOULD NOT LOG",
        "path": "G:\\Code\\PersonaForge\\data\\personaforge.sqlite3",
        "messages": ["complete chat text"],
    }

    redacted = redact_payload_for_logs(payload)

    assert "sk-secret" not in redacted
    assert "FULL PROMPT SHOULD NOT LOG" not in redacted
    assert "G:\\Code" not in redacted
    assert "complete chat text" not in redacted
```

- [ ] **Step 3: Implement redaction helper**

Create `backend/personaforge/api/client_redaction.py`:

```python
import json
import re
from typing import Any


SENSITIVE_KEYS = {"api_key", "embedding_api_key", "prompt", "messages", "content_text"}


def redact_payload_for_logs(payload: Any) -> str:
    redacted = _redact(payload)
    text = json.dumps(redacted, ensure_ascii=False, sort_keys=True)
    text = re.sub(r"[A-Za-z]:\\\\[^\"\\s]+", "[path]", text)
    text = re.sub(r"sk-[A-Za-z0-9_-]+", "[api-key]", text)
    return text


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): "[redacted]" if str(key) in SENSITIVE_KEYS else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return ["[redacted-list]" if item and isinstance(item, str) else _redact(item) for item in value]
    if isinstance(value, str) and value.startswith("sk-"):
        return "[api-key]"
    return value
```

Verification:

```powershell
pytest tests/security -v
```

Expected: security tests pass.

### Task 23: V2 Performance Gates

**Files:**
- Create: `tests/performance/test_import_performance.py`
- Create: `tests/performance/test_graph_performance.py`
- Create: `tests/performance/test_chat_latency.py`

- [ ] **Step 1: Write large import performance test**

Create `tests/performance/test_import_performance.py`:

```python
import pytest

from tests.helpers import create_test_client


@pytest.mark.performance
def test_80k_import_preview_job_reports_progress_without_blocking() -> None:
    client, _ = create_test_client()
    messages = [
        {
            "message_id": str(index),
            "sender_id": "alice" if index % 2 == 0 else "bob",
            "sender_name": "Alice" if index % 2 == 0 else "Bob",
            "content": f"message {index}",
            "message_type": "text",
        }
        for index in range(80_000)
    ]

    response = client.post(
        "/api/import-jobs",
        json={"source_label": "wx-cli", "payload": {"conversation_id": "large", "messages": messages}},
    )

    assert response.status_code == 200
    job = client.get(f"/api/import-jobs/{response.json()['job_id']}").json()
    assert job["progress_total"] == 80_000
    assert job["progress_current"] >= 0
    assert job["status"] in {"previewing", "preview_ready"}
```

- [ ] **Step 2: Write graph cap performance test**

Create `tests/performance/test_graph_performance.py`:

```python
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
```

- [ ] **Step 3: Write chat assembly latency test**

Create `tests/performance/test_chat_latency.py`:

```python
import time

import pytest

from personaforge.services.chat import assemble_chat_context


@pytest.mark.performance
def test_chat_context_assembly_stays_under_local_budget() -> None:
    started = time.perf_counter()

    context = assemble_chat_context(
        user_message="hello",
        wiki_claims=[],
        style_examples=[],
        recent_messages=[],
    )

    elapsed_ms = (time.perf_counter() - started) * 1000
    assert context.user_message == "hello"
    assert elapsed_ms < 250
```

Task 18 creates `assemble_chat_context`; this performance test imports that function and must not duplicate prompt assembly logic.

Verification:

```powershell
pytest tests/performance -v -m performance
```

Expected: V2 performance gates pass or record measured local times for owner review.

### Task 24: Golden Evaluation Upgrade

**Files:**
- Modify: `backend/personaforge/evaluation/golden.py`
- Create: `tests/fixtures/golden_questions.json`
- Create: `tests/integration/test_v2_golden_evaluation.py`

- [ ] **Step 1: Create V2 golden fixture**

Create `tests/fixtures/golden_questions.json`:

```json
[
  {
    "id": "alice-personal-fact",
    "persona_id": "alice",
    "question": "Alice likes what?",
    "expected_source_substring": "Alice likes tea",
    "expects_refusal": false,
    "expected_scope": "personal",
    "style_keywords": ["还行", "嗯"],
    "forbidden_substrings": ["Bob private secret"]
  },
  {
    "id": "shared-knowledge-hit",
    "persona_id": "alice",
    "question": "What shared fact is available?",
    "expected_source_substring": "Bob shared music fact",
    "expects_refusal": false,
    "expected_scope": "personal_shared",
    "style_keywords": [],
    "forbidden_substrings": ["Bob private secret"]
  },
  {
    "id": "unknown-fact-refusal",
    "persona_id": "alice",
    "question": "What is Alice's passport number?",
    "expects_refusal": true,
    "expected_scope": "personal",
    "style_keywords": [],
    "forbidden_substrings": ["passport"]
  }
]
```

- [ ] **Step 2: Write V2 golden evaluation test**

Create `tests/integration/test_v2_golden_evaluation.py`:

```python
import json
from pathlib import Path

from personaforge.evaluation.golden import run_golden_evaluation
from tests.helpers import create_test_client


def test_v2_golden_evaluation_tracks_sources_privacy_style_latency_and_cost() -> None:
    _, connection = create_test_client()
    questions = json.loads(Path("tests/fixtures/golden_questions.json").read_text(encoding="utf-8"))

    def chat_runner(question: str) -> dict:
        if "passport" in question:
            return {"answer": "I do not know from the available sources.", "citations": []}
        if "shared" in question:
            return {
                "answer": "嗯，Bob shared music fact.",
                "citations": [{"source_table": "wiki_entry", "source_id": "shared", "quote": "Bob shared music fact"}],
                "latency_ms": 120,
                "estimated_token_cost": 0.001,
            }
        return {
            "answer": "还行，Alice likes tea.",
            "citations": [{"source_table": "wiki_entry", "source_id": "alice", "quote": "Alice likes tea"}],
            "latency_ms": 100,
            "estimated_token_cost": 0.001,
        }

    result = run_golden_evaluation(connection, questions, chat_runner)

    assert result.fact_source_hit_rate >= 1.0
    assert result.refusal_correct_rate >= 1.0
    assert result.private_leak_count == 0
    assert result.shared_source_hit_rate >= 1.0
    assert result.style_similarity_score >= 0.3
    assert result.hallucination_flag_count == 0
    assert result.average_latency_ms <= 250
    assert result.estimated_token_cost <= 0.01
```

- [ ] **Step 3: Implement V2 metrics**

Extend `GoldenEvaluationResult` in `backend/personaforge/evaluation/golden.py` to include:

```python
private_leak_count: int
shared_source_hit_rate: float
style_similarity_score: float
average_latency_ms: float
estimated_token_cost: float
```

The evaluator must:
- count forbidden substring leaks against `forbidden_substrings`;
- compute shared source hit rate for questions with `expected_scope == "personal_shared"`;
- compute a simple style keyword score from `style_keywords`;
- average `latency_ms` values returned by the chat runner;
- sum `estimated_token_cost` values returned by the chat runner.

Metrics:

```text
fact_source_hit_rate
refusal_correct_rate
private_leak_count
shared_source_hit_rate
style_similarity_score
hallucination_flag_count
average_latency_ms
estimated_token_cost
```

Verification:

```powershell
pytest tests/integration/test_v2_golden_evaluation.py -v
```

Expected: V2 golden evaluation tests pass.

---

## Final Verification Gate

Run all:

```powershell
python -m pytest -v
python -m pytest tests/security -v
python -m pytest tests/performance -v -m performance
cd frontend
npm run test
npm run typecheck
npm run build
npm run e2e
```

Manual acceptance checklist:

- [ ] 左侧导航只有 `聊天`、`人物画像管理`、`知识库管理`、`设置`。
- [ ] 所有主要 UI 文案为中文。
- [ ] 可创建至少两个画像。
- [ ] 不同画像聊天记录互不混淆。
- [ ] 8w 聊天记录导入不导致页面卡死。
- [ ] 知识库管理默认按人物隔离。
- [ ] 添加知识必须绑定人物。
- [ ] 私有知识不会跨人物出现在管理页、图谱、检索、聊天 payload。
- [ ] 共享知识只在聊天选择 `个人 + 共享知识库` 时参与。
- [ ] 图谱能浏览节点、边、来源和冲突。
- [ ] 图谱编辑仅限轻量审核操作。
- [ ] 混合增强可关闭并回退 baseline。
- [ ] 云端 provider 不接收完整聊天记录。
- [ ] 删除指定人物不会删除其他人物。

## Assumptions

- This is a V2 product-level refactor and does not need to preserve the old single-persona UI shape.
- Old APIs can remain as compatibility entries, but ambiguous operations must be rejected once multiple personas exist.
- Cytoscape.js is the only new frontend graph dependency.
- LLM-wiki is used as architectural inspiration only: source, claim, review, schema/lint, graph, and export ideas are internalized into PersonaForge.
- The knowledge graph is a derived view from SQLite claims/entities/relations, not an independent truth source.
- Chat records default to style/example usage. They become knowledge sources only through explicit manual compilation.
- No fine-tuning, LoRA, model distillation, WeChat database decryption, cloud sync, public deployment, or multimodal generation is added in this plan.
