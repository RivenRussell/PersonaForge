# PersonaForge LLM-Wiki Source Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade PersonaForge knowledge management into an LLM-wiki-inspired source pipeline: upload many document types, preserve raw provenance, split sources into traceable chunks, index chunks for immediate source-grounded chat, compile selected chunks into reviewable claims, bulk-review claims into confirmed knowledge, derive a lightweight graph, and provide a mature Chinese UI with strong privacy and verification gates.

**Architecture:** Keep FastAPI, SQLite, React, Vite, and the existing V2 persona isolation model. Treat knowledge as layered state: `source -> chunk -> retrieval -> optional compile -> pending claim -> review -> confirmed claim -> entity/relation -> graph/chat`. SQLite remains the source of truth. The vector index is rebuildable from SQLite. Chat can cite unreviewed source chunks as "source material", but only confirmed claims count as durable persona facts. The graph remains a derived view with lightweight correction tools, not a separate graph database or a full graph editor.

**Tech Stack:** Python 3.12, FastAPI, SQLite, Pydantic, pytest, python-multipart, pypdf, python-docx, openpyxl, python-pptx, beautifulsoup4, React, Vite, TypeScript, Vitest, Testing Library, Playwright, Cytoscape.js, OpenAI-compatible chat/embedding providers.

---

## Execution Rules

- Execute tasks in order unless a later task is explicitly marked as review-only.
- Use TDD for every behavior-bearing task: write or update failing tests first, run the targeted test, implement the smallest passing code, then rerun targeted and relevant aggregate checks.
- Do not implement this as one giant patch. Each task should leave the repo in a coherent state.
- Keep worker write scopes disjoint. Do not let parallel workers edit schema migrations, API route contracts, package manifests, shared frontend API types, or app route entry files at the same time.
- Do not send full uploaded documents, full chat logs, full prompts, API keys, local absolute paths, or other personas' private knowledge to logs or test output.
- Cloud LLM and cloud embedding calls are allowed only when the existing provider configuration has `cloud_privacy_confirmed = true`. Tests must use fakes or mocks, never real cloud credentials.
- All primary UI copy must be Chinese. Internal enum values, database columns, function names, tests, and API wire values may remain English.
- Do not integrate an external LLM-wiki CLI and do not copy or port external LLM-wiki source modules. Borrow only the architecture.
- Do not introduce Neo4j, a separate graph database, OCR, image understanding, audio/video ingestion, multi-user permissions, cloud sync, public deployment, fine-tuning, LoRA, model distillation, or WeChat database decryption in this plan.
- Preserve existing user or agent work. If the worktree is dirty, do not revert unrelated changes.

## Current Known Problems

These are the concrete problems this plan fixes. Keep this section intact until all linked tasks are implemented and verified.

- The V2 `/api/knowledge/*` source API currently accepts mainly manual text through JSON. It does not provide a unified multipart upload path for office documents, HTML, CSV, JSON, or large PDFs. Fixed by Tasks 3-6.
- The legacy `/api/wiki/*` route supports Markdown, TXT, PDF, and manual text, but it is not the canonical V2 knowledge route and does not fully integrate source chunks, visibility, claim review, graph derivation, and source-grounded chat. Fixed by Tasks 2-13.
- Large documents such as several-hundred-page PDF textbooks are not handled with an LLM-wiki-style source/chunk layer. A full-document compile would create too many claims and too much review work. Fixed by Tasks 4-11 and 19.
- There is no persistent `wiki_source_chunk` layer, so source-grounded citations cannot reliably include page, section, row, slide, or JSON path provenance. Fixed by Tasks 2, 5, and 7.
- The current retrieval index covers confirmed claims and style examples, but does not yet index unreviewed source chunks as a separate "source material" scope for chat. Fixed by Tasks 8-9.
- Pending claims are reviewable one by one, but there is no mature bulk review flow for selected rows or "all results matching this filter". Fixed by Tasks 11 and 16.
- The knowledge graph can be browsed, but it lacks lightweight correction operations such as renaming entities, changing entity type, merging duplicate entities, and correcting relation type/status. Fixed by Tasks 13 and 17.
- The frontend knowledge page has source, claim, and graph basics, but not a mature workflow for upload jobs, source chunks, large-document status, chunk compilation, bulk review, or source-vs-confirmed citation language. Fixed by Tasks 14-17.
- Existing tests do not yet cover office document parsing, scan-like PDF failure, chunk provenance, chunk retrieval citations, bulk review semantics, graph light editing, or large-document performance gates. Fixed by Tasks 0-21.

## Scope And Order

Implement in this order:

1. Add mature fixtures and parser test scaffolding.
2. Add the source/chunk/job schema and data boundaries.
3. Add the document parser layer for manual, MD, TXT, PDF, DOCX, XLSX, PPTX, HTML, JSON, and CSV.
4. Add asynchronous source upload and processing jobs.
5. Add chunk listing, search, pagination, and source status APIs.
6. Index chunks and return source-material citations in chat.
7. Compile selected sources/chunks into pending claims and bulk-review them.
8. Derive and lightly edit the graph.
9. Upgrade the frontend knowledge management page.
10. Add full E2E, security, performance, and release gates.

This order matters. The UI should not be implemented before the backend chunk and job contracts are stable. The graph edit UI should not be implemented before graph correction APIs exist. Retrieval should not treat source chunks as confirmed facts.

## File Map

- Modify `environment.yml`: add parser dependencies.
- Modify `pyproject.toml`: keep pytest markers unchanged unless a new marker is explicitly added in a task.
- Modify `backend/personaforge/core/config.py`: add knowledge upload, extraction, chunking, and compile safety limits.
- Modify `backend/personaforge/db/schema.py`: add additive migrations for `wiki_source_chunk`, `knowledge_job`, and source status columns.
- Create `backend/personaforge/services/document_parsers.py`: parse supported source files into normalized chunks.
- Modify `backend/personaforge/schemas/knowledge.py`: add upload/job/chunk/bulk-review/graph-edit request and response models.
- Modify `backend/personaforge/services/knowledge_sources.py`: create source records, manage chunks, source status, and source deletion constraints.
- Modify `backend/personaforge/services/knowledge_compile.py`: compile selected source/chunk ranges into pending claims.
- Modify `backend/personaforge/services/knowledge_graph.py`: derive graph after confirmed claims and support light correction operations.
- Modify `backend/personaforge/services/retrieval.py`: index and retrieve `wiki_source_chunk` separately from confirmed `wiki_claim`.
- Modify `backend/personaforge/api/knowledge.py`: add upload, job, chunk, compile, bulk-review, and graph edit routes.
- Modify `backend/personaforge/api/chat.py` and `backend/personaforge/services/chat.py`: expose source-material citations separately from confirmed knowledge citations.
- Modify `frontend/src/api/client.ts`: add typed client functions and types for upload jobs, chunks, bulk review, and graph light editing.
- Modify `frontend/src/pages/KnowledgePage.tsx`: add source upload, chunk browser, candidate table, bulk review, job log, and graph correction UI.
- Modify `frontend/src/components/KnowledgeGraph.tsx`: support source jumps, graph filters, entity/relation edit callbacks, and merge UI hooks.
- Modify `frontend/src/styles.css`: add dense knowledge-management, chunk table, bulk toolbar, job timeline, and graph edit styles.
- Create and modify tests under `tests/unit`, `tests/api`, `tests/integration`, `tests/security`, `tests/performance`, `frontend/src`, and `frontend/e2e`.

Do not modify unrelated provider, persona, import, style, or deletion behavior unless required to preserve V2 privacy, source cleanup, or final verification gates.

## Canonical Data Model Decisions

- `wiki_source` remains the source record table. It owns `persona_id`, `visibility`, `source_kind`, `filename`, `content_hash`, `linked_import_job_id`, `metadata_json`, `created_at`, and `deleted_at`.
- Add source-processing columns to `wiki_source` only as nullable or defaulted additive migration fields:
  - `parse_status text not null default 'pending'`
  - `index_status text not null default 'not_indexed'`
  - `chunk_count integer not null default 0`
  - `error_summary text`
  - `updated_at text`
- Add `wiki_source_chunk`:
  - `id text primary key`
  - `persona_id text not null`
  - `source_id text not null`
  - `chunk_index integer not null`
  - `content text not null`
  - `content_hash text not null`
  - `token_estimate integer not null default 0`
  - `title text`
  - `location_label text`
  - `page_start integer`
  - `page_end integer`
  - `section_path text`
  - `row_start integer`
  - `row_end integer`
  - `slide_number integer`
  - `json_path text`
  - `metadata_json text not null default '{}'`
  - `created_at text not null`
  - `deleted_at text`
- Add `knowledge_job`:
  - `id text primary key`
  - `persona_id text not null`
  - `source_id text`
  - `job_type text not null`
  - `status text not null`
  - `progress_current integer not null default 0`
  - `progress_total integer not null default 0`
  - `stage text not null default 'queued'`
  - `error_summary text`
  - `metadata_json text not null default '{}'`
  - `created_at text not null`
  - `updated_at text not null`
