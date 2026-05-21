import { useRef, useState, useCallback } from "react";
import { useAppStore } from "../store/appStore";
import { streamChat } from "../lib/api";
import type { ChatMessage, ChatMode } from "../lib/types";
import { Send, Square } from "lucide-react";

let abortController: AbortController | null = null;

function genId() {
  return Math.random().toString(36).slice(2, 10);
}

export function ChatInput() {
  const {
    mode, modelId, sessionId, memoryEnabled,
    addMessage, updateLastMessage, setStreaming, isStreaming,
    messages,
    addAnalyticsRecord,
  } = useAppStore();
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleStop = () => {
    abortController?.abort();
    setStreaming(false);
    updateLastMessage({ isStreaming: false });
  };

  const handleSubmit = useCallback(async () => {
    const query = value.trim();
    if (!query || isStreaming) return;
    setValue("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";

    const userMsg: ChatMessage = {
      id: genId(),
      role: "user",
      content: query,
      timestamp: new Date().toISOString(),
      mode,
    };
    addMessage(userMsg);

    const assistantId = genId();
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      timestamp: new Date().toISOString(),
      mode,
      isStreaming: true,
      sources: [],
    };
    addMessage(assistantMsg);
    setStreaming(true);

    const t0 = performance.now();
    let full = "";

    try {
      abortController = new AbortController();
      for await (const token of streamChat(
        query, modelId, mode, sessionId, memoryEnabled,
        (sources) => updateLastMessage({ sources }),
      )) {
        full += token;
        updateLastMessage({ content: full });
      }
      updateLastMessage({ isStreaming: false });
    } catch (e: unknown) {
      const errMsg = e instanceof Error ? e.message : String(e);
      const isAbort = errMsg.toLowerCase().includes("abort") || errMsg.toLowerCase().includes("cancel");
      updateLastMessage({
        content: full || (isAbort ? "_(Response cancelled)_" : `**Error:** ${errMsg}\n\n**Common fixes:**\n- Ensure Ollama is running: \`ollama serve\`\n- Add cloud API keys in Settings`),
        isStreaming: false,
        error: !isAbort && !full,
      });
    } finally {
      setStreaming(false);
      const latency = performance.now() - t0;
      const tokens = Math.round(full.length / 4);
      addAnalyticsRecord({
        timestamp: new Date().toISOString(),
        query: query.slice(0, 120),
        model_id: modelId,
        mode,
        latency_ms: Math.round(latency),
        tokens,
      });
    }
  }, [value, isStreaming, mode, modelId, sessionId, memoryEnabled, addMessage, updateLastMessage, setStreaming, addAnalyticsRecord]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setValue(e.target.value);
    const ta = e.target;
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight, 120) + "px";
  };

  const modeColors: Record<ChatMode, string> = {
    rag: "text-emerald-400",
    wiki: "text-blue-400",
    agent: "text-purple-400",
    chat: "text-amber-400",
  };

  return (
    <div className="border-t border-border bg-card/40 backdrop-blur-sm p-3 flex-shrink-0">
      <div className="flex items-end gap-2 bg-muted/40 rounded border border-border/60 px-3 py-2
                      focus-within:border-primary/40 transition-colors duration-150">
        {/* Prompt prefix */}
        <span className={`text-sm font-bold flex-shrink-0 pb-0.5 ${modeColors[mode]}`}>
          {mode === "rag" ? "⟫" : mode === "wiki" ? "📚" : mode === "agent" ? "⚡" : "~"}
        </span>

        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={value}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          rows={1}
          placeholder={
            mode === "rag" ? "Search your documents…"
            : mode === "wiki" ? "Search the wiki…"
            : mode === "agent" ? "Give the agent a task…"
            : "Chat with the model…"
          }
          disabled={isStreaming}
          className="terminal-input flex-1"
          style={{ height: "auto", minHeight: "1.5rem" }}
        />

        {/* Send / Stop button */}
        {isStreaming ? (
          <button
            onClick={handleStop}
            className="flex-shrink-0 flex items-center justify-center w-7 h-7 rounded bg-destructive/20
                       text-destructive hover:bg-destructive/30 transition-colors"
            title="Stop generation"
          >
            <Square className="w-3 h-3" fill="currentColor" />
          </button>
        ) : (
          <button
            onClick={handleSubmit}
            disabled={!value.trim()}
            className="flex-shrink-0 flex items-center justify-center w-7 h-7 rounded
                       bg-primary/15 text-primary hover:bg-primary/25 disabled:opacity-30
                       transition-colors border border-primary/20"
            title="Send (Enter)"
          >
            <Send className="w-3 h-3" />
          </button>
        )}
      </div>

      {/* Hints */}
      <div className="flex items-center gap-3 mt-1.5 px-1">
        <span className="text-[9px] text-muted-foreground/50">
          ↵ send · ⇧↵ newline · esc stop
        </span>
        <span className="flex-1" />
        <span className="text-[9px] text-muted-foreground/40 font-mono">{modelId}</span>
      </div>
    </div>
  );
}
