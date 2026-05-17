import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

function HarnessButton() {
  return <button type="button">测试按钮</button>;
}

describe("frontend test harness", () => {
  it("renders with Testing Library matchers", () => {
    render(<HarnessButton />);

    expect(screen.getByRole("button", { name: "测试按钮" })).toBeInTheDocument();
  });
});
