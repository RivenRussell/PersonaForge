import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";

describe("App", () => {
  it("opens on the provider tool and exposes all MVP workflow tabs", () => {
    render(<App />);

    expect(screen.getByRole("tab", { name: /provider/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /import/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /wiki/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /style/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /chat/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /delete/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /model provider/i })).toBeInTheDocument();
  });

  it("shows the branded shell and supports theme switching", async () => {
    render(<App />);

    expect(screen.getByText("PersonaForge")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /theme/i }));
    await userEvent.click(screen.getByRole("button", { name: /dark/i }));

    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });
});
