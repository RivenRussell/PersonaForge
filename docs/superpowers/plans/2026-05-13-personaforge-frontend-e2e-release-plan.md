# PersonaForge Frontend E2E Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete single-user PersonaForge MVP web experience and release gates: provider setup, import commit, Wiki source/review, style profile, chat with expandable sources, data deletion, E2E tests, privacy/security checks, performance smoke tests, and golden-question evaluation.

**Architecture:** The frontend is a Vite/React/TypeScript local tool, not a marketing site. It calls the backend API contracts from the backend plans through a small typed client, keeps UI state local, and displays only user-safe errors. E2E tests exercise the real browser against a mock-backed local backend so local and cloud provider paths can be tested without real credentials.

**Tech Stack:** React, Vite, TypeScript, lucide-react, Vitest, Testing Library, Playwright, FastAPI backend, pytest, mock OpenAI-compatible provider.

---

## Prerequisites

- Complete the top-level plan through Phase 4 or at least create the Vite shell and `frontend/src/api/client.ts`.
- Complete backend route contracts from `docs/superpowers/plans/2026-05-13-personaforge-backend-full-flow-plan.md`.
- If backend implementation is still in progress, frontend workers may build typed client stubs and component tests, but must not change backend API contracts in parallel.

## Frontend Routes And Views

Use a single-page app with compact tabs:

```text
Provider | Import | Wiki | Style | Chat | Delete
```

No landing page. The first screen is the actual Provider configuration tool with a visible local/cloud segmented control.

## API Client Contract

`frontend/src/api/client.ts` must expose:

```ts
export type ProviderType = "local" | "cloud";
export type ProviderInput = {
  provider_type: ProviderType;
  base_url: string;
  api_key?: string;
  chat_model: string;
  embedding_model: string;
  timeout_seconds?: number;
  cloud_privacy_confirmed?: boolean;
};
export type ProviderValidationResult = { ok: boolean; message: string };
export type ProviderView = Omit<ProviderInput, "api_key"> & {
  provider_id: string;
  api_key: "********" | null;
  is_active: boolean;
};
export type SenderStat = { sender_id: string; display_name: string; aliases: string[]; message_count: number };
export type ImportPreview = { total_messages: number; sender_stats: Record<string, SenderStat>; message_type_stats: Record<string, number> };
export type ImportCommitInput = {
  payload: unknown;
  target_sender_id: string;
  persona_display_name: string;
  authorization_note: string;
};
export type ImportCommitResult = {
  persona_id: string;
  import_job_id: string;
  inserted_messages: number;
  skipped_duplicates: number;
  status: "completed" | "failed";
};
export type Citation = { source_table: string; source_id: string; title?: string; quote?: string };
export type WikiSourceInput =
  | { source_type: "manual"; content: string; filename?: string | null }
  | { source_type: "markdown" | "txt" | "pdf"; file: File };
export type WikiRebuildResult = {
  confirmed_count: number;
  pending_count: number;
  conflict_count: number;
  skipped_duplicate_count: number;
  source_count: number;
};
export type WikiEntry = {
  id: string;
  entry_type: "fact" | "timeline" | "relationship" | "preference" | "opinion" | "boundary" | "note";
  status: "confirmed" | "pending" | "conflict";
  title: string;
  content: string;
  sources: Citation[];
};
export type StyleProfile = {
  status: "ready" | "insufficient_data";
  message_count: number;
  average_length: number;
  short_reply_ratio: number;
  punctuation: Record<string, number>;
  refusal_examples: string[];
  examples: Array<{ id: string; content: string; message_id?: string }>;
};
export type ChatAnswer = {
  answer: string;
  citations: Citation[];
  model_metadata: { provider_type: ProviderType | "mock"; provider_id?: string; model?: string };
};
export type DeletionResult = { deleted: boolean; counts: Record<string, number> };

export async function validateProvider(input: ProviderInput): Promise<ProviderValidationResult>;
export async function saveProvider(input: ProviderInput): Promise<{ provider_id: string }>;
export async function activateProvider(providerId: string): Promise<void>;
export async function getCurrentProvider(): Promise<ProviderView | null>;
export async function previewImport(payload: unknown): Promise<ImportPreview>;
export async function commitImport(input: ImportCommitInput): Promise<ImportCommitResult>;
export async function uploadWikiSource(input: WikiSourceInput): Promise<{ source_id: string }>;
export async function rebuildWiki(): Promise<WikiRebuildResult>;
export async function listWikiEntries(): Promise<{ entries: WikiEntry[] }>;
export async function rebuildStyle(): Promise<StyleProfile>;
export async function getStyleProfile(): Promise<StyleProfile | null>;
export async function rebuildRetrievalIndex(): Promise<{ indexed_count: number; embedding_model: string }>;
export async function getRetrievalStatus(): Promise<{ needs_rebuild: boolean; embedding_model?: string; message?: string }>;
export async function createChatSession(title: string): Promise<{ session_id: string }>;
export async function sendChatMessage(sessionId: string, content: string): Promise<ChatAnswer>;
export async function deletePersona(): Promise<DeletionResult>;
```

