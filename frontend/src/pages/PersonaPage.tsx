import { Check, Pencil, Plus, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ApiError,
  createPersona,
  deletePersonaById,
  getStyleProfile,
  listPersonaAliases,
  listPersonas,
  updatePersona,
  type DeletionResult,
  type PersonaAliasView,
  type PersonaCreateInput,
  type PersonaUpdateInput,
  type PersonaView,
  type StyleProfile
} from "../api/client";
import { PersonaImportSection } from "./PersonaImportSection";

type PersonaPageApi = {
  listPersonas: () => Promise<{ personas: PersonaView[] }>;
  createPersona: (input: PersonaCreateInput) => Promise<{ persona_id: string }>;
  updatePersona: (personaId: string, input: PersonaUpdateInput) => Promise<PersonaView | void>;
  deletePersonaById: (personaId: string) => Promise<DeletionResult>;
  listPersonaAliases: (personaId: string) => Promise<{ aliases: PersonaAliasView[] }>;
  getStyleProfile: (personaId: string) => Promise<StyleProfile | null>;
};

const realApi: PersonaPageApi = {
  listPersonas,
  createPersona,
  updatePersona,
  deletePersonaById,
  listPersonaAliases,
  getStyleProfile
};

type PersonaPageProps = {
  api?: PersonaPageApi;
};

type DeleteTarget = PersonaView | null;

