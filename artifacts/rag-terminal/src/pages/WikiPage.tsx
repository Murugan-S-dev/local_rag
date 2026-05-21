import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchWikiPages, searchWiki, fetchWikiPage } from "../lib/api";
import { BookOpen, Search, ChevronDown, ChevronRight, Download, Loader2, FileText } from "lucide-react";

export function WikiPage() {
  const [tab, setTab] = useState<"search" | "browse">("browse");
  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<Array<{ text: string; score: number; metadata: Record<string, unknown> }>>([]);
  const [searching, setSearching] = useState(false);
  const [openSlug, setOpenSlug] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["wiki-pages"],
    queryFn: fetchWikiPages,
    refetchInterval: 30000,
  });

  const pages = data?.pages ?? [];
  const stats = data?.stats;

  const handleSearch = async () => {
    if (!searchQ.trim()) return;
    setSearching(true);
    try {
      const r = await searchWiki(searchQ, 8);
      setSearchResults(r.results);
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-4">
      <div className="max-w-3xl mx-auto space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-sm font-bold text-foreground tracking-widest uppercase">Knowledge Wiki</h1>
            <p className="text-xs text-muted-foreground mt-0.5">
              {stats?.page_count ?? 0} pages · {stats?.vector_count ?? 0} vectors
            </p>
          </div>
        </div>

        {/* Tab bar */}
        <div className="flex gap-1 border-b border-border pb-0">
          {(["browse", "search"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`text-xs font-medium px-3 py-1.5 -mb-px border-b-2 transition-colors capitalize ${
                tab === t ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {/* Search tab */}
        {tab === "search" && (
          <div className="space-y-3">
            <div className="flex gap-2">
              <input
                type="text"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                placeholder="Search wiki concepts…"
                className="flex-1 bg-muted border border-border rounded px-3 py-2 text-xs text-foreground
                           outline-none focus:border-primary/50 placeholder:text-muted-foreground font-mono"
              />
              <button
                onClick={handleSearch}
                disabled={searching || !searchQ.trim()}
                className="flex items-center gap-1.5 px-3 py-2 rounded bg-primary/15 text-primary text-xs font-medium
                           hover:bg-primary/25 disabled:opacity-40 transition-colors border border-primary/20"
              >
                {searching ? <Loader2 className="w-3 h-3 animate-spin" /> : <Search className="w-3 h-3" />}
                Search
              </button>
            </div>

            {searchResults.length > 0 && (
              <div className="space-y-2">
                {searchResults.map((r, i) => {
                  const meta = r.metadata as Record<string, unknown>;
                  const title = String(meta.title ?? `Result ${i + 1}`);
                  const score = r.score;
                  return (
                    <div key={i} className="border border-border rounded p-3 bg-card/50">
                      <div className="flex items-center gap-2 mb-1">
                        <BookOpen className="w-3 h-3 text-primary flex-shrink-0" />
                        <span className="text-xs font-medium text-foreground">{title}</span>
                        <span className={`ml-auto text-[10px] px-1.5 py-0.5 rounded font-mono ${
                          score > 0.7 ? "bg-primary/10 text-primary" :
                          score > 0.4 ? "bg-amber-500/10 text-amber-400" :
                          "bg-muted text-muted-foreground"
                        }`}>
                          {(score * 100).toFixed(0)}%
                        </span>
                      </div>
                      <p className="text-[11px] text-muted-foreground leading-relaxed line-clamp-4">{r.text}</p>
                      {Array.isArray(meta.source_files) && meta.source_files.length > 0 && (
                        <p className="text-[10px] text-muted-foreground/50 mt-1">
                          From: {(meta.source_files as string[]).join(", ")}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Browse tab */}
        {tab === "browse" && (
          <div>
            {isLoading ? (
              <div className="flex items-center gap-2 py-4 text-xs text-muted-foreground">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Loading wiki…
              </div>
            ) : pages.length === 0 ? (
              <EmptyWiki />
            ) : (
              <div className="space-y-1">
                {pages.map((page) => (
                  <WikiPageRow
                    key={page.slug}
                    page={page}
                    isOpen={openSlug === page.slug}
                    onToggle={() => setOpenSlug(openSlug === page.slug ? null : page.slug)}
                  />
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function WikiPageRow({ page, isOpen, onToggle }: {
  page: { slug: string; title: string; modified: string; size_bytes: number };
  isOpen: boolean;
  onToggle: () => void;
}) {
  const { data, isLoading } = useQuery({
    queryKey: ["wiki-page", page.slug],
    queryFn: () => fetchWikiPage(page.slug),
    enabled: isOpen,
  });

  const handleDownload = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!data?.content) return;
    const blob = new Blob([data.content], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${page.slug}.md`;
    a.click();
  };

  return (
    <div className="border border-border rounded overflow-hidden">
      <button
        onClick={onToggle}
        className="w-full flex items-center gap-2 px-3 py-2.5 text-left hover:bg-muted/30 transition-colors"
      >
        {isOpen ? <ChevronDown className="w-3 h-3 text-muted-foreground" /> : <ChevronRight className="w-3 h-3 text-muted-foreground" />}
        <FileText className="w-3 h-3 text-primary flex-shrink-0" />
        <span className="flex-1 text-xs text-foreground truncate font-medium">{page.title}</span>
        <span className="text-[10px] text-muted-foreground/60 ml-2">{page.modified.slice(0, 10)}</span>
        {isOpen && data && (
          <button
            onClick={handleDownload}
            className="p-1 text-muted-foreground hover:text-primary transition-colors"
            title="Download .md"
          >
            <Download className="w-3 h-3" />
          </button>
        )}
      </button>

      {isOpen && (
        <div className="border-t border-border px-3 py-3 bg-muted/10">
          {isLoading ? (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="w-3 h-3 animate-spin" /> Loading…
            </div>
          ) : (
            <pre className="text-[11px] text-foreground/80 font-mono whitespace-pre-wrap leading-relaxed max-h-80 overflow-y-auto">
              {data?.content ?? "Page not found"}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

function EmptyWiki() {
  return (
    <div className="border border-dashed border-border/50 rounded p-6 text-center">
      <BookOpen className="w-6 h-6 text-muted-foreground/40 mx-auto mb-2" />
      <p className="text-xs text-muted-foreground">No wiki pages yet.</p>
      <p className="text-[10px] text-muted-foreground/50 mt-1">
        Upload documents on the Documents page and enable "Compile LLM wiki" to auto-generate knowledge pages.
      </p>
    </div>
  );
}
