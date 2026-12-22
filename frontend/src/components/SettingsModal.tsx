import { useEffect, useState } from "react";
import { Check, X } from "lucide-react";
import { api } from "../lib/api";
import type { SystemStatus } from "../lib/types";
import { cn } from "../lib/utils";

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  status: SystemStatus | null;
  topK: number;
  alpha: number;
  onChangeTopK: (v: number) => void;
  onChangeAlpha: (v: number) => void;
  onRefreshStatus: () => Promise<void>;
}

export function SettingsModal({
  open,
  onClose,
  status,
  topK,
  alpha,
  onChangeTopK,
  onChangeAlpha,
  onRefreshStatus,
}: SettingsModalProps) {
  const [provider, setProvider] = useState("auto");
  const [geminiKey, setGeminiKey] = useState("");
  const [geminiModel, setGeminiModel] = useState("gemini-2.5-flash");
  const [openaiKey, setOpenaiKey] = useState("");
  const [openaiModel, setOpenaiModel] = useState("gpt-4o-mini");
  const [openaiBaseUrl, setOpenaiBaseUrl] = useState("https://api.openai.com/v1");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    if (status?.llm) {
      setProvider(status.llm.provider);
      setGeminiModel(status.llm.gemini_model);
      setOpenaiModel(status.llm.openai_model);
      setOpenaiBaseUrl(status.llm.openai_base_url);
    }
  }, [status, open]);

  if (!open) return null;

  const handleSave = async () => {
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        provider,
        gemini_model: geminiModel,
        openai_model: openaiModel,
        openai_base_url: openaiBaseUrl,
      };
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (openaiKey.trim()) payload.openai_api_key = openaiKey.trim();
      await api.updateSettings(payload);
      await onRefreshStatus();
      setGeminiKey("");
      setOpenaiKey("");
      setSaved(true);
      setTimeout(() => setSaved(false), 1800);
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      await handleSave();
      const res = await api.testSettings();
      if (res.ok) {
        setTestResult({ ok: true, text: `Connected to ${res.provider}` });
      } else {
        setTestResult({ ok: false, text: res.error || "Connection failed" });
      }
    } catch (err) {
      setTestResult({ ok: false, text: err instanceof Error ? err.message : "Test failed" });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/30 backdrop-blur-[2px]" onClick={onClose} />
      <div
        className="relative z-10 w-full max-w-lg rounded-2xl bg-[var(--surface)] border border-[var(--border)] overflow-hidden max-h-[88vh] flex flex-col"
        style={{ boxShadow: "var(--shadow-modal)" }}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border)]">
          <div>
            <h2 className="text-[15.5px] font-semibold text-[var(--ink)] leading-tight">
              Settings
            </h2>
            <p className="text-[12px] text-[var(--ink-muted)] mt-0.5">
              Active engine: {status?.llm.active_provider || "local-grounded"}
            </p>
          </div>
          <button
            onClick={onClose}
            className="h-8 w-8 rounded-lg flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-6 py-5 overflow-y-auto space-y-6">
          {/* Retrieval */}
          <div className="space-y-3">
            <div className="text-[12.5px] font-semibold text-[var(--ink)]">Retrieval tuning</div>
            <div className="p-4 rounded-xl bg-[var(--bg)] border border-[var(--border)] space-y-4">
              <div>
                <div className="flex justify-between text-[12.5px] mb-1.5">
                  <span className="text-[var(--ink-secondary)]">Passages retrieved (Top-K)</span>
                  <span className="font-mono-num font-medium text-[var(--ink)]">{topK}</span>
                </div>
                <input
                  type="range"
                  min={2}
                  max={14}
                  value={topK}
                  onChange={(e) => onChangeTopK(Number(e.target.value))}
                  className="w-full accent-[var(--accent)]"
                />
              </div>
              <div>
                <div className="flex justify-between text-[12.5px] mb-1.5">
                  <span className="text-[var(--ink-secondary)]">Dense vs. keyword balance</span>
                  <span className="font-mono-num text-[var(--ink-muted)]">
                    {Math.round(alpha * 100)}% dense · {Math.round((1 - alpha) * 100)}% BM25
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={alpha}
                  onChange={(e) => onChangeAlpha(Number(e.target.value))}
                  className="w-full accent-[var(--accent)]"
                />
              </div>
            </div>
          </div>

          {/* Model provider */}
          <div className="space-y-3">
            <div className="text-[12.5px] font-semibold text-[var(--ink)]">Model provider</div>
            <div className="grid grid-cols-3 gap-1.5 p-1 rounded-xl bg-[var(--surface-subtle)] border border-[var(--border)]">
              {["auto", "gemini", "openai"].map((p) => (
                <button
                  key={p}
                  onClick={() => setProvider(p)}
                  className={cn(
                    "py-1.5 rounded-lg text-[12px] font-medium capitalize transition cursor-pointer",
                    provider === p
                      ? "bg-[var(--surface)] text-[var(--ink)] shadow-sm border border-[var(--border)]"
                      : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)]"
                  )}
                >
                  {p}
                </button>
              ))}
            </div>

            <div className="p-4 rounded-xl bg-[var(--bg)] border border-[var(--border)] space-y-3">
              <div>
                <label className="text-[12px] font-medium text-[var(--ink-secondary)] flex items-center justify-between mb-1">
                  <span>Gemini API key</span>
                  {status?.llm.gemini_configured && (
                    <span className="text-[11px] text-[var(--ok)]">Configured</span>
                  )}
                </label>
                <input
                  type="password"
                  value={geminiKey}
                  onChange={(e) => setGeminiKey(e.target.value)}
                  placeholder="AIza… (kept in server memory only)"
                  className="w-full h-9 rounded-lg bg-[var(--surface)] border border-[var(--border)] px-3 text-[12.5px] text-[var(--ink)] outline-none focus:border-[var(--accent)]"
                />
              </div>
              <div>
                <label className="text-[12px] font-medium text-[var(--ink-secondary)] block mb-1">
                  Gemini model
                </label>
                <input
                  value={geminiModel}
                  onChange={(e) => setGeminiModel(e.target.value)}
                  className="w-full h-9 rounded-lg bg-[var(--surface)] border border-[var(--border)] px-3 text-[12.5px] font-mono-num text-[var(--ink)] outline-none focus:border-[var(--accent)]"
                />
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[var(--bg)] border border-[var(--border)] space-y-3">
              <div>
                <label className="text-[12px] font-medium text-[var(--ink-secondary)] flex items-center justify-between mb-1">
                  <span>OpenAI-compatible key</span>
                  {status?.llm.openai_configured && (
                    <span className="text-[11px] text-[var(--ok)]">Configured</span>
                  )}
                </label>
                <input
                  type="password"
                  value={openaiKey}
                  onChange={(e) => setOpenaiKey(e.target.value)}
                  placeholder="sk-… (OpenAI, Groq, OpenRouter, Ollama)"
                  className="w-full h-9 rounded-lg bg-[var(--surface)] border border-[var(--border)] px-3 text-[12.5px] text-[var(--ink)] outline-none focus:border-[var(--accent)]"
                />
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <input
                  value={openaiModel}
                  onChange={(e) => setOpenaiModel(e.target.value)}
                  placeholder="gpt-4o-mini"
                  className="h-9 rounded-lg bg-[var(--surface)] border border-[var(--border)] px-3 text-[12px] font-mono-num text-[var(--ink)] outline-none focus:border-[var(--accent)]"
                />
                <input
                  value={openaiBaseUrl}
                  onChange={(e) => setOpenaiBaseUrl(e.target.value)}
                  placeholder="https://api.openai.com/v1"
                  className="h-9 rounded-lg bg-[var(--surface)] border border-[var(--border)] px-3 text-[12px] font-mono-num text-[var(--ink)] outline-none focus:border-[var(--accent)]"
                />
              </div>
            </div>
            <div className="p-3 rounded-xl bg-[var(--bg)] border border-[var(--border)] flex items-center justify-between text-[12px]">
              <span className="text-[var(--ink-secondary)]">OCR Engine</span>
              <span className="font-mono-num text-[var(--ink)]">
                {status?.ocr_available
                  ? status.ocr_version || "Tesseract ready"
                  : "Not available"}
              </span>
            </div>

            {testResult && (
              <div
                className="px-3 py-2 rounded-lg text-[12px] border"
                style={{
                  background: testResult.ok ? "var(--ok-soft)" : "var(--danger-soft)",
                  borderColor: testResult.ok ? "rgba(94,194,143,0.3)" : "rgba(229,107,115,0.3)",
                  color: testResult.ok ? "var(--ok)" : "var(--danger)",
                }}
              >
                {testResult.text}
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 px-6 py-3.5 border-t border-[var(--border)] bg-[var(--surface-subtle)]">
          <button
            onClick={handleTest}
            disabled={testing || saving}
            className="h-9 px-3.5 rounded-lg text-[12.5px] font-medium border border-[var(--border-strong)] text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer disabled:opacity-50"
          >
            {testing ? "Testing…" : "Test API key"}
          </button>
          <div className="flex items-center gap-2">
            <button
              onClick={onClose}
              className="h-9 px-4 rounded-lg text-[13px] font-medium text-[var(--ink-secondary)] hover:bg-[var(--surface-hover)] cursor-pointer"
            >
              Cancel
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              className="h-9 px-5 rounded-lg text-[13px] font-medium bg-[var(--accent)] text-[var(--bg)] hover:opacity-90 transition flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
            >
              {saved ? (
                <>
                  <Check className="h-3.5 w-3.5" /> Saved
                </>
              ) : saving ? (
                "Saving…"
              ) : (
                "Save changes"
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
