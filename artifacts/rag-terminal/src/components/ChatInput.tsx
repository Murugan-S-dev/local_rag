import { useRef, useState, useCallback } from "react";
import { useAppStore } from "../store/appStore";
import { streamChat, updateChat } from "../lib/api";
import type { ChatMessage } from "../lib/types";
import { Send, Square } from "lucide-react";

const MODES = [
  { id: "rag", label: "RAG", tip: "Search your documents" },
  { id: "wiki", label: "Wiki", tip: "Query the compiled wiki" },
  { id: "agent", label: "Agent", tip: "Autonomous reasoning" },
  { id: "chat", label: "Chat", tip: "Direct conversation" },
] as const;

export function ChatInput() {
  const {
    currentMode, setCurrentMode,
    currentModelId,
    currentProjectId,
    currentChatId,
    memoryEnabled,
    messages,
    addMessage,
    updateLastMessage,
    setStreaming,
    isStreaming,
    addTokens,
  } = useAppStore();

  const [text, setText] = useState("");
  const abortRef = useRef<(() => void) | null>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);

  const submit = useCallback(async () => {
    const q = text.trim();
    if (!q || isStreaming) return;
    if (!currentProjectId) {
      alert("Select or create a project first.");
      return;
    }

    setText("");
    setStreaming(true);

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

    try {
      const gen = streamChat(
        q,
        currentProjectId,
        currentChatId,
        currentModelId,
        currentMode,
        memoryEnabled,
        (srcs) => { sources = srcs; },
      );

      for await (const token of gen) {
        if (aborted) break;
        fullContent += token;
        addTokens(token.length);
        updateLastMessage({ content: fullContent, isStreaming: true });
      }
    } catch (err) {
      fullContent = fullContent || "⚠ Something went wrong. Check your model / API key.";
      updateLastMessage({ content: fullContent, error: true, isStreaming: false });
    } finally {
      updateLastMessage({ content: fullContent, isStreaming: false, sources });
      setStreaming(false);
      abortRef.current = null;

      // Persist to backend
      if (currentProjectId && currentChatId) {
        const allMsgs = [...useAppStore.getState().messages];
        const title = allMsgs.find((m) => m.role === "user")?.content.slice(0, 50) ?? "Chat";
        updateChat(currentProjectId, currentChatId, allMsgs, title, currentMode).catch(() => {});
      }
    }
  }, [text, isStreaming, currentMode, currentModelId, currentProjectId, currentChatId, memoryEnabled, addMessage, updateLastMessage, setStreaming, addTokens]);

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
    rag: "Ask about your documents…",
    wiki: "Search the knowledge wiki…",
    agent: "Give me a task to reason through…",
    chat: "Chat with the model…",
  };

  return (
    <div style={{ padding: "10px 16px 14px", background: "hsl(var(--bg))" }}>
      {/* Mode selector */}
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

      {/* Input box */}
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
              disabled={!text.trim() || !currentProjectId}
              style={{ padding: "6px 10px", borderRadius: 9, display: "flex", alignItems: "center", gap: 4 }}
              title="Send (Enter)"
            >
              <Send size={13} />
            </button>
          )}
        </div>
      </div>

      <div style={{ marginTop: 5, fontSize: ".66rem", color: "hsl(var(--text-faint))", display: "flex", justifyContent: "space-between" }}>
        <span>Enter to send · Shift+Enter for newline</span>
        {currentProjectId && !currentChatId && (
          <span style={{ color: "#f59e0b" }}>⚠ No chat selected — start a new chat</span>
        )}
      </div>
    </div>
  );
}
