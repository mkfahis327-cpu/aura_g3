import { useState, useEffect, useCallback } from "react";
import { PanelLeftOpen, SquarePen, Wifi, WifiOff, RefreshCw, Sun, Moon, Monitor } from "lucide-react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import MemoryVault from "./components/MemoryVault";
import PulseCoreView from "./components/PulseCoreView";
import WorldView from "./components/WorldView";
import ModelSelector from "./components/ModelSelector";
import Dropdown from "./components/Dropdown";
import DotMatrixPulse from "./components/DotMatrixPulse";
import VisionWorkspace from "./components/VisionWorkspace";
import SecurityScanner from "./components/SecurityScanner";
import {
  checkBackend,
  getConversations,
  createConversation,
  deleteConversation,
  renameConversation,
  getModels,
} from "./services/api";
import "./App.css";

function App() {
  const [activeTab, setActiveTab] = useState("chat");
  const [themeMode, setThemeMode] = useState(() => {
    try { return localStorage.getItem("aura-theme") || "dark"; }
    catch { return "dark"; }
  });
  const [systemTheme, setSystemTheme] = useState(() =>
    typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"
  );
  const resolvedTheme = themeMode === "system" ? systemTheme : themeMode;

  useEffect(() => {
    try { localStorage.setItem("aura-theme", themeMode); } catch { /* Storage may be unavailable. */ }
    document.documentElement.dataset.theme = resolvedTheme;
    document.documentElement.style.colorScheme = resolvedTheme;
  }, [themeMode, resolvedTheme]);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: light)");
    const update = (event) => setSystemTheme(event.matches ? "light" : "dark");
    setSystemTheme(media.matches ? "light" : "dark");
    media.addEventListener?.("change", update);
    return () => media.removeEventListener?.("change", update);
  }, []);
  const [sidebarOpen, setSidebarOpen] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth > 900 : true
  );
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [activeModel, setActiveModel] = useState("llama3.2:3b");
  const [activeProvider, setActiveProvider] = useState("ollama");
  const [backendOnline, setBackendOnline] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const [initializing, setInitializing] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [previewStore, setPreviewStore] = useState({});

  const refreshConversations = useCallback(async () => {
    const data = await getConversations();
    setConversations(data);
    return data;
  }, []);

  const initialize = useCallback(async () => {
    try {
      const healthy = await checkBackend();
      setBackendOnline(healthy);

      if (healthy) {
        try {
          const modelInfo = await getModels();
          if (modelInfo?.active_model) {
            setActiveModel(modelInfo.active_model);
          }
        } catch {
          // Keep default label
        }

        const data = await getConversations();
        setConversations(data);

        if (data.length > 0) {
          setActiveId((prev) =>
            prev && data.some((c) => c.id === prev) ? prev : data[0].id
          );
        } else {
          const created = await createConversation();
          setActiveId(created.id);
          await refreshConversations();
        }
      } else {
        const previewId = "preview-session-1";
        setConversations([{ id: previewId, title: "AURA Workspace Preview" }]);
        setActiveId((prev) => prev || previewId);
      }
    } catch (error) {
      console.error("AURA initialization fallback:", error);
      const previewId = "preview-session-1";
      setBackendOnline(false);
      setConversations([{ id: previewId, title: "AURA Workspace Preview" }]);
      setActiveId((prev) => prev || previewId);
    } finally {
      setInitializing(false);
      setReconnecting(false);
    }
  }, [refreshConversations]);

  useEffect(() => {
    initialize();
  }, [initialize]);

  async function handleReconnect() {
    setReconnecting(true);
    await initialize();
  }

  async function handleNewConversation() {
    const id = crypto.randomUUID();

    if (!backendOnline) {
      const nextConv = {
        id,
        title: `New Conversation (${conversations.length + 1})`,
      };
      setConversations((prev) => [nextConv, ...prev]);
      setActiveId(id);
      return;
    }

    try {
      const created = await createConversation();
      setActiveId(created.id);
      await refreshConversations();
    } catch (error) {
      console.error("Conversation creation failed:", error);
    }
  }

  async function handleRenameConversation(id, title) {
    if (!backendOnline) {
      setConversations((prev) => prev.map((item) => item.id === id ? { ...item, title } : item));
      return;
    }
    try {
      await renameConversation(id, title);
      await refreshConversations();
    } catch (error) {
      console.error("Conversation rename failed:", error);
      window.alert("Could not rename conversation: " + error.message);
    }
  }

  async function handleDeleteConversation(id) {
    if (!window.confirm("Delete this conversation permanently?")) {
      return;
    }

    if (!backendOnline) {
      const remaining = conversations.filter((item) => item.id !== id);
      if (remaining.length === 0) {
        const freshId = crypto.randomUUID();
        setConversations([{ id: freshId, title: "New Conversation" }]);
        setActiveId(freshId);
      } else {
        setConversations(remaining);
        if (activeId === id) setActiveId(remaining[0].id);
      }
      return;
    }

    try {
      await deleteConversation(id);
      const remaining = conversations.filter((item) => item.id !== id);
      if (activeId === id) {
        if (remaining.length > 0) {
          setActiveId(remaining[0].id);
        } else {
          const created = await createConversation();
          setActiveId(created.id);
        }
      }
      await refreshConversations();
    } catch (error) {
      console.error("Conversation deletion failed:", error);
    }
  }

  function handlePreviewMessagesChange(convId, nextMessages) {
    setPreviewStore((prev) => ({
      ...prev,
      [convId]: nextMessages,
    }));
  }

  if (initializing) {
    return (
      <div className="bw-loading-screen">
        <DotMatrixPulse
          cols={32}
          rows={32}
          gap={3}
          baseRadius={0.5}
          maxRadius={2.5}
          mode="thinking"
          interactive={false}
        />
        <span className="font-mono">INITIALIZING AURA CORE...</span>
      </div>
    );
  }

  return (
    <div className="gpt-shell" data-theme={resolvedTheme}>
      {sidebarOpen && (
        <div
          className="gpt-mobile-backdrop"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <Sidebar
        conversations={conversations}
        activeId={activeId}
        activeTab={activeTab}
        onTabChange={(tab) => {
          setActiveTab(tab);
          if (window.innerWidth <= 900) setSidebarOpen(false);
        }}
        onSelect={(id) => {
          setActiveId(id);
          if (window.innerWidth <= 900) setSidebarOpen(false);
        }}
        onNew={() => {
          handleNewConversation();
          if (window.innerWidth <= 900) setSidebarOpen(false);
        }}
        onDelete={handleDeleteConversation}
        onRename={handleRenameConversation}
        activeModel={activeModel}
        isGenerating={isGenerating}
        backendOnline={backendOnline}
        isOpen={sidebarOpen}
        onToggle={() => setSidebarOpen((prev) => !prev)}
      />

      <div className="gpt-main">
        {/* Minimal ChatGPT-style Top Bar */}
        <header className="gpt-topbar">
          <div className="gpt-topbar-left">
            {!sidebarOpen && (
              <>
                <button
                  type="button"
                  className="gpt-icon-btn"
                  onClick={() => setSidebarOpen(true)}
                  title="Open sidebar"
                  aria-label="Open sidebar"
                >
                  <PanelLeftOpen size={18} />
                </button>

                <button
                  type="button"
                  className="gpt-icon-btn"
                  onClick={() => {
                    handleNewConversation();
                    setActiveTab("chat");
                  }}
                  title="New chat"
                  aria-label="New chat"
                >
                  <SquarePen size={17} />
                </button>
              </>
            )}

            <ModelSelector
              activeModel={activeModel}
              onModelChange={setActiveModel}
              activeProvider={activeProvider}
              onProviderChange={setActiveProvider}
              backendOnline={backendOnline}
            />
          </div>

          <div className="gpt-topbar-right">
            <div className="aura-theme-control" title="Choose appearance">
              {themeMode === "system" ? <Monitor size={15} /> : resolvedTheme === "light" ? <Sun size={15} /> : <Moon size={15} />}
              <Dropdown
                ariaLabel="Theme"
                value={themeMode}
                onChange={setThemeMode}
                className="aura-theme-dropdown"
                options={[
                  { value: "dark", label: "Dark" },
                  { value: "light", label: "Light" },
                  { value: "system", label: "System" },
                ]}
              />
            </div>
            <div className="gpt-top-tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "chat"}
                className={`gpt-top-tab ${activeTab === "chat" ? "is-active" : ""}`}
                onClick={() => setActiveTab("chat")}
              >
                Chat
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "memories"}
                className={`gpt-top-tab ${activeTab === "memories" ? "is-active" : ""}`}
                onClick={() => setActiveTab("memories")}
              >
                Memory
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "security"}
                className={`gpt-top-tab ${activeTab === "security" ? "is-active" : ""}`}
                onClick={() => setActiveTab("security")}
              >
                Security
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "core"}
                className={`gpt-top-tab ${activeTab === "core" ? "is-active" : ""}`}
                onClick={() => setActiveTab("core")}
              >
                Pulse
              </button>
            </div>

            {backendOnline ? (
              <span className="bw-status-pill is-online font-mono">
                <Wifi size={12} />
                <span>Online</span>
              </span>
            ) : (
              <button
                type="button"
                className="bw-status-pill is-offline font-mono gpt-reconnect-btn"
                onClick={handleReconnect}
                disabled={reconnecting}
                title="Retry connecting to FastAPI backend on http://127.0.0.1:8000"
              >
                {reconnecting ? (
                  <RefreshCw size={12} className="bw-spin" />
                ) : (
                  <WifiOff size={12} />
                )}
                <span>{reconnecting ? "Checking..." : "Reconnect"}</span>
              </button>
            )}
          </div>
        </header>

        {/* Main Viewport */}
        {activeTab === "chat" && activeId && (
          <ChatWindow
            key={activeId}
            conversationId={activeId}
            onConversationUpdated={refreshConversations}
            activeModel={activeModel}
            activeProvider={activeProvider}
            backendOnline={backendOnline}
            onGeneratingChange={setIsGenerating}
            previewMessages={previewStore[activeId] || []}
            onPreviewMessagesChange={handlePreviewMessagesChange}
          />
        )}

        {activeTab === "memories" && (
          <div className="gpt-subview-scroll">
            <div className="gpt-subview-inner">
              <MemoryVault backendOnline={backendOnline} />
            </div>
          </div>
        )}

        {activeTab === "security" && <SecurityScanner backendOnline={backendOnline} />}

        {activeTab === "world" && <WorldView backendOnline={backendOnline} />}

        {activeTab === "vision" && <VisionWorkspace backendOnline={backendOnline} />}

        {activeTab === "core" && (
          <div className="gpt-subview-scroll">
            <div className="gpt-subview-inner">
              <PulseCoreView
                activeModel={activeModel}
                onModelChange={setActiveModel}
                backendOnline={backendOnline}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
