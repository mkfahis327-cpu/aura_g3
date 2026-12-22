import { useEffect, useState } from "react";
import { ChevronDown, RefreshCw } from "lucide-react";
import { getModels, getProviders, selectModel } from "../services/api";

const CLOUD_MODEL_DEFAULTS = {
  openai: "gpt-4o-mini",
  groq: "llama-3.3-70b-versatile",
  gemini: "gemini-2.0-flash",
  claude: "claude-3-5-haiku-latest",
};

function ModelSelector({
  activeModel,
  onModelChange,
  activeProvider = "ollama",
  onProviderChange,
  backendOnline,
}) {
  const [models, setModels] = useState([]);
  const [providers, setProviders] = useState(["ollama"]);
  const [loading, setLoading] = useState(true);
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function loadOptions() {
      setLoading(true);
      setError("");
      const [modelResult, providerResult] = await Promise.allSettled([
        getModels(),
        getProviders(),
      ]);
      if (cancelled) return;
      if (modelResult.status === "fulfilled") {
        setModels(modelResult.value.models || []);
        if (activeProvider === "ollama" && modelResult.value.active_model) {
          onModelChange?.(modelResult.value.active_model);
        }
      } else if (backendOnline) {
        setError(modelResult.reason?.message || "Could not load local models");
      }
      if (providerResult.status === "fulfilled") {
        setProviders(providerResult.value.providers || ["ollama"]);
      } else if (backendOnline) {
        setError(providerResult.reason?.message || "Could not load providers");
      }
      setLoading(false);
    }
    loadOptions();
    return () => { cancelled = true; };
  }, [backendOnline, activeProvider, onModelChange]);

  function handleProviderChange(event) {
    const provider = event.target.value;
    onProviderChange?.(provider);
    onModelChange?.(
      provider === "ollama"
        ? (models[0] || "llama3.2:3b")
        : (CLOUD_MODEL_DEFAULTS[provider] || "")
    );
    setError("");
  }

  async function handleLocalModelChange(event) {
    const model = event.target.value;
    if (!model || model === activeModel) return;
    if (!backendOnline) {
      onModelChange?.(model);
      return;
    }
    setSwitching(true);
    setError("");
    try {
      const result = await selectModel(model);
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
          value={activeProvider}
          onChange={handleProviderChange}
          disabled={loading || switching || providers.length === 0}
          className="font-mono"
          aria-label="Select AI provider"
        >
          {providers.map((provider) => (
            <option key={provider} value={provider}>{provider}</option>
          ))}
        </select>
        <ChevronDown size={14} className="gpt-model-chevron" />
      </div>
      <div className="gpt-model-select-wrap">
        {activeProvider === "ollama" ? (
          <select
            value={activeModel}
            onChange={handleLocalModelChange}
            disabled={loading || switching || models.length === 0}
            className="font-mono"
            aria-label="Select local Ollama model"
          >
            {models.map((model) => <option key={model} value={model}>{model}</option>)}
          </select>
        ) : (
          <input
            value={activeModel}
            onChange={(event) => onModelChange?.(event.target.value)}
            disabled={loading || switching}
            className="font-mono"
            aria-label="Cloud model name"
            placeholder="Enter provider model name"
            maxLength={200}
          />
        )}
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