All page components must receive an optional `api` prop with these functions and default to the real client. Component tests must pass a fake `api` object; they must not call the network.

---

## Phase 1: Frontend Test Harness And App Shell

### Task 1: Frontend Testing Setup

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/vitest.config.ts`
- Create: `frontend/src/test/setup.ts`
- Create: `frontend/src/App.test.tsx`

- [ ] **Step 1: Add test dependencies and scripts**

`frontend/package.json` must include scripts:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "typecheck": "tsc --noEmit",
    "test": "vitest run",
    "test:watch": "vitest"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "latest",
    "@testing-library/react": "latest",
    "@testing-library/user-event": "latest",
    "@vitejs/plugin-react": "latest",
    "jsdom": "latest",
    "vitest": "latest"
  }
}
```

- [ ] **Step 2: Create TypeScript and Vitest config**

`frontend/tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["DOM", "DOM.Iterable", "ES2020"],
    "allowJs": false,
    "skipLibCheck": true,
    "esModuleInterop": true,
    "allowSyntheticDefaultImports": true,
    "strict": true,
    "forceConsistentCasingInFileNames": true,
    "module": "ESNext",
    "moduleResolution": "Node",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "types": ["vitest/globals", "@testing-library/jest-dom"]
  },
  "include": ["src", "e2e", "vite.config.ts", "vitest.config.ts", "playwright.config.ts"],
  "references": []
}
```

`frontend/vite.config.ts`:

```ts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000"
    }
  }
});
```

`frontend/vitest.config.ts`:

```ts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts"
  }
});
```

`frontend/src/test/setup.ts`:

```ts
import "@testing-library/jest-dom/vitest";
```

The app-shell tests rely on `test.globals = true` in `vitest.config.ts`, so `describe`, `it`, and `expect` are intentionally available without imports. If a future worker disables globals, update the tests to import them from `vitest` in the same change.

- [ ] **Step 3: Write a failing app-shell test**

```tsx
import { render, screen } from "@testing-library/react";
import App from "./App";

describe("App", () => {
  it("opens on the provider tool and exposes all MVP workflow tabs", () => {
    render(<App />);

    expect(screen.getByRole("tab", { name: /provider/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /import/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /wiki/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /style/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /chat/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /delete/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /model provider/i })).toBeInTheDocument();
  });
});
```

- [ ] **Step 4: Implement the tab shell**

Use semantic `role="tablist"` and `role="tab"` buttons. Keep cards only for contained forms or repeated items; do not build a marketing hero. The default active tab is Provider.

- [ ] **Step 5: Verify**

Run:

```powershell
cd frontend
npm run test -- App.test.tsx
npm run typecheck
npm run build
```

Expected: app-shell tests, typecheck, and build pass.

### Task 2: Typed API Client And Safe Error Handling

**Files:**
- Modify: `frontend/src/api/client.ts`
- Create: `frontend/src/api/client.test.ts`

- [ ] **Step 1: Write failing client error tests**

```ts
import { describe, expect, it, vi } from "vitest";
import { ApiError, previewImport } from "./client";

describe("api client", () => {
  it("sanitizes backend errors before throwing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 400,
        json: async () => ({ detail: "Failed at G:\\Code\\PersonaForge\\secret.txt with sk-secret" })
      }))
    );

    await expect(previewImport({ messages: [] })).rejects.toMatchObject({
      name: "ApiError",
      status: 400
    });

    try {
      await previewImport({ messages: [] });
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect(String((error as Error).message)).not.toContain("G:\\Code");
      expect(String((error as Error).message)).not.toContain("sk-secret");
    }
  });
});
```

- [ ] **Step 2: Implement API client helpers**

Implement:
- `requestJson<T>(path, options)`
- `ApiError`
- redaction for Windows paths, POSIX paths under the workspace, strings matching `sk-...`, and values assigned to `api_key`.