- `knowledge_job.job_type` values are `source_upload`, `source_parse`, `source_index`, `source_compile`, and `bulk_review`.
- `knowledge_job.status` values are `queued`, `running`, `completed`, `failed`, and `cancelled`.
- `wiki_source.parse_status` values are `pending`, `parsed`, `failed`, and `needs_ocr`.
- `wiki_source.index_status` values are `not_indexed`, `indexing`, `indexed`, `stale`, and `failed`.
- `wiki_source_chunk` is source material. It can be cited in chat before review, but it is never treated as confirmed persona fact.
- `wiki_claim.status = 'confirmed'` is the durable persona-fact boundary for confirmed knowledge retrieval and graph derivation.
- Source deletion is blocked when it still owns confirmed claims. Users must first reject or delete/resolve confirmed claims. This prevents confirmed facts from losing provenance.
- Extend `SourceKind` in `backend/personaforge/schemas/knowledge.py` to exactly: `manual`, `markdown`, `txt`, `pdf`, `docx`, `xlsx`, `pptx`, `html`, `json`, `csv`, and `chat_import`.
- Manual source requests may include `filename`, but a missing manual filename is stored as `manual.txt` in parser metadata and remains `null` in the public source list unless the user supplied it.
- Parser limits are centralized in settings:
  - `knowledge_max_upload_bytes = 10 * 1024 * 1024`
  - `knowledge_max_extracted_text_bytes = 2 * 1024 * 1024`
  - `knowledge_max_pdf_pages = 500`
  - `knowledge_chunk_target_chars = 1800`
  - `knowledge_chunk_overlap_chars = 150`

## Canonical API Decisions

- New V2 source routes must live under `/api/knowledge/*`. Legacy `/api/wiki/*` may remain for compatibility but must not be extended for this plan.
- `persona_id` is required for every mutation and every persona-bound read.
- File upload endpoint:
  - `POST /api/knowledge/sources/upload`
  - multipart fields: `persona_id`, `visibility`, optional `source_kind`, optional `filename`, and `file`.
  - returns `{ "source_id": "...", "job_id": "..." }`.
- Manual source endpoint remains `POST /api/knowledge/sources`, but must use the same parse/chunk/index pipeline as file uploads.
- Job endpoint:
  - `GET /api/knowledge/jobs/{job_id}?persona_id=...`
  - returns status, stage, progress, source_id, error_summary, and safe metadata.
- Chunk endpoint:
  - `GET /api/knowledge/sources/{source_id}/chunks?persona_id=...&q=...&page=...&page_size=...`
  - supports optional `page_start`, `page_end`, `section_path`, `row_start`, `row_end`, and `slide_number` filters.
- Compile endpoint:
  - `POST /api/knowledge/sources/{source_id}/compile`
  - body includes `persona_id` and exactly one selector: `scope = "source"`, `chunk_ids`, `page_start/page_end`, or `section_path`.
  - returns `{ "job_id": "...", "created_claim_count": 0, "skipped_duplicate_count": 0 }`.
- Bulk review endpoint:
  - `POST /api/knowledge/claims/bulk-update`
  - body supports either `claim_ids` or `filter`.
  - allowed target statuses are `confirmed`, `rejected`, and `conflict`.
  - returns `{ "updated_count": n, "skipped_count": n }`.
- Graph edit endpoints:
  - `PATCH /api/knowledge/graph/entities/{entity_id}`
  - `POST /api/knowledge/graph/entities/merge`
  - `PATCH /api/knowledge/graph/relations/{relation_id}`
- Chat citations:
  - source chunks use `source_table: "wiki_source_chunk"` and `scope: "source"`.
  - confirmed claims use `source_table: "wiki_claim"` and `scope: "personal"` or `"shared"`.
  - style examples keep `scope: "style"`.

## Review Hardening Log

This plan was reviewed and corrected before implementation:

| Round | Check | Problems Found | Fix Applied |
| --- | --- | --- | --- |
| 1 | Checked scope, task order, and problem-to-task references. | Several "Fixed by Task" references pointed at phase numbers or incomplete task ranges, which would confuse follow-up execution and audit. | Corrected each reference to the actual tasks that implement the fix. |
| 2 | Checked backend schema/API consistency against current V2 knowledge models. | `SourceKind` did not include office formats, parser limits had no canonical config source, and compile/chunk query selector wording was partly optional. | Added canonical source-kind values, centralized knowledge parser limits in `Settings`, and made chunk and compile selector contracts explicit. |
| 3 | Checked parser fixture and document parsing task executability. | Office fixture generation allowed skipping files when dependencies were missing; schema tests did not set `row_factory`, which would fail when reading rows by name. | Made fixture generation fail fast on missing dependencies and updated schema test snippets to set `sqlite3.Row`. |
| 4 | Checked backend chat/security tests against current route behavior. | Chat source-citation tests lacked an active provider, so current chat routing would return 409 before retrieval; the cloud privacy test allowed either 200 or 409 and was not decision-complete. | Added local provider setup to the chat test and changed cloud LLM compile without privacy confirmation to require HTTP 409. |
| 5 | Checked frontend API/test contracts against current page-local prop types. | Frontend tests used new fake API methods before `client.ts` and `KnowledgePageApi` were extended; metadata lacked a source chunk count for chat display. | Added explicit Task 14 requirements to extend source kinds, source views, page API props, and `source_chunks_used` metadata before UI tests. |
| 6 | Checked release gates, performance expectations, placeholders, corrupted Chinese, and ambiguous wording. | Performance expected "not excessive runtime"; release script update said "if needed"; source PDF page limit was too low for several-hundred-page textbooks. | Set `knowledge_max_pdf_pages` to 500, gave performance tests a concrete 5-second budget, made verification script update mandatory, and confirmed no placeholder or mojibake patterns remain. |

---

## Phase 0: Fixtures, Harness, And Dependency Baseline

### Task 0: Add Parser Dependencies And Test Fixtures

**Files:**
- Modify: `environment.yml`
- Modify: `backend/personaforge/core/config.py`
- Create: `tests/fixtures/knowledge/README.md`
- Create: `tests/fixtures/knowledge/manual_notes.txt`
- Create: `tests/fixtures/knowledge/profile.md`
- Create: `tests/fixtures/knowledge/table.csv`
- Create: `tests/fixtures/knowledge/profile.json`
- Create: `tests/unit/test_document_parser_fixtures.py`

- [ ] **Step 1: Add parser dependencies**

Add these pip dependencies to `environment.yml`:

```yaml
      - python-docx
      - openpyxl
      - python-pptx
      - beautifulsoup4
```

Do not remove existing dependencies. Do not pin versions unless installation requires it.

- [ ] **Step 2: Add knowledge parser settings**

Update `backend/personaforge/core/config.py`:

```python
    knowledge_max_upload_bytes: int = 10 * 1024 * 1024
    knowledge_max_extracted_text_bytes: int = 2 * 1024 * 1024
    knowledge_max_pdf_pages: int = 500
    knowledge_chunk_target_chars: int = 1800
    knowledge_chunk_overlap_chars: int = 150
```

These settings are the only source for parser and chunking limits in this plan.

- [ ] **Step 3: Create lightweight text fixtures**

Create fixture files with small, deterministic content:

`tests/fixtures/knowledge/manual_notes.txt`:

```text
Alice likes green tea.
Alice works as a product designer.
Alice does not discuss family addresses.
```

`tests/fixtures/knowledge/profile.md`:

```markdown
# Alice Profile

## Preferences

Alice likes green tea and quiet cafes.

## Work

Alice works as a product designer.
```

`tests/fixtures/knowledge/table.csv`:

```csv
name,type,value
Alice,preference,green tea
Alice,work,product designer
Alice,boundary,family addresses
```

`tests/fixtures/knowledge/profile.json`:

```json
{
  "name": "Alice",
  "preferences": ["green tea", "quiet cafes"],
  "work": { "role": "product designer" },
  "boundaries": ["family addresses"]
}
```

- [ ] **Step 4: Add fixture smoke test**

Create `tests/unit/test_document_parser_fixtures.py`:

```python
from pathlib import Path


FIXTURE_DIR = Path("tests/fixtures/knowledge")


def test_knowledge_text_fixtures_exist() -> None:
    assert (FIXTURE_DIR / "manual_notes.txt").read_text(encoding="utf-8")
    assert (FIXTURE_DIR / "profile.md").read_text(encoding="utf-8")
    assert (FIXTURE_DIR / "table.csv").read_text(encoding="utf-8")
    assert (FIXTURE_DIR / "profile.json").read_text(encoding="utf-8")
```

- [ ] **Step 5: Verify**

Run:

```powershell
python -m pytest tests/unit/test_document_parser_fixtures.py -v
```

Expected: pass.

### Task 1: Add Binary Office Fixtures Programmatically

**Files:**
- Create: `tests/fixtures/knowledge/make_office_fixtures.py`
- Create: `tests/unit/test_office_fixture_generation.py`

- [ ] **Step 1: Create deterministic fixture generator**

Create `tests/fixtures/knowledge/make_office_fixtures.py` with functions that create:

- `alice.pdf`
- `alice.docx`
- `alice.xlsx`
- `alice.pptx`
- `alice.html`
- `scan_like.pdf`

Rules:

- Use only local deterministic content.
- `alice.pdf` must be a minimal PDF literal with extractable fallback text using `(text) Tj` operations and at least two page markers in metadata or generated content.
- `scan_like.pdf` must be a valid or near-valid PDF with no extractable text; parser tests should classify it as `needs_ocr`.
- The generator must not skip fixture creation. If a parser dependency is missing, this task should fail so the dependency problem is fixed immediately.

- [ ] **Step 2: Add fixture generation test**

Create `tests/unit/test_office_fixture_generation.py`:

