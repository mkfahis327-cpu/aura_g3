import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Volume2, VolumeX, Radio, Square } from "lucide-react";
import "./VoiceControls.css";

const TARGET_SAMPLE_RATE = 16000;
const FRAME_SAMPLES = 1280;

function downsampleTo16k(buffer, inputRate) {
  if (inputRate === TARGET_SAMPLE_RATE) return buffer;
  const ratio = inputRate / TARGET_SAMPLE_RATE;
  const outputLength = Math.floor(buffer.length / ratio);
  const output = new Float32Array(outputLength);
  for (let i = 0; i < outputLength; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(Math.floor((i + 1) * ratio), buffer.length);
    let total = 0;
    for (let j = start; j < end; j += 1) total += buffer[j];
    output[i] = total / Math.max(1, end - start);
  }
  return output;
}

function toPcm16(samples) {
  const pcm = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i += 1) {
    const value = Math.max(-1, Math.min(1, samples[i]));
    pcm[i] = value < 0 ? value * 32768 : value * 32767;
  }
  return pcm;
}

export default function VoiceControls({ onTranscript, latestAssistantText = "", disabled = false }) {
  const recordingAudioRef = useRef(null);
  const recordingSocketRef = useRef(null);
  const recordingBufferRef = useRef(new Float32Array(0));
  const recordingReadyRef = useRef(false);
  const wakeEnabledRef = useRef(false);
  const wakeAudioRef = useRef(null);
  const wakeSocketRef = useRef(null);
  const wakeBufferRef = useRef(new Float32Array(0));
  const wakeReadyRef = useRef(false);
  const [recording, setRecording] = useState(false);
  const [wakeEnabled, setWakeEnabled] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [voiceMenuOpen, setVoiceMenuOpen] = useState(false);
  const [status, setStatus] = useState("");
  const speechAudioRef = useRef(null);
  const speechUrlRef = useRef(null);
  const speechAbortRef = useRef(null);
  const commandConfigRef = useRef({ sleep: "jarvis sleep", stop: "jarvis stop", read_aloud: "jarvis read aloud", stop_read: "jarvis stop read" });
  const commandHandledRef = useRef("");

  useEffect(() => {
    let active = true;
    fetch("/api/voice/commands")
      .then(response => response.ok ? response.json() : Promise.reject(new Error("Voice command settings unavailable")))
      .then(commands => {
        if (active) commandConfigRef.current = { ...commandConfigRef.current, ...commands };
      })
      .catch(() => {});
    return () => { active = false; };
  }, []);

  useEffect(() => () => {
    wakeEnabledRef.current = false;
    speechAbortRef.current?.abort();
    if (speechAudioRef.current) speechAudioRef.current.pause();
    if (speechUrlRef.current) URL.revokeObjectURL(speechUrlRef.current);
    const resources = wakeAudioRef.current;
    if (resources) {
      try { resources.worklet.disconnect(); } catch {}
      try { resources.source.disconnect(); } catch {}
      try { resources.mute.disconnect(); } catch {}
      resources.stream.getTracks().forEach(track => track.stop());
      resources.context.close().catch(() => {});
    }
    const socket = wakeSocketRef.current;
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
    const recordingAudio = recordingAudioRef.current;
    if (recordingAudio) {
      try { recordingAudio.worklet.disconnect(); } catch {}
      try { recordingAudio.source.disconnect(); } catch {}
      try { recordingAudio.mute.disconnect(); } catch {}
      recordingAudio.stream.getTracks().forEach(track => track.stop());
      recordingAudio.context.close().catch(() => {});
    }
    const recordingSocket = recordingSocketRef.current;
    if (recordingSocket && recordingSocket.readyState < WebSocket.CLOSING) recordingSocket.close();
  }, []);

  function releaseRecordingAudio() {
    const resources = recordingAudioRef.current;
    recordingAudioRef.current = null;
    if (resources) {
      try { resources.worklet.disconnect(); } catch {}
      try { resources.source.disconnect(); } catch {}
      try { resources.mute.disconnect(); } catch {}
      resources.stream.getTracks().forEach(track => track.stop());
      resources.context.close().catch(() => {});
    }
    const socket = recordingSocketRef.current;
    recordingSocketRef.current = null;
    recordingReadyRef.current = false;
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
  }

  function normalizeVoiceCommand(value) {
    return String(value || "").toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  }

  function matchVoiceCommand(transcript) {
    const spoken = normalizeVoiceCommand(transcript);
    if (!spoken) return "";
    const commands = commandConfigRef.current;
    for (const key of ["stop_read", "read_aloud", "sleep", "stop"]) {
      const configured = normalizeVoiceCommand(commands[key]);
      const aliases = key === "read_aloud"
        ? [configured, "jarvis red allowed", "jarvis red aloud", "jarvis read allowed"]
        : [configured];
      if (aliases.some(phrase => phrase && (spoken === phrase || spoken.endsWith(" " + phrase)))) return key;
    }
    return "";
  }

  function handleVoiceTranscript(transcript, meta = {}) {
    const command = matchVoiceCommand(transcript);
    if (command && command !== "read_aloud" && command !== "stop_read") {
      if (commandHandledRef.current) return;
      commandHandledRef.current = command;
      setRecording(false);
      const socket = recordingSocketRef.current;
      if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ event: "stop" }));
      else releaseRecordingAudio();
      setStatus(command === "sleep" ? "Jarvis sleeping. Switching to wake-word mode…" : "Jarvis stopped listening.");
      return;
    }
    if (command === "read_aloud") {
      if (!commandHandledRef.current) {
        commandHandledRef.current = "read_aloud";
        speakLatest();
        setRecording(false);
        const socket = recordingSocketRef.current;
        if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ event: "stop" }));
      }
      return;
    }
    if (command === "stop_read") {
      if (!commandHandledRef.current) {
        commandHandledRef.current = "stop_read";
        stopSpeaking();
        setRecording(false);
        const socket = recordingSocketRef.current;
        if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ event: "stop" }));
      }
      return;
    }
    if (!commandHandledRef.current) onTranscript(transcript, meta);
  }

  async function toggleRecording() {
    if (recording) {
      setRecording(false);
      setStatus("Finishing live transcription…");
      const socket = recordingSocketRef.current;
      if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ event: "stop" }));
      } else {
        releaseRecordingAudio();
        setStatus("Live transcription stopped");
      }
      return;
    }
    if (wakeEnabledRef.current) stopWakeWord();
    if (speaking) stopSpeaking();
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext || !window.WebSocket) {
      setStatus("Live transcription requires a supported browser with microphone access.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
      });
      const context = new AudioContext();
      await context.resume();
      const source = context.createMediaStreamSource(stream);
      await context.audioWorklet.addModule("/aura-mic-processor.js");
      const worklet = new AudioWorkletNode(context, "aura-mic-processor", {
        numberOfInputs: 1,
        numberOfOutputs: 1,
        channelCount: 1,
        channelCountMode: "explicit",
        outputChannelCount: [1],
      });
      const mute = context.createGain();
      mute.gain.value = 0;
      source.connect(worklet);
      worklet.connect(mute);
      mute.connect(context.destination);

      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const socket = new WebSocket(`${protocol}//${window.location.host}/api/voice/transcribe/stream`);
      recordingAudioRef.current = { stream, context, source, worklet, mute };
      recordingSocketRef.current = socket;
      recordingBufferRef.current = new Float32Array(0);
      commandHandledRef.current = "";
      recordingReadyRef.current = false;
      setRecording(true);
      setStatus("Connecting to live Whisper transcription…");
      onTranscript("", { start: true });

      socket.onopen = () => setStatus("Microphone connected. Preparing live transcription…");
      socket.onmessage = event => {
        let data;
        try { data = JSON.parse(event.data); } catch { return; }
        if (data.event === "ready") {
          recordingReadyRef.current = true;
          setStatus("Listening… live transcription");
        } else if (data.event === "partial") {
          if (data.text?.trim()) {
            handleVoiceTranscript(data.text.trim(), { final: false });
            setStatus("Transcribing live…");
          }
        } else if (data.event === "final") {
          if (data.text?.trim() && !commandHandledRef.current) handleVoiceTranscript(data.text.trim(), { final: true });
          const handledCommand = commandHandledRef.current;
          commandHandledRef.current = "";
          releaseRecordingAudio();
          if (handledCommand === "sleep") {
            setStatus("Jarvis is sleeping. Wake word is active.");
            window.setTimeout(() => { if (!wakeEnabledRef.current) toggleWakeWord(); }, 250);
          } else if (handledCommand) {
            setStatus(handledCommand === "stop" ? "Jarvis stopped." : handledCommand === "read_aloud" ? "Read Aloud command executed." : "Read Aloud stopped.");
          } else {
            setStatus(data.text?.trim() ? "Live transcription added to message" : "No speech detected");
          }
        } else if (data.event === "error") {
          releaseRecordingAudio();
          setRecording(false);
          setStatus(data.message || "Live transcription failed");
        }
      };
      socket.onerror = () => {
        releaseRecordingAudio();
        setRecording(false);
        setStatus("Cannot connect to AURA live transcription.");
      };
      socket.onclose = () => {
        if (recordingAudioRef.current) {
          releaseRecordingAudio();
          setRecording(false);
        }
      };

      worklet.port.onmessage = audioEvent => {
        if (!recordingReadyRef.current || socket.readyState !== WebSocket.OPEN) return;
        const downsampled = downsampleTo16k(audioEvent.data, context.sampleRate);
        const previous = recordingBufferRef.current;
        const combined = new Float32Array(previous.length + downsampled.length);
        combined.set(previous);
        combined.set(downsampled, previous.length);
        let offset = 0;
        while (combined.length - offset >= FRAME_SAMPLES && socket.readyState === WebSocket.OPEN) {
          socket.send(toPcm16(combined.subarray(offset, offset + FRAME_SAMPLES)).buffer);
          offset += FRAME_SAMPLES;
        }
        recordingBufferRef.current = combined.slice(offset);
      };
    } catch (error) {
      releaseRecordingAudio();
      setRecording(false);
      setStatus(error.name === "NotAllowedError" ? "Microphone permission was denied." : error.message);
    }
  }

  function releaseWakeAudio() {
    const resources = wakeAudioRef.current;
    wakeAudioRef.current = null;
    if (resources) {
      try { resources.worklet.disconnect(); } catch {}
      try { resources.source.disconnect(); } catch {}
      try { resources.mute.disconnect(); } catch {}
      resources.stream.getTracks().forEach(track => track.stop());
      resources.context.close().catch(() => {});
    }
    const socket = wakeSocketRef.current;
    wakeSocketRef.current = null;
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
  }

  function stopWakeWord() {
    wakeEnabledRef.current = false;
    wakeReadyRef.current = false;
    releaseWakeAudio();
    wakeBufferRef.current = new Float32Array(0);
    setWakeEnabled(false);
  }

  async function toggleWakeWord() {
    if (wakeEnabledRef.current) {
      stopWakeWord();
      setStatus("Wake-word listening disabled");
      return;
    }
    if (recording) {
      setRecording(false);
      const activeSocket = recordingSocketRef.current;
      if (activeSocket?.readyState === WebSocket.OPEN) activeSocket.send(JSON.stringify({ event: "stop" }));
      else releaseRecordingAudio();
      setStatus("Finishing live transcription before wake-word mode…");
      return;
    }
    if (speaking) stopSpeaking();
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext || !window.WebSocket) {
      setStatus("Offline wake-word listening requires a supported browser with microphone access.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
      });
      const context = new AudioContext();
      await context.resume();
      const source = context.createMediaStreamSource(stream);
      await context.audioWorklet.addModule("/aura-mic-processor.js");
      const worklet = new AudioWorkletNode(context, "aura-mic-processor", {
        numberOfInputs: 1,
        numberOfOutputs: 1,
        channelCount: 1,
        channelCountMode: "explicit",
        outputChannelCount: [1],
      });
      const mute = context.createGain();
      mute.gain.value = 0;
      source.connect(worklet);
      worklet.connect(mute);
      mute.connect(context.destination);

      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const socket = new WebSocket(`${protocol}//${window.location.host}/api/voice/wake`);
      socket.binaryType = "arraybuffer";
      wakeAudioRef.current = { stream, context, source, worklet, mute };
      wakeSocketRef.current = socket;
      wakeEnabledRef.current = true;
      wakeReadyRef.current = false;
      wakeBufferRef.current = new Float32Array(0);
      setWakeEnabled(true);
      setStatus("Loading offline Hey Jarvis model…");

      socket.onopen = () => setStatus("Connected. Preparing wake-word model…");
      socket.onmessage = event => {
        let data;
        try { data = JSON.parse(event.data); } catch { return; }
        if (data.event === "loading") {
          setStatus(data.message || "Loading offline wake-word model…");
        } else if (data.event === "ready") {
          wakeReadyRef.current = true;
          setStatus("Listening offline for “Hey Jarvis”…");
        } else if (data.event === "audio_level") {
          setStatus(`Listening… mic ${Math.round((data.rms || 0) * 100)}% · peak ${Math.round((data.peak || 0) * 100)}% · wake score ${(data.score || 0).toFixed(3)}`);
        } else if (data.event === "wake_detected") {
          setStatus("Hey Jarvis detected. Speak your command…");
          stopWakeWord();
          window.setTimeout(() => toggleRecording(), 350);
        } else if (data.event === "error") {
          setStatus(data.message || "Wake-word detector error");
          stopWakeWord();
        }
      };
      socket.onerror = () => setStatus("Cannot connect to the offline wake-word service.");
      socket.onclose = () => {
        if (wakeEnabledRef.current) {
          setStatus("Wake-word connection closed.");
          stopWakeWord();
        }
      };

      worklet.port.onmessage = audioEvent => {
        if (!wakeEnabledRef.current || !wakeReadyRef.current || socket.readyState !== WebSocket.OPEN) return;
        const mono = audioEvent.data;
        const downsampled = downsampleTo16k(mono, context.sampleRate);
        const previous = wakeBufferRef.current;
        const combined = new Float32Array(previous.length + downsampled.length);
        combined.set(previous);
        combined.set(downsampled, previous.length);
        let offset = 0;
        while (combined.length - offset >= FRAME_SAMPLES && socket.readyState === WebSocket.OPEN) {
          const pcm = toPcm16(combined.subarray(offset, offset + FRAME_SAMPLES));
          socket.send(pcm.buffer);
          offset += FRAME_SAMPLES;
        }
        wakeBufferRef.current = combined.slice(offset);
      };
    } catch (error) {
      stopWakeWord();
      setStatus(error.name === "NotAllowedError" ? "Microphone permission was denied." : error.message);
    }
  }

  function stopSpeaking() {
    speechAbortRef.current?.abort();
    speechAbortRef.current = null;
    const audio = speechAudioRef.current;
    speechAudioRef.current = null;
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
    if (speechUrlRef.current) {
      URL.revokeObjectURL(speechUrlRef.current);
      speechUrlRef.current = null;
    }
    setSpeaking(false);
    setStatus("");
  }

  function stopVoice() {
    setVoiceMenuOpen(false);
    const wasWakeEnabled = wakeEnabledRef.current;
    const wasRecording = recording;
    if (wasWakeEnabled) stopWakeWord();
    if (wasRecording) {
      setRecording(false);
      setStatus("Finishing live transcription…");
      const socket = recordingSocketRef.current;
      if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ event: "stop" }));
      } else {
        releaseRecordingAudio();
        setStatus("Voice listening stopped");
      }
    } else if (wasWakeEnabled) {
      setStatus("Wake-word listening stopped");
    } else {
      setStatus("Voice listening is already stopped");
    }
  }

  async function speakLatest() {
    if (speaking) {
      stopSpeaking();
      return;
    }
    if (!latestAssistantText.trim()) return;
    const controller = new AbortController();
    speechAbortRef.current = controller;
    setSpeaking(true);
    setStatus("Generating spoken response…");
    try {
      const response = await fetch("/api/voice/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: latestAssistantText.slice(0, 5000) }),
        signal: controller.signal
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Text-to-speech failed");
      }
      const url = URL.createObjectURL(await response.blob());
      if (controller.signal.aborted) {
        URL.revokeObjectURL(url);
        return;
      }
      speechUrlRef.current = url;
      const audio = new Audio(url);
      speechAudioRef.current = audio;
      audio.onended = () => stopSpeaking();
      audio.onerror = () => {
        stopSpeaking();
        setStatus("Audio playback failed");
      };
      await audio.play();
      if (!controller.signal.aborted) setStatus("Speaking…");
    } catch (error) {
      if (error.name !== "AbortError") {
        setSpeaking(false);
        setStatus(error.message);
      }
    }
  }

  return (
    <div className="aura-voice-controls">
      <div className="aura-voice-menu-wrap">
        <button type="button" className={(recording || wakeEnabled) ? "aura-voice-btn is-active" : "aura-voice-btn"} onClick={() => setVoiceMenuOpen(v => !v)} aria-label="Voice options" aria-expanded={voiceMenuOpen} title="Voice options">
          {(recording || wakeEnabled) ? <Radio size={17} /> : <Mic size={17} />}
        </button>
        {voiceMenuOpen && <div className="aura-voice-menu" role="menu">
          <button type="button" role="menuitem" onClick={() => { setVoiceMenuOpen(false); if (!recording) toggleRecording(); }}><Mic size={16} /> Live Transcription {recording ? "· Active" : ""}</button>
          <button type="button" role="menuitem" onClick={() => { setVoiceMenuOpen(false); if (!wakeEnabled) toggleWakeWord(); }}><Radio size={16} /> Wake Word · Hey Jarvis {wakeEnabled ? "· Active" : ""}</button>
          <button type="button" role="menuitem" onClick={stopVoice} disabled={!recording && !wakeEnabled}><Square size={15} /> Stop voice</button>
        </div>}
      </div>
      <button type="button" className={speaking ? "aura-voice-btn is-active" : "aura-voice-btn"} onClick={speakLatest} disabled={!latestAssistantText.trim()} aria-label={speaking ? "Stop reading AURA response" : "Read latest AURA response aloud"} title={speaking ? "Stop reading" : "Read latest response aloud"}>
        {speaking ? <VolumeX size={17} /> : <Volume2 size={17} />}
      </button>
      {status && <span className="aura-voice-status" role="status">{status}</span>}
    </div>
  );
}
