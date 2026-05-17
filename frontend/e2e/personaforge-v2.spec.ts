import { expect, test, type Page, type Route } from "@playwright/test";

type Persona = {
  id: string;
  label: string;
  display_name: string;
  alias_count: number;
  message_count: number;
  source_count: number;
  created_at: string;
};

type Source = {
  id: string;
  persona_id: string;
  source_kind: string;
  visibility: "private" | "shared";
  content: string;
  created_at: string;
  claim_count: number;
};

type Claim = {
  id: string;
  persona_id: string;
  source_id: string;
  claim_type: string;
  status: "pending" | "confirmed" | "rejected" | "conflict";
  text: string;
  evidence_quote: string;
};

test.describe("PersonaForge V2 flow", () => {
  test("keeps personas and knowledge isolated through the main workflow", async ({ page }) => {
    const state = await mockApi(page);
    await page.goto("/");

    await page.getByRole("tab", { name: "人物画像管理" }).click();
    await createPersona(page, "alice", "Alice");
    await expect(page.getByTestId("persona-list-item-persona-alice")).toContainText("alice");

    await createPersona(page, "bob", "Bob");
    await expect(page.getByTestId("persona-list-item-persona-bob")).toContainText("bob");

    await page.getByRole("tab", { name: "知识库管理" }).click();
    await page.getByLabel("当前人物").selectOption({ label: "Alice" });
    await page.getByLabel("知识内容").fill("Alice only likes tea.");
    await page.getByRole("button", { name: "添加来源" }).click();
    await expect(page.getByText("Alice only likes tea.", { exact: true })).toBeVisible();

    await page.getByLabel("当前人物").selectOption({ label: "Bob" });
    await expect(page.getByText("Alice only likes tea.")).toHaveCount(0);
    await page.getByRole("tab", { name: "来源库" }).click();
    await page.getByRole("radio", { name: "共享" }).check();
    await page.getByLabel("知识内容").fill("Bob shared fact.");
    await page.getByRole("button", { name: "添加来源" }).click();
    await expect(page.getByText("Bob shared fact.", { exact: true })).toBeVisible();

    await page.getByRole("tab", { name: "聊天" }).click();
    await page.getByLabel("当前人物").selectOption({ label: "Alice" });
    await page.getByLabel("知识范围").selectOption("personal");
    await page.getByLabel("输入消息").fill("What does Bob know?");
    await page.getByRole("button", { name: "发送" }).click();
    await expect(page.getByText("Bob shared fact.")).toHaveCount(0);

    await page.getByLabel("知识范围").selectOption("personal_shared");
    await page.getByLabel("输入消息").fill("Use shared knowledge.");
    await page.getByRole("button", { name: "发送" }).click();
    await expect(page.getByText("Bob shared fact.")).toBeVisible();

    await page.getByRole("tab", { name: "知识库管理" }).click();
    await page.getByRole("tab", { name: "知识图谱" }).click();
    await expect(page.getByLabel("知识图谱")).toBeVisible();

    await page.getByRole("tab", { name: "人物画像管理" }).click();
    const aliceRow = page.getByTestId("persona-list-item-persona-alice");
    await aliceRow.getByRole("button", { name: "删除画像" }).click();
    await page.getByRole("dialog", { name: "确认删除画像" }).getByRole("button", { name: "确认删除 Alice" }).click();
    await expect(page.getByTestId("persona-list-item-persona-bob")).toContainText("bob");
    expect(state.personas.map((persona) => persona.label)).toEqual(["bob"]);
  });
});

async function createPersona(page: Page, label: string, displayName: string) {
  await page.getByRole("button", { name: "添加画像" }).click();
  const dialog = page.getByRole("dialog", { name: "添加画像" });
  await dialog.getByLabel("人物标签").fill(label);
  await dialog.getByLabel("显示名称").fill(displayName);
  await dialog.getByRole("button", { name: "确认添加" }).click();
}

async function mockApi(page: Page) {
  const state = {
    personas: [] as Persona[],
    sources: [] as Source[],
    claims: [] as Claim[],
    sessionCount: 0
  };

  await page.route((url) => url.pathname.startsWith("/api/"), async (route) => handleApi(route, state));
  return state;
}

