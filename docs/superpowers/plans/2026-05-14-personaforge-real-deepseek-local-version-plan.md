# PersonaForge Real DeepSeek Local Version Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the next local single-user PersonaForge version so it can import authorized chat records, preserve style, manage source-backed knowledge, retrieve relevant context, call DeepSeek V4 Flash in non-thinking mode, and run normal persona chat with citations.

**Architecture:** Keep the current FastAPI, SQLite, React, and Vite structure. Replace production mock chat with a real OpenAI-compatible chat provider, wire chat to retrieval and style context, and keep tests using injected fakes or mocked transports. DeepSeek is a cloud chat preset, not an automatic startup default.

**Tech Stack:** Python 3.12, FastAPI, SQLite, httpx, pydantic, React, Vite, TypeScript, Vitest, Playwright, pytest.

---

## Summary

- Keep the app local-first and single-user for this version. Server management UI, real multi-user accounts, user data isolation, and deployment hardening are out of scope for this plan.
- Add DeepSeek as the default cloud chat preset in the Provider page: `https://api.deepseek.com` and `deepseek-v4-flash`.
- Implement real OpenAI-compatible chat calls for production chat. Mock chat remains available only through test injection and explicit test utilities.
- For DeepSeek V4 Flash requests, send `thinking: {"type": "disabled"}` so the cloud call uses non-thinking mode.
- Do not write real API keys to source files, docs, tests, logs, screenshots, traces, or committed database files. Use placeholders and environment variables in all docs and manual test commands.

## Implementation Changes

### Provider And DeepSeek Defaults

- [ ] Update the Provider UI so the initial screen still defaults to local provider settings.
- [ ] When the user clicks `Chat Cloud`, prefill:
  - Chat Base URL: `https://api.deepseek.com`
  - Chat model: `deepseek-v4-flash`
  - Chat API key: leave blank
  - Cloud privacy confirmation: keep unchecked
- [ ] Keep embedding provider independent. Do not assume DeepSeek provides embeddings.
- [ ] Keep the current cloud privacy gate: if chat or embedding is cloud and confirmation is unchecked, block validate/save with a user-safe warning.
- [ ] Update Provider page tests to assert the DeepSeek cloud preset and unchanged privacy gate.

### Real Chat Provider

- [ ] Add an `OpenAICompatibleChatProvider` in the chat service layer.
- [ ] It must call `POST {base_url}/chat/completions` with:
  - `model`
  - `messages`
  - optional provider-specific fields
- [ ] It must parse `choices[0].message.content` as the assistant answer.
- [ ] It must return safe metadata only: provider type, model, and a small response identifier if present.
- [ ] It must map provider failures into safe user-facing errors:
  - 401: authentication failed
  - 429: rate limit reached
  - 5xx: provider unavailable
  - timeout: provider timed out
  - invalid JSON or missing content: provider returned invalid response
  - network error: provider network error
- [ ] It must never include the API key, full prompt, full provider response body, local paths, stack traces, or private chat text in raised messages.

### DeepSeek Non-Thinking Mode

- [ ] Add a small request-body helper that detects DeepSeek V4 Flash.
- [ ] If `chat_model == "deepseek-v4-flash"` or the base URL host is `api.deepseek.com`, include:

```json
{
  "thinking": {
    "type": "disabled"
  }
}
```

- [ ] Do not add `thinking` for non-DeepSeek OpenAI-compatible providers.
- [ ] Add unit tests that inspect the outgoing mocked request body for both DeepSeek and non-DeepSeek providers.

### Chat Orchestration

- [ ] Update the Chat API so production chat uses the active provider from SQLite instead of `ConfiguredMockChatProvider`.
- [ ] Keep dependency injection for tests so existing fake providers can capture payloads without real network calls.
- [ ] When sending a message:
  - Load the chat session and linked persona.
  - Load the active provider.
  - Retrieve relevant Wiki entries and StyleExamples for the current user message.
  - Include recent conversation history from the same session.
  - Build a system prompt that states this is an AI simulation and forbids unsupported confirmed facts.
  - Call the real chat provider.
  - Save both user and assistant messages.
  - Return answer, citations, and safe metadata.
- [ ] If no active provider exists, keep returning HTTP 409.
- [ ] If retrieval index is stale or missing, return a safe warning path or use a documented fallback. Prefer returning a clear user-facing error that asks the user to rebuild retrieval before chat.

### Style Persistence And Usage

- [ ] Keep StyleProfile local in SQLite.
- [ ] Expand the style prompt context to include:
  - common expressions
  - average/typical reply length
  - punctuation habits
  - refusal examples
  - retrieved StyleExamples
