import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Sparkles, Copy, Check } from "lucide-react";
import "./Message.css";

function CodeBlock({ children, ...props }) {
  const [copied, setCopied] = useState(false);
  const codeText = typeof children?.props?.children === "string"
    ? children.props.children.replace(/\\n$/, "")
    : "";

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(codeText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="gpt-code-block">
      <button type="button" className="gpt-code-copy" onClick={copyCode}
        title="Copy code" aria-label="Copy code">
        {copied ? <Check size={13} /> : <Copy size={13} />}
        <span>{copied ? "Copied" : "Copy"}</span>
      </button>
      <pre {...props}>{children}</pre>
    </div>
  );
}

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

  const formattedContent = (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        a: ({ node, ...props }) => (
          <a {...props} target="_blank" rel="noopener noreferrer" />
        ),
        img: () => null,\n        pre: ({ children, ...props }) => <CodeBlock {...props}>{children}</CodeBlock>,
      }}
    >
      {message.content || ""}
    </ReactMarkdown>
  );

  if (isUser) {
    return (
      <div className="gpt-msg-row is-user animate-fade-in">
        <div className="gpt-user-bubble gpt-markdown">
          {formattedContent}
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
        <div className="gpt-assistant-text gpt-markdown">
          {formattedContent}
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
