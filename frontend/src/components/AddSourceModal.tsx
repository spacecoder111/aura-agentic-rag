import { useState } from "react";
import { FileText, Globe, Loader2, X } from "lucide-react";
import type { DocumentItem } from "../lib/types";
import { cn } from "../lib/utils";

interface AddSourceModalProps {
  open: boolean;
  initialTab?: "url" | "paste";
  onClose: () => void;
  onScrapeUrl: (url: string) => Promise<DocumentItem>;
  onPasteNote: (title: string, content: string) => Promise<DocumentItem>;
}

export function AddSourceModal({
  open,
  initialTab = "url",
  onClose,
  onScrapeUrl,
  onPasteNote,
}: AddSourceModalProps) {
  const [tab, setTab] = useState<"url" | "paste">(initialTab);
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (tab === "url") {
        await onScrapeUrl(url.trim());
        setUrl("");
      } else {
        await onPasteNote(title.trim() || "Untitled note", content.trim());
        setTitle("");
        setContent("");
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to import source.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/65 backdrop-blur-[2px]" onClick={onClose} />
      <div className="relative z-10 w-full max-w-lg rounded-2xl bg-[var(--drawer)] border border-[var(--border-strong)] overflow-hidden shadow-2xl">
        <div className="px-6 py-4 border-b border-[var(--border)] flex items-center justify-between">
          <h2 className="text-[15px] font-semibold text-[var(--ink)]">Add knowledge source</h2>
          <button
            onClick={onClose}
            aria-label="Close"
            className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-6 pt-4">
          <div className="grid grid-cols-2 p-1 rounded-xl bg-[var(--surface-recessed)] border border-[var(--border)]">
            <button
              type="button"
              onClick={() => {
                setTab("url");
                setError(null);
              }}
              className={cn(
                "h-8 rounded-lg text-[12.5px] font-medium flex items-center justify-center gap-1.5 cursor-pointer transition",
                tab === "url"
                  ? "bg-[var(--surface-active)] text-[var(--ink)] border border-[var(--border-strong)]"
                  : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)] border border-transparent"
              )}
            >
              <Globe className="h-3.5 w-3.5" /> Scrape web URL
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("paste");
                setError(null);
              }}
              className={cn(
                "h-8 rounded-lg text-[12.5px] font-medium flex items-center justify-center gap-1.5 cursor-pointer transition",
                tab === "paste"
                  ? "bg-[var(--surface-active)] text-[var(--ink)] border border-[var(--border-strong)]"
                  : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)] border border-transparent"
              )}
            >
              <FileText className="h-3.5 w-3.5" /> Paste text
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="px-6 py-5 space-y-3.5">
          {tab === "url" ? (
            <div>
              <label className="block text-[12px] text-[var(--ink-secondary)] mb-1.5">
                Public web page URL
              </label>
              <input
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                required
                placeholder="https://en.wikipedia.org/wiki/Retrieval-augmented_generation"
                className="w-full h-9.5 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] px-3 text-[13px] text-[var(--ink)] placeholder:text-[var(--ink-faint)] outline-none focus:border-[var(--border-strong)]"
                autoFocus
              />
              <p className="text-[11.5px] text-[var(--ink-muted)] mt-1.5">
                Fetches readable article content, strips ads/nav clutter, saves as Markdown, and indexes passages for hybrid search.
              </p>
            </div>
          ) : (
            <>
              <div>
                <label className="block text-[12px] text-[var(--ink-secondary)] mb-1">Title</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Meeting notes, snippet, or article title"
                  className="w-full h-9 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] px-3 text-[13px] text-[var(--ink)] outline-none focus:border-[var(--border-strong)]"
                  autoFocus
                />
              </div>
              <div>
                <label className="block text-[12px] text-[var(--ink-secondary)] mb-1">Content</label>
                <textarea
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  required
                  minLength={10}
                  rows={6}
                  placeholder="Paste text, Markdown, or notes to index..."
                  className="w-full rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] px-3 py-2 text-[13px] text-[var(--ink)] outline-none focus:border-[var(--border-strong)] resize-none"
                />
              </div>
            </>
          )}

          {error && (
            <div className="px-3 py-2 rounded-lg text-[12px] bg-[var(--danger-soft)] border border-[var(--danger)]/30 text-[var(--danger)]">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="h-8.5 px-3.5 rounded-lg text-[12.5px] text-[var(--ink-secondary)] hover:bg-[var(--surface-hover)] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="h-8.5 px-4 rounded-lg text-[12.5px] font-medium bg-[var(--ink)] text-[var(--bg)] hover:opacity-90 flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {tab === "url" ? "Scrape & index" : "Save & index"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
