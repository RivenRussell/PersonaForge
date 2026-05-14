import { describe, expect, it } from "vitest";
import { sanitizeError } from "./api/client";

describe("security redaction", () => {
  it("redacts Windows paths", () => {
    expect(sanitizeError("Failed at G:\\Code\\PersonaForge\\secret.txt")).not.toContain("G:\\Code");
  });

  it("redacts POSIX paths", () => {
    expect(sanitizeError("Failed at /home/alice/personaforge/secret.txt")).not.toContain("/home/alice");
  });

  it("redacts sk-style API keys", () => {
    expect(sanitizeError("bad key sk-secret-value")).not.toContain("sk-secret-value");
  });

  it("redacts api_key JSON fields", () => {
    expect(sanitizeError('{"api_key":"sk-secret-value"}')).toContain('"api_key":"[api-key]"');
  });

  it("redacts embedding_api_key JSON fields", () => {
    expect(sanitizeError('{"embedding_api_key":"sk-secret-value"}')).toContain(
      '"embedding_api_key":"[api-key]"'
    );
  });

  it("collapses stack traces to a generic user-safe error", () => {
    const stack = "Traceback (most recent call last):\n  File \"G:\\Code\\PersonaForge\\backend\\secret.py\"\nboom";

    expect(sanitizeError(stack)).toBe("Request failed.");
  });
});
