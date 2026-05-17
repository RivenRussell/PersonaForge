import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { KnowledgeGraph } from "../components/KnowledgeGraph";
import {
  compileKnowledgeSource,
  createKnowledgeSource,
  getKnowledgeGraph,
  listKnowledgeClaims,
  listKnowledgeSources,
  listPersonas,
  updateKnowledgeClaim,
  type KnowledgeClaimView,
  type KnowledgeGraphPayload,
  type KnowledgeSourceInput,
  type KnowledgeSourceView,
  type PersonaView
} from "../api/client";

type KnowledgePageApi = {
  listPersonas: () => Promise<{ personas: PersonaView[] }>;
  listKnowledgeSources: (personaId: string) => Promise<{ sources: KnowledgeSourceView[] }>;
  listKnowledgeClaims: (personaId: string) => Promise<{ claims: KnowledgeClaimView[] }>;
  getKnowledgeGraph: (personaId: string) => Promise<KnowledgeGraphPayload>;
  createKnowledgeSource?: (input: KnowledgeSourceInput) => Promise<{ source_id: string }>;
  compileKnowledgeSource?: (
    personaId: string,
    sourceId: string
  ) => Promise<{ created_claim_count: number; skipped_duplicate_count?: number }>;
  updateKnowledgeClaim?: (
    claimId: string,
    input: { persona_id: string; status: KnowledgeClaimView["status"] }
  ) => Promise<void>;
};

const realApi: KnowledgePageApi = {
  listPersonas,
  listKnowledgeSources,
  listKnowledgeClaims,
  getKnowledgeGraph,
  createKnowledgeSource,
  compileKnowledgeSource,
  updateKnowledgeClaim
};

const tabs = ["来源库", "断言库", "审核队列", "知识图谱", "编译记录"] as const;

type KnowledgeTab = (typeof tabs)[number];

type KnowledgePageProps = {
  api?: KnowledgePageApi;
};

