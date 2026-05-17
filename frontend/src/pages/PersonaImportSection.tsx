import { FileJson, Upload } from "lucide-react";
import { useState, type ChangeEvent } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiError,
  commitImportJob,
  createImportJob,
  getImportJob,
  type ImportCommitResult,
  type ImportJobCommitInput,
  type ImportJobView
} from "../api/client";

type PersonaImportSectionApi = {
  createImportJob: (sourceLabel: string, payload: unknown) => Promise<{ job_id: string }>;
  getImportJob: (jobId: string) => Promise<ImportJobView>;
  commitImportJob: (jobId: string, input: ImportJobCommitInput) => Promise<ImportCommitResult>;
};

const realApi: PersonaImportSectionApi = {
  createImportJob,
  getImportJob,
  commitImportJob
};

const DEFAULT_DEBUG_JSON = '{\n  "conversation_id": "c1",\n  "messages": []\n}';

type PersonaImportSectionProps = {
  selectedPersonaId: string | null;
  selectedPersonaName?: string | null;
  api?: PersonaImportSectionApi;
  onImportCommitted?: (result: ImportCommitResult) => void;
};

export function PersonaImportSection({
  selectedPersonaId,
  selectedPersonaName,
  api = realApi,
  onImportCommitted
}: PersonaImportSectionProps) {
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<ImportJobView | null>(null);
  const [selectedSenderId, setSelectedSenderId] = useState("");
  const [authorizationNote, setAuthorizationNote] = useState("");
  const [debugJson, setDebugJson] = useState(DEFAULT_DEBUG_JSON);
  const [commitResult, setCommitResult] = useState<ImportCommitResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    clearState();

    let payload: unknown;
    try {
      payload = parseChatImportPayloadText(await readChatImportFileText(file));
    } catch (error) {
      setErrorMessage(formatFileParseError(error));
      return;
    }

    try {
      await createAndLoadJob(file.name, payload);
    } catch (error) {
      setErrorMessage(formatImportJobError(error));
    }
  }

  async function handleDebugPreview() {
    clearState();

    const debugPayloadText = debugJson.trim();
    if (!debugPayloadText) {
      setErrorMessage("调试 JSON 为空，请先填写 JSON 内容。");
      return;
    }

    let payload: unknown;
    try {
      payload = parseChatImportPayloadText(debugPayloadText);
    } catch (error) {
      setErrorMessage(formatFileParseError(error, "调试 JSON 不是有效 JSON。"));
      return;
    }

    try {
      await createAndLoadJob("paste-json", payload);
    } catch (error) {
      setErrorMessage(formatImportJobError(error, "预览导入失败。"));
    }
  }

  async function createAndLoadJob(sourceLabel: string, payload: unknown) {
    const created = await api.createImportJob(sourceLabel, payload);
    setJobId(created.job_id);
    const loaded = await api.getImportJob(created.job_id);
    setJob(loaded);
  }

  async function handleCommit() {
    if (!jobId || !selectedPersonaId || !selectedSenderId) {
      setErrorMessage("请选择人物和发送者。");
      return;
    }
    if (!authorizationNote.trim()) {
      setErrorMessage("请填写授权说明。");
      return;
    }
    try {
      const result = await api.commitImportJob(jobId, {
        persona_id: selectedPersonaId,
        target_sender_id: selectedSenderId,
        authorization_note: authorizationNote.trim()
      });
      setCommitResult(result);
      onImportCommitted?.(result);
      const loaded = await api.getImportJob(jobId);
      setJob(loaded);
    } catch (error) {
      setErrorMessage(formatImportJobError(error, "提交导入失败。"));
    }
  }

  function clearState() {
    setJobId(null);
    setJob(null);
    setSelectedSenderId("");
    setAuthorizationNote("");
    setCommitResult(null);
    setErrorMessage(null);
  }

  const senderRows = job?.preview ? Object.values(job.preview.sender_stats) : [];
  const canCommit = Boolean(selectedPersonaId && jobId && selectedSenderId && authorizationNote.trim());
  const personaBindingLabel = selectedPersonaName?.trim() || selectedPersonaId;

  return (
    <div className="form-grid import-section-card import-section-compact">
      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}

      <div className={selectedPersonaId ? "import-target" : "import-target import-target-warning"}>
        <strong>{selectedPersonaId ? "当前人物" : "未选择人物"}</strong>
        <span>{selectedPersonaId ? personaBindingLabel : "请先在左侧选择画像"}</span>
      </div>

      <Label>
        <span>聊天记录文件</span>
        <Input type="file" accept="application/json,.json,.jsonl,.ndjson" onChange={handleFile} />
      </Label>

      <details className="import-debug-panel">
        <summary>调试 JSON</summary>
        <div className="field-grid">
          <Textarea
            aria-label="调试 JSON 内容"
            value={debugJson}
            onChange={(event) => setDebugJson(event.target.value)}
            placeholder="请输入 JSON 或 JSONL"
          />
          <Button type="button" variant="secondary" onClick={handleDebugPreview}>
            <FileJson size={16} aria-hidden="true" />
            预览调试 JSON
          </Button>
        </div>
      </details>

      {job ? (
        <div className="import-status-row">
          <span>{statusLabel(job.status)}</span>
          <span>
            {job.progress_current} / {job.progress_total}
          </span>
          {job.progress_total > 0 ? (
            <progress value={job.progress_current} max={Math.max(job.progress_total, 1)} />
          ) : null}
        </div>
      ) : null}

      {senderRows.length > 0 ? (
        <div className="field-grid">
          <span className="field-label">目标发送者</span>
          <RadioGroup className="import-sender-list" aria-label="目标发送者">
            {senderRows.map((sender) => (
              <Label key={sender.sender_id}>
                <RadioGroupItem
                  aria-label={sender.display_name}
                  name="target_sender_id"
                  value={sender.sender_id}
                  checked={selectedSenderId === sender.sender_id}
                  onChange={(event) => setSelectedSenderId(event.target.value)}
                />
                <span>{sender.display_name}</span>
                <span className="muted">{sender.message_count} 条</span>
              </Label>
            ))}
          </RadioGroup>
        </div>
      ) : null}

      {senderRows.length > 0 ? (
        <Label>
          <span>授权说明</span>
          <Input value={authorizationNote} onChange={(event) => setAuthorizationNote(event.target.value)} />
        </Label>
      ) : null}

      {job?.preview && senderRows.length === 0 ? <p className="muted">没有可提交的发送者。</p> : null}

      <Button type="button" className="w-full" onClick={handleCommit} disabled={!canCommit}>
        <Upload size={16} aria-hidden="true" />
        提交并绑定到当前人物
      </Button>

      {commitResult ? (
        <Alert>
          <AlertDescription>
            已导入 {commitResult.inserted_messages} 条，跳过 {commitResult.skipped_duplicates} 条
          </AlertDescription>
        </Alert>
      ) : null}

      {job?.status === "completed" && jobId ? (
        <a href={`/api/import-jobs/${jobId}/messages.jsonl`}>导出 JSONL</a>
      ) : null}
    </div>
  );
}

