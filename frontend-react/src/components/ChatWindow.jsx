import { useState, useEffect, useRef } from "react";
import { ArrowUp } from "lucide-react";
import VoiceControls from "./VoiceControls";
import Message from "./Message";
import DotMatrixPulse from "./DotMatrixPulse";
import { getMessages, streamChat } from "../services/api";

const STARTER_PROMPTS = [
  {
    label: "Summarize memories",
    prompt: "Summarize what you know about my current setup and preferences.",
  },
  {
    label: "Architecture checklist",
    prompt: "Give me a concise checklist for building a clean FastAPI + React AI app.",
  },
  {
    label: "Python helper",
    prompt: "Write a clean Python utility to compute rolling averages on time-series data.",
  },
  {
    label: "UI brainstorm",
    prompt: "Suggest 3 minimal monochrome UI improvements for an AI workspace.",
  },
];

function ChatWindow({
  conversationId,
  onConversationUpdated,
  activeModel,
  activeProvider = "ollama",
  backendOnline,
  onGeneratingChange,
  previewMessages = [],
  onPreviewMessagesChange,
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [hasReceivedToken, setHasReceivedToken] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [pulseMode, setPulseMode] = useState("idle");
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);
  const voiceBaseInputRef = useRef("");

  useEffect(() => {
    onGeneratingChange?.(loading);
  }, [loading, onGeneratingChange]);

  useEffect(() => {
    let cancelled = false;

    async function loadHistory() {
      setHistoryLoading(true);

      if (!backendOnline) {
        setMessages(previewMessages);
        setHistoryLoading(false);
        return;
      }

      setMessages([]);
      try {
        const result = await getMessages(conversationId);
        if (!cancelled) {
          setMessages(
            (result.messages || []).map((item) => ({
              role: item.role,
              content: item.content,
            }))
          );
        }
      } catch (error) {
        if (!cancelled) {
          console.error("History loading failed:", error);
        }
      } finally {
        if (!cancelled) {
          setHistoryLoading(false);
        }
      }
    }

    loadHistory();
    return () => {
      cancelled = true;
    };
  }, [conversationId, backendOnline]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [input]);

  async function runPreviewReply(userText) {
    const simulated =
      `Preview Mode Response (${activeModel || "Local Model"}):\n\n` +
      `Received prompt: "${userText}"\n\n` +
      `Start or reconnect the AURA FastAPI backend on http://127.0.0.1:8000 to stream live Ollama responses and persist conversations and long-term memories.`;

    const tokens = simulated.split(/(\s+)/);
    for (let i = 0; i < tokens.length; i++) {
      await new Promise((r) => setTimeout(r, 22));
      if (i === 0) setHasReceivedToken(true);
      setMessages((prev) => {
        const updated = [...prev];
        const lastIdx = updated.length - 1;
        updated[lastIdx] = {
          ...updated[lastIdx],
          content: updated[lastIdx].content + tokens[i],
        };
        onPreviewMessagesChange?.(conversationId, updated);
        return updated;
      });
    }
  }

  async function handleSend(overrideText = null) {
    const text = (overrideText ?? input).trim();
    if (!text || loading || historyLoading) return;

    const initialNext = [
      ...messages,
      { role: "user", content: text },
      { role: "assistant", content: "" },
    ];
    setMessages(initialNext);
    if (!backendOnline) {
      onPreviewMessagesChange?.(conversationId, initialNext);
    }

    if (overrideText === null) setInput("");
    setLoading(true);
    setHasReceivedToken(false);
    setPulseMode("thinking");

    if (!backendOnline) {
      try {
        await new Promise((r) => setTimeout(r, 650));
        setPulseMode("streaming");
        await runPreviewReply(text);
      } finally {
        setLoading(false);
        setPulseMode("idle");
      }
      return;
    }

    let receivedToken = false;
    try {
      await streamChat(conversationId, text, (token) => {
        if (!receivedToken) {
          receivedToken = true;
          setHasReceivedToken(true);
          setPulseMode("streaming");
        }
        setMessages((prev) => {
          const updated = [...prev];
          const lastIndex = updated.length - 1;
          updated[lastIndex] = {
            ...updated[lastIndex],
            content: updated[lastIndex].content + token,
          };
          return updated;
        });
      }, activeModel, activeProvider);

      if (!receivedToken) {
        setMessages((prev) => {
          const updated = [...prev];
          const lastIndex = updated.length - 1;
          updated[lastIndex] = {
            ...updated[lastIndex],
            content: "AURA returned an empty response. Please try again.",
          };
          return updated;
        });
      }

      await onConversationUpdated?.();
    } catch (error) {
      console.error("Streaming error:", error);
      setMessages((prev) => {
        const updated = [...prev];
        const lastIndex = updated.length - 1;
        updated[lastIndex] = {
          ...updated[lastIndex],
          content: "AURA streaming failed: " + error.message,
        };
        return updated;
      });
    } finally {
      setLoading(false);
      setPulseMode("idle");
    }
  }

  return (
    <div className="gpt-chat-stage">
      <div className="gpt-messages-scroll">
        {historyLoading ? (
          <div className="gpt-empty-state">
            <DotMatrixPulse
              cols={128}
              rows={16}
              gap={1.5}
              baseRadius={0.5}
              maxRadius={2.5}
              mode="thinking"
              interactive={false}
            />
            <p className="gpt-muted-mono font-mono">Loading conversation...</p>
          </div>
        ) : messages.length === 0 ? (
          <div className="gpt-empty-state">
            <div className="gpt-hero-matrix">
              <DotMatrixPulse
                cols={64}
                rows={64}
                gap={6}
                baseRadius={0.5}
                maxRadius={2.5}
                mode={pulseMode}
                interactive={true}
              />
            </div>

            <div className="gpt-hero-copy">
              <h1>What can I help with?</h1>
              <p>
                Private local intelligence via{" "}
                <span className="font-mono">{activeModel || "Ollama"}</span> · Click
                the matrix to emit a pulse
              </p>
            </div>

            <div className="gpt-starter-grid">
              {STARTER_PROMPTS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  className="gpt-starter-chip"
                  onClick={() => handleSend(item.prompt)}
                  disabled={loading || historyLoading}
                >
                  <strong>{item.label}</strong>
                  <span>{item.prompt}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="gpt-thread">
            {messages.map((message, index) => (
              <Message key={index} message={message} />
            ))}

            {loading && !hasReceivedToken && (
              <div className="gpt-thinking-row animate-fade-in">
                <div className="gpt-thinking-orb">
                  <DotMatrixPulse
                    cols={24}
                    rows={24}
                    gap={3}
                    baseRadius={0.5}
                    maxRadius={1.5}
                    ringWidth={0.28}
                    mode="thinking"
                    interactive={false}
                  />
                </div>
                <span className="gpt-thinking-text font-mono">
                  AURA is thinking...
                </span>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* ChatGPT-style Bottom Floating Composer */}
      <div className="gpt-composer-dock">
        <div className="gpt-composer-pill">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder="Message AURA..."
            rows={1}
            disabled={historyLoading || loading}
          />

          <VoiceControls
            onTranscript={(transcript, meta = {}) => {
              if (meta.start) {
                voiceBaseInputRef.current = input;
                return;
              }
              const base = voiceBaseInputRef.current;
              const separator = base.trim() ? "\\n" : "";
              setInput(`${base}${separator}${transcript}`);
              textareaRef.current?.focus();
            }}
            latestAssistantText={messages.filter((item) => item.role === "assistant" && item.content).at(-1)?.content || ""}
            disabled={loading || historyLoading}
          />

          <button
            type="button"
            className="gpt-send-circle"
            onClick={() => handleSend()}
            disabled={loading || historyLoading || !input.trim()}
            aria-label="Send message"
          >
            <ArrowUp size={17} strokeWidth={2.5} />
          </button>
        </div>

        <p className="gpt-disclaimer">
          AURA runs locally on Ollama · Conversations are stored on this device
        </p>
      </div>
    </div>
  );
}

export default ChatWindow;
