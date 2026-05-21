import { useState } from "react";
import { useAppStore } from "../store/appStore";
import type { ChatMessage as Msg, Source } from "../lib/types";
import { ThumbsUp, ThumbsDown, Copy, Check, ChevronDown, ChevronUp } from "lucide-react";

interface Props {
  message: Msg;
  index: number;
}

// Simple markdown to HTML renderer (no deps)
function renderMarkdown(text: string): string {
  return text
    // Code blocks
    .replace(/```(\w*)\n?([\s\S]*?)```/g, '<pre><code class="language-$1">$2</code></pre>')
    // Inline code
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    // Bold
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    // Italic
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    // Headers
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    // Horizontal rule
    .replace(/^---$/gm, '<hr/>')
    // Unordered list items
    .replace(/^[\*\-] (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>(\n|$))+/g, '<ul>$&</ul>')
    // Ordered list items
    .replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
    // Links
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    // Paragraphs (double newline)
    .replace(/\n\n/g, '</p><p>')
    // Single newlines
    .replace(/\n/g, '<br/>')
    // Wrap in paragraph
    .replace(/^(?!<[hup]|<li|<pre|<hr)(.+)/gm, (line) => {
      if (line.startsWith('<')) return line;
      return `<p>${line}</p>`;
    });
}

export function ChatMessageBlock({ message, index }: Props) {
  const { messages, setMessages } = useAppStore();
  const [copied, setCopied] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [feedback, setFeedback] = useState<"positive" | "negative" | null>(null);

  const isUser = message.role === "user";

  const handleCopy = async () => {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const ts = message.timestamp
    ? new Date(message.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : "";

  return (
    <div className={`group py-3 px-1 ${isUser ? "" : ""}`}>
      {/* Header row */}
      <div className="flex items-center gap-2 mb-1.5">
        {isUser ? (
          <span className="text-[10px] font-bold text-primary tracking-widest">~ $</span>
        ) : (
          <span className={`text-[10px] font-semibold tracking-widest ${message.error ? "text-destructive" : "text-muted-foreground"}`}>
            ▶ AI
          </span>
        )}
        {message.mode && (
          <span className="text-[9px] text-muted-foreground uppercase tracking-wider bg-muted px-1 rounded">
            {message.mode}
          </span>
        )}
        {ts && <span className="text-[9px] text-muted-foreground/50">{ts}</span>}
        {message.isStreaming && (
          <span className="inline-block w-1.5 h-1.5 rounded-full dot-green cursor-blink" />
        )}
      </div>

      {/* Content */}
      <div className={`${isUser ? "msg-user" : message.error ? "msg-error" : "msg-assistant"}`}>
        {isUser ? (
          <p className="text-sm text-foreground leading-relaxed whitespace-pre-wrap">{message.content}</p>
        ) : (
          <div
            className="msg-content text-sm text-foreground/90 leading-relaxed"
            dangerouslySetInnerHTML={{ __html: renderMarkdown(message.content) }}
          />
        )}

        {/* Streaming cursor */}
        {message.isStreaming && !isUser && (
          <span className="inline-block w-1.5 h-3 bg-primary cursor-blink ml-0.5 align-text-bottom rounded-sm" />
        )}
      </div>

      {/* Sources */}
      {!isUser && message.sources && message.sources.length > 0 && (
        <div className="mt-2 ml-3">
          <button
            onClick={() => setSourcesOpen(!sourcesOpen)}
            className="flex items-center gap-1 text-[10px] text-muted-foreground hover:text-primary transition-colors"
          >
            {sourcesOpen ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            {message.sources.length} source{message.sources.length !== 1 ? "s" : ""}
          </button>
          {sourcesOpen && (
            <div className="mt-1 flex flex-wrap gap-1">
              {message.sources.map((src, i) => (
                <SourceBadge key={i} source={src} index={i + 1} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Action bar (assistant only, show on hover) */}
      {!isUser && !message.isStreaming && (
        <div className="mt-2 ml-3 flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity duration-150">
          <button
            onClick={handleCopy}
            className="flex items-center gap-1 text-[10px] text-muted-foreground hover:text-primary transition-colors"
          >
            {copied ? <Check className="w-3 h-3 text-primary" /> : <Copy className="w-3 h-3" />}
            {copied ? "Copied" : "Copy"}
          </button>
          <button
            onClick={() => setFeedback("positive")}
            className={`text-[10px] flex items-center gap-1 transition-colors ${
              feedback === "positive" ? "text-primary" : "text-muted-foreground hover:text-primary"
            }`}
          >
            <ThumbsUp className="w-3 h-3" />
          </button>
          <button
            onClick={() => setFeedback("negative")}
            className={`text-[10px] flex items-center gap-1 transition-colors ${
              feedback === "negative" ? "text-destructive" : "text-muted-foreground hover:text-destructive"
            }`}
          >
            <ThumbsDown className="w-3 h-3" />
          </button>
        </div>
      )}
    </div>
  );
}

function SourceBadge({ source, index }: { source: Source; index: number }) {
  const name = source.name || source.title || `Source ${index}`;
  const score = source.score ? ` · ${(source.score * 100).toFixed(0)}%` : "";
  const page = source.page ? ` p.${source.page}` : "";
  return (
    <span className="source-badge">
      [{index}] {String(name).split("/").pop()}{page}{score}
    </span>
  );
}
