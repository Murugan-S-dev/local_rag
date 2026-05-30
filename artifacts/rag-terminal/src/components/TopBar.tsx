import { useEffect, useRef, useState } from "react";
import { useAppStore } from "../store/appStore";
import { fetchHealth, fetchModels } from "../lib/api";
import { Bot, ChevronDown, Zap } from "lucide-react";

export function TopBar() {
  const {
    status, setStatus,
    models, setModels, setOllamaRunning,
    currentModelId, setCurrentModelId,
    sessionTokens,
    projects, currentProjectId,
    chats, currentChatId,
  } = useAppStore();

  const [modelOpen, setModelOpen] = useState(false);
  const dropRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const poll = async () => {
      try {
        const h = await fetchHealth();
        setStatus(h);
      } catch { /* offline */ }
      try {
        const { models: ms, ollama_running } = await fetchModels();
        setModels(ms);
        setOllamaRunning(ollama_running);
      } catch { /* ignore */ }
    };
    void poll();
    const id = setInterval(poll, 30_000);
    return () => clearInterval(id);
  }, [setStatus, setModels, setOllamaRunning]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (dropRef.current && !dropRef.current.contains(e.target as Node)) {
        setModelOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const availableModels = models.filter((m) => m.status === "available");
  const currentModel = models.find((m) => m.id === currentModelId);

  const ollama = status?.ollama;
  const ollamaOnline = ollama?.running ?? false;

  const currentProject = projects.find((p) => p.id === currentProjectId);
  const currentChat = chats.find((c) => c.id === currentChatId);

  const providerColor = (provider: string) => {
    if (provider === "openai")    return "#10a37f";
    if (provider === "anthropic") return "#d97706";
    if (provider === "google")    return "#4285f4";
    if (provider === "xai")       return "#9b59b6";
    if (provider === "deepseek")  return "#2563eb";
    if (provider === "moonshot")  return "#0ea5e9";
    if (provider === "qwen")      return "#f59e0b";
    if (provider === "openrouter")return "#e11d48";
    if (provider === "huggingface")return "#ffcc00";
    return "#22c55e";
  };

  const modelDotColor = (model: typeof currentModel) => {
    if (!model) return "hsl(var(--text-faint))";
    if (model.status === "available") return providerColor(model.provider);
    if (model.status === "offline" || model.status === "no_key") return "#ef4444";
    return "#f59e0b";
  };

  return (
    <div className="topbar">
      {/* Left – Breadcrumb */}
      <div style={{ display: "flex", alignItems: "center", gap: 6, flex: 1, minWidth: 0 }}>
        <Bot size={16} style={{ color: "hsl(var(--primary))", flexShrink: 0 }} />
        <span style={{ fontSize: ".82rem", color: "hsl(var(--text-faint))", fontWeight: 600 }}>
          RAG
        </span>
        {currentProject && (
          <>
            <span style={{ color: "hsl(var(--border))", fontSize: ".75rem" }}>/</span>
            <span style={{ fontSize: ".82rem", color: "hsl(var(--text-muted))", maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {currentProject.name}
            </span>
          </>
        )}
        {currentChat && (
          <>
            <span style={{ color: "hsl(var(--border))", fontSize: ".75rem" }}>/</span>
            <span style={{ fontSize: ".82rem", color: "hsl(var(--text))", maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {currentChat.title}
            </span>
          </>
        )}
      </div>

      {/* Center – LLM switcher */}
      <div ref={dropRef} style={{ position: "relative" }}>
        <button
          onClick={() => setModelOpen((o) => !o)}
          style={{
            display: "flex", alignItems: "center", gap: 6,
            padding: "4px 10px",
            background: "hsl(var(--bg-elevated))",
            border: "1px solid hsl(var(--border))",
            borderRadius: 8,
            cursor: "pointer",
            color: "hsl(var(--text))",
            fontSize: ".8rem",
            fontWeight: 500,
            transition: "border-color .15s",
          }}
          onMouseEnter={(e) => (e.currentTarget.style.borderColor = "hsl(var(--ring))")}
          onMouseLeave={(e) => (e.currentTarget.style.borderColor = "hsl(var(--border))")}
        >
          {currentModel ? (
            <>
              <span
                style={{
                  width: 7, height: 7, borderRadius: "50%", flexShrink: 0,
                  background: modelDotColor(currentModel),
                  boxShadow: `0 0 5px ${modelDotColor(currentModel)}88`,
                }}
              />
              <span style={{ maxWidth: 140, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {currentModel.label}
              </span>
            </>
          ) : (
            <span style={{ color: "hsl(var(--text-muted))" }}>Select model</span>
          )}
          <ChevronDown size={12} style={{ color: "hsl(var(--text-faint))", flexShrink: 0 }} />
        </button>

        {modelOpen && (
          <div style={{
            position: "absolute", top: "calc(100% + 6px)", right: 0,
            background: "hsl(var(--bg-surface))",
            border: "1px solid hsl(var(--border))",
            borderRadius: 10, padding: 6, minWidth: 220,
            boxShadow: "var(--shadow)",
            zIndex: 200,
            maxHeight: 280, overflowY: "auto",
          }}>
            {availableModels.length === 0 && (
              <div style={{ padding: "8px 10px", fontSize: ".78rem", color: "hsl(var(--text-muted))" }}>
                No models available. Add API keys in Settings.
              </div>
            )}
            {Array.from(new Set(availableModels.map((m) => m.provider))).map((provider) => {
              const group = availableModels.filter((m) => m.provider === provider);
              if (!group.length) return null;
              return (
                <div key={provider}>
                  <div style={{ padding: "4px 8px 2px", fontSize: ".66rem", fontWeight: 700, letterSpacing: ".06em", textTransform: "uppercase", color: "hsl(var(--text-faint))" }}>
                    {provider}
                  </div>
                  {group.map((m) => (
                    <button
                      key={m.id}
                      onClick={() => { setCurrentModelId(m.id); setModelOpen(false); }}
                      style={{
                        display: "flex", alignItems: "center", gap: 8,
                        width: "100%", padding: "6px 8px", textAlign: "left",
                        background: m.id === currentModelId ? "hsl(var(--bg-hover))" : "transparent",
                        border: "none", borderRadius: 7, cursor: "pointer",
                        color: m.id === currentModelId ? "hsl(var(--primary))" : "hsl(var(--text))",
                        fontSize: ".82rem",
                        transition: "background .1s",
                      }}
                      onMouseEnter={(e) => { if (m.id !== currentModelId) e.currentTarget.style.background = "hsl(var(--bg-elevated))"; }}
                      onMouseLeave={(e) => { if (m.id !== currentModelId) e.currentTarget.style.background = "transparent"; }}
                    >
                      <span style={{ width: 7, height: 7, borderRadius: "50%", flexShrink: 0, background: providerColor(provider) }} />
                      {m.label}
                    </button>
                  ))}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Right – Status indicators */}
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        {sessionTokens > 0 && (
          <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: ".73rem", color: "hsl(var(--text-faint))" }}>
            <Zap size={11} />
            <span>{sessionTokens.toLocaleString()} tok</span>
          </div>
        )}
        <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <span className={`status-dot ${ollamaOnline ? "online" : "offline"}`} />
          <span style={{ fontSize: ".72rem", color: "hsl(var(--text-faint))" }}>
            {ollamaOnline ? `Ollama ${ollama?.model_count ?? 0}` : "Ollama offline"}
          </span>
        </div>
      </div>
    </div>
  );
}