```python
from pathlib import Path

from tests.fixtures.knowledge.make_office_fixtures import ensure_office_fixtures


def test_office_fixtures_can_be_generated() -> None:
    fixture_dir = Path("tests/fixtures/knowledge")

    ensure_office_fixtures(fixture_dir)

    for name in ["alice.pdf", "alice.docx", "alice.xlsx", "alice.pptx", "alice.html", "scan_like.pdf"]:
        path = fixture_dir / name
        assert path.exists()
        assert path.stat().st_size > 0
```

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/unit/test_office_fixture_generation.py -v
```

Expected: pass.

---

## Phase 1: Schema And Source Boundaries

### Task 2: Add Source Chunk And Job Schema

**Files:**
- Modify: `backend/personaforge/db/schema.py`
- Create: `tests/integration/test_knowledge_source_chunk_schema.py`

- [ ] **Step 1: Write failing schema tests**

Create `tests/integration/test_knowledge_source_chunk_schema.py`:

```python
import sqlite3

from personaforge.db.schema import initialize_schema


def columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"pragma table_info({table})")}


def table_names(connection: sqlite3.Connection) -> set[str]:
    return {
        row[0]
        for row in connection.execute("select name from sqlite_master where type = 'table'")
    }


def test_source_chunk_and_job_tables_exist() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    initialize_schema(connection)

    assert {"wiki_source_chunk", "knowledge_job"} <= table_names(connection)
    assert {
        "id",
        "persona_id",
        "source_id",
        "chunk_index",
        "content",
        "content_hash",
        "token_estimate",
        "title",
        "location_label",
        "page_start",
        "page_end",
        "section_path",
        "row_start",
        "row_end",
        "slide_number",
        "json_path",
        "metadata_json",
        "created_at",
        "deleted_at",
    } <= columns(connection, "wiki_source_chunk")
    assert {
        "id",
        "persona_id",
        "source_id",
        "job_type",
        "status",
        "progress_current",
        "progress_total",
        "stage",
        "error_summary",
        "metadata_json",
        "created_at",
        "updated_at",
    } <= columns(connection, "knowledge_job")


def test_wiki_source_has_pipeline_status_columns() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    initialize_schema(connection)

    assert {
        "parse_status",
        "index_status",
        "chunk_count",
        "error_summary",
        "updated_at",
    } <= columns(connection, "wiki_source")


def test_source_chunk_schema_is_idempotent() -> None:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    initialize_schema(connection)
    initialize_schema(connection)

    migrations = connection.execute("select version from schema_migration order by version").fetchall()
    assert len(migrations) == len({row[0] for row in migrations})
```

- [ ] **Step 2: Implement additive migration**

Add a new ordered migration after existing migrations.

Rules:

- Do not edit already-applied migrations destructively.
- Add new columns with nullable or deterministic default definitions.
- Add indexes:

```sql
create index if not exists ix_wiki_source_chunk_source
on wiki_source_chunk(persona_id, source_id, chunk_index);

create index if not exists ix_wiki_source_chunk_hash
on wiki_source_chunk(persona_id, source_id, content_hash);

create index if not exists ix_knowledge_job_persona_status
on knowledge_job(persona_id, status, created_at);
```

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/integration/test_knowledge_source_chunk_schema.py -v
```

Expected: pass.

### Task 3: Add Knowledge Source Pipeline Schemas

**Files:**
- Modify: `backend/personaforge/schemas/knowledge.py`
- Create: `tests/unit/test_knowledge_schema_contracts.py`

- [ ] **Step 1: Write schema contract tests**

Create `tests/unit/test_knowledge_schema_contracts.py`:

```python
from pydantic import ValidationError
import pytest

from personaforge.schemas.knowledge import (
    KnowledgeBulkClaimUpdateRequest,
    KnowledgeChunkCompileRequest,
    KnowledgeJobView,
    KnowledgeSourceChunkView,
)


def test_chunk_view_exposes_provenance_fields() -> None:
    chunk = KnowledgeSourceChunkView(
        id="chunk-1",
        persona_id="persona-1",
        source_id="source-1",
        chunk_index=0,
        content="Alice likes tea.",
        content_hash="hash",
        token_estimate=4,
        title="Preferences",
        location_label="page 2",
        page_start=2,
        page_end=2,
        section_path="Profile > Preferences",
        row_start=None,
        row_end=None,
        slide_number=None,
        json_path=None,
        metadata_json="{}",
        created_at="now",
    )

    assert chunk.location_label == "page 2"
    assert chunk.section_path == "Profile > Preferences"


def test_bulk_update_requires_claim_ids_or_filter() -> None:
    with pytest.raises(ValidationError):
        KnowledgeBulkClaimUpdateRequest(persona_id="p1", status="confirmed")

    by_ids = KnowledgeBulkClaimUpdateRequest(
        persona_id="p1",
        status="confirmed",
        claim_ids=["c1"],
    )
    by_filter = KnowledgeBulkClaimUpdateRequest(
        persona_id="p1",
        status="rejected",
        filter={"status": "pending", "source_id": "s1"},
    )

    assert by_ids.claim_ids == ["c1"]
    assert by_filter.filter == {"status": "pending", "source_id": "s1"}


def test_compile_request_accepts_chunk_selector() -> None:
    request = KnowledgeChunkCompileRequest(persona_id="p1", chunk_ids=["chunk-1"])

    assert request.chunk_ids == ["chunk-1"]


def test_job_view_shape() -> None:
    job = KnowledgeJobView(
        id="job-1",
        persona_id="p1",
        source_id="s1",
        job_type="source_parse",
        status="running",
        stage="chunking",
        progress_current=1,
        progress_total=3,
        error_summary=None,
        metadata={},
        created_at="now",
        updated_at="now",
    )

    assert job.stage == "chunking"
```

- [ ] **Step 2: Implement schemas**

Add Pydantic models:

- `KnowledgeJobView`
- `KnowledgeSourceChunkView`
- `KnowledgeChunksResponse`
- `KnowledgeSourceUploadResponse`
- `KnowledgeChunkCompileRequest`
- `KnowledgeCompileJobResponse`
- `KnowledgeClaimFilter`
- `KnowledgeBulkClaimUpdateRequest`
- `KnowledgeBulkClaimUpdateResponse`
- `KnowledgeGraphEntityUpdateRequest`
- `KnowledgeGraphEntityMergeRequest`
- `KnowledgeGraphRelationUpdateRequest`
- extend `KnowledgeSourceView` with `parse_status`, `index_status`, `chunk_count`, and `error_summary`

Rules:

- Use `ConfigDict(extra="forbid")` for request models.
- `KnowledgeBulkClaimUpdateRequest` must validate that exactly one of `claim_ids` or `filter` is provided.
- Status enum values must remain English.

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/unit/test_knowledge_schema_contracts.py -v
```

Expected: pass.

---

## Phase 2: Document Parser Layer

### Task 4: Implement Normalized Document Parsers

**Files:**
- Create: `backend/personaforge/services/document_parsers.py`
- Create: `tests/unit/test_document_parsers.py`

- [ ] **Step 1: Write parser tests**

Create `tests/unit/test_document_parsers.py`:

```python
from pathlib import Path

import pytest

from personaforge.services.document_parsers import (
    DocumentParseError,
    DocumentParseResult,
    parse_document,
)
from tests.fixtures.knowledge.make_office_fixtures import ensure_office_fixtures


FIXTURE_DIR = Path("tests/fixtures/knowledge")


@pytest.fixture(scope="module", autouse=True)
def generated_fixtures() -> None:
    ensure_office_fixtures(FIXTURE_DIR)


@pytest.mark.parametrize(
    ("source_kind", "filename"),
    [
        ("manual", "manual_notes.txt"),
        ("txt", "manual_notes.txt"),
        ("markdown", "profile.md"),
        ("csv", "table.csv"),
        ("json", "profile.json"),
        ("html", "alice.html"),
        ("pdf", "alice.pdf"),
        ("docx", "alice.docx"),
        ("xlsx", "alice.xlsx"),
        ("pptx", "alice.pptx"),
    ],
)
def test_parse_supported_documents_to_chunks(source_kind: str, filename: str) -> None:
    path = FIXTURE_DIR / filename
    content = path.read_bytes()

    result = parse_document(source_kind=source_kind, filename=filename, content=content)

    assert isinstance(result, DocumentParseResult)
    assert result.chunks
    assert any("Alice" in chunk.content for chunk in result.chunks)
    for index, chunk in enumerate(result.chunks):
        assert chunk.chunk_index == index
        assert chunk.content.strip()
        assert chunk.content_hash
        assert chunk.location_label
        assert isinstance(chunk.metadata, dict)


def test_scan_like_pdf_reports_needs_ocr() -> None:
    content = (FIXTURE_DIR / "scan_like.pdf").read_bytes()

    with pytest.raises(DocumentParseError, match="OCR"):
        parse_document(source_kind="pdf", filename="scan_like.pdf", content=content)


def test_rejects_unsupported_source_kind() -> None:
    with pytest.raises(DocumentParseError, match="unsupported"):
        parse_document(source_kind="exe", filename="malware.exe", content=b"nope")


def test_rejects_path_traversal_filename() -> None:
    with pytest.raises(DocumentParseError, match="filename"):
        parse_document(source_kind="txt", filename="../secret.txt", content=b"Alice likes tea.")


def test_rejects_empty_content() -> None:
    with pytest.raises(DocumentParseError, match="empty"):
        parse_document(source_kind="txt", filename="empty.txt", content=b"")
```

- [ ] **Step 2: Implement parser API**

Create:

```python
@dataclass(frozen=True)
class ParsedChunk:
    chunk_index: int
    content: str
    content_hash: str
    token_estimate: int
    title: str | None
    location_label: str
    page_start: int | None = None
    page_end: int | None = None
    section_path: str | None = None
    row_start: int | None = None
    row_end: int | None = None
    slide_number: int | None = None
    json_path: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class DocumentParseResult:
    source_kind: str
    filename: str | None
    content_hash: str
    chunks: list[ParsedChunk]
    metadata: dict[str, object]


