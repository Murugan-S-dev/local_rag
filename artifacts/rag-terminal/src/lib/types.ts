export type ChatMode = "rag" | "wiki" | "agent" | "chat";

export interface Model {
  id: string;
  label: string;
  provider: string;
  tags: string[];
  context_window: number;
  requires_key: boolean;
  status: "available" | "pending" | "offline" | "no_key";
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  mode?: ChatMode;
  sources?: Source[];
  isStreaming?: boolean;
  error?: boolean;
}

export interface Source {
  name?: string;
  title?: string;
  score?: number;
  page?: string | number;
}

export interface Document {
  filename: string;
  doc_hash: string;
  ingested_at: string;
  file_size_bytes: number;
  chunk_count: number;
  extension?: string;
}

export interface WikiPage {
  slug: string;
  filename: string;
  title: string;
  size_bytes: number;
  modified: string;
}

export interface Session {
  session_id: string;
  updated_at: string;
  message_count: number;
  preview: string;
}

export interface SystemStatus {
  status: "ok" | "error";
  ollama: { running: boolean; model_count: number };
  docs: { total_chunks: number };
  wiki: { page_count: number };
}

export interface AnalyticsRecord {
  timestamp: string;
  query: string;
  model_id: string;
  provider: string;
  mode: string;
  response_tokens: number;
  cost_usd: number;
  latency_ms: number;
  feedback?: string;
}
