import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PersonaView, StyleProfile } from "../api/client";
import { PersonaPage } from "./PersonaPage";

const PERSONA_MANAGEMENT = "\u4eba\u7269\u753b\u50cf\u7ba1\u7406";
const CHAT_IMPORT = "\u804a\u5929\u8bb0\u5f55\u5bfc\u5165";
const LANGUAGE_TRAITS = "\u8bed\u8a00\u7279\u5f81";
const COMMON_EXPRESSIONS = "\u5e38\u7528\u8868\u8fbe";
const EMPTY_TRAITS = "\u6682\u65e0\u8bed\u8a00\u7279\u5f81";
const EMPTY_HINT = "\u5bfc\u5165\u804a\u5929\u8bb0\u5f55\u5e76\u91cd\u5efa\u98ce\u683c\u753b\u50cf\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a\u8bed\u8a00\u4e60\u60ef\u3001\u6807\u70b9\u548c\u6837\u4f8b\u3002";
const ADD_PERSONA = "\u6dfb\u52a0\u753b\u50cf";
const LABEL = "\u4eba\u7269\u6807\u7b7e";
const DISPLAY_NAME = "\u663e\u793a\u540d\u79f0";
const CONFIRM_ADD = "\u786e\u8ba4\u6dfb\u52a0";
const RENAME = "\u91cd\u547d\u540d\u753b\u50cf";
const RENAME_LABEL = "\u65b0\u7684\u753b\u50cf\u540d\u79f0";
const SAVE_RENAME = "\u4fdd\u5b58\u91cd\u547d\u540d";
const DELETE = "\u5220\u9664\u753b\u50cf";
const CONFIRM_DELETE_TITLE = "\u786e\u8ba4\u5220\u9664\u753b\u50cf";
const CONFIRM_DELETE = "\u786e\u8ba4\u5220\u9664";
const DELETE_COPY = "\u5220\u9664\u540e\u4f1a\u79fb\u9664\u8be5\u4eba\u7269\u7684\u522b\u540d\u3001\u804a\u5929\u8bb0\u5f55\u3001\u77e5\u8bc6\u6765\u6e90\u548c\u76f8\u5173\u5bf9\u8bdd\u6570\u636e\u3002";

const basePersonas: PersonaView[] = [
  {
    id: "p1",
    label: "russell",
    display_name: "Russell",
    alias_count: 2,
    message_count: 8,
    source_count: 3,
    created_at: "2026-05-14T00:00:00Z",
    updated_at: "2026-05-14T00:00:00Z"
  },
  {
    id: "p2",
    label: "alex",
    display_name: "Alex",
    alias_count: 0,
    message_count: 1,
    source_count: 0,
    created_at: "2026-05-14T00:00:00Z",
    updated_at: "2026-05-14T00:00:00Z"
  }
];

const baseStyleProfile: StyleProfile = {
  status: "ready",
  message_count: 8,
  average_length: 6.5,
  short_reply_ratio: 0.75,
  punctuation: { "\u3002": 3, "~": 2 },
  common_endings: ["\u3002", "~"],
  common_expressions: ["\u55ef", "\u884c\u5427"],
  top_repeated_phrases: ["\u54c8\u54c8"],
  refusal_examples: ["\u4e0d\u592a\u884c"],
  examples: [
    { id: "style-1", message_id: "m1", content: "\u55ef\uff0c\u6765\u4e86\u3002" },
    { id: "style-2", message_id: "m2", content: "\u884c\u5427~" }
  ]
};

function makeApi(personas = basePersonas, styleProfile: StyleProfile | null = baseStyleProfile) {
  return {
    listPersonas: vi.fn(async () => ({ personas })),
    createPersona: vi.fn(async () => ({ persona_id: "p3" })),
    updatePersona: vi.fn(async () => undefined),
    deletePersonaById: vi.fn(async () => ({
      deleted: true,
      counts: {
        persona_alias: 2,
        message: 8,
        wiki_source: 3
      }
    })),
    listPersonaAliases: vi.fn(async () => ({ aliases: [] })),
    getStyleProfile: vi.fn(async () => styleProfile)
  };
}

