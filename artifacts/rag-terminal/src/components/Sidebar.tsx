import { useEffect, useState } from "react";
import { useAppStore } from "../store/appStore";
import {
  fetchProjects, createProject, deleteProject,
  fetchChats, createChat, deleteChat,
} from "../lib/api";
import {
  FolderOpen, FolderPlus, MessageSquare, Plus, Trash2,
  BookOpen, FileText, Settings, ChevronLeft, Bot, X,
} from "lucide-react";

export function Sidebar() {
  const {
    projects, setProjects,
    currentProjectId, setCurrentProjectId,
    chats, setChats,
    currentChatId, setCurrentChatId,
    currentView, setCurrentView,
    clearMessages, setMessages,
    sidebarOpen, setSidebarOpen,
  } = useAppStore();

  const [newProjectName, setNewProjectName] = useState("");
  const [showNewProject, setShowNewProject] = useState(false);
  const [loadingChats, setLoadingChats] = useState(false);

  // Load projects on mount
  useEffect(() => {
    fetchProjects()
      .then(({ projects: ps }) => {
        setProjects(ps);
        // Auto-select default project if none selected
        if (!currentProjectId && ps.length > 0) {
          const def = ps.find((p) => p.id === "default") ?? ps[0];
          setCurrentProjectId(def.id);
        }
      })
      .catch(() => {});
  }, []);

  // Load chats when project changes
  useEffect(() => {
    if (!currentProjectId) return;
    setLoadingChats(true);
    fetchChats(currentProjectId)
      .then(({ chats: cs }) => setChats(cs))
      .catch(() => {})
      .finally(() => setLoadingChats(false));
  }, [currentProjectId]);

  const handleSelectProject = (id: string) => {
    setCurrentProjectId(id);
    setCurrentChatId(null);
    clearMessages();
    setCurrentView("chat");
  };

  const handleNewChat = async () => {
    if (!currentProjectId) return;
    try {
      const chat = await createChat(currentProjectId);
      const { chats: cs } = await fetchChats(currentProjectId);
      setChats(cs);
      setCurrentChatId(chat.id);
      clearMessages();
      setCurrentView("chat");
    } catch { /* ignore */ }
  };

  const handleSelectChat = (chatId: string) => {
    if (chatId === currentChatId) return;
    setCurrentChatId(chatId);
    clearMessages();
    setCurrentView("chat");
    // Messages will be loaded by ChatPage
  };

  const handleDeleteChat = async (e: React.MouseEvent, chatId: string) => {
    e.stopPropagation();
    if (!currentProjectId) return;
    await deleteChat(currentProjectId, chatId).catch(() => {});
    const { chats: cs } = await fetchChats(currentProjectId);
    setChats(cs);
    if (chatId === currentChatId) {
      setCurrentChatId(null);
      clearMessages();
    }
  };

  const handleCreateProject = async () => {
    if (!newProjectName.trim()) return;
    await createProject(newProjectName.trim());
    const { projects: ps } = await fetchProjects();
    setProjects(ps);
    const newP = ps.find((p) => p.name === newProjectName.trim());
    if (newP) setCurrentProjectId(newP.id);
    setNewProjectName("");
    setShowNewProject(false);
  };

  const handleDeleteProject = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (id === "default") return;
    if (!confirm("Delete this project and all its data?")) return;
    await deleteProject(id).catch(() => {});
    const { projects: ps } = await fetchProjects();
    setProjects(ps);
    if (id === currentProjectId) {
      const def = ps.find((p) => p.id === "default") ?? ps[0];
      if (def) setCurrentProjectId(def.id);
    }
  };

  const relativeTime = (iso: string) => {
    const diff = Date.now() - new Date(iso).getTime();
    const m = Math.floor(diff / 60000);
    if (m < 1) return "just now";
    if (m < 60) return `${m}m ago`;
    const h = Math.floor(m / 60);
    if (h < 24) return `${h}h ago`;
    return `${Math.floor(h / 24)}d ago`;
  };

  if (!sidebarOpen) {
    return (
      <button
        onClick={() => setSidebarOpen(true)}
        style={{
          position: "absolute", left: 8, top: 58, zIndex: 40,
          background: "hsl(var(--bg-surface))",
          border: "1px solid hsl(var(--border))",
          borderRadius: 8, padding: "6px 7px",
          cursor: "pointer", color: "hsl(var(--text-muted))",
          display: "flex",
        }}
      >
        <FolderOpen size={15} />
      </button>
    );
  }

  const projectChats = chats.filter((c) => c.project_id === currentProjectId);

  return (
    <aside className="sidebar">
      {/* Header */}
      <div style={{ padding: "12px 10px 6px", display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: "1px solid hsl(var(--border-subtle))" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <Bot size={15} style={{ color: "hsl(var(--primary))" }} />
          <span style={{ fontSize: ".82rem", fontWeight: 700, color: "hsl(var(--text))" }}>RAG Terminal</span>
        </div>
        <button className="btn-icon" onClick={() => setSidebarOpen(false)}>
          <ChevronLeft size={14} />
        </button>
      </div>

      {/* Projects list */}
      <div style={{ padding: "6px 6px 0" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingRight: 4 }}>
          <span className="section-label" style={{ padding: "0 4px" }}>Projects</span>
          <button className="btn-icon" title="New project" onClick={() => setShowNewProject((v) => !v)}>
            <FolderPlus size={13} />
          </button>
        </div>

        {showNewProject && (
          <div style={{ padding: "4px 2px 6px", display: "flex", gap: 4 }}>
            <input
              className="input-base"
              style={{ fontSize: ".78rem", padding: "5px 8px" }}
              placeholder="Project name…"
              value={newProjectName}
              onChange={(e) => setNewProjectName(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") void handleCreateProject(); if (e.key === "Escape") setShowNewProject(false); }}
              autoFocus
            />
            <button className="btn-primary" style={{ padding: "5px 9px", borderRadius: 7, fontSize: ".75rem" }} onClick={() => void handleCreateProject()}>+</button>
          </div>
        )}

        <div style={{ display: "flex", flexDirection: "column", gap: 1 }}>
          {projects.map((p) => (
            <div
              key={p.id}
              className={`nav-item ${p.id === currentProjectId ? "active" : ""}`}
              onClick={() => handleSelectProject(p.id)}
              style={{ justifyContent: "space-between", padding: "6px 8px" }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
                <FolderOpen size={13} style={{ flexShrink: 0 }} />
                <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.name}</span>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
                {p.chat_count !== undefined && (
                  <span style={{ fontSize: ".66rem", color: "hsl(var(--text-faint))", background: "hsl(var(--bg-hover))", borderRadius: 999, padding: "1px 5px" }}>
                    {p.chat_count}
                  </span>
                )}
                {p.id !== "default" && (
                  <button
                    className="btn-icon"
                    style={{ padding: 2, opacity: 0 }}
                    onMouseEnter={(e) => { e.currentTarget.style.opacity = "1"; }}
                    onMouseLeave={(e) => { e.currentTarget.style.opacity = "0"; }}
                    onClick={(e) => void handleDeleteProject(e, p.id)}
                    title="Delete project"
                  >
                    <X size={11} />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Divider */}
      <div style={{ height: 1, background: "hsl(var(--border-subtle))", margin: "8px 10px" }} />

      {/* Chats section */}
      <div style={{ flex: 1, overflowY: "auto", padding: "0 6px" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingRight: 4 }}>
          <span className="section-label" style={{ padding: "0 4px" }}>Chats</span>
          <button className="btn-icon" title="New chat" onClick={() => void handleNewChat()}>
            <Plus size={13} />
          </button>
        </div>

        {loadingChats ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 4, padding: "4px 2px" }}>
            {[1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ height: 34, borderRadius: 8 }} />)}
          </div>
        ) : projectChats.length === 0 ? (
          <div style={{ padding: "16px 8px", textAlign: "center", fontSize: ".78rem", color: "hsl(var(--text-faint))" }}>
            No chats yet.
            <br />
            <button
              className="btn-ghost"
              style={{ marginTop: 8, fontSize: ".78rem" }}
              onClick={() => void handleNewChat()}
            >
              + New chat
            </button>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 1 }}>
            {projectChats.map((chat) => (
              <div
                key={chat.id}
                className={`nav-item ${chat.id === currentChatId ? "active" : ""}`}
                onClick={() => handleSelectChat(chat.id)}
                style={{ flexDirection: "column", alignItems: "flex-start", padding: "7px 8px", gap: 2 }}
              >
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", width: "100%" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 5, minWidth: 0 }}>
                    <MessageSquare size={11} style={{ flexShrink: 0, marginTop: 1 }} />
                    <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontSize: ".82rem" }}>
                      {chat.title}
                    </span>
                  </div>
                  <button
                    className="btn-icon"
                    style={{ padding: 2, opacity: 0, flexShrink: 0 }}
                    onMouseEnter={(e) => { e.currentTarget.style.opacity = "1"; }}
                    onMouseLeave={(e) => { e.currentTarget.style.opacity = "0"; }}
                    onClick={(e) => void handleDeleteChat(e, chat.id)}
                    title="Delete chat"
                  >
                    <Trash2 size={10} />
                  </button>
                </div>
                <span style={{ fontSize: ".68rem", color: "hsl(var(--text-faint))", paddingLeft: 16 }}>
                  {relativeTime(chat.updated_at || chat.created_at)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Divider */}
      <div style={{ height: 1, background: "hsl(var(--border-subtle))", margin: "4px 10px" }} />

      {/* Bottom nav */}
      <div style={{ padding: "4px 6px 8px", display: "flex", flexDirection: "column", gap: 1 }}>
        <div
          className={`nav-item ${currentView === "knowledge" ? "active" : ""}`}
          onClick={() => setCurrentView("knowledge")}
        >
          <FileText size={13} />
          <span>Knowledge</span>
          {currentProjectId && projects.find((p) => p.id === currentProjectId)?.wiki_page_count !== undefined && (
            <span style={{ marginLeft: "auto", fontSize: ".66rem", color: "hsl(var(--text-faint))" }}>
              {projects.find((p) => p.id === currentProjectId)?.wiki_page_count ?? 0} wiki
            </span>
          )}
        </div>
        <div
          className={`nav-item ${currentView === "settings" ? "active" : ""}`}
          onClick={() => setCurrentView("settings")}
        >
          <Settings size={13} />
          <span>Settings</span>
        </div>
      </div>
    </aside>
  );
}
