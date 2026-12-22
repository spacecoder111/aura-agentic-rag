export type ActiveView = "chat" | "documents" | "graph" | "evals";
export type ChatMode = "workspace" | "general";
export type ThemeMode = "dark" | "light";

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  created_at?: string;
}

export interface Workspace {
  id: string;
  name: string;
  description: string;
  color: string;
  created_at: string;
  doc_count: number;
  chunk_count: number;
  word_count: number;
  ocr_count: number;
  conversation_count: number;
}

export interface DocumentItem {
  id: string;
  workspace_id: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  status: string;
  chunks: number;
  pages: number | null;
  ocr_used: boolean;
  word_count: number;
  error?: string | null;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface ChunkItem {
  id: string;
  document_id: string;
  filename: string;
  page: number | null;
  chunk_index: number;
  heading: string | null;
  text: string;
  token_count: number;
  embedding_model: string;
}

export interface Source {
  citation_id: string;
  chunk_id?: string;
  document_id: string;
  filename: string;
  page: number | null;
  heading?: string | null;
  text: string;
  score: number;
  dense_score?: number;
  lexical_score?: number;
}

export interface TraceStep {
  node: string;
  label: string;
  status: "running" | "completed" | "skipped" | "error";
  duration_ms: number;
  summary: string;
  details?: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  sources?: Source[];
  trace?: TraceStep[];
  intent?: string | null;
  grounding_score?: number | null;
  provider?: string | null;
  latency_ms?: number | null;
  feedback?: number;
  created_at?: string;
}

export interface ConversationSummary {
  id: string;
  workspace_id: string | null;
  title: string;
  mode: ChatMode;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  workspace_id: string | null;
  title: string;
  mode: ChatMode;
  messages: ChatMessage[];
  created_at: string;
  updated_at: string;
}

export interface GraphNode {
  id: string;
  label: string;
  group: string;
  weight: number;
  meta?: Record<string, unknown>;
}

export interface GraphLink {
  source: string;
  target: string;
  weight: number;
  kind: string;
}

export interface KnowledgeGraph {
  nodes: GraphNode[];
  links: GraphLink[];
}

export interface EvalCaseResult {
  query: string;
  category: string;
  recall: number;
  grounding: number;
  citation_coverage: number;
  latency_ms: number;
  sources_count: number;
  cited_count: number;
  matched_terms: string[];
  expected_terms: string[];
  retried: boolean;
  intent: string;
  passed: boolean;
}

export interface EvalRun {
  id: string;
  workspace_id: string;
  total_cases: number;
  avg_recall: number;
  avg_grounding: number;
  avg_citation_coverage: number;
  avg_latency_ms: number;
  pass_rate: number;
  results: EvalCaseResult[];
  created_at: string;
}

export interface SystemStatus {
  app: string;
  tagline: string;
  version: string;
  ocr_available: boolean;
  ocr_version?: string | null;
  supported_formats: string[];
  llm: {
    provider: string;
    active_provider: string;
    ready: boolean;
    gemini_configured: boolean;
    gemini_model: string;
    openai_configured: boolean;
    openai_model: string;
    openai_base_url: string;
  };
  defaults: {
    top_k: number;
    hybrid_alpha: number;
    chunk_size: number;
    chunk_overlap: number;
  };
  metrics: {
    workspaces: number;
    documents: number;
    chunks: number;
    conversations: number;
    total_queries: number;
    avg_latency_ms: number;
    avg_grounding: number;
  };
}
