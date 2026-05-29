import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchSettings, updateSetting, fetchOllamaStatus, getAnalyticsRecords, clearAnalytics } from "../lib/api";
import { useAppStore } from "../store/appStore";
import {
  CheckCircle, XCircle, Save, Loader2, RefreshCw, Eye, EyeOff,
  Cpu, Key, Palette, BarChart2, Trash2, MessageSquare, X,
} from "lucide-react";
import type { MainTheme, AccentTheme, FontTheme } from "../lib/types";

type SettingTab = "appearance" | "models" | "chat" | "data" | "analytics";

export function SettingsPage() {
  const [tab, setTab] = useState<SettingTab>("appearance");
  const tabs: { id: SettingTab; label: string; icon: React.ReactNode }[] = [
    { id: "appearance", label: "Appearance", icon: <Palette size={13} /> },
    { id: "models",     label: "API Keys",   icon: <Key size={13} /> },
    { id: "chat",       label: "Chat",       icon: <MessageSquare size={13} /> },
    { id: "data",       label: "Ollama",     icon: <Cpu size={13} /> },
    { id: "analytics",  label: "Analytics",  icon: <BarChart2 size={13} /> },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
      <div style={{ padding: "16px 20px 0", borderBottom: "1px solid hsl(var(--border-subtle))", background: "hsl(var(--bg-surface))", flexShrink: 0 }}>
        <h2 style={{ fontSize: "1rem", fontWeight: 700, color: "hsl(var(--text))", margin: "0 0 12px" }}>Settings</h2>
        <div style={{ display: "flex", gap: 2, flexWrap: "wrap" }}>
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              style={{
                padding: "7px 14px",
                borderRadius: "8px 8px 0 0",
                border: "1px solid transparent",
                borderBottom: "none",
                background: tab === t.id ? "hsl(var(--bg))" : "transparent",
                color: tab === t.id ? "hsl(var(--primary))" : "hsl(var(--text-muted))",
                fontSize: ".8rem", fontWeight: tab === t.id ? 600 : 400,
                cursor: "pointer",
                display: "flex", alignItems: "center", gap: 5,
              }}
            >
              {t.icon}{t.label}
            </button>
          ))}
        </div>
      </div>

      <div style={{ flex: 1, overflow: "auto", padding: 20 }}>
        {tab === "appearance" && <AppearanceTab />}
        {tab === "models"     && <ApiKeysTab />}
        {tab === "chat"       && <ChatTab />}
        {tab === "data"       && <OllamaTab />}
        {tab === "analytics"  && <AnalyticsTab />}
      </div>
    </div>
  );
}

/* ─── Appearance ──────────────────────────────────────────────────────────── */

const THEMES: { id: MainTheme; label: string; bg: string; fg: string }[] = [
  { id: "dark",     label: "🌙 Dark",     bg: "#1a1f2e", fg: "#e2e8f0" },
  { id: "light",    label: "☀️ Light",    bg: "#f5f5f7", fg: "#1a1a2e" },
  { id: "midnight", label: "🌌 Midnight", bg: "#090d18", fg: "#d0d8f0" },
  { id: "sepia",    label: "📜 Sepia",    bg: "#f3ede0", fg: "#3a2a15" },
];

const ACCENTS: { id: AccentTheme; color: string; label: string }[] = [
  { id: "green",   color: "hsl(152 68% 46%)",  label: "Green"  },
  { id: "blue",    color: "hsl(215 90% 58%)",  label: "Blue"   },
  { id: "purple",  color: "hsl(270 72% 65%)",  label: "Purple" },
  { id: "amber",   color: "hsl(38 92% 52%)",   label: "Amber"  },
  { id: "rose",    color: "hsl(350 84% 60%)",  label: "Rose"   },
  { id: "cyan",    color: "hsl(189 94% 43%)",  label: "Cyan"   },
  { id: "teal",    color: "hsl(171 77% 40%)",  label: "Teal"   },
  { id: "indigo",  color: "hsl(239 84% 67%)",  label: "Indigo" },
  { id: "orange",  color: "hsl(25 95% 53%)",   label: "Orange" },
  { id: "pink",    color: "hsl(330 82% 60%)",  label: "Pink"   },
];

const FONTS: { id: FontTheme; label: string; family: string }[] = [
  { id: "inter",   label: "Inter",   family: "Inter, sans-serif" },
  { id: "system",  label: "System",  family: "system-ui, sans-serif" },
  { id: "mono",    label: "Mono",    family: "'JetBrains Mono', monospace" },
  { id: "serif",   label: "Serif",   family: "Lora, Georgia, serif" },
  { id: "rounded", label: "Rounded", family: "Nunito, sans-serif" },
];

