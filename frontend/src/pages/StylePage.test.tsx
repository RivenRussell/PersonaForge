import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { StylePage } from "./StylePage";

describe("StylePage", () => {
  it("rebuilds style profile and displays examples", async () => {
    const api = {
      rebuildStyle: async () => ({
        status: "ready" as const,
        message_count: 3,
        average_length: 6.28263185935002,
        short_reply_ratio: 0.67,
        punctuation: { "!": 1, "。": 2 },
        common_endings: ["哈"],
        common_expressions: ["哈哈哈哈", "我先看看哈"],
        top_repeated_phrases: [],
        refusal_examples: [],
        examples: [{ id: "s1", content: "Sure!" }]
      }),
      getStyleProfile: async () => null
    };
    render(<StylePage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /rebuild style/i }));

    expect(await screen.findByText("6.3")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /common expressions/i })).toBeInTheDocument();
    expect(screen.getByText("哈哈哈哈")).toBeInTheDocument();
    expect(screen.getByText("哈")).toBeInTheDocument();
    expect(screen.getByText(/style examples/i)).toBeInTheDocument();
  });
});
