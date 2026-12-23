import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Volume2, VolumeX, Radio, Square } from "lucide-react";
import "./VoiceControls.css";

const SpeechRecognition = typeof window !== "undefined"
  ? (window.SpeechRecognition || window.webkitSpeechRecognition)
  : null;

export default function VoiceControls({ onTranscript, latestAssistantText = "", disabled = false }) {
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const wakeRef = useRef(null);
  const wakeEnabledRef = useRef(false);
  const wakeRestartRef = useRef(null);
  const [recording, setRecording] = useState(false);
  const [wakeEnabled, setWakeEnabled] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [status, setStatus] = useState("");

  useEffect(() => () => {
    wakeEnabledRef.current = false;
    if (wakeRestartRef.current) clearTimeout(wakeRestartRef.current);
    recorderRef.current?.stream?.getTracks().forEach(track => track.stop());
    try { wakeRef.current?.stop(); } catch { /* Recognition may already be stopped. */ }
  }, []);

  async function toggleRecording() {
    if (recording) {
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setStatus("Audio recording is not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
      });
      const mimeType = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg"].find(type => MediaRecorder.isTypeSupported(type));
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      recorderRef.current = recorder;
      chunksRef.current = [];
      recorder.ondataavailable = event => { if (event.data.size) chunksRef.current.push(event.data); };
      recorder.onstop = async () => {
        stream.getTracks().forEach(track => track.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (!blob.size) return;
        setStatus("Transcribing with AURA…");
        const form = new FormData();
        const extension = recorder.mimeType.includes("ogg") ? "ogg" : "webm";
        form.append("file", blob, `aura-recording.${extension}`);
        try {
          const response = await fetch("/api/voice/transcribe", { method: "POST", body: form });
          const data = await response.json();
          if (!response.ok) throw new Error(data.detail || "Transcription failed");
          if (data.text?.trim()) onTranscript(data.text.trim());
          setStatus(data.text?.trim() ? "Transcription added to message" : "No speech detected");
        } catch (error) {
          setStatus(error.message);
        }
      };
      recorder.start();
      setRecording(true);
      setStatus("Recording… press stop when finished.");
    } catch (error) {
      setStatus(error.name === "NotAllowedError" ? "Microphone permission was denied." : error.message);
    }
  }

  function stopWakeWord() {
    wakeEnabledRef.current = false;
    if (wakeRestartRef.current) clearTimeout(wakeRestartRef.current);
    wakeRestartRef.current = null;
    try { wakeRef.current?.stop(); } catch { /* Recognition may already be stopped. */ }
    wakeRef.current = null;
    setWakeEnabled(false);
  }

  function toggleWakeWord() {
    if (wakeEnabledRef.current) {
      stopWakeWord();
      setStatus("Wake word disabled");
      return;
    }
    if (!SpeechRecognition) {
      setStatus("Wake-word listening is unavailable. Use Chrome or Edge and allow microphone access.");
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.maxAlternatives = 3;
    recognition.lang = "en-US";
    wakeRef.current = recognition;
    wakeEnabledRef.current = true;

    recognition.onresult = event => {
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        if (!result.isFinal) continue;
        const spoken = Array.from(result).map(item => item.transcript || "").join(" ").trim();
        const normalized = spoken.toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
        const match = normalized.match(/\bhey\s+aura\b/);
        if (!match) continue;

        const command = normalized.slice(match.index + match[0].length).trim();
        setStatus("Hey AURA detected");
        if (command) onTranscript(command);
        else setStatus("AURA activated. Speak your command after the wake word.");
      }
    };

    recognition.onerror = event => {
      setStatus(`Wake-word listener: ${event.error}`);
      if (["not-allowed", "service-not-allowed", "audio-capture"].includes(event.error)) {
        stopWakeWord();
      }
    };
    recognition.onend = () => {
      if (wakeEnabledRef.current && wakeRef.current === recognition) {
        wakeRestartRef.current = setTimeout(() => {
          if (!wakeEnabledRef.current || wakeRef.current !== recognition) return;
          try { recognition.start(); } catch { /* Browser may still be restarting. */ }
        }, 500);
      }
    };

    try {
      recognition.start();
      setWakeEnabled(true);
      setStatus('Listening for “Hey AURA”… keep this tab open.');
    } catch (error) {
      stopWakeWord();
      setStatus(error.message);
    }
  }

  async function speakLatest() {
    if (!latestAssistantText.trim() || speaking) return;
    setSpeaking(true);
    setStatus("Generating spoken response…");
    try {
      const response = await fetch("/api/voice/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: latestAssistantText.slice(0, 5000) })
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Text-to-speech failed");
      }
      const url = URL.createObjectURL(await response.blob());
      const audio = new Audio(url);
      audio.onended = () => { URL.revokeObjectURL(url); setSpeaking(false); setStatus(""); };
      audio.onerror = () => { URL.revokeObjectURL(url); setSpeaking(false); setStatus("Audio playback failed"); };
      await audio.play();
      setStatus("Speaking…");
    } catch (error) {
      setSpeaking(false);
      setStatus(error.message);
    }
  }

  return (
    <div className="aura-voice-controls">
      <button type="button" className={recording ? "aura-voice-btn is-active" : "aura-voice-btn"}
        onClick={toggleRecording} disabled={disabled && !recording}
        aria-label={recording ? "Stop recording" : "Record voice message"}
        title={recording ? "Stop recording" : "Record voice message"}>
        {recording ? <Square size={16} /> : <Mic size={17} />}
      </button>
      <button type="button" className={wakeEnabled ? "aura-voice-btn is-active" : "aura-voice-btn"}
        onClick={toggleWakeWord} aria-label={wakeEnabled ? "Disable Hey AURA wake word" : "Enable Hey AURA wake word"}
        title={wakeEnabled ? "Disable Hey AURA" : "Enable Hey AURA"}>
        {wakeEnabled ? <Radio size={17} /> : <MicOff size={17} />}
      </button>
      <button type="button" className="aura-voice-btn" onClick={speakLatest}
        disabled={!latestAssistantText.trim() || speaking}
        aria-label="Read latest AURA response aloud" title="Read latest response aloud">
        {speaking ? <VolumeX size={17} /> : <Volume2 size={17} />}
      </button>
      {status && <span className="aura-voice-status" role="status">{status}</span>}
    </div>
  );
}
