import { useEffect, useState } from "react";
import { ChevronDown, RefreshCw } from "lucide-react";
import { getModels, selectModel, getProviders } from "../services/api";

function ModelSelector({ activeModel, onModelChange, activeProvider = "ollama", onProviderChange, backendOnline }) {
  const [models, setModels] = useState([]);
  const [providers, setProviders] = useState(["ollama"]);
  const [loading, setLoading] = useState(true);
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadModels() {
      setLoading(true);
      setError("");
      try {
        const [data, providerData] = await Promise.all([getModels(), getProviders()]);
        if (!cancelled) setProviders(providerData.providers || ["ollama"]);
        if (!cancelled) {
          setModels(data.models || []);
          if (data.active_model && onModelChange) {
            onModelChange(data.active_model);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setModels(["llama3.2:3b", "qwen3.5:4b", "gemma3:4b", "qwen2.5-coder:3b"]);
          if (backendOnline) {
            setError(err.message);
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadModels();
    return () => {
      cancelled = true;
    };
  }, [backendOnline, onModelChange]);

  function handleProviderChange(event) {
    const selected = event.target.value;
    onProviderChange?.(selected);
    if (selected !== "ollama") {
      const defaults = {openai: "gpt-4o-mini", groq: "llama-3.3-70b-versatile", gemini: "gemini-2.0-flash", claude: "claude-3-5-haiku-latest"};
      onModelChange?.(defaults[selected] || "");
    } else {
      onModelChange?.(models[0] || "llama3.2:3b");
    }
  }

  async function handleChange(event) {
    const selected = event.target.value;
    if (!selected || selected === activeModel) return;

    if (!backendOnline) {
      onModelChange?.(selected);
      return;
    }

    setSwitching(true);
    setError("");
    try {
      const result = await selectModel(selected);
      onModelChange?.(result.active_model);
    } catch (err) {
      setError(err.message);
    } finally {
      setSwitching(false);
    }
  }

  return (
    <div className="gpt-model-pill">
      <span className="gpt-model-brand">AURA</span>
      <span className="gpt-model-sep">/</span>

      <div className="gpt-model-select-wrap">
        <select
          value={activeModel}
          onChange={handleChange}
          disabled={loading || switching || models.length === 0}
          className="font-mono"
          aria-label="Select AI Model"
        >
          {loading && <option>Loading...</option>}
          {models.map((model) => (
            <option key={model} value={model}>
              {model}
            </option>
          ))}
        </select>
        {switching ? (
          <RefreshCw size={13} className="bw-spin gpt-model-chevron" />
        ) : (
          <ChevronDown size={14} className="gpt-model-chevron" />
        )}
      </div>

      {error && <span className="bw-model-error">{error}</span>}
    </div>
  );
}

export default ModelSelector;
