import { useEffect } from "react";
import { useAppStore } from "../store/appStore";
import {
  fetchSessions,
  deleteSessionApi,
  loadSession as apiLoadSession,
} from "../lib/api";
import {
  MessageSquare, FolderOpen, BookOpen, BarChart2, Settings,
  PlusCircle, Save, Trash2, X, History,
} from "lucide-react";

type Page = "chat" | "documents" | "wiki" | "settings" | "analytics";

const NAV: { key: Page; label: string; icon: React.ElementType }[] = [
  { key: "chat",      label: "Chat",      icon: MessageSquare },
  { key: "documents", label: "Documents", icon: FolderOpen },
  { key: "wiki",      label: "Wiki",      icon: BookOpen },
  { key: "analytics", label: "Analytics", icon: BarChart2 },
  { key: "settings",  label: "Settings",  icon: Settings },
];

export function Sidebar() {
  const {
    page, setPage,
    sessions, setSessions,
    sessionId,
    messages, setMessages,
    newSession, triggerSave, clearChat,
    sidebarOpen, setSidebarOpen,
    addMessage,
  } = useAppStore();

  useEffect(() => {
    fetchSessions().then((r) => setSessions(r.sessions)).catch(() => {});
  }, [setSessions, sessionId]);

  const loadOldSession = async (sid: string) => {
    try {
      const data = await apiLoadSession(sid);
      setMessages(data.messages ?? []);
      setPage("chat");
    } catch (e) {
      console.error(e);
    }
  };

  const delSession = async (sid: string) => {
    await deleteSessionApi(sid);
    setSessions(sessions.filter((s) => s.session_id !== sid));
  };

  if (!sidebarOpen) {
    return (
      <button
        onClick={() => setSidebarOpen(true)}
        className="flex items-center justify-center w-8 bg-sidebar border-r border-border hover:bg-muted transition-colors"
        title="Open sidebar"
      >
        <span className="text-muted-foreground text-xs rotate-90">▶</span>
      </button>
    );
  }

  return (
    <aside className="w-48 flex-shrink-0 bg-sidebar border-r border-border flex flex-col overflow-hidden">
      {/* Close button */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-border">
        <span className="text-[9px] font-bold text-muted-foreground uppercase tracking-widest">Menu</span>
        <button onClick={() => setSidebarOpen(false)} className="text-muted-foreground hover:text-foreground">
          <X className="w-3 h-3" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="px-2 pt-2 pb-1">
        {NAV.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            onClick={() => setPage(key)}
            className={`nav-item w-full ${page === key ? "active" : ""}`}
          >
            <Icon className="w-3.5 h-3.5 flex-shrink-0" />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="border-t border-border mx-2 my-1" />

      {/* Session controls */}
      <div className="px-2 pb-1">
        <p className="text-[9px] font-bold text-muted-foreground uppercase tracking-widest px-1 mb-1">Session</p>
        <button
          onClick={newSession}
          className="nav-item w-full"
        >
          <PlusCircle className="w-3.5 h-3.5 text-primary" />
          <span className="text-primary">New</span>
        </button>
        <button
          onClick={triggerSave}
          className="nav-item w-full"
        >
          <Save className="w-3.5 h-3.5" />
          <span>Save</span>
        </button>
        <button
          onClick={clearChat}
          className="nav-item w-full"
        >
          <Trash2 className="w-3.5 h-3.5" />
          <span>Clear</span>
        </button>
      </div>

      <div className="border-t border-border mx-2 my-1" />

      {/* Recent sessions */}
      <div className="flex-1 overflow-y-auto px-2">
        <p className="text-[9px] font-bold text-muted-foreground uppercase tracking-widest px-1 mb-1 flex items-center gap-1">
          <History className="w-3 h-3" /> History
        </p>
        {sessions.length === 0 && (
          <p className="text-[10px] text-muted-foreground px-1 py-1">No saved sessions</p>
        )}
        {sessions.slice(0, 12).map((s) => (
          <div key={s.session_id} className="group flex items-center gap-1 rounded hover:bg-muted px-1 py-0.5 cursor-pointer"
               onClick={() => loadOldSession(s.session_id)}>
            <div className="flex-1 min-w-0">
              <p className="text-[10px] text-muted-foreground group-hover:text-foreground truncate transition-colors">
                {s.preview}
              </p>
              <p className="text-[9px] text-muted-foreground/60">{s.updated_at.slice(0, 10)}</p>
            </div>
            <button
              onClick={(e) => { e.stopPropagation(); delSession(s.session_id); }}
              className="opacity-0 group-hover:opacity-100 text-muted-foreground hover:text-destructive transition-all"
            >
              <Trash2 className="w-3 h-3" />
            </button>
          </div>
        ))}
      </div>

      {/* Footer */}
      <div className="px-3 py-2 border-t border-border">
        <p className="text-[9px] text-muted-foreground/50 truncate">
          ID: {sessionId.slice(-10)}
        </p>
      </div>
    </aside>
  );
}