- [ ] Do not fine-tune, train, or send the full original chat history to the provider.
- [ ] Add tests proving only target-person messages are used for style building and style retrieval.

### Knowledge Base Management

- [ ] Add source list visibility to the Wiki UI:
  - source type
  - filename
  - created time
  - entry count
- [ ] Add source deletion for local Wiki sources.
- [ ] Add Wiki entry management:
  - confirmed, pending, conflict groups remain visible
  - citations remain expandable
  - allow deleting an entry or changing status between pending and confirmed
- [ ] Keep source traceability: confirmed facts must retain citations.
- [ ] Add API and UI tests for source deletion and entry status changes.

### Retrieval Integration

- [ ] Ensure `rebuild_vector_index` indexes confirmed Wiki entries and StyleExamples.
- [ ] Ensure Chat uses `retrieve_context` for the current user message.
- [ ] Citations returned to the UI must correspond to the retrieved Wiki/Style items used in the prompt.
- [ ] If the active embedding model changes, retrieval status must require rebuild before chat.
- [ ] Keep local hashing embeddings as the no-cost fallback.

### DeepSeek Connectivity Manual Test

Do not paste real API keys into source files or committed docs. Use a terminal environment variable only.

PowerShell `/models` smoke:

```powershell
$env:DEEPSEEK_API_KEY = "paste-your-current-deepseek-key-here"
$headers = @{ Authorization = "Bearer $env:DEEPSEEK_API_KEY" }
Invoke-RestMethod -Method Get -Uri "https://api.deepseek.com/models" -Headers $headers
Remove-Item Env:\DEEPSEEK_API_KEY
```

PowerShell chat completion smoke:

```powershell
$env:DEEPSEEK_API_KEY = "paste-your-current-deepseek-key-here"
$body = @{
  model = "deepseek-v4-flash"
  messages = @(@{ role = "user"; content = "ping" })
  thinking = @{ type = "disabled" }
} | ConvertTo-Json -Depth 6
Invoke-RestMethod -Method Post -Uri "https://api.deepseek.com/chat/completions" `
  -Headers @{ Authorization = "Bearer $env:DEEPSEEK_API_KEY"; "Content-Type" = "application/json" } `
  -Body $body
Remove-Item Env:\DEEPSEEK_API_KEY
```

Success criteria:

- `/models` returns a model list.
- Chat completion returns one assistant message.
- The key, full response, and private prompts are not copied into committed files, issue trackers, screenshots, or logs.

## Deep Test Plan

### Unit Tests

- [ ] wx-cli parser:
  - list payload
  - object payload with `messages`
  - sender aliases
  - bad JSON shape
  - missing required fields
  - text and non-text message types
- [ ] Message normalization:
  - timestamp normalization
  - duplicate message identity
  - `is_target`
  - unknown chat/message type fallback
- [ ] Provider config:
  - local provider validation
  - cloud provider validation
  - missing cloud API key
  - missing privacy confirmation
  - DeepSeek UI preset
  - API key redaction
- [ ] OpenAI-compatible chat provider:
  - DeepSeek request body includes non-thinking field
  - non-DeepSeek request body omits `thinking`
  - response parsing
  - 401, 429, 5xx
  - timeout
  - network error
  - invalid JSON
  - missing `choices[0].message.content`
- [ ] Style builder:
  - only target text messages are included
  - non-target messages are excluded
  - insufficient data status
  - examples are saved
  - punctuation and length metrics are stable
- [ ] Retrieval:
  - confirmed Wiki entries are indexed
  - StyleExamples are indexed
  - stale embedding model requires rebuild
  - top-k ranking is deterministic in local hashing mode
- [ ] Wiki:
  - manual, markdown, txt, and PDF source ingestion
  - bad filename
  - path traversal
  - oversized content
  - encrypted or invalid PDF
  - source citations preserved
  - entry status change
  - source deletion cleanup

### API Contract Tests

- [ ] `/api/providers` save/current/activate/test.
- [ ] `/api/imports/preview` and `/api/imports/commit`.
- [ ] `/api/wiki/sources`, `/api/wiki/rebuild`, `/api/wiki/entries`.
- [ ] New Wiki source delete endpoint.
- [ ] New Wiki entry status/delete endpoint.
- [ ] `/api/style/rebuild` and `/api/style/profile`.
- [ ] `/api/retrieval/rebuild` and `/api/retrieval/status`.
- [ ] `/api/chat/sessions` and `/api/chat/sessions/{id}/messages`.
- [ ] `/api/persona` deletion closure.

### Integration Tests

