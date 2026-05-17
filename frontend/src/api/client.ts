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
  style_status?: string | null;
  style_examples_created?: number;
  retrieval_indexed_count?: number | null;
  retrieval_embedding_model?: string | null;
  post_commit_warning?: string | null;
};
export type ImportJobStatus =
  | "pending"
  | "previewing"
  | "preview_ready"
  | "committing"
  | "completed"
  | "failed"
  | "cancelled";
export type ImportJobView = {
  job_id: string;
  persona_id?: string | null;
  source: string;
  status: ImportJobStatus;
  target_sender_id?: string | null;
  message_count: number;
  progress_current: number;
  progress_total: number;
  error_summary?: string | null;
  preview?: ImportPreview | null;
  created_at?: string;
  updated_at?: string | null;
};
export type ImportJobCommitInput = {
  persona_id: string;
  target_sender_id: string;
  authorization_note: string;
};
export type Citation = {
  source_table: string;
  source_id: string;
  title?: string;
  quote?: string;
  scope?: "personal" | "shared" | "style";
};
export type KnowledgeScope = "personal" | "personal_shared";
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
  model_metadata: {
    provider_type: ProviderType | "mock";
    model?: string;
    response_id?: string;
    retrieval_mode?: "vector" | "fallback_sql" | "none";
    embedding_model?: string | null;
    style_examples_used?: number;
    knowledge_items_used?: number;
    needs_rebuild?: boolean;
  };
};
export type DeletionResult = { deleted: boolean; counts: Record<string, number> };
export type PersonaView = {
  id: string;
  label: string;
  display_name: string;
  target_sender_id?: string | null;
  alias_count: number;
  message_count: number;
  source_count: number;
  created_at: string;
  updated_at?: string | null;
};
export type PersonaAliasView = {
  id: string;
  alias_type: string;
  alias_value: string;
  source_label?: string | null;
  created_at: string;
};
export type PersonaCreateInput = {
  label: string;
  display_name: string;
  target_sender_id?: string;
};
export type PersonaUpdateInput = {
  label?: string;
  display_name?: string;
};
export type KnowledgeSourceView = {
  id: string;
  persona_id: string;
  source_kind: string;
  visibility: "private" | "shared";
  filename?: string | null;
  created_at: string;
  claim_count: number;
  linked_import_job_id?: string | null;
};
export type KnowledgeClaimView = {
  id: string;
  persona_id: string;
  source_id?: string | null;
  claim_type: string;
  status: "pending" | "confirmed" | "rejected" | "conflict";
  text: string;
  evidence_quote?: string | null;
};
export type KnowledgeGraphPayload = {
  nodes: Array<{ data: Record<string, unknown> }>;
  edges: Array<{ data: Record<string, unknown> }>;
  truncated: boolean;
  counts: Record<string, number>;
};
export type KnowledgeSourceInput = {
  persona_id: string;
  source_kind: "manual" | "markdown" | "txt" | "pdf" | "chat_import";
  visibility: "private" | "shared";
  content?: string;
  filename?: string | null;
  linked_import_job_id?: string | null;
};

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

export async function createImportJob(
  sourceLabel: string,
  payload: unknown
): Promise<{ job_id: string }> {
  return requestJson("/api/import-jobs", postJson({ source_label: sourceLabel, payload }));
}

export async function getImportJob(jobId: string): Promise<ImportJobView> {
  return requestJson(`/api/import-jobs/${jobId}`);
}

