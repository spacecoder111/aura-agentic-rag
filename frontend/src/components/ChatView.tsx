import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Check,
  Copy,
  Download,
  FileText,
  Globe,
  Loader2,
  Paperclip,
  Square,
  ThumbsDown,
  ThumbsUp,
  X,
} from "lucide-react";
import type {
  ChatMessage,
  ChatMode,
  ConversationSummary,
  DocumentItem,
  Source,
  SystemStatus,
  TraceStep,
  Workspace,
} from "../lib/types";
import { cn, formatNumber } from "../lib/utils";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface UploadFeedback {
  kind: "ok" | "err";
  text: string;
}

interface ChatViewProps {
  workspace: Workspace | null;
  documents: DocumentItem[];
  conversations: ConversationSummary[];
  status: SystemStatus | null;
  mode: ChatMode;
  onChangeMode: (mode: ChatMode) => void;
  messages: ChatMessage[];
  streaming: boolean;
  liveTrace: TraceStep[];
  onSend: (query: string) => void;
  onStop: () => void;
  onSelectConversation: (id: string) => void;
  onUploadFiles: (files: FileList) => Promise<{ uploaded: DocumentItem[]; errors: Array<{ filename: string; error: string }> }>;
  onOpenLibrary: () => void;
  onOpenSettings: () => void;
  onOpenAddSource: (tab: "url" | "paste") => void;
  onOpenGraph: () => void;
  onOpenEvals: () => void;
  onCitationClick: (citationId: string, sources?: Source[]) => void;
  onInspectTrace: (trace: TraceStep[]) => void;
  onFeedback: (messageId: string, feedback: number) => void;
  exportUrl: string | null;
}

