import { useRef, useState, useCallback, useEffect } from "react";
import { useAppStore } from "../store/appStore";
import { streamChat, updateChat, createChat, fetchChats } from "../lib/api";
import type { ChatMessage } from "../lib/types";
import { Send, Square } from "lucide-react";

const MODES = [
  { id: "rag",  label: "RAG",  tip: "Search your documents" },
  { id: "wiki", label: "Wiki", tip: "Query the compiled wiki" },
  { id: "chat", label: "Chat", tip: "Direct conversation" },
] as const;

export function ChatInput() {
  const {
    currentMode, setCurrentMode,
    currentModelId,
    currentProjectId,
    currentChatId, setCurrentChatId,
    setChats,
    memoryEnabled,
    memoryContextSize,
    ragChunkCount,
    addMessage,
    updateLastMessage,
    setStreaming,
    isStreaming,
    addTokens,
    setCurrentView,
    projects,
  } = useAppStore();

  const [text, setText] = useState("");
  const abortRef = useRef<(() => void) | null>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const handler = (e: Event) => {
      const s = (e as CustomEvent<string>).detail;
      setText(s);
      setTimeout(() => textRef.current?.focus(), 0);
    };
    window.addEventListener("rag-set-input", handler);
    return () => window.removeEventListener("rag-set-input", handler);
  }, []);

  const currentProject = projects.find((p) => p.id === currentProjectId);
  const docCount = currentProject?.doc_chunks ?? 0;
  const needsDocs = currentMode === "rag" || currentMode === "wiki";
  const noDocsWarning = needsDocs && docCount === 0;

  const submit = useCallback(async () => {
    const q = text.trim();
    if (!q || isStreaming) return;
    if (!currentProjectId) {
      alert("Select or create a project first.");
      return;
    }
    if ((currentMode === "rag" || currentMode === "wiki") && (projects.find(p => p.id === currentProjectId)?.doc_chunks ?? 0) === 0) {
      return;
    }

    setText("");
    setStreaming(true);

    // Auto-create a chat if none is selected
    let chatId = currentChatId;
    if (!chatId) {
      try {
        const newChat = await createChat(currentProjectId, q.slice(0, 50));
        chatId = newChat.id;
        setCurrentChatId(chatId);
        const { chats: cs } = await fetchChats(currentProjectId).catch(() => ({ chats: [] }));
        setChats(cs);
        setCurrentView("chat");
      } catch {
        setStreaming(false);
        return;
      }
    }

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: "user",
      content: q,
      timestamp: new Date().toISOString(),
      mode: currentMode,
    };

    const aiMsg: ChatMessage = {
      id: `a_${Date.now()}`,
      role: "assistant",
      content: "",
      timestamp: new Date().toISOString(),
      mode: currentMode,
      isStreaming: true,
    };

    addMessage(userMsg);
    addMessage(aiMsg);

    let fullContent = "";
    let sources: ChatMessage["sources"] = [];
    let aborted = false;

    abortRef.current = () => { aborted = true; };

    const finalChatId = chatId;

    try {
      const gen = streamChat(
        q,
        currentProjectId,
        finalChatId,
        currentModelId,
        currentMode,
        memoryEnabled,
        (srcs) => { sources = srcs; },
        ragChunkCount,
        memoryContextSize,
      );

      for await (const token of gen) {
        if (aborted) break;
        fullContent += token;
        addTokens(token.length);
        updateLastMessage({ content: fullContent, isStreaming: true });
      }
    } catch (err) {
      const errMsg = err instanceof Error ? err.message : "Something went wrong";
      fullContent = fullContent || `⚠ ${errMsg}`;
      updateLastMessage({ content: fullContent, error: true, isStreaming: false });
    } finally {
      updateLastMessage({ content: fullContent, isStreaming: false, sources });
      setStreaming(false);
      abortRef.current = null;

      if (currentProjectId && finalChatId) {
        const allMsgs = [...useAppStore.getState().messages];
        const title = allMsgs.find((m) => m.role === "user")?.content.slice(0, 50) ?? "Chat";
        updateChat(currentProjectId, finalChatId, allMsgs, title, currentMode).catch(() => {});
      }
    }
  }, [text, isStreaming, currentMode, currentModelId, currentProjectId, currentChatId, memoryEnabled,
      memoryContextSize, ragChunkCount, projects,
      addMessage, updateLastMessage, setStreaming, addTokens, setCurrentChatId, setChats, setCurrentView]);

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submit();
    }
  };

  const handleStop = () => {
    abortRef.current?.();
    updateLastMessage({ isStreaming: false });
    setStreaming(false);
  };

  const placeholders: Record<string, string> = {
    rag:  "Ask about your documents…",
    wiki: "Search the knowledge wiki…",
    chat: "Chat with the model…",
  };

  return (
    <div style={{ padding: "10px 16px 14px", background: "hsl(var(--bg))" }}>
      <div style={{ display: "flex", gap: 4, marginBottom: 8 }}>
        {MODES.map((m) => (
          <button
            key={m.id}
            className={`mode-pill ${currentMode === m.id ? "active" : ""}`}
            onClick={() => setCurrentMode(m.id)}
            title={m.tip}
          >
            {m.label}
          </button>
        ))}
      </div>

      <div className="chat-input-wrap" style={{ display: "flex", alignItems: "flex-end" }}>
        <textarea
          ref={textRef}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            e.target.style.height = "auto";
            e.target.style.height = Math.min(e.target.scrollHeight, 180) + "px";
          }}
          onKeyDown={handleKey}
          placeholder={placeholders[currentMode] ?? "Type a message…"}
          rows={1}
          disabled={isStreaming && !abortRef.current}
          style={{ flex: 1, maxHeight: 180 }}
        />
        <div style={{ padding: "8px 10px 8px 0", flexShrink: 0 }}>
          {isStreaming ? (
            <button
              className="btn-icon"
              onClick={handleStop}
              title="Stop"
              style={{ background: "hsl(var(--bg-elevated))", border: "1px solid hsl(var(--border))", borderRadius: 8, padding: "5px 7px", color: "#ef4444" }}
            >
              <Square size={14} />
            </button>
          ) : (
            <button
              className="btn-primary"
              onClick={() => void submit()}
              disabled={!text.trim() || !currentProjectId || noDocsWarning}
              style={{ padding: "6px 10px", borderRadius: 9, display: "flex", alignItems: "center", gap: 4 }}
              title={noDocsWarning ? "Upload documents first" : "Send (Enter)"}
            >
              <Send size={13} />
            </button>
          )}
        </div>
      </div>

      {noDocsWarning && (
        <div style={{
          marginTop: 6, padding: "7px 10px",
          background: "hsl(38 92% 52% / .12)",
          border: "1px solid hsl(38 92% 52% / .4)",
          borderRadius: 8, fontSize: ".78rem",
          color: "hsl(38 80% 60%)",
          display: "flex", alignItems: "center", gap: 8,
        }}>
          <span>⚠</span>
          <span>No documents in this project.</span>
          <button
            style={{ marginLeft: "auto", fontSize: ".76rem", color: "hsl(var(--primary))", background: "none", border: "none", cursor: "pointer", padding: 0 }}
            onClick={() => setCurrentView("knowledge")}
          >
            Go to Data Source →
          </button>
        </div>
      )}
      <div style={{ marginTop: 5, fontSize: ".66rem", color: "hsl(var(--text-faint))", display: "flex", justifyContent: "space-between" }}>
        <span>Enter to send · Shift+Enter for newline</span>
        {currentProjectId && !currentChatId && !noDocsWarning && (
          <span style={{ color: "hsl(var(--text-faint))" }}>A new chat will be created on send</span>
        )}
      </div>
    </div>
  );
}