export function parseChatImportPayloadText(text: string): unknown {
  const normalized = stripBom(text).trim();
  if (!normalized) {
    throw new SyntaxError("empty chat import payload");
  }

  try {
    return JSON.parse(normalized);
  } catch (primaryError) {
    const ndjson = parseNdjson(normalized);
    if (ndjson !== null) {
      return ndjson;
    }
    throw primaryError;
  }
}

async function readChatImportFileText(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    return new TextDecoder("utf-8").decode(bytes.slice(3));
  }
  if (bytes.length >= 2 && bytes[0] === 0xff && bytes[1] === 0xfe) {
    return new TextDecoder("utf-16le").decode(bytes.slice(2));
  }
  if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
    return new TextDecoder("utf-16be").decode(bytes.slice(2));
  }
  return new TextDecoder("utf-8").decode(bytes);
}

function stripBom(text: string): string {
  return text.replace(/^\uFEFF/, "");
}

function parseNdjson(text: string): unknown[] | null {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (lines.length < 2) {
    return null;
  }

  const records: unknown[] = [];
  for (const line of lines) {
    try {
      records.push(JSON.parse(line));
    } catch {
      return null;
    }
  }
  return records;
}

function formatFileParseError(
  error: unknown,
  fallback = "聊天记录文件不是有效 JSON：请确认它是 JSON 数组、包含 messages 的对象，或 JSONL 每行一条消息。"
) {
  if (error instanceof SyntaxError || error instanceof Error) {
    return fallback;
  }
  return "聊天记录文件读取失败。";
}

function formatImportJobError(error: unknown, fallback = "聊天记录导入失败。") {
  if (error instanceof ApiError) {
    if (error.status === 400 || error.status === 422) {
      return `聊天记录格式不支持：${error.message}`;
    }
    return error.message;
  }
  if (error instanceof TypeError) {
    return "无法连接后端服务，请先确认 PersonaForge Backend 已启动。";
  }
  return fallback;
}

function statusLabel(status: ImportJobView["status"]) {
  const labels: Record<ImportJobView["status"], string> = {
    pending: "等待中",
    previewing: "预览中",
    preview_ready: "预览完成",
    committing: "导入中",
    completed: "导入完成",
    failed: "导入失败",
    cancelled: "已取消"
  };
  return labels[status];
}
