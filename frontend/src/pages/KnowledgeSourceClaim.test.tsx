import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { KnowledgeClaimView, PersonaView } from "../api/client";
import { KnowledgePage } from "./KnowledgePage";


describe("Knowledge source and claim management", () => {
  it("binds added knowledge and claim actions to the selected persona", async () => {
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
      listKnowledgeClaims: vi.fn(async () => ({
        claims: [
          {
            id: "c1",
            persona_id: "p1",
            claim_type: "preference",
            status: "pending",
            text: "Russell likes coffee.",
            evidence_quote: "Russell likes coffee."
          } satisfies KnowledgeClaimView
        ]
      })),
      getKnowledgeGraph: vi.fn(async () => ({ nodes: [], edges: [], truncated: false, counts: {} })),
      createKnowledgeSource: vi.fn(async () => ({ source_id: "s1" })),
      compileKnowledgeSource: vi.fn(async () => ({ created_claim_count: 1 })),
      updateKnowledgeClaim: vi.fn(async () => undefined)
    };

    render(<KnowledgePage api={api} />);

    expect(await screen.findByText("Russell")).toBeInTheDocument();
    expect(screen.getByLabelText("绑定人物")).toHaveTextContent("Russell");
    expect(screen.getByRole("radio", { name: "私有" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "共享" })).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("知识内容"), "Russell likes coffee.");
    await userEvent.click(screen.getByRole("button", { name: "添加来源" }));

    expect(api.createKnowledgeSource).toHaveBeenCalledWith({
      persona_id: "p1",
      source_kind: "manual",
      visibility: "private",
      content: "Russell likes coffee."
    });

    await userEvent.click(await screen.findByRole("button", { name: "确认" }));
    expect(api.updateKnowledgeClaim).toHaveBeenCalledWith("c1", {
      persona_id: "p1",
      status: "confirmed"
    });
  });
});
