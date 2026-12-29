import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, Download, RefreshCw, Wifi, WifiOff, ScanEye, Square, Eye, Activity } from "lucide-react";
import {
  getVisionFrame, getVisionSourceStatus, startVisionSource, stopVisionSource,
  startVisionDetection, submitVisionDetectionFrame, getLatestVisionDetection,
  getVisionDetectionStatus, stopVisionDetection, detectFaces, detectPose, detectHands, getHandDetectionStatus, understandVisionScene,
} from "../services/api";

function VisionWorkspace({ backendOnline }) {
  const [source, setSource] = useState("ip");
  const [cameraIndex, setCameraIndex] = useState("0");
  const [uri, setUri] = useState("http://");
  const [running, setRunning] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [detectionRunning, setDetectionRunning] = useState(false);
  const [detectionBusy, setDetectionBusy] = useState(false);
  const [faceDetectionRunning, setFaceDetectionRunning] = useState(false);
  const [faceDetection, setFaceDetection] = useState(null);
  const [faceDetectionBusy, setFaceDetectionBusy] = useState(false);
  const [poseDetectionRunning, setPoseDetectionRunning] = useState(false);
  const [poseDetection, setPoseDetection] = useState(null);
  const [poseDetectionBusy, setPoseDetectionBusy] = useState(false);
  const [handDetectionRunning, setHandDetectionRunning] = useState(false);
  const [handDetection, setHandDetection] = useState(null);
  const [handDetectionBusy, setHandDetectionBusy] = useState(false);
  const [frameUrl, setFrameUrl] = useState("");
  const [frameInfo, setFrameInfo] = useState(null);
  const [detection, setDetection] = useState(null);
  const [detectionFps, setDetectionFps] = useState(0);
  const [error, setError] = useState("");
  const [scene, setScene] = useState(null);
  const [sceneBusy, setSceneBusy] = useState(false);
  const [lastUpdated, setLastUpdated] = useState("");
  const pollRef = useRef(false);
  const timerRef = useRef(null);
  const sourceRef = useRef(source);
  const detectionActiveRef = useRef(false);
  const faceDetectionActiveRef = useRef(false);
  const poseDetectionActiveRef = useRef(false);
  const handDetectionActiveRef = useRef(false);
  const lastSequenceRef = useRef(null);
  const lastDetectionAtRef = useRef(0);
  sourceRef.current = source;
  detectionActiveRef.current = detectionRunning;
  faceDetectionActiveRef.current = faceDetectionRunning;
  poseDetectionActiveRef.current = poseDetectionRunning;
  handDetectionActiveRef.current = handDetectionRunning;

  const refreshFrame = useCallback(async () => {
    if (pollRef.current) return;
    pollRef.current = true;
    try {
      const result = await getVisionFrame(sourceRef.current);
      if (result.jpeg_base64) {
        setFrameUrl(`data:image/jpeg;base64,${result.jpeg_base64}`);
        setFrameInfo(result.frame || null);
        setLastUpdated(new Date().toLocaleTimeString());

        if (faceDetectionActiveRef.current) {
          const faceResult = await detectFaces(result.jpeg_base64, true);
          setFaceDetection(faceResult);
        } else if (poseDetectionActiveRef.current) {
          const poseResult = await detectPose(result.jpeg_base64, true);
          setPoseDetection(poseResult);
        } else if (handDetectionActiveRef.current) {
          const handResult = await detectHands(result.jpeg_base64, true);
          setHandDetection(handResult);
        } else if (detectionActiveRef.current) {
          await submitVisionDetectionFrame(result.jpeg_base64);
          // Inference is asynchronous; poll briefly for the result of this frame.
          for (let attempt = 0; attempt < 4; attempt += 1) {
            await new Promise((resolve) => window.setTimeout(resolve, 180));
            try {
              const latest = await getLatestVisionDetection();
              if (latest.sequence !== lastSequenceRef.current) {
                const now = Date.now();
                if (lastDetectionAtRef.current) {
                  setDetectionFps(Math.min(60, 1000 / Math.max(1, now - lastDetectionAtRef.current)));
                }
                lastDetectionAtRef.current = now;
                lastSequenceRef.current = latest.sequence;
                setDetection(latest);
                break;
              }
            } catch (latestError) {
              if (!String(latestError.message).includes("404") && !String(latestError.message).includes("No real-time inference result")) throw latestError;
            }
          }
        }
      }
      setError("");
    } catch (err) {
      setError(err.message || "Unable to read or process a camera frame.");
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
      if (!cancelled) timerRef.current = window.setTimeout(tick, detectionActiveRef.current ? 120 : poseDetectionActiveRef.current ? 350 : handDetectionActiveRef.current ? 250 : faceDetectionActiveRef.current ? 500 : 250);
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
    setDetection(null);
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

  async function handleStartDetection() {
    setDetectionBusy(true);
    setError("");
    try {
      await startVisionDetection();
      lastSequenceRef.current = null;
      lastDetectionAtRef.current = 0;
      setDetectionFps(0);
      setDetectionRunning(true);
    } catch (err) {
      setError(err.message || "Object detection could not be started.");
    } finally {
      setDetectionBusy(false);
    }
  }

  async function handleStopDetection() {
    setDetectionBusy(true);
    try {
      await stopVisionDetection();
      setDetectionRunning(false);
      setDetectionFps(0);
    } catch (err) {
      setError(err.message || "Object detection could not be stopped.");
    } finally {
      setDetectionBusy(false);
    }
  }

  async function handleStartFaceDetection() {
    setFaceDetectionBusy(true);
    setError("");
    try {
      // Clicking this control is the explicit, session-scoped consent action.
      setFaceDetectionRunning(true);
    } finally {
      setFaceDetectionBusy(false);
    }
  }

  function handleStopFaceDetection() {
    setFaceDetectionRunning(false);
  }

  async function handleStartPoseDetection() {
    setPoseDetectionBusy(true);
    setError("");
    try {
      // Clicking this control is the explicit, session-scoped consent action.
      setPoseDetectionRunning(true);
    } finally {
      setPoseDetectionBusy(false);
    }
  }

  function handleStopPoseDetection() {
    setPoseDetectionRunning(false);
  }

  async function handleStartHandDetection() {
    setHandDetectionBusy(true);
    setError("");
    try {
      const status = await getHandDetectionStatus();
      if (!status.available) {
        throw new Error("MediaPipe hand model is missing. Follow docs/PHASE_3_STEP_13_HAND_GESTURES.md to download it.");
      }
      setHandDetection(null);
      setHandDetectionRunning(true);
    } catch (err) {
      setError(err.message || "Hand gesture detection could not be enabled.");
    } finally {
      setHandDetectionBusy(false);
    }
  }

  function handleStopHandDetection() { setHandDetectionRunning(false); }

  async function handleStop() {
    setConnecting(true);
    try {
      if (detectionRunning) {
        await stopVisionDetection();
        setDetectionRunning(false);
        setDetection(null);
      }
      if (faceDetectionRunning) {
        setFaceDetectionRunning(false);
        setFaceDetection(null);
      }
      if (poseDetectionRunning) {
        setPoseDetectionRunning(false);
        setPoseDetection(null);
      }
      if (handDetectionRunning) {
        setHandDetectionRunning(false);
        setHandDetection(null);
      }
      await stopVisionSource(source);
      setRunning(false);
      setFrameUrl("");
      setFrameInfo(null);
      setDetection(null);
      setFaceDetection(null);
      setPoseDetection(null);
      setHandDetection(null);
      setScene(null);
      setDetectionFps(0);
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

  async function handleUnderstandScene() {
    setSceneBusy(true);
    setError("");
    try {
      const result = await understandVisionScene({
        source_id: detection?.source_id || faceDetection?.source_id || poseDetection?.source_id || source,
        objects: (detection?.detections || []).map((item) => ({
          label: item.label,
          confidence: item.confidence ?? 1,
          bbox: item.bbox,
          track_id: item.track_id || null,
          attributes: item.attributes || {},
        })),
        faces: (faceDetection?.faces || []).map((item) => ({
          label: "face",
          confidence: 1,
          bbox: item.bbox,
        })),
        people: (poseDetection?.people || []).map((item) => ({
          confidence: item.confidence ?? 1,
          bbox: item.bbox,
          gestures: item.gestures || [],
        })),
      });
      setScene(result);
    } catch (err) {
      setError(err.message || "Scene understanding failed.");
    } finally {
      setSceneBusy(false);
    }
  }

  function handleCapture() {
    if (!frameUrl) return;
    const anchor = document.createElement("a");
    anchor.href = frameUrl;
    anchor.download = `aura-capture-${Date.now()}.jpg`;
    anchor.click();
  }

  const detections = detection?.detections || [];
  const dimensions = frameInfo?.width && frameInfo?.height
    ? `${frameInfo.width} / ${frameInfo.height}`
    : "4 / 3";

  return (
    <section className="gpt-subview-scroll aura-vision-page">
      <div className="gpt-subview-inner aura-vision-inner">
        <div className="aura-vision-heading">
          <div>
            <span className="aura-vision-eyebrow font-mono">PHASE 03 / VISUAL INTELLIGENCE</span>
            <h1>Vision Workspace</h1>
            <p>Connect a camera, inspect its live feed and detect objects in real time.</p>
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
              <select value={source} onChange={(event) => { setSource(event.target.value); setRunning(false); setFrameUrl(""); setDetection(null); setError(""); }} disabled={running || connecting}>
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

            <div className="aura-vision-detection-controls">
              <div className="aura-vision-section-title">OBJECT DETECTION</div>
              <p>Run local YOLOv8n inference on frames from the active camera.</p>
              {!detectionRunning ? (
                <button className="bw-primary-btn" type="button" onClick={handleStartDetection} disabled={!running || !backendOnline || detectionBusy || faceDetectionRunning || poseDetectionRunning || handDetectionRunning || connecting}>
                  <ScanEye size={15} /> {detectionBusy ? "Starting…" : "Start detection"}
                </button>
              ) : (
                <button className="bw-primary-btn is-stop" type="button" onClick={handleStopDetection} disabled={detectionBusy}>
                  <Square size={14} /> {detectionBusy ? "Stopping…" : "Stop detection"}
                </button>
              )}
              <div className="aura-vision-metrics">
                <div><strong>{detection ? detections.length : "—"}</strong><span>Objects</span></div>
                <div><strong>{detection ? `${Number(detection.processing_ms || 0).toFixed(0)} ms` : "—"}</strong><span>Inference</span></div>
                <div><strong>{detection ? detectionFps.toFixed(1) : "—"}</strong><span>Det. FPS</span></div>
              </div>
              {detection?.model && <small className="aura-vision-model">Model: {detection.model}</small>}
              {detection?.status === "completed" && detections.length === 0 && <small className="aura-vision-model">No objects detected in the latest frame.</small>}
            </div>

            <div className="aura-vision-face-controls">
              <div className="aura-vision-section-title">FACE DETECTION / PRIVACY MODE</div>
              <p>Detect face locations locally. This does not identify people or estimate identity.</p>
              {!faceDetectionRunning ? (
                <button className="bw-primary-btn" type="button" onClick={handleStartFaceDetection} disabled={!running || !backendOnline || detectionRunning || poseDetectionRunning || handDetectionRunning || faceDetectionBusy || connecting}>
                  <Eye size={15} /> {faceDetectionBusy ? "Enabling…" : "Enable face detection"}
                </button>
              ) : (
                <button className="bw-primary-btn is-stop" type="button" onClick={handleStopFaceDetection} disabled={faceDetectionBusy}>
                  <Square size={14} /> Disable face detection
                </button>
              )}
              <div className="aura-vision-metrics">
                <div><strong>{faceDetection ? faceDetection.faces.length : "—"}</strong><span>Faces</span></div>
                <div><strong>{faceDetection ? Number(faceDetection.processing_ms || 0).toFixed(0) + " ms" : "—"}</strong><span>Processing</span></div>
                <div><strong>LOCAL</strong><span>Processing</span></div>
              </div>
              <small className="aura-vision-model">OpenCV YuNet / Haar fallback · no calibrated confidence score</small>
              <small className="aura-vision-model">Recognition: not implemented · no face templates stored</small>
            </div>
            <div className="aura-vision-face-controls">
              <div className="aura-vision-section-title">POSE & BODY GESTURES / OPENCV DNN</div>
              <p>Estimate 17 body landmarks and classify simple postures locally. This does not identify people.</p>
              {!poseDetectionRunning ? (
                <button className="bw-primary-btn" type="button" onClick={handleStartPoseDetection} disabled={!running || !backendOnline || detectionRunning || faceDetectionRunning || handDetectionRunning || poseDetectionBusy || connecting}>
                  <Activity size={15} /> {poseDetectionBusy ? "Enabling…" : "Enable pose detection"}
                </button>
              ) : (
                <button className="bw-primary-btn is-stop" type="button" onClick={handleStopPoseDetection} disabled={poseDetectionBusy}>
                  <Square size={14} /> Disable pose detection
                </button>
              )}
              <div className="aura-vision-metrics">
                <div><strong>{poseDetection ? poseDetection.person_count : "—"}</strong><span>People</span></div>
                <div><strong>{poseDetection ? Number(poseDetection.processing_ms || 0).toFixed(0) + " ms" : "—"}</strong><span>Processing</span></div>
                <div><strong>17</strong><span>Keypoints</span></div>
              </div>
              <small className="aura-vision-model">OpenCV DNN · CPU · YOLOv8n-pose ONNX</small>
              <small className="aura-vision-model">16 posture classes · arm positions, crossed/clasped hands, balance and lower-body poses</small>
            </div>
            <div className="aura-vision-face-controls">
              <div className="aura-vision-section-title">HAND GESTURES / MEDIAPIPE</div>
              <p>Track up to two hands with 21 landmarks each. Estimate finger states, static hand signs and approximate palm orientation locally.</p>
              {!handDetectionRunning ? (
                <button className="bw-primary-btn" type="button" onClick={handleStartHandDetection} disabled={!running || !backendOnline || detectionRunning || faceDetectionRunning || poseDetectionRunning || handDetectionBusy || connecting}>
                  <Activity size={15} /> {handDetectionBusy ? "Enabling…" : "Enable hand gestures"}
                </button>
              ) : (
                <button className="bw-primary-btn is-stop" type="button" onClick={handleStopHandDetection} disabled={handDetectionBusy}>
                  <Square size={14} /> Disable hand gestures
                </button>
              )}
              <div className="aura-vision-metrics">
                <div><strong>{handDetection ? handDetection.hand_count : "—"}</strong><span>Hands</span></div>
                <div><strong>{handDetection ? Number(handDetection.processing_ms || 0).toFixed(0) + " ms" : "—"}</strong><span>Processing</span></div>
                <div><strong>21</strong><span>Landmarks</span></div>
              </div>
              <small className="aura-vision-model">MediaPipe Tasks · CPU · up to 2 hands</small>
              <small className="aura-vision-model">Open palm, fist, pointing, victory, thumbs up/down, three/four fingers, OK and rock-on</small>
            </div>
            <div className="aura-vision-face-controls aura-vision-scene-controls">
              <div className="aura-vision-section-title">SCENE UNDERSTANDING / WORLD ENTITIES</div>
              <p>Combine the latest object, face-location and pose observations into a structured scene summary.</p>
              <button className="bw-primary-btn" type="button" onClick={handleUnderstandScene} disabled={!backendOnline || sceneBusy || (!detection && !faceDetection && !poseDetection)}>
                <Activity size={15} /> {sceneBusy ? "Understanding scene…" : "Understand current scene"}
              </button>
              {scene && (
                <div className="aura-vision-scene-result" aria-live="polite">
                  <strong>Scene summary</strong>
                  <p>{scene.summary}</p>
                  <div className="aura-vision-metrics">
                    <div><strong>{scene.counts.objects}</strong><span>Objects</span></div>
                    <div><strong>{scene.counts.people}</strong><span>People</span></div>
                    <div><strong>{scene.counts.world_entities_upserted}</strong><span>World entities</span></div>
                  </div>
                  <small className="aura-vision-model">World entity records updated · face boxes are not persisted · no identity recognition</small>
                </div>
              )}
            </div>
            <div className="aura-vision-privacy">
              <strong>Camera privacy</strong>
              <p>AURA does not open a camera when this page loads. Camera access, object detection, face detection, body-pose detection and hand-gesture detection require explicit actions. Each detection mode can be disabled at any time. Frames are processed locally and are not stored; face recognition is not implemented.</p>
            </div>
          </aside>

          <div className="aura-vision-preview-panel">
            <div className="aura-vision-preview-head">
              <div><span className="aura-vision-section-title">LIVE PREVIEW</span><small>{frameInfo ? `${frameInfo.width} × ${frameInfo.height}` : "Waiting for camera"}</small></div>
              <button className="bw-ghost-btn" type="button" onClick={handleCapture} disabled={!frameUrl}><Download size={14} /> Capture frame</button>
            </div>
            <div className="aura-vision-preview">
              {frameUrl ? (
                <div className="aura-vision-image-wrap" style={{
                  aspectRatio:dimensions,
                  width:frameInfo?.width && frameInfo?.height
                    ? `min(100%, ${(68 * frameInfo.width) / frameInfo.height}vh)`
                    : "100%",
                }}>
                  <img src={frameUrl} alt="Live camera preview" />
                  {((detectionRunning && detection) || (faceDetectionRunning && faceDetection)) && (
                    <div className={"aura-vision-overlay " + (faceDetectionRunning ? "is-face-overlay" : "")} aria-label={faceDetectionRunning ? "Detected face locations" : "Detected objects"}>
                      {(faceDetectionRunning ? (faceDetection?.faces || []) : detections).map((item, index) => {
                        const box = item.bbox || {};
                        const left = Math.max(0, Math.min(100, Number(box.x1 || 0) * 100));
                        const top = Math.max(0, Math.min(100, Number(box.y1 || 0) * 100));
                        const width = Math.max(0, Math.min(100 - left, (Number(box.x2 || 0) - Number(box.x1 || 0)) * 100));
                        const height = Math.max(0, Math.min(100 - top, (Number(box.y2 || 0) - Number(box.y1 || 0)) * 100));
                        const confidence = item.confidence == null ? "" : " · " + (Number(item.confidence) * 100).toFixed(1) + "%";
                        return (
                          <div className="aura-vision-box" key={item.detection_id || item.track_id || (item.label || "face") + "-" + index} style={{left:left + "%",top:top + "%",width:width + "%",height:height + "%"}}>
                            <span className="aura-vision-box-label">{item.label || "face"}{confidence}{item.track_id ? " · " + item.track_id.slice(-6) : ""}</span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                  {handDetectionRunning && handDetection && (
                    <svg className="aura-vision-pose-overlay" viewBox="0 0 1 1" preserveAspectRatio="none" aria-label="Hand landmark overlay">
                      {handDetection.hands.map((hand) => (
                        <g key={"hand-" + hand.hand_index}>
                          {(hand.connections || []).map(([from, to]) => {
                            const a = hand.landmarks[from], b = hand.landmarks[to];
                            if (!a || !b) return null;
                            return <line key={from + "-" + to} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#39e6ad" strokeWidth="0.0035" vectorEffect="non-scaling-stroke" />;
                          })}
                          {hand.landmarks.map((point, index) => (
                            <circle key={index} cx={point.x} cy={point.y} r="0.0045" fill="#f8fbff" stroke="#39e6ad" strokeWidth="0.002" vectorEffect="non-scaling-stroke" />
                          ))}
                          <text x={hand.landmarks[0]?.x || 0} y={Math.max(0.025, (hand.landmarks[0]?.y || 0) - 0.025)} fill="#39e6ad" fontSize="0.025" stroke="#101820" strokeWidth="0.002" paintOrder="stroke">{hand.gesture?.replaceAll("_", " ")}</text>
                        </g>
                      ))}
                    </svg>
                  )}
                  {poseDetectionRunning && poseDetection && (
                    <svg className="aura-vision-pose-overlay" viewBox="0 0 1 1" preserveAspectRatio="none" aria-label="Human pose skeleton">
                      {poseDetection.people.map((person, personIndex) => {
                        const byName = Object.fromEntries((person.keypoints || []).map((point) => [point.name, point]));
                        return (
                          <g key={"pose-" + personIndex}>
                            {(poseDetection.skeleton || []).map(([from, to]) => {
                              const a = byName[from], b = byName[to];
                              if (!a || !b || Number(a.visibility) < 0.35 || Number(b.visibility) < 0.35) return null;
                              return <line key={from + "-" + to} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#39e6ad" strokeWidth="0.004" vectorEffect="non-scaling-stroke" />;
                            })}
                            {(person.keypoints || []).filter((point) => Number(point.visibility) >= 0.35).map((point) => (
                              <circle key={point.name} cx={point.x} cy={point.y} r="0.006" fill="#f8fbff" stroke="#39e6ad" strokeWidth="0.002" vectorEffect="non-scaling-stroke" />
                            ))}
                          </g>
                        );
                      })}
                    </svg>
                  )}
                </div>
              ) : (
                <div className="aura-vision-empty">
                  <Camera size={34} />
                  <strong>{running ? "Waiting for first frame…" : "No camera feed"}</strong>
                  <span>{running ? "AURA is requesting frames from the selected source." : "Choose a source and start the camera to view its feed."}</span>
                </div>
              )}
              {running && <span className="aura-vision-live-dot"><i /> LIVE</span>}
              {detectionRunning && <span className="aura-vision-detect-dot"><ScanEye size={12} /> DETECTING OBJECTS</span>}
              {faceDetectionRunning && <span className="aura-vision-detect-dot is-face"><Eye size={12} /> FACE DETECTION</span>}
              {poseDetectionRunning && <span className="aura-vision-detect-dot is-face"><Activity size={12} /> POSE & GESTURES</span>}
              {handDetectionRunning && <span className="aura-vision-detect-dot is-face"><Activity size={12} /> HAND GESTURES</span>}
            </div>
            <div className="aura-vision-preview-foot">
              <span>{lastUpdated ? `Last frame: ${lastUpdated}` : "No frames received"}</span>
              <span>{handDetectionRunning ? "MediaPipe hand landmarks active" : poseDetectionRunning ? "OpenCV pose inference active" : faceDetectionRunning ? "Local face detection active" : detectionRunning ? "YOLO inference active" : running ? "Preview refreshes automatically" : "Camera is stopped"}</span>
            </div>
            {faceDetection && faceDetection.faces.length > 0 && (
              <div className="aura-vision-detection-list">
                <div className="aura-vision-section-title">FACE LOCATIONS</div>
                <div className="aura-vision-detection-chips">
                  {faceDetection.faces.map((face, index) => <span key={face.detection_id}><strong>Face {index + 1}</strong> · detected</span>)}
                </div>
              </div>
            )}
            {handDetection && handDetection.hands.length > 0 && (
              <div className="aura-vision-detection-list">
                <div className="aura-vision-section-title">HAND GESTURES</div>
                <div className="aura-vision-detection-chips">
                  {handDetection.hands.map((hand) => (
                    <span key={"hand-result-" + hand.hand_index}>
                      <strong>{hand.handedness} hand</strong> · {(hand.gesture || "unknown").replaceAll("_", " ")}
                      <small> · {hand.extended_fingers?.join(", ") || "no extended fingers"} · palm {hand.palm_orientation}</small>
                    </span>
                  ))}
                </div>
              </div>
            )}
            {poseDetection && poseDetection.people.length > 0 && (
              <div className="aura-vision-detection-list">
                <div className="aura-vision-section-title">BODY POSTURES</div>
                <div className="aura-vision-detection-chips">
                  {poseDetection.people.map((person, index) => (
                    <span key={"person-" + index}>
                      <strong>Person {index + 1}</strong> · {(person.gestures || ["unknown"]).join(", ").replaceAll("_", " ")}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {detection && detections.length > 0 && (
              <div className="aura-vision-detection-list">
                <div className="aura-vision-section-title">LATEST DETECTIONS</div>
                <div className="aura-vision-detection-chips">
                  {detections.map((item, index) => (
                    <span key={item.detection_id || item.track_id || index}>
                      <strong>{item.label}</strong> {Math.round(Number(item.confidence || 0) * 100)}%
                      {item.track_id && <small> ID {item.track_id.slice(-6)}</small>}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

export default VisionWorkspace;
