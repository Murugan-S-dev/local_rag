import { useState, useCallback, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchDocuments, uploadDocument, deleteDocument,
} from "../lib/api";
import { useAppStore } from "../store/appStore";
import { Upload, Trash2, FileText, AlertCircle, CheckCircle, Loader2 } from "lucide-react";

export function DocumentsPage() {
  const { modelId } = useAppStore();
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["documents"],
    queryFn: fetchDocuments,
    refetchInterval: 8000,
  });

  const deleteMut = useMutation({
    mutationFn: (filename: string) => deleteDocument(filename),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }),
  });

  const docs = data?.documents ?? [];
  const totalChunks = data?.stats?.total_chunks ?? 0;

  return (
    <div className="flex-1 overflow-y-auto p-4">
      <div className="max-w-3xl mx-auto space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-sm font-bold text-foreground tracking-widest uppercase">Documents</h1>
            <p className="text-xs text-muted-foreground mt-0.5">
              {docs.length} files · {totalChunks.toLocaleString()} chunks in vector DB
            </p>
          </div>
        </div>

        {/* Upload zone */}
        <UploadZone modelId={modelId} onDone={() => qc.invalidateQueries({ queryKey: ["documents"] })} />

        {/* Document list */}
        <section>
          <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-2">
            Indexed Documents
          </p>

          {isLoading ? (
            <LoadingRow />
          ) : docs.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="space-y-1">
              {docs.map((doc) => (
                <div
                  key={doc.filename}
                  className="flex items-center gap-3 px-3 py-2 rounded border border-border bg-card/50
                             hover:border-border/80 transition-colors group"
                >
                  <FileText className="w-3.5 h-3.5 text-muted-foreground flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs text-foreground truncate font-medium">{doc.filename}</p>
                    <p className="text-[10px] text-muted-foreground">
                      {doc.chunk_count} chunks
                      {doc.file_size_bytes ? ` · ${formatBytes(doc.file_size_bytes)}` : ""}
                      {doc.ingested_at ? ` · ${doc.ingested_at.slice(0, 10)}` : ""}
                    </p>
                  </div>
                  <button
                    onClick={() => deleteMut.mutate(doc.filename)}
                    disabled={deleteMut.isPending}
                    className="opacity-0 group-hover:opacity-100 text-muted-foreground hover:text-destructive
                               transition-all disabled:opacity-30"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

interface UploadState {
  status: "idle" | "uploading" | "done" | "error";
  message: string;
  progress: number;
}

function UploadZone({ modelId, onDone }: { modelId: string; onDone: () => void }) {
  const [state, setState] = useState<UploadState>({ status: "idle", message: "", progress: 0 });
  const [compileWiki, setCompileWiki] = useState(true);
  const [chunkSize, setChunkSize] = useState(1000);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const processFiles = async (files: File[]) => {
    if (!files.length) return;
    setState({ status: "uploading", message: `Uploading ${files.length} file(s)…`, progress: 10 });
    const results: string[] = [];

    for (let i = 0; i < files.length; i++) {
      const f = files[i];
      setState({ status: "uploading", message: `Processing ${f.name}…`, progress: 20 + (i / files.length) * 70 });
      try {
        const r = await uploadDocument(f, compileWiki, modelId, chunkSize, 200);
        results.push(`✓ ${r.filename} (${r.num_chunks} chunks${r.wiki_pages_compiled ? `, ${r.wiki_pages_compiled} wiki pages` : ""})`);
      } catch (e: unknown) {
        results.push(`✗ ${f.name}: ${e instanceof Error ? e.message : String(e)}`);
      }
    }
    setState({ status: "done", message: results.join("\n"), progress: 100 });
    onDone();
    setTimeout(() => setState({ status: "idle", message: "", progress: 0 }), 6000);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    processFiles(Array.from(e.dataTransfer.files));
  };

  return (
    <section className="space-y-2">
      <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest">Upload</p>

      {/* Options */}
      <div className="flex items-center gap-4 text-xs text-muted-foreground">
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={compileWiki}
            onChange={(e) => setCompileWiki(e.target.checked)}
            className="accent-primary w-3 h-3"
          />
          Compile LLM wiki
        </label>
        <label className="flex items-center gap-1.5">
          Chunk:
          <input
            type="number"
            value={chunkSize}
            onChange={(e) => setChunkSize(Number(e.target.value))}
            className="w-16 bg-muted border border-border rounded px-1.5 py-0.5 text-xs text-foreground outline-none
                       focus:border-primary/50"
            min={200}
            max={3000}
            step={100}
          />
        </label>
      </div>

      {/* Drop zone */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onClick={() => inputRef.current?.click()}
        className={`border border-dashed rounded p-6 text-center cursor-pointer transition-colors duration-150
                    ${dragOver ? "border-primary bg-primary/5" : "border-border hover:border-primary/40 hover:bg-muted/20"}`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.pptx,.xlsx,.txt,.md,.jpg,.jpeg,.png"
          className="hidden"
          onChange={(e) => processFiles(Array.from(e.target.files ?? []))}
        />
        <Upload className="w-5 h-5 text-muted-foreground mx-auto mb-2" />
        <p className="text-xs text-muted-foreground">
          Drop files here or <span className="text-primary">click to browse</span>
        </p>
        <p className="text-[10px] text-muted-foreground/50 mt-1">
          PDF · DOCX · PPTX · XLSX · TXT · MD · JPG · PNG
        </p>
      </div>

      {/* Progress / result */}
      {state.status !== "idle" && (
        <div className={`rounded border p-3 text-xs font-mono ${
          state.status === "error" ? "border-destructive/30 bg-destructive/5 text-destructive"
          : state.status === "done" ? "border-primary/30 bg-primary/5 text-primary"
          : "border-border bg-muted/20 text-foreground"
        }`}>
          {state.status === "uploading" && (
            <div className="mb-2">
              <div className="prog-bar w-full mb-1">
                <div className="prog-bar-fill" style={{ width: `${state.progress}%` }} />
              </div>
            </div>
          )}
          <div className="flex items-start gap-2">
            {state.status === "uploading" && <Loader2 className="w-3 h-3 animate-spin flex-shrink-0 mt-0.5" />}
            {state.status === "done" && <CheckCircle className="w-3 h-3 flex-shrink-0 mt-0.5" />}
            {state.status === "error" && <AlertCircle className="w-3 h-3 flex-shrink-0 mt-0.5" />}
            <pre className="whitespace-pre-wrap text-[11px]">{state.message}</pre>
          </div>
        </div>
      )}
    </section>
  );
}

function LoadingRow() {
  return (
    <div className="flex items-center gap-2 py-4 text-xs text-muted-foreground">
      <Loader2 className="w-3.5 h-3.5 animate-spin" />
      Loading documents…
    </div>
  );
}

function EmptyState() {
  return (
    <div className="border border-dashed border-border/50 rounded p-6 text-center">
      <FileText className="w-6 h-6 text-muted-foreground/40 mx-auto mb-2" />
      <p className="text-xs text-muted-foreground">No documents yet. Upload files above.</p>
      <p className="text-[10px] text-muted-foreground/50 mt-1">
        Supports PDF, DOCX, PPTX, XLSX, TXT, Markdown, and images (OCR).
      </p>
    </div>
  );
}

function formatBytes(b: number): string {
  if (b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / (1024 * 1024)).toFixed(1)} MB`;
}
