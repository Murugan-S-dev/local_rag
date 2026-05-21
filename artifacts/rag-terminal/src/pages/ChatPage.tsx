import { useEffect, useRef } from "react";
import { useAppStore } from "../store/appStore";
import { ChatMessageBlock } from "../components/ChatMessage";
import { ChatInput } from "../components/ChatInput";
import { Terminal } from "lucide-react";

const WELCOME = `Welcome to RAG Terminal — a local-first AI knowledge assistant.

  Available modes:
  ─────────────────────────────────────────────────────
  RAG    → Search and answer from your uploaded documents
  WIKI   → Query your compiled LLM knowledge wiki
  AGENT  → Autonomous reasoning with tools (calc, web, RAG…)
  CHAT   → Direct conversation with the selected model
  ─────────────────────────────────────────────────────

  Quick start:
  1. Upload documents on the Documents page
  2. Select RAG mode and ask a question
  3. For local models, ensure Ollama is running: ollama serve

  Type your first message below to begin.`;

export function ChatPage() {
  const { messages, modelId, mode } = useAppStore();
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <div className="flex flex-col flex-1 min-h-0 overflow-hidden">
      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 py-2">
        {messages.length === 0 ? (
          <WelcomeScreen welcome={WELCOME} />
        ) : (
          <div className="max-w-3xl mx-auto">
            {messages.map((msg, i) => (
              <ChatMessageBlock key={msg.id} message={msg} index={i} />
            ))}
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div className="max-w-3xl mx-auto w-full px-4">
        <ChatInput />
      </div>
    </div>
  );
}

function WelcomeScreen({ welcome }: { welcome: string }) {
  return (
    <div className="max-w-3xl mx-auto pt-8 pb-4">
      <div className="flex items-center gap-3 mb-6">
        <Terminal className="w-5 h-5 text-primary" />
        <span className="text-primary font-bold tracking-widest text-sm uppercase">
          RAG Terminal
        </span>
        <span className="text-[10px] text-muted-foreground bg-muted px-2 py-0.5 rounded font-mono">
          v2.0
        </span>
      </div>
      <pre className="text-xs text-muted-foreground/80 font-mono leading-relaxed whitespace-pre-wrap border border-border/50 rounded p-4 bg-muted/20">
        {welcome}
      </pre>
      <div className="mt-4 grid grid-cols-2 gap-2">
        {[
          { cmd: "What documents have I uploaded?", label: "List documents" },
          { cmd: "Summarize the main topics in my knowledge base", label: "Summarize KB" },
          { cmd: "Search for information about machine learning", label: "Search docs" },
          { cmd: "What can you help me with?", label: "Capabilities" },
        ].map((s) => (
          <SuggestionChip key={s.label} cmd={s.cmd} label={s.label} />
        ))}
      </div>
    </div>
  );
}

function SuggestionChip({ cmd, label }: { cmd: string; label: string }) {
  const { addMessage, updateLastMessage, setStreaming, mode, modelId, sessionId, memoryEnabled, addAnalyticsRecord } = useAppStore();

  const handleClick = async () => {
    const { streamChat } = await import("../lib/api");
    const id = Math.random().toString(36).slice(2);
    addMessage({ id, role: "user", content: cmd, timestamp: new Date().toISOString(), mode });
    const aid = Math.random().toString(36).slice(2);
    addMessage({ id: aid, role: "assistant", content: "", timestamp: new Date().toISOString(), mode, isStreaming: true, sources: [] });
    setStreaming(true);
    let full = "";
    const t0 = performance.now();
    try {
      for await (const tok of streamChat(cmd, modelId, mode, sessionId, memoryEnabled, (src) => updateLastMessage({ sources: src }))) {
        full += tok;
        updateLastMessage({ content: full });
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      updateLastMessage({ content: `**Error:** ${msg}`, error: true });
    } finally {
      updateLastMessage({ isStreaming: false });
      setStreaming(false);
      addAnalyticsRecord({ timestamp: new Date().toISOString(), query: cmd, model_id: modelId, mode, latency_ms: Math.round(performance.now() - t0), tokens: Math.round(full.length / 4) });
    }
  };

  return (
    <button
      onClick={handleClick}
      className="text-left text-xs text-muted-foreground hover:text-foreground border border-border hover:border-primary/30
                 rounded p-2.5 transition-colors duration-150 bg-muted/10 hover:bg-muted/40"
    >
      <span className="text-primary mr-1">→</span> {label}
    </button>
  );
}
