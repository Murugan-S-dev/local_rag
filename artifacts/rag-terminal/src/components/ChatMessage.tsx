import { useState } from "react";
import type { ChatMessage as Msg } from "../lib/types";
import { Copy, Check, ChevronDown, ChevronUp, Bot, User } from "lucide-react";

interface Props {
  msg: Msg;
}

export function ChatMessageBlock({ msg }: Props) {
  const [copied, setCopied] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);

  const copy = () => {
    void navigator.clipboard.writeText(msg.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  if (msg.role === "system") return null;

  const isUser = msg.role === "user";

  return (
    <div
      style={{
        display: "flex",
        flexDirection: isUser ? "row-reverse" : "row",
        gap: 10,
        alignItems: "flex-start",
        padding: "4px 0",
      }}
    >
      {/* Avatar */}
      <div
        style={{
          width: 30, height: 30,
          borderRadius: "50%",
          flexShrink: 0,
          display: "flex", alignItems: "center", justifyContent: "center",
          background: isUser ? "hsl(var(--user-bubble))" : "hsl(var(--bg-elevated))",
          border: `1px solid ${isUser ? "hsl(var(--user-bubble-border))" : "hsl(var(--border-subtle))"}`,
          marginTop: 2,
        }}
      >
        {isUser
          ? <User size={14} style={{ color: "hsl(var(--primary))" }} />
          : <Bot size={14} style={{ color: "hsl(var(--primary))" }} />}
      </div>

      {/* Bubble + actions */}
      <div style={{ display: "flex", flexDirection: "column", gap: 4, maxWidth: "82%", alignItems: isUser ? "flex-end" : "flex-start" }}>
        <div className={isUser ? "bubble-user" : "bubble-ai"}>
          {isUser ? (
            <span style={{ fontSize: ".9rem", lineHeight: 1.55, whiteSpace: "pre-wrap" }}>{msg.content}</span>
          ) : (
            <div
              className={`prose-chat${msg.isStreaming ? " streaming-cursor" : ""}`}
              dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }}
            />
          )}
          {msg.error && (
            <div style={{ marginTop: 6, fontSize: ".8rem", color: "#ef4444", fontStyle: "italic" }}>
              ⚠ Error — check your API key or model availability.
            </div>
          )}
        </div>

        {/* Actions row */}
        {!isUser && !msg.isStreaming && (
          <div style={{ display: "flex", alignItems: "center", gap: 6, paddingLeft: 4 }}>
            <button
              className="btn-icon"
              style={{ padding: "2px 4px", fontSize: ".68rem", color: "hsl(var(--text-faint))", gap: 3, display: "flex", alignItems: "center" }}
              onClick={copy}
              title="Copy"
            >
              {copied ? <Check size={11} style={{ color: "#22c55e" }} /> : <Copy size={11} />}
            </button>
            {msg.sources && msg.sources.length > 0 && (
              <button
                className="btn-icon"
                style={{ padding: "2px 6px", fontSize: ".68rem", color: "hsl(var(--text-faint))", gap: 3, display: "flex", alignItems: "center", borderRadius: 6 }}
                onClick={() => setSourcesOpen((o) => !o)}
              >
                {sourcesOpen ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
                <span style={{ fontSize: ".68rem" }}>{msg.sources.length} source{msg.sources.length !== 1 ? "s" : ""}</span>
              </button>
            )}
            {msg.timestamp && (
              <span style={{ fontSize: ".65rem", color: "hsl(var(--text-faint))" }}>
                {new Date(msg.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
              </span>
            )}
          </div>
        )}

        {/* Sources */}
        {sourcesOpen && msg.sources && msg.sources.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 4, paddingLeft: 4 }}>
            {msg.sources.map((s, i) => (
              <span key={i} className="source-chip" title={`Score: ${s.score?.toFixed(2) ?? "—"}`}>
                {s.name ?? s.title ?? `Source ${i + 1}`}
                {s.page ? ` p.${s.page}` : ""}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/* Very minimal Markdown renderer — avoids adding a heavy dependency */
function renderMarkdown(raw: string): string {
  let s = raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  // Code blocks
  s = s.replace(/```[\w]*\n([\s\S]*?)```/g, (_, code) => `<pre><code>${code.trimEnd()}</code></pre>`);
  s = s.replace(/`([^`\n]+)`/g, "<code>$1</code>");

  // Headers
  s = s.replace(/^### (.+)$/gm, "<h3>$1</h3>");
  s = s.replace(/^## (.+)$/gm, "<h2>$1</h2>");
  s = s.replace(/^# (.+)$/gm, "<h1>$1</h1>");

  // Bold / italic
  s = s.replace(/\*\*\*(.+?)\*\*\*/g, "<strong><em>$1</em></strong>");
  s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/\*(.+?)\*/g, "<em>$1</em>");

  // Blockquote
  s = s.replace(/^> (.+)$/gm, "<blockquote>$1</blockquote>");

  // Lists
  s = s.replace(/^\s*[-*] (.+)$/gm, "<li>$1</li>");
  s = s.replace(/(<li>[\s\S]*?<\/li>)/g, "<ul>$1</ul>");
  s = s.replace(/<\/ul>\s*<ul>/g, "");
  s = s.replace(/^\s*\d+\. (.+)$/gm, "<li>$1</li>");

  // Links
  s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');

  // Paragraphs — split on double newlines
  const paras = s.split(/\n{2,}/);
  s = paras
    .map((p) => {
      const trimmed = p.trim();
      if (/^<(h[1-3]|ul|ol|pre|blockquote|li)/.test(trimmed)) return trimmed;
      if (!trimmed) return "";
      return `<p>${trimmed.replace(/\n/g, "<br />")}</p>`;
    })
    .filter(Boolean)
    .join("\n");

  return s;
}
