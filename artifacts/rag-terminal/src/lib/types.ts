export type ChatMode = "rag" | "wiki" | "chat";

export type MainTheme = "dark" | "light" | "midnight" | "sepia";
export type AccentTheme = "green" | "blue" | "purple" | "amber" | "rose" | "cyan" | "teal" | "indigo" | "orange" | "pink" | "custom";
export type FontTheme = "inter" | "system" | "mono" | "serif" | "rounded";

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

export interface Project {
  id: string;
  name: string;
  created_at: string;
  color?: string;
  doc_chunks?: number;
  wiki_page_count?: number;
  chat_count?: number;
}

export interface Chat {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  preview: string;
  mode?: ChatMode;
}

export interface Document {
  filename: string;
  doc_hash: string;
  ingested_at: string;
  file_size_bytes: number;
  chunk_count: number;
}

export interface WikiPage {
  slug: string;
  filename: string;
  title: string;
  size_bytes: number;
  modified: string;
}

export interface SystemStatus {
  status: "ok" | "error";
  ollama: { running: boolean; model_count: number };
  projects: number;
}

export interface AnalyticsRecord {
  timestamp: string;
  query: string;
  model_id: string;
  mode: string;
  latency_ms: number;
  tokens: number;
  project_id?: string;
  feedback?: string;
}
