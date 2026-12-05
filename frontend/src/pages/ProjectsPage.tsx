import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FolderKanban, MessageSquareText, Plus } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Department, Project } from "../types";

export const ProjectsPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [projects, setProjects] = useState<Project[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [budget, setBudget] = useState("");
  const [deptId, setDeptId] = useState("");
  const [desc, setDesc] = useState("");

  const load = async () => {
    const list = await apiRequest<Project[]>("/projects");
    setProjects(list);
    if (list.length > 0 && !selected) {
      openProjectMemory(list[0].id);
    }
  };

  const openProjectMemory = async (id: string) => {
    const mem = await apiRequest(`/projects/${id}/memory`);
    setSelected(mem);
  };

  useEffect(() => {
    load();
    apiRequest<Department[]>("/departments").then(setDepartments);
  }, []);

  const createProject = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/projects", {
      method: "POST",
      body: JSON.stringify({
        name,
        code: code || undefined,
        budget: budget || undefined,
        department_id: deptId || undefined,
        description: desc || undefined,
      }),
    });
    setName("");
    setCode("");
    setBudget("");
    setDesc("");
    setCreating(false);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Project Memory</h1>
          <p className="text-sm text-slate-400">
            Explore consolidated documents, decisions, and meetings grouped by project.
          </p>
        </div>
        {(user?.role === "ADMINISTRATOR" || user?.role === "MANAGER") && (
          <button
            onClick={() => setCreating((v) => !v)}
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            <Plus className="h-4 w-4" /> New Project
          </button>
        )}
      </div>

      {creating && (
        <form onSubmit={createProject} className="echo-surface rounded-2xl p-5 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Project Name"
            className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
          <input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="Code (e.g. BETA-03)"
            className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
          <input
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            placeholder="Budget (e.g. $250,000)"
            className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
          <select
            value={deptId}
            onChange={(e) => setDeptId(e.target.value)}
            className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">Department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <input
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
            placeholder="Description"
            className="sm:col-span-3 px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
          <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white">
            Create Project
          </button>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 space-y-3">
          {projects.map((p) => (
            <button
              key={p.id}
              onClick={() => openProjectMemory(p.id)}
              className={`w-full text-left p-4 rounded-2xl border transition ${
                selected?.project?.id === p.id
                  ? "echo-surface border-blue-500/60"
                  : "echo-surface hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <FolderKanban className="h-4 w-4 text-sky-400" />
                  <span className="text-sm font-bold text-white">{p.name}</span>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-blue-500/15 text-sky-300">
                  {p.status}
                </span>
              </div>
              {p.description && <p className="text-xs text-slate-400 mt-1.5 line-clamp-2">{p.description}</p>}
              <div className="flex items-center gap-3 text-[11px] text-slate-400 mt-3">
                <span>{p.document_count} docs</span>
                <span>·</span>
                <span>{p.decision_count} events</span>
                {p.budget && (
                  <>
                    <span>·</span>
                    <span className="text-emerald-300 font-mono">{p.budget}</span>
                  </>
                )}
              </div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-8 echo-surface rounded-2xl p-6 space-y-5">
          {!selected ? (
            <p className="text-xs text-slate-400">Select a project to view its memory.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-800">
                <div>
                  <h2 className="text-xl font-bold text-white">{selected.project.name}</h2>
                  <p className="text-xs text-slate-400 mt-0.5">{selected.project.description}</p>
                </div>
                <button
                  onClick={() => navigate(`/chat?project=${selected.project.id}`)}
                  className="px-3.5 py-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 text-xs font-semibold text-white flex items-center gap-1.5"
                >
                  <MessageSquareText className="h-3.5 w-3.5" /> Query Project Memory
                </button>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-sky-400 mb-2">
                  Authorized Documents ({selected.documents.length})
                </h3>
                <div className="grid sm:grid-cols-2 gap-2.5">
                  {selected.documents.map((d: any) => (
                    <button
                      key={d.id}
                      onClick={() => navigate(`/knowledge?doc=${d.id}`)}
                      className="text-left p-3 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-blue-500/40"
                    >
                      <div className="text-xs font-semibold text-white truncate">{d.title}</div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {d.document_date || "Undated"} · {d.file_type} · {d.access_level}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-violet-400 mb-2">
                  Extracted Decisions & Changes ({selected.decisions.length})
                </h3>
                <div className="space-y-2 max-h-72 overflow-y-auto">
                  {selected.decisions.map((dec: any) => (
                    <div key={dec.id} className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 text-xs">
                      <div className="flex justify-between text-[10px] text-slate-400 mb-1">
                        <span className="font-semibold text-violet-300">{dec.event_type}</span>
                        <span className="font-mono">{dec.event_date || "—"}</span>
                      </div>
                      <div className="font-semibold text-white">{dec.title}</div>
                      <p className="text-slate-300 mt-0.5">{dec.description}</p>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
