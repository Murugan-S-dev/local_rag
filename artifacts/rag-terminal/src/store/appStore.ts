import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { ChatMessage, ChatMode, Model, SystemStatus, Session } from "../lib/types";
import { saveSession as apiSaveSession } from "../lib/api";

interface AppState {
  // Chat
  messages: ChatMessage[];
  isStreaming: boolean;
  sessionId: string;

  // Mode & Model
  mode: ChatMode;
  modelId: string;
  memoryEnabled: boolean;
  showSources: boolean;

  // Navigation
  page: "chat" | "documents" | "wiki" | "settings" | "analytics";

  // System status
  status: SystemStatus | null;
  models: Model[];
  ollamaRunning: boolean;

  // Sessions
  sessions: Session[];

  // Sidebar
  sidebarOpen: boolean;

  // Analytics
  analyticsRecords: Array<{
    timestamp: string;
    query: string;
    model_id: string;
    mode: string;
    latency_ms: number;
    tokens: number;
    feedback?: string;
  }>;

  // Actions
  setMessages: (m: ChatMessage[]) => void;
  addMessage: (m: ChatMessage) => void;
  updateLastMessage: (patch: Partial<ChatMessage>) => void;
  setStreaming: (v: boolean) => void;
  setMode: (m: ChatMode) => void;
  setModelId: (id: string) => void;
  setMemoryEnabled: (v: boolean) => void;
  setShowSources: (v: boolean) => void;
  setPage: (p: AppState["page"]) => void;
  setStatus: (s: SystemStatus) => void;
  setModels: (m: Model[]) => void;
  setOllamaRunning: (v: boolean) => void;
  setSessions: (s: Session[]) => void;
  setSidebarOpen: (v: boolean) => void;
  newSession: () => void;
  addAnalyticsRecord: (r: AppState["analyticsRecords"][0]) => void;
  clearChat: () => void;
  triggerSave: () => Promise<void>;
}

function genSessionId() {
  return `session_${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "")}`;
}

export const useAppStore = create<AppState>()(
  persist(
    (set, get) => ({
      messages: [],
      isStreaming: false,
      sessionId: genSessionId(),
      mode: "rag",
      modelId: "phi4",
      memoryEnabled: true,
      showSources: true,
      page: "chat",
      status: null,
      models: [],
      ollamaRunning: false,
      sessions: [],
      sidebarOpen: true,
      analyticsRecords: [],

      setMessages: (m) => set({ messages: m }),
      addMessage: (m) => set((s) => ({ messages: [...s.messages, m] })),
      updateLastMessage: (patch) =>
        set((s) => {
          if (!s.messages.length) return {};
          const msgs = [...s.messages];
          msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], ...patch };
          return { messages: msgs };
        }),
      setStreaming: (v) => set({ isStreaming: v }),
      setMode: (m) => set({ mode: m }),
      setModelId: (id) => set({ modelId: id }),
      setMemoryEnabled: (v) => set({ memoryEnabled: v }),
      setShowSources: (v) => set({ showSources: v }),
      setPage: (p) => set({ page: p }),
      setStatus: (s) => set({ status: s }),
      setModels: (m) => set({ models: m }),
      setOllamaRunning: (v) => set({ ollamaRunning: v }),
      setSessions: (s) => set({ sessions: s }),
      setSidebarOpen: (v) => set({ sidebarOpen: v }),
      addAnalyticsRecord: (r) =>
        set((s) => ({ analyticsRecords: [...s.analyticsRecords.slice(-499), r] })),
      clearChat: () => set({ messages: [] }),
      newSession: () => {
        const old = get();
        // Save old session first
        if (old.messages.length) {
          apiSaveSession(old.sessionId, old.messages, { model: old.modelId }).catch(() => {});
        }
        set({ messages: [], sessionId: genSessionId() });
      },
      triggerSave: async () => {
        const { sessionId, messages, modelId } = get();
        if (messages.length) {
          await apiSaveSession(sessionId, messages, { model: modelId });
        }
      },
    }),
    {
      name: "rag-terminal-state",
      partialize: (s) => ({
        mode: s.mode,
        modelId: s.modelId,
        memoryEnabled: s.memoryEnabled,
        showSources: s.showSources,
        sidebarOpen: s.sidebarOpen,
        analyticsRecords: s.analyticsRecords,
      }),
    },
  ),
);
