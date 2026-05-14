import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ApiError } from "../api/client";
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
        model_metadata: { provider_type: "mock" as const }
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
        model_metadata: { provider_type: "mock" as const }
      })
    };
    render(<ChatPage api={api} />);

    expect(await screen.findByText(/index is stale/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /rebuild index/i }));

    expect(await screen.findByText(/mock-embed/i)).toBeInTheDocument();
  });

  it("keeps retrieval details collapsed until requested", async () => {
    const api = {
      getRetrievalStatus: async () => ({ needs_rebuild: false, embedding_model: "mock-embed" }),
      rebuildRetrievalIndex: async () => ({ indexed_count: 2, embedding_model: "mock-embed" }),
      createChatSession: async () => ({ session_id: "c1" }),
      sendChatMessage: async () => ({
        answer: "ok",
        citations: [],
        model_metadata: { provider_type: "mock" as const }
      })
    };
    render(<ChatPage api={api} />);

    expect(await screen.findByRole("button", { name: /view retrieval status/i })).toBeInTheDocument();
    expect(screen.queryByText("mock-embed")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /view retrieval status/i }));

    expect(await screen.findByText("mock-embed")).toBeInTheDocument();
  });

  it("shows safe chat API error messages", async () => {
    const api = {
      getRetrievalStatus: async () => ({ needs_rebuild: false, embedding_model: "mock-embed" }),
      rebuildRetrievalIndex: async () => ({ indexed_count: 2, embedding_model: "mock-embed" }),
      createChatSession: async () => ({ session_id: "c1" }),
      sendChatMessage: async () => {
        throw new ApiError(502, "Provider timed out.");
      }
    };
    render(<ChatPage api={api} />);

    await userEvent.type(screen.getByLabelText(/message/i), "hello");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByText(/provider timed out/i)).toBeInTheDocument();
  });

  it("lets the user send with enhanced context mode", async () => {
    const calls: Array<{
      sessionId: string;
      content: string;
      contextMode?: string;
      retrievalLimit?: number;
      historyLimit?: number;
    }> = [];
    const api = {
      getRetrievalStatus: async () => ({ needs_rebuild: false, embedding_model: "mock-embed" }),
      rebuildRetrievalIndex: async () => ({ indexed_count: 2, embedding_model: "mock-embed" }),
      createChatSession: async () => ({ session_id: "c1" }),
      sendChatMessage: async (
        sessionId: string,
        content: string,
        contextMode?: string,
        retrievalLimit?: number,
        historyLimit?: number
      ) => {
        calls.push({ sessionId, content, contextMode, retrievalLimit, historyLimit });
        return {
          answer: "ok",
          citations: [],
          model_metadata: { provider_type: "mock" as const }
        };
      }
    };
    render(<ChatPage api={api} />);

    expect(screen.queryByRole("radio", { name: /enhanced/i })).not.toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: /context settings/i }));
    await userEvent.click(await screen.findByRole("radio", { name: /enhanced/i }));
    await userEvent.type(screen.getByLabelText(/message/i), "hello");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(calls).toEqual([
      { sessionId: "c1", content: "hello", contextMode: "enhanced", retrievalLimit: 20, historyLimit: 12 }
    ]);
  });

  it("lets the user choose custom context counts", async () => {
    const calls: Array<{
      sessionId: string;
      content: string;
      contextMode?: string;
      retrievalLimit?: number;
      historyLimit?: number;
    }> = [];
    const api = {
      getRetrievalStatus: async () => ({ needs_rebuild: false, embedding_model: "mock-embed" }),
      rebuildRetrievalIndex: async () => ({ indexed_count: 2, embedding_model: "mock-embed" }),
      createChatSession: async () => ({ session_id: "c1" }),
      sendChatMessage: async (
        sessionId: string,
        content: string,
        contextMode?: string,
        retrievalLimit?: number,
        historyLimit?: number
      ) => {
        calls.push({ sessionId, content, contextMode, retrievalLimit, historyLimit });
        return {
          answer: "ok",
          citations: [],
          model_metadata: { provider_type: "mock" as const }
        };
      }
    };
    render(<ChatPage api={api} />);

    expect(screen.queryByLabelText(/retrieved snippets/i)).not.toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: /context settings/i }));
    await userEvent.clear(await screen.findByLabelText(/retrieved snippets/i));
    await userEvent.type(screen.getByLabelText(/retrieved snippets/i), "15");
    await userEvent.clear(screen.getByLabelText(/recent turns/i));
    await userEvent.type(screen.getByLabelText(/recent turns/i), "9");
    await userEvent.type(screen.getByLabelText(/message/i), "hello");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(calls).toEqual([
      { sessionId: "c1", content: "hello", contextMode: "privacy", retrievalLimit: 15, historyLimit: 9 }
    ]);
  });
});
