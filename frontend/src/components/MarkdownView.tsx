import React from "react";
import type { Citation } from "../types";

interface MarkdownViewProps {
  content: string;
  citations?: Citation[];
  onCitationClick?: (citation: Citation) => void;
}

export const MarkdownView: React.FC<MarkdownViewProps> = ({
  content,
  citations = [],
  onCitationClick,
}) => {
  const citationMap = new Map<number, Citation>();
  citations.forEach((c) => citationMap.set(c.citation_index, c));

  const renderInline = (text: string) => {
    const parts = text.split(/(\*\*[^*]+\*\*|\[\d+\])/g);
    return parts.map((part, idx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={idx} className="font-semibold text-white">
            {part.slice(2, -2)}
          </strong>
        );
      }
      const citeMatch = part.match(/^\[(\d+)\]$/);
      if (citeMatch) {
        const num = Number(citeMatch[1]);
        const cit = citationMap.get(num);
        if (cit && onCitationClick) {
          return (
            <button
              key={idx}
              type="button"
              onClick={() => onCitationClick(cit)}
              title={`${cit.document_title}${cit.document_date ? ` (${cit.document_date})` : ""}`}
              className="mx-0.5 inline-flex items-center rounded-md bg-blue-500/20 px-1.5 py-0.5 text-[11px] font-mono font-semibold text-sky-300 ring-1 ring-blue-400/30 hover:bg-blue-500/35 transition"
            >
              [{num}]
            </button>
          );
        }
        return (
          <span
            key={idx}
            className="mx-0.5 inline-flex rounded bg-slate-800 px-1 text-[11px] font-mono text-sky-300"
          >
            {part}
          </span>
        );
      }
      return <React.Fragment key={idx}>{part}</React.Fragment>;
    });
  };

  const lines = content.split("\n");
  return (
    <div className="space-y-2 text-sm leading-relaxed text-slate-200">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-1" />;
        if (trimmed.startsWith("### ")) {
          return (
            <h4 key={i} className="pt-2 text-xs font-semibold uppercase tracking-wider text-sky-400">
              {trimmed.slice(4)}
            </h4>
          );
        }
        if (trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
          const title = trimmed.replace(/^#+\s+/, "");
          return (
            <h3 key={i} className="pt-2 text-base font-semibold text-white">
              {title}
            </h3>
          );
        }
        if (trimmed.startsWith("> ")) {
          return (
            <div
              key={i}
              className="rounded-lg border border-violet-500/25 bg-violet-500/10 px-3 py-2 text-xs text-violet-200"
            >
              {renderInline(trimmed.slice(2))}
            </div>
          );
        }
        if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
          return (
            <div key={i} className="flex items-start gap-2 pl-1">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-400" />
              <span>{renderInline(trimmed.slice(2))}</span>
            </div>
          );
        }
        return <p key={i}>{renderInline(trimmed)}</p>;
      })}
    </div>
  );
};
