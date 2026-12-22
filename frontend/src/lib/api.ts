import type {
  AuthUser,
  ChatMode,
  ChunkItem,
  ConversationDetail,
  ConversationSummary,
  DocumentItem,
  EvalRun,
  KnowledgeGraph,
  Source,
  SystemStatus,
  TraceStep,
  Workspace,
} from "./types";

const TOKEN_KEY = "aura_auth_token";
const GUEST_KEY = "aura_guest_id";

function getGuestId(): string {
  try {
    let id = localStorage.getItem(GUEST_KEY);
    if (!id) {
      id = `g_${Math.random().toString(36).slice(2, 12)}${Date.now().toString(36)}`;
      localStorage.setItem(GUEST_KEY, id);
    }
    return id;
  } catch {
    return "guest_anon";
  }
}

function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore
  }
}

function buildHeaders(isFormData = false): Record<string, string> {
  const headers: Record<string, string> = { "X-Guest-Id": getGuestId() };
  const token = getAuthToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (!isFormData) headers["Content-Type"] = "application/json";
  return headers;
}

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const resp = await fetch(url, {
    credentials: "include",
    headers: buildHeaders(isFormData),
    ...init,
  });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      msg = data.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return resp.json();
}

export const api = {
  authMe: () => req<{ authenticated: boolean; user: AuthUser | null }>("/api/auth/me"),
  signup: async (payload: { name: string; email: string; password: string }) => {
    const res = await req<{ authenticated: boolean; user: AuthUser; token: string }>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setAuthToken(res.token);
    return res;
  },
  login: async (payload: { email: string; password: string }) => {
    const res = await req<{ authenticated: boolean; user: AuthUser; token: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setAuthToken(res.token);
    return res;
  },
  logout: async () => {
    try {
      await req("/api/auth/logout", { method: "POST" });
    } finally {
      setAuthToken(null);
    }
  },
  scrapeUrl: (workspaceId: string, url: string) =>
    req<DocumentItem & { source_url?: string; source_title?: string }>(
      `/api/workspaces/${workspaceId}/documents/scrape`,
      { method: "POST", body: JSON.stringify({ url }) }
    ),
  pasteNote: (workspaceId: string, title: string, content: string) =>
    req<DocumentItem>(`/api/workspaces/${workspaceId}/documents/paste`, {
      method: "POST",
      body: JSON.stringify({ title, content }),
    }),
  getStatus: () => req<SystemStatus>("/api/status"),
  updateSettings: (payload: Record<string, unknown>) =>
    req<{ updated: boolean; llm: SystemStatus["llm"] }>("/api/settings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  testSettings: () =>
    req<{ ok: boolean; provider: string; reply?: string; error?: string }>("/api/settings/test", {
      method: "POST",
    }),
  downloadDocumentUrl: (workspaceId: string, docId: string) =>
    `/api/workspaces/${workspaceId}/documents/${docId}/download`,

  listWorkspaces: () => req<Workspace[]>("/api/workspaces"),
  createWorkspace: (payload: { name: string; description?: string; color?: string }) =>
    req<Workspace>("/api/workspaces", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteWorkspace: (id: string) =>
    req<{ deleted: boolean }>(`/api/workspaces/${id}`, { method: "DELETE" }),
  getGraph: (workspaceId: string) =>
    req<KnowledgeGraph>(`/api/workspaces/${workspaceId}/graph`),
  hybridSearch: (workspaceId: string, query: string, top_k = 8, alpha = 0.62) =>
    req<{ results: Source[]; count: number }>(`/api/workspaces/${workspaceId}/search`, {
      method: "POST",
      body: JSON.stringify({ query, top_k, alpha }),
    }),

  listDocuments: (workspaceId: string) =>
    req<DocumentItem[]>(`/api/workspaces/${workspaceId}/documents`),
  uploadDocuments: (workspaceId: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return req<{
      uploaded: Array<DocumentItem & { ocr_pages?: number; duplicate?: boolean }>;
      errors: Array<{ filename: string; error: string }>;
    }>(`/api/workspaces/${workspaceId}/documents/upload`, { method: "POST", body: fd });
  },
  getDocumentChunks: (workspaceId: string, docId: string) =>
    req<{ document: DocumentItem; chunks: ChunkItem[] }>(
      `/api/workspaces/${workspaceId}/documents/${docId}/chunks`
    ),
  reindexDocument: (workspaceId: string, docId: string) =>
    req<DocumentItem>(`/api/workspaces/${workspaceId}/documents/${docId}/reindex`, {
      method: "POST",
    }),
  deleteDocument: (workspaceId: string, docId: string) =>
    req<{ deleted: boolean }>(`/api/workspaces/${workspaceId}/documents/${docId}`, {
      method: "DELETE",
    }),

  listConversations: (workspaceId?: string | null, search?: string) => {
    const params = new URLSearchParams();
    if (workspaceId) params.set("workspace_id", workspaceId);
    if (search) params.set("search", search);
    const qs = params.toString();
    return req<ConversationSummary[]>(`/api/conversations${qs ? `?${qs}` : ""}`);
  },
  getConversation: (id: string) => req<ConversationDetail>(`/api/conversations/${id}`),
  createConversation: (payload: { title?: string; workspace_id?: string | null; mode: ChatMode }) =>
    req<ConversationDetail>("/api/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  renameConversation: (id: string, title: string) =>
    req<ConversationDetail>(`/api/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),
  deleteConversation: (id: string) =>
    req<{ deleted: boolean }>(`/api/conversations/${id}`, { method: "DELETE" }),
  exportConversationUrl: (id: string, format: "md" | "json" = "md") =>
    `/api/conversations/${id}/export?format=${format}`,

  submitFeedback: (messageId: string, feedback: number) =>
    req<{ updated: boolean }>(`/api/chat/messages/${messageId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ feedback }),
    }),

  listEvals: (workspaceId?: string | null) =>
    req<EvalRun[]>(`/api/evals${workspaceId ? `?workspace_id=${workspaceId}` : ""}`),
  runEval: (workspaceId: string) =>
    req<EvalRun>("/api/evals/run", {
      method: "POST",
      body: JSON.stringify({ workspace_id: workspaceId }),
    }),
};

export interface StreamHandlers {
  onMeta?: (data: { conversation_id: string; user_message_id: string }) => void;
  onTrace?: (step: TraceStep) => void;
  onSources?: (sources: Source[]) => void;
  onToken?: (token: string) => void;
  onDone?: (data: {
    answer: string;
    sources: Source[];
    trace: TraceStep[];
    intent: string;
    grounding_score: number;
    provider: string;
    latency_ms: number;
    conversation_id: string;
    message_id: string;
  }) => void;
  onError?: (err: string) => void;
}

export async function streamChat(
  payload: {
    query: string;
    workspace_id: string | null;
    conversation_id: string | null;
    mode: ChatMode;
    top_k: number;
    alpha: number;
  },
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const resp = await fetch("/api/chat/stream", {
    method: "POST",
    credentials: "include",
    headers: buildHeaders(false),
    body: JSON.stringify(payload),
    signal,
  });

  if (!resp.ok || !resp.body) {
    let message = `Streaming failed (${resp.status})`;
    try {
      const err = await resp.json();
      message = err.detail || message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      const lines = block.split("\n");
      let event = "message";
      let dataLine = "";
      for (const line of lines) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        if (line.startsWith("data:")) dataLine += line.slice(5).trim();
      }
      if (!dataLine) continue;
      try {
        const parsed = JSON.parse(dataLine);
        if (event === "meta") handlers.onMeta?.(parsed);
        else if (event === "trace") handlers.onTrace?.(parsed);
        else if (event === "sources") handlers.onSources?.(parsed);
        else if (event === "token") handlers.onToken?.(parsed);
        else if (event === "done") handlers.onDone?.(parsed);
        else if (event === "error") handlers.onError?.(parsed.error || "Unknown error");
      } catch {
        // ignore malformed chunk
      }
    }
  }
}
