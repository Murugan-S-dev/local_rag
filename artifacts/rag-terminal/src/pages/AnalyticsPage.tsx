import { useMemo } from "react";
import { useAppStore } from "../store/appStore";
import { getAnalyticsRecords, clearAnalytics } from "../lib/api";
import { BarChart2, Trash2 } from "lucide-react";

export function AnalyticsPage() {
  const { analyticsRecords } = useAppStore();
  // Also read from localStorage
  const stored = getAnalyticsRecords();
  const all = [...stored, ...analyticsRecords]
    .filter((r, i, arr) => arr.findIndex((x) => x.timestamp === r.timestamp) === i)
    .sort((a, b) => b.timestamp.localeCompare(a.timestamp));

  const total = all.length;
  const avgLatency = total ? Math.round(all.reduce((a, r) => a + r.latency_ms, 0) / total) : 0;
  const totalTokens = all.reduce((a, r) => a + (r.tokens ?? 0), 0);

  const modelDist = useMemo(() => {
    const m: Record<string, number> = {};
    all.forEach((r) => { m[r.model_id] = (m[r.model_id] ?? 0) + 1; });
    return Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, 8);
  }, [all]);

  const modeDist = useMemo(() => {
    const m: Record<string, number> = {};
    all.forEach((r) => { m[r.mode] = (m[r.mode] ?? 0) + 1; });
    return Object.entries(m).sort((a, b) => b[1] - a[1]);
  }, [all]);

  const modeColors: Record<string, string> = {
    rag: "bg-emerald-500", wiki: "bg-blue-500", agent: "bg-purple-500", chat: "bg-amber-500"
  };

  return (
    <div className="flex-1 overflow-y-auto p-4">
      <div className="max-w-3xl mx-auto space-y-5">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-sm font-bold text-foreground tracking-widest uppercase">Analytics</h1>
            <p className="text-xs text-muted-foreground mt-0.5">Session usage and performance</p>
          </div>
          <button
            onClick={() => { clearAnalytics(); window.location.reload(); }}
            className="flex items-center gap-1 text-[10px] text-muted-foreground hover:text-destructive transition-colors"
          >
            <Trash2 className="w-3 h-3" /> Clear
          </button>
        </div>

        {/* KPI row */}
        <div className="grid grid-cols-3 gap-2">
          {[
            { label: "Queries", value: total.toString() },
            { label: "Avg Latency", value: `${avgLatency}ms` },
            { label: "Total Tokens", value: totalTokens.toLocaleString() },
          ].map((kpi) => (
            <div key={kpi.label} className="border border-border rounded p-3 bg-card/50 text-center">
              <p className="text-xl font-bold text-primary font-mono">{kpi.value}</p>
              <p className="text-[10px] text-muted-foreground uppercase tracking-widest mt-0.5">{kpi.label}</p>
            </div>
          ))}
        </div>

        {total === 0 ? (
          <div className="border border-dashed border-border/50 rounded p-6 text-center">
            <BarChart2 className="w-6 h-6 text-muted-foreground/40 mx-auto mb-2" />
            <p className="text-xs text-muted-foreground">No queries yet. Start chatting to see analytics.</p>
          </div>
        ) : (
          <>
            {/* Mode distribution */}
            <div className="border border-border rounded p-3 bg-card/50">
              <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-3">Mode Usage</p>
              <div className="space-y-2">
                {modeDist.map(([m, c]) => (
                  <div key={m} className="flex items-center gap-2">
                    <span className="w-12 text-[10px] text-muted-foreground uppercase">{m}</span>
                    <div className="flex-1 h-1.5 bg-muted rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${modeColors[m] ?? "bg-primary"}`}
                        style={{ width: `${(c / total) * 100}%` }}
                      />
                    </div>
                    <span className="w-8 text-right text-[10px] text-muted-foreground">{c}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Model distribution */}
            <div className="border border-border rounded p-3 bg-card/50">
              <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-3">Model Usage</p>
              <div className="space-y-2">
                {modelDist.map(([m, c]) => (
                  <div key={m} className="flex items-center gap-2">
                    <span className="flex-1 text-[10px] text-foreground font-mono truncate">{m}</span>
                    <div className="w-24 h-1.5 bg-muted rounded-full overflow-hidden">
                      <div className="h-full bg-primary rounded-full" style={{ width: `${(c / total) * 100}%` }} />
                    </div>
                    <span className="w-6 text-right text-[10px] text-muted-foreground">{c}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Recent activity */}
            <div className="border border-border rounded bg-card/50 overflow-hidden">
              <div className="px-3 py-2 border-b border-border">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest">
                  Recent Activity
                </p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-[10px] font-mono">
                  <thead>
                    <tr className="border-b border-border text-muted-foreground">
                      <th className="text-left px-3 py-1.5">Time</th>
                      <th className="text-left px-3 py-1.5">Query</th>
                      <th className="text-left px-3 py-1.5">Model</th>
                      <th className="text-left px-3 py-1.5">Mode</th>
                      <th className="text-right px-3 py-1.5">Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {all.slice(0, 20).map((r, i) => (
                      <tr key={i} className="border-b border-border/50 hover:bg-muted/20">
                        <td className="px-3 py-1.5 text-muted-foreground whitespace-nowrap">
                          {r.timestamp.slice(11, 16)}
                        </td>
                        <td className="px-3 py-1.5 text-foreground max-w-[200px]">
                          <span className="truncate block">{r.query}</span>
                        </td>
                        <td className="px-3 py-1.5 text-muted-foreground whitespace-nowrap">{r.model_id}</td>
                        <td className="px-3 py-1.5">
                          <span className={`px-1.5 py-0.5 rounded text-[9px] uppercase ${
                            r.mode === "rag" ? "bg-emerald-500/10 text-emerald-400"
                            : r.mode === "wiki" ? "bg-blue-500/10 text-blue-400"
                            : r.mode === "agent" ? "bg-purple-500/10 text-purple-400"
                            : "bg-amber-500/10 text-amber-400"
                          }`}>{r.mode}</span>
                        </td>
                        <td className="px-3 py-1.5 text-right text-muted-foreground whitespace-nowrap">
                          {r.latency_ms}ms
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
