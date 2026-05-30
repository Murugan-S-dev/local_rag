import type { ChatMode, AnalyticsRecord } from "./types";

const BASE = "/rag-api";

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json() as Promise<T>;
}

async function patch<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json() as Promise<T>;
}

async function del<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`, { method: "DELETE" });
  if (!r.ok) throw new Error(r.statusText);
  return r.json() as Promise<T>;
}

// ── Health / Models ────────────────────────────────────────────────────────────
export const fetchHealth = () => get<import("./types").SystemStatus>("/health");
export const fetchModels = () =>
  get<{ models: import("./types").Model[]; ollama_running: boolean }>("/models");

// ── Projects ───────────────────────────────────────────────────────────────────
export const fetchProjects = () =>
  get<{ projects: import("./types").Project[] }>("/projects");

export const createProject = (name: string, color = "green") =>
  post<import("./types").Project>("/projects", { name, color });

export const deleteProject = (projectId: string) =>
  del<{ ok: boolean }>(`/projects/${projectId}`);

export const renameProject = (projectId: string, name: string) =>
  patch<import("./types").Project>(`/projects/${projectId}`, { name });

export const exportProjectZip = async (projectId: string, projectName: string): Promise<void> => {
  const r = await fetch(`${BASE}/projects/${projectId}/export`);
  if (!r.ok) throw new Error("Export failed");
  const blob = await r.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${projectName.replace(/\W+/g, "_")}.zip`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
};

export const importProjectZip = async (file: File): Promise<{ project: import("./types").Project; ok: boolean }> => {
  const fd = new FormData();
  fd.append("file", file);
  const r = await fetch(`${BASE}/projects/import`, { method: "POST", body: fd });
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error((err as { detail?: string }).detail ?? r.statusText);
  }
  return r.json() as Promise<{ project: import("./types").Project; ok: boolean }>;
};

// ── Chats ──────────────────────────────────────────────────────────────────────
export const fetchChats = (projectId: string) =>
  get<{ chats: import("./types").Chat[] }>(`/projects/${projectId}/chats`);

export const createChat = (projectId: string, title = "New Chat", mode = "rag") =>
  post<import("./types").Chat>(`/projects/${projectId}/chats`, { title, mode });

export const fetchChat = (projectId: string, chatId: string) =>
  get<{ messages: import("./types").ChatMessage[]; title: string; mode: string }>(
    `/projects/${projectId}/chats/${chatId}`,
  );

export const updateChat = (
  projectId: string,
  chatId: string,
  messages: import("./types").ChatMessage[],
  title?: string,
  mode?: string,
) =>
  patch<{ ok: boolean }>(`/projects/${projectId}/chats/${chatId}`, {
    messages,
    title,
    mode,
  });

export const deleteChat = (projectId: string, chatId: string) =>
  del<{ ok: boolean }>(`/projects/${projectId}/chats/${chatId}`);

// ── Streaming Chat ─────────────────────────────────────────────────────────────
export async function* streamChat(
  query: string,
  projectId: string,
  chatId: string | null,
  modelId: string,
  mode: ChatMode,
  memoryEnabled: boolean,
  onSources: (sources: import("./types").Source[]) => void,
  chunkCount = 5,
  memoryContextSize = 6,
): AsyncGenerator<string> {
  const res = await fetch(`${BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      project_id: projectId,
      chat_id: chatId,
      model_id: modelId,
      mode,
      memory_enabled: memoryEnabled,
      chunk_count: chunkCount,
      memory_context_size: memoryContextSize,
    }),
  });
  if (!res.ok || !res.body) throw new Error(`Chat failed: ${res.statusText}`);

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
      let parsed: Record<string, unknown>;
      try {
        parsed = JSON.parse(raw) as Record<string, unknown>;
      } catch {
        continue; // skip malformed JSON only
      }
      if (parsed.error) throw new Error(String(parsed.error));
      if (parsed.token) yield String(parsed.token);
      if (parsed.sources) onSources(parsed.sources as import("./types").Source[]);
      if (parsed.done) return;
    }
  }
}

// ── Documents ──────────────────────────────────────────────────────────────────
export const fetchDocuments = (projectId: string) =>
  get<{ documents: import("./types").Document[]; stats: { total_chunks: number } }>(
    `/projects/${projectId}/documents`,
  );

export async function uploadDocument(
  projectId: string,
  file: File,
  compileWiki: boolean,
  wikiModelId: string,
  chunkSize: number,
  chunkOverlap: number,
): Promise<{ filename: string; num_chunks: number; wiki_compiling: boolean }> {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("compile_wiki", String(compileWiki));
  fd.append("wiki_model_id", wikiModelId);
  fd.append("chunk_size", String(chunkSize));
  fd.append("chunk_overlap", String(chunkOverlap));
  const r = await fetch(`${BASE}/projects/${projectId}/documents/upload`, {
    method: "POST",
    body: fd,
  });
  if (!r.ok) throw new Error((await r.json().catch(() => ({ detail: r.statusText }))).detail);
  return r.json();
}

export const deleteDocument = (projectId: string, filename: string) =>
  del<{ deleted_chunks: number }>(
    `/projects/${projectId}/documents/${encodeURIComponent(filename)}`,
  );

// ── Wiki ───────────────────────────────────────────────────────────────────────
export const fetchWikiPages = (projectId: string) =>
  get<{ pages: import("./types").WikiPage[]; stats: { page_count: number; vector_count: number } }>(
    `/projects/${projectId}/wiki`,
  );

export const searchWikiApi = (projectId: string, q: string, n = 6) =>
  get<{ results: Array<{ text: string; score: number; metadata: Record<string, unknown> }> }>(
    `/projects/${projectId}/wiki/search?q=${encodeURIComponent(q)}&n=${n}`,
  );

export const fetchWikiPage = (projectId: string, slug: string) =>
  get<{ slug: string; content: string }>(`/projects/${projectId}/wiki/${slug}`);

export const importWiki = (sourceProjectId: string, targetProjectId: string, pageSlugs?: string[]) =>
  post<{ imported: number }>("/wiki/import", {
    source_project_id: sourceProjectId,
    target_project_id: targetProjectId,
    page_slugs: pageSlugs ?? null,
  });

// ── Settings ───────────────────────────────────────────────────────────────────
export const fetchSettings = () =>
  get<{ api_keys: Record<string, { env_var: string; set: boolean; hint?: string }>; ollama_url: string; tavily_set: boolean }>(
    "/settings",
  );
export const updateSetting = (key: string, value: string) =>
  post<{ ok: boolean }>("/settings", { key, value });
export const fetchOllamaStatus = () =>
  get<{ running: boolean; available_models: Array<{ name: string; size: number }> }>("/ollama/status");

// ── Analytics (local) ─────────────────────────────────────────────────────────
const AK = "rag_analytics_v2";
export function saveAnalyticsRecord(rec: AnalyticsRecord) {
  const ex: AnalyticsRecord[] = JSON.parse(localStorage.getItem(AK) ?? "[]");
  ex.push(rec);
  localStorage.setItem(AK, JSON.stringify(ex.slice(-500)));
}
export function getAnalyticsRecords(): AnalyticsRecord[] {
  return JSON.parse(localStorage.getItem(AK) ?? "[]");
}
export function clearAnalytics() {
  localStorage.removeItem(AK);
}
