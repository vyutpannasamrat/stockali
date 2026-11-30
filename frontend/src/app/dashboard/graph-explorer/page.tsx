"use client";

import React, { useEffect, useRef, useState } from "react";
import type { Core } from "cytoscape";
import {
  GitBranch,
  Maximize2,
  Network,
  RefreshCw,
  Search,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useI18n } from "@/lib/i18n";
import { INTEL_SURFACE } from "@/lib/theme";
import {
  getGraphCommunities,
  getGraphSubgraph,
  getGraphSummary,
  getVertexNeighbors,
  GraphType,
} from "@/lib/api";

const COMMUNITY_PALETTE = [
  "#2563eb",
  "#059669",
  "#d97706",
  "#7c3aed",
  "#db2777",
  "#0891b2",
  "#dc2626",
  "#4f46e5",
  "#65a30d",
  "#ea580c",
];

function communityColor(cid: number | undefined): string {
  if (cid === undefined || cid === null) return "#64748b";
  return COMMUNITY_PALETTE[Math.abs(Number(cid)) % COMMUNITY_PALETTE.length];
}

export default function GraphExplorerPage() {
  const { t } = useI18n();
  const [graphType, setGraphType] = useState<GraphType>("store-product");
  const [summary, setSummary] = useState<any>(null);
  const [communities, setCommunities] = useState<any[]>([]);
  const [subgraph, setSubgraph] = useState<any>(null);
  const [selectedNode, setSelectedNode] = useState<any>(null);
  const [neighborsData, setNeighborsData] = useState<any>(null);

  const [communityFilter, setCommunityFilter] = useState<string>("");
  const [vertexTypeFilter, setVertexTypeFilter] = useState<string>("");
  const [minWeight, setMinWeight] = useState<number>(0);
  const [searchTerm, setSearchTerm] = useState<string>("");
  const [maxEdges, setMaxEdges] = useState<number>(80);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  async function loadGraph(gt: GraphType) {
    setLoading(true);
    setError(null);
    setSelectedNode(null);
    setNeighborsData(null);
    try {
      const [sumRes, commRes, subRes] = await Promise.all([
        getGraphSummary(gt),
        getGraphCommunities(gt, 30),
        getGraphSubgraph(gt, {
          community_id: communityFilter ? Number(communityFilter) : undefined,
          vertex_type: vertexTypeFilter || undefined,
          min_weight: minWeight > 0 ? minWeight : undefined,
          search: searchTerm.trim() || undefined,
          max_edges: maxEdges,
        }),
      ]);
      setSummary(sumRes.summary);
      setCommunities(commRes.items || []);
      setSubgraph(subRes);
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ||
          "Unable to load GraphX intelligence. Sign in as a retailer or admin to explore persisted graphs."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadGraph(graphType);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [graphType, communityFilter, vertexTypeFilter, maxEdges]);

  async function handleSelectVertex(vid: string) {
    try {
      const data = await getVertexNeighbors(graphType, vid, 40);
      setSelectedNode(data.vertex);
      setNeighborsData(data);
    } catch {
      // ignore transient error
    }
  }

  function handleExpandNeighbors() {
    if (!cyRef.current || !neighborsData) return;
    const cy = cyRef.current;
    const toAdd: any[] = [];
    for (const n of neighborsData.neighbors || []) {
      const id = String(n.vertex_id);
      if (cy.getElementById(id).empty()) {
        toAdd.push({
          group: "nodes",
          data: {
            id,
            vertex_id: n.vertex_id,
            label: n.label,
            vertex_type: n.vertex_type,
            color: communityColor(n.community_id),
            degree: n.degree || 1,
          },
        });
      }
    }
    for (const e of neighborsData.edges || []) {
      const eid = `${e.src_vertex_id}->${e.dst_vertex_id}`;
      if (cy.getElementById(eid).empty()) {
        toAdd.push({
          group: "edges",
          data: {
            id: eid,
            source: String(e.src_vertex_id),
            target: String(e.dst_vertex_id),
            weight: e.co_occurrence_count || e.signal_weight || e.historical_units_sold || 1,
          },
        });
      }
    }
    if (toAdd.length > 0) {
      cy.add(toAdd);
      cy.layout({ name: "cose", animate: true, padding: 30 }).run();
    }
  }

  useEffect(() => {
    if (!containerRef.current || !subgraph) return;
    let cancelled = false;
    if (cyRef.current) {
      cyRef.current.destroy();
      cyRef.current = null;
    }

    const elements: any[] = [];
    for (const n of subgraph.nodes || []) {
      elements.push({
        data: {
          id: String(n.vertex_id),
          vertex_id: n.vertex_id,
          label: n.label,
          vertex_type: n.vertex_type,
          color:
            n.vertex_type === "store"
              ? "#0f172a"
              : n.vertex_type === "session"
              ? "#64748b"
              : communityColor(n.community_id),
          community_id: n.community_id,
          weighted_degree: n.weighted_degree,
          degree: Math.max(1, Number(n.degree || 1)),
        },
      });
    }
    const nodeIdSet = new Set(elements.map((el) => el.data.id));
    for (const e of subgraph.edges || []) {
      const s = String(e.src_vertex_id);
      const t = String(e.dst_vertex_id);
      if (nodeIdSet.has(s) && nodeIdSet.has(t)) {
        elements.push({
          data: {
            id: `${s}->${t}`,
            source: s,
            target: t,
            weight: e.co_occurrence_count || e.signal_weight || e.historical_units_sold || 1,
          },
        });
      }
    }

    (async () => {
      const { default: cytoscape } = await import("cytoscape");
      if (cancelled || !containerRef.current) return;

      const cy = cytoscape({
        container: containerRef.current,
        elements,
        style: [
          {
            selector: "node",
            style: {
              "background-color": "data(color)",
              label: "data(label)",
              "font-size": "10px",
              color: "#e2e8f0",
              "text-valign": "bottom",
              "text-margin-y": 4,
              width: "mapData(degree, 1, 25, 22, 46)",
              height: "mapData(degree, 1, 25, 22, 46)",
              "border-width": 2,
              "border-color": "#0f172a",
            },
          },
          {
            selector: 'node[vertex_type = "store"]',
            style: {
              shape: "round-rectangle",
              "border-color": "#38bdf8",
              "border-width": 3,
            },
          },
          {
            selector: 'node[vertex_type = "session"]',
            style: {
              shape: "diamond",
              width: 18,
              height: 18,
            },
          },
          {
            selector: "edge",
            style: {
              width: 1.5,
              "line-color": "#475569",
              "target-arrow-color": "#64748b",
              "target-arrow-shape": "triangle",
              "curve-style": "bezier",
              opacity: 0.8,
            },
          },
          {
            selector: "node:selected",
            style: {
              "border-color": "#f59e0b",
              "border-width": 4,
            },
          },
        ],
        layout: {
          name: "cose",
          animate: false,
          padding: 30,
        },
      });

      cy.on("select", "node", (evt) => {
        const nodeData = evt.target.data();
        if (nodeData?.vertex_id !== undefined) {
          setSelectedNode({
            vertex_id: String(nodeData.vertex_id),
            label: nodeData.label,
            vertex_type: nodeData.vertex_type,
            community_id: nodeData.community_id,
            degree: nodeData.degree,
            weighted_degree: nodeData.weighted_degree,
          });
          handleSelectVertex(String(nodeData.vertex_id));
        }
      });

      cyRef.current = cy;
    })();

    return () => {
      cancelled = true;
      if (cyRef.current) {
        cyRef.current.destroy();
        cyRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subgraph]);

  return (
    <AppShell
      title={t("intel.graphTitle")}
      subtitle={t("intel.graphSubtitle")}
    >
      {/* Graph Selector Tabs */}
      <div className={`${INTEL_SURFACE.card} p-4 flex flex-wrap items-center justify-between gap-3`}>
        <div className="flex flex-wrap gap-2">
          {(
            [
              { id: "store-product", label: "Store–Product Network" },
              { id: "product-association", label: "Product Association" },
              { id: "customer-interest", label: "Customer Interest (Pseudonymous)" },
            ] as { id: GraphType; label: string }[]
          ).map((g) => (
            <button
              key={g.id}
              onClick={() => {
                setCommunityFilter("");
                setVertexTypeFilter("");
                setGraphType(g.id);
              }}
              className={`min-h-[44px] px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
                graphType === g.id
                  ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
                  : "bg-slate-950 border border-slate-800 text-slate-300 hover:bg-slate-800"
              }`}
            >
              {g.label}
            </button>
          ))}
        </div>

        {subgraph?.sampled && (
          <span className="px-2.5 py-1 rounded-full bg-amber-950/70 text-amber-200 border border-amber-500/30 text-xs font-semibold">
            SAMPLED SUBGRAPH ({subgraph.nodes?.length || 0} / {subgraph.total_vertices} nodes)
          </span>
        )}
      </div>

      {/* Summary KPIs */}
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          {[
            { label: "Vertices", value: summary.vertex_count },
            { label: "Edges", value: summary.edge_count },
            { label: "Components", value: summary.component_count },
            { label: "Communities", value: summary.community_count },
            { label: "Isolated Nodes", value: summary.isolated_vertex_count },
            { label: "Exec Time", value: `${summary.execution_ms} ms` },
          ].map((k) => (
            <div key={k.label} className={`${INTEL_SURFACE.card} p-3`}>
              <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                {k.label}
              </div>
              <div className="text-lg font-bold text-cyan-400 mt-0.5">{k.value}</div>
            </div>
          ))}
        </div>
      )}

      {/* Filters Bar */}
      <div className={`${INTEL_SURFACE.card} p-4 flex flex-wrap items-center gap-3`}>
        <div className="flex items-center gap-2 flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400" />
          <input
            type="text"
            aria-label="Filter by product or store name"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter by product or store name..."
            className="w-full min-h-[44px] text-sm border border-slate-700 bg-slate-950 text-slate-100 rounded-lg px-3 py-1.5"
          />
        </div>
        <select
          aria-label="Filter by node type"
          value={vertexTypeFilter}
          onChange={(e) => setVertexTypeFilter(e.target.value)}
          className={INTEL_SURFACE.input}
        >
          <option value="">All Node Types</option>
          <option value="product">Products</option>
          <option value="store">Stores</option>
          <option value="session">Sessions (Pseudonymous)</option>
        </select>
        <select
          aria-label="Maximum edges"
          value={maxEdges}
          onChange={(e) => setMaxEdges(Number(e.target.value))}
          className={INTEL_SURFACE.input}
        >
          <option value={40}>Max 40 edges</option>
          <option value={80}>Max 80 edges</option>
          <option value={120}>Max 120 edges</option>
        </select>
        <input
          type="number"
          aria-label="Minimum edge weight"
          min={0}
          value={minWeight}
          onChange={(e) => setMinWeight(Number(e.target.value) || 0)}
          placeholder="Min weight"
          className="w-24 min-h-[44px] text-xs border border-slate-700 bg-slate-950 text-slate-100 rounded-lg px-2.5 py-1.5"
        />
        <button
          onClick={() => loadGraph(graphType)}
          className="min-h-[44px] inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-cyan-600 text-white text-xs font-semibold hover:bg-cyan-500"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Apply
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-950/60 border border-rose-500/40 text-rose-200 text-sm">
          {error}
        </div>
      )}

      {/* Main Canvas + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className={`lg:col-span-2 ${INTEL_SURFACE.card} overflow-hidden flex flex-col`}>
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-slate-800 bg-slate-950/70">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
              <Network className="w-4 h-4 text-cyan-400" />
              Interactive Cytoscape.js Graph ({subgraph?.nodes?.length || 0} nodes,{" "}
              {subgraph?.edges?.length || 0} edges)
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={() => cyRef.current?.zoom((cyRef.current?.zoom() || 1) * 1.2)}
                className="p-1.5 rounded hover:bg-slate-800 text-slate-300"
                title="Zoom in"
              >
                <ZoomIn className="w-4 h-4" />
              </button>
              <button
                onClick={() => cyRef.current?.zoom((cyRef.current?.zoom() || 1) * 0.8)}
                className="p-1.5 rounded hover:bg-slate-800 text-slate-300"
                title="Zoom out"
              >
                <ZoomOut className="w-4 h-4" />
              </button>
              <button
                onClick={() => cyRef.current?.fit(undefined, 25)}
                className="p-1.5 rounded hover:bg-slate-800 text-slate-300"
                title="Fit graph"
              >
                <Maximize2 className="w-4 h-4" />
              </button>
            </div>
          </div>
          <div className="relative h-[460px] w-full bg-slate-950">
            {loading && (
              <div className="absolute inset-0 flex items-center justify-center bg-slate-950/80 z-10 text-sm text-slate-300">
                Loading GraphX subgraph...
              </div>
            )}
            <div ref={containerRef} className="w-full h-full" />
          </div>
          {summary?.notes && (
            <div className="px-4 py-2 border-t border-slate-800 bg-slate-950/70 text-[11px] text-slate-400">
              {summary.notes} (Run: <code>{summary.run_id}</code> · {summary.executed_at_utc})
            </div>
          )}
        </div>

        {/* Node Inspector Panel */}
        <div className={`${INTEL_SURFACE.card} p-4 flex flex-col gap-3`}>
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-cyan-400" />
            Node Inspector
          </h3>
          {!selectedNode ? (
            <p className="text-xs text-slate-400">
              Click any node in the graph to inspect its GraphX attributes, community, and 1-hop neighbors.
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
                <div className="font-bold text-sm text-white">{selectedNode.label}</div>
                <div className="text-slate-400">
                  Type: <span className="font-semibold text-slate-200">{selectedNode.vertex_type}</span> · Community:{" "}
                  <span className="font-semibold text-cyan-400">{selectedNode.community_id}</span>
                </div>
                <div className="text-slate-300">
                  Degree: <b>{selectedNode.degree}</b> · Weighted:{" "}
                  <b>{Number(selectedNode.weighted_degree || 0).toFixed(2)}</b>
                </div>
                {selectedNode.pagerank !== undefined && (
                  <div className="text-slate-300">
                    PageRank: <b>{Number(selectedNode.pagerank).toFixed(4)}</b>
                  </div>
                )}
                {selectedNode.coverage_ratio !== undefined && (
                  <div className="text-slate-300">
                    Coverage: <b>{(Number(selectedNode.coverage_ratio) * 100).toFixed(1)}%</b>
                  </div>
                )}
              </div>

              <button
                onClick={handleExpandNeighbors}
                className="min-h-[44px] w-full py-1.5 px-3 rounded-lg bg-cyan-600 text-white font-semibold hover:bg-cyan-500"
              >
                Expand 1-Hop Neighbors ({neighborsData?.neighbors?.length || 0})
              </button>

              <div className="max-h-60 overflow-y-auto divide-y divide-slate-800">
                {(neighborsData?.neighbors || []).slice(0, 20).map((nb: any) => (
                  <button
                    key={nb.vertex_id}
                    onClick={() => handleSelectVertex(String(nb.vertex_id))}
                    className="w-full text-left py-2 px-1 hover:bg-slate-800/60 flex items-center justify-between"
                  >
                    <span className="font-medium text-slate-200 truncate">{nb.label}</span>
                    <span className="text-[11px] text-slate-400">{nb.vertex_type}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Communities Table */}
      <div className={`${INTEL_SURFACE.card} p-4`}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-white">Communities & Coverage Breakdown</h3>
          {communityFilter && (
            <button
              onClick={() => setCommunityFilter("")}
              className="text-xs text-cyan-400 hover:underline"
            >
              Clear community filter
            </button>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className={INTEL_SURFACE.tableHead}>
              <tr>
                <th className="py-2 pr-4">Community / Store</th>
                <th className="py-2 pr-4">Details</th>
              </tr>
            </thead>
            <tbody className={INTEL_SURFACE.tableRow}>
              {communities.slice(0, 12).map((c, idx) => (
                <tr key={idx} className="hover:bg-slate-800/40">
                  <td className="py-2 pr-4 font-semibold text-slate-100">
                    {c.community_id !== undefined ? (
                      <button
                        onClick={() => setCommunityFilter(String(c.community_id))}
                        className="text-cyan-400 hover:underline"
                      >
                        Community #{c.community_id}
                      </button>
                    ) : (
                      `${c.src_label} (${c.product_category})`
                    )}
                  </td>
                  <td className="py-2 pr-4 text-slate-300">
                    {c.members
                      ? `${c.member_count} members: ${c.members.slice(0, 5).join(", ")}`
                      : c.products
                      ? `${c.product_count} products (weight ${Number(c.total_interest_weight || 0).toFixed(1)})`
                      : `Listed: ${c.listed_products}, In-Stock: ${c.in_stock_count}, OOS: ${c.oos_count}, Units: ${c.category_units_sold}`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
