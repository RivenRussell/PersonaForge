import { expect, test } from "@playwright/test";

const importPayload = {
  conversation_id: "chat-1",
  messages: [
    {
      message_id: "1",
      timestamp: "2026-05-13T10:00:00+08:00",
      sender_id: "alice",
      sender_name: "Alice",
      content: "Alice likes tea.",
      message_type: "text"
    },
    {
      message_id: "2",
      timestamp: "2026-05-13T10:01:00+08:00",
      sender_id: "alice",
      sender_name: "Alice",
      content: "Sure!",
      message_type: "text"
    },
    {
      message_id: "3",
      timestamp: "2026-05-13T10:02:00+08:00",
      sender_id: "bob",
      sender_name: "Bob",
      content: "What do you like?",
      message_type: "text"
    }
  ]
};

test("PersonaForge MVP local flow with mock provider", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("button", { name: "Chat Cloud" }).click();
  await page.getByLabel("Chat Base URL").fill("https://api.example.com/v1");
  await page.getByLabel("Chat API key").fill("sk-test");
  await page.getByLabel("Chat model").fill("mock-chat");
  await page.getByRole("button", { name: "Embedding Cloud" }).click();
  await page.getByLabel("Embedding Base URL").fill("https://api.example.com/v1");
  await page.getByLabel("Embedding API key").fill("sk-embed-test");
  await page.getByLabel("Embedding model").fill("mock-embed-cloud");
  await page.getByLabel(/cloud provider privacy/i).check();
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Provider saved.")).toBeVisible();

  await page.getByRole("button", { name: "Chat Local" }).click();
  await page.getByLabel("Chat Base URL").fill("http://127.0.0.1:11434/v1");
  await page.getByLabel("Chat model").fill("mock-chat");
  await page.getByRole("button", { name: "Embedding Local" }).click();
  await page.getByLabel("Embedding Base URL").fill("http://127.0.0.1:11434/v1");
  await page.getByLabel("Embedding model").fill("mock-embed");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Provider saved.")).toBeVisible();
  await page.getByRole("button", { name: "Activate" }).click();
  await expect(page.getByText("Provider activated.")).toBeVisible();

  await page.getByRole("tab", { name: "Import" }).click();
  await page.getByLabel("JSON").fill(JSON.stringify(importPayload));
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.getByRole("cell", { name: "Alice", exact: true })).toBeVisible();
  await page.getByLabel("Select Alice").check();
  await page.getByLabel("Authorization note").fill("Alice granted permission on 2026-05-13.");
  await page.getByRole("button", { name: "Commit" }).click();
  await expect(page.getByText(/Inserted messages:/)).toBeVisible();

  await page.getByRole("tab", { name: "Wiki" }).click();
  await page.getByLabel("Manual source").fill("Alice likes tea.");
  await page.getByRole("button", { name: "Add Source" }).click();
  await page.getByRole("button", { name: "Rebuild Wiki" }).click();
  await expect(page.getByRole("heading", { name: "Confirmed" })).toBeVisible();
  await expect(page.getByText("Alice likes tea.").first()).toBeVisible();

  await page.getByRole("tab", { name: "Style" }).click();
  await page.getByRole("button", { name: "Rebuild Style" }).click();
  await expect(page.getByText(/Style Profile|Insufficient Data/)).toBeVisible();

  await page.getByRole("tab", { name: "Chat" }).click();
  await expect(page.getByText(/mock-embed|Configure an active model provider/)).toBeVisible();
  await page.getByRole("button", { name: "Rebuild Index" }).click();
  await expect(page.getByText("mock-embed")).toBeVisible();
  await page.getByLabel("Message").fill("What does Alice like?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText(/AI simulation answer/)).toBeVisible();
  await page.getByRole("button", { name: "Sources" }).click();
  await expect(page.getByRole("heading", { name: "Wiki" })).toBeVisible();

  await page.getByRole("tab", { name: "Delete" }).click();
  await page.getByLabel("Confirmation").fill("DELETE");
  await page.getByRole("button", { name: "Delete Persona Data" }).click();
  await expect(page.getByRole("heading", { name: "Deleted Counts" })).toBeVisible();

  await page.reload();
  await page.getByRole("tab", { name: "Chat" }).click();
  await expect(page.getByText(/Import a persona|Configure an active model provider|Build the retrieval index/)).toBeVisible();
});