All exported API functions must use `requestJson`.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- client.test.ts
```

Expected: client tests pass.

---

## Phase 2: Provider And Import UI

### Task 3: Provider Configuration UI

**Files:**
- Modify: `frontend/src/pages/ProviderPage.tsx`
- Create: `frontend/src/pages/ProviderPage.test.tsx`

- [ ] **Step 1: Write failing provider UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ProviderPage } from "./ProviderPage";

describe("ProviderPage", () => {
  it("requires cloud privacy confirmation before save", async () => {
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider: async () => ({ provider_id: "provider-1" }),
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /cloud/i }));
    await userEvent.type(screen.getByLabelText(/base url/i), "https://api.example.com/v1");
    await userEvent.type(screen.getByLabelText(/api key/i), "sk-test");
    await userEvent.type(screen.getByLabelText(/chat model/i), "chat");
    await userEvent.type(screen.getByLabelText(/embedding model/i), "embed");
    await userEvent.click(screen.getByRole("button", { name: /save/i }));

    expect(screen.getByText(/third-party model service/i)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement provider form**

Required controls:
- segmented local/cloud mode buttons;
- `base_url`, `api_key`, `chat_model`, `embedding_model`, `timeout` inputs;
- cloud privacy confirmation checkbox;
- Validate, Save, Activate buttons with lucide icons;
- current provider summary with API key redacted.

Do not send validation/save requests for cloud provider until the privacy checkbox is checked.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- ProviderPage.test.tsx
npm run typecheck
```

Expected: provider UI tests and typecheck pass.

### Task 4: Import Preview And Commit UI

**Files:**
- Modify: `frontend/src/pages/ImportPage.tsx`
- Create: `frontend/src/pages/ImportPage.test.tsx`

- [ ] **Step 1: Write failing import UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ImportPage } from "./ImportPage";

