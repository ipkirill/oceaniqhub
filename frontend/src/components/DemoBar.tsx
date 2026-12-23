import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiFetch, resetLab, setLabScenario, setMode, startFeed } from "../api";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";

const TEXT = {
  ru: {
    back: "На сайт",
    what: "Демо. Это ваш личный аквариум из симулятора, ломайте смело.",
    leak: "Протечка",
    heat: "Перегрев",
    jug: "Пустая канистра",
    feed: "Кормление",
    fix: "Всё исправить",
    reset: "Начать заново",
    blocked: "В демо это выключено: сохранение файлов и внешние подключения работают только на своём устройстве.",
  },
  en: {
    back: "Back to site",
    what: "Demo. This is your own simulated tank, go ahead and break it.",
    leak: "Leak",
    heat: "Overheat",
    jug: "Empty jug",
    feed: "Feed",
    fix: "Fix everything",
    reset: "Start over",
    blocked: "Disabled in the demo: file storage and outside connections only work on your own device.",
  },
};

/** Shown only in the public demo build (VITE_DEMO). */
export function DemoBar() {
  const { locale } = useLocale();
  const { snap } = useHubContext();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const s = TEXT[locale];

  useEffect(() => {
    let timer: number | undefined;
    const show = () => {
      setBlocked(true);
      window.clearTimeout(timer);
      timer = window.setTimeout(() => setBlocked(false), 5000);
    };
    window.addEventListener("oceaniq-demo-blocked", show);
    return () => {
      window.removeEventListener("oceaniq-demo-blocked", show);
      window.clearTimeout(timer);
    };
  }, []);

  const run = (fn: () => Promise<unknown>) => async () => {
    setBusy(true);
    try {
      await fn();
      navigate("/");
    } catch {
      /* the dashboard itself shows connection problems */
    } finally {
      setBusy(false);
    }
  };

  const troubled = snap ? snap.mode.mode !== "normal" || snap.alarm_panel.active_count > 0 : false;

  return (
    <>
      <aside className="demo-bar" aria-label="Demo">
        <a className="demo-back" href={import.meta.env.VITE_SITE_URL ?? "/"}>
          {s.back}
        </a>
        <p>{s.what}</p>
        <div className="demo-actions">
          <button type="button" disabled={busy} onClick={run(() => setLabScenario("leak", true))}>
            {s.leak}
          </button>
          <button type="button" disabled={busy} onClick={run(() => setLabScenario("overheat", true))}>
            {s.heat}
          </button>
          <button type="button" disabled={busy} onClick={run(() => setLabScenario("ato_empty", true))}>
            {s.jug}
          </button>
          <button type="button" disabled={busy} onClick={run(() => startFeed({ preset: "quick" }))}>
            {s.feed}
          </button>
          <button
            type="button"
            className="demo-fix"
            disabled={busy || !troubled}
            onClick={run(async () => {
              await resetLab();
              await setMode("normal");
            })}
          >
            {s.fix}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={run(async () => {
              await apiFetch(`${import.meta.env.VITE_API_URL ?? ""}/api/demo/reset`, { method: "POST" });
              window.location.assign(import.meta.env.BASE_URL);
            })}
          >
            {s.reset}
          </button>
        </div>
      </aside>
      {blocked ? (
        <div className="demo-toast" role="status">
          {s.blocked}
        </div>
      ) : null}
    </>
  );
}