- [ ] Full local flow:
  - configure local/mock provider
  - import fixture
  - rebuild Wiki
  - rebuild Style
  - rebuild retrieval
  - chat with fake provider
  - verify returned sources
  - delete persona
- [ ] Full DeepSeek mock flow:
  - configure cloud DeepSeek provider
  - use mocked HTTP transport
  - verify non-thinking request body
  - verify answer and citations are stored
- [ ] Retrieval affects chat:
  - two unrelated Wiki entries exist
  - question retrieves only relevant entry
  - provider payload does not contain the unrelated entry
- [ ] Idempotent import:
  - first import inserts messages
  - second import skips duplicates
- [ ] Delete and rebuild:
  - delete persona
  - reimport same fixture
  - rebuild Wiki, Style, Retrieval, and Chat successfully

### Security And Privacy Tests

- [ ] API keys never appear in:
  - backend responses
  - frontend errors
  - backend logs
  - Playwright traces
  - screenshots
  - test snapshots
- [ ] Full prompts never appear in API responses or logs.
- [ ] Full raw chat history is not sent to cloud provider.
- [ ] Provider payload includes only:
  - current user message
  - limited recent history
  - top-k Wiki snippets
  - top-k StyleExamples
  - style summary
- [ ] Upload validation blocks:
  - path traversal
  - bad filenames
  - oversized files
  - bad JSON
  - invalid PDF
  - encrypted PDF
- [ ] Persona deletion removes all persona-linked rows from:
  - import jobs
  - messages
  - authorization
  - wiki sources
  - wiki entries
  - wiki entry sources
  - style profiles
  - style examples
  - vector index items
  - chat sessions
  - chat messages
- [ ] Frontend `sanitizeError` covers:
  - Windows paths
  - POSIX paths
  - `sk-` keys
  - `api_key` fields
  - stack traces

### Frontend Tests

- [ ] Provider page:
  - DeepSeek cloud defaults
  - privacy confirmation gate
  - save provider
  - activate provider
  - current provider redaction
- [ ] Import page:
  - paste JSON
  - upload JSON
  - preview sender stats
  - select target
  - commit with authorization note
  - JSONL export link
- [ ] Wiki page:
  - add source
  - list sources
  - rebuild entries
  - show citations
  - change entry status
  - delete source
- [ ] Style page:
  - rebuild ready profile
  - insufficient data
  - examples shown
- [ ] Chat page:
  - retrieval status
  - rebuild index
  - send message
  - show answer
  - expand sources
  - preserve recent turns
- [ ] Delete page:
  - disabled until `DELETE`
  - delete result counts
  - data gone after refresh

### E2E And Manual Acceptance

- [ ] Playwright mock E2E covers the complete local flow without real DeepSeek calls.
- [ ] Manual DeepSeek smoke:
  - configure DeepSeek in UI
  - paste API key manually
  - confirm privacy warning
  - activate provider
  - ask 3-5 authorized test questions
  - record pass/fail, latency, and whether citations appeared
  - do not record full prompts, private snippets, API key, or full provider response
- [ ] Real authorized chat acceptance:
  - use an authorized export
  - run 20-50 questions
  - evaluate factual correctness
  - evaluate language habit similarity
  - verify uncertain facts are not asserted
  - verify sources can be expanded
  - verify AI simulation boundary remains visible
- [ ] Performance smoke:
  - 10,000-message import preview and normalization under 5 seconds
  - retrieval plus prompt assembly under 1 second, excluding external API latency
- [ ] Final release gate:
  - `D:\Anaconda\envs\personaforge\python.exe -m pytest -v`
  - `D:\Anaconda\envs\personaforge\python.exe -m pytest tests/security -v`
  - `D:\Anaconda\envs\personaforge\python.exe -m pytest tests/performance -v -m performance`
  - `cd frontend; npm.cmd run test`
  - `cd frontend; npm.cmd run typecheck`
  - `cd frontend; npm.cmd run build`
  - `cd frontend; npm.cmd run e2e`
  - `PowerShell -ExecutionPolicy Bypass -File scripts\real-data-smoke.ps1 -Reset`

## Assumptions

- This version is for local single-user completion first. Server management UI and real multi-user support come later.
- API keys are entered manually in the frontend for this version, matching the current product direction. This is acceptable for local testing but must be revisited before shared server use.
- DeepSeek cloud chat uses `deepseek-v4-flash` with non-thinking request payload.
- This plan does not add fine-tuning, LoRA, distillation, WeChat database decryption, multi-user permissions, cloud sync, public deployment, or multimodal generation.
- Passing this plan's tests makes the app suitable for local full-flow acceptance and controlled single-admin server smoke testing. It is not sufficient for a public multi-user deployment without a later security and user isolation plan.
