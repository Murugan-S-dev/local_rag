import { useEffect, useRef, useState } from "react";
import { useAppStore } from "../store/appStore";
import {
  fetchProjects, createProject, deleteProject, renameProject,
  exportProjectZip, importProjectZip,
  fetchChats, createChat, deleteChat,
} from "../lib/api";
import {
  FolderOpen, FolderPlus, MessageSquare, Plus, Trash2,
  Database, Settings, ChevronLeft, Bot,
  MoreHorizontal, Download, Upload, Pencil, Check,
} from "lucide-react";

export function Sidebar() {
  const {
    projects, setProjects,
    currentProjectId, setCurrentProjectId,
    chats, setChats,
    currentChatId, setCurrentChatId,
    currentView, setCurrentView,
    clearMessages,
    sidebarOpen, setSidebarOpen,
  } = useAppStore();

  const [newProjectName, setNewProjectName] = useState("");
  const [showNewProject, setShowNewProject] = useState(false);
  const [loadingChats, setLoadingChats] = useState(false);
  const [projectMenu, setProjectMenu] = useState<string | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameVal, setRenameVal] = useState("");
  const menuRef = useRef<HTMLDivElement>(null);
  const importRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!projectMenu) return;
    const handler = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setProjectMenu(null);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [projectMenu]);

  useEffect(() => {
    fetchProjects()
      .then(({ projects: ps }) => {
        setProjects(ps);
        if (!currentProjectId && ps.length > 0) {
          const def = ps.find((p) => p.id === "default") ?? ps[0];
          setCurrentProjectId(def.id);
        }
      })
      .catch(() => {});
  }, []);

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
    if (currentView === "knowledge") setCurrentView("chat");
    else if (currentView !== "settings") setCurrentView("chat");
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
  };

  const handleDeleteChat = async (e: React.MouseEvent, chatId: string) => {
    e.stopPropagation();
    if (!currentProjectId) return;
    await deleteChat(currentProjectId, chatId).catch(() => {});
    const { chats: cs } = await fetchChats(currentProjectId);
    setChats(cs);
    if (chatId === currentChatId) { setCurrentChatId(null); clearMessages(); }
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

  const handleDeleteProject = async (id: string) => {
    setProjectMenu(null);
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

  const handleStartRename = (id: string, currentName: string) => {
    setProjectMenu(null);
    setRenamingId(id);
    setRenameVal(currentName);
  };

  const handleConfirmRename = async () => {
    if (!renamingId || !renameVal.trim()) { setRenamingId(null); return; }
    await renameProject(renamingId, renameVal.trim()).catch(() => {});
    const { projects: ps } = await fetchProjects();
    setProjects(ps);
    setRenamingId(null);
  };

  const handleExport = async (id: string, name: string) => {
    setProjectMenu(null);
    await exportProjectZip(id, name).catch((err) => alert(`Export failed: ${err instanceof Error ? err.message : String(err)}`));
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const { project } = await importProjectZip(file);
      const { projects: ps } = await fetchProjects();
      setProjects(ps);
      setCurrentProjectId(project.id);
    } catch (err) {
      alert(`Import failed: ${err instanceof Error ? err.message : String(err)}`);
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
          background: "hsl(var(--bg-surface))", border: "1px solid hsl(var(--border))",
          borderRadius: 8, padding: "6px 7px", cursor: "pointer",
          color: "hsl(var(--text-muted))", display: "flex",
        }}
      >
        <FolderOpen size={15} />
      </button>
    );
  }

  const projectChats = chats.filter((c) => c.project_id === currentProjectId);

  return (
    <aside className="sidebar">
      <input ref={importRef} type="file" accept=".zip" style={{ display: "none" }} onChange={handleImportFile} />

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

      {/* Projects */}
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
            <div key={p.id}>
              {/* Project row */}
              <div
                className={`nav-item ${p.id === currentProjectId && currentView !== "knowledge" ? "active" : ""}`}
                onClick={() => handleSelectProject(p.id)}
                style={{ justifyContent: "space-between", padding: "6px 8px" }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0, flex: 1 }}>
                  <FolderOpen size={13} style={{ flexShrink: 0, color: p.id === currentProjectId ? "hsl(var(--primary))" : undefined }} />
                  {renamingId === p.id ? (
                    <input
                      className="input-base"
                      style={{ fontSize: ".78rem", padding: "2px 6px", height: 22, flex: 1 }}
                      value={renameVal}
                      onChange={(e) => setRenameVal(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") { e.stopPropagation(); void handleConfirmRename(); }
                        if (e.key === "Escape") setRenamingId(null);
                      }}
                      onClick={(e) => e.stopPropagation()}
                      autoFocus
                    />
                  ) : (
                    <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.name}</span>
                  )}
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: 2, flexShrink: 0 }}>
                  {renamingId === p.id ? (
                    <button className="btn-icon" style={{ padding: 2 }}
                      onClick={(e) => { e.stopPropagation(); void handleConfirmRename(); }}>
                      <Check size={11} />
                    </button>
                  ) : (
                    <div style={{ position: "relative" }}>
                      <button
                        className="btn-icon"
                        style={{ padding: 2 }}
                        onClick={(e) => { e.stopPropagation(); setProjectMenu(projectMenu === p.id ? null : p.id); }}
                        title="Project options"
                      >
                        <MoreHorizontal size={12} />
                      </button>

                      {projectMenu === p.id && (
                        <div
                          ref={menuRef}
                          style={{
                            position: "absolute", right: 0, top: "100%", zIndex: 60,
                            background: "hsl(var(--bg-surface))",
                            border: "1px solid hsl(var(--border))",
                            borderRadius: 10, boxShadow: "var(--shadow)",
                            padding: 4, minWidth: 148,
                          }}
                          onClick={(e) => e.stopPropagation()}
                        >
                          {[
                            { icon: <Pencil size={12} />,  label: "Rename",         action: () => handleStartRename(p.id, p.name), danger: false },
                            { icon: <Download size={12} />, label: "Export",         action: () => void handleExport(p.id, p.name), danger: false },
                            { icon: <Upload size={12} />,   label: "Import Project", action: () => { setProjectMenu(null); importRef.current?.click(); }, danger: false },
                            ...(p.id !== "default"
                              ? [{ icon: <Trash2 size={12} />, label: "Delete", action: () => void handleDeleteProject(p.id), danger: true }]
                              : []),
                          ].map((item) => (
                            <button
                              key={item.label}
                              onClick={item.action}
                              style={{
                                display: "flex", alignItems: "center", gap: 7,
                                width: "100%", padding: "7px 10px",
                                background: "transparent", border: "none", borderRadius: 7,
                                cursor: "pointer", fontSize: ".8rem",
                                color: item.danger ? "#ef4444" : "hsl(var(--text-muted))",
                                textAlign: "left",
                              }}
                              onMouseEnter={(e) => { e.currentTarget.style.background = "hsl(var(--bg-elevated))"; }}
                              onMouseLeave={(e) => { e.currentTarget.style.background = "transparent"; }}
                            >
                              {item.icon} {item.label}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>

              {/* Data Source sub-item (shown only for selected project) */}
              {p.id === currentProjectId && (
                <div
                  className={`nav-item ${currentView === "knowledge" ? "active" : ""}`}
                  onClick={() => setCurrentView("knowledge")}
                  style={{ padding: "5px 8px 5px 26px", marginTop: 1 }}
                >
                  <Database size={12} style={{ flexShrink: 0 }} />
                  <span style={{ fontSize: ".79rem" }}>Data Source</span>
                  {(() => {
                    const chunks = projects.find((pr) => pr.id === p.id)?.doc_chunks ?? 0;
                    return chunks > 0
                      ? <span style={{ marginLeft: "auto", fontSize: ".64rem", color: "hsl(var(--text-faint))" }}>{chunks} chunks</span>
                      : null;
                  })()}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div style={{ height: 1, background: "hsl(var(--border-subtle))", margin: "8px 10px" }} />

      {/* Chats */}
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
            <button className="btn-ghost" style={{ marginTop: 8, fontSize: ".78rem" }} onClick={() => void handleNewChat()}>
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

      <div style={{ height: 1, background: "hsl(var(--border-subtle))", margin: "4px 10px" }} />

      {/* Bottom nav */}
      <div style={{ padding: "4px 6px 8px" }}>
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
