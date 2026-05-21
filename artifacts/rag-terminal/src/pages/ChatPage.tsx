import { useEffect, useRef } from "react";
import { useAppStore } from "../store/appStore";
import { ChatMessageBlock } from "../components/ChatMessage";
import { ChatInput } from "../components/ChatInput";
import { fetchChat, fetchChats, createChat } from "../lib/api";
import { Download, MessageSquarePlus, Bot } from "lucide-react";

export function ChatPage() {
  const {
    messages, setMessages, clearMessages,
    currentProjectId, currentChatId, setCurrentChatId,
    chats, setChats,
    currentMode,
    isStreaming,
    projects,
  } = useAppStore();

  const bottomRef = useRef<HTMLDivElement>(null);
  const loadedChatId = useRef<string | null>(null);

  // Load messages when chat changes
  useEffect(() => {
    if (!currentProjectId || !currentChatId) return;
    if (loadedChatId.current === currentChatId) return;
    loadedChatId.current = currentChatId;
    fetchChat(currentProjectId, currentChatId)
      .then((data) => {
        setMessages(data.messages ?? []);
      })
      .catch(() => {});
  }, [currentChatId, currentProjectId]);

  // Reset loaded ref when chat changes
  useEffect(() => {
    loadedChatId.current = null;
  }, [currentChatId]);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, isStreaming]);

  const handleNewChat = async () => {
    if (!currentProjectId) return;
    const chat = await createChat(currentProjectId).catch(() => null);
    if (!chat) return;
    const { chats: cs } = await fetchChats(currentProjectId).catch(() => ({ chats: [] }));
    setChats(cs);
    setCurrentChatId(chat.id);
    clearMessages();
  };

  const handleDownload = () => {
    if (!messages.length) return;
    const project = projects.find((p) => p.id === currentProjectId);
    const chat = chats.find((c) => c.id === currentChatId);
    const title = chat?.title ?? "conversation";

    const md = [
      `# ${title}`,
      `**Project:** ${project?.name ?? "—"}`,
      `**Date:** ${new Date().toLocaleDateString()}`,
      "",
      ...messages
        .filter((m) => m.role !== "system")
        .map((m) => {
          const label = m.role === "user" ? "**You**" : "**Assistant**";
          const time = m.timestamp ? ` *(${new Date(m.timestamp).toLocaleTimeString()})* ` : "";
          const sources =
            m.sources?.length
              ? `\n\n> Sources: ${m.sources.map((s) => s.name ?? s.title ?? "?").join(", ")}`
              : "";
          return `${label}${time}\n\n${m.content}${sources}`;
        })
        .join("\n\n---\n\n"),
    ].join("\n");

    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${title.replace(/[^a-z0-9]/gi, "_").toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const visibleMessages = messages.filter((m) => m.role !== "system");
  const project = projects.find((p) => p.id === currentProjectId);

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
      {/* Chat toolbar */}
      <div style={{
        height: 40, display: "flex", alignItems: "center", justifyContent: "space-between",
        padding: "0 16px",
        borderBottom: "1px solid hsl(var(--border-subtle))",
        background: "hsl(var(--bg-surface))",
        flexShrink: 0,
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span style={{ fontSize: ".8rem", color: "hsl(var(--text-muted))" }}>
            {project ? project.name : "No project selected"}
          </span>
          {visibleMessages.length > 0 && (
            <span style={{ fontSize: ".72rem", color: "hsl(var(--text-faint))", background: "hsl(var(--bg-elevated))", borderRadius: 999, padding: "1px 6px" }}>
              {visibleMessages.length} messages
            </span>
          )}
        </div>
        <div style={{ display: "flex", gap: 4 }}>
          {visibleMessages.length > 0 && (
            <button className="btn-icon" onClick={handleDownload} title="Download conversation as Markdown">
              <Download size={14} />
            </button>
          )}
          <button className="btn-icon" onClick={() => void handleNewChat()} title="New chat">
            <MessageSquarePlus size={14} />
          </button>
        </div>
      </div>

      {/* Messages area */}
      <div style={{ flex: 1, overflowY: "auto", padding: "20px 0" }}>
        {visibleMessages.length === 0 ? (
          <EmptyState
            projectName={project?.name}
            onNewChat={() => void handleNewChat()}
            currentProjectId={currentProjectId}
            currentChatId={currentChatId}
            currentMode={currentMode}
          />
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 16, padding: "0 20px", maxWidth: 820, margin: "0 auto" }}>
            {visibleMessages.map((msg) => (
              <ChatMessageBlock key={msg.id} msg={msg} />
            ))}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <ChatInput />
    </div>
  );
}

function EmptyState({ projectName, onNewChat, currentProjectId, currentChatId, currentMode }: {
  projectName?: string;
  onNewChat: () => void;
  currentProjectId: string | null;
  currentChatId: string | null;
  currentMode: string;
}) {
  if (!currentProjectId) {
    return (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: 40, gap: 12 }}>
        <Bot size={40} style={{ color: "hsl(var(--text-faint))" }} />
        <p style={{ color: "hsl(var(--text-muted))", fontSize: ".9rem", textAlign: "center" }}>
          Select a project from the sidebar to get started.
        </p>
      </div>
    );
  }

  if (!currentChatId) {
    return (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: 40, gap: 12 }}>
        <Bot size={40} style={{ color: "hsl(var(--primary))", opacity: .7 }} />
        <div style={{ textAlign: "center" }}>
          <p style={{ color: "hsl(var(--text))", fontSize: "1rem", fontWeight: 600 }}>
            {projectName ?? "Project"}
          </p>
          <p style={{ color: "hsl(var(--text-muted))", fontSize: ".85rem", marginTop: 4 }}>
            Start a new chat to begin.
          </p>
        </div>
        <button className="btn-primary" onClick={onNewChat} style={{ marginTop: 4, display: "flex", alignItems: "center", gap: 6 }}>
          <MessageSquarePlus size={14} />
          New Chat
        </button>
      </div>
    );
  }

  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: 40, gap: 12 }}>
      <Bot size={36} style={{ color: "hsl(var(--primary))", opacity: .7 }} />
      <div style={{ textAlign: "center" }}>
        <p style={{ color: "hsl(var(--text))", fontSize: ".95rem", fontWeight: 600 }}>
          {projectName}
        </p>
        <p style={{ color: "hsl(var(--text-muted))", fontSize: ".82rem", marginTop: 4 }}>
          Mode: <span style={{ color: "hsl(var(--primary))", fontWeight: 600 }}>{currentMode.toUpperCase()}</span>
          {" "}· Type a message below to begin.
        </p>
      </div>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "center", marginTop: 8 }}>
        {["Summarize my documents", "What topics are covered?", "List all documents", "Key concepts"].map((s) => (
          <span
            key={s}
            className="btn-ghost"
            style={{ cursor: "pointer", fontSize: ".78rem" }}
            onClick={() => {
              const ta = document.querySelector<HTMLTextAreaElement>(".chat-input-wrap textarea");
              if (ta) {
                ta.value = s;
                ta.dispatchEvent(new Event("input", { bubbles: true }));
                ta.focus();
              }
            }}
          >
            {s}
          </span>
        ))}
      </div>
    </div>
  );
}
