import { useEffect, useState } from "react";
import { Database, Plus, Search, Trash2, RefreshCw, Pencil } from "lucide-react";
import { getMemories, searchMemories, createMemory, updateMemory, deleteMemory, getMemorySettings, updateMemorySettings } from "../services/api";

const PREVIEW_MEMORIES = [
  {
    id: "preview-1",
    category: "preference",
    key: "ui_theme",
    content: "Prefers black & white minimalist interfaces with monospace metrics.",
    importance: 9,
    confidence: 0.96,
    source: "manual",
  },
  {
    id: "preview-2",
    category: "project",
    key: "aura_assistant",
    content: "Building AURA local AI assistant using FastAPI, SQLite, and React.",
    importance: 10,
    confidence: 1.0,
    source: "system",
  },
  {
    id: "preview-3",
    category: "fact",
    key: "local_runtime",
    content: "Runs inference locally through Ollama without cloud dependencies.",
    importance: 8,
    confidence: 0.92,
    source: "chat",
  },
];

function MemoryVault({ backendOnline }) {
  const [memories, setMemories] = useState([]);
  const [category, setCategory] = useState("all");
  const [source, setSource] = useState("all");
  const [automaticEnabled, setAutomaticEnabled] = useState(true);
  const [settingsSaving, setSettingsSaving] = useState(false);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Create form state
  const [newCategory, setNewCategory] = useState("fact");
  const [newKey, setNewKey] = useState("");
  const [newContent, setNewContent] = useState("");
  const [newImportance, setNewImportance] = useState(7);
  const [submitting, setSubmitting] = useState(false);

  async function loadList(selectedCategory = category, searchText = query, selectedSource = source) {
    setLoading(true);
    setError("");
    const catParam = selectedCategory === "all" ? null : selectedCategory;

    if (!backendOnline) {
      const filtered = PREVIEW_MEMORIES.filter((m) => {
        const catMatch = !catParam || m.category === catParam;
        const sourceMatch = selectedSource === "all" || m.source === selectedSource;
        const q = searchText.trim().toLowerCase();
        const qMatch =
          !q ||
          m.key.toLowerCase().includes(q) ||
          m.content.toLowerCase().includes(q);
        return catMatch && sourceMatch && qMatch;
      });
      setMemories(filtered);
      setLoading(false);
      return;
    }

    try {
      const data = searchText.trim()
        ? await searchMemories(searchText.trim(), catParam, selectedSource === "all" ? null : selectedSource)
        : await getMemories(catParam, selectedSource === "all" ? null : selectedSource);
      setMemories(data.memories || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadList(category, query, source);
  }, [category, source, backendOnline]);

  useEffect(() => {
    if (!backendOnline) return;
    getMemorySettings()
      .then((settings) => setAutomaticEnabled(settings.automatic_memory_enabled))
      .catch((err) => setError(err.message));
  }, [backendOnline]);

  async function handleAutomaticToggle(event) {
    const enabled = event.target.checked;
    setAutomaticEnabled(enabled);
    setSettingsSaving(true);
    setError("");
    try {
      const settings = await updateMemorySettings({automatic_memory_enabled: enabled});
      setAutomaticEnabled(settings.automatic_memory_enabled);
    } catch (err) {
      setAutomaticEnabled(!enabled);
      setError(err.message);
    } finally {
      setSettingsSaving(false);
    }
  }

  async function handleSearchSubmit(e) {
    e.preventDefault();
    await loadList(category, query);
  }

  async function handleCreate(e) {
    e.preventDefault();
    if (!newKey.trim() || !newContent.trim()) return;

    if (!backendOnline) {
      setMemories((prev) => [
        {
          id: `preview-${Date.now()}`,
          category: newCategory,
          key: newKey.trim(),
          content: newContent.trim(),
          importance: Number(newImportance),
          confidence: 1.0,
          source: "manual",
        },
        ...prev,
      ]);
      setNewKey("");
      setNewContent("");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      await createMemory({
        category: newCategory,
        key: newKey.trim(),
        content: newContent.trim(),
        importance: Number(newImportance),
        confidence: 1.0,
        source: "manual",
      });
      setNewKey("");
      setNewContent("");
      await loadList(category, query);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleEdit(memory) {
    if (!backendOnline) {
      setError("Editing preview memories is unavailable. Connect the AURA backend first.");
      return;
    }
    const key = window.prompt("Memory key", memory.key);
    if (key === null) return;
    const text = window.prompt("Memory content", memory.content);
    if (text === null) return;
    const importanceText = window.prompt("Importance (1-10)", String(memory.importance ?? 5));
    if (importanceText === null) return;
    const importance = Number(importanceText);
    if (!key.trim() || !text.trim() || !Number.isInteger(importance) || importance < 1 || importance > 10) {
      setError("Enter a non-empty key/content and an importance from 1 to 10.");
      return;
    }
    try {
      await updateMemory(memory.id, {key: key.trim(), content: text.trim(), importance});
      await loadList(category, query);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    if (!backendOnline) {
      setMemories((prev) => prev.filter((m) => m.id !== id));
      return;
    }
    try {
      await deleteMemory(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  const totalCount = memories.length;
  const prefCount = memories.filter((m) => m.category === "preference").length;
  const factCount = memories.filter((m) => m.category === "fact").length;
  const projCount = memories.filter((m) => m.category === "project").length;

  return (
    <div className="bw-page-stack animate-fade-in">
      {/* Summary Stat Cards (matching Data Mining Batch Summary Cards) */}
      <div className="bw-stats-grid">
        <div className="bw-stat-card bw-card">
          <span>Visible Memories</span>
          <strong className="font-mono">{totalCount}</strong>
        </div>
        <div className="bw-stat-card bw-card">
          <span>Preferences</span>
          <strong className="font-mono">{prefCount}</strong>
        </div>
        <div className="bw-stat-card bw-card">
          <span>Facts</span>
          <strong className="font-mono">{factCount}</strong>
        </div>
        <div className="bw-stat-card bw-card">
          <span>Projects</span>
          <strong className="font-mono">{projCount}</strong>
        </div>
      </div>

      <div className="bw-card bw-panel">
        <div className="bw-panel-head">
          <div>
            <h2>Automatic Memory Capture</h2>
            <p>Control whether AURA extracts durable memories from new chat messages.</p>
          </div>
          <label className="bw-toggle-label">
            <input type="checkbox" checked={automaticEnabled} disabled={!backendOnline || settingsSaving} onChange={handleAutomaticToggle} />
            {settingsSaving ? "Saving..." : automaticEnabled ? "Enabled" : "Paused"}
          </label>
        </div>
        {!backendOnline && <p>Connect the backend to change automatic memory capture.</p>}
      </div>

      <div className="bw-two-col-grid">
        {/* Left: Add Memory Form */}
        <div className="bw-card bw-panel">
          <div className="bw-panel-head">
            <div>
              <h2>Store Long-Term Memory</h2>
              <p>Persist structured context directly into AURA&apos;s SQLite memory store</p>
            </div>
            <Database size={18} />
          </div>

          <form onSubmit={handleCreate} className="bw-form-stack">
            <div className="bw-field">
              <label>Category</label>
              <div className="bw-seg-group">
                {["preference", "fact", "project"].map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setNewCategory(cat)}
                    className={`bw-seg-btn ${newCategory === cat ? "is-active" : ""}`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            <div className="bw-field">
              <label htmlFor="mem-key">Memory Key</label>
              <input
                id="mem-key"
                type="text"
                value={newKey}
                onChange={(e) => setNewKey(e.target.value)}
                placeholder="e.g. coding_style"
                required
              />
            </div>

            <div className="bw-field">
              <label htmlFor="mem-content">Memory Content</label>
              <textarea
                id="mem-content"
                rows={4}
                value={newContent}
                onChange={(e) => setNewContent(e.target.value)}
                placeholder="Describe the fact, preference, or project context..."
                required
              />
            </div>

            <div className="bw-field">
              <div className="bw-range-head">
                <label htmlFor="mem-importance">Importance Weight</label>
                <span className="font-mono">{newImportance} / 10</span>
              </div>
              <input
                id="mem-importance"
                type="range"
                min="1"
                max="10"
                step="1"
                value={newImportance}
                onChange={(e) => setNewImportance(e.target.value)}
              />
            </div>

            <button
              type="submit"
              className="bw-primary-btn"
              disabled={submitting || !newKey.trim() || !newContent.trim()}
            >
              <Plus size={15} strokeWidth={2.5} />
              <span>{submitting ? "Saving..." : "Save to Memory Vault"}</span>
            </button>
          </form>
        </div>

        {/* Right: Memory List & Search */}
        <div className="bw-card bw-panel">
          <div className="bw-panel-head">
            <div>
              <h2>Stored Memory Records</h2>
              <p>Filter by category or search keys and memory contents</p>
            </div>

            <button
              type="button"
              className="bw-ghost-btn"
              onClick={() => loadList(category, query)}
              title="Refresh memories"
            >
              <RefreshCw size={14} className={loading ? "bw-spin" : ""} />
              <span>Refresh</span>
            </button>
          </div>

          <div className="bw-filter-toolbar">
            <div className="bw-seg-group">
              {["all", "preference", "fact", "project"].map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCategory(cat)}
                  className={`bw-seg-btn ${category === cat ? "is-active" : ""}`}
                >
                  {cat}
                </button>
              ))}
            </div>

            <select aria-label="Filter memory source" value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="all">All sources</option>
              <option value="manual">Manual</option>
              <option value="chat">Automatic</option>
              <option value="system">System</option>
            </select>

            <form onSubmit={handleSearchSubmit} className="bw-search-inline">
              <Search size={14} />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search memories..."
              />
              <button type="submit" className="bw-mini-btn">
                Find
              </button>
            </form>
          </div>

          {error && <div className="bw-alert-error">{error}</div>}

          <div className="bw-memory-list">
            {loading ? (
              <div className="bw-empty-list">Loading memories...</div>
            ) : memories.length === 0 ? (
              <div className="bw-empty-list">No memories found for this filter.</div>
            ) : (
              memories.map((mem) => (
                <div key={mem.id} className="bw-memory-item">
                  <div className="bw-memory-top">
                    <div className="bw-memory-badges">
                      <span className="bw-pill-solid font-mono">{mem.category}</span>
                      <span className="bw-memory-key font-mono">{mem.key}</span>
                      <span className="bw-pill font-mono">{mem.source || "manual"}</span>
                    </div>

                    <button
                      type="button"
                      className="bw-conv-delete"
                      onClick={() => handleEdit(mem)}
                      title="Edit memory"
                    >
                      <Pencil size={14} />
                    </button>
                    <button
                      type="button"
                      className="bw-conv-delete"
                      onClick={() => handleDelete(mem.id)}
                      title="Delete memory"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>

                  <p className="bw-memory-body">{mem.content}</p>

                  <div className="bw-memory-meter-row">
                    <span className="font-mono">
                      Importance: {mem.importance ?? 5}/10
                    </span>
                    <div className="bw-meter-track">
                      <div
                        className="bw-meter-fill"
                        style={{ width: `${((mem.importance ?? 5) / 10) * 100}%` }}
                      />
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default MemoryVault;
