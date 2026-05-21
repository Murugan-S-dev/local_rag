import { useCallback, useRef, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchDocuments, uploadDocument, deleteDocument,
  fetchWikiPages, fetchWikiPage, searchWikiApi, importWiki,
  fetchProjects,
} from "../lib/api";
import { useAppStore } from "../store/appStore";
import {
  FileText, Trash2, Upload, BookOpen, Search, Download,
  ChevronDown, ChevronUp, RefreshCw, ArrowDownToLine, X,
  Loader2, FileUp,
} from "lucide-react";

type Tab = "documents" | "wiki";

export function KnowledgePage() {
  const { currentProjectId, autoCompileWiki, currentModelId } = useAppStore();
  const [tab, setTab] = useState<Tab>("documents");

  if (!currentProjectId) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%", color: "hsl(var(--text-muted))", fontSize: ".9rem" }}>
        Select a project to manage its knowledge.
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
      {/* Header */}
      <div style={{ padding: "16px 20px 0", borderBottom: "1px solid hsl(var(--border-subtle))", background: "hsl(var(--bg-surface))", flexShrink: 0 }}>
        <h2 style={{ fontSize: "1rem", fontWeight: 700, color: "hsl(var(--text))", margin: "0 0 12px" }}>Knowledge</h2>
        <div style={{ display: "flex", gap: 2 }}>
          {(["documents", "wiki"] as Tab[]).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              style={{
                padding: "7px 16px",
                borderRadius: "8px 8px 0 0",
                border: "1px solid transparent",
                borderBottom: "none",
                background: tab === t ? "hsl(var(--bg))" : "transparent",
                color: tab === t ? "hsl(var(--primary))" : "hsl(var(--text-muted))",
                fontSize: ".82rem", fontWeight: tab === t ? 600 : 400,
                cursor: "pointer",
                transition: "color .12s",
              }}
            >
              {t === "documents" ? "Documents" : "Wiki"}
            </button>
          ))}
        </div>
      </div>

      <div style={{ flex: 1, overflow: "hidden" }}>
        {tab === "documents"
          ? <DocumentsTab projectId={currentProjectId} autoCompileWiki={autoCompileWiki} wikiModelId={currentModelId} />
          : <WikiTab projectId={currentProjectId} />}
      </div>
    </div>
  );
}

/* ─── Documents tab ──────────────────────────────────────────────────────── */