class DocumentParseError(ValueError):
    safe_message: str
```

Parser rules:

- Extend `SourceKind` before implementing parser tests so `docx`, `xlsx`, `pptx`, `html`, `json`, and `csv` validate through API schemas.
- `manual`, `txt`, `markdown`: decode UTF-8 and chunk by headings/paragraphs.
- `pdf`: use `pypdf`. Preserve page numbers. If no extractable text is found, raise `DocumentParseError("PDF has no extractable text. OCR is required before import.")`.
- `docx`: use `python-docx`; include paragraphs and table rows.
- `xlsx`: use `openpyxl`; chunk by sheet and row groups; keep header row in each chunk.
- `pptx`: use `python-pptx`; chunk by slide.
- `html`: use BeautifulSoup; remove `script`, `style`, `noscript`; chunk visible text by headings/paragraphs.
- `json`: parse JSON; flatten to readable path/value lines; preserve `json_path`.
- `csv`: parse with Python `csv`; chunk by row groups; keep header.

Safety rules:

- Max upload bytes: `Settings().knowledge_max_upload_bytes`.
- Max extracted text bytes: `Settings().knowledge_max_extracted_text_bytes`.
- Max PDF pages: `Settings().knowledge_max_pdf_pages`.
- Chunk target and overlap: `Settings().knowledge_chunk_target_chars` and `Settings().knowledge_chunk_overlap_chars`.
- Never include local absolute paths in exceptions.
- Invalid filenames cannot include `..`, slash, backslash, control characters, or more than 160 characters.

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/unit/test_document_parsers.py -v
```

Expected: pass.

### Task 5: Persist Source Chunks Through Knowledge Sources Service

**Files:**
- Modify: `backend/personaforge/services/knowledge_sources.py`
- Create: `tests/integration/test_knowledge_source_chunks.py`

- [ ] **Step 1: Write integration tests**

Create `tests/integration/test_knowledge_source_chunks.py`:

```python
from tests.helpers import create_test_client


def test_manual_source_creates_chunks_and_updates_status() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]

    response = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea.\n\nAlice works as a product designer.",
            "filename": "manual-notes.txt",
        },
    )

    assert response.status_code == 200
    source_id = response.json()["source_id"]
    source = connection.execute("select parse_status, index_status, chunk_count from wiki_source where id = ?", (source_id,)).fetchone()
    chunks = connection.execute("select source_id, content, location_label from wiki_source_chunk where source_id = ? order by chunk_index", (source_id,)).fetchall()
    assert source["parse_status"] == "parsed"
    assert source["chunk_count"] == len(chunks)
    assert len(chunks) >= 1
    assert "Alice" in chunks[0]["content"]
    assert chunks[0]["location_label"]


def test_source_list_includes_pipeline_status_and_chunk_count() -> None:
    client, _ = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea.",
        },
    )

    response = client.get(f"/api/knowledge/sources?persona_id={persona_id}")

    source = response.json()["sources"][0]
    assert source["parse_status"] == "parsed"
    assert source["chunk_count"] >= 1
```

- [ ] **Step 2: Implement chunk persistence**

Update `create_knowledge_source`:

- Use `parse_document` for all non-`chat_import` sources, including manual content.
- Insert `wiki_source`.
- Insert chunks into `wiki_source_chunk`.
- Set `parse_status = 'parsed'`, `chunk_count`, `content_hash`, `metadata_json`, `updated_at`.
- For parser failures, create source only when useful for user-visible failure tracking; set `parse_status = 'failed'` or `needs_ocr`, `error_summary`, and no chunks.

Update `KnowledgeSourceView` to include:

- `parse_status`
- `index_status`
- `chunk_count`
- `error_summary`

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/integration/test_knowledge_source_chunks.py tests/api/test_knowledge_sources_api.py -v
```

Expected: pass.

---

## Phase 3: Upload And Job APIs

### Task 6: Add Source Upload And Job Routes

**Files:**
- Modify: `backend/personaforge/api/knowledge.py`
- Modify: `backend/personaforge/services/knowledge_sources.py`
- Create: `tests/api/test_knowledge_source_upload_api.py`
- Create: `tests/api/test_knowledge_jobs_api.py`

- [ ] **Step 1: Write upload API tests**

Create `tests/api/test_knowledge_source_upload_api.py`:

```python
from pathlib import Path

from tests.helpers import create_test_client


FIXTURE_DIR = Path("tests/fixtures/knowledge")


def test_upload_txt_source_creates_job_and_chunks() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    content = (FIXTURE_DIR / "manual_notes.txt").read_bytes()

    response = client.post(
        "/api/knowledge/sources/upload",
        data={"persona_id": persona_id, "visibility": "private", "source_kind": "txt"},
        files={"file": ("manual_notes.txt", content, "text/plain")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["source_id"]
    assert payload["job_id"]
    assert connection.execute("select count(*) from wiki_source_chunk where source_id = ?", (payload["source_id"],)).fetchone()[0] >= 1


def test_upload_rejects_other_persona_missing() -> None:
    client, _ = create_test_client()

    response = client.post(
        "/api/knowledge/sources/upload",
        data={"persona_id": "missing", "visibility": "private", "source_kind": "txt"},
        files={"file": ("manual_notes.txt", b"Alice likes tea.", "text/plain")},
    )

    assert response.status_code == 404


def test_upload_scan_like_pdf_reports_needs_ocr_without_path_leak() -> None:
    client, _ = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    content = (FIXTURE_DIR / "scan_like.pdf").read_bytes()

    response = client.post(
        "/api/knowledge/sources/upload",
        data={"persona_id": persona_id, "visibility": "private", "source_kind": "pdf"},
        files={"file": ("scan_like.pdf", content, "application/pdf")},
    )

    assert response.status_code == 422
    assert "OCR" in response.text
    assert "G:\\" not in response.text
```

- [ ] **Step 2: Write job API tests**

Create `tests/api/test_knowledge_jobs_api.py`:

```python
from tests.helpers import create_test_client


def test_get_knowledge_job_is_persona_scoped() -> None:
    client, connection = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    connection.execute(
        """
        insert into knowledge_job(
            id, persona_id, source_id, job_type, status, progress_current,
            progress_total, stage, error_summary, metadata_json, created_at, updated_at
        )
        values('job-1', ?, null, 'source_parse', 'completed', 1, 1, 'done', null, '{}', 'now', 'now')
        """,
        (alice,),
    )
    connection.commit()

    assert client.get(f"/api/knowledge/jobs/job-1?persona_id={alice}").status_code == 200
    assert client.get(f"/api/knowledge/jobs/job-1?persona_id={bob}").status_code == 404
```

- [ ] **Step 3: Implement routes**

Add:

- `POST /api/knowledge/sources/upload`
- `GET /api/knowledge/jobs/{job_id}`

Implementation rules:

- This first pass may process synchronously inside the request but must still create a `knowledge_job` record with completed/failed status. Later tasks may make it truly backgrounded.
- The frontend contract must see job progress even when the job completed quickly.
- Upload errors must return safe messages.
- Unsupported file types return 400.
- Parser `needs_ocr` returns 422.

- [ ] **Step 4: Verify**

Run:

```powershell
python -m pytest tests/api/test_knowledge_source_upload_api.py tests/api/test_knowledge_jobs_api.py -v
```

Expected: pass.

### Task 7: Add Chunk Listing, Search, And Pagination API

**Files:**
- Modify: `backend/personaforge/api/knowledge.py`
- Modify: `backend/personaforge/services/knowledge_sources.py`
- Create: `tests/api/test_knowledge_chunks_api.py`

- [ ] **Step 1: Write chunk API tests**

Create `tests/api/test_knowledge_chunks_api.py`:

```python
from tests.helpers import create_test_client


def create_source(client, persona_id: str, content: str) -> str:
    return client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": content,
        },
    ).json()["source_id"]


