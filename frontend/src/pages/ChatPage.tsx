import { RefreshCw, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  createChatSession,
  getRetrievalStatus,
  ApiError,
  rebuildRetrievalIndex,
  sendChatMessage,
  type ChatAnswer,
  type ChatContextMode,
  type Citation
} from "../api/client";

type RetrievalStatus = { needs_rebuild: boolean; embedding_model?: string; message?: string };

type ChatPageApi = {
  getRetrievalStatus: () => Promise<RetrievalStatus>;
  rebuildRetrievalIndex: () => Promise<{ indexed_count: number; embedding_model: string }>;
  createChatSession: (title: string) => Promise<{ session_id: string }>;
  sendChatMessage: (
    sessionId: string,
    content: string,
    contextMode?: ChatContextMode,
    retrievalLimit?: number,
    historyLimit?: number
  ) => Promise<ChatAnswer>;
};

const realApi: ChatPageApi = {
  getRetrievalStatus,
  rebuildRetrievalIndex,
  createChatSession,
  sendChatMessage
};

const contextDefaults: Record<ChatContextMode, { retrievalLimit: number; historyLimit: number }> = {
  privacy: { retrievalLimit: 6, historyLimit: 6 },
  enhanced: { retrievalLimit: 20, historyLimit: 12 }
};

type ChatPageProps = {
  api?: ChatPageApi;
};

type ChatTurn =
  | { id: string; role: "user"; content: string }
  | { id: string; role: "assistant"; content: string; citations: Citation[]; model: string };

