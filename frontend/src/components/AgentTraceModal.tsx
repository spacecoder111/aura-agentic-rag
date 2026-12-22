import { Check, Minus, X } from "lucide-react";
import type { TraceStep } from "../lib/types";
import { cn } from "../lib/utils";

interface AgentTraceModalProps {
  open: boolean;
  trace: TraceStep[];
  onClose: () => void;
}

export function AgentTraceModal({ open, trace, onClose }: AgentTraceModalProps) {
  if (!open) return null;
  const totalMs = trace.reduce((sum, s) => sum + (s.duration_ms || 0), 0);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/30 backdrop-blur-[2px]" onClick={onClose} />
      <div
        className="relative z-10 w-full max-w-2xl rounded-2xl bg-[var(--surface)] border border-[var(--border)] overflow-hidden max-h-[85vh] flex flex-col"
        style={{ boxShadow: "var(--shadow-modal)" }}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border)]">
          <div>
            <h2 className="text-[15.5px] font-semibold text-[var(--ink)] leading-tight">
              Execution trace
            </h2>
            <p className="text-[12px] text-[var(--ink-muted)] tabular-nums mt-0.5">
              {trace.length} pipeline stages · {totalMs.toFixed(1)} ms total
            </p>
          </div>
          <button
            onClick={onClose}
            className="h-8 w-8 rounded-lg flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-6 py-5 overflow-y-auto">
          <div className="relative pl-8 space-y-5">
            <div className="absolute left-[11px] top-2 bottom-2 w-px bg-[var(--border)]" />
            {trace.map((step, i) => (
              <div key={`${step.node}-${i}`} className="relative">
                <span
                  className={cn(
                    "absolute -left-8 top-0.5 h-6 w-6 rounded-full flex items-center justify-center border",
                    step.status === "completed"
                      ? "bg-[var(--ok-soft)] border-[var(--ok)] text-[var(--ok)]"
                      : "bg-[var(--surface-subtle)] border-[var(--border-strong)] text-[var(--ink-faint)]"
                  )}
                >
                  {step.status === "completed" ? (
                    <Check className="h-3 w-3 stroke-[2.6]" />
                  ) : (
                    <Minus className="h-3 w-3" />
                  )}
                </span>
                <div className="flex items-baseline justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-[13.5px] font-semibold text-[var(--ink)]">
                      {step.label}
                    </span>
                    <span className="text-[11px] text-[var(--ink-muted)] capitalize">
                      {step.status}
                    </span>
                  </div>
                  <span className="text-[12px] font-mono-num text-[var(--ink-muted)]">
                    {step.duration_ms.toFixed(1)} ms
                  </span>
                </div>
                <p className="text-[13px] text-[var(--ink-secondary)] mt-0.5 leading-relaxed">
                  {step.summary}
                </p>
                {step.details && Object.keys(step.details).length > 0 && (
                  <pre className="mt-2 p-3 rounded-lg bg-[var(--surface-subtle)] border border-[var(--border)] text-[11px] font-mono-num text-[var(--ink-secondary)] overflow-x-auto">
                    {JSON.stringify(step.details, null, 2)}
                  </pre>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