describe("PersonaPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("places chat import below persona management and shows language traits on the right", async () => {
    render(<PersonaPage api={makeApi()} />);

    const page = await screen.findByTestId("persona-page-container");
    expect(page).toHaveClass("persona-page-container");

    const leftColumn = screen.getByTestId("persona-left-column");
    expect(within(leftColumn).getByTestId("persona-list-panel")).toBeInTheDocument();
    expect(within(leftColumn).getByTestId("persona-import-panel")).toBeInTheDocument();
    expect(within(leftColumn).getByRole("heading", { name: PERSONA_MANAGEMENT })).toBeInTheDocument();
    expect(within(leftColumn).getByRole("heading", { name: CHAT_IMPORT })).toBeInTheDocument();

    const languagePanel = screen.getByTestId("persona-language-panel");
    expect(within(languagePanel).getByRole("heading", { name: LANGUAGE_TRAITS })).toBeInTheDocument();
    expect(await within(languagePanel).findByText(COMMON_EXPRESSIONS)).toBeInTheDocument();
    expect(within(languagePanel).getByText("\u55ef")).toBeInTheDocument();
    expect(within(languagePanel).getByText("\u884c\u5427")).toBeInTheDocument();
    expect(within(languagePanel).getByText("\u55ef\uff0c\u6765\u4e86\u3002")).toBeInTheDocument();
  });

  it("loads language traits for the selected persona", async () => {
    const api = makeApi();
    render(<PersonaPage api={api} />);

    await screen.findByTestId("persona-list-item-p1");
    await waitFor(() => expect(api.getStyleProfile).toHaveBeenCalledWith("p1"));

    await userEvent.click(screen.getByTestId("persona-list-item-p2"));
    await waitFor(() => expect(api.getStyleProfile).toHaveBeenCalledWith("p2"));
  });

  it("shows a Chinese empty state when the selected persona has no language traits", async () => {
    render(<PersonaPage api={makeApi(basePersonas, null)} />);

    const languagePanel = await screen.findByTestId("persona-language-panel");
    expect(await within(languagePanel).findByText(EMPTY_TRAITS)).toBeInTheDocument();
    expect(within(languagePanel).getByText(EMPTY_HINT)).toBeInTheDocument();
  });

  it("shows the language traits empty state when loading the style profile fails", async () => {
    const api = makeApi();
    api.getStyleProfile.mockRejectedValueOnce(new Error("not found"));

    render(<PersonaPage api={api} />);

    const languagePanel = await screen.findByTestId("persona-language-panel");
    expect(await within(languagePanel).findByText(EMPTY_TRAITS)).toBeInTheDocument();
  });

  it("refreshes language traits after a chat import is committed", async () => {
    const refreshedProfile: StyleProfile = {
      ...baseStyleProfile,
      common_expressions: ["刷新后"],
      examples: [{ id: "style-fresh", message_id: "m3", content: "刚导入的回复。" }]
    };
    const api = makeApi(basePersonas, null);
    api.getStyleProfile.mockResolvedValueOnce(null).mockResolvedValueOnce(refreshedProfile);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/api/import-jobs") && init?.method === "POST") {
          return jsonResponse({ job_id: "job-1" });
        }
        if (url.endsWith("/api/import-jobs/job-1/commit") && init?.method === "POST") {
          return jsonResponse({
            persona_id: "p1",
            import_job_id: "job-1",
            inserted_messages: 1,
            skipped_duplicates: 0,
            status: "completed"
          });
        }
        if (url.endsWith("/api/import-jobs/job-1")) {
          return jsonResponse({
            job_id: "job-1",
            source: "paste-json",
            status: "preview_ready",
            message_count: 1,
            progress_current: 1,
            progress_total: 1,
            preview: {
              total_messages: 1,
              sender_stats: {
                russell_sender: {
                  sender_id: "russell_sender",
                  display_name: "Russell",
                  aliases: [],
                  message_count: 1
                }
              },
              message_type_stats: { text: 1 }
            }
          });
        }
        return jsonResponse({}, 404);
      })
    );

    render(<PersonaPage api={api} />);

    const languagePanel = await screen.findByTestId("persona-language-panel");
    expect(await within(languagePanel).findByText(EMPTY_TRAITS)).toBeInTheDocument();

    await userEvent.click(screen.getByText("调试 JSON"));
    await userEvent.click(screen.getByRole("button", { name: "预览调试 JSON" }));
    await userEvent.click(await screen.findByRole("radio", { name: "Russell" }));
    await userEvent.type(screen.getByLabelText("授权说明"), "已经获得授权");
    await userEvent.click(screen.getByRole("button", { name: "提交并绑定到当前人物" }));

    expect(await within(languagePanel).findByText("刷新后")).toBeInTheDocument();
    expect(within(languagePanel).getByText("刚导入的回复。")).toBeInTheDocument();
    await waitFor(() => expect(api.getStyleProfile).toHaveBeenCalledTimes(2));
  });

  it("creates a persona from the add persona dialog", async () => {
    const api = makeApi([]);
    render(<PersonaPage api={api} />);

    await userEvent.click(await screen.findByRole("button", { name: ADD_PERSONA }));
    const dialog = screen.getByRole("dialog", { name: ADD_PERSONA });

    await userEvent.type(within(dialog).getByLabelText(LABEL), "russell");
    await userEvent.type(within(dialog).getByLabelText(DISPLAY_NAME), "Russell");
    await userEvent.click(within(dialog).getByRole("button", { name: CONFIRM_ADD }));

    await waitFor(() => {
      expect(api.createPersona).toHaveBeenCalledWith({
        label: "russell",
        display_name: "Russell"
      });
    });
  });

  it("renames a persona inline from the list row", async () => {
    const api = makeApi();
    render(<PersonaPage api={api} />);

    const russellRow = await screen.findByTestId("persona-list-item-p1");
    await userEvent.click(within(russellRow).getByRole("button", { name: RENAME }));

    const renameInput = within(russellRow).getByLabelText(RENAME_LABEL);
    await userEvent.clear(renameInput);
    await userEvent.type(renameInput, "Russell Prime");
    await userEvent.click(within(russellRow).getByRole("button", { name: SAVE_RENAME }));

    await waitFor(() => {
      expect(api.updatePersona).toHaveBeenCalledWith("p1", { display_name: "Russell Prime" });
    });
  });

  it("deletes a persona from the inline list action after confirmation", async () => {
    const api = makeApi();
    render(<PersonaPage api={api} />);

    const russellRow = await screen.findByTestId("persona-list-item-p1");
    await userEvent.click(within(russellRow).getByRole("button", { name: DELETE }));

    const dialog = screen.getByRole("dialog", { name: CONFIRM_DELETE_TITLE });
    expect(dialog).toHaveTextContent("Russell");
    expect(dialog).toHaveTextContent(DELETE_COPY);

    await userEvent.click(within(dialog).getByRole("button", { name: `${CONFIRM_DELETE} Russell` }));

    await waitFor(() => {
      expect(api.deletePersonaById).toHaveBeenCalledWith("p1");
    });
  });
});

function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" }
    })
  );
}