export function ChatView({
  workspace,
  documents,
  status,
  mode,
  onChangeMode,
  messages,
  streaming,
  liveTrace,
  onSend,
  onStop,
  onUploadFiles,
  onOpenLibrary,
  onOpenSettings,
  onOpenAddSource,
  onCitationClick,
  onInspectTrace,
  onFeedback,
  exportUrl,
}: ChatViewProps) {
  const [input, setInput] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadFeedback, setUploadFeedback] = useState<UploadFeedback | null>(null);
  const [dragging, setDragging] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, streaming]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 150)}px`;
  }, [input]);

  const submit = () => {
    const q = input.trim();
    if (!q || streaming) return;
    setInput("");
    onSend(q);
  };

  const handleCopy = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const handleAttach = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setUploadFeedback(null);
    try {
      const res = await onUploadFiles(files);
      if (res.uploaded.length > 0) {
        const names = res.uploaded.map((d) => d.filename).join(", ");
        const totalChunks = res.uploaded.reduce((s, d) => s + d.chunks, 0);
        const ocrUsed = res.uploaded.some((d) => d.ocr_used);
        setUploadFeedback({
          kind: "ok",
          text: `Indexed ${names} (${totalChunks} passages${ocrUsed ? " · OCR used" : ""}). Ready to ask!`,
        });
      } else if (res.errors.length > 0) {
        setUploadFeedback({
          kind: "err",
          text: `${res.errors[0].filename}: ${res.errors[0].error}`,
        });
      }
    } catch (err) {
      setUploadFeedback({
        kind: "err",
        text: err instanceof Error ? err.message : "Upload failed.",
      });
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const currentStep = liveTrace[liveTrace.length - 1];
  const llmReady = Boolean(status?.llm.ready);

  return (
    <div
      className="flex flex-col h-full min-h-0 bg-[var(--bg)] relative"
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDragging(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleAttach(e.dataTransfer.files);
      }}
    >
      <input
        ref={fileRef}
        type="file"
        multiple
        accept=".pdf,.docx,.md,.txt,.csv,.json,.html,.htm,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp"
        className="hidden"
        onChange={(e) => handleAttach(e.target.files)}
      />

      {dragging && (
        <div className="absolute inset-0 z-30 bg-black/75 border-2 border-dashed border-[var(--ink-secondary)] flex items-center justify-center pointer-events-none">
          <div className="text-[15px] font-medium text-[var(--ink)]">
            Drop PDFs, scanned images, DOCX, or text files to attach & index
          </div>
        </div>
      )}

      {/* Subtle setup notice only when no LLM API key is configured */}
      {status && !llmReady && (
        <div className="px-7 py-2.5 border-b border-[var(--border)] bg-[var(--surface-elevated)] flex flex-wrap items-center justify-between gap-2 text-[12.5px]">
          <span className="text-[var(--ink-secondary)]">
            No LLM API key configured — retrieval & OCR work immediately, add your{" "}
            <code className="font-mono-num text-[11.5px] text-[var(--ink)]">GEMINI_API_KEY</code> or OpenAI key for answers.
          </span>
          <button
            onClick={onOpenSettings}
            className="text-[12px] font-medium text-[var(--ink)] underline underline-offset-2 cursor-pointer"
          >
            Open Settings
          </button>
        </div>
      )}

      <div className="flex-1 overflow-y-auto px-7 py-7">
        <div className="max-w-[780px] mx-auto">
          {messages.length === 0 ? (
            <div className="space-y-6 pt-6">
              <div>
                <h1 className="text-[22px] font-semibold tracking-[-0.025em] text-[var(--ink)]">
                  {workspace ? `Ask ${workspace.name}` : "Aura Assistant"}
                </h1>
                <p className="text-[13.5px] text-[var(--ink-muted)] mt-1 tabular-nums">
                  {workspace
                    ? `${documents.length} file${documents.length === 1 ? "" : "s"} · ${formatNumber(workspace.chunk_count)} passages indexed`
                    : "Attach a PDF, scanned image, DOCX, or note below to create a workspace and start asking."}
                  {status?.ocr_available ? " · Tesseract OCR ready" : ""}
                </p>
              </div>

              {documents.length === 0 ? (
                <button
                  onClick={() => fileRef.current?.click()}
                  disabled={uploading}
                  className="w-full kb-panel p-8 text-center hover:border-[var(--border-strong)] transition cursor-pointer"
                >
                  <div className="h-10 w-10 mx-auto rounded-xl bg-[var(--surface-elevated)] border border-[var(--border)] flex items-center justify-center mb-3">
                    {uploading ? (
                      <Loader2 className="h-4.5 w-4.5 text-[var(--ink)] animate-spin" />
                    ) : (
                      <Paperclip className="h-4.5 w-4.5 text-[var(--ink-secondary)]" />
                    )}
                  </div>
                  <div className="text-[14px] font-medium text-[var(--ink)]">
                    {uploading ? "Extracting text (with OCR if scanned)..." : "Upload documents or scanned PDFs"}
                  </div>
                  <p className="text-[12.5px] text-[var(--ink-muted)] mt-1">
                    PDF, PNG/JPG/TIFF scans, DOCX, Markdown, TXT, CSV, JSON, HTML — up to 50 MB
                  </p>
                </button>
              ) : (
                <div className="kb-panel overflow-hidden divide-y divide-[var(--border)]">
                  <div className="px-4 py-2.5 text-[12px] text-[var(--ink-muted)] flex items-center justify-between">
                    <span>Files in {workspace?.name}</span>
                    <button
                      onClick={onOpenLibrary}
                      className="text-[var(--ink-secondary)] hover:text-[var(--ink)] cursor-pointer"
                    >
                      Manage →
                    </button>
                  </div>
                  {documents.slice(0, 5).map((doc) => (
                    <div
                      key={doc.id}
                      className="px-4 py-2.5 flex items-center gap-3 text-[13px]"
                    >
                      <FileText className="h-4 w-4 text-[var(--ink-muted)] shrink-0" />
                      <span className="text-[var(--ink)] truncate flex-1">{doc.filename}</span>
                      {doc.ocr_used && (
                        <span className="text-[10px] font-mono-num px-1.5 py-0.5 rounded bg-[var(--sage-bg)] text-[var(--sage-ink)]">
                          OCR
                        </span>
                      )}
                      <span className="text-[12px] text-[var(--ink-muted)] tabular-nums shrink-0">
                        {doc.chunks} passages
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-6 pb-6">
              {exportUrl && (
                <div className="flex justify-end">
                  <a
                    href={exportUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 text-[12px] text-[var(--ink-muted)] hover:text-[var(--ink)]"
                  >
                    <Download className="h-3.5 w-3.5" /> Export Markdown
                  </a>
                </div>
              )}

              {messages.map((msg, idx) => {
                const isUser = msg.role === "user";
                const isLastStreaming = streaming && idx === messages.length - 1 && !isUser;
                const groundPct =
                  msg.grounding_score !== undefined &&
                  msg.grounding_score !== null &&
                  msg.provider !== "unconfigured"
                    ? Math.round(msg.grounding_score * 100)
                    : null;

                if (isUser) {
                  return (
                    <div key={msg.id || idx} className="flex items-start gap-3">
                      <span
                        className="h-6 w-6 rounded-full flex items-center justify-center text-[11px] font-semibold shrink-0 mt-0.5"
                        style={{ background: "var(--sage-bg)", color: "var(--sage-ink)" }}
                      >
                        U
                      </span>
                      <div className="text-[14px] font-medium text-[var(--ink)] leading-relaxed pt-0.5">
                        {msg.content}
                      </div>
                    </div>
                  );
                }

                return (
                  <div
                    key={msg.id || idx}
                    className="flex items-start gap-3 pb-6 border-b border-[var(--border)] last:border-0"
                  >
                    <span className="h-6 w-6 rounded-[6px] bg-[var(--surface-active)] border border-[var(--border-strong)] text-[var(--ink)] flex items-center justify-center text-[10px] font-bold shrink-0 mt-0.5">
                      A
                    </span>
                    <div className="min-w-0 flex-1">
                      {isLastStreaming && currentStep && !msg.content && (
                        <div className="text-[12.5px] text-[var(--ink-muted)] pb-2">
                          {currentStep.label}...
                        </div>
                      )}
                      <MarkdownRenderer
                        content={msg.content || (isLastStreaming ? "" : "…")}
                        sources={msg.sources}
                        onCitationClick={(cid) => onCitationClick(cid, msg.sources)}
                        streaming={isLastStreaming}
                      />

                      {!isLastStreaming && msg.content && (
                        <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2.5 text-[12px] text-[var(--ink-muted)] tabular-nums">
                            {groundPct !== null && msg.sources && msg.sources.length > 0 && (
                              <span className="text-[var(--sage-ink)] font-medium">
                                {groundPct}% grounded
                              </span>
                            )}
                            {msg.sources && msg.sources.length > 0 && (
                              <span>{msg.sources.length} sources</span>
                            )}
                            {msg.latency_ms && <span>{Math.round(msg.latency_ms)} ms</span>}
                            {msg.trace && msg.trace.length > 0 && (
                              <button
                                onClick={() => onInspectTrace(msg.trace!)}
                                className="text-[var(--ink-secondary)] hover:text-[var(--ink)] underline underline-offset-2 cursor-pointer"
                              >
                                Trace
                              </button>
                            )}
                          </div>
                          <div className="flex items-center gap-0.5">
                            <button
                              onClick={() => handleCopy(msg.id, msg.content)}
                              className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer"
                              title="Copy"
                            >
                              {copiedId === msg.id ? (
                                <Check className="h-3.5 w-3.5 text-[var(--sage-ink)]" />
                              ) : (
                                <Copy className="h-3.5 w-3.5" />
                              )}
                            </button>
                            <button
                              onClick={() => onFeedback(msg.id, msg.feedback === 1 ? 0 : 1)}
                              className={cn(
                                "h-7 w-7 rounded-md flex items-center justify-center cursor-pointer",
                                msg.feedback === 1
                                  ? "text-[var(--sage-ink)] bg-[var(--sage-bg)]"
                                  : "text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)]"
                              )}
                            >
                              <ThumbsUp className="h-3.5 w-3.5" />
                            </button>
                            <button
                              onClick={() => onFeedback(msg.id, msg.feedback === -1 ? 0 : -1)}
                              className={cn(
                                "h-7 w-7 rounded-md flex items-center justify-center cursor-pointer",
                                msg.feedback === -1
                                  ? "text-[var(--danger)] bg-[var(--danger-soft)]"
                                  : "text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)]"
                              )}
                            >
                              <ThumbsDown className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
              <div ref={bottomRef} />
            </div>
          )}
        </div>
      </div>

      {/* Bottom Composer with live upload feedback */}
      <div className="px-7 pb-5 pt-2">
        <div className="max-w-[780px] mx-auto space-y-2">
          {uploading && (
            <div className="flex items-center gap-2 text-[12px] text-[var(--ink-secondary)] px-1">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Uploading and indexing file (running OCR for scanned PDFs/images)...</span>
            </div>
          )}

          {uploadFeedback && (
            <div
              className="px-3.5 py-2 rounded-lg text-[12.5px] border flex items-center justify-between gap-2"
              style={{
                background: uploadFeedback.kind === "ok" ? "var(--ok-soft)" : "var(--danger-soft)",
                borderColor: uploadFeedback.kind === "ok" ? "rgba(94,194,143,0.28)" : "rgba(229,107,115,0.28)",
                color: uploadFeedback.kind === "ok" ? "var(--ok)" : "var(--danger)",
              }}
            >
              <span className="truncate">{uploadFeedback.text}</span>
              <button
                onClick={() => setUploadFeedback(null)}
                className="cursor-pointer opacity-75 hover:opacity-100 shrink-0"
                aria-label="Dismiss"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="rounded-xl bg-[var(--surface-recessed)] border border-[var(--border-strong)] px-3 py-2 flex items-end gap-2 focus-within:border-[var(--ink-muted)] transition">
            <button
              onClick={() => fileRef.current?.click()}
              disabled={uploading}
              className="h-8 w-8 rounded-lg flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] shrink-0 cursor-pointer disabled:opacity-50"
              title="Attach PDF, scanned image, DOCX, MD, TXT, CSV"
              aria-label="Attach file"
            >
              {uploading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Paperclip className="h-4 w-4" />
              )}
            </button>
            <button
              onClick={() => onOpenAddSource("url")}
              className="h-8 w-8 rounded-lg flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] shrink-0 cursor-pointer"
              title="Scrape & attach a web URL"
              aria-label="Import web URL"
            >
              <Globe className="h-4 w-4" />
            </button>
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submit();
                }
              }}
              rows={1}
              placeholder={
                mode === "workspace" && workspace
                  ? `Ask about ${workspace.name}...`
                  : "Ask anything..."
              }
              className="flex-1 bg-transparent resize-none overflow-hidden outline-none text-[13.5px] leading-relaxed text-[var(--ink)] placeholder:text-[var(--ink-muted)] py-1.5 max-h-36"
            />
            <div className="hidden sm:inline-flex items-center p-0.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] shrink-0">
              {(["workspace", "general"] as ChatMode[]).map((m) => (
                <button
                  key={m}
                  onClick={() => onChangeMode(m)}
                  className={cn(
                    "px-2 py-1 rounded-md text-[11px] font-medium transition cursor-pointer",
                    mode === m
                      ? "bg-[var(--surface-active)] text-[var(--ink)]"
                      : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)]"
                  )}
                >
                  {m === "workspace" ? "KB" : "General"}
                </button>
              ))}
            </div>
            {streaming ? (
              <button
                onClick={onStop}
                className="h-8 w-8 shrink-0 rounded-lg flex items-center justify-center bg-[var(--danger-soft)] text-[var(--danger)] cursor-pointer"
                aria-label="Stop"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
              </button>
            ) : (
              <button
                onClick={submit}
                disabled={!input.trim()}
                className="h-8 w-8 shrink-0 rounded-lg flex items-center justify-center bg-[var(--ink)] text-[var(--bg)] hover:opacity-85 transition cursor-pointer disabled:opacity-30"
                aria-label="Send"
              >
                <ArrowUp className="h-4 w-4 stroke-[2.4]" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
