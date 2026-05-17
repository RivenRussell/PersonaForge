import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PersonaView } from "../api/client";
import { KnowledgePage } from "./KnowledgePage";


describe("KnowledgePage", () => {
  it("shows persona-isolated knowledge management tabs", async () => {
    const api = {
      listPersonas: vi.fn(async () => ({
        personas: [
          {
            id: "p1",
            label: "russell",
            display_name: "Russell",
            alias_count: 0,
            message_count: 0,
            source_count: 0,
            created_at: "now"
          } satisfies PersonaView
        ]
      })),
      listKnowledgeSources: vi.fn(async () => ({ sources: [] })),
      listKnowledgeClaims: vi.fn(async () => ({ claims: [] })),
      getKnowledgeGraph: vi.fn(async () => ({ nodes: [], edges: [], truncated: false, counts: {} }))
    };

    render(<KnowledgePage api={api} />);

    expect(await screen.findByText("知识库管理")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "来源库" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "断言库" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "审核队列" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "知识图谱" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "编译记录" })).toBeInTheDocument();
  });
});
