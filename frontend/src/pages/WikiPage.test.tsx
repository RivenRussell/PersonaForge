import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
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
            entry_type: "preference" as const,
            status: "confirmed" as const,
            title: "Tea",
            content: "Alice likes tea.",
            sources: [{ source_table: "wiki_source", source_id: "ws1", quote: "Alice likes tea." }]
          }
        ]
      }),
      listWikiSources: async () => ({ sources: [] }),
      deleteWikiSource: async () => undefined,
      updateWikiEntryStatus: async () => undefined,
      deleteWikiEntry: async () => undefined
    };
    render(<WikiPage api={api} />);

    await userEvent.type(screen.getByLabelText(/manual source/i), "Alice likes tea.");
    await userEvent.click(screen.getByRole("button", { name: /add source/i }));
    await userEvent.click(screen.getByRole("button", { name: /rebuild wiki/i }));

    expect(await screen.findByRole("region", { name: /confirmed wiki entries/i })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /pending wiki entries/i })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /conflict wiki entries/i })).toBeInTheDocument();
  });

  it("lists sources and manages wiki entries", async () => {
    const deleteWikiSource = vi.fn(async () => undefined);
    const updateWikiEntryStatus = vi.fn(async () => undefined);
    const deleteWikiEntry = vi.fn(async () => undefined);
    const api = {
      uploadWikiSource: async () => ({ source_id: "ws1" }),
      rebuildWiki: async () => ({
        confirmed_count: 0,
        pending_count: 1,
        conflict_count: 0,
        skipped_duplicate_count: 0,
        source_count: 1
      }),
      listWikiEntries: async () => ({
        entries: [
          {
            id: "we1",
            entry_type: "preference" as const,
            status: "pending" as const,
            title: "Tea",
            content: "Alice maybe likes tea.",
            sources: [{ source_table: "wiki_source", source_id: "ws1", quote: "Alice maybe likes tea." }]
          }
        ]
      }),
      listWikiSources: async () => ({
        sources: [
          {
            id: "ws1",
            source_type: "manual",
            filename: "profile.txt",
            created_at: "2026-05-14T00:00:00Z",
            entry_count: 1
          }
        ]
      }),
      deleteWikiSource,
      updateWikiEntryStatus,
      deleteWikiEntry
    };
    render(<WikiPage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /rebuild wiki/i }));
    await userEvent.click(await screen.findByRole("button", { name: /confirm Tea/i }));
    await userEvent.click(screen.getByRole("button", { name: /delete entry Tea/i }));
    await userEvent.click(screen.getByRole("button", { name: /delete source profile.txt/i }));

    const sources = screen.getByRole("region", { name: /wiki sources/i });
    expect(within(sources).getByText(/profile.txt/i)).toBeInTheDocument();
    expect(within(sources).getByText(/manual/i)).toBeInTheDocument();
    expect(within(sources).getByText(/1 entry/i)).toBeInTheDocument();
    expect(updateWikiEntryStatus).toHaveBeenCalledWith("we1", "confirmed");
    expect(deleteWikiEntry).toHaveBeenCalledWith("we1");
    expect(deleteWikiSource).toHaveBeenCalledWith("ws1");
  });
});
