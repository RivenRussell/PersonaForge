import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";

describe("Chinese UI shell", () => {
  it("shows only the V2 Chinese top-level navigation", () => {
    render(<App />);

    const navigation = screen.getByRole("tablist", { name: "PersonaForge workflow" });
    const tabs = within(navigation).getAllByRole("tab");

    expect(tabs.map((tab) => tab.textContent)).toEqual([
      "聊天",
      "人物画像管理",
      "知识库管理",
      "设置"
    ]);
    for (const oldLabel of ["Provider", "Import", "Wiki", "Style", "Delete"]) {
      expect(within(navigation).queryByText(oldLabel)).not.toBeInTheDocument();
    }
  });
});
