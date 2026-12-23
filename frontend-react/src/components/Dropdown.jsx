import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown } from "lucide-react";
import "./Dropdown.css";

/**
 * Accessible dropdown rendered in a body portal so chat content and ancestor
 * stacking/overflow contexts cannot cover or clip the option list.
 */
export default function Dropdown({ value, options = [], onChange, ariaLabel, className = "", disabled = false }) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState(null);
  const rootRef = useRef(null);
  const triggerRef = useRef(null);
  const menuRef = useRef(null);
  const selected = options.find((option) => option.value === value);
  const alignRight = className.includes("aura-theme-dropdown");

  const updatePosition = () => {
    const trigger = triggerRef.current;
    if (!trigger) return;
    const rect = trigger.getBoundingClientRect();
    const minimumWidth = className.includes("gpt-local-model-dropdown") ? 190 : alignRight ? 130 : 155;\n    const menuWidth = Math.max(rect.width, minimumWidth);
    const left = alignRight
      ? Math.max(12, Math.min(window.innerWidth - menuWidth - 12, rect.right - menuWidth))
      : Math.max(12, Math.min(window.innerWidth - menuWidth - 12, rect.left));
    const estimatedHeight = Math.min(Math.max(options.length * 42 + 12, 90), 320);
    const below = window.innerHeight - rect.bottom;
    const top = below < estimatedHeight + 12 && rect.top > estimatedHeight
      ? Math.max(12, rect.top - estimatedHeight - 7)
      : Math.min(window.innerHeight - 60, rect.bottom + 7);
    setPosition({ top, left, minWidth: menuWidth });
  };

  useLayoutEffect(() => {
    if (!open) return undefined;
    updatePosition();
    const reposition = () => updatePosition();
    window.addEventListener("resize", reposition);
    window.addEventListener("scroll", reposition, true);
    return () => {
      window.removeEventListener("resize", reposition);
      window.removeEventListener("scroll", reposition, true);
    };
  }, [open, options.length, alignRight]);

  useEffect(() => {
    if (!open) return undefined;
    const onPointerDown = (event) => {
      if (!rootRef.current?.contains(event.target) && !menuRef.current?.contains(event.target)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const menu = open && position && typeof document !== "undefined"
    ? createPortal(
        <div
          ref={menuRef}
          className={`aura-dropdown-menu ${className}`}
          role="listbox"
          aria-label={ariaLabel}
          style={position}
        >
          {options.map((option) => (
            <button
              type="button"
              role="option"
              aria-selected={option.value === value}
              key={option.value}
              className={`aura-dropdown-option ${option.value === value ? "is-selected" : ""}`}
              onClick={() => {
                onChange(option.value);
                setOpen(false);
              }}
            >
              <span>{option.label}</span>
              {option.value === value && <Check size={14} />}
            </button>
          ))}
        </div>,
        document.body
      )
    : null;

  return (
    <div className={`aura-dropdown ${className}`} ref={rootRef}>
      <button
        ref={triggerRef}
        type="button"
        className="aura-dropdown-trigger"
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        disabled={disabled}
        onClick={() => setOpen((current) => !current)}
      >
        <span>{selected?.label ?? value}</span>
        <ChevronDown size={14} className={open ? "is-open" : ""} />
      </button>
      {menu}
    </div>
  );
}
