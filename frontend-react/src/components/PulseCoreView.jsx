import { useEffect, useState } from "react";
import { Activity, Cpu, Check, Sparkles } from "lucide-react";
import DotMatrixPulse from "./DotMatrixPulse";
import { getModels, selectModel } from "../services/api";

function PulseCoreView({ activeModel, onModelChange, backendOnline }) {
  const [mode, setMode] = useState("idle");
  const [speed, setSpeed] = useState(1.0);
  const [ringWidth, setRingWidth] = useState(0.22);
  const [cols, setCols] = useState(64);
  const [rows, setRows] = useState(64);

  const [models, setModels] = useState([]);
  const [switchingModel, setSwitchingModel] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function fetchModels() {
      try {
        const data = await getModels();
        if (!cancelled) {
          setModels(data.models || []);
        }
      } catch {
        if (!cancelled) {
          setModels(["qwen3.5:4b", "llama3.2:3b", "mistral:7b"]);
        }
      }
    }
    fetchModels();
    return () => {
      cancelled = true;
    };
  }, [backendOnline]);

  async function handleSelectModel(modelName) {
    if (modelName === activeModel) return;
    if (!backendOnline) {
      onModelChange?.(modelName);
      return;
    }
    setSwitchingModel(modelName);
    try {
      const res = await selectModel(modelName);
      onModelChange?.(res.active_model);
    } catch (err) {
      console.error(err);
    } finally {
      setSwitchingModel("");
    }
  }

  return (
    <div className="bw-page-stack animate-fade-in">
      <div className="bw-two-col-grid">
        {/* Left: Interactive Dot-Matrix Pulse Visualizer (Video Model) */}
        <div className="bw-card bw-panel">
          <div className="bw-panel-head">
            <div>
              <h2>Neural Dot-Matrix Pulse Visualizer</h2>
              <p>
                Interactive radial pulse model inspired by your reference animation — click anywhere on the grid to emit a wave
              </p>
            </div>
            <Sparkles size={18} />
          </div>

          <div className="bw-lab-stage">
            <DotMatrixPulse
              cols={cols}
              rows={rows}
              gap={6}
              baseRadius={0.5}
              maxRadius={2.5}
              speed={speed}
              ringWidth={ringWidth}
              mode={mode}
              interactive={true}
            />
          </div>
        </div>

        {/* Right: Pulse Calibration Controls (matching Data Mining slider controls) */}
        <div className="bw-card bw-panel">
          <div className="bw-panel-head">
            <div>
              <h2>Pulse Calibration &amp; States</h2>
              <p>Tune animation cadence, wavefront spread, and grid density</p>
            </div>
            <Activity size={18} />
          </div>

          <div className="bw-form-stack">
            <div className="bw-field">
              <label>State Preset</label>
              <div className="bw-seg-group">
                {["idle", "thinking", "streaming", "burst"].map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMode(m)}
                    className={`bw-seg-btn ${mode === m ? "is-active" : ""}`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>

            <div className="bw-field">
              <div className="bw-range-head">
                <label htmlFor="pulse-speed">Wave Speed Multiplier</label>
                <span className="font-mono">{speed.toFixed(2)}x</span>
              </div>
              <input
                id="pulse-speed"
                type="range"
                min="0.4"
                max="2.2"
                step="0.05"
                value={speed}
                onChange={(e) => setSpeed(Number(e.target.value))}
              />
            </div>

            <div className="bw-field">
              <div className="bw-range-head">
                <label htmlFor="pulse-ring">Ring Thickness (σ)</label>
                <span className="font-mono">{ringWidth.toFixed(2)}</span>
              </div>
              <input
                id="pulse-ring"
                type="range"
                min="0.02"
                max="0.45"
                step="0.01"
                value={ringWidth}
                onChange={(e) => setRingWidth(Number(e.target.value))}
              />
            </div>

            <div className="bw-field">
              <div className="bw-range-head">
                <label htmlFor="pulse-cols">Grid Columns</label>
                <span className="font-mono">{cols}</span>
              </div>
              <input
                id="pulse-cols"
                type="range"
                min="5"
                max="100"
                step="5"
                value={cols}
                onChange={(e) => setCols(Number(e.target.value))}
              />
            </div>

            <div className="bw-field">
              <div className="bw-range-head">
                <label htmlFor="pulse-rows">Grid Rows</label>
                <span className="font-mono">{rows}</span>
              </div>
              <input
                id="pulse-rows"
                type="range"
                min="5"
                max="100"
                step="5"
                value={rows}
                onChange={(e) => setRows(Number(e.target.value))}
              />
            </div>
          </div>
        </div>
      </div>

      {/* Ollama Model Comparison Grid (matching Data Mining Multi-Model Cards) */}
      <div className="bw-card bw-panel">
        <div className="bw-panel-head">
          <div>
            <h2>Installed Ollama Models</h2>
            <p>Select the active local LLM backing AURA&apos;s conversation and title generation pipelines</p>
          </div>
          <Cpu size={18} />
        </div>

        <div className="bw-models-grid">
          {models.map((modelName) => {
            const isActive = modelName === activeModel;
            const isSwitching = switchingModel === modelName;
            return (
              <button
                key={modelName}
                type="button"
                onClick={() => handleSelectModel(modelName)}
                className={`bw-model-card ${isActive ? "is-active" : ""}`}
                disabled={Boolean(switchingModel)}
              >
                <div className="bw-model-card-top">
                  <strong className="font-mono">{modelName}</strong>
                  <span className={`font-mono ${isActive ? "bw-pill-solid" : "bw-pill"}`}>
                    {isSwitching ? "Switching..." : isActive ? "★ Active" : "Available"}
                  </span>
                </div>
                <p>
                  {isActive
                    ? "Currently serving /api/chat/stream and memory extraction."
                    : "Click to activate this local Ollama model."}
                </p>
                {isActive && (
                  <div className="bw-model-active-foot font-mono">
                    <Check size={13} />
                    <span>Selected Runtime</span>
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export default PulseCoreView;