function AppearanceTab() {
  const {
    mainTheme, setMainTheme,
    accentTheme, setAccentTheme,
    fontTheme, setFontTheme,
  } = useAppStore();

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24, maxWidth: 520 }}>
      <Section title="Theme">
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {THEMES.map((t) => (
            <button
              key={t.id}
              onClick={() => setMainTheme(t.id)}
              style={{
                flex: "1 1 100px", padding: "10px 0",
                background: t.bg, color: t.fg,
                border: `2px solid ${mainTheme === t.id ? "hsl(var(--primary))" : "transparent"}`,
                borderRadius: 10, cursor: "pointer",
                fontSize: ".8rem", fontWeight: 600,
                transition: "border-color .15s",
                minWidth: 100,
              }}
            >
              {t.label}
            </button>
          ))}
        </div>
      </Section>

      <Section title="Accent Color">
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          {ACCENTS.map((a) => (
            <button
              key={a.id}
              className={`swatch${accentTheme === a.id ? " chosen" : ""}`}
              style={{ background: a.color }}
              title={a.label}
              onClick={() => setAccentTheme(a.id)}
            />
          ))}
        </div>
        <p style={{ fontSize: ".75rem", color: "hsl(var(--text-faint))", marginTop: 6 }}>
          Current: <span style={{ color: "hsl(var(--primary))", fontWeight: 600 }}>{ACCENTS.find((a) => a.id === accentTheme)?.label}</span>
        </p>
      </Section>

      <Section title="Font">
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {FONTS.map((f) => (
            <button
              key={f.id}
              className={`font-btn${fontTheme === f.id ? " chosen" : ""}`}
              style={{ fontFamily: f.family }}
              onClick={() => setFontTheme(f.id)}
              title={f.label}
            >
              <span style={{ fontSize: "1.05rem", fontWeight: 600 }}>Aa</span>
              <span style={{ fontSize: ".68rem", letterSpacing: ".04em" }}>{f.label}</span>
            </button>
          ))}
        </div>
      </Section>
    </div>
  );
}

/* ─── Chat options ────────────────────────────────────────────────────────── */

function ChatTab() {
  const {
    memoryEnabled, setMemoryEnabled,
    autoCompileWiki, setAutoCompileWiki,
    showSources, setShowSources,
  } = useAppStore();

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12, maxWidth: 520 }}>
      <p style={{ fontSize: ".82rem", color: "hsl(var(--text-muted))", margin: "0 0 4px" }}>
        Configure how the chat assistant behaves.
      </p>
      <ToggleRow label="Memory context" sub="Inject last 6 turns into prompts for continuity" value={memoryEnabled} onChange={setMemoryEnabled} />
      <ToggleRow label="Show sources" sub="Display document citations below AI answers" value={showSources} onChange={setShowSources} />
      <ToggleRow label="Auto-compile wiki" sub="Automatically compile wiki pages after document uploads" value={autoCompileWiki} onChange={setAutoCompileWiki} />
    </div>
  );
}

/* ─── API Keys ────────────────────────────────────────────────────────────── */