export async function commitImportJob(
  jobId: string,
  input: ImportJobCommitInput
): Promise<ImportCommitResult> {
  return requestJson(`/api/import-jobs/${jobId}/commit`, postJson(input));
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

export async function rebuildStyle(personaId?: string): Promise<StyleProfile> {
  const suffix = personaId ? `?persona_id=${encodeURIComponent(personaId)}` : "";
  return requestJson(`/api/style/rebuild${suffix}`, { method: "POST" });
}

export async function getStyleProfile(personaId?: string): Promise<StyleProfile | null> {
  const suffix = personaId ? `?persona_id=${encodeURIComponent(personaId)}` : "";
  return requestJson(`/api/style/profile${suffix}`);
}

export async function rebuildRetrievalIndex(
  personaId?: string
): Promise<{ indexed_count: number; embedding_model: string }> {
  const suffix = personaId ? `?persona_id=${encodeURIComponent(personaId)}` : "";
  return requestJson(`/api/retrieval/rebuild${suffix}`, { method: "POST" });
}

export async function getRetrievalStatus(personaId?: string): Promise<{
  needs_rebuild: boolean;
  embedding_model?: string;
  message?: string;
}> {
  const suffix = personaId ? `?persona_id=${encodeURIComponent(personaId)}` : "";
  return requestJson(`/api/retrieval/status${suffix}`);
}

export async function createChatSession(
  personaId: string,
  title: string,
  knowledgeScope: KnowledgeScope = "personal"
): Promise<{ session_id: string; knowledge_scope: KnowledgeScope }> {
  return requestJson(
    "/api/chat/sessions",
    postJson({ persona_id: personaId, title, knowledge_scope: knowledgeScope })
  );
}

export type ChatContextMode = "privacy" | "enhanced";

export async function sendChatMessage(
  sessionId: string,
  content: string,
  knowledgeScope: KnowledgeScope = "personal",
  contextMode: ChatContextMode = "privacy",
  retrievalLimit?: number,
  historyLimit?: number
): Promise<ChatAnswer> {
  return requestJson(
    `/api/chat/sessions/${sessionId}/messages`,
    postJson({
      content,
      knowledge_scope: knowledgeScope,
      context_mode: contextMode,
      retrieval_limit: retrievalLimit,
      history_limit: historyLimit
    })
  );
}

export async function deletePersona(): Promise<DeletionResult> {
  return requestJson("/api/persona", { method: "DELETE" });
}

export async function listPersonas(): Promise<{ personas: PersonaView[] }> {
  return requestJson("/api/personas");
}

export async function createPersona(input: PersonaCreateInput): Promise<{ persona_id: string }> {
  return requestJson("/api/personas", postJson(input));
}

export async function updatePersona(
  personaId: string,
  input: PersonaUpdateInput
): Promise<PersonaView> {
  return requestJson(`/api/personas/${personaId}`, {
    method: "PATCH",
    body: JSON.stringify(input)
  });
}

export async function listPersonaAliases(personaId: string): Promise<{ aliases: PersonaAliasView[] }> {
  return requestJson(`/api/personas/${personaId}/aliases`);
}

export async function deletePersonaById(personaId: string): Promise<DeletionResult> {
  return requestJson(`/api/personas/${personaId}`, { method: "DELETE" });
}

export async function listKnowledgeSources(
  personaId: string
): Promise<{ sources: KnowledgeSourceView[] }> {
  return requestJson(`/api/knowledge/sources?persona_id=${encodeURIComponent(personaId)}`);
}

export async function listKnowledgeClaims(
  personaId: string
): Promise<{ claims: KnowledgeClaimView[] }> {
  return requestJson(`/api/knowledge/claims?persona_id=${encodeURIComponent(personaId)}`);
}

export async function getKnowledgeGraph(personaId: string): Promise<KnowledgeGraphPayload> {
  return requestJson(`/api/knowledge/graph?persona_id=${encodeURIComponent(personaId)}&scope=personal`);
}

export async function createKnowledgeSource(
  input: KnowledgeSourceInput
): Promise<{ source_id: string }> {
  return requestJson("/api/knowledge/sources", postJson(input));
}

export async function compileKnowledgeSource(
  personaId: string,
  sourceId: string
): Promise<{ created_claim_count: number; skipped_duplicate_count: number }> {
  return requestJson(
    "/api/knowledge/compile",
    postJson({ persona_id: personaId, source_id: sourceId })
  );
}

export async function updateKnowledgeClaim(
  claimId: string,
  input: { persona_id: string; status: KnowledgeClaimView["status"] }
): Promise<void> {
  await requestJson(`/api/knowledge/claims/${claimId}`, {
    method: "PATCH",
    body: JSON.stringify(input)
  });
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