def test_list_chunks_is_paginated_and_searchable() -> None:
    client, _ = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    source_id = create_source(
        client,
        persona_id,
        "Alice likes green tea.\n\nAlice works as a product designer.\n\nAlice avoids family addresses.",
    )

    response = client.get(
        f"/api/knowledge/sources/{source_id}/chunks?persona_id={persona_id}&q=designer&page=1&page_size=10"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 1
    assert payload["chunks"]
    assert "designer" in payload["chunks"][0]["content"]


def test_list_chunks_rejects_other_persona() -> None:
    client, _ = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    source_id = create_source(client, alice, "Alice likes green tea.")

    response = client.get(f"/api/knowledge/sources/{source_id}/chunks?persona_id={bob}")

    assert response.status_code == 404
```

- [ ] **Step 2: Implement chunk listing**

Rules:

- Page size default: 25.
- Page size max: 100.
- `q` is a simple local `LIKE` search for now.
- Return:

```json
{
  "chunks": [],
  "total": 0,
  "page": 1,
  "page_size": 25
}
```

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/api/test_knowledge_chunks_api.py -v
```

Expected: pass.

---

## Phase 4: Retrieval And Chat Source Citations

### Task 8: Index Source Chunks For Retrieval

**Files:**
- Modify: `backend/personaforge/services/retrieval.py`
- Modify: `backend/personaforge/api/retrieval.py`
- Create: `tests/integration/test_source_chunk_retrieval.py`

- [ ] **Step 1: Write retrieval tests**

Create `tests/integration/test_source_chunk_retrieval.py`:

```python
from personaforge.services.retrieval import HashingEmbeddingProvider, rebuild_vector_index, retrieve_vector_chat_context
from tests.helpers import create_test_client


def test_retrieval_indexes_source_chunks_as_source_scope() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice has a textbook note about vector search.",
        },
    )
    provider = HashingEmbeddingProvider(model="test")

    rebuild = rebuild_vector_index(connection, persona_id=persona_id, embedding_provider=provider)
    context = retrieve_vector_chat_context(
        connection,
        persona_id=persona_id,
        query="vector search",
        scope="personal",
        embedding_provider=provider,
        limit=5,
    )

    assert rebuild.indexed_count >= 1
    assert any(citation["source_table"] == "wiki_source_chunk" for citation in context.citations)
    assert any(citation["scope"] == "source" for citation in context.citations)
```

- [ ] **Step 2: Update indexing**

Update `_indexable_rows`:

- Include `wiki_source_chunk` rows whose source is not deleted and whose source visibility belongs to the persona.
- Use item type `source_chunk`, source table `wiki_source_chunk`.
- Keep confirmed `wiki_claim` and `style_example` indexing intact.

Update `_vector_source_metadata`:

- For `wiki_source_chunk`, return source metadata only when:
  - owner persona matches, or
  - `scope == "personal_shared"` and source visibility is shared.
- Include:
  - `source_table`
  - `source_id`
  - `title`
  - `quote`
  - `persona_id`
  - `scope: "source"`
  - `filename`
  - `location_label`
  - `source_kind`

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/integration/test_source_chunk_retrieval.py tests/integration/test_retrieval_personal_shared.py -v
```

Expected: pass.

### Task 9: Separate Source Material From Confirmed Knowledge In Chat

**Files:**
- Modify: `backend/personaforge/services/chat.py`
- Modify: `backend/personaforge/api/chat.py`
- Modify: `frontend/src/pages/ChatPage.tsx`
- Create: `tests/api/test_chat_source_chunk_citations.py`
- Create: `frontend/src/pages/ChatSourceCitations.test.tsx`

- [ ] **Step 1: Write backend chat citation tests**

Create `tests/api/test_chat_source_chunk_citations.py`:

```python
from tests.helpers import create_test_client


def test_chat_returns_source_chunk_citation_without_confirming_fact() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    connection.execute(
        """
        insert into model_provider(
            id, provider_type, base_url, api_key, chat_model,
            embedding_provider_type, embedding_base_url, embedding_api_key, embedding_model,
            timeout_seconds, cloud_privacy_confirmed, is_active, created_at, updated_at
        )
        values(
            'provider-local-bge', 'local', 'http://127.0.0.1:11434/v1', null, 'chat-model',
            'local', null, null, 'BAAI/bge-m3', 30, 0, 1, 'now', 'now'
        )
        """
    )
    connection.commit()
    client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice source material says she studies vector search.",
        },
    )
    assert connection.execute("select count(*) from wiki_claim where persona_id = ?", (persona_id,)).fetchone()[0] == 0
    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": persona_id, "title": "default", "knowledge_scope": "personal"},
    ).json()

    response = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "What does the source say about vector search?", "knowledge_scope": "personal"},
    )

    assert response.status_code == 200
    citations = response.json()["citations"]
    assert any(citation["source_table"] == "wiki_source_chunk" for citation in citations)
    assert any(citation["scope"] == "source" for citation in citations)
```

- [ ] **Step 2: Write frontend citation display test**

Create `frontend/src/pages/ChatSourceCitations.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ChatPage } from "./ChatPage";

describe("Chat source citations", () => {
  it("labels source material separately from confirmed knowledge", async () => {
    const api = {
      listPersonas: vi.fn(async () => ({
        personas: [{ id: "p1", label: "alice", display_name: "Alice", alias_count: 0, message_count: 0, source_count: 1, created_at: "now" }]
      })),
      createChatSession: vi.fn(async () => ({ session_id: "s1", knowledge_scope: "personal" as const })),
      sendChatMessage: vi.fn(async () => ({
        answer: "Answer from source.",
        citations: [
          { source_table: "wiki_source_chunk", source_id: "chunk-1", quote: "Alice studies vector search.", scope: "source" as const },
          { source_table: "wiki_claim", source_id: "claim-1", quote: "Alice likes tea.", scope: "personal" as const }
        ],
        model_metadata: { provider_type: "mock" as const, retrieval_mode: "vector" as const }
      })),
      getRetrievalStatus: vi.fn(async () => ({ needs_rebuild: false, embedding_model: "test" })),
      rebuildRetrievalIndex: vi.fn(async () => ({ indexed_count: 1, embedding_model: "test" }))
    };

    render(<ChatPage api={api} />);
    await userEvent.type(await screen.findByLabelText("输入消息"), "vector search");
    await userEvent.click(screen.getByRole("button", { name: "发送" }));
    await userEvent.click(await screen.findByRole("button", { name: /来源/ }));

    expect(await screen.findByText("资料来源")).toBeInTheDocument();
    expect(screen.getByText("已确认知识")).toBeInTheDocument();
  });
});
```

- [ ] **Step 3: Implement chat separation**

Rules:

- Backend should preserve `scope` from retrieval citations.
- `_retrieval_metadata` should count `knowledge_items_used` from `wiki_claim` and `wiki_entry`, and should expose a new `source_chunks_used` count for `wiki_source_chunk`.
- Frontend source panel should group citations:
  - `资料来源` for `scope === "source"`
  - `已确认知识` for `scope === "personal" || scope === "shared"`
  - `语言风格样例` for `scope === "style"`
- Do not label source chunks as confirmed facts.

- [ ] **Step 4: Verify**

Run:

```powershell
python -m pytest tests/api/test_chat_source_chunk_citations.py -v
cd frontend
npm run test -- ChatSourceCitations.test.tsx
npm run typecheck
```

Expected: pass.

---

## Phase 5: Compilation And Bulk Review

### Task 10: Compile Selected Source Chunks Into Pending Claims

**Files:**
- Modify: `backend/personaforge/services/knowledge_compile.py`
- Modify: `backend/personaforge/api/knowledge.py`
- Create: `tests/integration/test_compile_selected_chunks.py`
- Create: `tests/api/test_compile_selected_chunks_api.py`

- [ ] **Step 1: Write service tests**

Create `tests/integration/test_compile_selected_chunks.py`:

```python
from personaforge.services.knowledge_compile import compile_source_to_claims
from tests.helpers import create_test_client


def test_compile_specific_chunks_creates_pending_claims_only_for_selected_chunks() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    source_id = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea.\n\nAlice works as a product designer.",
        },
    ).json()["source_id"]
    chunks = connection.execute("select id, content from wiki_source_chunk where source_id = ? order by chunk_index", (source_id,)).fetchall()

    result = compile_source_to_claims(
        connection,
        persona_id=persona_id,
        source_id=source_id,
        chunk_ids=[chunks[0]["id"]],
    )

    claims = connection.execute("select text, status from wiki_claim where persona_id = ?", (persona_id,)).fetchall()
    assert result.created_claim_count >= 1
    assert all(row["status"] == "pending" for row in claims)
    assert any("green tea" in row["text"] for row in claims)
    assert not any("designer" in row["text"] for row in claims)
```

- [ ] **Step 2: Write API tests**

Create `tests/api/test_compile_selected_chunks_api.py`:

```python
from tests.helpers import create_test_client


def test_compile_endpoint_accepts_chunk_selector() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    source_id = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea.\n\nAlice works as a product designer.",
        },
    ).json()["source_id"]
    chunk_id = connection.execute("select id from wiki_source_chunk where source_id = ? order by chunk_index limit 1", (source_id,)).fetchone()["id"]

    response = client.post(
        f"/api/knowledge/sources/{source_id}/compile",
        json={"persona_id": persona_id, "chunk_ids": [chunk_id]},
    )

    assert response.status_code == 200
    assert response.json()["created_claim_count"] >= 1
```

- [ ] **Step 3: Implement selected compilation**

Rules:

- Existing `compile_source_to_claims` may keep old full-source behavior for compatibility, but add optional selectors:
  - `chunk_ids`
  - `page_start/page_end`
  - `section_path`
- The compiler reads chunk content when selectors are provided.
- All new claims start as `pending`.
- Duplicate claims are skipped using existing uniqueness rules.
- For this plan, the initial compiler may remain deterministic/rule-based. LLM-assisted extraction can be added behind the same interface later, respecting provider privacy confirmation.

- [ ] **Step 4: Verify**

Run:

```powershell
python -m pytest tests/integration/test_compile_selected_chunks.py tests/api/test_compile_selected_chunks_api.py -v
```

Expected: pass.

### Task 11: Add Bulk Claim Review API

**Files:**
- Modify: `backend/personaforge/api/knowledge.py`
- Modify: `backend/personaforge/services/knowledge_compile.py`
- Create: `tests/api/test_knowledge_bulk_review_api.py`

- [ ] **Step 1: Write bulk review tests**

Create `tests/api/test_knowledge_bulk_review_api.py`:

```python
from tests.helpers import create_test_client


def create_pending_claims(client, connection):
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    source_id = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea. Alice works as a product designer.",
        },
    ).json()["source_id"]
    client.post(f"/api/knowledge/sources/{source_id}/compile", json={"persona_id": persona_id})
    claim_ids = [row["id"] for row in connection.execute("select id from wiki_claim where persona_id = ?", (persona_id,))]
    return persona_id, source_id, claim_ids