function ApiKeysTab() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["settings"], queryFn: fetchSettings });
  const saveMut = useMutation({
    mutationFn: ({ k, v }: { k: string; v: string }) => updateSetting(k, v),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["settings"] }),
  });
  const clearMut = useMutation({
    mutationFn: ({ k }: { k: string }) => updateSetting(k, ""),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["settings"] }),
  });

  const PROVIDERS: { id: string; label: string; envKey: string; url: string; note?: string }[] = [
    { id: "openai",      label: "OpenAI",          envKey: "OPENAI_API_KEY",      url: "https://platform.openai.com/api-keys" },
    { id: "anthropic",   label: "Anthropic",        envKey: "ANTHROPIC_API_KEY",   url: "https://console.anthropic.com/keys" },
    { id: "google",      label: "Google",           envKey: "GOOGLE_API_KEY",      url: "https://aistudio.google.com/app/apikey" },
    { id: "groq",        label: "Groq",             envKey: "GROQ_API_KEY",        url: "https://console.groq.com/keys" },
    { id: "deepseek",    label: "DeepSeek",         envKey: "DEEPSEEK_API_KEY",    url: "https://platform.deepseek.com/api_keys" },
    { id: "moonshot",    label: "Kimi (Moonshot)",  envKey: "MOONSHOT_API_KEY",    url: "https://platform.moonshot.cn/console/api-keys" },
    { id: "qwen",        label: "Qwen (DashScope)", envKey: "DASHSCOPE_API_KEY",   url: "https://dashscope.aliyuncs.com/", note: "Alibaba DashScope" },
    { id: "openrouter",  label: "OpenRouter",       envKey: "OPENROUTER_API_KEY",  url: "https://openrouter.ai/keys", note: "Access 200+ models" },
    { id: "huggingface", label: "HuggingFace",      envKey: "HF_API_KEY",          url: "https://huggingface.co/settings/tokens", note: "Inference API" },
  ];

  if (isLoading) return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {[1,2,3,4].map((i) => <div key={i} className="skeleton" style={{ height: 70 }} />)}
    </div>
  );

  const keys = data?.api_keys ?? {};

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12, maxWidth: 520 }}>
      <p style={{ fontSize: ".82rem", color: "hsl(var(--text-muted))", margin: "0 0 4px" }}>
        API keys are saved to the server's .env file. Only models with a valid key appear in the model switcher.
      </p>
      {PROVIDERS.map((p) => {
        const info = keys[p.id];
        return (
          <KeyField
            key={p.id}
            label={p.label}
            envKey={p.envKey}
            isSet={info?.set ?? false}
            onSave={(val) => saveMut.mutate({ k: p.envKey, v: val })}
            onClear={() => clearMut.mutate({ k: p.envKey })}
            saving={saveMut.isPending}
            clearing={clearMut.isPending}
            url={p.url}
            note={p.note}
          />
        );
      })}
    </div>
  );
}

