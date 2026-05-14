import { FilePlus, Inbox, RefreshCw, Trash2 } from "lucide-react";
import { useState, type ChangeEvent } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  deleteWikiEntry,
  deleteWikiSource,
  listWikiEntries,
  listWikiSources,
  rebuildWiki,
  updateWikiEntryStatus,
  uploadWikiSource,
  type WikiEntry,
  type WikiRebuildResult,
  type WikiSourceInput,
  type WikiSourceSummary
} from "../api/client";

type WikiPageApi = {
  uploadWikiSource: (input: WikiSourceInput) => Promise<{ source_id: string }>;
  rebuildWiki: () => Promise<WikiRebuildResult>;
  listWikiEntries: () => Promise<{ entries: WikiEntry[] }>;
  listWikiSources: () => Promise<{ sources: WikiSourceSummary[] }>;
  deleteWikiSource: (sourceId: string) => Promise<void>;
  updateWikiEntryStatus: (entryId: string, status: "pending" | "confirmed") => Promise<void>;
  deleteWikiEntry: (entryId: string) => Promise<void>;
};

const realApi: WikiPageApi = {
  uploadWikiSource,
  rebuildWiki,
  listWikiEntries,
  listWikiSources,
  deleteWikiSource,
  updateWikiEntryStatus,
  deleteWikiEntry
};

type WikiPageProps = {
  api?: WikiPageApi;
};

const maxFileBytes = 5 * 1024 * 1024;
const fileSourceTypes = ["markdown", "txt", "pdf"] as const;

export function WikiPage({ api = realApi }: WikiPageProps) {
  const [sourceType, setSourceType] = useState<WikiSourceInput["source_type"]>("manual");
  const [manualSource, setManualSource] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [sources, setSources] = useState<WikiSourceSummary[]>([]);
  const [entries, setEntries] = useState<WikiEntry[]>([]);
  const [rebuildResult, setRebuildResult] = useState<WikiRebuildResult | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleAddSource() {
    clearMessages();
    const input = buildSourceInput();
    if (!input.ok) {
      setErrorMessage(input.message);
      return;
    }
    await api.uploadWikiSource(input.value);
    await refreshWikiLists();
    setStatusMessage("Source added.");
  }

  async function handleRebuildWiki() {
    clearMessages();
    const result = await api.rebuildWiki();
    await refreshWikiLists();
    setRebuildResult(result);
    setStatusMessage(`Rebuilt ${result.source_count} sources.`);
  }

  async function handleDeleteSource(source: WikiSourceSummary) {
    clearMessages();
    await api.deleteWikiSource(source.id);
    await refreshWikiLists();
    setStatusMessage("Source deleted.");
  }

  async function handleUpdateEntryStatus(entry: WikiEntry, status: "pending" | "confirmed") {
    clearMessages();
    await api.updateWikiEntryStatus(entry.id, status);
    await refreshWikiLists();
    setStatusMessage("Entry updated.");
  }

  async function handleDeleteEntry(entry: WikiEntry) {
    clearMessages();
    await api.deleteWikiEntry(entry.id);
    await refreshWikiLists();
    setStatusMessage("Entry deleted.");
  }

  async function refreshWikiLists() {
    const [sourceList, entryList] = await Promise.all([
      api.listWikiSources(),
      api.listWikiEntries()
    ]);
    setSources(sourceList.sources);
    setEntries(entryList.entries);
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const nextFile = event.target.files?.[0] ?? null;
    if (!nextFile) {
      setFile(null);
      return;
    }
    const validation = validateFile(nextFile);
    if (!validation.ok) {
      setFile(null);
      setErrorMessage(validation.message);
      return;
    }
    setFile(nextFile);
    clearMessages();
  }

  function buildSourceInput():
    | { ok: true; value: WikiSourceInput }
    | { ok: false; message: string } {
    if (sourceType === "manual") {
      if (!manualSource.trim()) {
        return { ok: false, message: "Manual source is required." };
      }
      return { ok: true, value: { source_type: "manual", content: manualSource, filename: null } };
    }
    if (!file) {
      return { ok: false, message: "Choose a source file." };
    }
    return { ok: true, value: { source_type: sourceType, file } };
  }

  function validateFile(nextFile: File): { ok: true } | { ok: false; message: string } {
    const lowerName = nextFile.name.toLowerCase();
    const extension = lowerName.split(".").pop() ?? "";
    if (!fileSourceTypes.includes(extension as (typeof fileSourceTypes)[number])) {
      return { ok: false, message: "Unsupported source file type." };
    }
    if (nextFile.size > maxFileBytes) {
      return { ok: false, message: "Source file is too large." };
    }
    return { ok: true };
  }

  function clearMessages() {
    setErrorMessage(null);
    setStatusMessage(null);
  }

  const confirmed = entries.filter((entry) => entry.status === "confirmed");
  const pending = entries.filter((entry) => entry.status === "pending");
  const conflict = entries.filter((entry) => entry.status === "conflict");

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Wiki</h1>
        <p className="page-description">Add authorized sources and rebuild traceable persona facts for grounded answers.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Source</CardTitle>
        </CardHeader>
        <CardContent className="form-grid">
          <Label>
            <span>Source type</span>
            <Select
              value={sourceType}
              onChange={(event) => setSourceType(event.target.value as WikiSourceInput["source_type"])}
            >
              <option value="manual">Manual</option>
              <option value="markdown">Markdown</option>
              <option value="txt">TXT</option>
              <option value="pdf">PDF</option>
            </Select>
          </Label>

          {sourceType === "manual" ? (
            <Label>
              <span>Manual source</span>
              <Textarea value={manualSource} onChange={(event) => setManualSource(event.target.value)} />
            </Label>
          ) : (
            <Label>
              <span>Source file</span>
              <Input type="file" accept=".md,.markdown,.txt,.pdf" onChange={handleFileChange} />
            </Label>
          )}
        </CardContent>
      </Card>

      <div className="button-row">
        <Button type="button" variant="outline" onClick={handleAddSource}>
          <FilePlus size={16} aria-hidden="true" />
          Add Source
        </Button>
        <Button type="button" onClick={handleRebuildWiki}>
          <RefreshCw size={16} aria-hidden="true" />
          Rebuild Wiki
        </Button>
      </div>

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}

      {rebuildResult ? (
        <p className="status-text">
          Wiki counts: {rebuildResult.confirmed_count} / {rebuildResult.pending_count} /{" "}
          {rebuildResult.conflict_count}.
        </p>
      ) : null}

      <Card aria-label="Wiki sources" role="region">
        <CardHeader>
          <CardTitle>Sources</CardTitle>
        </CardHeader>
        <CardContent className="section-grid">
          {sources.length === 0 ? (
            <p className="status-text">No sources.</p>
          ) : null}
          {sources.map((source) => (
            <article className="entry-card" key={source.id}>
              <h3>{source.filename ?? "Manual source"}</h3>
              <p>
                {source.source_type} · {source.created_at} · {source.entry_count}{" "}
                {source.entry_count === 1 ? "entry" : "entries"}
              </p>
              <Button
                type="button"
                variant="outline"
                onClick={() => handleDeleteSource(source)}
                aria-label={`Delete source ${source.filename ?? source.source_type}`}
              >
                <Trash2 size={16} aria-hidden="true" />
                Delete
              </Button>
            </article>
          ))}
        </CardContent>
      </Card>

      <div className="three-column-grid">
        <EntryGroup
          title="Confirmed"
          entries={confirmed}
          onUpdateStatus={handleUpdateEntryStatus}
          onDeleteEntry={handleDeleteEntry}
        />
        <EntryGroup
          title="Pending"
          entries={pending}
          onUpdateStatus={handleUpdateEntryStatus}
          onDeleteEntry={handleDeleteEntry}
        />
        <EntryGroup
          title="Conflict"
          entries={conflict}
          onUpdateStatus={handleUpdateEntryStatus}
          onDeleteEntry={handleDeleteEntry}
        />
      </div>
    </div>
  );
}