def test_bulk_review_selected_claim_ids() -> None:
    client, connection = create_test_client()
    persona_id, _, claim_ids = create_pending_claims(client, connection)

    response = client.post(
        "/api/knowledge/claims/bulk-update",
        json={"persona_id": persona_id, "claim_ids": claim_ids, "status": "confirmed"},
    )

    assert response.status_code == 200
    assert response.json()["updated_count"] == len(claim_ids)
    statuses = {row["status"] for row in connection.execute("select status from wiki_claim where persona_id = ?", (persona_id,))}
    assert statuses == {"confirmed"}


def test_bulk_review_filter_is_persona_scoped() -> None:
    client, connection = create_test_client()
    alice, source_id, _ = create_pending_claims(client, connection)
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    connection.execute(
        """
        insert into wiki_claim(
            id, persona_id, source_id, claim_type, status, text,
            subject_text, predicate, object_text, confidence, evidence_quote,
            location_json, created_at, updated_at
        )
        values('bob-claim', ?, null, 'fact', 'pending', 'Bob private pending.',
               'Bob', 'private', 'pending', 0.5, 'Bob private pending.', '{}', 'now', 'now')
        """,
        (bob,),
    )
    connection.commit()

    response = client.post(
        "/api/knowledge/claims/bulk-update",
        json={"persona_id": alice, "filter": {"status": "pending", "source_id": source_id}, "status": "rejected"},
    )

    assert response.status_code == 200
    assert connection.execute("select status from wiki_claim where id = 'bob-claim'").fetchone()["status"] == "pending"
```

- [ ] **Step 2: Implement bulk update**

Rules:

- Support selected IDs and filter-based update.
- Filters allowed in first version:
  - `status`
  - `source_id`
  - `claim_type`
  - `q`
- Always include `persona_id` in the SQL predicate.
- Reject empty selector with 422.
- After confirming claims, mark relevant retrieval index as stale or rebuild immediately if current pattern does so. Minimum acceptable behavior: `retrieval/status` reports needs rebuild.

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/api/test_knowledge_bulk_review_api.py tests/api/test_knowledge_claims_api.py -v
```

Expected: pass.

---

## Phase 6: Graph Derivation And Light Editing

### Task 12: Derive Graph From Confirmed Claims And Preserve Source Links

**Files:**
- Modify: `backend/personaforge/services/knowledge_graph.py`
- Modify: `backend/personaforge/api/knowledge.py`
- Create: `tests/integration/test_graph_from_confirmed_claims.py`

- [ ] **Step 1: Write graph derivation tests**

Create `tests/integration/test_graph_from_confirmed_claims.py`:

```python
from personaforge.services.knowledge_graph import rebuild_graph_for_persona
from tests.helpers import create_test_client


def test_graph_uses_confirmed_claims_not_raw_chunks() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    source_id = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea.",
        },
    ).json()["source_id"]
    rebuild_graph_for_persona(connection, persona_id=persona_id)
    assert connection.execute("select count(*) from wiki_entity where persona_id = ?", (persona_id,)).fetchone()[0] <= 1

    client.post(f"/api/knowledge/sources/{source_id}/compile", json={"persona_id": persona_id})
    claim_id = connection.execute("select id from wiki_claim where persona_id = ? limit 1", (persona_id,)).fetchone()["id"]
    client.patch(f"/api/knowledge/claims/{claim_id}", json={"persona_id": persona_id, "status": "confirmed"})
    result = rebuild_graph_for_persona(connection, persona_id=persona_id)

    assert result.entity_count >= 1
    assert result.relation_count >= 1
```

- [ ] **Step 2: Update graph derivation**

Rules:

- Only confirmed claims generate durable graph entities and relations.
- Pending/rejected claims do not create confirmed graph facts.
- Conflict claims may appear in counts or conflict overlays but must not be injected as confirmed edges.
- Entity/relation metadata should retain `source_claim_id` and source provenance where available.

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/integration/test_graph_from_confirmed_claims.py tests/integration/test_knowledge_graph_derivation.py tests/api/test_knowledge_graph_api.py -v
```

Expected: pass.

### Task 13: Add Graph Light Editing APIs

**Files:**
- Modify: `backend/personaforge/services/knowledge_graph.py`
- Modify: `backend/personaforge/api/knowledge.py`
- Create: `tests/api/test_knowledge_graph_edit_api.py`

- [ ] **Step 1: Write graph edit API tests**

Create `tests/api/test_knowledge_graph_edit_api.py`:

```python
from tests.helpers import create_test_client


def seed_graph(connection, persona_id: str) -> None:
    connection.execute(
        """
        insert into wiki_entity(id, persona_id, entity_type, name, normalized_name, metadata_json, created_at, updated_at)
        values('entity-1', ?, 'topic', 'Green tea', 'green tea', '{}', 'now', 'now')
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into wiki_entity(id, persona_id, entity_type, name, normalized_name, metadata_json, created_at, updated_at)
        values('entity-2', ?, 'topic', 'Tea', 'tea', '{}', 'now', 'now')
        """,
        (persona_id,),
    )
    connection.execute(
        """
        insert into wiki_relation(
            id, persona_id, source_claim_id, from_entity_id, to_entity_id,
            relation_type, confidence, status, metadata_json, created_at, updated_at
        )
        values('relation-1', ?, null, 'entity-1', 'entity-2', 'mentions', 0.5, 'confirmed', '{}', 'now', 'now')
        """,
        (persona_id,),
    )
    connection.commit()


def test_update_graph_entity_name_and_type() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    seed_graph(connection, persona_id)

    response = client.patch(
        "/api/knowledge/graph/entities/entity-1",
        json={"persona_id": persona_id, "name": "Jasmine tea", "entity_type": "preference"},
    )

    assert response.status_code == 200
    row = connection.execute("select name, entity_type from wiki_entity where id = 'entity-1'").fetchone()
    assert row["name"] == "Jasmine tea"
    assert row["entity_type"] == "preference"


def test_merge_entities_repoints_relations() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    seed_graph(connection, persona_id)

    response = client.post(
        "/api/knowledge/graph/entities/merge",
        json={"persona_id": persona_id, "source_entity_id": "entity-1", "target_entity_id": "entity-2"},
    )

    assert response.status_code == 200
    assert connection.execute("select 1 from wiki_entity where id = 'entity-1'").fetchone() is None
    relation = connection.execute("select from_entity_id, to_entity_id from wiki_relation where id = 'relation-1'").fetchone()
    assert "entity-1" not in {relation["from_entity_id"], relation["to_entity_id"]}


def test_update_relation_type_and_status() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    seed_graph(connection, persona_id)

    response = client.patch(
        "/api/knowledge/graph/relations/relation-1",
        json={"persona_id": persona_id, "relation_type": "prefers", "status": "confirmed"},
    )

    assert response.status_code == 200
    row = connection.execute("select relation_type from wiki_relation where id = 'relation-1'").fetchone()
    assert row["relation_type"] == "prefers"
```

- [ ] **Step 2: Implement graph edit operations**

Rules:

- Every graph edit must require `persona_id`.
- Entity rename updates `name`, `normalized_name`, `entity_type`, and `updated_at`.
- Entity merge:
  - Repoint relations from source entity to target entity.
  - Delete source entity.
  - Avoid self-loop duplicates when possible.
- Relation update:
  - Allows `relation_type` and `status`.
  - Status values are `confirmed`, `conflict`, and `rejected`.
- Other personas cannot edit entities or relations they do not own.

- [ ] **Step 3: Verify**

Run:

```powershell
python -m pytest tests/api/test_knowledge_graph_edit_api.py tests/api/test_knowledge_graph_api.py -v
```

Expected: pass.

---

## Phase 7: Frontend Knowledge Management UI

### Task 14: Extend Frontend API Client

**Files:**
- Modify: `frontend/src/api/client.ts`
- Create: `frontend/src/api/knowledge-client.test.ts`

- [ ] **Step 1: Write client tests**

Create `frontend/src/api/knowledge-client.test.ts`:

```ts
import { describe, expect, it, vi } from "vitest";
import {
  bulkUpdateKnowledgeClaims,
  compileKnowledgeSourceChunks,
  listKnowledgeChunks,
  uploadKnowledgeSource
} from "./client";

describe("knowledge client", () => {
  it("uploads knowledge sources with multipart form data", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ source_id: "s1", job_id: "j1" }), { status: 200 })
    );

    await uploadKnowledgeSource({
      persona_id: "p1",
      visibility: "private",
      source_kind: "txt",
      file: new File(["Alice likes tea."], "alice.txt", { type: "text/plain" })
    });

    expect(fetchMock.mock.calls[0][1]?.body).toBeInstanceOf(FormData);
    fetchMock.mockRestore();
  });

  it("builds chunk list query", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ chunks: [], total: 0, page: 1, page_size: 25 }), { status: 200 })
    );

    await listKnowledgeChunks("p1", "s1", { q: "tea", page: 1, page_size: 25 });

    expect(String(fetchMock.mock.calls[0][0])).toContain("/api/knowledge/sources/s1/chunks");
    expect(String(fetchMock.mock.calls[0][0])).toContain("q=tea");
    fetchMock.mockRestore();
  });

  it("posts compile and bulk review requests", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ created_claim_count: 1, skipped_duplicate_count: 0 }), { status: 200 })
    );

    await compileKnowledgeSourceChunks("p1", "s1", { chunk_ids: ["c1"] });
    await bulkUpdateKnowledgeClaims({ persona_id: "p1", claim_ids: ["claim-1"], status: "confirmed" });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    fetchMock.mockRestore();
  });
});
```

- [ ] **Step 2: Implement typed client additions**

Add types:

- `KnowledgeJobView`
- `KnowledgeSourceChunkView`
- `KnowledgeChunksResponse`
- `KnowledgeSourceUploadInput`
- `KnowledgeSourceUploadResponse`
- `KnowledgeBulkClaimUpdateInput`
- `KnowledgeBulkClaimUpdateResult`
- `KnowledgeGraphEntityUpdateInput`
- `KnowledgeGraphEntityMergeInput`
- `KnowledgeGraphRelationUpdateInput`

Add functions:

- `uploadKnowledgeSource`
- `getKnowledgeJob`
- `listKnowledgeChunks`
- `compileKnowledgeSourceChunks`
- `bulkUpdateKnowledgeClaims`
- `updateKnowledgeGraphEntity`
- `mergeKnowledgeGraphEntities`
- `updateKnowledgeGraphRelation`

Also update existing frontend types before page tests:

- `KnowledgeSourceInput.source_kind` must include `docx`, `xlsx`, `pptx`, `html`, `json`, and `csv`.
- `KnowledgeSourceView` must include `parse_status`, `index_status`, `chunk_count`, and `error_summary`.
- The local `KnowledgePageApi` type in `frontend/src/pages/KnowledgePage.tsx` must include the optional new methods used by Tasks 15-17 so component tests can pass typed fakes.
- `ChatAnswer.model_metadata` must include optional `source_chunks_used?: number`.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- knowledge-client.test.ts
npm run typecheck
```

