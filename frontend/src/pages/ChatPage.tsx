import { RefreshCw, Send, SlidersHorizontal } from "lucide-react";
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
  listPersonas,
  rebuildRetrievalIndex,
  sendChatMessage,
  type ChatAnswer,
  type ChatContextMode,
  type Citation,
  type KnowledgeScope,
  type PersonaView
} from "../api/client";

type RetrievalStatus = { needs_rebuild: boolean; embedding_model?: string; message?: string };

type ChatPageApi = {
  listPersonas: () => Promise<{ personas: PersonaView[] }>;
  getRetrievalStatus: (personaId?: string) => Promise<RetrievalStatus>;
  rebuildRetrievalIndex: (personaId?: string) => Promise<{ indexed_count: number; embedding_model: string }>;
  createChatSession: (
    personaId: string,
    title: string,
    knowledgeScope: KnowledgeScope
  ) => Promise<{ session_id: string; knowledge_scope: KnowledgeScope }>;
  sendChatMessage: (
    sessionId: string,
    content: string,
    knowledgeScope?: KnowledgeScope,
    contextMode?: ChatContextMode,
    retrievalLimit?: number,
    historyLimit?: number
  ) => Promise<ChatAnswer>;
};

const realApi: ChatPageApi = {
  listPersonas,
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
  const [personas, setPersonas] = useState<PersonaView[]>([]);
  const [selectedPersonaId, setSelectedPersonaId] = useState("");
  const [knowledgeScope, setKnowledgeScope] = useState<KnowledgeScope>("personal");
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
      .listPersonas()
      .then((result) => {
        if (!cancelled) {
          setPersonas(result.personas);
          setSelectedPersonaId(result.personas[0]?.id ?? "");
        }
      })
      .catch(() => {
        if (!cancelled) {
          setErrorMessage("请先创建人物画像。");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [api]);

  useEffect(() => {
    if (!selectedPersonaId) {
      setRetrievalStatus(null);
      return;
    }
    let cancelled = false;
    api
      .getRetrievalStatus(selectedPersonaId)
      .then((status) => {
        if (!cancelled) {
          setRetrievalStatus(status);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setErrorMessage("请先构建检索索引。");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [api, selectedPersonaId]);

  async function handleRebuildIndex() {
    if (!selectedPersonaId) {
      return;
    }
    clearMessages();
    const result = await api.rebuildRetrievalIndex(selectedPersonaId);
    setRetrievalStatus({ needs_rebuild: false, embedding_model: result.embedding_model });
    setStatusMessage(`已索引 ${result.indexed_count} 条内容。`);
  }

  async function handleSend() {
    const trimmed = message.trim();
    if (!trimmed || !selectedPersonaId) {
      return;
    }
    clearMessages();
    try {
      const nextSessionId =
        sessionId ?? (await api.createChatSession(selectedPersonaId, "默认会话", knowledgeScope)).session_id;
      setSessionId(nextSessionId);
      const userTurn: ChatTurn = { id: `user-${Date.now()}`, role: "user", content: trimmed };
      setTurns((current) => [...current, userTurn]);
      setMessage("");

      const answer = await api.sendChatMessage(
        nextSessionId,
        trimmed,
        knowledgeScope,
        contextMode,
        clampCount(numberFromInput(retrievalLimit, contextDefaults[contextMode].retrievalLimit), 1, 100),
        clampCount(numberFromInput(historyLimit, contextDefaults[contextMode].historyLimit), 0, 60)
      );
      setRetrievalStatus({
        needs_rebuild: Boolean(answer.model_metadata.needs_rebuild),
        embedding_model: answer.model_metadata.embedding_model ?? retrievalStatus?.embedding_model,
        message: formatRetrievalUseMessage(answer.model_metadata)
      });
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
          : "请先完成模型服务配置。"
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
      <div className="chat-header">
        <div className="page-header">
          <h1 className="page-title">聊天</h1>
          <span className="chat-simulation-chip">AI 模拟，不是真实本人</span>
        </div>

        {retrievalStatus?.needs_rebuild ? (
          <Alert>
            <AlertDescription>{retrievalMessage}</AlertDescription>
          </Alert>
        ) : null}

        {errorMessage ? (
          <Alert variant="destructive">
            <AlertDescription>{errorMessage}</AlertDescription>
          </Alert>
        ) : null}
        {statusMessage ? <p className="status-text status-success">{statusMessage}</p> : null}
      </div>

      <div className="chat-messages-area" aria-label="对话">
        {turns.map((turn) =>
          turn.role === "user" ? (
            <div className="chat-turn chat-turn-user" key={turn.id}>
              <div className="chat-turn-avatar" aria-hidden="true">
                你
              </div>
              <div className="chat-turn-body">
                <p className="chat-turn-author">你</p>
                <p className="chat-turn-text">{turn.content}</p>
              </div>
            </div>
          ) : (
            <article className="chat-turn chat-turn-assistant" key={turn.id}>
              <div className="chat-turn-avatar" aria-hidden="true">
                AI
              </div>
              <div className="chat-turn-body">
                <p className="chat-turn-author">AI</p>
                <p className="chat-turn-text">{turn.content}</p>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="chat-source-toggle"
                  onClick={() =>
                    setExpandedSources((current) => ({
                      ...current,
                      [turn.id]: !current[turn.id]
                    }))
                  }
                >
                  来源
                </Button>
                {expandedSources[turn.id] ? <SourceList citations={turn.citations} /> : null}
              </div>
            </article>
          )
        )}
      </div>

      <div className="composer-container">
        <div className="composer">
          <Label className="composer-field">
            <span className="sr-only">输入消息</span>
            <Textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="输入消息..."
            />
            <Button type="button" size="icon" className="composer-send" aria-label="发送" onClick={handleSend}>
              <Send size={16} aria-hidden="true" />
            </Button>
          </Label>
          <div className="composer-toolbar" aria-label="聊天设置">
            <div className="composer-toolbar-group">
              <Label className="composer-control composer-control-persona">
                <span className="sr-only">当前人物</span>
                <select
                  className="composer-select"
                  aria-label="当前人物"
                  value={selectedPersonaId}
                  onChange={(event) => setSelectedPersonaId(event.target.value)}
                >
                  {personas.map((persona) => (
                    <option key={persona.id} value={persona.id}>
                      {persona.display_name}
                    </option>
                  ))}
                </select>
              </Label>

              <Label className="composer-control composer-control-scope">
                <span className="sr-only">知识范围</span>
                <select
                  className="composer-select"
                  aria-label="知识范围"
                  value={knowledgeScope}
                  onChange={(event) => setKnowledgeScope(event.target.value as KnowledgeScope)}
                >
                  <option value="personal">仅个人知识库</option>
                  <option value="personal_shared">个人 + 共享知识库</option>
                </select>
              </Label>

              {retrievalStatus?.message ? (
                <span className="composer-control composer-control-status" title={retrievalMessage}>
                  {retrievalStatus.message}
                </span>
              ) : null}

              <span className="composer-control composer-control-status" title={retrievalMessage}>
                {retrievalStatus?.needs_rebuild ? "需重建索引" : retrievalStatus?.embedding_model ?? "检索状态"}
              </span>

              {retrievalStatus?.needs_rebuild ? (
                <Button type="button" variant="ghost" size="sm" className="composer-tool-button" onClick={handleRebuildIndex}>
                  <RefreshCw size={15} aria-hidden="true" />
                  重建
                </Button>
              ) : null}
            </div>

            <div className="composer-toolbar-group composer-toolbar-actions">
              <Accordion className="composer-context-settings">
                <AccordionItem value="context">
                  <AccordionTrigger>
                    <SlidersHorizontal size={15} aria-hidden="true" />
                    上下文设置
                  </AccordionTrigger>
                  <AccordionContent>
                    <fieldset className="context-mode" aria-label="Context mode">
                      <legend className="sr-only">上下文模式</legend>
                      <Label>
                        <input
                          type="radio"
                          name="context-mode"
                          value="privacy"
                          checked={contextMode === "privacy"}
                          onChange={() => handleContextModeChange("privacy")}
                        />
                        隐私优先
                      </Label>
                      <Label>
                        <input
                          type="radio"
                          name="context-mode"
                          value="enhanced"
                          checked={contextMode === "enhanced"}
                          onChange={() => handleContextModeChange("enhanced")}
                        />
                        增强上下文
                      </Label>
                      <div className="context-count-grid">
                        <Label>
                          <span>检索片段数</span>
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
                          <span>最近轮次</span>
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
            </div>
          </div>
        </div>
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

function formatRetrievalUseMessage(metadata: ChatAnswer["model_metadata"]): string {
  const model = metadata.embedding_model ?? "检索";
  if (metadata.retrieval_mode === "vector") {
    return `${model} 已参与`;
  }
  if (metadata.retrieval_mode === "fallback_sql") {
    return "本次使用降级检索";
  }
  if (metadata.needs_rebuild) {
    return "索引需重建";
  }
  return "未使用检索";
}

function SourceList({ citations }: { citations: Citation[] }) {
  const personal = citations.filter((citation) => (citation.scope ?? "personal") === "personal");
  const shared = citations.filter((citation) => citation.scope === "shared");
  const style = citations.filter((citation) => citation.scope === "style" || citation.source_table.includes("style"));
  return (
    <div className="sources">
      <CitationGroup title="个人知识" citations={personal} />
      <CitationGroup title="共享知识" citations={shared} />
      <CitationGroup title="风格样例" citations={style} />
    </div>
  );
}

function CitationGroup({ title, citations }: { title: string; citations: Citation[] }) {
  return (
    <Card>
      <CardContent>
        <h3>{title}</h3>
        {citations.length === 0 ? <p className="muted">暂无来源。</p> : null}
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
