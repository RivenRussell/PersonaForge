import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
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
        status: "completed" as const
      })
    };
    render(<ImportPage api={api} />);

    await userEvent.click(screen.getByLabelText(/json/i));
    await userEvent.paste(
      JSON.stringify({
        conversation_id: "chat-1",
        messages: [
          { message_id: "1", sender_id: "alice", sender_name: "Alice", content: "hello", message_type: "text" }
        ]
      })
    );
    await userEvent.click(screen.getByRole("button", { name: /preview/i }));

    expect(await screen.findByRole("cell", { name: "Alice" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /commit/i }));
    expect(screen.getByText(/select a target/i)).toBeInTheDocument();
  });

  it("previews uploaded JSON files before commit", async () => {
    const previewImport = vi.fn(async () => ({
      total_messages: 1,
      sender_stats: {
        alice: { sender_id: "alice", display_name: "Alice", aliases: [], message_count: 1 }
      },
      message_type_stats: { text: 1 }
    }));
    const api = {
      previewImport,
      commitImport: async () => ({
        persona_id: "p1",
        import_job_id: "j1",
        inserted_messages: 1,
        skipped_duplicates: 0,
        status: "completed" as const
      })
    };
    render(<ImportPage api={api} />);

    const file = new File(
      [
        JSON.stringify({
          conversation_id: "chat-1",
          messages: [
            { message_id: "1", sender_id: "alice", sender_name: "Alice", content: "hello", message_type: "text" }
          ]
        })
      ],
      "chat.json",
      { type: "application/json" }
    );
    await userEvent.upload(screen.getByLabelText(/import file/i), file);
    await userEvent.click(screen.getByRole("button", { name: /preview/i }));

    expect(previewImport).toHaveBeenCalledWith(
      expect.objectContaining({
        conversation_id: "chat-1"
      })
    );
    expect(await screen.findByRole("cell", { name: "Alice" })).toBeInTheDocument();
  });

  it("shows preview API errors instead of failing silently", async () => {
    const api = {
      previewImport: async () => {
        throw new ApiError(400, "Unsupported JSON shape.");
      },
      commitImport: async () => ({
        persona_id: "p1",
        import_job_id: "j1",
        inserted_messages: 1,
        skipped_duplicates: 0,
        status: "completed" as const
      })
    };
    render(<ImportPage api={api} />);

    await userEvent.click(screen.getByLabelText(/json/i));
    await userEvent.paste("{}");
    await userEvent.click(screen.getByRole("button", { name: /preview/i }));

    expect(await screen.findByText(/unsupported json shape/i)).toBeInTheDocument();
  });

  it("reports duplicate skips when committing an already imported file", async () => {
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
        inserted_messages: 0,
        skipped_duplicates: 1,
        status: "completed" as const
      })
    };
    render(<ImportPage api={api} />);

    await userEvent.click(screen.getByLabelText(/json/i));
    await userEvent.paste(
      JSON.stringify({
        messages: [
          { message_id: "1", sender_id: "alice", sender_name: "Alice", content: "hello", message_type: "text" }
        ]
      })
    );
    await userEvent.click(screen.getByRole("button", { name: /preview/i }));
    await userEvent.click(await screen.findByRole("radio", { name: /select alice/i }));
    await userEvent.click(screen.getByRole("button", { name: /commit/i }));

    expect(await screen.findByText(/imported 0 new messages; skipped 1 duplicate/i)).toBeInTheDocument();
  });
});
