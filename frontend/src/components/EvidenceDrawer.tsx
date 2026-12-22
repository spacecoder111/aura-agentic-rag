import { useState } from "react";
import { Check, Minus, X } from "lucide-react";
import type { Source, TraceStep } from "../lib/types";
import { cn, highlightTerms } from "../lib/utils";

interface EvidenceDrawerProps {
  sources: Source[];
  trace: TraceStep[];
  highlightedCitation: string | null;
  lastQuery: string;
  onOpenTrace: () => void;
  onCloseMobile?: () => void;
}

export function EvidenceDrawer({
  sources,
  trace,
  highlightedCitation,
  lastQuery,
  onOpenTrace,
  onCloseMobile,
}: EvidenceDrawerProps) {
  const [tab, setTab] = useState<"sources" | "trace">("sources");
  const totalLatency = trace.reduce((acc, t) => acc + (t.duration_ms || 0), 0);

  return (
    <div className="flex h-full flex-col bg-[var(--drawer)] border-l border-[var(--border)]">
      <div className="h-[52px] px-4 border-b border-[var(--border)] flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-4">
          <button
            onClick={() => setTab("sources")}
            className={cn(
              "text-[12.5px] font-medium py-1 relative cursor-pointer",
              tab === "sources" ? "text-[var(--ink)]" : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)]"
            )}
          >
            Sources{sources.length > 0 ? ` (${sources.length})` : ""}
            {tab === "sources" && (
              <span className="absolute -bottom-[14px] left-0 right-0 h-[1.5px] bg-[var(--ink)]" />
            )}
          </button>
          <button
            onClick={() => setTab("trace")}
            className={cn(
              "text-[12.5px] font-medium py-1 relative cursor-pointer",
              tab === "trace" ? "text-[var(--ink)]" : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)]"
            )}
          >
            Trace
            {tab === "trace" && (
              <span className="absolute -bottom-[14px] left-0 right-0 h-[1.5px] bg-[var(--ink)]" />
            )}
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          {trace.length > 0 && (
            <button
              onClick={onOpenTrace}
              className="text-[11.5px] font-medium text-[var(--ink-secondary)] hover:text-[var(--ink)] cursor-pointer"
            >
              Details
            </button>
          )}
          {onCloseMobile && (
            <button onClick={onCloseMobile} className="h-7 w-7 rounded flex items-center justify-center text-[var(--ink-muted)]">
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3.5 space-y-2.5">
        {tab === "sources" ? (
          sources.length === 0 ? (
            <div className="py-12 px-4 text-center text-[12.5px] text-[var(--ink-muted)]">
              Cited passages will appear here after your question runs.
            </div>
          ) : (
            sources.map((src) => {
              const isHot = highlightedCitation === src.citation_id;
              const num = (src.citation_id || "S1").replace("S", "");
              const tokens = highlightTerms(src.text, lastQuery);
              return (
                <div
                  key={src.citation_id || src.chunk_id}
                  id={`source-${src.citation_id}`}
                  className={cn(
                    "rounded-xl p-3 border transition",
                    isHot
                      ? "bg-[var(--surface-active)] border-[var(--border-strong)]"
                      : "bg-[var(--surface)] border-[var(--border)]"
                  )}
                >
                  <div className="flex items-center gap-2 mb-1.5">
                    <span
                      className="h-4.5 min-w-[18px] px-1 rounded text-[10px] font-mono-num font-semibold flex items-center justify-center shrink-0"
                      style={{ background: "var(--sage-bg)", color: "var(--sage-ink)" }}
                    >
                      {num}
                    </span>
                    <span className="text-[12px] font-medium text-[var(--ink)] truncate flex-1">
                      {src.filename}
                    </span>
                    {src.page !== null && src.page !== undefined && (
                      <span className="text-[11px] text-[var(--ink-muted)] tabular-nums shrink-0">
                        p.{src.page}
                      </span>
                    )}
                  </div>
                  <p className="text-[12px] leading-[1.58] text-[var(--ink-secondary)] line-clamp-5">
                    {tokens.map((tok, i) =>
                      tok.hit ? (
                        <mark
                          key={i}
                          className="rounded px-0.5"
                          style={{ background: "var(--mark-bg)", color: "var(--mark-ink)" }}
                        >
                          {tok.text}
                        </mark>
                      ) : (
                        <span key={i}>{tok.text}</span>
                      )
                    )}
                  </p>
                  <div className="mt-2 pt-2 border-t border-[var(--border)] flex justify-between text-[11px] text-[var(--ink-muted)] tabular-nums">
                    <span>Match {Math.round((src.score || 0) * 100)}%</span>
                    <span>
                      Vec {Math.round((src.dense_score || 0) * 100)} · BM25{" "}
                      {Math.round((src.lexical_score || 0) * 100)}
                    </span>
                  </div>
                </div>
              );
            })
          )
        ) : trace.length === 0 ? (
          <div className="py-12 px-4 text-center text-[12.5px] text-[var(--ink-muted)]">
            No trace yet.
          </div>
        ) : (
          <div className="kb-panel p-3.5 space-y-3">
            <div className="flex justify-between text-[12px] pb-2 border-b border-[var(--border)]">
              <span className="text-[var(--ink-muted)]">Total duration</span>
              <span className="font-mono-num font-medium">{totalLatency.toFixed(1)} ms</span>
            </div>
            {trace.map((step, i) => (
              <div key={`${step.node}-${i}`} className="flex items-start gap-2.5">
                <span
                  className={cn(
                    "h-4 w-4 rounded-full flex items-center justify-center border mt-0.5 shrink-0",
                    step.status === "completed"
                      ? "bg-[var(--sage-bg)] border-[var(--sage-ink)]/40 text-[var(--sage-ink)]"
                      : "bg-[var(--surface-recessed)] border-[var(--border-strong)] text-[var(--ink-faint)]"
                  )}
                >
                  {step.status === "completed" ? (
                    <Check className="h-2.5 w-2.5 stroke-[2.6]" />
                  ) : (
                    <Minus className="h-2.5 w-2.5" />
                  )}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex justify-between gap-2 text-[12px]">
                    <span className="font-medium text-[var(--ink)]">{step.label}</span>
                    <span className="font-mono-num text-[11px] text-[var(--ink-muted)]">
                      {step.duration_ms.toFixed(1)}ms
                    </span>
                  </div>
                  <p className="text-[11.5px] text-[var(--ink-muted)] mt-0.5 leading-snug">
                    {step.summary}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
