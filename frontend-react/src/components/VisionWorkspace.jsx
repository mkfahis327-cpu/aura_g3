import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, Download, RefreshCw, Wifi, WifiOff } from "lucide-react";
import { getVisionFrame, getVisionSourceStatus, startVisionSource, stopVisionSource } from "../services/api";

function VisionWorkspace({ backendOnline }) {
  const [source, setSource] = useState("ip");
  const [cameraIndex, setCameraIndex] = useState("0");
  const [uri, setUri] = useState("http://");
  const [running, setRunning] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [frameUrl, setFrameUrl] = useState("");
  const [frameInfo, setFrameInfo] = useState(null);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState("");
  const pollRef = useRef(false);
  const timerRef = useRef(null);
  const sourceRef = useRef(source);
  sourceRef.current = source;

  const refreshFrame = useCallback(async () => {
    if (pollRef.current) return;
    pollRef.current = true;
    try {
      const result = await getVisionFrame(sourceRef.current);
      if (result.jpeg_base64) {
        setFrameUrl(`data:image/jpeg;base64,${result.jpeg_base64}`);
        setFrameInfo(result.frame || null);
        setLastUpdated(new Date().toLocaleTimeString());
      }
      setError("");
    } catch (err) {
      setError(err.message || "Unable to read a camera frame.");
    } finally {
      pollRef.current = false;
    }
  }, []);

  useEffect(() => {
    if (!running) return undefined;
    let cancelled = false;
    const tick = async () => {
      if (cancelled) return;
      await refreshFrame();
      if (!cancelled) timerRef.current = window.setTimeout(tick, 250);
    };
    tick();
    return () => {
      cancelled = true;
      if (timerRef.current) window.clearTimeout(timerRef.current);
    };
  }, [running, refreshFrame]);

  useEffect(() => () => {
    if (timerRef.current) window.clearTimeout(timerRef.current);
  }, []);

  async function handleStart() {
    setConnecting(true);
    setError("");
    setFrameUrl("");
    try {
      await startVisionSource(source, {
        cameraIndex: Math.max(0, Number.parseInt(cameraIndex, 10) || 0),
        uri: uri.trim(),
      });
      setRunning(true);
    } catch (err) {
      setRunning(false);
      setError(err.message || "Camera could not be started.");
    } finally {
      setConnecting(false);
    }
  }

  async function handleStop() {
    setConnecting(true);
    try {
      await stopVisionSource(source);
      setRunning(false);
      setFrameUrl("");
      setFrameInfo(null);
      setError("");
    } catch (err) {
      setError(err.message || "Camera could not be stopped.");
    } finally {
      setConnecting(false);
    }
  }

  async function handleRefreshStatus() {
    try {
      const status = await getVisionSourceStatus(source);
      if (status.state === "streaming") setRunning(true);
      else setRunning(false);
      if (status.diagnostics?.last_error) setError(status.diagnostics.last_error);
    } catch (err) {
      setError(err.message || "Could not read camera status.");
    }
  }

  function handleCapture() {
    if (!frameUrl) return;
    const anchor = document.createElement("a");
    anchor.href = frameUrl;
    anchor.download = `aura-capture-${Date.now()}.jpg`;
    anchor.click();
  }

  return (
    <section className="gpt-subview-scroll aura-vision-page">
      <div className="gpt-subview-inner aura-vision-inner">
        <div className="aura-vision-heading">
          <div>
            <span className="aura-vision-eyebrow font-mono">PHASE 03 / VISUAL INTELLIGENCE</span>
            <h1>Vision Workspace</h1>
            <p>Connect a camera, inspect its live feed and capture a frame.</p>
          </div>
          <div className={`aura-vision-state ${running ? "is-live" : ""}`}>
            {running ? <Wifi size={14} /> : <WifiOff size={14} />}
            <span>{running ? "Streaming" : "Disconnected"}</span>
          </div>
        </div>

        {!backendOnline && <div className="bw-alert-error">Connect the AURA backend before starting a camera.</div>}
        {error && <div className="bw-alert-error" role="alert">{error}</div>}

        <div className="aura-vision-layout">
          <aside className="aura-vision-controls">
            <div className="aura-vision-section-title">SOURCE CONFIGURATION</div>
            <label className="aura-vision-field">
              <span>Camera source</span>
              <select value={source} onChange={(event) => { setSource(event.target.value); setRunning(false); setFrameUrl(""); setError(""); }} disabled={running || connecting}>
                <option value="ip">IP / Android camera</option>
                <option value="usb">USB webcam</option>
              </select>
            </label>

            {source === "usb" ? (
              <label className="aura-vision-field">
                <span>Camera index</span>
                <input type="number" min="0" max="32" value={cameraIndex} onChange={(event) => setCameraIndex(event.target.value)} disabled={running || connecting} />
                <small>Usually 0 for the default webcam.</small>
              </label>
            ) : (
              <label className="aura-vision-field">
                <span>Stream URL</span>
                <input type="url" value={uri} onChange={(event) => setUri(event.target.value)} placeholder="http://192.168.1.10:8080/video" disabled={running || connecting} />
                <small>Supports HTTP(S), RTSP and RTSPS. Credentials are sent only to the local AURA backend.</small>
              </label>
            )}

            <div className="aura-vision-actions">
              {!running ? (
                <button className="bw-primary-btn" type="button" onClick={handleStart} disabled={!backendOnline || connecting || (source === "ip" && !uri.trim())}>
                  {connecting ? <RefreshCw size={15} className="bw-spin" /> : <Camera size={15} />}
                  {connecting ? "Connecting…" : "Start camera"}
                </button>
              ) : (
                <button className="bw-primary-btn is-stop" type="button" onClick={handleStop} disabled={connecting}>
                  <CameraOff size={15} /> {connecting ? "Stopping…" : "Stop camera"}
                </button>
              )}
              <button className="bw-ghost-btn" type="button" onClick={handleRefreshStatus} disabled={!backendOnline || connecting}>
                <RefreshCw size={14} /> Check status
              </button>
            </div>
            <div className="aura-vision-privacy">
              <strong>Camera privacy</strong>
              <p>AURA does not open a camera when this page loads. Capture begins only after you select Start camera. Use Stop camera to release the device.</p>
            </div>
          </aside>

          <div className="aura-vision-preview-panel">
            <div className="aura-vision-preview-head">
              <div><span className="aura-vision-section-title">LIVE PREVIEW</span><small>{frameInfo ? `${frameInfo.width} × ${frameInfo.height}` : "Waiting for camera"}</small></div>
              <button className="bw-ghost-btn" type="button" onClick={handleCapture} disabled={!frameUrl}><Download size={14} /> Capture frame</button>
            </div>
            <div className="aura-vision-preview">
              {frameUrl ? <img src={frameUrl} alt="Live camera preview" /> : (
                <div className="aura-vision-empty">
                  <Camera size={34} />
                  <strong>{running ? "Waiting for first frame…" : "No camera feed"}</strong>
                  <span>{running ? "AURA is requesting frames from the selected source." : "Choose a source and start the camera to view its feed."}</span>
                </div>
              )}
              {running && <span className="aura-vision-live-dot"><i /> LIVE</span>}
            </div>
            <div className="aura-vision-preview-foot">
              <span>{lastUpdated ? `Last frame: ${lastUpdated}` : "No frames received"}</span>
              <span>{running ? "Preview refreshes automatically" : "Camera is stopped"}</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default VisionWorkspace;
