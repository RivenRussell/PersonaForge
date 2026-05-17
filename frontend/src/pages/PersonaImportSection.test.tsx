import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ImportCommitResult, ImportJobView } from "../api/client";
import { parseChatImportPayloadText, PersonaImportSection } from "./PersonaImportSection";

describe("PersonaImportSection", () => {
  it("parses UTF-8 BOM JSON text", () => {
    expect(parseChatImportPayloadText("\ufeff{\"conversation_id\":\"c1\",\"messages\":[]}")).toEqual({
      conversation_id: "c1",
      messages: []
    });
  });

  it("parses newline-delimited chat JSON as message arrays", () => {
    expect(
      parseChatImportPayloadText(
        [
          JSON.stringify({
            message_id: "1",
            sender_id: "russell_sender",
            sender_name: "Russell",
            content: "hello",
            message_type: "text"
          }),
          JSON.stringify({
            message_id: "2",
            sender_id: "russell_sender",
            sender_name: "Russell",
            content: "world",
            message_type: "text"
          })
        ].join("\n")
      )
    ).toEqual([
      {
        message_id: "1",
        sender_id: "russell_sender",
        sender_name: "Russell",
        content: "hello",
        message_type: "text"
      },
      {
        message_id: "2",
        sender_id: "russell_sender",
        sender_name: "Russell",
        content: "world",
        message_type: "text"
      }
    ]);
  });

  it("keeps the import panel compact before preview", () => {
    const api = {
      createImportJob: vi.fn(),
      getImportJob: vi.fn(),
      commitImportJob: vi.fn()
    };

    render(<PersonaImportSection api={api} selectedPersonaId="p1" selectedPersonaName="Russell" />);

    expect(screen.getByText("当前人物")).toBeInTheDocument();
    expect(screen.getByText("Russell")).toBeInTheDocument();
    expect(screen.getByLabelText("聊天记录文件")).toBeInTheDocument();
    expect(screen.getByText("调试 JSON")).toBeInTheDocument();
    expect(screen.queryByText("第一步：解析聊天记录")).not.toBeInTheDocument();
    expect(screen.queryByText("第三步：提交到人物画像")).not.toBeInTheDocument();
    expect(screen.queryByText("请先完成解析，系统会在这里显示可提交的发送者。")).not.toBeInTheDocument();
  });

  it("previews the default debug JSON instead of submitting an empty placeholder", async () => {
    const api = {
      createImportJob: vi.fn(async () => ({ job_id: "job-1" })),
      getImportJob: vi.fn(async () => ({
        job_id: "job-1",
        source: "paste-json",
        status: "preview_ready",
        message_count: 0,
        progress_current: 0,
        progress_total: 0,
        preview: {
          total_messages: 0,
          sender_stats: {},
          message_type_stats: {}
        }
      } satisfies ImportJobView)),
      commitImportJob: vi.fn()
    };

    render(<PersonaImportSection api={api} selectedPersonaId="p1" selectedPersonaName="Russell" />);

    await userEvent.click(screen.getByText("调试 JSON"));
    await userEvent.click(screen.getByRole("button", { name: "预览调试 JSON" }));

    await waitFor(() => expect(api.createImportJob).toHaveBeenCalled());
    expect(api.createImportJob).toHaveBeenCalledWith("paste-json", {
      conversation_id: "c1",
      messages: []
    });
    expect(screen.queryByText("调试 JSON 不是有效 JSON。")).not.toBeInTheDocument();
  });

  it("shows a clear empty debug JSON error", async () => {
    const api = {
      createImportJob: vi.fn(),
      getImportJob: vi.fn(),
      commitImportJob: vi.fn()
    };

    render(<PersonaImportSection api={api} selectedPersonaId="p1" selectedPersonaName="Russell" />);

    await userEvent.click(screen.getByText("调试 JSON"));
    await userEvent.clear(screen.getByLabelText("调试 JSON 内容"));
    await userEvent.click(screen.getByRole("button", { name: "预览调试 JSON" }));

    expect(await screen.findByText("调试 JSON 为空，请先填写 JSON 内容。")).toBeInTheDocument();
    expect(api.createImportJob).not.toHaveBeenCalled();
  });

  it("uploads a chat file, shows progress, shows sender preview, and commits to selected persona", async () => {
    const api = {
      createImportJob: vi.fn(async () => ({ job_id: "job-1" })),
      getImportJob: vi.fn(async () => ({
        job_id: "job-1",
        source: "russell-chat.json",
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
      } satisfies ImportJobView)),
      commitImportJob: vi.fn(async () => ({
        persona_id: "p1",
        import_job_id: "job-1",
        inserted_messages: 1,
        skipped_duplicates: 0,
        status: "completed"
      } satisfies ImportCommitResult))
    };
    const file = new File(
      [JSON.stringify({ conversation_id: "c1", messages: [] })],
      "russell-chat.json",
      { type: "application/json" }
    );

    render(<PersonaImportSection api={api} selectedPersonaId="p1" selectedPersonaName="Russell" />);

    expect(screen.getByRole("button", { name: "提交并绑定到当前人物" })).toBeDisabled();

    await userEvent.upload(screen.getByLabelText("聊天记录文件"), file);
    await waitFor(() => expect(api.createImportJob).toHaveBeenCalled());

    expect(await screen.findByText("预览完成")).toBeInTheDocument();
    expect(screen.getByText("1 / 1")).toBeInTheDocument();
    expect(screen.getByText("目标发送者")).toBeInTheDocument();
    expect(screen.queryByText("第二步：选择目标发送者")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("radio", { name: "Russell" }));
    await userEvent.type(screen.getByLabelText("授权说明"), "已经获得授权");
    await userEvent.click(screen.getByRole("button", { name: "提交并绑定到当前人物" }));

    expect(api.commitImportJob).toHaveBeenCalledWith("job-1", {
      persona_id: "p1",
      target_sender_id: "russell_sender",
      authorization_note: "已经获得授权"
    });
    expect(await screen.findByText("已导入 1 条，跳过 0 条")).toBeInTheDocument();
  });

  it("shows a precise parse error when the chat file is not valid JSON", async () => {
    const api = {
      createImportJob: vi.fn(),
      getImportJob: vi.fn(),
      commitImportJob: vi.fn()
    };
    const file = new File(["{not valid json"], "broken.json", { type: "application/json" });

    render(<PersonaImportSection api={api} selectedPersonaId="p1" selectedPersonaName="Russell" />);

    await userEvent.upload(screen.getByLabelText("聊天记录文件"), file);

    expect(await screen.findByText(/不是有效 JSON/)).toBeInTheDocument();
    expect(api.createImportJob).not.toHaveBeenCalled();
  });

  it("shows a compact persona selection hint before chat records can be submitted", () => {
    const api = {
      createImportJob: vi.fn(),
      getImportJob: vi.fn(),
      commitImportJob: vi.fn()
    };

    render(<PersonaImportSection api={api} selectedPersonaId={null} />);

    expect(screen.getByText("未选择人物")).toBeInTheDocument();
    expect(screen.getByText("请先在左侧选择画像")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "提交并绑定到当前人物" })).toBeDisabled();
  });
});
