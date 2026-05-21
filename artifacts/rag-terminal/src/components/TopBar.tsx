import { useEffect } from "react";
import { useAppStore } from "../store/appStore";
import { fetchHealth, fetchModels } from "../lib/api";
import type { ChatMode } from "../lib/types";
import { Terminal, Cpu, FileText, BookOpen, Wifi, WifiOff, ChevronRight } from "lucide-react";

const MODES: { key: ChatMode; label: string }[] = [
  { key: "rag", label: "RAG" },
  { key: "wiki", label: "WIKI" },
  { key: "agent", label: "AGENT" },
  { key: "chat", label: "CHAT" },
];

export function TopBar() {
  const {
    mode, setMode,
    status, setStatus,
    models, setModels, setOllamaRunning, ollamaRunning,
    modelId, setModelId,
    isStreaming,
    messages,
  } = useAppStore();

  // Poll health every 15s
  useEffect(() => {
    const poll = async () => {
      try {
        const h = await fetchHealth();
        setStatus(h);
      } catch { /* backend not up yet */ }
    };
    poll();
    const id = setInterval(poll, 15000);
    return () => clearInterval(id);
  }, [setStatus]);

  // Load models once
  useEffect(() => {
    fetchModels()
      .then((r) => { setModels(r.models); setOllamaRunning(r.ollama_running); })
      .catch(() => {});
  }, [setModels, setOllamaRunning]);

  const currentModel = models.find((m) => m.id === modelId);
  const docs = status?.docs?.total_chunks ?? 0;
  const wiki = status?.wiki?.page_count ?? 0;

  return (
    <header className="topbar-glow h-10 flex items-center gap-0 px-3 border-b border-border bg-card/60 backdrop-blur-sm flex-shrink-0 select-none z-10">
      {/* Logo */}
      <div className="flex items-center gap-2 pr-4 border-r border-border mr-2">
        <Terminal className="w-3.5 h-3.5 text-primary" strokeWidth={2.5} />
        <span className="text-xs font-bold text-foreground tracking-widest uppercase">
          RAG<span className="text-primary">Terminal</span>
        </span>
      </div>

      {/* Mode pills */}
      <div className="flex items-center gap-0.5 pr-4 border-r border-border mr-2">
        {MODES.map((m) => (
          <button
            key={m.key}
            onClick={() => setMode(m.key)}
            className={`mode-pill ${mode === m.key ? "mode-pill-active" : "mode-pill-inactive"}`}
          >
            {m.label}
          </button>
        ))}
      </div>

      {/* Model selector */}
      <div className="flex items-center gap-1.5 pr-4 border-r border-border mr-2 min-w-0">
        <Cpu className="w-3 h-3 text-muted-foreground flex-shrink-0" />
        <ModelSelector models={models} modelId={modelId} setModelId={setModelId} currentModel={currentModel} />
      </div>

      {/* Spacer */}
      <div className="flex-1" />

      {/* Stats */}
      <div className="flex items-center gap-3 text-[10px] text-muted-foreground">
        {docs > 0 && (
          <span className="flex items-center gap-1">
            <FileText className="w-3 h-3" />
            {docs.toLocaleString()} chunks
          </span>
        )}
        {wiki > 0 && (
          <span className="flex items-center gap-1">
            <BookOpen className="w-3 h-3" />
            {wiki} pages
          </span>
        )}
        {messages.length > 0 && (
          <span className="text-muted-foreground">{messages.length} msgs</span>
        )}
      </div>

      {/* Ollama status */}
      <div className="flex items-center gap-1.5 pl-3 border-l border-border ml-2">
        <span
          className={`inline-block w-1.5 h-1.5 rounded-full flex-shrink-0 ${
            ollamaRunning ? "dot-green" : "dot-red"
          }`}
        />
        <span className="text-[10px] font-medium text-muted-foreground">
          {ollamaRunning ? "OLLAMA" : "OFFLINE"}
        </span>
      </div>

      {/* Streaming indicator */}
      {isStreaming && (
        <div className="flex items-center gap-1 pl-3 border-l border-border ml-2">
          <span className="inline-block w-1.5 h-1.5 rounded-full dot-amber cursor-blink" />
          <span className="text-[10px] text-amber-400 font-medium">STREAMING</span>
        </div>
      )}
    </header>
  );
}

function ModelSelector({ models, modelId, setModelId, currentModel }: {
  models: import("../lib/types").Model[];
  modelId: string;
  setModelId: (id: string) => void;
  currentModel?: import("../lib/types").Model;
}) {
  if (!models.length) {
    return <span className="text-xs text-muted-foreground">{modelId}</span>;
  }

  const available = models.filter((m) => m.status === "available");
  const display = currentModel?.label ?? modelId;

  return (
    <div className="relative group">
      <button className="flex items-center gap-1 text-xs text-foreground hover:text-primary transition-colors">
        <span className={`provider-badge provider-${currentModel?.provider ?? "ollama"}`}>
          {currentModel?.provider ?? "?"}
        </span>
        <span className="max-w-[120px] truncate">{display}</span>
        <ChevronRight className="w-3 h-3 text-muted-foreground rotate-90" />
      </button>

      {/* Dropdown */}
      <div className="absolute top-full left-0 mt-1 bg-card border border-border rounded shadow-lg
                      invisible group-hover:visible opacity-0 group-hover:opacity-100
                      transition-all duration-150 z-50 min-w-[200px] max-h-72 overflow-y-auto">
        <div className="px-2 pt-2 pb-1">
          <p className="text-[9px] font-bold text-muted-foreground uppercase tracking-widest mb-1">Local (Ollama)</p>
          {models.filter((m) => m.provider === "ollama").map((m) => (
            <ModelOption key={m.id} model={m} selected={m.id === modelId} onSelect={setModelId} />
          ))}
        </div>
        <div className="border-t border-border px-2 py-1">
          <p className="text-[9px] font-bold text-muted-foreground uppercase tracking-widest mb-1 mt-1">Cloud</p>
          {models.filter((m) => m.provider !== "ollama").map((m) => (
            <ModelOption key={m.id} model={m} selected={m.id === modelId} onSelect={setModelId} />
          ))}
        </div>
      </div>
    </div>
  );
}

function ModelOption({ model, selected, onSelect }: {
  model: import("../lib/types").Model;
  selected: boolean;
  onSelect: (id: string) => void;
}) {
  const statusColor =
    model.status === "available" ? "dot-green"
    : model.status === "pending" ? "dot-amber"
    : "dot-red";

  return (
    <button
      onClick={() => onSelect(model.id)}
      className={`w-full flex items-center gap-2 px-2 py-1 rounded text-xs text-left transition-colors duration-100
                  ${selected ? "bg-primary/10 text-primary" : "text-foreground hover:bg-muted"}`}
    >
      <span className={`inline-block w-1.5 h-1.5 rounded-full flex-shrink-0 ${statusColor}`} />
      <span className="flex-1 truncate">{model.label}</span>
      {model.tags.slice(1, 2).map((t) => (
        <span key={t} className="text-[9px] text-muted-foreground">{t}</span>
      ))}
    </button>
  );
}
