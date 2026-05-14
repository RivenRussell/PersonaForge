import { Download, Eye, Upload } from "lucide-react";
import { useState, type ChangeEvent } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiError,
  commitImport,
  previewImport,
  type ImportCommitInput,
  type ImportCommitResult,
  type ImportPreview
} from "../api/client";

type ImportPageApi = {
  previewImport: (payload: unknown) => Promise<ImportPreview>;
  commitImport: (input: ImportCommitInput) => Promise<ImportCommitResult>;
};

const realApi: ImportPageApi = {
  previewImport,
  commitImport
};

type ImportPageProps = {
  api?: ImportPageApi;
};

export function ImportPage({ api = realApi }: ImportPageProps) {
  const [jsonText, setJsonText] = useState("");
  const [payload, setPayload] = useState<unknown | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [targetSenderId, setTargetSenderId] = useState("");
  const [personaDisplayName, setPersonaDisplayName] = useState("");
  const [authorizationNote, setAuthorizationNote] = useState("");
  const [commitResult, setCommitResult] = useState<ImportCommitResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  async function handlePreview() {
    clearMessages();
    const parsed = parseJson();
    if (!parsed.ok) {
      setErrorMessage(parsed.message);
      return;
    }
    try {
      const result = await api.previewImport(parsed.payload);
      setPayload(parsed.payload);
      setPreview(result);
      setTargetSenderId("");
      setPersonaDisplayName("");
      setCommitResult(null);
      setStatusMessage(`Previewed ${result.total_messages} messages.`);
    } catch (error) {
      setPayload(null);
      setPreview(null);
      setCommitResult(null);
      setErrorMessage(error instanceof ApiError ? error.message : "Preview failed.");
    }
  }

  async function handleCommit() {
    clearMessages();
    if (!preview || payload === null) {
      setErrorMessage("Preview JSON before committing.");
      return;
    }
    if (!targetSenderId) {
      setErrorMessage("Select a target sender before committing.");
      return;
    }
    try {
      const result = await api.commitImport({
        payload,
        target_sender_id: targetSenderId,
        persona_display_name: personaDisplayName || selectedDisplayName(),
        authorization_note: authorizationNote
      });
      setCommitResult(result);
      setStatusMessage(commitStatusMessage(result));
    } catch (error) {
      setCommitResult(null);
      setErrorMessage(error instanceof ApiError ? error.message : "Import failed.");
    }
  }

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    if (!file.name.toLowerCase().endsWith(".json")) {
      setErrorMessage("Choose a .json file.");
      return;
    }
    setJsonText(await file.text());
    setPayload(null);
    setPreview(null);
    setTargetSenderId("");
    setPersonaDisplayName("");
    setCommitResult(null);
    clearMessages();
  }

  function parseJson(): { ok: true; payload: unknown } | { ok: false; message: string } {
    try {
      return { ok: true, payload: JSON.parse(jsonText) };
    } catch {
      return { ok: false, message: "JSON could not be parsed." };
    }
  }

  function selectedDisplayName() {
    if (!preview || !targetSenderId) {
      return "";
    }
    return preview.sender_stats[targetSenderId]?.display_name ?? targetSenderId;
  }

  function clearMessages() {
    setErrorMessage(null);
    setStatusMessage(null);
  }

  const senderRows = preview ? Object.values(preview.sender_stats) : [];

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">Import</h1>
        <p className="page-description">Preview exported chat JSON, inspect sender statistics, then choose the authorized target persona.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Chat JSON</CardTitle>
        </CardHeader>
        <CardContent className="form-grid">
          <Label>
            <span>JSON</span>
            <Textarea
              className="code-textarea"
              value={jsonText}
              onChange={(event) => setJsonText(event.target.value)}
              placeholder='{"conversation_id":"chat-1","messages":[]}'
            />
          </Label>

          <div className="field-grid">
            <span id="import-file-label" className="ui-label">
              Import file
            </span>
            <div className="dropzone">
              <Upload size={32} aria-hidden="true" />
              <div>
                <strong>Drop JSON export here</strong>
                <p className="status-text">or click to choose a local wx-cli JSON file.</p>
              </div>
              <input aria-labelledby="import-file-label" type="file" accept=".json" onChange={handleFile} />
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="button-row">
        <Button type="button" variant="outline" onClick={handlePreview}>
          <Eye size={16} aria-hidden="true" />
          Preview
        </Button>
        <Button type="button" onClick={handleCommit}>
          <Upload size={16} aria-hidden="true" />
          Commit
        </Button>
      </div>

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}

      {preview ? (
        <Card aria-label="Import preview">
          <CardHeader>
            <CardTitle>Sender Stats</CardTitle>
          </CardHeader>
          <CardContent className="form-grid">
            <div className="button-row">
              <Badge variant="secondary">{preview.total_messages} messages</Badge>
              {Object.entries(preview.message_type_stats).map(([type, count]) => (
                <Badge key={type} variant="outline">
                  {type}: {count}
                </Badge>
              ))}
            </div>
            <RadioGroup aria-label="Target sender">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead scope="col">Target</TableHead>
                    <TableHead scope="col">Sender</TableHead>
                    <TableHead scope="col">Messages</TableHead>
                    <TableHead scope="col">Aliases</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {senderRows.map((sender) => (
                    <TableRow key={sender.sender_id}>
                      <TableCell>
                        <RadioGroupItem
                          aria-label={`Select ${sender.display_name}`}
                          name="target-sender"
                          checked={targetSenderId === sender.sender_id}
                          onChange={() => {
                            setTargetSenderId(sender.sender_id);
                            setPersonaDisplayName(sender.display_name);
                          }}
                        />
                      </TableCell>
                      <TableCell>{sender.display_name}</TableCell>
                      <TableCell>{sender.message_count}</TableCell>
                      <TableCell>{sender.aliases.join(", ") || "None"}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </RadioGroup>

            <div className="two-column-grid">
              <Label>
                <span>Persona display name</span>
                <Input value={personaDisplayName} onChange={(event) => setPersonaDisplayName(event.target.value)} />
              </Label>
              <Label>
                <span>Authorization note</span>
                <Input
                  value={authorizationNote}
                  onChange={(event) => setAuthorizationNote(event.target.value)}
                  placeholder="Authorized by the target person"
                />
              </Label>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {commitResult ? (
        <Card aria-label="Import result">
          <CardHeader>
            <CardTitle>Import Result</CardTitle>
          </CardHeader>
          <CardContent className="section-grid">
          <dl className="summary-list">
            <div>
              <dt>Status</dt>
              <dd>{commitResult.status}</dd>
            </div>
            <div>
              <dt>Inserted messages</dt>
              <dd>Inserted messages: {commitResult.inserted_messages}</dd>
            </div>
            <div>
              <dt>Skipped duplicates</dt>
              <dd>{commitResult.skipped_duplicates}</dd>
            </div>
          </dl>
          <a className="inline-link" href={`/api/imports/${commitResult.import_job_id}/messages.jsonl`}>
            <Download size={16} aria-hidden="true" />
            Export JSONL
          </a>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function commitStatusMessage(result: ImportCommitResult) {
  const inserted = `${result.inserted_messages} new ${pluralize("message", result.inserted_messages)}`;
  if (result.skipped_duplicates > 0) {
    return `Imported ${inserted}; skipped ${result.skipped_duplicates} duplicate ${pluralize("message", result.skipped_duplicates)}.`;
  }
  return `Imported ${inserted}.`;
}

function pluralize(word: string, count: number) {
  return count === 1 ? word : `${word}s`;
}
