import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { ProviderPage } from "./ProviderPage";

describe("ProviderPage", () => {
  it("prefills DeepSeek chat defaults when cloud chat is selected", async () => {
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider: async () => ({ provider_id: "provider-1" }),
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.type(screen.getByLabelText(/chat api key/i), "sk-previous");
    await userEvent.click(screen.getByRole("button", { name: /chat cloud/i }));

    expect(screen.getByLabelText(/chat base url/i)).toHaveValue("https://api.deepseek.com");
    expect(screen.getByLabelText(/chat model/i)).toHaveValue("deepseek-v4-flash");
    expect(screen.getByLabelText(/chat api key/i)).toHaveValue("");
    expect(screen.getByLabelText(/cloud provider privacy/i)).not.toBeChecked();
    expect(screen.getByLabelText(/embedding base url/i)).toHaveValue("http://localhost:11434/v1");
  });

  it("requires cloud privacy confirmation before save", async () => {
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider: async () => ({ provider_id: "provider-1" }),
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /chat cloud/i }));
    await userEvent.clear(screen.getByLabelText(/chat base url/i));
    await userEvent.type(screen.getByLabelText(/chat base url/i), "https://api.example.com/v1");
    await userEvent.type(screen.getByLabelText(/chat api key/i), "sk-test");
    await userEvent.type(screen.getByLabelText(/chat model/i), "chat");
    await userEvent.type(screen.getByLabelText(/embedding model/i), "embed");
    await userEvent.click(screen.getByRole("button", { name: /save/i }));

    expect(screen.getByText(/third-party model service/i)).toBeInTheDocument();
  });

  it("saves a separate cloud embedding provider", async () => {
    const saveProvider = vi.fn(async () => ({ provider_id: "provider-1" }));
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider,
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /chat cloud/i }));
    await userEvent.clear(screen.getByLabelText(/chat base url/i));
    await userEvent.type(screen.getByLabelText(/chat base url/i), "https://pixel.try-chatapi.com");
    await userEvent.type(screen.getByLabelText(/chat api key/i), "sk-chat-test");
    await userEvent.clear(screen.getByLabelText(/chat model/i));
    await userEvent.type(screen.getByLabelText(/chat model/i), "gpt5.4");
    await userEvent.click(screen.getByRole("button", { name: /embedding cloud/i }));
    await userEvent.clear(screen.getByLabelText(/embedding base url/i));
    await userEvent.type(screen.getByLabelText(/embedding base url/i), "https://api.siliconflow.cn/v1");
    await userEvent.type(screen.getByLabelText(/embedding api key/i), "sk-embed-test");
    await userEvent.click(screen.getByLabelText(/cloud provider privacy/i));
    await userEvent.click(screen.getByRole("button", { name: /save/i }));

    expect(saveProvider).toHaveBeenCalledWith(
      expect.objectContaining({
        provider_type: "cloud",
        base_url: "https://pixel.try-chatapi.com",
        api_key: "sk-chat-test",
        chat_model: "gpt5.4",
        embedding_provider_type: "cloud",
        embedding_base_url: "https://api.siliconflow.cn/v1",
        embedding_api_key: "sk-embed-test",
        embedding_model: "BAAI/bge-m3",
        cloud_privacy_confirmed: true
      })
    );
  });

  it("prefills SiliconFlow embedding defaults when cloud embedding is selected", async () => {
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider: async () => ({ provider_id: "provider-1" }),
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.type(screen.getByLabelText(/embedding api key/i), "sk-previous");
    await userEvent.click(screen.getByRole("button", { name: /embedding cloud/i }));

    expect(screen.getByLabelText(/embedding base url/i)).toHaveValue("https://api.siliconflow.cn/v1");
    expect(screen.getByLabelText(/embedding model/i)).toHaveValue("BAAI/bge-m3");
    expect(screen.getByLabelText(/embedding api key/i)).toHaveValue("");
    expect(screen.getByLabelText(/cloud provider privacy/i)).not.toBeChecked();
  });

  it("shows save API errors instead of failing silently", async () => {
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider: async () => {
        throw new ApiError(422, "cloud provider requires api_key");
      },
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /chat cloud/i }));
    await userEvent.click(screen.getByLabelText(/cloud provider privacy/i));
    await userEvent.click(screen.getByRole("button", { name: /save/i }));

    expect(await screen.findByText(/chat cloud provider requires a chat api key/i)).toBeInTheDocument();
  });

  it("shows connection errors when the provider save request cannot reach the backend", async () => {
    const api = {
      validateProvider: async () => ({ ok: true, message: "ok" }),
      saveProvider: async () => {
        throw new TypeError("Failed to fetch");
      },
      activateProvider: async () => undefined,
      getCurrentProvider: async () => null
    };
    render(<ProviderPage api={api} />);

    await userEvent.click(screen.getByRole("button", { name: /chat cloud/i }));
    await userEvent.type(screen.getByLabelText(/chat api key/i), "sk-chat-test");
    await userEvent.type(screen.getByLabelText(/embedding model/i), "BAAI/bge-m3");
    await userEvent.click(screen.getByLabelText(/cloud provider privacy/i));
    await userEvent.click(screen.getByRole("button", { name: /save/i }));

    expect(await screen.findByText(/could not reach the backend/i)).toBeInTheDocument();
  });
});
