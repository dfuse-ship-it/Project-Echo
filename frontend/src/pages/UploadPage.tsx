import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, FileUp, Loader2, Shield, UploadCloud, XCircle } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Department, DocumentItem, Project } from "../types";

interface UploadEntry {
  id: string;
  file: File;
  status: "QUEUED" | "UPLOADING" | "PROCESSED" | "PROCESSING" | "FAILED";
  message?: string;
  docId?: string;
}

export const UploadPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [departmentId, setDepartmentId] = useState<string>("");
  const [projectId, setProjectId] = useState<string>("");
  const [documentDate, setDocumentDate] = useState<string>("");
  const [accessLevel, setAccessLevel] = useState<string>("ORG_WIDE");
  const [dragActive, setDragActive] = useState(false);
  const [queue, setQueue] = useState<UploadEntry[]>([]);

  useEffect(() => {
    apiRequest<Department[]>("/departments").then((depts) => {
      setDepartments(depts);
      if (user?.department_id) setDepartmentId(user.department_id);
    });
    apiRequest<Project[]>("/projects").then(setProjects);
  }, [user]);

  // Larger uploads are processed in the background. Keep the queue in sync so
  // it does not appear stuck at "Processing" after the upload request returns.
  const pendingDocumentIds = queue
    .filter((item) => item.status === "PROCESSING" && item.docId)
    .map((item) => item.docId as string)
    .join(",");

  useEffect(() => {
    if (!pendingDocumentIds) return;
    let cancelled = false;

    const refreshStatuses = async () => {
      const ids = pendingDocumentIds.split(",");
      const updates = await Promise.all(
        ids.map(async (id) => {
          try {
            const doc = await apiRequest<DocumentItem>(`/documents/${id}`);
            return { id, doc };
          } catch {
            return null;
          }
        })
      );
      if (cancelled) return;

      setQueue((current) =>
        current.map((item) => {
          const update = updates.find((entry) => entry?.id === item.docId);
          if (!update) return item;
          const { doc } = update;
          if (doc.processing_status === "PROCESSED") {
            return { ...item, status: "PROCESSED", message: `Indexed ${doc.chunk_count} chunk(s) · ${doc.file_type}` };
          }
          if (doc.processing_status === "FAILED") {
            return { ...item, status: "FAILED", message: doc.error_message || "Document processing failed" };
          }
          return item;
        })
      );
    };

    void refreshStatuses();
    const interval = window.setInterval(() => void refreshStatuses(), 2000);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, [pendingDocumentIds]);

  const uploadSingleFile = async (entryId: string, file: File) => {
    setQueue((prev) =>
      prev.map((q) => (q.id === entryId ? { ...q, status: "UPLOADING", message: "Extracting & embedding..." } : q))
    );

    const form = new FormData();
    form.append("file", file);
    if (departmentId) form.append("department_id", departmentId);
    if (projectId) form.append("project_id", projectId);
    if (documentDate) form.append("document_date", documentDate);
    form.append("access_level", accessLevel);

    try {
      const doc = await apiRequest<DocumentItem>("/documents/upload", {
        method: "POST",
        body: form,
      });
      setQueue((prev) =>
        prev.map((q) =>
          q.id === entryId
            ? {
                ...q,
                status: doc.processing_status === "PROCESSED" ? "PROCESSED" : "PROCESSING",
                docId: doc.id,
                message: `Indexed ${doc.chunk_count} chunk(s) · ${doc.file_type}`,
              }
            : q
        )
      );
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Upload failed";
      setQueue((prev) =>
        prev.map((q) => (q.id === entryId ? { ...q, status: "FAILED", message: msg } : q))
      );
    }
  };

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const newEntries: UploadEntry[] = Array.from(files).map((file) => ({
      id: `${file.name}-${Date.now()}-${Math.random()}`,
      file,
      status: "QUEUED",
    }));
    setQueue((prev) => [...newEntries, ...prev]);
    newEntries.forEach((entry) => uploadSingleFile(entry.id, entry.file));
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Upload Organizational Documents</h1>
        <p className="text-sm text-slate-400 mt-1">
          Supports PDF, DOCX, TXT, CSV, Markdown, and PPTX. Files are validated, extracted, chunked (~700 tokens),
          embedded into vector memory, and analyzed for meetings & decisions.
        </p>
      </div>

      {/* Metadata & Access Policy Controls */}
      <div className="echo-surface rounded-2xl p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">Department</label>
          <select
            value={departmentId}
            onChange={(e) => setDepartmentId(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">Select Department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">Project</label>
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">Cross-Organization / General</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Document Date (Optional)
          </label>
          <input
            type="date"
            value={documentDate}
            onChange={(e) => setDocumentDate(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5 flex items-center gap-1">
            <Shield className="h-3.5 w-3.5 text-violet-400" /> Access Policy
          </label>
          <select
            value={accessLevel}
            onChange={(e) => setAccessLevel(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="ORG_WIDE">Organization-Wide</option>
            <option value="DEPARTMENT">Department Only</option>
            <option value="PROJECT">Project Team / Manager</option>
            {user?.role !== "EMPLOYEE" && <option value="RESTRICTED">Restricted (Admin / Granted)</option>}
          </select>
        </div>
      </div>

      {/* Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => fileInputRef.current?.click()}
        className={`cursor-pointer rounded-3xl border-2 border-dashed p-12 text-center transition ${
          dragActive
            ? "border-sky-400 bg-blue-500/15"
            : "border-slate-700 hover:border-blue-500/60 echo-surface"
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt,.md,.markdown,.csv,.pptx"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="mx-auto h-14 w-14 rounded-2xl bg-gradient-to-br from-blue-500/25 to-violet-500/25 flex items-center justify-center mb-4">
          <UploadCloud className="h-7 w-7 text-sky-400" />
        </div>
        <h3 className="text-base font-semibold text-white">
          Drag & drop files here, or click to select
        </h3>
        <p className="text-xs text-slate-400 mt-1.5">
          Accepted formats: PDF, DOCX, TXT, CSV, Markdown (.md), PPTX · Duplicate content is automatically detected
        </p>
      </div>

      {/* Upload Queue */}
      {queue.length > 0 && (
        <div className="echo-surface rounded-2xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Ingestion Pipeline Status</h2>
          <div className="space-y-2.5">
            {queue.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between gap-4 p-3 rounded-xl bg-slate-900/80 border border-slate-800"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <FileUp className="h-4 w-4 text-sky-400 shrink-0" />
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-white truncate">{item.file.name}</div>
                    <div className="text-[11px] text-slate-400">{item.message || "Queued"}</div>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {item.status === "UPLOADING" || item.status === "PROCESSING" ? (
                    <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
                  ) : item.status === "PROCESSED" ? (
                    <>
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      {item.docId && (
                        <button
                          onClick={() => navigate(`/knowledge?doc=${item.docId}`)}
                          className="text-xs text-sky-400 hover:underline"
                        >
                          Inspect
                        </button>
                      )}
                    </>
                  ) : item.status === "FAILED" ? (
                    <XCircle className="h-4 w-4 text-rose-400" />
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
