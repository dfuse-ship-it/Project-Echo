import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Database,
  FileText,
  FolderKanban,
  GitCommitHorizontal,
  Layers,
  MessageSquareText,
  Search,
  UploadCloud,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import type { DashboardData } from "../types";

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<DashboardData>("/dashboard")
      .then(setData)
      .catch((e) => setError(e.message || "Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 rounded-2xl echo-surface animate-pulse" />
        ))}
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="p-6 rounded-2xl border border-rose-500/30 bg-rose-500/10 text-rose-200 text-sm">
        {error || "Unable to load dashboard"}
      </div>
    );
  }

  const statCards = [
    {
      label: "Total Uploaded Documents",
      value: data.metrics.total_documents,
      icon: FileText,
      accent: "from-blue-500/25 to-sky-500/10 text-sky-300",
    },
    {
      label: "Processed Documents",
      value: data.metrics.processed_documents,
      icon: CheckCircle2,
      accent: "from-emerald-500/25 to-teal-500/10 text-emerald-300",
    },
    {
      label: "Total Knowledge Chunks",
      value: data.metrics.total_chunks,
      icon: Layers,
      accent: "from-violet-500/25 to-indigo-500/10 text-violet-300",
    },
    {
      label: "Active Projects",
      value: data.metrics.active_projects,
      icon: FolderKanban,
      accent: "from-amber-500/25 to-orange-500/10 text-amber-300",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Organizational Memory Overview</h1>
          <p className="text-sm text-slate-400 mt-1">
            Live database intelligence across your authorized documents, chunks, decisions, and projects.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => navigate("/upload")}
            className="px-4 py-2 rounded-xl bg-slate-900 border border-slate-700 hover:border-blue-500/50 text-xs font-semibold text-slate-200 flex items-center gap-2 transition"
          >
            <UploadCloud className="h-4 w-4 text-sky-400" /> Upload Document
          </button>
          <button
            onClick={() => navigate("/chat")}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 flex items-center gap-2 transition"
          >
            <MessageSquareText className="h-4 w-4" /> Ask AI Memory
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {statCards.map((card, idx) => {
          const Icon = card.icon;
          return (
            <motion.div
              key={card.label}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.04 }}
              className="echo-surface rounded-2xl p-5 flex items-center justify-between"
            >
              <div>
                <p className="text-xs font-medium text-slate-400">{card.label}</p>
                <p className="text-3xl font-bold text-white mt-1.5 font-mono">{card.value}</p>
              </div>
              <div className={`h-11 w-11 rounded-xl bg-gradient-to-br ${card.accent} flex items-center justify-center`}>
                <Icon className="h-5 w-5" />
              </div>
            </motion.div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 echo-surface rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-white">Document & Knowledge Ingestion Activity</h2>
              <p className="text-xs text-slate-400">Uploads and vector chunks indexed over document dates</p>
            </div>
            <Database className="h-4 w-4 text-sky-400" />
          </div>
          {data.document_activity_chart.length === 0 ? (
            <div className="h-56 flex flex-col items-center justify-center text-center text-slate-400 text-xs">
              <p>No documents uploaded yet.</p>
              <button
                onClick={() => navigate("/upload")}
                className="mt-2 text-sky-400 hover:underline font-medium"
              >
                Upload documents to populate activity metrics →
              </button>
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.document_activity_chart}>
                  <defs>
                    <linearGradient id="chunksGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3B82F6" stopOpacity={0.45} />
                      <stop offset="95%" stopColor="#3B82F6" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="period" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Area type="monotone" dataKey="chunks" stroke="#38BDF8" fill="url(#chunksGrad)" name="Chunks" />
                  <Area type="monotone" dataKey="uploads" stroke="#8B5CF6" fillOpacity={0} name="Uploads" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="echo-surface rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-white">Department Knowledge Distribution</h2>
              <p className="text-xs text-slate-400">Authorized documents by department</p>
            </div>
          </div>
          {data.department_distribution.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs text-slate-400">
              No departmental records yet.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.department_distribution} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis type="number" stroke="#64748b" fontSize={11} allowDecimals={false} />
                  <YAxis type="category" dataKey="department" stroke="#94a3b8" fontSize={11} width={110} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" fill="#6366F1" radius={[0, 6, 6, 0]} name="Documents" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Uploads */}
        <div className="echo-surface rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white">Recent Uploads</h2>
            <button
              onClick={() => navigate("/knowledge")}
              className="text-xs text-sky-400 hover:text-sky-300 flex items-center gap-1"
            >
              View all <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="space-y-2.5">
            {data.recent_uploads.length === 0 ? (
              <p className="text-xs text-slate-400">No uploads yet.</p>
            ) : (
              data.recent_uploads.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => navigate(`/knowledge?doc=${doc.id}`)}
                  className="w-full text-left p-3 rounded-xl bg-slate-900/70 hover:bg-slate-800/80 border border-slate-800/80 transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white truncate">{doc.title}</span>
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-blue-500/15 text-sky-300">
                      {doc.file_type}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-slate-400 mt-1">
                    <span>{doc.project_name || doc.department_name || "General"}</span>
                    <span>{doc.document_date || "Undated"}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Recent Decisions */}
        <div className="echo-surface rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <GitCommitHorizontal className="h-4 w-4 text-violet-400" /> Recent Decisions & Changes
            </h2>
            <button
              onClick={() => navigate("/timeline")}
              className="text-xs text-sky-400 hover:text-sky-300"
            >
              Timeline
            </button>
          </div>
          <div className="space-y-2.5">
            {data.recent_decisions.length === 0 ? (
              <p className="text-xs text-slate-400">Decisions will appear automatically after document ingestion.</p>
            ) : (
              data.recent_decisions.map((dec) => (
                <div
                  key={dec.id}
                  className="p-3 rounded-xl bg-slate-900/70 border border-slate-800/80"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-300">
                      {dec.event_type}
                    </span>
                    <span className="text-[11px] font-mono text-slate-400">{dec.event_date || "—"}</span>
                  </div>
                  <p className="text-xs text-slate-200 mt-1.5 line-clamp-2">{dec.title}</p>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Topics & Recent AI Searches */}
        <div className="echo-surface rounded-2xl p-5 space-y-5">
          <div>
            <h2 className="text-sm font-semibold text-white mb-3">Frequently Discussed Topics</h2>
            {data.frequent_topics.length === 0 ? (
              <p className="text-xs text-slate-400">No extracted topics yet.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {data.frequent_topics.map((t) => (
                  <span
                    key={t.topic}
                    className="px-2.5 py-1 rounded-full bg-blue-500/10 border border-blue-500/25 text-xs text-sky-200"
                  >
                    {t.topic} <span className="text-sky-400 font-mono ml-1">{t.count}</span>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="pt-4 border-t border-slate-800/80">
            <h2 className="text-sm font-semibold text-white mb-2.5 flex items-center gap-2">
              <Search className="h-3.5 w-3.5 text-sky-400" /> Recent AI Searches
            </h2>
            {data.recent_searches.length === 0 ? (
              <p className="text-xs text-slate-400">No AI memory queries yet.</p>
            ) : (
              <div className="space-y-1.5">
                {data.recent_searches.map((s) => (
                  <button
                    key={s.id}
                    onClick={() => navigate(`/chat?conv=${s.id}`)}
                    className="w-full text-left px-3 py-2 rounded-lg bg-slate-900/70 hover:bg-slate-800 text-xs text-slate-300 truncate transition"
                  >
                    {s.title}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="pt-4 border-t border-slate-800/80">
            <h2 className="text-sm font-semibold text-white mb-2 flex items-center gap-2">
              <Activity className="h-3.5 w-3.5 text-emerald-400" /> Recent Activity
            </h2>
            <div className="space-y-1.5 max-h-36 overflow-y-auto">
              {data.recent_activity.slice(0, 4).map((act) => (
                <div key={act.id} className="flex items-center justify-between text-[11px] text-slate-400">
                  <span className="truncate">{act.action} · {act.user_name}</span>
                  <span className="font-mono text-emerald-400">{act.status}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
