import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Check,
  Copy,
  FileText,
  GitBranch,
  History,
  Mic,
  MicOff,
  Plus,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { MarkdownView } from "../components/MarkdownView";
import type { ChatMessage, Citation, ConversationSummary, Project } from "../types";

const SUGGESTED_PROMPTS = [
  "Explain the complete history of Project Alpha. What decisions were made, what changes happened and why?",
  "Why was the Project Alpha budget increased?",
  "What problems or risks were discussed in previous meetings?",
  "What responsibilities were assigned during the last meeting?",
];

export const ChatPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(searchParams.get("conv"));
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<string>(searchParams.get("project") || "");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);

  // Voice transcription state
  const [recording, setRecording] = useState(false);
  const [voiceMode, setVoiceMode] = useState<"idle" | "browser" | "server_audio">("idle");
  const [voiceTranscriptPreview, setVoiceTranscriptPreview] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [wasVoiceSend, setWasVoiceSend] = useState(false);
  const recognitionRef = useRef<any>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadConversations = async () => {
    const list = await apiRequest<ConversationSummary[]>("/chat/conversations");
    setConversations(list);
  };

  const loadConversationMessages = async (convId: string) => {
    const data = await apiRequest<{ messages: ChatMessage[] }>(`/chat/conversations/${convId}`);
    setMessages(data.messages);
    setActiveConvId(convId);
  };

  useEffect(() => {
    loadConversations();
    apiRequest<Project[]>("/projects").then(setProjects);
    const convParam = searchParams.get("conv");
    if (convParam) {
      loadConversationMessages(convParam).catch(() => {});
    }
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSend = async (textOverride?: string) => {
    const question = (textOverride ?? input).trim();
    if (!question || sending) return;
    setSending(true);
    setVoiceError(null);

    const optimisticUser: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: question,
      citations: [],
      cross_document_links: [],
      was_voice: wasVoiceSend,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setInput("");
    setVoiceTranscriptPreview(null);
    const usedVoice = wasVoiceSend;
    setWasVoiceSend(false);

    try {
      const res = await apiRequest<{
        conversation_id: string;
        message_id: string;
        answer: string;
        citations: Citation[];
        cross_document_links: any[];
      }>("/chat/query", {
        method: "POST",
        body: JSON.stringify({
          question,
          conversation_id: activeConvId,
          project_id: projectId || null,
          was_voice: usedVoice,
        }),
      });

      setActiveConvId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: res.message_id,
          role: "assistant",
          content: res.answer,
          citations: res.citations,
          cross_document_links: res.cross_document_links,
          was_voice: false,
          created_at: new Date().toISOString(),
        },
      ]);
      await loadConversations();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Failed to query memory";
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: `Error: ${msg}`,
          citations: [],
          cross_document_links: [],
          was_voice: false,
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const startVoiceCapture = async () => {
    setVoiceError(null);
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (SpeechRec) {
      try {
        const rec = new SpeechRec();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = "en-US";
        let finalText = "";

        rec.onresult = (event: any) => {
          let interim = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              finalText += transcript + " ";
            } else {
              interim += transcript;
            }
          }
          const combined = (finalText + interim).trim();
          setVoiceTranscriptPreview(combined);
          setInput(combined);
          setWasVoiceSend(true);
        };

        rec.onerror = (event: any) => {
          if (event.error === "not-allowed" || event.error === "service-not-allowed") {
            setVoiceError("Microphone access was denied. Allow microphone permissions in your browser.");
          } else {
            setVoiceError(`Speech recognition error: ${event.error}`);
          }
          setRecording(false);
          setVoiceMode("idle");
        };

        rec.onend = () => {
          setRecording(false);
          setVoiceMode("idle");
        };

        recognitionRef.current = rec;
        rec.start();
        setRecording(true);
        setVoiceMode("browser");
        return;
      } catch {
        // Fallback to MediaRecorder -> /api/voice/transcribe
      }
    }

    // Fallback: record audio clip and send to server transcription endpoint
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setVoiceError("Voice recording is not supported in this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        const form = new FormData();
        form.append("audio", blob, "question.webm");
        try {
          const res = await apiRequest<{ transcript: string }>("/voice/transcribe", {
            method: "POST",
            body: form,
          });
          setVoiceTranscriptPreview(res.transcript);
          setInput(res.transcript);
          setWasVoiceSend(true);
        } catch (err) {
          setVoiceError(
            err instanceof ApiError
              ? err.message
              : "Browser speech recognition unavailable and server transcription is not configured."
          );
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
      setVoiceMode("server_audio");
    } catch {
      setVoiceError("Microphone permission denied or no microphone available.");
    }
  };

  const stopVoiceCapture = () => {
    if (voiceMode === "browser" && recognitionRef.current) {
      recognitionRef.current.stop();
    }
    if (voiceMode === "server_audio" && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
    }
    setRecording(false);
    setVoiceMode("idle");
  };

  const deleteConv = async (id: string) => {
    await apiRequest(`/chat/conversations/${id}`, { method: "DELETE" });
    if (activeConvId === id) {
      setActiveConvId(null);
      setMessages([]);
    }
    await loadConversations();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 h-[calc(100vh-7.5rem)]">
      {/* Conversation Sidebar */}
      <div className="hidden lg:flex lg:col-span-3 flex-col echo-surface rounded-2xl p-4 overflow-hidden">
        <button
          onClick={() => {
            setActiveConvId(null);
            setMessages([]);
            setActiveCitation(null);
          }}
          className="w-full py-2.5 px-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center justify-center gap-2 transition mb-4"
        >
          <Plus className="h-4 w-4" /> New Memory Query
        </button>

        <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-1.5">
          <History className="h-3.5 w-3.5" /> Past Conversations
        </div>

        <div className="flex-1 overflow-y-auto space-y-1.5">
          {conversations.length === 0 ? (
            <p className="text-xs text-slate-500 py-4 text-center">No saved sessions yet.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center justify-between gap-2 px-3 py-2 rounded-xl border text-xs transition ${
                  activeConvId === c.id
                    ? "bg-blue-600/20 border-blue-500/40 text-white"
                    : "bg-slate-900/60 border-slate-800/80 text-slate-300 hover:bg-slate-800"
                }`}
              >
                <button
                  onClick={() => loadConversationMessages(c.id)}
                  className="flex-1 text-left truncate"
                >
                  {c.title}
                </button>
                <button
                  onClick={() => deleteConv(c.id)}
                  className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Main Chat Canvas */}
      <div className="lg:col-span-6 flex flex-col echo-surface rounded-2xl overflow-hidden">
        {/* Chat Top Filter Bar */}
        <div className="px-4 py-3 border-b border-slate-800/80 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-sky-400" />
            <span className="text-sm font-semibold text-white">AI Organizational Memory</span>
          </div>
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-200"
          >
            <option value="">All Authorized Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                Scope: {p.name}
              </option>
            ))}
          </select>
        </div>

        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto">
              <div className="h-12 w-12 rounded-2xl bg-gradient-to-br from-blue-500/20 to-violet-600/20 border border-blue-500/30 flex items-center justify-center mb-4">
                <Sparkles className="h-6 w-6 text-sky-400" />
              </div>
              <h2 className="text-base font-semibold text-white">Ask across documents, meetings, and time</h2>
              <p className="text-xs text-slate-400 mt-1.5">
                PROJECT ECHO retrieves semantically relevant chunks within your role permissions and synthesizes
                cross-document history with verifiable citations.
              </p>
              <div className="mt-5 grid grid-cols-1 gap-2 w-full">
                {SUGGESTED_PROMPTS.map((p) => (
                  <button
                    key={p}
                    onClick={() => handleSend(p)}
                    className="text-left p-3 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-slate-800 hover:border-blue-500/40 text-xs text-slate-200 transition"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[92%] rounded-2xl p-4 ${
                    msg.role === "user"
                      ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white"
                      : "bg-slate-900/90 border border-slate-800 text-slate-100"
                  }`}
                >
                  {msg.role === "user" ? (
                    <div>
                      {msg.was_voice && (
                        <span className="inline-flex items-center gap-1 text-[10px] uppercase tracking-wider text-sky-200 mb-1">
                          <Mic className="h-3 w-3" /> Voice Query
                        </span>
                      )}
                      <p className="text-sm">{msg.content}</p>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <MarkdownView
                        content={msg.content}
                        citations={msg.citations}
                        onCitationClick={(cit) => setActiveCitation(cit)}
                      />

                      {msg.cross_document_links && msg.cross_document_links.length > 0 && (
                        <div className="pt-2 border-t border-slate-800 space-y-1.5">
                          <div className="text-[11px] font-semibold text-violet-300 flex items-center gap-1.5">
                            <GitBranch className="h-3.5 w-3.5" /> Cross-Document Progression
                          </div>
                          {msg.cross_document_links.map((link, idx) => (
                            <div
                              key={idx}
                              className="text-[11px] text-slate-300 bg-slate-950/70 rounded-lg px-2.5 py-1.5 border border-slate-800"
                            >
                              <span className="text-white font-medium">{link.from_title}</span> ({link.from_date || "—"}) →{" "}
                              <span className="text-white font-medium">{link.to_title}</span> ({link.to_date || "—"}) ·{" "}
                              <span className="text-sky-300">{link.relationship}</span>
                            </div>
                          ))}
                        </div>
                      )}

                      <div className="pt-2 border-t border-slate-800 flex items-center justify-between gap-2">
                        <div className="flex flex-wrap gap-1.5">
                          {msg.citations?.map((cit) => (
                            <button
                              key={cit.chunk_id}
                              onClick={() => setActiveCitation(cit)}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-blue-500/15 hover:bg-blue-500/30 border border-blue-500/25 text-[11px] text-sky-300 transition"
                            >
                              [{cit.citation_index}] {cit.document_title}
                            </button>
                          ))}
                        </div>
                        <button
                          onClick={() => {
                            navigator.clipboard.writeText(msg.content);
                            setCopiedId(msg.id);
                            setTimeout(() => setCopiedId(null), 1500);
                          }}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 shrink-0"
                          title="Copy answer"
                        >
                          {copiedId === msg.id ? (
                            <Check className="h-3.5 w-3.5 text-emerald-400" />
                          ) : (
                            <Copy className="h-3.5 w-3.5" />
                          )}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-sky-400 px-2">
              <span className="h-2 w-2 rounded-full bg-sky-400 animate-ping" />
              Searching authorized vector memory & synthesizing cross-document context...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Voice Status + Composer */}
        <div className="p-3 border-t border-slate-800/80 bg-slate-950/60 space-y-2">
          {recording && (
            <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-rose-500/15 border border-rose-500/35 text-xs text-rose-200">
              <span className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-rose-500 animate-pulse" />
                Recording voice question... Speak clearly, then click Stop to review & edit before sending.
              </span>
              <button
                type="button"
                onClick={stopVoiceCapture}
                className="px-2.5 py-1 rounded-lg bg-rose-600 text-white font-semibold"
              >
                Stop
              </button>
            </div>
          )}

          {voiceTranscriptPreview && !recording && (
            <div className="px-3 py-1.5 rounded-lg bg-blue-500/10 border border-blue-500/25 text-[11px] text-sky-200 flex items-center justify-between">
              <span>Voice transcription ready below — edit if needed, then press Send to submit.</span>
              <button
                type="button"
                onClick={() => {
                  setVoiceTranscriptPreview(null);
                  setWasVoiceSend(false);
                }}
                className="text-slate-400 hover:text-white"
              >
                Clear tag
              </button>
            </div>
          )}

          {voiceError && (
            <div className="px-3 py-2 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-200">
              {voiceError}
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="flex items-center gap-2"
          >
            <button
              type="button"
              onClick={recording ? stopVoiceCapture : startVoiceCapture}
              title={recording ? "Stop voice recording" : "Speak question (requires explicit click)"}
              className={`p-2.5 rounded-xl border transition ${
                recording
                  ? "bg-rose-600 border-rose-500 text-white"
                  : "bg-slate-900 border-slate-700 text-slate-300 hover:text-white hover:border-blue-500/50"
              }`}
            >
              {recording ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>

            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about project decisions, budget changes, meeting history..."
              className="flex-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
            />

            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 hover:from-blue-500 hover:to-violet-500 text-sm font-semibold text-white disabled:opacity-50 flex items-center gap-1.5 transition"
            >
              <Send className="h-4 w-4" /> Send
            </button>
          </form>
        </div>
      </div>

      {/* Right Citation Evidence Inspector */}
      <div className="hidden lg:flex lg:col-span-3 flex-col echo-surface rounded-2xl p-4 overflow-y-auto">
        <div className="text-xs font-semibold uppercase tracking-wider text-sky-400 mb-3 flex items-center gap-1.5">
          <FileText className="h-3.5 w-3.5" /> Source Evidence Inspector
        </div>
        {!activeCitation ? (
          <div className="flex-1 flex items-center justify-center text-center text-xs text-slate-500 px-3">
            Click any citation badge like [1] in an AI response to inspect the exact supporting passage, similarity score, and source document.
          </div>
        ) : (
          <div className="space-y-3">
            <div className="p-3 rounded-xl bg-slate-900/90 border border-blue-500/30">
              <div className="text-xs font-bold text-white">
                [{activeCitation.citation_index}] {activeCitation.document_title}
              </div>
              <div className="text-[11px] text-slate-400 mt-1 space-y-0.5">
                <div>Date: {activeCitation.document_date || "Undated"}</div>
                <div>Project: {activeCitation.project_name || "General"}</div>
                {activeCitation.heading && <div>Section: {activeCitation.heading}</div>}
                <div className="font-mono text-sky-400">
                  Similarity: {(activeCitation.similarity_score * 100).toFixed(1)}%
                </div>
              </div>
            </div>
            <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800 text-xs text-slate-300 leading-relaxed whitespace-pre-wrap">
              {activeCitation.excerpt}
            </div>
            <button
              onClick={() => navigate(`/knowledge?doc=${activeCitation.document_id}`)}
              className="w-full py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-sky-300 transition"
            >
              Open Full Document →
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
