import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Lightbulb, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";

export const InsightsPage: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/insights")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-400">Analyzing authorized memory...</div>;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Sparkles className="h-6 w-6 text-violet-400" /> AI Organizational Insights
        </h1>
        <p className="text-sm text-slate-400 mt-1">
          Separates <span className="text-emerald-300 font-medium">Confirmed Organizational Facts</span> from{" "}
          <span className="text-violet-300 font-medium">AI-Generated Observations</span> with direct document evidence.
        </p>
      </div>

      {/* Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="echo-surface rounded-2xl p-4">
          <div className="text-xs text-slate-400">Documents Analyzed</div>
          <div className="text-2xl font-bold text-white font-mono mt-1">
            {data.evidence_summary.documents_analyzed}
          </div>
        </div>
        <div className="echo-surface rounded-2xl p-4">
          <div className="text-xs text-slate-400">Tracked Decisions & Events</div>
          <div className="text-2xl font-bold text-white font-mono mt-1">
            {data.evidence_summary.decisions_tracked}
          </div>
        </div>
        <div className="echo-surface rounded-2xl p-4">
          <div className="text-xs text-slate-400">Documented Risks</div>
          <div className="text-2xl font-bold text-rose-300 font-mono mt-1">
            {data.evidence_summary.risks_identified}
          </div>
        </div>
        <div className="echo-surface rounded-2xl p-4">
          <div className="text-xs text-slate-400">Requirement Changes</div>
          <div className="text-2xl font-bold text-violet-300 font-mono mt-1">
            {data.evidence_summary.requirement_changes}
          </div>
        </div>
      </div>

      {/* AI Observations vs Confirmed Facts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="echo-surface rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Lightbulb className="h-4 w-4 text-violet-400" /> AI-Generated Pattern Suggestions
            </h2>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-300 border border-violet-500/30">
              AI OBSERVATION
            </span>
          </div>

          {data.ai_suggestions.length === 0 ? (
            <p className="text-xs text-slate-400 py-4">
              Upload multiple project documents to detect cross-document patterns and delay risks.
            </p>
          ) : (
            data.ai_suggestions.map((item: any) => (
              <div
                key={item.id}
                className="p-4 rounded-xl bg-violet-500/10 border border-violet-500/25 space-y-2"
              >
                <div className="text-[11px] font-semibold text-violet-300">{item.category_label}</div>
                <div className="text-sm font-semibold text-white">{item.title}</div>
                <p className="text-xs text-slate-300">{item.detail}</p>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {item.sources?.map((s: any, idx: number) => (
                    <button
                      key={idx}
                      onClick={() => navigate(`/knowledge?doc=${s.document_id}`)}
                      className="text-[11px] px-2 py-0.5 rounded bg-slate-900 text-sky-300 hover:underline"
                    >
                      {s.document_title}
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="echo-surface rounded-2xl p-5 space-y-3 max-h-[65vh] overflow-y-auto">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" /> Confirmed Organizational Facts
            </h2>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
              DOCUMENTED EVIDENCE
            </span>
          </div>

          {data.confirmed_facts.length === 0 ? (
            <p className="text-xs text-slate-400 py-4">No confirmed facts extracted yet.</p>
          ) : (
            data.confirmed_facts.map((fact: any) => (
              <div
                key={fact.id}
                className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-1.5"
              >
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold text-emerald-300 flex items-center gap-1">
                    {fact.category === "RISK" && <AlertTriangle className="h-3 w-3 text-rose-400" />}
                    {fact.category_label}
                  </span>
                  <span className="font-mono text-slate-400">{fact.date || "Undated"}</span>
                </div>
                <div className="text-xs font-semibold text-white">{fact.title}</div>
                <p className="text-xs text-slate-300">{fact.detail}</p>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {fact.sources?.map((s: any, idx: number) => (
                    <button
                      key={idx}
                      onClick={() => navigate(`/knowledge?doc=${s.document_id}`)}
                      className="text-[11px] px-2 py-0.5 rounded bg-blue-500/15 text-sky-300 hover:underline"
                    >
                      Source: {s.document_title}
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
