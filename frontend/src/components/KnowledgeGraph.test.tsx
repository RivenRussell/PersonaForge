import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { KnowledgeGraphPayload } from "../api/client";
import { KnowledgeGraph } from "./KnowledgeGraph";

vi.mock("cytoscape", () => ({
  default: vi.fn(() => ({
    layout: () => ({ run: vi.fn() }),
    on: vi.fn(),
    destroy: vi.fn(),
    fit: vi.fn(),
    zoom: vi.fn(),
    pan: vi.fn()
  }))
}));

const graph: KnowledgeGraphPayload = {
  nodes: [
    {
      data: {
        id: "entity-1",
        label: "Russell",
        type: "person",
        status: "confirmed",
        persona_id: "p1",
        source_id: "source-1"
      }
    }
  ],
  edges: [],
  truncated: false,
  counts: { nodes: 1, edges: 0 }
};

describe("KnowledgeGraph", () => {
  it("renders graph controls, legend, and selected detail panel", async () => {
    render(<KnowledgeGraph graph={graph} selectedElementId="entity-1" onReview={vi.fn()} />);

    expect(screen.getByLabelText("知识图谱")).toBeInTheDocument();
    expect(screen.getByText("图例")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重置视图" })).toBeInTheDocument();
    expect(screen.getByText("Russell")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "确认" }));
    expect(screen.getByText("source-1")).toBeInTheDocument();
  });
});