Expected: pass.

### Task 15: Upgrade Knowledge Page Source And Chunk Views

**Files:**
- Modify: `frontend/src/pages/KnowledgePage.tsx`
- Modify: `frontend/src/styles.css`
- Create: `frontend/src/pages/KnowledgePageSourceChunks.test.tsx`

- [ ] **Step 1: Write source/chunk UI tests**

Create `frontend/src/pages/KnowledgePageSourceChunks.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { KnowledgePage } from "./KnowledgePage";

function fakeApi() {
  return {
    listPersonas: vi.fn(async () => ({
      personas: [{ id: "p1", label: "alice", display_name: "Alice", alias_count: 0, message_count: 0, source_count: 1, created_at: "now" }]
    })),
    listKnowledgeSources: vi.fn(async () => ({
      sources: [{ id: "s1", persona_id: "p1", source_kind: "pdf", visibility: "private", filename: "alice.pdf", created_at: "now", claim_count: 0, chunk_count: 2, parse_status: "parsed", index_status: "indexed" }]
    })),
    listKnowledgeClaims: vi.fn(async () => ({ claims: [] })),
    getKnowledgeGraph: vi.fn(async () => ({ nodes: [], edges: [], truncated: false, counts: {} })),
    listKnowledgeChunks: vi.fn(async () => ({
      chunks: [{ id: "c1", persona_id: "p1", source_id: "s1", chunk_index: 0, content: "Alice likes green tea.", content_hash: "h", token_estimate: 4, location_label: "page 1", metadata_json: "{}", created_at: "now" }],
      total: 1,
      page: 1,
      page_size: 25
    })),
    uploadKnowledgeSource: vi.fn(async () => ({ source_id: "s2", job_id: "j1" })),
    compileKnowledgeSourceChunks: vi.fn(async () => ({ created_claim_count: 1, skipped_duplicate_count: 0 })),
    updateKnowledgeClaim: vi.fn(async () => undefined)
  };
}

describe("KnowledgePage source chunks", () => {
  it("shows source status and chunk browser", async () => {
    const api = fakeApi();

    render(<KnowledgePage api={api} />);
    await userEvent.click(await screen.findByRole("tab", { name: "资料片段" }));

    expect(await screen.findByText("Alice likes green tea.")).toBeInTheDocument();
    expect(screen.getByText("page 1")).toBeInTheDocument();
  });

  it("compiles a selected chunk", async () => {
    const api = fakeApi();

    render(<KnowledgePage api={api} />);
    await userEvent.click(await screen.findByRole("tab", { name: "资料片段" }));
    await userEvent.click(await screen.findByRole("checkbox", { name: /选择片段/ }));
    await userEvent.click(screen.getByRole("button", { name: "编译所选片段" }));

    expect(api.compileKnowledgeSourceChunks).toHaveBeenCalledWith("p1", "s1", { chunk_ids: ["c1"] });
  });
});
```

- [ ] **Step 2: Implement source and chunk views**

UI requirements:

- Tabs:
  - `资料源`
  - `资料片段`
  - `候选知识`
  - `知识图谱`
  - `编译任务`
- Source view:
  - File upload input with accept `.txt,.md,.markdown,.pdf,.docx,.xlsx,.pptx,.html,.json,.csv`.
  - Visibility radio or segmented control: `私有`, `共享`.
  - Status labels: `等待解析`, `已解析`, `解析失败`, `需要 OCR`, `未索引`, `已索引`, `索引失败`.
- Chunk view:
  - Source selector.
  - Search input.
  - Paginated table.
  - Checkbox per chunk.
  - Button `编译所选片段`.
- Large text must not overflow compact cells.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- KnowledgePageSourceChunks.test.tsx
npm run typecheck
```

Expected: pass.

### Task 16: Add Candidate Knowledge Bulk Review UI

**Files:**
- Modify: `frontend/src/pages/KnowledgePage.tsx`
- Modify: `frontend/src/styles.css`
- Create: `frontend/src/pages/KnowledgePageBulkReview.test.tsx`

- [ ] **Step 1: Write bulk review UI tests**

Create `frontend/src/pages/KnowledgePageBulkReview.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { KnowledgePage } from "./KnowledgePage";

describe("KnowledgePage bulk review", () => {
  it("supports page selection and filter-wide bulk confirmation", async () => {
    const api = {
      listPersonas: vi.fn(async () => ({
        personas: [{ id: "p1", label: "alice", display_name: "Alice", alias_count: 0, message_count: 0, source_count: 1, created_at: "now" }]
      })),
      listKnowledgeSources: vi.fn(async () => ({ sources: [] })),
      listKnowledgeChunks: vi.fn(async () => ({ chunks: [], total: 0, page: 1, page_size: 25 })),
      listKnowledgeClaims: vi.fn(async () => ({
        claims: [
          { id: "claim-1", persona_id: "p1", source_id: "s1", claim_type: "preference", status: "pending", text: "Alice likes tea.", evidence_quote: "Alice likes tea." },
          { id: "claim-2", persona_id: "p1", source_id: "s1", claim_type: "fact", status: "pending", text: "Alice works as a designer.", evidence_quote: "Alice works as a designer." }
        ]
      })),
      getKnowledgeGraph: vi.fn(async () => ({ nodes: [], edges: [], truncated: false, counts: {} })),
      bulkUpdateKnowledgeClaims: vi.fn(async () => ({ updated_count: 2, skipped_count: 0 })),
      updateKnowledgeClaim: vi.fn(async () => undefined)
    };

    render(<KnowledgePage api={api} />);
    await userEvent.click(await screen.findByRole("tab", { name: "候选知识" }));
    await userEvent.click(await screen.findByRole("checkbox", { name: "全选当前页" }));
    await userEvent.click(screen.getByRole("button", { name: "一键确认" }));

    expect(api.bulkUpdateKnowledgeClaims).toHaveBeenCalledWith({
      persona_id: "p1",
      claim_ids: ["claim-1", "claim-2"],
      status: "confirmed"
    });
  });
});
```

- [ ] **Step 2: Implement bulk review UI**

Rules:

- Candidate table shows pending, conflict, rejected, and confirmed filters.
- Default filter is `pending`.
- Per-row checkbox.
- Header checkbox labeled `全选当前页`.
- Filter-wide action labeled `全选当前筛选结果`.
- Bulk buttons:
  - `一键确认`
  - `一键驳回`
  - `标记冲突`
- Disable bulk buttons when neither selected IDs nor filter-wide selection is active.
- Display success summary: `已更新 X 条，跳过 Y 条`.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- KnowledgePageBulkReview.test.tsx
npm run typecheck
```

Expected: pass.

### Task 17: Add Graph Light Editing UI

**Files:**
- Modify: `frontend/src/components/KnowledgeGraph.tsx`
- Modify: `frontend/src/pages/KnowledgePage.tsx`
- Create: `frontend/src/components/KnowledgeGraphEdit.test.tsx`

- [ ] **Step 1: Write graph edit component tests**

Create `frontend/src/components/KnowledgeGraphEdit.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { KnowledgeGraph } from "./KnowledgeGraph";

describe("KnowledgeGraph light editing", () => {
  it("calls entity edit handler from detail panel", async () => {
    const onEditEntity = vi.fn(async () => undefined);

    render(
      <KnowledgeGraph
        graph={{
          nodes: [{ data: { id: "entity-1", label: "Tea", type: "topic", status: "confirmed", persona_id: "p1" } }],
          edges: [],
          truncated: false,
          counts: {}
        }}
        selectedElementId="entity-1"
        onReview={vi.fn()}
        onEditEntity={onEditEntity}
        onMergeEntities={vi.fn()}
        onEditRelation={vi.fn()}
      />
    );
    await userEvent.click(await screen.findByRole("button", { name: "编辑实体" }));
    await userEvent.clear(screen.getByLabelText("实体名称"));
    await userEvent.type(screen.getByLabelText("实体名称"), "Green tea");
    await userEvent.click(screen.getByRole("button", { name: "保存实体" }));

    expect(onEditEntity).toHaveBeenCalledWith("entity-1", { name: "Green tea", entity_type: "topic" });
  });
});
```

- [ ] **Step 2: Implement graph edit UI**

Rules:

