import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronDown, Download, Eye, FileText, Globe, RefreshCw, Search, Trash2, Upload, X } from "lucide-react";
import { api } from "../lib/api";
import type { ChunkItem, DocumentItem, Source, Workspace } from "../lib/types";
import { formatBytes, relativeTime } from "../lib/utils";
import { FolderCard } from "./FolderCard";

interface DocumentsViewProps {
  workspace: Workspace | null;
  activeCategory: string;
  onSelectCategory: (cat: string) => void;
  onRefreshWorkspaces: () => Promise<void>;
  onAskWorkspace: (q: string) => void;
  onOpenAddSource: (tab: "url" | "paste") => void;
}

const BADGE_PDF = { label: "PDF", bg: "#dc2626", fg: "#ffffff" };
const BADGE_DOC = { label: "DOC", bg: "#2563eb", fg: "#ffffff" };
const BADGE_MD = { label: "MD", bg: "#f4f4f6", fg: "#18181b" };
const BADGE_DATA = { label: "CSV", bg: "#16a34a", fg: "#ffffff" };
const BADGE_OCR = { label: "OCR", bg: "#0d9488", fg: "#ffffff" };

export function DocumentsView({
  workspace,
  activeCategory,
  onSelectCategory,
  onRefreshWorkspaces,
  onAskWorkspace,
  onOpenAddSource,
}: DocumentsViewProps) {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<Source[] | null>(null);
  const [previewDoc, setPreviewDoc] = useState<{ doc: DocumentItem; chunks: ChunkItem[] } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadDocs = useCallback(async () => {
    if (!workspace) return;
    setLoading(true);
    try {
      setDocs(await api.listDocuments(workspace.id));
    } finally {
      setLoading(false);
    }
  }, [workspace]);

  useEffect(() => {
    loadDocs();
    setSearchHits(null);
  }, [loadDocs]);

  const handleFiles = async (fileList: FileList | null) => {
    if (!workspace || !fileList || fileList.length === 0) return;
    setUploading(true);
    setNotice(null);
    try {
      const res = await api.uploadDocuments(workspace.id, Array.from(fileList));
      if (res.uploaded.length > 0) {
        setNotice({
          kind: "ok",
          text: `Indexed ${res.uploaded.length} file${res.uploaded.length > 1 ? "s" : ""} · ${res.uploaded.reduce((s, d) => s + d.chunks, 0)} passages`,
        });
      } else if (res.errors.length > 0) {
        setNotice({ kind: "err", text: `${res.errors[0].filename}: ${res.errors[0].error}` });
      }
      await loadDocs();
      await onRefreshWorkspaces();
    } catch (err) {
      setNotice({ kind: "err", text: err instanceof Error ? err.message : "Upload failed." });
    } finally {
      setUploading(false);
    }
  };

  const handleSearch = async () => {
    if (!workspace || !searchQuery.trim()) {
      setSearchHits(null);
      return;
    }
    const res = await api.hybridSearch(workspace.id, searchQuery.trim(), 8);
    setSearchHits(res.results);
  };

  const handleInspect = async (doc: DocumentItem) => {
    if (!workspace) return;
    const data = await api.getDocumentChunks(workspace.id, doc.id);
    setPreviewDoc({ doc, chunks: data.chunks });
  };

  const handleReindex = async (doc: DocumentItem) => {
    if (!workspace) return;
    await api.reindexDocument(workspace.id, doc.id);
    await loadDocs();
    await onRefreshWorkspaces();
  };

  const handleDelete = async (doc: DocumentItem) => {
    if (!workspace) return;
    await api.deleteDocument(workspace.id, doc.id);
    await loadDocs();
    await onRefreshWorkspaces();
  };

  if (!workspace) {
    return (
      <div className="h-full flex items-center justify-center text-[var(--ink-muted)] text-sm">
        Create or select a workspace folder to view files.
      </div>
    );
  }

  // Group workspace docs cleanly into visual Dribbble-style folders
  const mdCount = docs.filter((d) => [".md", ".txt"].includes(d.file_type.toLowerCase())).length;
  const pdfCount = docs.filter((d) => d.file_type.toLowerCase() === ".pdf").length;
  const imgCount = docs.filter((d) =>
    [".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"].includes(d.file_type.toLowerCase())
  ).length;
  const ocrCount = docs.filter((d) => d.ocr_used).length;
  const otherCount = docs.filter(
    (d) =>
      ![".md", ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"].includes(
        d.file_type.toLowerCase()
      )
  ).length;

  const folders = [
    {
      id: "Documents",
      title: "All Files",
      count: docs.length,
      paperLabel: "DOC",
      badges: [BADGE_MD, BADGE_DOC],
    },
    {
      id: "PDFs",
      title: "PDF & Scans",
      count: pdfCount + imgCount,
      paperLabel: "PDF",
      badges: [BADGE_PDF, BADGE_OCR],
    },
    {
      id: "Notes",
      title: "Notes & Data",
      count: mdCount + otherCount,
      paperLabel: "MD",
      badges: [BADGE_MD, BADGE_DATA],
    },
  ];

  const visibleDocs = docs.filter((d) => {
    const ext = d.file_type.toLowerCase();
    if (activeCategory === "OCR") return d.ocr_used;
    if (activeCategory === "PDFs")
      return ext === ".pdf" || [".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"].includes(ext);
    if (activeCategory === "Notes")
      return [".md", ".txt", ".docx", ".csv", ".json", ".html", ".htm"].includes(ext);
    return true;
  });

  return (
    <div
      className="h-full flex flex-col overflow-hidden relative bg-[var(--bg)]"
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
        handleFiles(e.dataTransfer.files);
      }}
    >
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept=".pdf,.docx,.md,.txt,.csv,.json,.html,.htm,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp"
        className="hidden"
        onChange={(e) => {
          handleFiles(e.target.files);
          e.currentTarget.value = "";
        }}
      />

      {dragging && (
        <div className="fixed inset-0 z-40 bg-black/75 border-2 border-dashed border-[var(--ink-secondary)] flex items-center justify-center pointer-events-none">
          <div className="text-[16px] font-medium text-[var(--ink)]">
            Drop files to index in {workspace.name}
          </div>
        </div>
      )}

      {/* Sub-header matching Dribbble shot: "General Knowledge ⌄" above hairline */}
      <div className="h-[52px] px-7 border-b border-[var(--border)] flex items-center justify-between gap-4 shrink-0">
        <button
          onClick={() => onSelectCategory("All")}
          className="flex items-center gap-1.5 text-[14px] font-medium text-[var(--ink)] hover:opacity-80 cursor-pointer"
        >
          <span>{activeCategory === "All" ? workspace.name : `${workspace.name} · ${activeCategory}`}</span>
          <ChevronDown className="h-4 w-4 text-[var(--ink-muted)]" />
        </button>

        <div className="flex items-center gap-2">
          <div className="relative hidden sm:block">
            <Search className="h-3.5 w-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              placeholder="Search passages..."
              className="w-48 lg:w-60 h-8 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink)] placeholder:text-[var(--ink-muted)] outline-none focus:border-[var(--border-strong)]"
            />
          </div>
          <button
            onClick={() => onOpenAddSource("url")}
            className="h-8 px-2.5 rounded-lg text-[12.5px] font-medium bg-[var(--surface-recessed)] border border-[var(--border)] text-[var(--ink-secondary)] hover:text-[var(--ink)] hover:border-[var(--border-strong)] transition inline-flex items-center gap-1.5 cursor-pointer whitespace-nowrap"
            title="Scrape web URL"
          >
            <Globe className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Web URL</span>
          </button>
          <button
            onClick={() => onOpenAddSource("paste")}
            className="h-8 px-2.5 rounded-lg text-[12.5px] font-medium bg-[var(--surface-recessed)] border border-[var(--border)] text-[var(--ink-secondary)] hover:text-[var(--ink)] hover:border-[var(--border-strong)] transition inline-flex items-center gap-1.5 cursor-pointer whitespace-nowrap"
            title="Paste text or note"
          >
            <FileText className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Paste</span>
          </button>
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="h-8 px-3 rounded-lg text-[12.5px] font-medium bg-[var(--surface-active)] border border-[var(--border-strong)] text-[var(--ink)] hover:brightness-110 transition inline-flex items-center gap-1.5 cursor-pointer whitespace-nowrap disabled:opacity-50"
          >
            <Upload className="h-3.5 w-3.5" />
            {uploading ? "Indexing..." : "Upload"}
          </button>
        </div>
      </div>

      {/* Main Content Canvas */}
      <div className="flex-1 overflow-y-auto px-7 py-7">
        <div className="max-w-[1040px] space-y-8">
          {notice && (
            <div
              className="px-4 py-2.5 rounded-lg text-[12.5px] border flex items-center justify-between"
              style={{
                background: notice.kind === "ok" ? "var(--ok-soft)" : "var(--danger-soft)",
                borderColor: notice.kind === "ok" ? "rgba(94,194,143,0.25)" : "rgba(229,107,115,0.25)",
                color: notice.kind === "ok" ? "var(--ok)" : "var(--danger)",
              }}
            >
              <span>{notice.text}</span>
              <button onClick={() => setNotice(null)} className="cursor-pointer opacity-75">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {/* Live Passage Search Hits */}
          {searchHits && (
            <div className="kb-panel overflow-hidden divide-y divide-[var(--border)]">
              <div className="px-4 py-2.5 flex items-center justify-between bg-[var(--surface-elevated)] text-[12px] text-[var(--ink-secondary)]">
                <span>{searchHits.length} matching passages for “{searchQuery}”</span>
                <button
                  onClick={() => {
                    setSearchHits(null);
                    setSearchQuery("");
                  }}
                  className="text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
                >
                  Clear
                </button>
              </div>
              {searchHits.map((hit) => (
                <div key={hit.chunk_id} className="px-4 py-3 hover:bg-[var(--surface-hover)] transition">
                  <div className="flex justify-between text-[12.5px] mb-1">
                    <span className="font-medium text-[var(--ink)]">
                      {hit.filename}
                      {hit.page ? ` · p.${hit.page}` : ""}
                    </span>
                    <span className="text-[11.5px] font-mono-num text-[var(--ink-muted)]">
                      {Math.round(hit.score * 100)}% match
                    </span>
                  </div>
                  <p className="text-[12.5px] text-[var(--ink-secondary)] leading-relaxed line-clamp-2">
                    {hit.text}
                  </p>
                </div>
              ))}
            </div>
          )}

          {/* FOLDERS SECTION — Exact Dribbble tactile matte dark folders */}
          <section>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-[21px] font-semibold tracking-[-0.025em] text-[var(--ink)]">
                Folders
              </h2>
              {activeCategory !== "All" && (
                <button
                  onClick={() => onSelectCategory("All")}
                  className="text-[12px] text-[var(--ink-muted)] hover:text-[var(--ink)] cursor-pointer"
                >
                  Show all files
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 max-w-[680px]">
              {folders.map((f) => (
                <FolderCard
                  key={f.id}
                  title={f.title}
                  count={f.count}
                  paperLabel={f.paperLabel}
                  badges={f.badges}
                  active={activeCategory === f.id}
                  onClick={() => onSelectCategory(activeCategory === f.id ? "All" : f.id)}
                />
              ))}
            </div>
          </section>

          {/* FILES TABLE SECTION — Rounded dark monochrome panel */}
          <section>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-[21px] font-semibold tracking-[-0.025em] text-[var(--ink)]">
                Files
              </h2>
              <button
                onClick={() => onAskWorkspace(`Summarize the key findings across all documents in ${workspace.name}.`)}
                className="text-[12.5px] text-[var(--ink-muted)] hover:text-[var(--ink)] transition cursor-pointer"
              >
                Ask Aura to summarize →
              </button>
            </div>

            <div className="kb-panel overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[12px] font-medium text-[var(--ink-muted)]">
                    <th className="py-3 pl-5 pr-3">Name</th>
                    <th className="py-3 px-3 hidden sm:table-cell">Type</th>
                    <th className="py-3 px-3 text-right hidden md:table-cell">Passages</th>
                    <th className="py-3 px-3 text-right hidden lg:table-cell">Size</th>
                    <th className="py-3 pl-3 pr-5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {visibleDocs.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-12 text-center text-[13px] text-[var(--ink-muted)]">
                        {loading ? "Loading files..." : "No files yet. Upload PDFs, scanned images, DOCX, Markdown, CSV, or TXT files."}
                      </td>
                    </tr>
                  ) : (
                    visibleDocs.map((doc) => (
                      <tr
                        key={doc.id}
                        className="hover:bg-[var(--surface-hover)] transition group"
                      >
                        <td className="py-3.5 pl-5 pr-3 max-w-[320px]">
                          <button
                            onClick={() => handleInspect(doc)}
                            className="flex items-center gap-3 text-left cursor-pointer min-w-0 max-w-full"
                          >
                            <FileText className="h-4 w-4 text-[var(--ink-muted)] shrink-0" />
                            <span className="text-[13.5px] font-normal text-[var(--ink)] group-hover:text-white truncate">
                              {doc.filename}
                            </span>
                            {doc.ocr_used && (
                              <span className="text-[10px] font-mono-num px-1.5 py-0.5 rounded bg-[var(--sage-bg)] text-[var(--sage-ink)] shrink-0">
                                OCR
                              </span>
                            )}
                          </button>
                        </td>
                        <td className="py-3.5 px-3 hidden sm:table-cell text-[12px] text-[var(--ink-muted)] uppercase font-mono-num">
                          {doc.file_type.replace(".", "")}
                          {doc.pages && doc.pages > 1 ? ` · ${doc.pages}p` : ""}
                        </td>
                        <td className="py-3.5 px-3 text-[13px] text-[var(--ink-muted)] text-right tabular-nums hidden md:table-cell">
                          {doc.chunks}
                        </td>
                        <td className="py-3.5 px-3 text-[13px] text-[var(--ink-muted)] text-right tabular-nums hidden lg:table-cell whitespace-nowrap">
                          {formatBytes(doc.size_bytes)} · {relativeTime(doc.created_at).replace(" ago", "")}
                        </td>
                        <td className="py-3.5 pl-3 pr-5 whitespace-nowrap">
                          <div className="flex items-center justify-end gap-1">
                            <button
                              onClick={() => handleInspect(doc)}
                              className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-active)] cursor-pointer"
                              title="Inspect passages"
                            >
                              <Eye className="h-3.5 w-3.5" />
                            </button>
                            <a
                              href={api.downloadDocumentUrl(workspace.id, doc.id)}
                              className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-active)] cursor-pointer"
                              title="Download original file"
                            >
                              <Download className="h-3.5 w-3.5" />
                            </a>
                            <button
                              onClick={() => handleReindex(doc)}
                              className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-active)] cursor-pointer"
                              title="Re-index"
                            >
                              <RefreshCw className="h-3.5 w-3.5" />
                            </button>
                            <button
                              onClick={() => handleDelete(doc)}
                              className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--danger)] hover:bg-[var(--danger-soft)] cursor-pointer"
                              title="Delete"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>

      {/* Passage Inspector Slide-over */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-black/60" onClick={() => setPreviewDoc(null)} />
          <div className="relative z-10 w-full max-w-xl h-full bg-[var(--drawer)] border-l border-[var(--border)] flex flex-col">
            <div className="px-6 py-4 border-b border-[var(--border)] flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h3 className="text-[15px] font-semibold truncate text-[var(--ink)]">
                  {previewDoc.doc.filename}
                </h3>
                <p className="text-[12px] text-[var(--ink-muted)] tabular-nums">
                  {previewDoc.chunks.length} passages · {previewDoc.doc.word_count} words
                </p>
              </div>
              <button
                onClick={() => setPreviewDoc(null)}
                aria-label="Close"
                title="Close"
                className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-6 py-5 space-y-4">
              {previewDoc.chunks.map((c) => (
                <div key={c.id} className="pb-4 border-b border-[var(--border)] last:border-0">
                  <div className="flex justify-between text-[11.5px] text-[var(--ink-muted)] mb-1.5">
                    <span className="font-medium text-[var(--ink-secondary)]">
                      Passage {c.chunk_index + 1}
                      {c.heading ? ` · ${c.heading}` : ""}
                    </span>
                    <span className="tabular-nums font-mono-num">
                      {c.page ? `p.${c.page} · ` : ""}~{c.token_count} tok
                    </span>
                  </div>
                  <p className="text-[13px] text-[var(--ink-secondary)] whitespace-pre-wrap leading-relaxed">
                    {c.text}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
