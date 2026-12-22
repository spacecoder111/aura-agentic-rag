import { useCallback, useEffect, useRef, useState } from "react";
import { Menu, PanelRight, Search } from "lucide-react";
import { api, streamChat } from "./lib/api";
import type {
  ActiveView,
  AuthUser,
  ChatMessage,
  ChatMode,
  ConversationSummary,
  DocumentItem,
  Source,
  SystemStatus,
  ThemeMode,
  TraceStep,
  Workspace,
} from "./lib/types";
import { Sidebar } from "./components/Sidebar";
import { ChatView } from "./components/ChatView";
import { EvidenceDrawer } from "./components/EvidenceDrawer";
import { DocumentsView } from "./components/DocumentsView";
import { GraphView } from "./components/GraphView";
import { EvalsView } from "./components/EvalsView";
import { AgentTraceModal } from "./components/AgentTraceModal";
import { CommandPalette } from "./components/CommandPalette";
import { SettingsModal } from "./components/SettingsModal";
import { AuthModal } from "./components/AuthModal";
import { AddSourceModal } from "./components/AddSourceModal";

export default function App() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string | null>(null);
  const [workspaceDocs, setWorkspaceDocs] = useState<DocumentItem[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeSources, setActiveSources] = useState<Source[]>([]);
  const [activeTrace, setActiveTrace] = useState<TraceStep[]>([]);
  const [liveTrace, setLiveTrace] = useState<TraceStep[]>([]);
  const [lastQuery, setLastQuery] = useState("");
  const [highlightedCitation, setHighlightedCitation] = useState<string | null>(null);

  // Land straight on the iconic Dribbble "Knowledge Base" Folders & Files view!
  const [activeView, setActiveView] = useState<ActiveView>("documents");
  const [activeCategory, setActiveCategory] = useState("All");
  const [chatMode, setChatMode] = useState<ChatMode>("workspace");
  const [theme, setTheme] = useState<ThemeMode>("dark");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [mobileEvidenceOpen, setMobileEvidenceOpen] = useState(false);
  const [evidenceOpen, setEvidenceOpen] = useState(true);

  const [traceModalOpen, setTraceModalOpen] = useState(false);
  const [traceModalSteps, setTraceModalSteps] = useState<TraceStep[]>([]);
  const [commandOpen, setCommandOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [addSourceOpen, setAddSourceOpen] = useState(false);
  const [addSourceTab, setAddSourceTab] = useState<"url" | "paste">("url");
  const [user, setUser] = useState<AuthUser | null>(null);

  const [topK, setTopK] = useState(6);
  const [alpha, setAlpha] = useState(0.62);
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((v) => !v);
      }
      if (e.key === "Escape") {
        setCommandOpen(false);
        setTraceModalOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const refreshStatus = useCallback(async () => {
    try {
      setStatus(await api.getStatus());
    } catch {
      // ignore
    }
  }, []);

  const refreshWorkspaces = useCallback(async () => {
    const list = await api.listWorkspaces();
    setWorkspaces(list);
    setActiveWorkspaceId((prev) => {
      if (prev && list.some((w) => w.id === prev)) return prev;
      return list[0]?.id ?? null;
    });
  }, []);

  const refreshDocs = useCallback(async (wsId: string | null) => {
    if (!wsId) {
      setWorkspaceDocs([]);
      return;
    }
    try {
      setWorkspaceDocs(await api.listDocuments(wsId));
    } catch {
      setWorkspaceDocs([]);
    }
  }, []);

  const refreshConversations = useCallback(async (wsId: string | null) => {
    try {
      setConversations(await api.listConversations(wsId || undefined));
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    api.authMe().then((res) => setUser(res.user)).catch(() => {});
    refreshStatus();
    refreshWorkspaces();
  }, [refreshStatus, refreshWorkspaces]);

  useEffect(() => {
    refreshConversations(activeWorkspaceId);
    refreshDocs(activeWorkspaceId);
  }, [activeWorkspaceId, refreshConversations, refreshDocs]);

  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId) || null;

  const handleSelectWorkspace = (id: string) => {
    setActiveWorkspaceId(id);
    setActiveConversationId(null);
    setMessages([]);
    setActiveSources([]);
    setActiveTrace([]);
    setHighlightedCitation(null);
  };

  const handleCreateWorkspace = async (name: string, description: string) => {
    const created = await api.createWorkspace({ name, description });
    await refreshWorkspaces();
    handleSelectWorkspace(created.id);
  };

  const handleDeleteWorkspace = async (id: string) => {
    await api.deleteWorkspace(id);
    await refreshWorkspaces();
    if (activeWorkspaceId === id) {
      setActiveConversationId(null);
      setMessages([]);
      setActiveSources([]);
      setActiveTrace([]);
    }
  };

  const ensureWorkspace = async (): Promise<string> => {
    if (activeWorkspaceId) return activeWorkspaceId;
    const created = await api.createWorkspace({ name: "My Workspace" });
    await refreshWorkspaces();
    setActiveWorkspaceId(created.id);
    return created.id;
  };

  const handleUploadFiles = async (files: FileList) => {
    const targetWsId = await ensureWorkspace();
    const res = await api.uploadDocuments(targetWsId, Array.from(files));
    await refreshWorkspaces();
    await refreshDocs(targetWsId);
    await refreshStatus();
    return res;
  };

  const handleScrapeUrl = async (url: string) => {
    const targetWsId = await ensureWorkspace();
    const doc = await api.scrapeUrl(targetWsId, url);
    await refreshWorkspaces();
    await refreshDocs(targetWsId);
    await refreshStatus();
    return doc;
  };

  const handlePasteNote = async (title: string, content: string) => {
    const targetWsId = await ensureWorkspace();
    const doc = await api.pasteNote(targetWsId, title, content);
    await refreshWorkspaces();
    await refreshDocs(targetWsId);
    await refreshStatus();
    return doc;
  };

  const handleAuthenticated = async (loggedInUser: AuthUser) => {
    setUser(loggedInUser);
    setActiveConversationId(null);
    setMessages([]);
    setActiveSources([]);
    setActiveTrace([]);
    await refreshWorkspaces();
  };

  const handleLogout = async () => {
    await api.logout();
    setUser(null);
    setActiveConversationId(null);
    setMessages([]);
    setActiveSources([]);
    setActiveTrace([]);
    await refreshWorkspaces();
  };

  const handleNewChat = () => {
    abortRef.current?.abort();
    setStreaming(false);
    setActiveConversationId(null);
    setMessages([]);
    setActiveSources([]);
    setActiveTrace([]);
    setLiveTrace([]);
    setHighlightedCitation(null);
  };

  const handleSelectConversation = async (id: string) => {
    const detail = await api.getConversation(id);
    setActiveConversationId(detail.id);
    setMessages(detail.messages);
    const lastAssistant = [...detail.messages].reverse().find((m) => m.role === "assistant");
    setActiveSources(lastAssistant?.sources || []);
    setActiveTrace(lastAssistant?.trace || []);
    const lastUser = [...detail.messages].reverse().find((m) => m.role === "user");
    setLastQuery(lastUser?.content || "");
  };

  const handleDeleteConversation = async (id: string) => {
    await api.deleteConversation(id);
    if (activeConversationId === id) handleNewChat();
    await refreshConversations(activeWorkspaceId);
  };

  const handleSend = async (query: string) => {
    setActiveView("chat");
    setLastQuery(query);
    setHighlightedCitation(null);
    setLiveTrace([]);
    setStreaming(true);

    const userTemp: ChatMessage = { id: `u-${Date.now()}`, role: "user", content: query };
    const assistantTempId = `a-${Date.now()}`;
    const assistantTemp: ChatMessage = {
      id: assistantTempId,
      role: "assistant",
      content: "",
      sources: [],
      trace: [],
    };
    setMessages((prev) => [...prev, userTemp, assistantTemp]);

    const controller = new AbortController();
    abortRef.current = controller;

    let assembled = "";
    const collectedTrace: TraceStep[] = [];

    try {
      await streamChat(
        {
          query,
          workspace_id: activeWorkspaceId,
          conversation_id: activeConversationId,
          mode: chatMode,
          top_k: topK,
          alpha,
        },
        {
          onMeta: (meta) => setActiveConversationId(meta.conversation_id),
          onTrace: (step) => {
            collectedTrace.push(step);
            setLiveTrace([...collectedTrace]);
            setActiveTrace([...collectedTrace]);
          },
          onSources: (sources) => {
            setActiveSources(sources);
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantTempId ? { ...m, sources } : m))
            );
          },
          onToken: (token) => {
            assembled += token;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantTempId ? { ...m, content: assembled } : m))
            );
          },
          onDone: (done) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantTempId
                  ? {
                      ...m,
                      id: done.message_id || assistantTempId,
                      content: done.answer,
                      sources: done.sources,
                      trace: done.trace,
                      intent: done.intent,
                      grounding_score: done.grounding_score,
                      provider: done.provider,
                      latency_ms: done.latency_ms,
                    }
                  : m
              )
            );
            setActiveSources(done.sources);
            setActiveTrace(done.trace);
            refreshConversations(activeWorkspaceId);
            refreshStatus();
          },
          onError: (err) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantTempId ? { ...m, content: `Error: ${err}` } : m
              )
            );
          },
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        const msg = err instanceof Error ? err.message : "Failed to reach Aura backend";
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantTempId ? { ...m, content: msg } : m))
        );
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const handleCitationClick = (cid: string, sources?: Source[]) => {
    if (sources && sources.length > 0) setActiveSources(sources);
    setEvidenceOpen(true);
    setMobileEvidenceOpen(true);
    setHighlightedCitation(cid);
    setTimeout(() => {
      document.getElementById(`source-${cid}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 60);
  };

  const handleFeedback = async (messageId: string, feedback: number) => {
    setMessages((prev) => prev.map((m) => (m.id === messageId ? { ...m, feedback } : m)));
    try {
      await api.submitFeedback(messageId, feedback);
    } catch {
      // ignore
    }
  };

  const showSourcesPanel = activeView === "chat" && messages.length > 0;

  return (
    <div className="h-screen w-screen flex flex-col bg-[var(--bg)] overflow-hidden text-[var(--ink)]">
      {/* Full-width slim top global bar matching Dribbble shot */}
      <header className="h-[48px] shrink-0 px-3.5 bg-[var(--rail)] border-b border-[var(--border)] flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <button
            onClick={() => setMobileMenuOpen(true)}
            className="md:hidden h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)]"
          >
            <Menu className="h-4 w-4" />
          </button>

          {/* Iconic white triple-cube isometric brand mark from Dribbble shot */}
          <button
            onClick={() => {
              setActiveView("documents");
              setActiveCategory("All");
            }}
            className="flex items-center gap-2.5 cursor-pointer group"
            title="Aura Knowledge Base"
          >
            <svg width="26" height="26" viewBox="0 0 28 28" fill="none" aria-hidden="true">
              <path d="M14 3L19 5.8V11.4L14 14.2L9 11.4V5.8L14 3Z" fill="var(--ink)" />
              <path d="M8.2 13.4L13.2 16.2V21.8L8.2 24.6L3.2 21.8V16.2L8.2 13.4Z" fill="var(--ink)" opacity="0.92" />
              <path d="M19.8 13.4L24.8 16.2V21.8L19.8 24.6L14.8 21.8V16.2L19.8 13.4Z" fill="var(--ink)" opacity="0.78" />
            </svg>
            <span className="text-[13.5px] font-semibold tracking-tight text-[var(--ink)] hidden sm:inline">
              Aura
            </span>
          </button>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={() => setCommandOpen(true)}
            className="hidden sm:inline-flex items-center gap-2 h-7.5 px-2.5 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] text-[12px] text-[var(--ink-muted)] hover:text-[var(--ink)] hover:border-[var(--border-strong)] transition cursor-pointer"
          >
            <Search className="h-3.5 w-3.5" />
            <span>Quick jump</span>
            <kbd className="text-[10px] font-mono-num opacity-70">⌘K</kbd>
          </button>

          {showSourcesPanel && (
            <button
              onClick={() => {
                setEvidenceOpen((v) => !v);
                setMobileEvidenceOpen((v) => !v);
              }}
              className="h-7.5 px-2.5 rounded-lg inline-flex items-center gap-1.5 text-[12px] font-medium bg-[var(--surface-active)] border border-[var(--border-strong)] text-[var(--ink)] cursor-pointer"
            >
              <PanelRight className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sources</span>
              {activeSources.length > 0 && (
                <span className="font-mono-num text-[11px] text-[var(--sage-ink)]">
                  {activeSources.length}
                </span>
              )}
            </button>
          )}
        </div>
      </header>

      {/* 3-Column Workspace Below Top Bar */}
      <div className="flex-1 flex min-h-0 overflow-hidden">
        <Sidebar
          workspaces={workspaces}
          activeWorkspaceId={activeWorkspaceId}
          onSelectWorkspace={handleSelectWorkspace}
          onCreateWorkspace={handleCreateWorkspace}
          onDeleteWorkspace={handleDeleteWorkspace}
          conversations={conversations}
          activeConversationId={activeConversationId}
          onSelectConversation={handleSelectConversation}
          onNewChat={handleNewChat}
          onDeleteConversation={handleDeleteConversation}
          activeView={activeView}
          onChangeView={setActiveView}
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
          onOpenSettings={() => setSettingsOpen(true)}
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed((v) => !v)}
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
          activeCategory={activeCategory}
          onSelectCategory={setActiveCategory}
          user={user}
          onOpenAuth={() => setAuthOpen(true)}
          onLogout={handleLogout}
        />

        <main className="flex-1 min-w-0 h-full overflow-hidden">
          {activeView === "documents" && (
            <DocumentsView
              workspace={activeWorkspace}
              activeCategory={activeCategory}
              onSelectCategory={setActiveCategory}
              onRefreshWorkspaces={async () => {
                await refreshWorkspaces();
                await refreshDocs(activeWorkspaceId);
              }}
              onAskWorkspace={(q) => {
                setActiveView("chat");
                handleSend(q);
              }}
              onOpenAddSource={(tab) => {
                setAddSourceTab(tab);
                setAddSourceOpen(true);
              }}
            />
          )}
          {activeView === "chat" && (
            <ChatView
              workspace={activeWorkspace}
              documents={workspaceDocs}
              conversations={conversations}
              status={status}
              mode={chatMode}
              onChangeMode={setChatMode}
              messages={messages}
              streaming={streaming}
              liveTrace={liveTrace}
              onSend={handleSend}
              onStop={() => abortRef.current?.abort()}
              onSelectConversation={handleSelectConversation}
              onUploadFiles={handleUploadFiles}
              onOpenLibrary={() => setActiveView("documents")}
              onOpenSettings={() => setSettingsOpen(true)}
              onOpenAddSource={(tab) => {
                setAddSourceTab(tab);
                setAddSourceOpen(true);
              }}
              onOpenGraph={() => setActiveView("graph")}
              onOpenEvals={() => setActiveView("evals")}
              onCitationClick={handleCitationClick}
              onInspectTrace={(steps) => {
                setTraceModalSteps(steps);
                setTraceModalOpen(true);
              }}
              onFeedback={handleFeedback}
              exportUrl={
                activeConversationId ? api.exportConversationUrl(activeConversationId, "md") : null
              }
            />
          )}
          {activeView === "graph" && (
            <GraphView
              workspace={activeWorkspace}
              theme={theme}
              onAskAbout={(topic) => {
                setActiveView("chat");
                handleSend(topic);
              }}
            />
          )}
          {activeView === "evals" && <EvalsView workspace={activeWorkspace} theme={theme} />}
        </main>

        {showSourcesPanel && evidenceOpen && (
          <aside className="hidden lg:block w-[328px] shrink-0 h-full">
            <EvidenceDrawer
              sources={activeSources}
              trace={activeTrace}
              highlightedCitation={highlightedCitation}
              lastQuery={lastQuery}
              onOpenTrace={() => {
                setTraceModalSteps(activeTrace);
                setTraceModalOpen(true);
              }}
            />
          </aside>
        )}
      </div>

      {showSourcesPanel && mobileEvidenceOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex justify-end">
          <div className="absolute inset-0 bg-black/60" onClick={() => setMobileEvidenceOpen(false)} />
          <aside className="relative z-10 w-[324px] max-w-[90vw] h-full">
            <EvidenceDrawer
              sources={activeSources}
              trace={activeTrace}
              highlightedCitation={highlightedCitation}
              lastQuery={lastQuery}
              onOpenTrace={() => {
                setTraceModalSteps(activeTrace);
                setTraceModalOpen(true);
              }}
              onCloseMobile={() => setMobileEvidenceOpen(false)}
            />
          </aside>
        </div>
      )}

      <AgentTraceModal
        open={traceModalOpen}
        trace={traceModalSteps}
        onClose={() => setTraceModalOpen(false)}
      />
      <CommandPalette
        open={commandOpen}
        onClose={() => setCommandOpen(false)}
        workspaces={workspaces}
        onSelectWorkspace={handleSelectWorkspace}
        onChangeView={setActiveView}
        onNewChat={handleNewChat}
        onOpenSettings={() => setSettingsOpen(true)}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
      />
      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        status={status}
        topK={topK}
        alpha={alpha}
        onChangeTopK={setTopK}
        onChangeAlpha={setAlpha}
        onRefreshStatus={refreshStatus}
      />
      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthenticated={handleAuthenticated}
      />
      <AddSourceModal
        open={addSourceOpen}
        initialTab={addSourceTab}
        onClose={() => setAddSourceOpen(false)}
        onScrapeUrl={handleScrapeUrl}
        onPasteNote={handlePasteNote}
      />
    </div>
  );
}
