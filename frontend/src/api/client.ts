export type ProviderType = "local" | "cloud";
export type ProviderInput = {
  provider_type: ProviderType;
  base_url: string;
  api_key?: string;
  chat_model: string;
  embedding_provider_type?: ProviderType;
  embedding_base_url?: string;
  embedding_api_key?: string;
  embedding_model: string;
  timeout_seconds?: number;
  cloud_privacy_confirmed?: boolean;
};
export type ProviderValidationResult = { ok: boolean; message: string };
export type ProviderView = Omit<ProviderInput, "api_key" | "embedding_api_key"> & {
  provider_id: string;
  api_key: "********" | null;
  embedding_api_key: "********" | null;
  is_active: boolean;
};
export type SenderStat = {
  sender_id: string;
  display_name: string;
  aliases: string[];
  message_count: number;
};
export type ImportPreview = {
  total_messages: number;
  sender_stats: Record<string, SenderStat>;
  message_type_stats: Record<string, number>;
};
export type ImportCommitInput = {
  payload: unknown;
  target_sender_id: string;
  persona_display_name: string;
  authorization_note: string;
};
export type ImportCommitResult = {
  persona_id: string;
  import_job_id: string;
  inserted_messages: number;
  skipped_duplicates: number;
  status: "completed" | "failed";
};
export type Citation = { source_table: string; source_id: string; title?: string; quote?: string };
export type WikiSourceInput =
  | { source_type: "manual"; content: string; filename?: string | null }
  | { source_type: "markdown" | "txt" | "pdf"; file: File };
export type WikiRebuildResult = {
  confirmed_count: number;
  pending_count: number;
  conflict_count: number;
  skipped_duplicate_count: number;
  source_count: number;
};
export type WikiEntry = {
  id: string;
  entry_type: "fact" | "timeline" | "relationship" | "preference" | "opinion" | "boundary" | "note";
  status: "confirmed" | "pending" | "conflict";
  title: string;
  content: string;
  sources: Citation[];
};
export type WikiSourceSummary = {
  id: string;
  source_type: string;
  filename: string | null;
  created_at: string;
  entry_count: number;
};
export type StyleProfile = {
  status: "ready" | "insufficient_data";
  message_count: number;
  average_length: number;
  short_reply_ratio: number;
  punctuation: Record<string, number>;
  common_endings: string[];
  common_expressions: string[];
  top_repeated_phrases: string[];
  refusal_examples: string[];
  examples: Array<{ id: string; content: string; message_id?: string }>;
};
export type ChatAnswer = {
  answer: string;
  citations: Citation[];
  model_metadata: { provider_type: ProviderType | "mock"; model?: string; response_id?: string };
};
export type DeletionResult = { deleted: boolean; counts: Record<string, number> };

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").trim().replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers =
    options.body instanceof FormData
      ? options.headers
      : {
          "Content-Type": "application/json",
          ...(options.headers ?? {})
        };
  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...options,
    headers: {
      ...(headers ?? {})
    }
  });
  if (!response.ok) {
    throw new ApiError(response.status, await safeErrorMessage(response));
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function validateProvider(input: ProviderInput): Promise<ProviderValidationResult> {
  return requestJson("/api/providers/validate", postJson(input));
}

export async function saveProvider(input: ProviderInput): Promise<{ provider_id: string }> {
  return requestJson("/api/providers", postJson(input));
}

export async function activateProvider(providerId: string): Promise<void> {
  await requestJson(`/api/providers/${providerId}/activate`, { method: "POST" });
}

export async function getCurrentProvider(): Promise<ProviderView | null> {
  return requestJson("/api/providers/current");
}

export async function previewImport(payload: unknown): Promise<ImportPreview> {
  return requestJson("/api/imports/preview", postJson(payload));
}

export async function commitImport(input: ImportCommitInput): Promise<ImportCommitResult> {
  return requestJson("/api/imports/commit", postJson(input));
}

export async function uploadWikiSource(input: WikiSourceInput): Promise<{ source_id: string }> {
  if (input.source_type === "manual") {
    return requestJson("/api/wiki/sources", postJson(input));
  }
  const form = new FormData();
  form.append("source_type", input.source_type);
  form.append("file", input.file);
  return requestJson("/api/wiki/sources", { method: "POST", body: form, headers: {} });
}

export async function rebuildWiki(): Promise<WikiRebuildResult> {
  return requestJson("/api/wiki/rebuild", { method: "POST" });
}

export async function listWikiEntries(): Promise<{ entries: WikiEntry[] }> {
  return requestJson("/api/wiki/entries");
}

export async function listWikiSources(): Promise<{ sources: WikiSourceSummary[] }> {
  return requestJson("/api/wiki/sources");
}

export async function deleteWikiSource(sourceId: string): Promise<void> {
  await requestJson(`/api/wiki/sources/${sourceId}`, { method: "DELETE" });
}

export async function updateWikiEntryStatus(
  entryId: string,
  status: "pending" | "confirmed"
): Promise<void> {
  await requestJson(`/api/wiki/entries/${entryId}`, postJson({ status }));
}

export async function deleteWikiEntry(entryId: string): Promise<void> {
  await requestJson(`/api/wiki/entries/${entryId}`, { method: "DELETE" });
}

export async function rebuildStyle(): Promise<StyleProfile> {
  return requestJson("/api/style/rebuild", { method: "POST" });
}

export async function getStyleProfile(): Promise<StyleProfile | null> {
  return requestJson("/api/style/profile");
}

export async function rebuildRetrievalIndex(): Promise<{ indexed_count: number; embedding_model: string }> {
  return requestJson("/api/retrieval/rebuild", { method: "POST" });
}

export async function getRetrievalStatus(): Promise<{
  needs_rebuild: boolean;
  embedding_model?: string;
  message?: string;
}> {
  return requestJson("/api/retrieval/status");
}

export async function createChatSession(title: string): Promise<{ session_id: string }> {
  return requestJson("/api/chat/sessions", postJson({ title }));
}

export type ChatContextMode = "privacy" | "enhanced";

export async function sendChatMessage(
  sessionId: string,
  content: string,
  contextMode: ChatContextMode = "privacy",
  retrievalLimit?: number,
  historyLimit?: number
): Promise<ChatAnswer> {
  return requestJson(
    `/api/chat/sessions/${sessionId}/messages`,
    postJson({
      content,
      context_mode: contextMode,
      retrieval_limit: retrievalLimit,
      history_limit: historyLimit
    })
  );
}

export async function deletePersona(): Promise<DeletionResult> {
  return requestJson("/api/persona", { method: "DELETE" });
}

function postJson(body: unknown): RequestInit {
  return {
    method: "POST",
    body: JSON.stringify(body)
  };
}

async function safeErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown; message?: unknown };
    const message = payload.detail ?? payload.message ?? "Request failed";
    return sanitizeError(String(message));
  } catch {
    return "Request failed";
  }
}

export function sanitizeError(message: string): string {
  if (/Traceback \(most recent call last\):|^\s*at\s+\S+\s+\(/m.test(message)) {
    return "Request failed.";
  }
  return message
    .replace(/[A-Za-z]:\\[^\s"'<>]+/g, "[path]")
    .replace(/\/(?:Users|home|var|tmp|opt|workspace)\/[^\s"'<>]+/g, "[path]")
    .replace(/sk-[A-Za-z0-9_-]+/g, "[api-key]")
    .replace(/"(api_key|embedding_api_key)"\s*:\s*"[^"]*"/g, '"$1":"[api-key]"')
    .replace(/\b(api_key|embedding_api_key)\s*=\s*[^\s,}]+/g, "$1=[api-key]");
}