async function handleApi(route: Route, state: Awaited<ReturnType<typeof mockApi>>) {
  const request = route.request();
  const url = new URL(request.url());
  const method = request.method();
  const path = url.pathname;

  if (method === "GET" && path === "/api/personas") {
    await json(route, { personas: state.personas });
    return;
  }
  if (method === "POST" && path === "/api/personas") {
    const body = request.postDataJSON() as { label: string; display_name: string };
    const id = `persona-${body.label}`;
    state.personas.push({
      id,
      label: body.label,
      display_name: body.display_name,
      alias_count: 0,
      message_count: 0,
      source_count: 0,
      created_at: "now"
    });
    await json(route, { persona_id: id });
    return;
  }
  const personaAliasMatch = path.match(/^\/api\/personas\/([^/]+)\/aliases$/);
  if (method === "GET" && personaAliasMatch) {
    await json(route, { aliases: [] });
    return;
  }
  const personaDeleteMatch = path.match(/^\/api\/personas\/([^/]+)$/);
  if (method === "DELETE" && personaDeleteMatch) {
    const personaId = personaDeleteMatch[1];
    state.personas = state.personas.filter((persona) => persona.id !== personaId);
    state.sources = state.sources.filter((source) => source.persona_id !== personaId);
    state.claims = state.claims.filter((claim) => claim.persona_id !== personaId);
    await json(route, { deleted: true, counts: { persona: 1 } });
    return;
  }

  if (method === "GET" && path === "/api/knowledge/sources") {
    const personaId = url.searchParams.get("persona_id");
    await json(route, {
      sources: state.sources
        .filter((source) => source.persona_id === personaId)
        .map(({ content: _content, ...source }) => source)
    });
    return;
  }
  if (method === "POST" && path === "/api/knowledge/sources") {
    const body = request.postDataJSON() as {
      persona_id: string;
      source_kind: string;
      visibility: "private" | "shared";
      content: string;
    };
    const sourceId = `source-${state.sources.length + 1}`;
    state.sources.push({
      id: sourceId,
      persona_id: body.persona_id,
      source_kind: body.source_kind,
      visibility: body.visibility,
      content: body.content,
      created_at: "now",
      claim_count: 0
    });
    await json(route, { source_id: sourceId });
    return;
  }
  if (method === "POST" && path === "/api/knowledge/compile") {
    const body = request.postDataJSON() as { persona_id: string; source_id: string };
    const source = state.sources.find((candidate) => candidate.id === body.source_id);
    if (source && !state.claims.some((claim) => claim.source_id === source.id)) {
      source.claim_count = 1;
      state.claims.push({
        id: `claim-${source.id}`,
        persona_id: body.persona_id,
        source_id: source.id,
        claim_type: "fact",
        status: "pending",
        text: source.content,
        evidence_quote: source.content
      });
    }
    await json(route, { created_claim_count: source ? 1 : 0, skipped_duplicate_count: 0 });
    return;
  }
  if (method === "GET" && path === "/api/knowledge/claims") {
    const personaId = url.searchParams.get("persona_id");
    await json(route, { claims: state.claims.filter((claim) => claim.persona_id === personaId) });
    return;
  }
  if (method === "GET" && path === "/api/knowledge/graph") {
    const personaId = url.searchParams.get("persona_id");
    const nodes = state.claims
      .filter((claim) => claim.persona_id === personaId)
      .map((claim) => ({
        data: {
          id: `entity-${claim.id}`,
          label: claim.text,
          type: "topic",
          status: claim.status,
          persona_id: claim.persona_id,
          source_id: claim.source_id,
          claim_id: claim.id
        }
      }));
    await json(route, { nodes, edges: [], truncated: false, counts: { nodes: nodes.length, edges: 0 } });
    return;
  }

  if (method === "GET" && path === "/api/retrieval/status") {
    await json(route, { needs_rebuild: false, embedding_model: "mock" });
    return;
  }
  if (method === "POST" && path === "/api/chat/sessions") {
    state.sessionCount += 1;
    const body = request.postDataJSON() as { knowledge_scope: "personal" | "personal_shared" };
    await json(route, { session_id: `session-${state.sessionCount}`, knowledge_scope: body.knowledge_scope });
    return;
  }
  if (method === "POST" && /^\/api\/chat\/sessions\/[^/]+\/messages$/.test(path)) {
    const body = request.postDataJSON() as { knowledge_scope: "personal" | "personal_shared" };
    const answer = body.knowledge_scope === "personal_shared" ? "Bob shared fact." : "没有可用共享知识。";
    await json(route, {
      answer,
      citations: body.knowledge_scope === "personal_shared" ? [{ source_table: "wiki_claim", source_id: "shared", quote: "Bob shared fact.", scope: "shared" }] : [],
      model_metadata: { provider_type: "mock", model: "mock" }
    });
    return;
  }

  await json(route, {}, 404);
}

async function json(route: Route, body: unknown, status = 200) {
  await route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body)
  });
}
