import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { fetchSettings, updateSetting, fetchOllamaStatus } from "../lib/api";
import { CheckCircle, XCircle, RefreshCw, Save, Loader2 } from "lucide-react";

export function SettingsPage() {
  return (
    <div className="flex-1 overflow-y-auto p-4">
      <div className="max-w-2xl mx-auto space-y-6">
        <div>
          <h1 className="text-sm font-bold text-foreground tracking-widest uppercase">Settings</h1>
          <p className="text-xs text-muted-foreground mt-0.5">Configure models, API keys, and system preferences</p>
        </div>

        <ApiKeysSection />
        <OllamaSection />
        <SystemInfoSection />
      </div>
    </div>
  );
}

function ApiKeysSection() {
  const { data, refetch } = useQuery({ queryKey: ["settings"], queryFn: fetchSettings });
  const mut = useMutation({ mutationFn: ({ key, value }: { key: string; value: string }) => updateSetting(key, value) });
  const [values, setValues] = useState<Record<string, string>>({});

  const keys = data?.api_keys ?? {};

  const handleSave = async (envVar: string) => {
    if (values[envVar] !== undefined) {
      await mut.mutateAsync({ key: envVar, value: values[envVar] });
      refetch();
    }
  };

  const providers = [
    { id: "openai", name: "OpenAI", placeholder: "sk-..." },
    { id: "anthropic", name: "Anthropic", placeholder: "sk-ant-..." },
    { id: "google", name: "Google AI", placeholder: "AIza..." },
    { id: "groq", name: "Groq", placeholder: "gsk_..." },
  ];

  return (
    <section>
      <SectionHeader title="Cloud API Keys" subtitle="Required for cloud model providers" />
      <div className="space-y-2">
        {providers.map((p) => {
          const info = keys[p.id];
          const envVar = info?.env_var ?? `${p.id.toUpperCase()}_API_KEY`;
          const isSet = info?.set ?? false;
          return (
            <div key={p.id} className="flex items-center gap-2 border border-border rounded px-3 py-2 bg-card/50">
              <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${isSet ? "dot-green" : "dot-red"}`} />
              <span className="text-xs text-muted-foreground w-20 flex-shrink-0">{p.name}</span>
              <input
                type="password"
                value={values[envVar] ?? (isSet ? "••••••••••••" : "")}
                onChange={(e) => setValues((v) => ({ ...v, [envVar]: e.target.value }))}
                onFocus={(e) => { if (isSet && !values[envVar]) setValues((v) => ({ ...v, [envVar]: "" })); }}
                placeholder={isSet ? "••••••••••••" : p.placeholder}
                className="flex-1 bg-muted border border-border rounded px-2 py-1 text-xs text-foreground
                           outline-none focus:border-primary/50 placeholder:text-muted-foreground font-mono"
              />
              <button
                onClick={() => handleSave(envVar)}
                disabled={mut.isPending || !values[envVar]}
                className="text-xs text-muted-foreground hover:text-primary transition-colors disabled:opacity-30 flex items-center gap-1"
              >
                {mut.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : <Save className="w-3 h-3" />}
              </button>
            </div>
          );
        })}

        {/* Tavily */}
        <div className="flex items-center gap-2 border border-border rounded px-3 py-2 bg-card/50">
          <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${data?.tavily_set ? "dot-green" : "dot-red"}`} />
          <span className="text-xs text-muted-foreground w-20 flex-shrink-0">Tavily</span>
          <input
            type="password"
            value={values["TAVILY_API_KEY"] ?? (data?.tavily_set ? "••••••••••••" : "")}
            onChange={(e) => setValues((v) => ({ ...v, TAVILY_API_KEY: e.target.value }))}
            onFocus={() => { if (data?.tavily_set && !values["TAVILY_API_KEY"]) setValues((v) => ({ ...v, TAVILY_API_KEY: "" })); }}
            placeholder="tvly-... (for web search in agent mode)"
            className="flex-1 bg-muted border border-border rounded px-2 py-1 text-xs text-foreground
                       outline-none focus:border-primary/50 placeholder:text-muted-foreground font-mono"
          />
          <button
            onClick={() => handleSave("TAVILY_API_KEY")}
            disabled={mut.isPending || !values["TAVILY_API_KEY"]}
            className="text-xs text-muted-foreground hover:text-primary transition-colors disabled:opacity-30"
          >
            <Save className="w-3 h-3" />
          </button>
        </div>
      </div>
    </section>
  );
}

function OllamaSection() {
  const { data, refetch, isFetching } = useQuery({
    queryKey: ["ollama-status"],
    queryFn: fetchOllamaStatus,
    refetchInterval: 30000,
  });

  const running = data?.running ?? false;
  const models = data?.available_models ?? [];

  return (
    <section>
      <SectionHeader
        title="Ollama"
        subtitle="Local LLM server"
        action={
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            className="flex items-center gap-1 text-[10px] text-muted-foreground hover:text-primary transition-colors"
          >
            <RefreshCw className={`w-3 h-3 ${isFetching ? "animate-spin" : ""}`} />
            Refresh
          </button>
        }
      />
      <div className="border border-border rounded bg-card/50 p-3">
        <div className="flex items-center gap-2 mb-3">
          <span className={`w-2 h-2 rounded-full ${running ? "dot-green" : "dot-red"}`} />
          <span className="text-xs font-medium text-foreground">
            {running ? "Ollama is running" : "Ollama is not running"}
          </span>
        </div>

        {!running && (
          <div className="bg-muted rounded p-2 font-mono text-[11px] text-muted-foreground">
            <p># Start Ollama:</p>
            <p className="text-primary">ollama serve</p>
            <p className="mt-1"># Pull a model:</p>
            <p className="text-primary">ollama pull phi4</p>
            <p className="text-muted-foreground/60"># or: llama3.2, gemma2, qwen3, mistral</p>
          </div>
        )}

        {running && models.length > 0 && (
          <div className="space-y-1">
            {models.map((m) => (
              <div key={m.name} className="flex items-center gap-2 text-xs text-foreground">
                <span className="w-1.5 h-1.5 rounded-full dot-green flex-shrink-0" />
                <span className="font-mono">{m.name}</span>
                <span className="ml-auto text-muted-foreground font-mono text-[10px]">
                  {(m.size / 1024 ** 3).toFixed(1)} GB
                </span>
              </div>
            ))}
          </div>
        )}

        {running && models.length === 0 && (
          <p className="text-xs text-muted-foreground">No models downloaded. Run: <code className="text-primary">ollama pull phi4</code></p>
        )}
      </div>
    </section>
  );
}

function SystemInfoSection() {
  return (
    <section>
      <SectionHeader title="System" subtitle="Environment information" />
      <div className="border border-border rounded bg-card/50 p-3 space-y-2 font-mono text-[11px] text-muted-foreground">
        <div className="flex justify-between">
          <span>API Backend</span>
          <span className="text-primary">FastAPI / Python</span>
        </div>
        <div className="flex justify-between">
          <span>Frontend</span>
          <span className="text-primary">React + Vite</span>
        </div>
        <div className="flex justify-between">
          <span>Vector DB</span>
          <span className="text-primary">ChromaDB (ONNX MiniLM)</span>
        </div>
        <div className="flex justify-between">
          <span>LLM Framework</span>
          <span className="text-primary">LangChain + LangGraph</span>
        </div>
        <div className="flex justify-between">
          <span>RAG API</span>
          <span className="text-foreground">/rag-api/</span>
        </div>
      </div>
    </section>
  );
}

function SectionHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between mb-2">
      <div>
        <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest">{title}</p>
        {subtitle && <p className="text-[10px] text-muted-foreground/60 mt-0.5">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
