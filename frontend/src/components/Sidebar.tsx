import { useState } from "react";
import {
  BarChart2,
  Database,
  Folder,
  FolderOpen,
  Home,
  LogIn,
  LogOut,
  MessageSquare,
  Moon,
  PanelLeft,
  Plus,
  Search,
  Settings,
  Sun,
  Trash2,
  X,
} from "lucide-react";
import type {
  ActiveView,
  AuthUser,
  ConversationSummary,
  ThemeMode,
  Workspace,
} from "../lib/types";
import { cn } from "../lib/utils";

interface SidebarProps {
  workspaces: Workspace[];
  activeWorkspaceId: string | null;
  onSelectWorkspace: (id: string) => void;
  onCreateWorkspace: (name: string, description: string) => Promise<void>;
  onDeleteWorkspace: (id: string) => Promise<void>;
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onDeleteConversation: (id: string) => Promise<void>;
  activeView: ActiveView;
  onChangeView: (view: ActiveView) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenSettings: () => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  activeCategory: string;
  onSelectCategory: (cat: string) => void;
  user: AuthUser | null;
  onOpenAuth: () => void;
  onLogout: () => void;
}

const RAIL_ITEMS: Array<{ id: ActiveView; label: string; icon: typeof Home }> = [
  { id: "chat", label: "Assistant", icon: Home },
  { id: "documents", label: "Knowledge Base", icon: Database },
  { id: "graph", label: "Knowledge Map", icon: MessageSquare },
  { id: "evals", label: "Benchmarks", icon: BarChart2 },
];

