import { useEffect, useState } from "react";
import {
  BarChart3,
  BookMarked,
  MessageSquare,
  Moon,
  Plus,
  Search,
  Settings,
  Share2,
  Sun,
} from "lucide-react";
import type { ActiveView, ThemeMode, Workspace } from "../lib/types";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  workspaces: Workspace[];
  onSelectWorkspace: (id: string) => void;
  onChangeView: (view: ActiveView) => void;
  onNewChat: () => void;
  onOpenSettings: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
}

export function CommandPalette({
  open,
  onClose,
  workspaces,
  onSelectWorkspace,
  onChangeView,
  onNewChat,
  onOpenSettings,
  theme,
  onToggleTheme,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (open) setQuery("");
  }, [open]);

  if (!open) return null;

  const actions = [
    {
      id: "new-chat",
      label: "New research thread",
      icon: Plus,
      run: () => {
        onChangeView("chat");
        onNewChat();
      },
    },
    { id: "view-chat", label: "Go to Research", icon: MessageSquare, run: () => onChangeView("chat") },
    { id: "view-docs", label: "Go to Library", icon: BookMarked, run: () => onChangeView("documents") },
    { id: "view-graph", label: "Go to Knowledge Graph", icon: Share2, run: () => onChangeView("graph") },
    { id: "view-evals", label: "Go to Benchmarks", icon: BarChart3, run: () => onChangeView("evals") },
    { id: "settings", label: "Open Settings & API keys", icon: Settings, run: () => onOpenSettings() },
    {
      id: "theme",
      label: `Switch to ${theme === "light" ? "dark" : "light"} mode`,
      icon: theme === "light" ? Moon : Sun,
      run: () => onToggleTheme(),
    },
    ...workspaces.map((ws) => ({
      id: `ws-${ws.id}`,
      label: `Workspace: ${ws.name}`,
      icon: BookMarked,
      run: () => onSelectWorkspace(ws.id),
    })),
  ];

  const filtered = actions.filter((a) => a.label.toLowerCase().includes(query.toLowerCase()));

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh] p-4">
      <div className="absolute inset-0 bg-black/28 backdrop-blur-[2px]" onClick={onClose} />
      <div
        className="relative z-10 w-full max-w-md rounded-2xl bg-[var(--surface)] border border-[var(--border-strong)] overflow-hidden"
        style={{ boxShadow: "var(--shadow-modal)" }}
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-[var(--border)]">
          <Search className="h-4 w-4 text-[var(--ink-faint)]" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              if (e.key === "Enter" && filtered[0]) {
                filtered[0].run();
                onClose();
              }
            }}
            placeholder="Jump to a view, workspace, or action…"
            className="flex-1 bg-transparent text-[13.5px] outline-none text-[var(--ink)] placeholder:text-[var(--ink-faint)]"
            autoFocus
          />
          <kbd className="text-[10.5px] px-1.5 py-0.5 rounded bg-[var(--surface-subtle)] border border-[var(--border)] text-[var(--ink-muted)]">
            Esc
          </kbd>
        </div>
        <div className="max-h-72 overflow-y-auto p-1.5 space-y-0.5">
          {filtered.map((a) => {
            const Icon = a.icon;
            return (
              <button
                key={a.id}
                onClick={() => {
                  a.run();
                  onClose();
                }}
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] text-[var(--ink-secondary)] hover:text-[var(--ink)] hover:bg-[var(--surface-subtle)] transition cursor-pointer text-left"
              >
                <Icon className="h-4 w-4 text-[var(--ink-muted)] shrink-0" />
                <span>{a.label}</span>
              </button>
            );
          })}
          {filtered.length === 0 && (
            <div className="py-6 text-center text-[12.5px] text-[var(--ink-muted)]">No matching commands</div>
          )}
        </div>
      </div>
    </div>
  );
}
