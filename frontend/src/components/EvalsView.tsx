import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CheckCircle2, Play, XCircle } from "lucide-react";
import { api } from "../lib/api";
import type { EvalRun, ThemeMode, Workspace } from "../lib/types";
import { relativeTime } from "../lib/utils";

interface EvalsViewProps {
  workspace: Workspace | null;
  theme: ThemeMode;
}

export function EvalsView({ workspace, theme }: EvalsViewProps) {
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!workspace) return;
    api.listEvals(workspace.id).then(setRuns).catch(() => {});
  }, [workspace?.id]);

  const handleRun = async () => {
    if (!workspace || running) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.runEval(workspace.id);
      setRuns((prev) => [res, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Benchmark failed");
    } finally {
      setRunning(false);
    }
  };

  const latest = runs[0] || null;
  const chartData = latest
    ? latest.results.map((r) => ({
        name: r.category,
        Recall: Math.round(r.recall * 100),
        Grounding: Math.round(r.grounding * 100),
      }))
    : [];

  const isDark = theme === "dark";
  const recallColor = isDark ? "#f4f4f6" : "#111113";
  const groundColor = isDark ? "#5ec28f" : "#166534";
  const tickColor = isDark ? "#76767e" : "#787880";
  const gridColor = isDark ? "rgba(255,255,255,0.06)" : "rgba(0,0,0,0.06)";

  return (
    <div className="h-full overflow-y-auto px-6 md:px-10 py-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-[22px] font-semibold tracking-[-0.025em] text-[var(--ink)] leading-tight">
              Benchmarks
            </h1>
            <p className="text-[13.5px] text-[var(--ink-secondary)] mt-1">
              Retrieval recall, citation grounding, and end-to-end latency on {workspace?.name || "your workspace"}.
            </p>
          </div>
          <button
            onClick={handleRun}
            disabled={!workspace || running}
            className="h-8 px-3.5 rounded-md text-[12.5px] font-medium bg-[var(--ink)] text-[var(--bg)] hover:opacity-90 transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            {running ? "Running suite…" : "Run benchmark"}
          </button>
        </div>

        {error && (
          <div className="px-4 py-2.5 rounded-lg text-[13px] bg-[var(--danger-soft)] text-[var(--danger)] border border-[var(--danger)]/25">
            {error}
          </div>
        )}

        {!latest ? (
          <div className="kb-panel p-10 text-center space-y-2">
            <h2 className="text-[16px] font-semibold text-[var(--ink)]">
              No evaluation runs yet
            </h2>
            <p className="text-[13.5px] text-[var(--ink-muted)] max-w-md mx-auto leading-relaxed">
              Run the 6-case benchmark suite to measure retrieval recall, citation faithfulness, and latency against your indexed documents.
            </p>
          </div>
        ) : (
          <>
            {/* Executive KPI strip */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {[
                { label: "Pass rate", value: `${Math.round(latest.pass_rate * 100)}%` },
                { label: "Average recall", value: `${Math.round(latest.avg_recall * 100)}%` },
                { label: "Citation grounding", value: `${Math.round(latest.avg_grounding * 100)}%` },
                { label: "Average latency", value: `${Math.round(latest.avg_latency_ms)} ms` },
              ].map((kpi) => (
                <div key={kpi.label} className="kb-panel px-4 py-3.5">
                  <div className="text-[12px] text-[var(--ink-muted)]">{kpi.label}</div>
                  <div className="text-[26px] font-semibold tracking-[-0.03em] text-[var(--ink)] tabular-nums mt-1 leading-none">
                    {kpi.value}
                  </div>
                </div>
              ))}
            </div>

            {/* Chart */}
            <div className="p-5 kb-panel">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
                <h2 className="text-[14px] font-semibold text-[var(--ink)]">
                  Recall & Grounding by Category
                </h2>
                <div className="flex items-center gap-4 text-[12px] text-[var(--ink-muted)]">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ background: recallColor }} />
                    Recall
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ background: groundColor }} />
                    Grounding
                  </span>
                  <span>· {relativeTime(latest.created_at)}</span>
                </div>
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ bottom: 20, top: 4 }} barGap={4}>
                    <CartesianGrid stroke={gridColor} vertical={false} />
                    <XAxis
                      dataKey="name"
                      interval={0}
                      angle={-12}
                      textAnchor="end"
                      height={46}
                      axisLine={{ stroke: gridColor }}
                      tickLine={false}
                      tick={{ fill: tickColor, fontSize: 11.5 }}
                    />
                    <YAxis
                      domain={[0, 100]}
                      axisLine={false}
                      tickLine={false}
                      tick={{ fill: tickColor, fontSize: 11.5 }}
                      unit="%"
                    />
                    <Tooltip
                      contentStyle={{
                        background: isDark ? "#1d1d1b" : "#ffffff",
                        border: `1px solid ${isDark ? "#3d3b35" : "#e4e2da"}`,
                        borderRadius: 10,
                        fontSize: 12.5,
                        color: isDark ? "#eeede8" : "#171614",
                      }}
                    />
                    <Bar dataKey="Recall" fill={recallColor} radius={[4, 4, 0, 0]} maxBarSize={32} />
                    <Bar dataKey="Grounding" fill={groundColor} radius={[4, 4, 0, 0]} maxBarSize={32} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Results table */}
            <div className="kb-panel overflow-x-auto">
              <table className="w-full text-left border-collapse min-w-[640px]">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[11.5px] font-medium text-[var(--ink-muted)]">
                    <th className="py-3 pl-5 pr-3">Status</th>
                    <th className="py-3 px-3">Evaluation query</th>
                    <th className="py-3 px-3">Category</th>
                    <th className="py-3 px-3 text-right">Recall</th>
                    <th className="py-3 px-3 text-right">Grounding</th>
                    <th className="py-3 pl-3 pr-5 text-right">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {latest.results.map((r, i) => (
                    <tr key={i} className="hover:bg-[var(--surface-subtle)] transition">
                      <td className="py-3 pl-5 pr-3">
                        {r.passed ? (
                          <span className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--ok)]">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Pass
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--danger)]">
                            <XCircle className="h-3.5 w-3.5" /> Review
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-3 text-[13px] text-[var(--ink)]">{r.query}</td>
                      <td className="py-3 px-3 text-[12.5px] text-[var(--ink-muted)] whitespace-nowrap">
                        {r.category}
                      </td>
                      <td className="py-3 px-3 text-[12.5px] text-right font-mono-num text-[var(--ink)]">
                        {Math.round(r.recall * 100)}%
                      </td>
                      <td className="py-3 px-3 text-[12.5px] text-right font-mono-num text-[var(--ink)]">
                        {Math.round(r.grounding * 100)}%
                      </td>
                      <td className="py-3 pl-3 pr-5 text-[12.5px] text-right font-mono-num text-[var(--ink-muted)]">
                        {Math.round(r.latency_ms)} ms
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
