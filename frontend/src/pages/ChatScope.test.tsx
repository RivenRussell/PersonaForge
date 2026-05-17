import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ChatAnswer, PersonaView } from "../api/client";
import { ChatPage } from "./ChatPage";

function persona(): PersonaView {
  return {
    id: "p1",
    label: "alice",
    display_name: "Alice",
    alias_count: 0,
    message_count: 0,
    source_count: 0,
    created_at: "now"
  };
}

function baseApi(answer: ChatAnswer) {
  return {
    listPersonas: vi.fn(async () => ({ personas: [persona()] })),
    getRetrievalStatus: vi.fn(async () => ({ needs_rebuild: false, embedding_model: "hashing" })),
    rebuildRetrievalIndex: vi.fn(async () => ({ indexed_count: 0, embedding_model: "hashing" })),
    createChatSession: vi.fn(async () => ({ session_id: "session-1", knowledge_scope: "personal_shared" as const })),
    sendChatMessage: vi.fn(async () => answer)
  };
}

describe("Chat scope controls", () => {
  it("creates persona-bound sessions and sends the selected knowledge scope", async () => {
    const api = baseApi({
      answer: "ok",
      citations: [
        {
          source_table: "style_example",
          source_id: "style-1",
          quote: "Style sample",
          scope: "style"
        },
        {
          source_table: "wiki_claim",
          source_id: "claim-1",
          quote: "Shared fact",
          scope: "shared"
        }
      ],
      model_metadata: {
        provider_type: "mock",
        model: "fake",
        retrieval_mode: "vector",
        embedding_model: "BAAI/bge-m3",
        style_examples_used: 1,
        knowledge_items_used: 1,
        needs_rebuild: false
      }
    });

    const { container } = render(<ChatPage api={api} />);

    expect(await screen.findByText("Alice")).toBeInTheDocument();
    await userEvent.selectOptions(container.querySelector(".composer-control-scope select") as HTMLSelectElement, "personal_shared");
    await userEvent.type(container.querySelector("textarea") as HTMLTextAreaElement, "hello");
    await userEvent.click(container.querySelector(".composer-send") as HTMLButtonElement);

    expect(api.createChatSession).toHaveBeenCalledWith("p1", "默认会话", "personal_shared");
    expect(api.sendChatMessage).toHaveBeenCalledWith(
      "session-1",
      "hello",
      "personal_shared",
      "privacy",
      6,
      6
    );
    expect(await screen.findByText("BAAI/bge-m3 已参与")).toBeInTheDocument();

    await userEvent.click(container.querySelector(".chat-source-toggle") as HTMLButtonElement);
    expect(container.querySelector(".sources")).toHaveTextContent("Shared fact");
    expect(container.querySelector(".sources")).toHaveTextContent("Style sample");
  });

  it("keeps chat controls inside the composer toolbar", async () => {
    const api = baseApi({
      answer: "ok",
      citations: [],
      model_metadata: { provider_type: "mock", model: "fake" }
    });

    const { container } = render(<ChatPage api={api} />);

    expect(await screen.findByText("Alice")).toBeInTheDocument();
    expect(container.querySelector(".chat-panel > .chat-header")).toBeInTheDocument();
    expect(container.querySelector(".chat-panel > .chat-messages-area")).toBeInTheDocument();
    expect(container.querySelector(".chat-panel > .composer-container")).toBeInTheDocument();
    expect(container.querySelector(".chat-header .boundary-alert")).not.toBeInTheDocument();
    expect(container.querySelector(".chat-simulation-chip")).toHaveTextContent("AI 模拟");
    expect(container.querySelector(".chat-header .chat-header-controls")).not.toBeInTheDocument();
    expect(container.querySelector(".composer .composer-toolbar")).toBeInTheDocument();
    expect(container.querySelector(".composer .composer-control-persona")).toBeInTheDocument();
    expect(container.querySelector(".composer .composer-control-scope")).toBeInTheDocument();
    expect(await screen.findByText("hashing")).toBeInTheDocument();
    expect(container.querySelector(".composer .composer-context-settings")).toBeInTheDocument();
    expect(container.querySelector(".conversation")).not.toBeInTheDocument();
  });

  it("groups style citations separately from knowledge citations", async () => {
    const api = baseApi({
      answer: "ok",
      citations: [
        {
          source_table: "style_example",
          source_id: "style-1",
          quote: "Style sample",
          scope: "style"
        },
        {
          source_table: "wiki_claim",
          source_id: "claim-1",
          quote: "Personal fact",
          scope: "personal"
        }
      ],
      model_metadata: {
        provider_type: "mock",
        model: "fake",
        retrieval_mode: "vector",
        embedding_model: "BAAI/bge-m3",
        style_examples_used: 1,
        knowledge_items_used: 1,
        needs_rebuild: false
      }
    });

    const { container } = render(<ChatPage api={api} />);

    await screen.findByText("Alice");
    await userEvent.type(container.querySelector("textarea") as HTMLTextAreaElement, "hello");
    await userEvent.click(container.querySelector(".composer-send") as HTMLButtonElement);
    await userEvent.click(container.querySelector(".chat-source-toggle") as HTMLButtonElement);

    expect(container.querySelector(".sources")).toHaveTextContent("Style sample");
    expect(container.querySelector(".sources")).toHaveTextContent("Personal fact");
    expect(container.querySelectorAll(".sources .citation-list").length).toBe(3);
  });
});