- Selected entity panel shows:
  - entity name
  - entity type
  - source claim id when present
  - buttons: `编辑实体`, `合并实体`
- Selected relation panel shows:
  - relation type
  - status
  - source claim id
  - button: `编辑关系`
- The graph component receives callbacks; API calls stay in `KnowledgePage`.
- Failed save leaves the edit panel open and displays a Chinese error.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- KnowledgeGraphEdit.test.tsx
npm run typecheck
```

Expected: pass.

---

## Phase 8: Mature Verification Gates

### Task 18: Security And Privacy Tests

**Files:**
- Create: `tests/security/test_source_chunk_privacy.py`

- [ ] **Step 1: Add source chunk privacy tests**

Create `tests/security/test_source_chunk_privacy.py`:

```python
from tests.helpers import create_test_client


def test_private_source_chunks_do_not_cross_personas_in_api_or_chat() -> None:
    client, _ = create_test_client()
    alice = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    bob = client.post("/api/personas", json={"label": "bob", "display_name": "Bob"}).json()["persona_id"]
    client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": bob,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Bob private textbook phrase.",
        },
    )

    sources = client.get(f"/api/knowledge/sources?persona_id={alice}").text
    assert "Bob private textbook phrase" not in sources

    session = client.post(
        "/api/chat/sessions",
        json={"persona_id": alice, "title": "default", "knowledge_scope": "personal_shared"},
    ).json()
    answer = client.post(
        f"/api/chat/sessions/{session['session_id']}/messages",
        json={"content": "textbook phrase", "knowledge_scope": "personal_shared"},
    ).text
    assert "Bob private textbook phrase" not in answer


def test_cloud_compile_requires_privacy_confirmation() -> None:
    client, _ = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    client.post(
        "/api/providers",
        json={
            "provider_type": "cloud",
            "base_url": "https://example.invalid/v1",
            "api_key": "sk-secret",
            "chat_model": "chat",
            "embedding_provider_type": "cloud",
            "embedding_base_url": "https://example.invalid/v1",
            "embedding_api_key": "sk-secret",
            "embedding_model": "embed",
            "timeout_seconds": 30,
            "cloud_privacy_confirmed": False,
        },
    )
    source_id = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "Alice likes green tea.",
        },
    ).json()["source_id"]

    response = client.post(
        f"/api/knowledge/sources/{source_id}/compile",
        json={"persona_id": persona_id, "use_llm": True},
    )
    assert response.status_code == 409
```

- [ ] **Step 2: Verify**

Run:

```powershell
python -m pytest tests/security -v
```

Expected: pass.

### Task 19: Performance Tests For Large Sources

**Files:**
- Create: `tests/performance/test_large_source_pipeline.py`
- Modify: `tests/performance/test_graph_performance.py`

- [ ] **Step 1: Add large source performance tests**

Create `tests/performance/test_large_source_pipeline.py`:

```python
import pytest

from tests.helpers import create_test_client


@pytest.mark.performance
def test_large_manual_source_chunks_without_auto_claim_explosion() -> None:
    client, connection = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    paragraphs = [f"Alice textbook paragraph {index} discusses vector search." for index in range(1200)]

    response = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "\n\n".join(paragraphs),
        },
    )

    assert response.status_code == 200
    source_id = response.json()["source_id"]
    chunk_count = connection.execute("select count(*) from wiki_source_chunk where source_id = ?", (source_id,)).fetchone()[0]
    claim_count = connection.execute("select count(*) from wiki_claim where persona_id = ?", (persona_id,)).fetchone()[0]
    assert chunk_count > 10
    assert claim_count == 0


@pytest.mark.performance
def test_chunk_list_is_paginated_for_large_source() -> None:
    client, _ = create_test_client()
    persona_id = client.post("/api/personas", json={"label": "alice", "display_name": "Alice"}).json()["persona_id"]
    source_id = client.post(
        "/api/knowledge/sources",
        json={
            "persona_id": persona_id,
            "source_kind": "manual",
            "visibility": "private",
            "content": "\n\n".join(f"Alice paragraph {index}." for index in range(500)),
        },
    ).json()["source_id"]

    response = client.get(f"/api/knowledge/sources/{source_id}/chunks?persona_id={persona_id}&page=1&page_size=25")

    assert response.status_code == 200
    payload = response.json()
    assert payload["page_size"] == 25
    assert len(payload["chunks"]) <= 25
```

- [ ] **Step 2: Verify**

Run:

```powershell
python -m pytest tests/performance/test_large_source_pipeline.py -v -m performance
```

Expected: pass with each test under 5 seconds on the local development machine. If a slower machine exceeds this budget, record the measured time in the test failure investigation and optimize chunk pagination before relaxing the budget.

### Task 20: End-To-End Knowledge Source Pipeline

**Files:**
- Modify: `frontend/e2e/personaforge-v2.spec.ts`

- [ ] **Step 1: Extend E2E mocked backend**

Extend existing E2E route mocks to support:

- `POST /api/knowledge/sources/upload`
- `GET /api/knowledge/jobs/{job_id}`
- `GET /api/knowledge/sources/{source_id}/chunks`
- `POST /api/knowledge/sources/{source_id}/compile`
- `POST /api/knowledge/claims/bulk-update`
- graph entity/relation edit calls

- [ ] **Step 2: Add E2E scenario**

Add a Playwright test:

```text
1. Create Alice and Bob personas.
2. Open knowledge page as Alice.
3. Upload a PDF-like fixture through the UI.
4. Wait until the job shows parsed/indexed status.
5. Open source chunks, search "green tea", select one chunk, compile selected chunk.
6. Open candidate knowledge, select all current page, click one-click confirm.
7. Open chat as Alice with personal scope and ask about green tea.
8. Expand citations and verify "资料来源" and then "已确认知识" labels appear in the expected states.
9. Switch to Bob personal scope and verify Alice private source does not appear.
10. Mark Alice source shared and verify Bob personal_shared can cite shared material.
11. Open graph, edit entity name, refresh graph, and verify edited name persists.
```

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run e2e
```

Expected: pass without real cloud credentials.

### Task 21: Final Release Verification

**Files:**
- Modify: `scripts/verify.ps1`
- Create: `docs/release/llm-wiki-source-pipeline-checklist.md`

- [ ] **Step 1: Update verification script**

Replace `scripts/verify.ps1` with a script that preserves its existing `$ErrorActionPreference = "Stop"` and runs:

```powershell
python -m pytest -v
python -m pytest tests/security -v
python -m pytest tests/performance -v -m performance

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

- [ ] **Step 2: Add release checklist**

Create `docs/release/llm-wiki-source-pipeline-checklist.md`:

```markdown
# LLM-Wiki Source Pipeline Release Checklist

- [ ] Manual, MD, TXT, PDF, DOCX, XLSX, PPTX, HTML, JSON, and CSV upload paths tested.
- [ ] Scan-like PDF reports "needs OCR" without crashing.
- [ ] Large source creates chunks and does not auto-create a huge claim queue.
- [ ] Chunk browser search and pagination work.
- [ ] Chat can cite source material separately from confirmed knowledge.
- [ ] Pending claims do not enter confirmed knowledge retrieval.
- [ ] Bulk review works for selected rows and current filtered result set.
- [ ] Private source chunks do not cross personas.
- [ ] Shared source chunks only appear in `personal_shared` scope.
- [ ] Graph browsing and light editing work.
- [ ] Logs and errors do not leak API keys, full prompts, full source text, or local paths.
- [ ] Final verification script passes.
```

- [ ] **Step 3: Run final gate**

Run:

```powershell
.\scripts\verify.ps1
```

Expected: all backend, security, performance, frontend, build, and E2E checks pass.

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

- [ ] Knowledge page has `资料源`, `资料片段`, `候选知识`, `知识图谱`, and `编译任务`.
- [ ] Upload accepts manual, MD, TXT, PDF, DOCX, XLSX, PPTX, HTML, JSON, and CSV.
- [ ] Scan-like PDF returns a visible OCR-needed message.
- [ ] Large PDF/textbook-style source becomes searchable chunks without automatic claim explosion.
- [ ] Chat citations clearly separate `资料来源`, `已确认知识`, and `语言风格样例`.
- [ ] Candidate knowledge supports row selection, page select-all, filtered-result select-all, one-click confirm, reject, and conflict marking.
- [ ] Confirmed claims appear in graph and confirmed knowledge retrieval.
- [ ] Pending/rejected claims do not appear as confirmed facts.
- [ ] Private source chunks never appear in another persona's source list, chunk list, graph, retrieval, chat payload, or logs.
- [ ] Shared source chunks are available to other personas only in `personal_shared` chat scope.
- [ ] Graph light editing can rename an entity, merge duplicate entities, and update a relation type/status.
- [ ] Deleting a source with confirmed claims is blocked with a clear Chinese message.
- [ ] Cloud provider source compile or embedding behavior respects global privacy confirmation.

## Assumptions

- This plan extends the existing V2 knowledge compiler plan. It does not replace persona management, async chat import, style mimicry, settings, or deletion plans.
- The first implementation may process source upload jobs synchronously while still recording job rows. True background execution can be added later behind the same API.
- The first compiler may remain deterministic/rule-based. LLM-assisted extraction can be added behind the same compile API after privacy-confirmation checks are wired.
- OCR is out of scope. Scan-like PDFs should produce a safe "needs OCR" status instead of silently failing or producing empty chunks.
- Source chunks are allowed in chat as source material before review, but they are not confirmed persona facts.
- Confirmed claims require provenance. Source deletion is blocked while confirmed claims still depend on that source.
- No external LLM-wiki CLI or code is imported.
