import { useState } from "react";
import { Sparkles, Copy, Check } from "lucide-react";

function Message({ message }) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";

  async function handleCopy() {
    if (!message.content) return;
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard unavailable
    }
  }

  if (isUser) {
    return (
      <div className="gpt-msg-row is-user animate-fade-in">
        <div className="gpt-user-bubble">
          <p>{message.content}</p>
        </div>
      </div>
    );
  }

  return (
    <article className="gpt-msg-row is-assistant animate-fade-in">
      <div className="gpt-assistant-avatar" aria-hidden="true">
        <Sparkles size={15} />
      </div>

      <div className="gpt-assistant-body">
        <div className="gpt-assistant-text">
          <p>{message.content}</p>
        </div>

        {message.content && (
          <div className="gpt-msg-actions">
            <button
              type="button"
              className="gpt-action-btn"
              onClick={handleCopy}
              title="Copy response"
            >
              {copied ? <Check size={13} /> : <Copy size={13} />}
              <span>{copied ? "Copied" : "Copy"}</span>
            </button>
          </div>
        )}
      </div>
    </article>
  );
}

export default Message;