function KeyField({ label, envKey, isSet, onSave, onClear, saving, clearing, url, note }: {
  label: string; envKey: string; isSet: boolean;
  onSave: (v: string) => void; onClear: () => void;
  saving: boolean; clearing: boolean; url: string; note?: string;
}) {
  const [val, setVal] = useState("");
  const [show, setShow] = useState(false);
  const [saved, setSaved] = useState(false);

  const save = () => {
    if (!val.trim()) return;
    onSave(val.trim());
    setSaved(true);
    setVal("");
    setTimeout(() => setSaved(false), 2000);
  };

  const handleClear = () => {
    if (!confirm(`Remove the ${label} API key?`)) return;
    onClear();
  };

  return (
    <div className="card" style={{ padding: "12px 14px" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
        <div>
          <span style={{ fontSize: ".85rem", fontWeight: 600 }}>{label}</span>
          {note && <span style={{ fontSize: ".72rem", color: "hsl(var(--text-faint))", marginLeft: 6 }}>({note})</span>}
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          {isSet ? (
            <>
              <CheckCircle size={13} style={{ color: "#22c55e" }} />
              <span style={{ fontSize: ".72rem", color: "#22c55e" }}>Set</span>
              <button
                className="btn-icon"
                style={{ padding: "2px 6px", fontSize: ".68rem", color: "#ef4444", border: "1px solid hsl(var(--border))", borderRadius: 6, marginLeft: 2 }}
                onClick={handleClear}
                disabled={clearing}
                title="Remove key"
              >
                {clearing ? <Loader2 size={10} /> : <><X size={10} /> Clear</>}
              </button>
            </>
          ) : (
            <>
              <XCircle size={13} style={{ color: "hsl(var(--text-faint))" }} />
              <span style={{ fontSize: ".72rem", color: "hsl(var(--text-faint))" }}>Not set</span>
            </>
          )}
        </div>
      </div>
      <div style={{ display: "flex", gap: 6 }}>
        <div style={{ position: "relative", flex: 1 }}>
          <input
            className="input-base"
            type={show ? "text" : "password"}
            placeholder={isSet ? "Enter new key to update…" : envKey}
            value={val}
            onChange={(e) => setVal(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") save(); }}
            style={{ paddingRight: 36 }}
          />
          <button className="btn-icon" style={{ position: "absolute", right: 6, top: "50%", transform: "translateY(-50%)" }} onClick={() => setShow((s) => !s)}>
            {show ? <EyeOff size={13} /> : <Eye size={13} />}
          </button>
        </div>
        <button className="btn-primary" onClick={save} disabled={!val.trim() || saving} style={{ padding: "7px 12px", display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
          {saving ? <Loader2 size={12} /> : saved ? <CheckCircle size={12} style={{ color: "#22c55e" }} /> : <Save size={12} />}
        </button>
      </div>
      <a href={url} target="_blank" rel="noopener noreferrer" style={{ fontSize: ".7rem", color: "hsl(var(--primary))", marginTop: 5, display: "block" }}>
        Get {label} API key →
      </a>
    </div>
  );
}

/* ─── Ollama ──────────────────────────────────────────────────────────────── */

function OllamaTab() {
  const { data, isLoading, refetch } = useQuery({
    queryKey: ["ollama-status"],
    queryFn: fetchOllamaStatus,
    refetchInterval: 10000,
  });

  const humanSize = (b: number) => {
    if (b < 1e9) return `${(b / 1e6).toFixed(0)} MB`;
    return `${(b / 1e9).toFixed(1)} GB`;
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, maxWidth: 520 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span className={`status-dot ${data?.running ? "online" : "offline"}`} />
          <span style={{ fontSize: ".9rem", fontWeight: 600 }}>
            {isLoading ? "Checking…" : data?.running ? "Ollama is running" : "Ollama is offline"}
          </span>
        </div>
        <button className="btn-icon" onClick={() => void refetch()} title="Refresh">
          <RefreshCw size={13} />
        </button>
      </div>

      {data?.running && (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div style={{ padding: "8px 14px", background: "hsl(var(--bg-elevated))", borderBottom: "1px solid hsl(var(--border))", fontSize: ".75rem", fontWeight: 700, color: "hsl(var(--text-faint))", textTransform: "uppercase", letterSpacing: ".06em" }}>
            Downloaded models ({data.available_models?.length ?? 0})
          </div>
          {(data.available_models ?? []).length === 0
            ? <div style={{ padding: 16, fontSize: ".82rem", color: "hsl(var(--text-muted))" }}>
                No models downloaded. Run <code style={{ background: "hsl(var(--bg-elevated))", padding: "1px 5px", borderRadius: 4 }}>ollama pull phi4</code>
              </div>
            : (data.available_models ?? []).map((m) => (
              <div key={m.name} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "9px 14px", borderBottom: "1px solid hsl(var(--border-subtle))" }}>
                <span style={{ fontSize: ".84rem", fontWeight: 500 }}>{m.name}</span>
                <span style={{ fontSize: ".72rem", color: "hsl(var(--text-faint))" }}>{humanSize(m.size)}</span>
              </div>
            ))}
        </div>
      )}

      {!data?.running && (
        <div className="card">
          <p style={{ fontSize: ".82rem", color: "hsl(var(--text-muted))", margin: "0 0 10px" }}>
            Start Ollama to use local models:
          </p>
          <code style={{ display: "block", background: "hsl(var(--bg))", border: "1px solid hsl(var(--border))", borderRadius: 8, padding: "10px 12px", fontSize: ".82rem", color: "hsl(var(--primary))" }}>
            ollama serve
          </code>
        </div>
      )}
    </div>
  );
}

/* ─── Analytics ───────────────────────────────────────────────────────────── */

function AnalyticsTab() {
  const [records, setRecords] = useState(() => getAnalyticsRecords());
  const [cleared, setCleared] = useState(false);

  const refresh = () => setRecords(getAnalyticsRecords());

  const doExport = () => {
    const blob = new Blob([JSON.stringify(records, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "rag_analytics.json"; a.click();
    URL.revokeObjectURL(url);
  };

  const doClear = () => {
    if (!confirm("Clear all analytics data?")) return;
    clearAnalytics();
    setRecords([]);
    setCleared(true);
    setTimeout(() => setCleared(false), 2000);
  };

  const totalQueries = records.length;
  const avgLatency = records.length ? Math.round(records.reduce((s, r) => s + (r.latency_ms ?? 0), 0) / records.length) : 0;
  const modeCounts: Record<string, number> = {};
  const modelCounts: Record<string, number> = {};
  records.forEach((r) => {
    modeCounts[r.mode] = (modeCounts[r.mode] ?? 0) + 1;
    modelCounts[r.model_id] = (modelCounts[r.model_id] ?? 0) + 1;
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, maxWidth: 600 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <button className="btn-ghost" onClick={refresh} style={{ display: "flex", alignItems: "center", gap: 4 }}><RefreshCw size={12} /> Refresh</button>
        <button className="btn-ghost" onClick={doExport} disabled={!records.length} style={{ display: "flex", alignItems: "center", gap: 4 }}>Export JSON</button>
        <button className="btn-ghost" onClick={doClear} disabled={!records.length} style={{ display: "flex", alignItems: "center", gap: 4, color: "#ef4444" }}><Trash2 size={12} /> Clear</button>
        {cleared && <span style={{ fontSize: ".75rem", color: "#22c55e" }}>Cleared ✓</span>}
      </div>

      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <StatCard label="Total Queries" value={String(totalQueries)} />
        <StatCard label="Avg Latency" value={totalQueries ? `${avgLatency}ms` : "—"} />
        <StatCard label="Top Mode" value={Object.entries(modeCounts).sort((a,b)=>b[1]-a[1])[0]?.[0] ?? "—"} />
        <StatCard label="Top Model" value={Object.entries(modelCounts).sort((a,b)=>b[1]-a[1])[0]?.[0] ?? "—"} />
      </div>

      {Object.keys(modeCounts).length > 0 && (
        <div className="card">
          <div style={{ fontSize: ".78rem", fontWeight: 700, color: "hsl(var(--text-faint))", textTransform: "uppercase", letterSpacing: ".06em", marginBottom: 10 }}>Mode Usage</div>
          {Object.entries(modeCounts).sort((a,b)=>b[1]-a[1]).map(([mode, count]) => (
            <div key={mode} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
              <span style={{ width: 60, fontSize: ".8rem", color: "hsl(var(--text-muted))", textTransform: "capitalize" }}>{mode}</span>
              <div className="progress-bar-track" style={{ flex: 1 }}>
                <div className="progress-bar-fill" style={{ width: `${Math.round((count / totalQueries) * 100)}%` }} />
              </div>
              <span style={{ fontSize: ".75rem", color: "hsl(var(--text-faint))", width: 30, textAlign: "right" }}>{count}</span>
            </div>
          ))}
        </div>
      )}

      {records.length > 0 && (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div style={{ padding: "8px 14px", borderBottom: "1px solid hsl(var(--border))", fontSize: ".75rem", fontWeight: 700, color: "hsl(var(--text-faint))", textTransform: "uppercase", letterSpacing: ".06em" }}>
            Recent Activity (last {Math.min(records.length, 10)})
          </div>
          {records.slice(-10).reverse().map((r, i) => (
            <div key={i} style={{ padding: "8px 14px", borderBottom: "1px solid hsl(var(--border-subtle))", display: "flex", alignItems: "center", gap: 10 }}>
              <span className="mode-pill active" style={{ fontSize: ".66rem", padding: "1px 7px" }}>{r.mode}</span>
              <span style={{ flex: 1, fontSize: ".8rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.query}</span>
              <span style={{ fontSize: ".7rem", color: "hsl(var(--text-faint))", flexShrink: 0 }}>{r.latency_ms}ms</span>
            </div>
          ))}
        </div>
      )}

      {records.length === 0 && (
        <div style={{ textAlign: "center", padding: 40, color: "hsl(var(--text-faint))", fontSize: ".85rem" }}>
          No analytics data yet. Start chatting to see usage stats.
        </div>
      )}
    </div>
  );
}

/* ─── Helpers ─────────────────────────────────────────────────────────────── */

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <div style={{ fontSize: ".72rem", fontWeight: 700, letterSpacing: ".07em", textTransform: "uppercase", color: "hsl(var(--text-faint))", marginBottom: 10 }}>{title}</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>{children}</div>
    </div>
  );
}

function ToggleRow({ label, sub, value, onChange }: { label: string; sub: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "10px 12px", background: "hsl(var(--bg-elevated))", borderRadius: 10, border: "1px solid hsl(var(--border))" }}>
      <div>
        <div style={{ fontSize: ".85rem", fontWeight: 500 }}>{label}</div>
        <div style={{ fontSize: ".74rem", color: "hsl(var(--text-faint))", marginTop: 1 }}>{sub}</div>
      </div>
      <button className={`toggle${value ? " on" : ""}`} onClick={() => onChange(!value)} />
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ background: "hsl(var(--bg-elevated))", border: "1px solid hsl(var(--border))", borderRadius: 10, padding: "10px 14px", minWidth: 100 }}>
      <div style={{ fontSize: "1.1rem", fontWeight: 700, color: "hsl(var(--text))" }}>{value}</div>
      <div style={{ fontSize: ".68rem", color: "hsl(var(--text-faint))", textTransform: "uppercase", letterSpacing: ".06em", marginTop: 2 }}>{label}</div>
    </div>
  );
}