export function ChatPage({ api = realApi }: ChatPageProps) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [retrievalStatus, setRetrievalStatus] = useState<RetrievalStatus | null>(null);
  const [message, setMessage] = useState("");
  const [contextMode, setContextMode] = useState<ChatContextMode>("privacy");
  const [retrievalLimit, setRetrievalLimit] = useState(String(contextDefaults.privacy.retrievalLimit));
  const [historyLimit, setHistoryLimit] = useState(String(contextDefaults.privacy.historyLimit));
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [expandedSources, setExpandedSources] = useState<Record<string, boolean>>({});
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getRetrievalStatus()
      .then((status) => {
        if (!cancelled) {
          setRetrievalStatus(status);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setErrorMessage("Build the retrieval index before chatting.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [api]);

  async function handleRebuildIndex() {
    clearMessages();
    const result = await api.rebuildRetrievalIndex();
    setRetrievalStatus({ needs_rebuild: false, embedding_model: result.embedding_model });
    setStatusMessage(`Indexed ${result.indexed_count} items.`);
  }

  async function handleSend() {
    const trimmed = message.trim();
    if (!trimmed) {
      return;
    }
    clearMessages();
    try {
      const nextSessionId = sessionId ?? (await api.createChatSession("PersonaForge chat")).session_id;
      setSessionId(nextSessionId);
      const userTurn: ChatTurn = { id: `user-${Date.now()}`, role: "user", content: trimmed };
      setTurns((current) => [...current, userTurn]);
      setMessage("");

      const answer = await api.sendChatMessage(
        nextSessionId,
        trimmed,
        contextMode,
        clampCount(numberFromInput(retrievalLimit, contextDefaults[contextMode].retrievalLimit), 1, 100),
        clampCount(numberFromInput(historyLimit, contextDefaults[contextMode].historyLimit), 0, 60)
      );
      const assistantId = `assistant-${Date.now()}`;
      setTurns((current) => [
        ...current,
        {
          id: assistantId,
          role: "assistant",
          content: answer.answer,
          citations: answer.citations,
          model: answer.model_metadata.model ?? answer.model_metadata.provider_type
        }
      ]);
    } catch (error) {
      setErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Configure an active provider before chatting."
      );
    }
  }

  function clearMessages() {
    setErrorMessage(null);
    setStatusMessage(null);
  }

  function handleContextModeChange(nextMode: ChatContextMode) {
    setContextMode(nextMode);
    setRetrievalLimit(String(contextDefaults[nextMode].retrievalLimit));
    setHistoryLimit(String(contextDefaults[nextMode].historyLimit));
  }

  const retrievalMessage = retrievalStatus?.message ?? retrievalStatus?.embedding_model ?? "Retrieval status unavailable.";

  return (
    <div className="page chat-panel">
      <div className="page-header">
        <h1 className="page-title">Chat</h1>
        <p className="page-description">Talk with the authorized persona model while keeping retrieval status and sources inspectable.</p>
      </div>

      <Alert className="boundary-alert">
        <AlertDescription>这是 AI 模拟，不是真实本人。</AlertDescription>
      </Alert>

      {retrievalStatus && !retrievalStatus.needs_rebuild ? (
        <p className="status-text">Retrieval ready: {retrievalStatus.embedding_model ?? "active provider"}</p>
      ) : null}

      {retrievalStatus?.needs_rebuild ? (
        <Alert>
          <AlertDescription>{retrievalMessage}</AlertDescription>
        </Alert>
      ) : null}

      <Accordion>
        <AccordionItem value="retrieval">
          <AccordionTrigger>View Retrieval Status</AccordionTrigger>
          <AccordionContent>
            <p className="status-text">{retrievalMessage}</p>
          </AccordionContent>
        </AccordionItem>
      </Accordion>

      {retrievalStatus?.needs_rebuild ? (
        <div className="button-row">
          <Button type="button" variant="outline" onClick={handleRebuildIndex}>
            <RefreshCw size={16} aria-hidden="true" />
            Rebuild Index
          </Button>
        </div>
      ) : null}

      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}

      <div className="conversation" aria-label="Conversation">
        {turns.map((turn) =>
          turn.role === "user" ? (
            <div className="chat-turn chat-user" key={turn.id}>
              {turn.content}
            </div>
          ) : (
            <article className="chat-turn chat-assistant" key={turn.id}>
              <p>{turn.content}</p>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="mt-2 text-xs"
                onClick={() =>
                  setExpandedSources((current) => ({
                    ...current,
                    [turn.id]: !current[turn.id]
                  }))
                }
              >
                Sources
              </Button>
              {expandedSources[turn.id] ? <SourceList citations={turn.citations} /> : null}
            </article>
          )
        )}
      </div>

      <Accordion>
        <AccordionItem value="context">
          <AccordionTrigger>Context Settings</AccordionTrigger>
          <AccordionContent>
            <fieldset className="context-mode" aria-label="Context mode">
              <legend className="sr-only">Context mode</legend>
              <Label>
                <input
                  type="radio"
                  name="context-mode"
                  value="privacy"
                  checked={contextMode === "privacy"}
                  onChange={() => handleContextModeChange("privacy")}
                />
                Privacy
              </Label>
              <Label>
                <input
                  type="radio"
                  name="context-mode"
                  value="enhanced"
                  checked={contextMode === "enhanced"}
                  onChange={() => handleContextModeChange("enhanced")}
                />
                Enhanced
              </Label>
              <div className="context-count-grid">
                <Label>
                  <span>Retrieved snippets</span>
                  <Input
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={100}
                    value={retrievalLimit}
                    onChange={(event) => setRetrievalLimit(event.target.value)}
                  />
                </Label>
                <Label>
                  <span>Recent turns</span>
                  <Input
                    type="number"
                    inputMode="numeric"
                    min={0}
                    max={60}
                    value={historyLimit}
                    onChange={(event) => setHistoryLimit(event.target.value)}
                  />
                </Label>
              </div>
            </fieldset>
          </AccordionContent>
        </AccordionItem>
      </Accordion>

      <div className="composer">
        <Label className="composer-field">
          <span>Message</span>
          <Textarea value={message} onChange={(event) => setMessage(event.target.value)} />
          <Button type="button" size="icon" className="composer-send" aria-label="Send" onClick={handleSend}>
            <Send size={16} aria-hidden="true" />
          </Button>
        </Label>
      </div>
    </div>
  );
}

function numberFromInput(value: string, fallback: number): number {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function clampCount(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function SourceList({ citations }: { citations: Citation[] }) {
  const wiki = citations.filter((citation) => citation.source_table.includes("wiki"));
  const style = citations.filter((citation) => citation.source_table.includes("style"));
  return (
    <div className="sources">
      <CitationGroup title="Wiki" citations={wiki} />
      <CitationGroup title="Style" citations={style} />
    </div>
  );
}

function CitationGroup({ title, citations }: { title: string; citations: Citation[] }) {
  return (
    <Card>
      <CardContent>
        <h3>{title}</h3>
        {citations.length === 0 ? <p className="muted">No sources.</p> : null}
        <ul className="citation-list">
          {citations.map((citation) => (
            <li key={`${citation.source_table}:${citation.source_id}:${citation.quote ?? ""}`}>
              {citation.quote ?? citation.title ?? citation.source_id}
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
