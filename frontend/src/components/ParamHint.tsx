import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useLocale } from "../hooks/useLocale";

type ParamHintProps = {
  helpKey: string;
  className?: string;
};

export function ParamHint({ helpKey, className = "" }: ParamHintProps) {
  const { t } = useLocale();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLSpanElement>(null);
  const panelId = useId();
  const text = t(helpKey);

  useEffect(() => {
    if (!open) return;
    const onDoc = (ev: MouseEvent) => {
      if (!rootRef.current?.contains(ev.target as Node)) setOpen(false);
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!text || text === helpKey) return null;

  return (
    <span className={`param-hint ${className}`} ref={rootRef}>
      <button
        type="button"
        className="param-hint-btn"
        aria-label={t("hint.open")}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
      >
        ?
      </button>
      {open ? (
        <span className="param-hint-pop" id={panelId} role="tooltip">
          <span className="param-hint-pop-text">{text}</span>
        </span>
      ) : null}
    </span>
  );
}

export function LabelWithHint({
  label,
  helpKey,
  children,
  className = "",
}: {
  label: ReactNode;
  helpKey: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={className}>
      <span className="label-row">
        <span>{label}</span>
        <ParamHint helpKey={helpKey} />
      </span>
      {children}
    </label>
  );
}
