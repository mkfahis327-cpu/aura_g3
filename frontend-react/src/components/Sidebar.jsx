import { useState } from "react";
import {
  MessageSquare,
  SquarePen,
  Trash2,
  Pencil,
  Search,
  Database,
  Activity,
  Globe,
  Camera,
  PanelLeftClose,
} from "lucide-react";
import DotMatrixPulse from "./DotMatrixPulse";

function Sidebar({
  conversations,
  activeId,
  activeTab,
  onTabChange,
  onSelect,
  onNew,
  onDelete,
  onRename,
  activeModel,
  isGenerating,
  backendOnline,
  isOpen,
  onToggle,
}) {
  const [query, setQuery] = useState("");

  const filtered = conversations.filter((item) =>
    (item.title || "New Conversation")
      .toLowerCase()
      .includes(query.trim().toLowerCase())
  );

  function handleSelectConversation(id) {
    onSelect(id);
    if (activeTab !== "chat") {
      onTabChange("chat");
    }
  }

  return (
    <aside className={`gpt-sidebar ${isOpen ? "is-open" : "is-collapsed"}`}>
      <div className="gpt-sidebar-top">
        <div className="gpt-brand-lockup">
          <div className="gpt-brand-mark">
            <img src="/aura-mark.svg" alt="" width="22" height="22" />
          </div>
          <span className="gpt-brand-name">AURA</span>
          <span className="gpt-brand-tag font-mono">LOCAL</span>
        </div>

        <button
          type="button"
          className="gpt-icon-btn"
          onClick={onToggle}
          title="Collapse sidebar"
          aria-label="Collapse sidebar"
        >
          <PanelLeftClose size={17} />
        </button>
      </div>

      <button
        type="button"
        className="gpt-new-chat-btn"
        onClick={() => {
          onNew();
          if (activeTab !== "chat") onTabChange("chat");
        }}
      >
        <SquarePen size={15} />
        <span>New chat</span>
      </button>

      <div className="gpt-search-wrap">
        <Search size={13} />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search chats..."
          aria-label="Search chats"
        />
      </div>

      <div className="gpt-list-label">
        <span>Your chats</span>
        <span className="font-mono">{filtered.length}</span>
      </div>

      <nav className="gpt-chat-list" aria-label="Conversation history">
        {filtered.length === 0 ? (
          <div className="gpt-empty-chats">No conversations found</div>
        ) : (
          filtered.map((conversation) => {
            const isSelected = activeTab === "chat" && activeId === conversation.id;
            return (
              <div
                key={conversation.id}
                className={`gpt-chat-item ${isSelected ? "is-selected" : ""}`}
              >
                <button
                  type="button"
                  className="gpt-chat-select"
                  onClick={() => handleSelectConversation(conversation.id)}
                  title={conversation.title || "New Conversation"}
                >
                  <MessageSquare size={14} className="gpt-chat-icon" />
                  <span>{conversation.title || "New Conversation"}</span>
                </button>

                <button
                  type="button"
                  className="gpt-chat-delete gpt-chat-rename"
                  onClick={() => {
                    const nextTitle = window.prompt("Rename conversation", conversation.title || "New conversation");
                    if (nextTitle !== null && nextTitle.trim()) onRename(conversation.id, nextTitle.trim());
                  }}
                  title="Rename chat"
                  aria-label={`Rename ${conversation.title || "conversation"}`}
                >
                  <Pencil size={13} />
                </button>

                <button
                  type="button"
                  className="gpt-chat-delete"
                  onClick={() => onDelete(conversation.id)}
                  title="Delete chat"
                  aria-label={`Delete ${conversation.title}`}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            );
          })
        )}
      </nav>

      <div className="gpt-sidebar-footer">
        <div className="gpt-nav-links">
          <button
            type="button"
            className={`gpt-nav-link ${activeTab === "chat" ? "is-active" : ""}`}
            onClick={() => onTabChange("chat")}
          >
            <MessageSquare size={15} />
            <span>Workspace</span>
          </button>

          <button
            type="button"
            className={`gpt-nav-link ${activeTab === "memories" ? "is-active" : ""}`}
            onClick={() => onTabChange("memories")}
          >
            <Database size={15} />
            <span>Memory Vault</span>
          </button>

          <button
            type="button"
            className={`gpt-nav-link ${activeTab === "vision" ? "is-active" : ""}`}
            onClick={() => onTabChange("vision")}
          >
            <Camera size={15} />
            <span>Vision</span>
          </button>

          <button
            type="button"
            className={`gpt-nav-link ${activeTab === "world" ? "is-active" : ""}`}
            onClick={() => onTabChange("world")}
          >
            <Globe size={15} />
            <span>3D World</span>
          </button>

          <button
            type="button"
            className={`gpt-nav-link ${activeTab === "core" ? "is-active" : ""}`}
            onClick={() => onTabChange("core")}
          >
            <Activity size={15} />
            <span>Pulse &amp; Models</span>
          </button>
        </div>

        <div className="gpt-core-status">
          <div className="gpt-core-orb">
            <DotMatrixPulse
              cols={16}
              rows={16}
              gap={2}
              baseRadius={0.5}
              maxRadius={2.5}
              ringWidth={0.15}
              mode={isGenerating ? "streaming" : "idle"}
              interactive={false}
            />
          </div>
          <div className="gpt-core-info">
            <strong>AURA CORE</strong>
            <span className="font-mono">{activeModel || "llama3.2:3b"}</span>
            <small>{backendOnline ? "Ollama connected" : "Offline preview"}</small>
          </div>
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;
