import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SettingsPage } from "./SettingsPage";

describe("SettingsPage", () => {
  it("shows Chinese provider settings and cloud privacy confirmation", async () => {
    const api = {
      validateProvider: vi.fn(async () => ({ ok: true, message: "ok" })),
      saveProvider: vi.fn(async () => ({ provider_id: "provider-1" })),
      activateProvider: vi.fn(async () => undefined),
      getCurrentProvider: vi.fn(async () => null)
    };

    render(<SettingsPage api={api} />);

    expect(screen.getByRole("heading", { name: "设置" })).toBeInTheDocument();
    expect(screen.getByText("模型服务")).toBeInTheDocument();
    expect(screen.getAllByText("本地服务").length).toBeGreaterThan(0);
    expect(screen.getAllByText("云端服务").length).toBeGreaterThan(0);
    expect(screen.getAllByText("接口地址").length).toBeGreaterThan(0);
    expect(screen.getAllByText("API 密钥").length).toBeGreaterThan(0);
    expect(screen.getByText("聊天模型")).toBeInTheDocument();
    expect(screen.getByText("嵌入模型")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /连接测试/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /保存配置/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /启用配置/ })).toBeInTheDocument();
    expect(screen.getByText("云端隐私确认")).toBeInTheDocument();
  });
});