export function KnowledgePage({ api = realApi }: KnowledgePageProps) {
  const [personas, setPersonas] = useState<PersonaView[]>([]);
  const [selectedPersonaId, setSelectedPersonaId] = useState("");
  const [activeTab, setActiveTab] = useState<KnowledgeTab>("来源库");
  const [sources, setSources] = useState<KnowledgeSourceView[]>([]);
  const [claims, setClaims] = useState<KnowledgeClaimView[]>([]);
  const [graph, setGraph] = useState<KnowledgeGraphPayload | null>(null);
  const [visibility, setVisibility] = useState<"private" | "shared">("private");
  const [knowledgeContent, setKnowledgeContent] = useState("");

  useEffect(() => {
    api.listPersonas().then((result) => {
      setPersonas(result.personas);
      setSelectedPersonaId(result.personas[0]?.id ?? "");
    });
  }, [api]);

  useEffect(() => {
    if (!selectedPersonaId) {
      setSources([]);
      setClaims([]);
      setGraph(null);
      return;
    }
    api.listKnowledgeSources(selectedPersonaId).then((result) => setSources(result.sources));
    api.listKnowledgeClaims(selectedPersonaId).then((result) => setClaims(result.claims));
    api.getKnowledgeGraph(selectedPersonaId).then((result) => setGraph(result));
  }, [api, selectedPersonaId]);

  async function refreshKnowledge(personaId: string) {
    const [sourceResult, claimResult, graphResult] = await Promise.all([
      api.listKnowledgeSources(personaId),
      api.listKnowledgeClaims(personaId),
      api.getKnowledgeGraph(personaId)
    ]);
    setSources(sourceResult.sources);
    setClaims(claimResult.claims);
    setGraph(graphResult);
  }

  async function handleAddSource() {
    if (!selectedPersonaId || !knowledgeContent.trim() || !api.createKnowledgeSource) {
      return;
    }
    const result = await api.createKnowledgeSource({
      persona_id: selectedPersonaId,
      source_kind: "manual",
      visibility,
      content: knowledgeContent.trim()
    });
    if (api.compileKnowledgeSource) {
      await api.compileKnowledgeSource(selectedPersonaId, result.source_id);
    }
    setKnowledgeContent("");
    setActiveTab("断言库");
    await refreshKnowledge(selectedPersonaId);
  }

  async function handleClaimStatus(claimId: string, status: KnowledgeClaimView["status"]) {
    if (!selectedPersonaId || !api.updateKnowledgeClaim) {
      return;
    }
    await api.updateKnowledgeClaim(claimId, { persona_id: selectedPersonaId, status });
    await refreshKnowledge(selectedPersonaId);
  }

  const selectedPersona = personas.find((persona) => persona.id === selectedPersonaId) ?? null;

  return (
    <div className="page">
      <div className="page-header">
        <h1 className="page-title">知识库管理</h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>绑定人物</CardTitle>
        </CardHeader>
        <CardContent>
          {personas.length > 0 ? (
            <Label aria-label="绑定人物">
              <span>当前人物</span>
              <Select value={selectedPersonaId} onChange={(event) => setSelectedPersonaId(event.target.value)}>
                {personas.map((persona) => (
                  <option key={persona.id} value={persona.id}>
                    {persona.display_name}
                  </option>
                ))}
              </Select>
            </Label>
          ) : (
            <p>请先创建人物画像。</p>
          )}
        </CardContent>
      </Card>

      <Tabs>
        <TabsList role="tablist" aria-label="知识库管理视图">
          {tabs.map((tab) => (
            <TabsTrigger
              key={tab}
              role="tab"
              active={activeTab === tab}
              aria-selected={activeTab === tab}
              type="button"
              onClick={() => setActiveTab(tab)}
            >
              {tab}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      <Card>
        <CardContent>
          {activeTab === "来源库" ? (
            <div className="form-grid">
              <p>绑定人物：{selectedPersona?.display_name ?? "未选择"}</p>
              <RadioGroup aria-label="可见性">
                <Label>
                  <RadioGroupItem
                    name="visibility"
                    value="private"
                    checked={visibility === "private"}
                    onChange={() => setVisibility("private")}
                  />
                  <span>私有</span>
                </Label>
                <Label>
                  <RadioGroupItem
                    name="visibility"
                    value="shared"
                    checked={visibility === "shared"}
                    onChange={() => setVisibility("shared")}
                  />
                  <span>共享</span>
                </Label>
              </RadioGroup>
              <Label>
                <span>知识内容</span>
                <Textarea value={knowledgeContent} onChange={(event) => setKnowledgeContent(event.target.value)} />
              </Label>
              <Button type="button" onClick={handleAddSource}>
                添加来源
              </Button>
              <p>来源 {sources.length}</p>
            </div>
          ) : null}
          {activeTab === "断言库" ? (
            <div className="form-grid">
              <p>断言 {claims.length}</p>
              {claims.map((claim) => (
                <div key={claim.id} className="field-grid">
                  <p>{claim.text}</p>
                  {claim.evidence_quote ? <p>来源引用：{claim.evidence_quote}</p> : null}
                  <div className="inline-flex gap-2">
                    <Button type="button" onClick={() => handleClaimStatus(claim.id, "confirmed")}>
                      确认
                    </Button>
                    <Button type="button" variant="secondary" onClick={() => handleClaimStatus(claim.id, "rejected")}>
                      驳回
                    </Button>
                    <Button type="button" variant="outline" onClick={() => handleClaimStatus(claim.id, "conflict")}>
                      标记冲突
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          ) : null}
          {activeTab === "审核队列" ? (
            <div className="form-grid">
              <p>待审核 {claims.filter((claim) => claim.status === "pending").length}</p>
              {claims
                .filter((claim) => claim.status === "pending")
                .map((claim) => (
                  <div key={claim.id} className="field-grid">
                    <p>{claim.text}</p>
                    <Button type="button" onClick={() => handleClaimStatus(claim.id, "confirmed")}>
                      确认
                    </Button>
                  </div>
                ))}
            </div>
          ) : null}
          {activeTab === "知识图谱" ? (
            <KnowledgeGraph
              graph={graph ?? { nodes: [], edges: [], truncated: false, counts: {} }}
              onReview={(claimId, status) => handleClaimStatus(claimId, status)}
            />
          ) : null}
          {activeTab === "编译记录" ? <p>暂无编译记录。</p> : null}
        </CardContent>
      </Card>
    </div>
  );
}
