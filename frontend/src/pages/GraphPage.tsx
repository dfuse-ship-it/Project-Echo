import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Background,
  Controls,
  Edge,
  MarkerType,
  MiniMap,
  Node,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Network } from "lucide-react";
import { apiRequest } from "../api/client";
import type { GraphEdge, GraphNode, Project } from "../types";

const NODE_COLORS: Record<string, { bg: string; border: string; badge: string }> = {
  PROJECT: { bg: "#172554", border: "#3B82F6", badge: "bg-blue-500/25 text-sky-300" },
  DOCUMENT: { bg: "#1E1B4B", border: "#8B5CF6", badge: "bg-violet-500/25 text-violet-300" },
  MEETING: { bg: "#0F172A", border: "#38BDF8", badge: "bg-cyan-500/25 text-cyan-300" },
  DECISION: { bg: "#064E3B", border: "#10B981", badge: "bg-emerald-500/25 text-emerald-300" },
  DEPARTMENT: { bg: "#312E81", border: "#6366F1", badge: "bg-indigo-500/25 text-indigo-300" },
};

export const GraphPage: React.FC = () => {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [rawNodes, setRawNodes] = useState<GraphNode[]>([]);
  const [rawEdges, setRawEdges] = useState<GraphEdge[]>([]);
  const [flowNodes, setFlowNodes] = useState<Node[]>([]);
  const [flowEdges, setFlowEdges] = useState<Edge[]>([]);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  useEffect(() => {
    apiRequest<Project[]>("/projects").then(setProjects);
  }, []);

  useEffect(() => {
    const qs = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    apiRequest<{ nodes: GraphNode[]; edges: GraphEdge[] }>(`/graph${qs}`).then((res) => {
      setRawNodes(res.nodes);
      setRawEdges(res.edges);

      // Lay out nodes cleanly in tiered columns by entity type
      const columns: Record<string, GraphNode[]> = {
        DEPARTMENT: [],
        PROJECT: [],
        DOCUMENT: [],
        MEETING: [],
        DECISION: [],
      };
      res.nodes.forEach((n) => {
        (columns[n.node_type] || columns.DOCUMENT).push(n);
      });

      const colOrder = ["DEPARTMENT", "PROJECT", "DOCUMENT", "MEETING", "DECISION"];
      const positioned: Node[] = [];
      colOrder.forEach((colKey, colIdx) => {
        const list = columns[colKey] || [];
        list.forEach((n, rowIdx) => {
          const styleCfg = NODE_COLORS[n.node_type] || NODE_COLORS.DOCUMENT;
          positioned.push({
            id: n.id,
            position: { x: colIdx * 290 + 30, y: rowIdx * 115 + 30 },
            data: {
              label: (
                <div className="text-left">
                  <div className="text-[10px] font-mono uppercase tracking-wider text-sky-300">
                    {n.node_type}
                  </div>
                  <div className="text-xs font-semibold text-white truncate max-w-[200px]">
                    {n.label}
                  </div>
                  <div className="text-[10px] text-slate-400 truncate max-w-[200px]">
                    {n.subtitle}
                  </div>
                </div>
              ),
            },
            style: {
              background: styleCfg.bg,
              border: `1.5px solid ${styleCfg.border}`,
              borderRadius: "14px",
              padding: "10px 12px",
              width: 230,
              color: "#fff",
            },
          });
        });
      });

      const mappedEdges: Edge[] = res.edges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        animated: e.relationship === "CHRONOLOGICAL_FOLLOWUP",
        style: {
          stroke: e.relationship === "CHRONOLOGICAL_FOLLOWUP" ? "#38BDF8" : "#475569",
          strokeWidth: 1.5,
        },
        labelStyle: { fill: "#94a3b8", fontSize: 10 },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#60A5FA" },
      }));

      setFlowNodes(positioned);
      setFlowEdges(mappedEdges);
      setSelectedNode(res.nodes[0] || null);
    });
  }, [projectId]);

  const connectedEdges = selectedNode
    ? rawEdges.filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
    : [];

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Network className="h-6 w-6 text-sky-400" /> Organizational Knowledge Graph
          </h1>
          <p className="text-sm text-slate-400">
            Interactive permission-filtered map connecting projects, documents, meetings, and decisions.
          </p>
        </div>

        <select
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
        >
          <option value="">All Authorized Projects</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 h-[72vh]">
        <div className="lg:col-span-9 echo-surface rounded-2xl overflow-hidden">
          {flowNodes.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-slate-400">
              No authorized entities available to graph yet. Upload documents to build your knowledge graph.
            </div>
          ) : (
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              fitView
              onNodeClick={(_evt, node) => {
                const found = rawNodes.find((r) => r.id === node.id) || null;
                setSelectedNode(found);
              }}
            >
              <Background color="#1e293b" gap={24} />
              <Controls />
              <MiniMap nodeColor="#3B82F6" maskColor="rgba(6, 11, 24, 0.75)" />
            </ReactFlow>
          )}
        </div>

        <div className="lg:col-span-3 echo-surface rounded-2xl p-4 overflow-y-auto space-y-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-sky-400">
            Node Inspector
          </div>
          {!selectedNode ? (
            <p className="text-xs text-slate-400">Click any node in the graph to inspect connections.</p>
          ) : (
            <div className="space-y-3">
              <div className="p-3 rounded-xl bg-slate-900/90 border border-slate-800">
                <span
                  className={`inline-block text-[10px] font-semibold px-2 py-0.5 rounded-full mb-1.5 ${
                    NODE_COLORS[selectedNode.node_type]?.badge || ""
                  }`}
                >
                  {selectedNode.node_type}
                </span>
                <h3 className="text-sm font-bold text-white">{selectedNode.label}</h3>
                <p className="text-[11px] text-slate-400 mt-0.5">{selectedNode.subtitle}</p>
              </div>

              {selectedNode.metadata?.summary && (
                <div className="text-xs text-slate-300 bg-slate-900/60 p-3 rounded-xl border border-slate-800">
                  {selectedNode.metadata.summary}
                </div>
              )}

              {selectedNode.metadata?.description && (
                <div className="text-xs text-slate-300 bg-slate-900/60 p-3 rounded-xl border border-slate-800">
                  {selectedNode.metadata.description}
                </div>
              )}

              <div>
                <div className="text-[11px] font-semibold text-slate-400 mb-1.5">
                  Connected Relationships ({connectedEdges.length})
                </div>
                <div className="space-y-1.5">
                  {connectedEdges.map((edge) => {
                    const otherId = edge.source === selectedNode.id ? edge.target : edge.source;
                    const other = rawNodes.find((n) => n.id === otherId);
                    return (
                      <button
                        key={edge.id}
                        onClick={() => other && setSelectedNode(other)}
                        className="w-full text-left p-2 rounded-lg bg-slate-900/70 hover:bg-slate-800 border border-slate-800 text-[11px]"
                      >
                        <div className="text-sky-400 font-medium">{edge.label}</div>
                        <div className="text-slate-200 truncate">{other?.label || otherId}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {selectedNode.node_type === "DOCUMENT" && (
                <button
                  onClick={() => navigate(`/knowledge?doc=${selectedNode.entity_id}`)}
                  className="w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white"
                >
                  Open Document
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