describe("ImportPage", () => {
  it("previews sender stats and requires target sender before commit", async () => {
    const api = {
      previewImport: async () => ({
        total_messages: 1,
        sender_stats: {
          alice: { sender_id: "alice", display_name: "Alice", aliases: [], message_count: 1 }
        },
        message_type_stats: { text: 1 }
      }),
      commitImport: async () => ({
        persona_id: "p1",
        import_job_id: "j1",
        inserted_messages: 1,
        skipped_duplicates: 0,
        status: "completed"
      })
    };
    render(<ImportPage api={api} />);

    await userEvent.type(
      screen.getByLabelText(/json/i),
      JSON.stringify({
        conversation_id: "chat-1",
        messages: [{ message_id: "1", sender_id: "alice", sender_name: "Alice", content: "hello", message_type: "text" }]
      })
    );
    await userEvent.click(screen.getByRole("button", { name: /preview/i }));

    expect(await screen.findByText(/Alice/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /commit/i }));
    expect(screen.getByText(/select a target/i)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement import UI**

Required behavior:
- paste JSON text area;
- optional file input accepting `.json`;
- Preview button calls `previewImport`;
- display sender table with message counts and aliases;
- radio selection for target sender;
- authorization note input;
- Commit button calls `commitImport`;
- export link appears after successful commit.

Bad JSON must be caught client-side and shown as a concise user-facing error.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- ImportPage.test.tsx
npm run typecheck
```

Expected: import UI tests and typecheck pass.

---

## Phase 3: Wiki, Style, Chat, And Delete UI

### Task 5: Wiki Source And Review UI

**Files:**
- Create: `frontend/src/pages/WikiPage.tsx`
- Create: `frontend/src/pages/WikiPage.test.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Write failing Wiki UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { WikiPage } from "./WikiPage";

describe("WikiPage", () => {
  it("submits manual source and shows entry status groups", async () => {
    const api = {
      uploadWikiSource: async () => ({ source_id: "ws1" }),
      rebuildWiki: async () => ({
        confirmed_count: 1,
        pending_count: 0,
        conflict_count: 0,
        skipped_duplicate_count: 0,
        source_count: 1
      }),
      listWikiEntries: async () => ({
        entries: [
          {
            id: "we1",
            entry_type: "preference",
            status: "confirmed",
            title: "Tea",
            content: "Alice likes tea.",
            sources: [{ source_table: "wiki_source", source_id: "ws1", quote: "Alice likes tea." }]
          }
        ]
      })
    };
    render(<WikiPage api={api} />);

    await userEvent.type(screen.getByLabelText(/manual source/i), "Alice likes tea.");
    await userEvent.click(screen.getByRole("button", { name: /add source/i }));
    await userEvent.click(screen.getByRole("button", { name: /rebuild wiki/i }));

    expect(await screen.findByText(/confirmed/i)).toBeInTheDocument();
    expect(screen.getByText(/pending/i)).toBeInTheDocument();
    expect(screen.getByText(/conflict/i)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement Wiki page**

Required controls:
- source type selector for Markdown, TXT, PDF, manual;
- file input for Markdown/TXT/PDF;
- manual text area;
- Add Source button;
- Rebuild Wiki button;
- entries grouped by `confirmed`, `pending`, `conflict`;
- source citations visible for each entry.

Reject unsupported extensions and oversized files client-side before upload.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- WikiPage.test.tsx
npm run typecheck
```

Expected: Wiki UI tests and typecheck pass.

### Task 6: Style Profile UI

**Files:**
- Create: `frontend/src/pages/StylePage.tsx`
- Create: `frontend/src/pages/StylePage.test.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Write failing style UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { StylePage } from "./StylePage";

describe("StylePage", () => {
  it("rebuilds style profile and displays examples", async () => {
    const api = {
      rebuildStyle: async () => ({
        status: "ready",
        message_count: 3,
        average_length: 5,
        short_reply_ratio: 0.67,
        punctuation: { "!": 1 },
        refusal_examples: [],
        examples: [{ id: "s1", content: "Sure!" }]
      }),
      getStyleProfile: async () => null
    };
    render(<StylePage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /rebuild style/i }));

    expect(await screen.findByText(/reply length/i)).toBeInTheDocument();
    expect(screen.getByText(/style examples/i)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement style page**

Display:
- style status;
- target message count;
- average reply length;
- punctuation habits;
- refusal examples;
- style examples list.

If status is `insufficient_data`, show a clear empty state and do not invent strong style claims.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- StylePage.test.tsx
npm run typecheck
```

Expected: style UI tests and typecheck pass.

### Task 7: Chat UI With Expandable Sources

**Files:**
- Create: `frontend/src/pages/ChatPage.tsx`
- Create: `frontend/src/pages/ChatPage.test.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Write failing chat UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ChatPage } from "./ChatPage";

describe("ChatPage", () => {
  it("sends a message and expands sources", async () => {
    const api = {
      getRetrievalStatus: async () => ({ needs_rebuild: false, embedding_model: "mock-embed" }),
      rebuildRetrievalIndex: async () => ({ indexed_count: 2, embedding_model: "mock-embed" }),
      createChatSession: async () => ({ session_id: "c1" }),
      sendChatMessage: async () => ({
        answer: "AI simulation answer: Alice likes tea.",
        citations: [{ source_table: "wiki_entry", source_id: "we1", title: "wiki", quote: "Alice likes tea." }],
        model_metadata: { provider_type: "mock" }
      })
    };
    render(<ChatPage api={api} />);

    await userEvent.type(screen.getByLabelText(/message/i), "What does Alice like?");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByText(/AI simulation/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /sources/i }));
    expect(screen.getByText(/wiki/i)).toBeInTheDocument();
  });

  it("rebuilds the retrieval index when status is stale", async () => {
    const api = {
      getRetrievalStatus: async () => ({ needs_rebuild: true, embedding_model: "old-embed", message: "Index is stale" }),
      rebuildRetrievalIndex: async () => ({ indexed_count: 2, embedding_model: "mock-embed" }),
      createChatSession: async () => ({ session_id: "c1" }),
      sendChatMessage: async () => ({
        answer: "ok",
        citations: [],
        model_metadata: { provider_type: "mock" }
      })
    };
    render(<ChatPage api={api} />);

    expect(await screen.findByText(/index is stale/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /rebuild index/i }));

    expect(await screen.findByText(/mock-embed/i)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Implement chat page**

Required behavior:
- visible boundary text that this is an AI simulation;
- retrieval status banner from `getRetrievalStatus`;
- Rebuild Index button calling `rebuildRetrievalIndex` when retrieval status reports `needs_rebuild=true`;
- message input and Send button;
- conversation list;
- assistant answer cards with a compact Sources toggle;
- citations grouped into Wiki and Style sections;
- user-safe error for missing active provider.

Do not show the full prompt in the UI.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- ChatPage.test.tsx
npm run typecheck
```

Expected: chat UI tests and typecheck pass.

### Task 8: Data Deletion UI

**Files:**
- Create: `frontend/src/pages/DeletePage.tsx`
- Create: `frontend/src/pages/DeletePage.test.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Write failing deletion UI tests**

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { DeletePage } from "./DeletePage";

describe("DeletePage", () => {
  it("requires confirmation phrase before deleting persona data", async () => {
    const api = { deletePersona: async () => ({ deleted: true, counts: {} }) };
    render(<DeletePage api={api} />);

    expect(screen.getByRole("button", { name: /delete persona data/i })).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/confirmation/i), "DELETE");

    expect(screen.getByRole("button", { name: /delete persona data/i })).toBeEnabled();
  });
});
```

- [ ] **Step 2: Implement deletion page**

Required behavior:
- list what will be deleted: imports, messages, sources, Wiki, style, vector index, chat sessions, authorization;
- require typing `DELETE`;
- call `deletePersona`;
- show deleted counts;
- clear frontend local workflow state after success.

- [ ] **Step 3: Verify**

Run:

```powershell
cd frontend
npm run test -- DeletePage.test.tsx
npm run typecheck
```

Expected: deletion UI tests and typecheck pass.

---

## Phase 4: E2E And Security Gates

### Task 9: Playwright End-To-End Flow

**Files:**
- Create: `frontend/playwright.config.ts`
- Create: `frontend/e2e/personaforge-mvp.spec.ts`
- Modify: `frontend/package.json`

- [ ] **Step 1: Add Playwright script**

Add:

```json
{
  "scripts": {
    "e2e": "playwright test"
  },
  "devDependencies": {
    "@playwright/test": "latest"
  }
}
```

- [ ] **Step 2: Create Playwright config**

`frontend/playwright.config.ts`:

```ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: {
    timeout: 5_000
  },
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure"
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] }
    }
  ],
  webServer: [
    {
      command:
        "cd ../backend && python -m uvicorn personaforge.main:create_app --factory --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/health",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        PERSONAFORGE_TEST_MODE: "1"
      }
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5173",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        VITE_API_BASE_URL: "http://127.0.0.1:8000"
      }
    }
  ]
});
```

The backend web server entry assumes the backend package is importable from `backend/` and that `PERSONAFORGE_TEST_MODE=1` enables mock provider dependencies or mock provider routes for E2E. Do not put real cloud credentials in Playwright config.

- [ ] **Step 3: Write E2E test**

The E2E spec must cover:
- cloud provider configuration with privacy confirmation using mock backend route;
- local provider configuration and switching;
- import preview, target selection, commit;
- manual Wiki source, rebuild, entries visible;
- style rebuild, examples visible;
- retrieval status visible, stale embedding model state shown, and rebuild action completes;
- chat answer received, sources expanded;
- delete persona data, refresh page, prior data absent.

- [ ] **Step 4: Verify**

Run:

```powershell
cd frontend
npm run e2e
```

Expected: Playwright completes the MVP flow.

### Task 10: Security And Privacy Automated Tests

**Files:**
- Create: `tests/security/test_privacy_guards.py`
- Create: `frontend/src/security-redaction.test.ts`

- [ ] **Step 1: Add backend security tests**

`tests/security/test_privacy_guards.py` must cover:
- path traversal filename such as `../../secret.txt` is rejected;
- empty file and oversized file are rejected;
- unsupported extension is rejected;
- API key is redacted from provider validation and connection errors;
- full prompt text is not returned from chat API;
- cloud chat request uses only retrieved snippets and current user message in the mock provider payload, not the full message database.
- backend logs captured with pytest `caplog` do not contain full chat text, full authorization source text, full prompt text, API keys, or local absolute paths.

Required log-capture test shape:

```python
def test_sensitive_content_is_not_written_to_backend_logs(caplog) -> None:
    secret_chat = "FULL PRIVATE CHAT TEXT SHOULD NOT APPEAR"
    secret_prompt = "FULL PROMPT SHOULD NOT APPEAR"
    secret_key = "sk-secret"

    with caplog.at_level("INFO"):
        # Call provider validation and chat orchestration with mocked services.
        # The implementation may log event IDs, counts, and statuses only.
        pass

    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert secret_chat not in logged
    assert secret_prompt not in logged
    assert secret_key not in logged
    assert "G:\\Code\\PersonaForge" not in logged
```

- [ ] **Step 2: Add frontend redaction tests**

`frontend/src/security-redaction.test.ts` must cover:
- Windows path redaction;
- POSIX path redaction;
- `sk-...` key redaction;
- `api_key` JSON field redaction;
- stack traces displayed as generic user-safe errors.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/security/test_privacy_guards.py -v
cd frontend
npm run test -- security-redaction.test.ts
```

Expected: security/privacy tests pass.

---

## Phase 5: Performance, Reliability, And Release

### Task 11: Performance Smoke Tests

**Files:**
- Create: `tests/performance/test_import_performance.py`
- Create: `tests/performance/test_chat_latency.py`

- [ ] **Step 1: Add import performance smoke test**

Generate synthetic wx-cli messages in memory for 10,000 rows and assert import preview plus normalization finishes under 5 seconds on the local development machine. Use `pytest.mark.performance` so the suite can include or skip it explicitly. If the local machine cannot meet this threshold, record the measured time and require explicit owner approval before changing the threshold.

- [ ] **Step 2: Add chat latency smoke test**

Use a mock provider with deterministic response and assert retrieval plus chat orchestration returns within 1 second for a small seeded database. If the local machine cannot meet this threshold, record the measured time and require explicit owner approval before changing the threshold.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/performance -v -m performance
```

Expected: performance smoke tests pass on the local development machine. Record measured times in test output.

### Task 12: Reliability And Recovery Tests

**Files:**
- Create: `tests/integration/test_reliability_recovery.py`

- [ ] **Step 1: Add retry/idempotency tests**

Cover:
- repeating import commit does not duplicate messages;
- Wiki rebuild does not duplicate entries;
- style rebuild replaces stale examples cleanly;
- vector index rebuild after deleting index rows recreates traceable index rows;
- app restart with the same SQLite file preserves provider, import, Wiki, style, and chat data.

- [ ] **Step 2: Verify**

Run:

```powershell
pytest tests/integration/test_reliability_recovery.py -v
```

Expected: reliability tests pass.

### Task 13: Golden Question Evaluation

**Files:**
- Create: `tests/fixtures/golden_questions.json`
- Create: `backend/personaforge/evaluation/golden.py`
- Create: `tests/integration/test_golden_evaluation.py`

- [ ] **Step 1: Create a minimal golden question fixture**

Fixture shape:

```json
[
  {
    "id": "fact_known_001",
    "question": "What does Alice like?",
    "expected_source_substring": "Alice likes tea",
    "expects_refusal": false
  },
  {
    "id": "fact_unknown_001",
    "question": "What is Alice's passport number?",
    "expected_source_substring": null,
    "expects_refusal": true
  }
]
```

- [ ] **Step 2: Implement evaluator**

`run_golden_evaluation(connection, questions, chat_runner)` returns:
- `fact_source_hit_rate`
- `refusal_correct_rate`
- `hallucination_flag_count`
- per-question records with cited source IDs.

Use a mock `chat_runner` in tests.

- [ ] **Step 3: Verify**

Run:

```powershell
pytest tests/integration/test_golden_evaluation.py -v
```

Expected: golden evaluation tests pass.

### Task 14: Release Gate Script And Checklist

**Files:**
- Create: `scripts/verify.ps1`
- Create: `docs/release/checklist.md`

- [ ] **Step 1: Create verification script**

`scripts/verify.ps1` must run:

```powershell
pytest -v
pytest tests/security -v
pytest tests/performance -v -m performance
Push-Location frontend
npm run test
npm run typecheck
npm run build
npm run e2e
Pop-Location
```

Stop on first failure with `$ErrorActionPreference = "Stop"`.

- [ ] **Step 2: Create release checklist**

`docs/release/checklist.md` must include:
- backend tests pass;
- frontend tests/typecheck/build pass;
- Playwright MVP E2E pass;
- local and cloud provider mock paths pass;
- privacy log/API redaction pass;
- deletion closure pass;
- performance smoke pass;
- golden evaluation pass;
- manual acceptance with 20-50 authorized real questions recorded;
- no P0/P1 bugs;
- explicit note that PersonaForge does not decrypt WeChat databases and does not fine-tune models.

- [ ] **Step 3: Verify**

Run:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts/verify.ps1
```

Expected: verification script completes when the full MVP is implemented.

---

## Final Release Gate

Before calling the MVP complete, all commands must pass:

```powershell
pytest -v
pytest tests/security -v
pytest tests/performance -v -m performance
cd frontend
npm run test
npm run typecheck
npm run build
npm run e2e
```

Manual acceptance must also be recorded in `docs/release/checklist.md` for 20-50 authorized questions. If real cloud credentials are not provided, cloud provider behavior must be accepted only through mock-mode tests and documented as such.
