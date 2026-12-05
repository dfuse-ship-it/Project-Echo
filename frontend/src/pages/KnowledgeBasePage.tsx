import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Download,
  FileText,
  Layers,
  Lock,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";
import { apiRequest, downloadDocumentFile } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DocumentItem } from "../types";

export const KnowledgeBasePage: React.FC = () => {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selected, setSelected] = useState<DocumentItem | null>(null);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadDocs = async (q = "") => {
    setLoading(true);
    try {
      const qs = q ? `?search=${encodeURIComponent(q)}` : "";
      const list = await apiRequest<DocumentItem[]>(`/documents${qs}`);
      setDocs(list);
      const paramDocId = searchParams.get("doc");
      if (paramDocId) {
        openDetail(paramDocId);
      } else if (list.length > 0 && !selected) {
        openDetail(list[0].id);
      }
    } finally {
      setLoading(false);
    }
  };

  const openDetail = async (id: string) => {
    setDetailLoading(true);
    setSearchParams({ doc: id });
    try {
      const detail = await apiRequest<DocumentItem>(`/documents/${id}`);
      setSelected(detail);
    } catch (e: any) {
      setFeedback(e.message || "Unable to open document");
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    loadDocs();
  }, []);

  const handleDelete = async (doc: DocumentItem) => {
    try {
      await apiRequest(`/documents/${doc.id}`, { method: "DELETE" });
      setFeedback(`Deleted '${doc.title}'`);
      setSelected(null);
      await loadDocs(search);
    } catch (e: any) {
      setFeedback(e.message || "Delete failed");
    }
  };

  const handleReprocess = async (doc: DocumentItem) => {
    try {
      await apiRequest(`/documents/${doc.id}/process`, { method: "POST" });
      setFeedback(`Reprocessed '${doc.title}'`);
      await openDetail(doc.id);
      await loadDocs(search);
    } catch (e: any) {
      setFeedback(e.message || "Reprocess failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Knowledge Base</h1>
          <p className="text-sm text-slate-400">
            Browse authorized documents, extracted text, semantic chunks, and access policies.
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadDocs(search);
          }}
          className="flex gap-2"
        >
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter documents..."
              className="pl-9 pr-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white focus:outline-none focus:border-blue-500"
            />
          </div>
          <button
            type="submit"
            className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white"
          >
            Filter
          </button>
        </form>
      </div>

      {feedback && (
        <div className="px-4 py-2.5 rounded-xl bg-blue-500/15 border border-blue-500/30 text-xs text-sky-200 flex justify-between">
          <span>{feedback}</span>
          <button onClick={() => setFeedback(null)} className="text-slate-300 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left List */}
        <div className="lg:col-span-5 echo-surface rounded-2xl p-4 space-y-2 max-h-[72vh] overflow-y-auto">
          {loading ? (
            <p className="text-xs text-slate-400 p-4">Loading knowledge base...</p>
          ) : docs.length === 0 ? (
            <p className="text-xs text-slate-400 p-4">No authorized documents found.</p>
          ) : (
            docs.map((doc) => (
              <button
                key={doc.id}
                onClick={() => openDetail(doc.id)}
                className={`w-full text-left p-3.5 rounded-xl border transition ${
                  selected?.id === doc.id
                    ? "bg-blue-600/20 border-blue-500/50"
                    : "bg-slate-900/70 border-slate-800 hover:border-slate-700"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <FileText className="h-4 w-4 text-sky-400 shrink-0" />
                    <span className="text-sm font-semibold text-white truncate">{doc.title}</span>
                  </div>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-sky-300 shrink-0">
                    {doc.file_type}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2 mt-2 text-[11px] text-slate-400">
                  <span>{doc.document_date || "Undated"}</span>
                  <span>·</span>
                  <span>{doc.project_name || doc.department_name || "General"}</span>
                  <span>·</span>
                  <span className="inline-flex items-center gap-1 text-violet-300">
                    <Lock className="h-3 w-3" /> {doc.access_level}
                  </span>
                </div>
              </button>
            ))
          )}
        </div>

        {/* Right Detail Inspector */}
        <div className="lg:col-span-7 echo-surface rounded-2xl p-5 max-h-[72vh] overflow-y-auto">
          {detailLoading ? (
            <p className="text-xs text-slate-400">Loading document details...</p>
          ) : !selected ? (
            <div className="h-64 flex items-center justify-center text-xs text-slate-400">
              Select a document to inspect extracted content, summary, and vector chunks.
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-slate-800">
                <div>
                  <h2 className="text-lg font-bold text-white">{selected.title}</h2>
                  <p className="text-xs text-slate-400 mt-1">
                    {selected.original_filename} · Uploaded by {selected.uploaded_by_name || "User"} ·{" "}
                    {selected.chunk_count} chunk(s) · Status:{" "}
                    <span className="text-emerald-400 font-semibold">{selected.processing_status}</span>
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => downloadDocumentFile(selected.id, selected.original_filename)}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-white flex items-center gap-1.5"
                  >
                    <Download className="h-3.5 w-3.5 text-sky-400" /> Original
                  </button>
                  {(user?.role === "ADMINISTRATOR" || user?.role === "MANAGER") && (
                    <button
                      onClick={() => handleReprocess(selected)}
                      className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-white flex items-center gap-1.5"
                    >
                      <RefreshCw className="h-3.5 w-3.5 text-violet-400" /> Re-index
                    </button>
                  )}
                  {(user?.role === "ADMINISTRATOR" || user?.id === selected.uploaded_by_id) && (
                    <button
                      onClick={() => handleDelete(selected)}
                      className="px-3 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-xs text-rose-300 flex items-center gap-1.5"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Delete
                    </button>
                  )}
                </div>
              </div>

              {selected.summary && (
                <div className="p-3.5 rounded-xl bg-blue-500/10 border border-blue-500/20">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-sky-400 mb-1">
                    Extracted Summary
                  </div>
                  <p className="text-xs text-slate-200 leading-relaxed">{selected.summary}</p>
                </div>
              )}

              {selected.topics && selected.topics.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {selected.topics.map((t) => (
                    <span
                      key={t}
                      className="px-2.5 py-0.5 rounded-full bg-violet-500/15 border border-violet-500/30 text-[11px] text-violet-200"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              )}

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
                  <Layers className="h-3.5 w-3.5 text-sky-400" /> Indexed Knowledge Chunks ({selected.chunks?.length || 0})
                </h3>
                <div className="space-y-2.5">
                  {(selected.chunks || []).map((chunk) => (
                    <div
                      key={chunk.id}
                      className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800 text-xs"
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="font-semibold text-sky-300">
                          Chunk #{chunk.chunk_index + 1} {chunk.heading ? `· ${chunk.heading}` : ""}
                        </span>
                        <span className="font-mono text-[10px] text-slate-500">
                          {chunk.token_count} tokens
                        </span>
                      </div>
                      <p className="text-slate-300 whitespace-pre-wrap leading-relaxed">{chunk.content}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
