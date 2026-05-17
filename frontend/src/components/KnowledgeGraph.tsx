import { useEffect, useMemo, useRef, useState } from "react";
import cytoscape, { type Core, type ElementDefinition, type EventObject } from "cytoscape";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import type { KnowledgeClaimView, KnowledgeGraphPayload } from "../api/client";

type ReviewStatus = Extract<KnowledgeClaimView["status"], "confirmed" | "rejected" | "conflict">;

type KnowledgeGraphProps = {
  graph: KnowledgeGraphPayload;
  selectedElementId?: string;
  onReview: (elementId: string, status: ReviewStatus) => void | Promise<void>;
};

const allFilter = "__all__";

export function KnowledgeGraph({ graph, selectedElementId, onReview }: KnowledgeGraphProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);
  const [selectedId, setSelectedId] = useState(selectedElementId ?? "");
  const [typeFilter, setTypeFilter] = useState(allFilter);
  const [statusFilter, setStatusFilter] = useState(allFilter);
  const [sourceFilter, setSourceFilter] = useState(allFilter);
  const [visibilityFilter, setVisibilityFilter] = useState(allFilter);

  useEffect(() => {
    setSelectedId(selectedElementId ?? "");
  }, [selectedElementId]);

  const filteredElements = useMemo(
    () =>
      [...graph.nodes, ...graph.edges].filter((element) => {
        const data = element.data;
        return (
          matchesFilter(data.type ?? data.relation_type, typeFilter) &&
          matchesFilter(data.status, statusFilter) &&
          matchesFilter(data.source_id, sourceFilter) &&
          matchesFilter(data.visibility, visibilityFilter)
        );
      }),
    [graph.edges, graph.nodes, sourceFilter, statusFilter, typeFilter, visibilityFilter]
  );

  useEffect(() => {
    if (!containerRef.current) {
      return;
    }
    const cy = cytoscape({
      container: containerRef.current,
      elements: filteredElements as ElementDefinition[],
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "background-color": "#2563eb",
            color: "#18181b",
            "font-size": 12,
            "text-valign": "bottom",
            "text-halign": "center"
          }
        },
        {
          selector: 'node[type = "persona"]',
          style: { "background-color": "#047857" }
        },
        {
          selector: 'node[status = "conflict"], edge[status = "conflict"]',
          style: { "background-color": "#dc2626", "line-color": "#dc2626" }
        },
        {
          selector: "edge",
          style: {
            label: "data(label)",
            width: 2,
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "line-color": "#94a3b8",
            "target-arrow-color": "#94a3b8",
            "font-size": 10
          }
        }
      ],
      layout: { name: "cose", animate: false },
      wheelSensitivity: 0.2
    });
    cyRef.current = cy;
    cy.on("tap", "node, edge", (event: EventObject) => {
      setSelectedId(String(event.target.data("id")));
    });
    cy.layout({ name: "cose", animate: false }).run();

    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [filteredElements]);

  const selectedElement = useMemo(
    () => filteredElements.find((element) => String(element.data.id) === selectedId) ?? filteredElements[0] ?? null,
    [filteredElements, selectedId]
  );
  const selectedData = selectedElement?.data ?? null;

  function resetView() {
    cyRef.current?.fit();
    cyRef.current?.zoom(1);
    cyRef.current?.pan({ x: 0, y: 0 });
  }

  function handleReview(status: ReviewStatus) {
    const reviewId = stringValue(selectedData?.claim_id) ?? stringValue(selectedData?.id);
    if (reviewId) {
      void onReview(reviewId, status);
    }
  }

  return (
    <div className="knowledge-graph-panel">
      <div className="knowledge-graph-toolbar">
        <Label>
          <span>类型</span>
          <Select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}>
            {optionsFor(graph.nodes, "type", ["persona", "person", "topic", "preference", "event", "boundary"]).map(
              (option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              )
            )}
          </Select>
        </Label>
        <Label>
          <span>状态</span>
          <Select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            {optionsFor([...graph.nodes, ...graph.edges], "status", ["confirmed", "pending", "conflict"]).map(
              (option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              )
            )}
          </Select>
        </Label>
        <Label>
          <span>来源</span>
          <Select value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)}>
            {optionsFor([...graph.nodes, ...graph.edges], "source_id", []).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Label>
        <Label>
          <span>可见性</span>
          <Select value={visibilityFilter} onChange={(event) => setVisibilityFilter(event.target.value)}>
            {optionsFor([...graph.nodes, ...graph.edges], "visibility", ["private", "shared"]).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Label>
        <Button type="button" variant="secondary" onClick={resetView}>
          重置视图
        </Button>
      </div>

      <div className="knowledge-graph-layout">
        <div ref={containerRef} aria-label="知识图谱" className="knowledge-graph-canvas" />
        <aside className="knowledge-graph-detail">
          <h3>图例</h3>
          <div className="token-list">
            <span className="graph-legend graph-legend-persona">人物</span>
            <span className="graph-legend graph-legend-topic">主题</span>
            <span className="graph-legend graph-legend-conflict">冲突</span>
          </div>
          {graph.truncated ? <p className="status-text">图谱已截断，请缩小筛选范围。</p> : null}
          {selectedData ? (
            <div className="field-grid">
              <h3>{stringValue(selectedData.label) ?? stringValue(selectedData.id)}</h3>
              <p>状态：{stringValue(selectedData.status) ?? "未知"}</p>
              <p>人物：{stringValue(selectedData.persona_id) ?? "无"}</p>
              <p>来源：{stringValue(selectedData.source_id) ?? "无"}</p>
              <p>断言：{stringValue(selectedData.claim_id) ?? "无"}</p>
              <div className="inline-flex gap-2">
                <Button type="button" size="sm" onClick={() => handleReview("confirmed")}>
                  确认
                </Button>
                <Button type="button" size="sm" variant="secondary" onClick={() => handleReview("rejected")}>
                  驳回
                </Button>
                <Button type="button" size="sm" variant="outline" onClick={() => handleReview("conflict")}>
                  标记冲突
                </Button>
              </div>
            </div>
          ) : (
            <p className="status-text">暂无图谱节点。</p>
          )}
        </aside>
      </div>
    </div>
  );
}

function matchesFilter(value: unknown, filter: string): boolean {
  return filter === allFilter || String(value ?? "") === filter;
}

function optionsFor(
  elements: Array<{ data: Record<string, unknown> }>,
  key: string,
  defaults: string[]
): Array<{ value: string; label: string }> {
  const values = new Set(defaults);
  for (const element of elements) {
    const value = element.data[key];
    if (typeof value === "string" && value.length > 0) {
      values.add(value);
    }
  }
  return [{ value: allFilter, label: "全部" }, ...Array.from(values).map((value) => ({ value, label: value }))];
}

function stringValue(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}