function DocumentsTab({ projectId, autoCompileWiki, wikiModelId }: { projectId: string; autoCompileWiki: boolean; wikiModelId: string }) {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["documents", projectId],
    queryFn: () => fetchDocuments(projectId),
    refetchInterval: 8000,
  });

  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadStatus, setUploadStatus] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const deleteMut = useMutation({
    mutationFn: (filename: string) => deleteDocument(projectId, filename),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents", projectId] }),
  });

  const doUpload = async (files: FileList | null) => {
    if (!files?.length) return;
    setUploading(true);
    setUploadProgress(10);
    setUploadStatus("Uploading…");
    let done = 0;
    for (const file of Array.from(files)) {
      try {
        setUploadStatus(`Processing ${file.name}…`);
        await uploadDocument(projectId, file, autoCompileWiki, wikiModelId, 1000, 200);
        done++;
        setUploadProgress(Math.round((done / files.length) * 90) + 10);
      } catch (e) {
        setUploadStatus(`Error: ${e instanceof Error ? e.message : String(e)}`);
      }
    }
    setUploadStatus(autoCompileWiki ? `Done ✓ — wiki compiling in background` : `Done ✓ — ${done} file(s) uploaded`);
    setUploadProgress(100);
    await qc.invalidateQueries({ queryKey: ["documents", projectId] });
    setTimeout(() => { setUploading(false); setUploadProgress(0); setUploadStatus(""); }, 3000);
  };

  const humanSize = (b: number) => {
    if (b < 1024) return `${b} B`;
    if (b < 1024 ** 2) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / 1024 ** 2).toFixed(1)} MB`;
  };

  const docs = data?.documents ?? [];
  const stats = data?.stats;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "auto", padding: 20, gap: 16 }}>
      {/* Drop zone */}
      <div
        className={`drop-zone${dragOver ? " drag-over" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => { e.preventDefault(); setDragOver(false); void doUpload(e.dataTransfer.files); }}
        onClick={() => fileRef.current?.click()}
      >
        <input ref={fileRef} type="file" multiple accept=".pdf,.docx,.pptx,.xlsx,.txt,.md,.jpg,.jpeg,.png" style={{ display: "none" }} onChange={(e) => void doUpload(e.target.files)} />
        <FileUp size={28} style={{ color: "hsl(var(--primary))", marginBottom: 8 }} />
        <div style={{ fontSize: ".9rem", color: "hsl(var(--text))", fontWeight: 500, marginBottom: 4 }}>
          Drop files here or click to upload
        </div>
        <div style={{ fontSize: ".75rem", color: "hsl(var(--text-faint))" }}>
          PDF · DOCX · PPTX · XLSX · TXT · MD · JPG · PNG
        </div>
        <div style={{ marginTop: 8, display: "flex", alignItems: "center", gap: 6 }}>
          <span style={{ fontSize: ".72rem", color: autoCompileWiki ? "hsl(var(--primary))" : "hsl(var(--text-faint))" }}>
            {autoCompileWiki ? "✓ Wiki auto-compile ON" : "Wiki auto-compile OFF"}
          </span>
        </div>
      </div>

      {/* Upload progress */}
      {uploading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div className="progress-bar-track">
            <div className="progress-bar-fill" style={{ width: `${uploadProgress}%` }} />
          </div>
          <span style={{ fontSize: ".75rem", color: "hsl(var(--text-muted))" }}>{uploadStatus}</span>
        </div>
      )}

      {/* Stats */}
      {stats && (
        <div style={{ display: "flex", gap: 12 }}>
          <Stat label="Documents" value={String(docs.length)} />
          <Stat label="Chunks" value={String(stats.total_chunks)} />
        </div>
      )}

      {/* Document list */}
      {isLoading ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {[1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ height: 52 }} />)}
        </div>
      ) : docs.length === 0 ? (
        <div style={{ textAlign: "center", padding: 32, color: "hsl(var(--text-faint))", fontSize: ".85rem" }}>
          No documents uploaded yet.
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {docs.map((doc) => (
            <div key={doc.filename} className="card" style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 14px" }}>
              <FileText size={16} style={{ color: "hsl(var(--primary))", flexShrink: 0 }} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: ".84rem", fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {doc.filename}
                </div>
                <div style={{ fontSize: ".72rem", color: "hsl(var(--text-faint))", marginTop: 2 }}>
                  {doc.chunk_count} chunks · {humanSize(doc.file_size_bytes)} · {new Date(doc.ingested_at).toLocaleDateString()}
                </div>
              </div>
              <button
                className="btn-icon"
                style={{ color: "#ef4444", flexShrink: 0 }}
                onClick={() => { if (confirm(`Delete "${doc.filename}"?`)) deleteMut.mutate(doc.filename); }}
                title="Delete"
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ─── Wiki tab ────────────────────────────────────────────────────────────── */

function WikiTab({ projectId }: { projectId: string }) {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["wiki", projectId],
    queryFn: () => fetchWikiPages(projectId),
    refetchInterval: 12000,
  });

  const [q, setQ] = useState("");
  const [searchResults, setSearchResults] = useState<Array<{ text: string; score: number; metadata: Record<string, unknown> }> | null>(null);
  const [searching, setSearching] = useState(false);
  const [openSlug, setOpenSlug] = useState<string | null>(null);
  const [pageContent, setPageContent] = useState<Record<string, string>>({});
  const [showImport, setShowImport] = useState(false);

  const doSearch = async () => {
    if (!q.trim()) { setSearchResults(null); return; }
    setSearching(true);
    const { results } = await searchWikiApi(projectId, q).catch(() => ({ results: [] }));
    setSearchResults(results);
    setSearching(false);
  };

  const togglePage = async (slug: string) => {
    if (openSlug === slug) { setOpenSlug(null); return; }
    setOpenSlug(slug);
    if (!pageContent[slug]) {
      const { content } = await fetchWikiPage(projectId, slug).catch(() => ({ content: "Error loading page." }));
      setPageContent((prev) => ({ ...prev, [slug]: content }));
    }
  };

  const downloadPage = (slug: string) => {
    const content = pageContent[slug];
    if (!content) return;
    const blob = new Blob([content], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${slug}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const pages = data?.pages ?? [];
  const stats = data?.stats;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "auto", padding: 20, gap: 14 }}>
      {/* Stats + actions */}
      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        {stats && (
          <>
            <Stat label="Pages" value={String(stats.page_count)} />
            <Stat label="Vectors" value={String(stats.vector_count)} />
          </>
        )}
        <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
          <button className="btn-ghost" onClick={() => qc.invalidateQueries({ queryKey: ["wiki", projectId] })} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <RefreshCw size={12} /> Refresh
          </button>
          <button className="btn-ghost" onClick={() => setShowImport(true)} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <ArrowDownToLine size={12} /> Import
          </button>
        </div>
      </div>

      {/* Search */}
      <div style={{ display: "flex", gap: 6 }}>
        <input
          className="input-base"
          placeholder="Search wiki…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") void doSearch(); }}
        />
        <button className="btn-primary" onClick={() => void doSearch()} disabled={searching} style={{ padding: "7px 14px", display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
          {searching ? <Loader2 size={13} className="spin" /> : <Search size={13} />}
        </button>
      </div>

      {/* Search results */}
      {searchResults !== null && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{ fontSize: ".78rem", color: "hsl(var(--text-muted))" }}>{searchResults.length} result(s)</span>
            <button className="btn-icon" style={{ padding: 2 }} onClick={() => setSearchResults(null)}><X size={12} /></button>
          </div>
          {searchResults.map((r, i) => (
            <div key={i} className="card" style={{ padding: "10px 14px" }}>
              <div style={{ fontSize: ".78rem", fontWeight: 600, color: "hsl(var(--primary))" }}>
                {String(r.metadata.title ?? `Result ${i + 1}`)}
                <span style={{ marginLeft: 6, fontSize: ".68rem", color: "hsl(var(--text-faint))", fontWeight: 400 }}>
                  score {r.score.toFixed(2)}
                </span>
              </div>
              <div style={{ fontSize: ".8rem", color: "hsl(var(--text-muted))", marginTop: 4, lineHeight: 1.5 }}>
                {r.text.slice(0, 200)}…
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Wiki pages */}
      {isLoading ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {[1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ height: 44 }} />)}
        </div>
      ) : pages.length === 0 ? (
        <div style={{ textAlign: "center", padding: 40, color: "hsl(var(--text-faint))", fontSize: ".85rem" }}>
          No wiki pages yet. Upload documents with "Wiki auto-compile" enabled.
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          {pages.map((page) => (
            <div key={page.slug} style={{ border: "1px solid hsl(var(--border))", borderRadius: 10, overflow: "hidden" }}>
              <div
                onClick={() => void togglePage(page.slug)}
                style={{ display: "flex", alignItems: "center", gap: 8, padding: "10px 14px", cursor: "pointer", background: "hsl(var(--bg-surface))", userSelect: "none" }}
              >
                <BookOpen size={14} style={{ color: "hsl(var(--primary))", flexShrink: 0 }} />
                <span style={{ flex: 1, fontSize: ".84rem", fontWeight: 500 }}>{page.title}</span>
                <span style={{ fontSize: ".7rem", color: "hsl(var(--text-faint))" }}>
                  {new Date(page.modified).toLocaleDateString()}
                </span>
                <button
                  className="btn-icon"
                  style={{ padding: 2, flexShrink: 0 }}
                  onClick={(e) => { e.stopPropagation(); void togglePage(page.slug); downloadPage(page.slug); }}
                  title="Download"
                >
                  <Download size={12} />
                </button>
                {openSlug === page.slug ? <ChevronUp size={13} style={{ flexShrink: 0 }} /> : <ChevronDown size={13} style={{ flexShrink: 0 }} />}
              </div>
              {openSlug === page.slug && (
                <div style={{ padding: "12px 16px", background: "hsl(var(--bg))", borderTop: "1px solid hsl(var(--border-subtle))" }}>
                  {pageContent[page.slug]
                    ? <pre style={{ fontSize: ".78rem", lineHeight: 1.6, color: "hsl(var(--text-muted))", whiteSpace: "pre-wrap", margin: 0, fontFamily: "inherit" }}>{pageContent[page.slug]}</pre>
                    : <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} />}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Import modal */}
      {showImport && <ImportModal projectId={projectId} onClose={() => setShowImport(false)} onImport={() => qc.invalidateQueries({ queryKey: ["wiki", projectId] })} />}
    </div>
  );
}

/* ─── Import modal ────────────────────────────────────────────────────────── */

function ImportModal({ projectId, onClose, onImport }: { projectId: string; onClose: () => void; onImport: () => void }) {
  const { data } = useQuery({ queryKey: ["projects"], queryFn: fetchProjects });
  const [sourceId, setSourceId] = useState("");
  const [importing, setImporting] = useState(false);
  const [result, setResult] = useState("");

  const otherProjects = (data?.projects ?? []).filter((p) => p.id !== projectId);

  const doImport = async () => {
    if (!sourceId) return;
    setImporting(true);
    const { imported } = await importWiki(sourceId, projectId).catch(() => ({ imported: 0 }));
    setResult(`Imported ${imported} page(s) from ${otherProjects.find((p) => p.id === sourceId)?.name ?? sourceId}`);
    setImporting(false);
    onImport();
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
          <h3 style={{ margin: 0, fontSize: ".95rem", fontWeight: 700 }}>Import Wiki from Project</h3>
          <button className="btn-icon" onClick={onClose}><X size={15} /></button>
        </div>
        <p style={{ fontSize: ".82rem", color: "hsl(var(--text-muted))", marginBottom: 14 }}>
          Imported pages will be added as separate entities and won't interfere with existing wiki content.
        </p>
        {otherProjects.length === 0 ? (
          <p style={{ fontSize: ".82rem", color: "hsl(var(--text-faint))" }}>No other projects available.</p>
        ) : (
          <>
            <select className="input-base" value={sourceId} onChange={(e) => setSourceId(e.target.value)} style={{ marginBottom: 14 }}>
              <option value="">Select source project…</option>
              {otherProjects.map((p) => (
                <option key={p.id} value={p.id}>{p.name} ({p.wiki_page_count ?? 0} pages)</option>
              ))}
            </select>
            {result && <p style={{ fontSize: ".8rem", color: "hsl(var(--primary))", marginBottom: 10 }}>{result}</p>}
            <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
              <button className="btn-ghost" onClick={onClose}>Cancel</button>
              <button className="btn-primary" onClick={() => void doImport()} disabled={!sourceId || importing} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                {importing ? <Loader2 size={13} /> : <ArrowDownToLine size={13} />}
                Import All Pages
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ background: "hsl(var(--bg-elevated))", border: "1px solid hsl(var(--border))", borderRadius: 8, padding: "6px 12px", display: "flex", flexDirection: "column", gap: 1 }}>
      <span style={{ fontSize: "1rem", fontWeight: 700, color: "hsl(var(--text))" }}>{value}</span>
      <span style={{ fontSize: ".68rem", color: "hsl(var(--text-faint))", textTransform: "uppercase", letterSpacing: ".06em" }}>{label}</span>
    </div>
  );
}