export function PersonaPage({ api = realApi }: PersonaPageProps) {
  const [personas, setPersonas] = useState<PersonaView[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [aliases, setAliases] = useState<PersonaAliasView[]>([]);
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [newLabel, setNewLabel] = useState("");
  const [newDisplayName, setNewDisplayName] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [styleProfile, setStyleProfile] = useState<StyleProfile | null>(null);
  const [styleProfileMissing, setStyleProfileMissing] = useState(false);
  const [styleProfileRefreshToken, setStyleProfileRefreshToken] = useState(0);

  useEffect(() => {
    void refreshPersonas();
  }, []);

  const selectedPersona = useMemo(
    () => personas.find((persona) => persona.id === selectedId) ?? personas[0] ?? null,
    [personas, selectedId]
  );

  useEffect(() => {
    if (!selectedPersona) {
      setAliases([]);
      return;
    }
    api
      .listPersonaAliases(selectedPersona.id)
      .then((result) => setAliases(result.aliases))
      .catch(() => setAliases([]));
  }, [api, selectedPersona?.id]);

  useEffect(() => {
    if (!selectedPersona) {
      setStyleProfile(null);
      setStyleProfileMissing(true);
      return;
    }
    let cancelled = false;
    setStyleProfileMissing(false);
    api
      .getStyleProfile(selectedPersona.id)
      .then((profile) => {
        if (!cancelled) {
          setStyleProfile(profile);
          setStyleProfileMissing(profile === null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStyleProfile(null);
          setStyleProfileMissing(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [api, selectedPersona?.id, styleProfileRefreshToken]);

  async function refreshPersonas(nextSelectedId?: string | null) {
    try {
      const result = await api.listPersonas();
      setPersonas(result.personas);
      setSelectedId(nextSelectedId ?? result.personas[0]?.id ?? null);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : "加载人物画像失败。");
    }
  }

  async function handleCreate() {
    clearMessages();
    const trimmedLabel = newLabel.trim();
    const trimmedDisplayName = newDisplayName.trim();
    if (!trimmedLabel || !trimmedDisplayName) {
      setErrorMessage("请填写人物标签和显示名称。");
      return;
    }
    try {
      const result = await api.createPersona({
        label: trimmedLabel,
        display_name: trimmedDisplayName
      });
      setNewLabel("");
      setNewDisplayName("");
      setCreateDialogOpen(false);
      setStatusMessage("人物画像已创建。");
      await refreshPersonas(result.persona_id);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : "创建人物画像失败。");
    }
  }

  function beginRename(persona: PersonaView) {
    clearMessages();
    setEditingId(persona.id);
    setRenameValue(persona.display_name);
  }

  async function handleRename(persona: PersonaView) {
    clearMessages();
    const trimmedName = renameValue.trim();
    if (!trimmedName) {
      setErrorMessage("画像名称不能为空。");
      return;
    }
    try {
      await api.updatePersona(persona.id, { display_name: trimmedName });
      setEditingId(null);
      setRenameValue("");
      setStatusMessage("人物画像已重命名。");
      await refreshPersonas(persona.id);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : "重命名人物画像失败。");
    }
  }

  async function handleDelete() {
    clearMessages();
    if (!deleteTarget) {
      return;
    }
    try {
      await api.deletePersonaById(deleteTarget.id);
      setDeleteTarget(null);
      setStatusMessage("人物画像已删除。");
      await refreshPersonas(null);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : "删除人物画像失败。");
    }
  }

  function clearMessages() {
    setErrorMessage(null);
    setStatusMessage(null);
  }

  function openCreateDialog() {
    clearMessages();
    setCreateDialogOpen(true);
  }

  return (
    <div className="page persona-page-container" data-testid="persona-page-container">
      {errorMessage ? (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage}</AlertDescription>
        </Alert>
      ) : null}
      {statusMessage ? (
        <Alert>
          <AlertDescription>{statusMessage}</AlertDescription>
        </Alert>
      ) : null}

      <div className="persona-panels-grid">
        <div className="persona-left-column" data-testid="persona-left-column">
          <Card className="persona-list-panel" data-testid="persona-list-panel">
            <CardHeader className="persona-list-header">
              <CardTitle>人物画像管理</CardTitle>
              <Button type="button" variant="default" onClick={openCreateDialog}>
                <Plus size={16} aria-hidden="true" />
                添加画像
              </Button>
            </CardHeader>
            <CardContent>
              <div className="persona-list">
                {personas.map((persona) => {
                  const isEditing = editingId === persona.id;
                  const isSelected = selectedPersona?.id === persona.id;
                  return (
                    <div
                      key={persona.id}
                      className="persona-list-item"
                      data-testid={`persona-list-item-${persona.id}`}
                      data-selected={isSelected ? "true" : "false"}
                      onClick={() => setSelectedId(persona.id)}
                    >
                      <div className="persona-list-main">
                        {isEditing ? (
                          <Label className="persona-rename-field" onClick={(event) => event.stopPropagation()}>
                            <span>新的画像名称</span>
                            <Input value={renameValue} onChange={(event) => setRenameValue(event.target.value)} />
                          </Label>
                        ) : (
                          <>
                            <strong>{persona.display_name}</strong>
                            <span>{persona.label}</span>
                          </>
                        )}
                        <div className="persona-meta">
                          <Badge variant="secondary">消息 {persona.message_count}</Badge>
                          <Badge variant="secondary">知识 {persona.source_count}</Badge>
                          <Badge variant="outline">别名 {persona.alias_count}</Badge>
                        </div>
                      </div>
                      <div className="persona-list-actions" onClick={(event) => event.stopPropagation()}>
                        {isEditing ? (
                          <>
                            <Button type="button" variant="default" size="sm" onClick={() => handleRename(persona)}>
                              <Check size={14} aria-hidden="true" />
                              保存重命名
                            </Button>
                            <Button type="button" variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                              <X size={14} aria-hidden="true" />
                              取消
                            </Button>
                          </>
                        ) : (
                          <>
                            <Button type="button" variant="outline" size="sm" onClick={() => beginRename(persona)}>
                              <Pencil size={14} aria-hidden="true" />
                              重命名画像
                            </Button>
                            <Button type="button" variant="destructive" size="sm" onClick={() => setDeleteTarget(persona)}>
                              <Trash2 size={14} aria-hidden="true" />
                              删除画像
                            </Button>
                          </>
                        )}
                      </div>
                    </div>
                  );
                })}
                {personas.length === 0 ? <p className="muted">暂无人物画像，请先添加画像。</p> : null}
              </div>
            </CardContent>
          </Card>

          <Card className="persona-import-panel" data-testid="persona-import-panel">
            <CardHeader>
              <CardTitle>聊天记录导入</CardTitle>
            </CardHeader>
            <CardContent>
              <PersonaImportSection
                selectedPersonaId={selectedPersona?.id ?? null}
                selectedPersonaName={selectedPersona?.display_name ?? null}
                onImportCommitted={() => setStyleProfileRefreshToken((token) => token + 1)}
              />
            </CardContent>
          </Card>
        </div>

        <LanguageTraitsPanel
          persona={selectedPersona}
          profile={styleProfile}
          missing={styleProfileMissing}
        />
      </div>

      {aliases.length > 0 ? (
        <div className="sr-only">
          {aliases.map((alias) => (
            <span key={alias.id}>{alias.alias_value}</span>
          ))}
        </div>
      ) : null}

      {createDialogOpen ? (
        <div className="dialog-backdrop">
          <div role="dialog" aria-modal="true" aria-labelledby="create-persona-title" className="confirm-dialog">
            <div className="field-grid">
              <h2 id="create-persona-title">添加画像</h2>
              <Label>
                <span>人物标签</span>
                <Input value={newLabel} onChange={(event) => setNewLabel(event.target.value)} />
              </Label>
              <Label>
                <span>显示名称</span>
                <Input value={newDisplayName} onChange={(event) => setNewDisplayName(event.target.value)} />
              </Label>
            </div>
            <div className="dialog-actions">
              <Button type="button" variant="outline" onClick={() => setCreateDialogOpen(false)}>
                取消
              </Button>
              <Button type="button" onClick={handleCreate}>
                <Plus size={16} aria-hidden="true" />
                确认添加
              </Button>
            </div>
          </div>
        </div>
      ) : null}

      {deleteTarget ? (
        <div className="dialog-backdrop">
          <div role="dialog" aria-modal="true" aria-labelledby="delete-persona-title" className="confirm-dialog">
            <div className="field-grid">
              <h2 id="delete-persona-title">确认删除画像</h2>
              <p>你将删除 {deleteTarget.display_name}。</p>
              <p>删除后会移除该人物的别名、聊天记录、知识来源和相关对话数据。</p>
              <div className="inline-flex gap-2">
                <Badge variant="secondary">别名 {deleteTarget.alias_count}</Badge>
                <Badge variant="secondary">消息 {deleteTarget.message_count}</Badge>
                <Badge variant="secondary">知识来源 {deleteTarget.source_count}</Badge>
              </div>
            </div>
            <div className="dialog-actions">
              <Button type="button" variant="outline" onClick={() => setDeleteTarget(null)}>
                取消
              </Button>
              <Button type="button" variant="destructive" onClick={handleDelete}>
                <Trash2 size={16} aria-hidden="true" />
                确认删除 {deleteTarget.display_name}
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}


function LanguageTraitsPanel({
  persona,
  profile,
  missing
}: {
  persona: PersonaView | null;
  profile: StyleProfile | null;
  missing: boolean;
}) {
  return (
    <Card className="persona-language-panel" data-testid="persona-language-panel">
      <CardHeader>
        <CardTitle>语言特征</CardTitle>
      </CardHeader>
      <CardContent>
        {!persona ? (
          <div className="empty-state">
            <p>请先选择人物画像。</p>
          </div>
        ) : missing || !profile ? (
          <div className="empty-state">
            <p>暂无语言特征</p>
            <p className="muted">导入聊天记录并重建风格画像后，这里会显示语言习惯、标点和样例。</p>
          </div>
        ) : (
          <div className="language-traits-grid">
            <div className="language-metric-grid">
              <Metric label="消息数" value={`${profile.message_count}`} />
              <Metric label="平均回复长度" value={`${profile.average_length}`} />
              <Metric label="短回复比例" value={`${Math.round(profile.short_reply_ratio * 100)}%`} />
            </div>
            <TokenSection title="常用表达" values={profile.common_expressions} />
            <TokenSection title="常见句尾" values={profile.common_endings} />
            <KeyValueSection title="标点习惯" values={profile.punctuation} />
            <TokenSection title="高频重复短语" values={profile.top_repeated_phrases} />
            <TokenSection title="拒绝/边界表达" values={profile.refusal_examples} />
            <div className="language-example-list">
              <h3>风格样例</h3>
              {profile.examples.length === 0 ? <p className="muted">暂无样例。</p> : null}
              {profile.examples.slice(0, 6).map((example) => (
                <blockquote key={example.id}>{example.content}</blockquote>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}


function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="language-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}


function TokenSection({ title, values }: { title: string; values: string[] }) {
  return (
    <section className="language-section">
      <h3>{title}</h3>
      {values.length === 0 ? <p className="muted">暂无。</p> : null}
      <div className="token-list">
        {values.map((value) => (
          <Badge key={value} variant="secondary">{value}</Badge>
        ))}
      </div>
    </section>
  );
}


function KeyValueSection({ title, values }: { title: string; values: Record<string, number> }) {
  const entries = Object.entries(values);
  return (
    <section className="language-section">
      <h3>{title}</h3>
      {entries.length === 0 ? <p className="muted">暂无。</p> : null}
      <div className="token-list">
        {entries.map(([mark, count]) => (
          <Badge key={mark} variant="outline">{mark} x {count}</Badge>
        ))}
      </div>
    </section>
  );
}
