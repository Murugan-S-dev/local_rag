import { create } from "zustand";
import { persist } from "zustand/middleware";
import type {
  Project, Chat, ChatMessage, Model, SystemStatus,
  ChatMode, MainTheme, AccentTheme, FontTheme,
} from "../lib/types";

interface AppStore {
  // Status
  status: SystemStatus | null;
  setStatus: (s: SystemStatus) => void;
  // Models
  models: Model[];
  setModels: (m: Model[]) => void;
  currentModelId: string;
  setCurrentModelId: (id: string) => void;
  ollamaRunning: boolean;
  setOllamaRunning: (v: boolean) => void;
  // Mode
  currentMode: ChatMode;
  setCurrentMode: (m: ChatMode) => void;
  // Projects
  projects: Project[];
  setProjects: (p: Project[]) => void;
  currentProjectId: string | null;
  setCurrentProjectId: (id: string | null) => void;
  // Chats
  chats: Chat[];
  setChats: (c: Chat[]) => void;
  currentChatId: string | null;
  setCurrentChatId: (id: string | null) => void;
  // Messages
  messages: ChatMessage[];
  isStreaming: boolean;
  setMessages: (m: ChatMessage[]) => void;
  addMessage: (m: ChatMessage) => void;
  updateLastMessage: (partial: Partial<ChatMessage>) => void;
  clearMessages: () => void;
  setStreaming: (v: boolean) => void;
  // Usage
  sessionTokens: number;
  addTokens: (n: number) => void;
  resetTokens: () => void;
  // View
  currentView: "chat" | "knowledge" | "settings";
  setCurrentView: (v: "chat" | "knowledge" | "settings") => void;
  sidebarOpen: boolean;
  setSidebarOpen: (v: boolean) => void;
  // Theme
  mainTheme: MainTheme;
  setMainTheme: (t: MainTheme) => void;
  accentTheme: AccentTheme;
  setAccentTheme: (t: AccentTheme) => void;
  fontTheme: FontTheme;
  setFontTheme: (f: FontTheme) => void;
  // Toggles
  memoryEnabled: boolean;
  setMemoryEnabled: (v: boolean) => void;
  autoCompileWiki: boolean;
  setAutoCompileWiki: (v: boolean) => void;
  showSources: boolean;
  setShowSources: (v: boolean) => void;
  // Chat tuning
  memoryContextSize: number;
  setMemoryContextSize: (v: number) => void;
  ragChunkCount: number;
  setRagChunkCount: (v: number) => void;
  // Custom accent
  customAccentHsl: string;
  setCustomAccentHsl: (h: string) => void;
}

export const useAppStore = create<AppStore>()(
  persist(
    (set) => ({
      status: null,
      setStatus: (status) => set({ status }),

      models: [],
      setModels: (models) => set({ models }),
      currentModelId: "phi4",
      setCurrentModelId: (currentModelId) => set({ currentModelId }),
      ollamaRunning: false,
      setOllamaRunning: (ollamaRunning) => set({ ollamaRunning }),

      currentMode: "rag",
      setCurrentMode: (currentMode) => set({ currentMode }),

      projects: [],
      setProjects: (projects) => set({ projects }),
      currentProjectId: null,
      setCurrentProjectId: (currentProjectId) => set({ currentProjectId }),

      chats: [],
      setChats: (chats) => set({ chats }),
      currentChatId: null,
      setCurrentChatId: (currentChatId) => set({ currentChatId }),

      messages: [],
      isStreaming: false,
      setMessages: (messages) => set({ messages }),
      addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
      updateLastMessage: (partial) =>
        set((s) => {
          if (!s.messages.length) return s;
          const msgs = [...s.messages];
          msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], ...partial };
          return { messages: msgs };
        }),
      clearMessages: () => set({ messages: [] }),
      setStreaming: (isStreaming) => set({ isStreaming }),

      sessionTokens: 0,
      addTokens: (n) => set((s) => ({ sessionTokens: s.sessionTokens + n })),
      resetTokens: () => set({ sessionTokens: 0 }),

      currentView: "chat",
      setCurrentView: (currentView) => set({ currentView }),
      sidebarOpen: true,
      setSidebarOpen: (sidebarOpen) => set({ sidebarOpen }),

      mainTheme: "dark",
      setMainTheme: (mainTheme) => {
        document.documentElement.setAttribute("data-theme", mainTheme);
        set({ mainTheme });
      },
      accentTheme: "green",
      setAccentTheme: (accentTheme) => {
        if (accentTheme !== "custom") {
          document.documentElement.setAttribute("data-accent", accentTheme);
          document.documentElement.style.removeProperty("--primary");
          document.documentElement.style.removeProperty("--primary-hover");
          document.documentElement.style.removeProperty("--ring");
        }
        set({ accentTheme });
      },
      fontTheme: "inter",
      setFontTheme: (fontTheme) => {
        document.documentElement.setAttribute("data-font", fontTheme);
        set({ fontTheme });
      },

      memoryEnabled: true,
      setMemoryEnabled: (memoryEnabled) => set({ memoryEnabled }),
      autoCompileWiki: true,
      setAutoCompileWiki: (autoCompileWiki) => set({ autoCompileWiki }),
      showSources: true,
      setShowSources: (showSources) => set({ showSources }),

      memoryContextSize: 6,
      setMemoryContextSize: (memoryContextSize) => set({ memoryContextSize }),
      ragChunkCount: 5,
      setRagChunkCount: (ragChunkCount) => set({ ragChunkCount }),

      customAccentHsl: "215 90% 58%",
      setCustomAccentHsl: (customAccentHsl) => {
        document.documentElement.style.setProperty("--primary", customAccentHsl);
        const parts = customAccentHsl.split(/[\s%]+/).map(Number);
        const [h, s, l] = parts;
        document.documentElement.style.setProperty("--primary-hover", `${h} ${s}% ${Math.min(l + 8, 92)}%`);
        document.documentElement.style.setProperty("--ring", `${h} ${s}% ${Math.min(l + 10, 92)}% / .35`);
        set({ customAccentHsl, accentTheme: "custom" });
      },
    }),
    {
      name: "rag-terminal-v3",
      version: 1,
      migrate: (persisted: unknown) => {
        const s = persisted as Record<string, unknown>;
        const validModes = new Set(["rag", "wiki", "chat"]);
        if (!validModes.has(s.currentMode as string)) {
          s.currentMode = "rag";
        }
        const validThemes = new Set(["dark", "light", "midnight", "sepia"]);
        if (!validThemes.has(s.mainTheme as string)) {
          s.mainTheme = "dark";
        }
        return s;
      },
      partialize: (s) => ({
        currentModelId: s.currentModelId,
        currentMode: s.currentMode,
        mainTheme: s.mainTheme,
        accentTheme: s.accentTheme,
        fontTheme: s.fontTheme,
        memoryEnabled: s.memoryEnabled,
        autoCompileWiki: s.autoCompileWiki,
        showSources: s.showSources,
        sidebarOpen: s.sidebarOpen,
        currentProjectId: s.currentProjectId,
        memoryContextSize: s.memoryContextSize,
        ragChunkCount: s.ragChunkCount,
        customAccentHsl: s.customAccentHsl,
      }),
    },
  ),
);