export function Sidebar({
  workspaces,
  activeWorkspaceId,
  onSelectWorkspace,
  onCreateWorkspace,
  onDeleteWorkspace,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
  activeView,
  onChangeView,
  theme,
  onToggleTheme,
  onOpenSettings,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  activeCategory,
  onSelectCategory,
  user,
  onOpenAuth,
  onLogout,
}: SidebarProps) {
  const [drawerTab, setDrawerTab] = useState<"folders" | "threads">("folders");
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);
  const [wsName, setWsName] = useState("");

  const activeWs = workspaces.find((w) => w.id === activeWorkspaceId) || null;
  const filteredWs = workspaces.filter((w) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      w.name.toLowerCase().includes(q) ||
      "documents".includes(q) ||
      "indexed passages".includes(q) ||
      "ocr extracted".includes(q)
    );
  });
  const filteredConvs = conversations.filter((c) =>
    c.title.toLowerCase().includes(search.toLowerCase())
  );

  const handleCreate = async () => {
    if (!wsName.trim()) return;
    await onCreateWorkspace(wsName.trim(), "");
    setWsName("");
    setCreating(false);
  };

  const drawerContent = (
    <div className="w-[258px] h-full bg-[var(--drawer)] border-r border-[var(--border)] flex flex-col select-none">
      {/* Drawer Header */}
      <div className="h-[52px] px-4 flex items-center justify-between shrink-0">
        <span className="text-[14px] font-medium text-[var(--ink)] tracking-tight">
          Knowledge Base
        </span>
        <div className="flex items-center gap-1">
          <button
            onClick={() => {
              setDrawerTab("folders");
              setCreating((v) => !v);
            }}
            className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] transition cursor-pointer"
            title="New workspace folder"
          >
            <Plus className="h-4 w-4" />
          </button>
          <button
            onClick={mobileOpen ? onCloseMobile : onToggleCollapse}
            className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] transition cursor-pointer"
            title="Toggle drawer"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <PanelLeft className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Recessed Search */}
      <div className="px-3.5 mb-3">
        <div className="relative">
          <Search className="h-3.5 w-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search..."
            className="w-full h-9 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] pl-8.5 pr-3 text-[13px] text-[var(--ink)] placeholder:text-[var(--ink-muted)] outline-none focus:border-[var(--border-strong)]"
          />
        </div>
      </div>

      {/* Segmented Pill Toggle: Folders | Threads */}
      <div className="px-3.5 mb-3.5">
        <div className="grid grid-cols-2 p-1 rounded-xl bg-[var(--surface-recessed)] border border-[var(--border)]">
          {(["folders", "threads"] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setDrawerTab(tab)}
              className={cn(
                "h-7.5 rounded-lg text-[12.5px] font-medium capitalize transition cursor-pointer",
                drawerTab === tab
                  ? "bg-[var(--surface-active)] text-[var(--ink)] border border-[var(--border-strong)]"
                  : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)] border border-transparent"
              )}
            >
              {tab === "folders" ? "Folders" : "Threads"}
            </button>
          ))}
        </div>
      </div>

      {/* Optional inline workspace creator */}
      {creating && (
        <div className="mx-3.5 mb-3 p-2.5 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border-strong)] space-y-2">
          <input
            value={wsName}
            onChange={(e) => setWsName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleCreate()}
            placeholder="New workspace name..."
            className="w-full h-8 rounded-md bg-[var(--bg)] border border-[var(--border)] px-2.5 text-[12.5px] text-[var(--ink)] outline-none focus:border-[var(--border-strong)]"
            autoFocus
          />
          <div className="flex gap-1.5">
            <button
              onClick={handleCreate}
              className="flex-1 h-7 rounded-md text-[12px] font-medium bg-[var(--ink)] text-[var(--bg)] cursor-pointer"
            >
              Create
            </button>
            <button
              onClick={() => setCreating(false)}
              className="h-7 px-2.5 rounded-md text-[12px] text-[var(--ink-muted)] hover:bg-[var(--surface-hover)] cursor-pointer"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* Body Tree / Threads */}
      <div className="flex-1 overflow-y-auto px-3 space-y-0.5 min-h-0 pb-4">
        {drawerTab === "folders" ? (
          <>
            {filteredWs.map((ws) => {
              const isSelectedWs = ws.id === activeWorkspaceId;
              return (
                <div key={ws.id}>
                  {/* Root workspace folder row */}
                  <div
                    onClick={() => {
                      onSelectWorkspace(ws.id);
                      onSelectCategory("All");
                      onCloseMobile();
                    }}
                    className={cn(
                      "group h-9 flex items-center gap-2.5 px-2.5 rounded-lg cursor-pointer transition",
                      isSelectedWs && activeCategory === "All"
                        ? "bg-[var(--surface-active)] text-[var(--ink)] font-medium"
                        : "text-[var(--ink-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--ink)]"
                    )}
                  >
                    {isSelectedWs ? (
                      <FolderOpen className="h-4 w-4 shrink-0 text-[var(--ink)] fill-[var(--ink)]/90" />
                    ) : (
                      <Folder className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                    )}
                    <span className="text-[13px] truncate flex-1">{ws.name}</span>
                    <span className="kb-count-badge group-hover:hidden">{ws.doc_count}</span>
                    {workspaces.length > 1 && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onDeleteWorkspace(ws.id);
                        }}
                        className="hidden group-hover:flex text-[var(--ink-muted)] hover:text-[var(--danger)] cursor-pointer"
                        title="Delete workspace"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>

                  {/* Nested L-shaped connector tree under active workspace */}
                  {isSelectedWs && (
                    <div className="ml-[18px] pl-3 border-l border-[var(--border-strong)] mt-0.5 mb-2 space-y-0.5">
                      {[
                        { id: "Documents", label: "Documents", count: ws.doc_count },
                        { id: "Passages", label: "Indexed Passages", count: ws.chunk_count },
                        { id: "OCR", label: "OCR Extracted", count: ws.ocr_count },
                      ].map((sub) => {
                        const active = activeCategory === sub.id;
                        return (
                          <button
                            key={sub.id}
                            onClick={() => {
                              onSelectCategory(sub.id);
                              onChangeView("documents");
                              onCloseMobile();
                            }}
                            className={cn(
                              "relative w-full h-8 flex items-center gap-2 px-2 rounded-lg text-left transition cursor-pointer",
                              active
                                ? "bg-[var(--surface-hover)] text-[var(--ink)] font-medium"
                                : "text-[var(--ink-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--ink)]"
                            )}
                          >
                            {/* Horizontal branch connector tick */}
                            <span
                              className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]"
                              aria-hidden="true"
                            />
                            <Folder className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                            <span className="text-[12.5px] truncate flex-1">{sub.label}</span>
                            {sub.count > 0 && (
                              <span className="kb-count-badge">{sub.count}</span>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}

            {activeWs && (
              <>
                <div className="mt-4 pt-3 border-t border-[var(--border)] px-2 pb-1 text-[11px] font-medium text-[var(--ink-muted)]">
                  Recent Threads
                </div>
                {conversations.slice(0, 5).map((c) => (
                  <button
                    key={c.id}
                    onClick={() => {
                      onSelectConversation(c.id);
                      onChangeView("chat");
                      onCloseMobile();
                    }}
                    className={cn(
                      "w-full h-8 flex items-center gap-2 px-2.5 rounded-lg text-left transition cursor-pointer",
                      c.id === activeConversationId && activeView === "chat"
                        ? "bg-[var(--surface-active)] text-[var(--ink)] font-medium"
                        : "text-[var(--ink-muted)] hover:bg-[var(--surface-hover)] hover:text-[var(--ink)]"
                    )}
                  >
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-70" />
                    <span className="text-[12.5px] truncate">{c.title}</span>
                  </button>
                ))}
              </>
            )}
          </>
        ) : (
          <div className="space-y-0.5">
            <button
              onClick={() => {
                onChangeView("chat");
                onNewChat();
                onCloseMobile();
              }}
              className="w-full h-8.5 mb-2 flex items-center gap-2 px-2.5 rounded-lg bg-[var(--surface-active)] border border-[var(--border-strong)] text-[12.5px] font-medium text-[var(--ink)] cursor-pointer hover:brightness-110 transition"
            >
              <Plus className="h-3.5 w-3.5" /> New conversation
            </button>
            {filteredConvs.map((c) => (
              <div
                key={c.id}
                onClick={() => {
                  onSelectConversation(c.id);
                  onChangeView("chat");
                  onCloseMobile();
                }}
                className={cn(
                  "group h-8.5 flex items-center gap-2 px-2.5 rounded-lg cursor-pointer transition",
                  c.id === activeConversationId && activeView === "chat"
                    ? "bg-[var(--surface-active)] text-[var(--ink)] font-medium"
                    : "text-[var(--ink-secondary)] hover:bg-[var(--surface-hover)]"
                )}
              >
                <span className="text-[12.5px] truncate flex-1">{c.title}</span>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteConversation(c.id);
                  }}
                  className="hidden group-hover:flex text-[var(--ink-muted)] hover:text-[var(--danger)] cursor-pointer"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
            {filteredConvs.length === 0 && (
              <div className="px-2.5 py-6 text-center text-[12px] text-[var(--ink-muted)]">
                No threads yet
              </div>
            )}
          </div>
        )}
      </div>

      {/* Real user profile / Guest mode strip (zero hardcoded personal names!) */}
      <div className="border-t border-[var(--border)] px-3.5 py-2.5 flex items-center gap-2.5">
        {user ? (
          <>
            <span
              className="h-7 w-7 rounded-full flex items-center justify-center text-[11px] font-semibold shrink-0 uppercase"
              style={{ background: "var(--sage-bg)", color: "var(--sage-ink)" }}
            >
              {user.name
                .split(" ")
                .map((p) => p[0])
                .join("")
                .slice(0, 2)}
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-[12px] font-medium text-[var(--ink)] truncate">{user.name}</div>
              <div className="text-[10.5px] text-[var(--ink-muted)] truncate">{user.email}</div>
            </div>
            <button
              onClick={onLogout}
              className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer shrink-0"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </>
        ) : (
          <button
            onClick={onOpenAuth}
            className="w-full flex items-center gap-2.5 text-left group cursor-pointer"
          >
            <span className="h-7 w-7 rounded-full bg-[var(--surface-active)] border border-[var(--border-strong)] flex items-center justify-center text-[11px] font-medium text-[var(--ink-secondary)] shrink-0">
              G
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-[12px] font-medium text-[var(--ink)] group-hover:underline truncate">
                Guest
              </div>
              <div className="text-[10.5px] text-[var(--ink-muted)] truncate">
                Sign in to save & sync
              </div>
            </div>
            <LogIn className="h-3.5 w-3.5 text-[var(--ink-muted)] group-hover:text-[var(--ink)] shrink-0" />
          </button>
        )}
      </div>
    </div>
  );

  // Leftmost narrow Primary Icon Rail (matches Dribbble shot 54px rail!)
  const iconRail = (
    <div className="w-[54px] h-full bg-[var(--rail)] border-r border-[var(--border)] flex flex-col items-center py-3 justify-between shrink-0">
      <div className="flex flex-col items-center gap-1.5">
        {RAIL_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeView === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                if (active && collapsed) {
                  onToggleCollapse();
                } else {
                  onChangeView(item.id);
                }
                onCloseMobile();
              }}
              className={cn(
                "h-9 w-9 rounded-[10px] flex items-center justify-center transition cursor-pointer border",
                active
                  ? "bg-[var(--surface-active)] border-[var(--border-strong)] text-[var(--ink)]"
                  : "border-transparent text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)]"
              )}
              title={item.label}
              aria-label={item.label}
            >
              <Icon className="h-[18px] w-[18px]" strokeWidth={active ? 2 : 1.7} />
            </button>
          );
        })}

        {collapsed && (
          <button
            onClick={onToggleCollapse}
            className="h-9 w-9 mt-1 rounded-[10px] flex items-center justify-center border border-transparent text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] transition cursor-pointer"
            title="Expand Knowledge Base drawer"
            aria-label="Expand drawer"
          >
            <PanelLeft className="h-[17px] w-[17px]" />
          </button>
        )}
      </div>

      <div className="flex flex-col items-center gap-1.5">
        <button
          onClick={onToggleTheme}
          className="h-9 w-9 rounded-[10px] flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] transition cursor-pointer"
          title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
        >
          {theme === "dark" ? <Sun className="h-[17px] w-[17px]" /> : <Moon className="h-[17px] w-[17px]" />}
        </button>
        <button
          onClick={onOpenSettings}
          className="h-9 w-9 rounded-[10px] flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] transition cursor-pointer"
          title="Settings"
        >
          <Settings className="h-[17px] w-[17px]" />
        </button>
      </div>
    </div>
  );

  return (
    <>
      <div className="hidden md:flex h-full shrink-0">
        {iconRail}
        {!collapsed && drawerContent}
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div className="absolute inset-0 bg-black/60" onClick={onCloseMobile} />
          <div className="relative z-10 flex h-full">
            {iconRail}
            {drawerContent}
          </div>
        </div>
      )}
    </>
  );
}
