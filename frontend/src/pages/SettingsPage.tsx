import React, { useEffect, useState } from "react";
import { Activity, Cpu, Database, Settings as SettingsIcon } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const [sys, setSys] = useState<any>(null);
  const [org, setOrg] = useState<any>(null);
  const [orgName, setOrgName] = useState("");
  const [logs, setLogs] = useState<any[]>([]);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    apiRequest("/settings/system").then(setSys);
    apiRequest<any>("/organization").then((o) => {
      setOrg(o);
      setOrgName(o.name);
    });
    if (user?.role === "ADMINISTRATOR" || user?.role === "MANAGER") {
      apiRequest<any[]>("/activity-logs").then(setLogs).catch(() => {});
    }
  }, [user]);

  const updateOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    const updated = await apiRequest("/organization", {
      method: "PATCH",
      body: JSON.stringify({ name: orgName }),
    });
    setOrg(updated);
    setSavedMsg("Organization settings updated.");
  };

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <SettingsIcon className="h-6 w-6 text-sky-400" /> Workspace & AI Engine Settings
        </h1>
        <p className="text-sm text-slate-400">
          Inspect live vector database backend, Gemini API integration status, chunking parameters, and audit logs.
        </p>
      </div>

      {savedMsg && (
        <div className="px-4 py-2 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-xs text-emerald-200">
          {savedMsg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="echo-surface rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="h-4 w-4 text-violet-400" /> AI & Vector Pipeline Configuration
          </h2>
          {sys && (
            <div className="space-y-2 text-xs">
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Database Backend</span>
                <span className="font-mono text-sky-300">{sys.database_backend}</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">AI Answer Provider</span>
                <span className={sys.gemini_configured ? "text-emerald-400 font-semibold" : "text-amber-300"}>
                  {sys.gemini_configured ? `Google Gemini · ${sys.gemini_model}` : "Local grounded answers · Gemini not configured"}
                </span>
              </div>
              {!sys.gemini_configured && (
                <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3 text-xs text-amber-100 space-y-1.5">
                  <p className="font-semibold">Enable Google Gemini for generated answers</p>
                  <p>On the backend machine, copy <code>backend/.env.example</code> to <code>backend/.env</code>, add your key as <code>GEMINI_API_KEY=your_key</code>, then restart the backend.</p>
                  <p className="text-amber-200/80">Keep the key in the backend environment file. Don’t paste it into the browser or commit it to GitHub.</p>
                </div>
              )}
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Active Embedding Engine</span>
                <span className="font-mono text-slate-200">{sys.embedding_model}</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-slate-800">
                <span className="text-slate-400">Chunking Strategy</span>
                <span className="font-mono text-slate-200">
                  {sys.chunk_size_tokens} tokens / {sys.chunk_overlap_tokens} overlap
                </span>
              </div>
              <div className="flex justify-between py-1.5">
                <span className="text-slate-400">Embedding Dimensions</span>
                <span className="font-mono text-slate-200">{sys.embedding_dimensions}d</span>
              </div>
            </div>
          )}
        </div>

        <div className="echo-surface rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Database className="h-4 w-4 text-sky-400" /> Organization Profile
          </h2>
          {org && (
            <form onSubmit={updateOrg} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Organization Name</label>
                <input
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  disabled={user?.role !== "ADMINISTRATOR"}
                  className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-white disabled:opacity-60"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Workspace Slug (for joining)</label>
                <input
                  value={org.slug}
                  readOnly
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 font-mono text-sky-300"
                />
              </div>
              {user?.role === "ADMINISTRATOR" && (
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 font-semibold text-white"
                >
                  Save Organization
                </button>
              )}
            </form>
          )}
        </div>
      </div>

      {(user?.role === "ADMINISTRATOR" || user?.role === "MANAGER") && (
        <div className="echo-surface rounded-2xl p-5">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2 mb-3">
            <Activity className="h-4 w-4 text-emerald-400" /> Security & Activity Audit Logs
          </h2>
          <div className="max-h-72 overflow-y-auto space-y-1.5 text-xs">
            {logs.map((l) => (
              <div
                key={l.id}
                className="flex items-center justify-between px-3 py-2 rounded-lg bg-slate-900/75 border border-slate-800"
              >
                <div>
                  <span className="font-semibold text-white">{l.action}</span> ·{" "}
                  <span className="text-slate-300">{l.user_name}</span> ·{" "}
                  <span className="text-slate-400">{l.resource_type}</span>
                </div>
                <span
                  className={`font-mono text-[10px] px-2 py-0.5 rounded ${
                    l.status === "DENIED" ? "bg-rose-500/20 text-rose-300" : "bg-emerald-500/15 text-emerald-300"
                  }`}
                >
                  {l.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
