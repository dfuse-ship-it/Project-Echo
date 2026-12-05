import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Calendar, Clock, FileText, Filter, User as UserIcon } from "lucide-react";
import { apiRequest } from "../api/client";
import type { Department, Project, TimelineEvent } from "../types";

const BADGE_COLORS: Record<string, string> = {
  DECISION: "bg-blue-500/20 text-sky-300 border-blue-500/30",
  BUDGET_UPDATE: "bg-amber-500/20 text-amber-300 border-amber-500/30",
  REQUIREMENT_CHANGE: "bg-violet-500/20 text-violet-300 border-violet-500/30",
  MILESTONE: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30",
  ACTION_ITEM: "bg-cyan-500/20 text-cyan-300 border-cyan-500/30",
  RISK: "bg-rose-500/20 text-rose-300 border-rose-500/30",
  MEETING: "bg-indigo-500/20 text-indigo-300 border-indigo-500/30",
  DOCUMENT: "bg-slate-700/60 text-slate-300 border-slate-600",
};

export const TimelinePage: React.FC = () => {
  const navigate = useNavigate();
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [projectId, setProjectId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [eventType, setEventType] = useState("");
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);
  const [loading, setLoading] = useState(true);

  const loadTimeline = async () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (projectId) params.set("project_id", projectId);
    if (departmentId) params.set("department_id", departmentId);
    if (eventType) params.set("event_type", eventType);
    const qs = params.toString() ? `?${params.toString()}` : "";
    try {
      const res = await apiRequest<{ events: TimelineEvent[] }>(`/timeline${qs}`);
      setEvents(res.events);
      if (res.events.length > 0 && !selectedEvent) {
        setSelectedEvent(res.events[0]);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    apiRequest<Project[]>("/projects").then(setProjects);
    apiRequest<Department[]>("/departments").then(setDepartments);
  }, []);

  useEffect(() => {
    loadTimeline();
  }, [projectId, departmentId, eventType]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Historical Organizational Timeline</h1>
          <p className="text-sm text-slate-400">
            Chronological memory of meetings, decisions, requirement shifts, budget updates, and milestones.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Filter className="h-4 w-4 text-sky-400" />
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">All Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            value={departmentId}
            onChange={(e) => setDepartmentId(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>

          <select
            value={eventType}
            onChange={(e) => setEventType(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">All Event Types</option>
            <option value="MEETING">Meetings</option>
            <option value="DECISION">Decisions</option>
            <option value="BUDGET_UPDATE">Budget Updates</option>
            <option value="REQUIREMENT_CHANGE">Requirement Changes</option>
            <option value="MILESTONE">Milestones</option>
            <option value="ACTION_ITEM">Action Items</option>
            <option value="RISK">Risks</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 echo-surface rounded-2xl p-6 max-h-[72vh] overflow-y-auto">
          {loading ? (
            <p className="text-xs text-slate-400">Loading timeline...</p>
          ) : events.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              No chronological events found for the selected filters. Upload documents to populate history.
            </div>
          ) : (
            <div className="relative pl-6 border-l border-slate-700/80 space-y-5">
              {events.map((ev) => (
                <button
                  key={ev.id}
                  onClick={() => setSelectedEvent(ev)}
                  className={`w-full text-left relative p-4 rounded-2xl border transition ${
                    selectedEvent?.id === ev.id
                      ? "bg-blue-600/15 border-blue-500/50"
                      : "bg-slate-900/75 border-slate-800 hover:border-slate-700"
                  }`}
                >
                  <span className="absolute -left-[31px] top-5 h-3 w-3 rounded-full bg-sky-400 ring-4 ring-[#080F20]" />
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                    <span
                      className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${
                        BADGE_COLORS[ev.event_type] || BADGE_COLORS.DOCUMENT
                      }`}
                    >
                      {ev.event_type.replace("_", " ")}
                    </span>
                    <span className="text-xs font-mono text-slate-400 flex items-center gap-1">
                      <Calendar className="h-3 w-3 text-sky-400" /> {ev.event_date || "Undated"}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-white">{ev.title}</h3>
                  <p className="text-xs text-slate-300 mt-1 line-clamp-2">{ev.description}</p>
                  <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-400">
                    {ev.project_name && <span className="text-sky-300">{ev.project_name}</span>}
                    {ev.department_name && <span>{ev.department_name}</span>}
                    <span>Source: {ev.document_title}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-5 echo-surface rounded-2xl p-6">
          <div className="text-xs font-semibold uppercase tracking-wider text-sky-400 mb-3 flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5" /> Supporting Evidence Details
          </div>
          {!selectedEvent ? (
            <p className="text-xs text-slate-400">Select any timeline event to inspect its supporting record.</p>
          ) : (
            <div className="space-y-4">
              <div>
                <span
                  className={`inline-block text-[10px] font-semibold px-2.5 py-0.5 rounded-full border mb-2 ${
                    BADGE_COLORS[selectedEvent.event_type] || BADGE_COLORS.DOCUMENT
                  }`}
                >
                  {selectedEvent.event_type}
                </span>
                <h2 className="text-lg font-bold text-white">{selectedEvent.title}</h2>
                <div className="flex flex-wrap gap-3 text-xs text-slate-400 mt-1.5">
                  <span>Date: {selectedEvent.event_date || "Undated"}</span>
                  {selectedEvent.project_name && <span>Project: {selectedEvent.project_name}</span>}
                  {selectedEvent.owner && (
                    <span className="flex items-center gap-1 text-emerald-300">
                      <UserIcon className="h-3 w-3" /> {selectedEvent.owner}
                    </span>
                  )}
                </div>
              </div>

              <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 text-xs text-slate-200 leading-relaxed">
                {selectedEvent.description}
              </div>

              {selectedEvent.source_excerpt && (
                <div className="p-4 rounded-xl bg-blue-500/10 border border-blue-500/20">
                  <div className="text-[11px] font-semibold text-sky-300 mb-1">Original Source Excerpt</div>
                  <p className="text-xs text-slate-300 italic">"{selectedEvent.source_excerpt}"</p>
                </div>
              )}

              <button
                onClick={() => navigate(`/knowledge?doc=${selectedEvent.document_id}`)}
                className="w-full py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-sky-300 flex items-center justify-center gap-2 transition"
              >
                <FileText className="h-4 w-4" /> Open Source Document ({selectedEvent.document_title})
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
