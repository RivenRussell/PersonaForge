import { describe, expect, it, vi } from "vitest";
import { ApiError, previewImport, uploadWikiSource } from "./client";

describe("api client", () => {
  it("trims the configured API base URL before building requests", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://127.0.0.1:8000 ");
    vi.resetModules();
    const { requestJson } = await import("./client");
    const fetchMock = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ok: true })
    }));
    vi.stubGlobal("fetch", fetchMock);

    await requestJson("/api/providers");

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/providers",
      expect.any(Object)
    );
  });

  it("sanitizes backend errors before throwing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 400,
        json: async () => ({ detail: "Failed at G:\\Code\\PersonaForge\\secret.txt with sk-secret" })
      }))
    );

    await expect(previewImport({ messages: [] })).rejects.toMatchObject({
      name: "ApiError",
      status: 400
    });

    try {
      await previewImport({ messages: [] });
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect(String((error as Error).message)).not.toContain("G:\\Code");
      expect(String((error as Error).message)).not.toContain("sk-secret");
    }
  });

  it("does not set a json content type for wiki source file uploads", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ source_id: "source-1" })
    }));
    vi.stubGlobal("fetch", fetchMock);

    await uploadWikiSource({
      source_type: "txt",
      file: new File(["Alice likes tea."], "alice.txt", { type: "text/plain" })
    });

    const calls = fetchMock.mock.calls as unknown as Array<[string, RequestInit]>;
    const requestInit = calls[0][1];
    expect(requestInit.body).toBeInstanceOf(FormData);
    expect(requestInit.headers).not.toMatchObject({ "Content-Type": "application/json" });
  });
});
