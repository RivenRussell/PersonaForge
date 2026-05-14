import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { DeletePage } from "./DeletePage";

describe("DeletePage", () => {
  it("keeps deletion scope details collapsed until requested", async () => {
    const api = { deletePersona: async () => ({ deleted: true, counts: {} }) };
    render(<DeletePage api={api} />);

    expect(screen.getByText(/type DELETE to enable deletion/i)).toBeInTheDocument();
    expect(screen.queryByText("Wiki entries")).not.toBeInTheDocument();
    expect(screen.queryByText("vector index")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /view data that will be deleted/i }));

    expect(screen.getByText("Wiki entries")).toBeInTheDocument();
    expect(screen.getByText("vector index")).toBeInTheDocument();
  });

  it("requires confirmation phrase before deleting persona data", async () => {
    const api = { deletePersona: async () => ({ deleted: true, counts: {} }) };
    render(<DeletePage api={api} />);

    expect(screen.getByRole("button", { name: /delete persona data/i })).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/confirmation/i), "DELETE");

    expect(screen.getByRole("button", { name: /delete persona data/i })).toBeEnabled();
  });
});