function EntryGroup({
  title,
  entries,
  onUpdateStatus,
  onDeleteEntry
}: {
  title: string;
  entries: WikiEntry[];
  onUpdateStatus: (entry: WikiEntry, status: "pending" | "confirmed") => Promise<void>;
  onDeleteEntry: (entry: WikiEntry) => Promise<void>;
}) {
  return (
    <Card aria-label={`${title} wiki entries`} role="region">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="section-grid">
        {entries.length === 0 ? (
          <div className="empty-state">
            <Inbox size={32} aria-hidden="true" />
            <p className="status-text">No entries.</p>
          </div>
        ) : null}
        {entries.map((entry) => (
          <article className="entry-card" key={entry.id}>
            <h3>{entry.title}</h3>
            <p>{entry.content}</p>
            <div className="button-row">
              {entry.status === "pending" ? (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => onUpdateStatus(entry, "confirmed")}
                  aria-label={`Confirm ${entry.title}`}
                >
                  Confirm
                </Button>
              ) : null}
              {entry.status === "confirmed" ? (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => onUpdateStatus(entry, "pending")}
                  aria-label={`Mark pending ${entry.title}`}
                >
                  Mark Pending
                </Button>
              ) : null}
              <Button
                type="button"
                variant="outline"
                onClick={() => onDeleteEntry(entry)}
                aria-label={`Delete entry ${entry.title}`}
              >
                <Trash2 size={16} aria-hidden="true" />
                Delete
              </Button>
            </div>
            <ul className="citation-list">
              {entry.sources.map((source) => (
                <li key={`${source.source_table}:${source.source_id}:${source.quote ?? ""}`}>
                  {source.title ?? source.source_table} {source.quote ? `- ${source.quote}` : ""}
                </li>
              ))}
            </ul>
          </article>
        ))}
      </CardContent>
    </Card>
  );
}
