import type { ChatMode, AnalyticsRecord } from "./types";

const BASE = "/rag-api";

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) {
    const err = await r.text();
    throw new Error(err || r.statusText);
  }
  return r.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const err = await r.text();
    throw new Error(err || r.statusText);
  }
  return r.json() as Promise<T>;
}

async function del<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`, { method: "DELETE" });
  if (!r.ok) throw new Error(r.statusText);
  return r.json() as Promise<T>;
}

// Health
export const fetchHealth = () => get<import("./types").SystemStatus>("/health");

// Models
export const fetchModels = () =>
  get<{ models: import("./types").Model[]; ollama_running: boolean }>("/models");

// Chat streaming — returns an async generator of tokens
export async function* streamChat(
  query: string,
  modelId: string,
  mode: ChatMode,
  sessionId: string | null,
  memoryEnabled: boolean,
  onSources: (sources: import("./types").Source[]) => void,
): AsyncGenerator<string> {
  const res = await fetch(`${BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      model_id: modelId,
      mode,
      session_id: sessionId,
      memory_enabled: memoryEnabled,
    }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Chat request failed: ${res.statusText}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      const raw = line.slice(6).trim();
      if (!raw) continue;
      try {
        const parsed = JSON.parse(raw);
        if (parsed.error) throw new Error(parsed.error);
        if (parsed.token) yield parsed.token as string;
        if (parsed.sources) onSources(parsed.sources);
        if (parsed.done) return;
      } catch {
        // ignore malformed chunks
      }
    }
  }
}

// Documents
export const fetchDocuments = () =>
  get<{ documents: import("./types").Document[]; stats: { total_chunks: number } }>("/documents");

export async function uploadDocument(
  file: File,
  compileWiki: boolean,
  wikiModelId: string,
  chunkSize: number,
  chunkOverlap: number,
): Promise<{ filename: string; num_chunks: number; wiki_pages_compiled: number }> {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("compile_wiki", String(compileWiki));
  fd.append("wiki_model_id", wikiModelId);
  fd.append("chunk_size", String(chunkSize));
  fd.append("chunk_overlap", String(chunkOverlap));
  const r = await fetch(`${BASE}/documents/upload`, { method: "POST", body: fd });
  if (!r.ok) {
    const e = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(e.detail || r.statusText);
  }
  return r.json();
}

export const deleteDocument = (filename: string) =>
  del<{ deleted_chunks: number }>(`/documents/${encodeURIComponent(filename)}`);

// Wiki
export const fetchWikiPages = () =>
  get<{ pages: import("./types").WikiPage[]; stats: { page_count: number; vector_count: number } }>("/wiki/pages");

export const searchWiki = (q: string, n = 6) =>
  get<{ results: Array<{ text: string; score: number; metadata: Record<string, unknown> }> }>(
    `/wiki/search?q=${encodeURIComponent(q)}&n=${n}`,
  );

export const fetchWikiPage = (slug: string) =>
  get<{ slug: string; content: string }>(`/wiki/${slug}`);

// Sessions
export const fetchSessions = () =>
  get<{ sessions: import("./types").Session[] }>("/sessions");

export const saveSession = (
  sessionId: string,
  messages: import("./types").ChatMessage[],
  metadata: Record<string, unknown> = {},
) => post<{ ok: boolean }>("/sessions", { session_id: sessionId, messages, metadata });

export const loadSession = (sessionId: string) =>
  get<{ messages: import("./types").ChatMessage[] }>(`/sessions/${sessionId}`);

export const deleteSessionApi = (sessionId: string) =>
  del<{ ok: boolean }>(`/sessions/${sessionId}`);

// Settings
export const fetchSettings = () =>
  get<{
    api_keys: Record<string, { env_var: string; set: boolean }>;
    ollama_url: string;
    tavily_set: boolean;
  }>("/settings");

export const updateSetting = (key: string, value: string) =>
  post<{ ok: boolean }>("/settings", { key, value });

export const fetchOllamaStatus = () =>
  get<{ running: boolean; available_models: Array<{ name: string; size: number }> }>("/ollama/status");

// Analytics (local session storage only — no server)
const ANALYTICS_KEY = "rag_analytics";

export function saveAnalyticsRecord(rec: AnalyticsRecord) {
  const existing: AnalyticsRecord[] = JSON.parse(localStorage.getItem(ANALYTICS_KEY) ?? "[]");
  existing.push(rec);
  localStorage.setItem(ANALYTICS_KEY, JSON.stringify(existing.slice(-500)));
}

export function getAnalyticsRecords(): AnalyticsRecord[] {
  return JSON.parse(localStorage.getItem(ANALYTICS_KEY) ?? "[]");
}

export function clearAnalytics() {
  localStorage.removeItem(ANALYTICS_KEY);
}
