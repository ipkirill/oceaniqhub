import { type FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  deleteWaterChange,
  fetchWaterChangePreview,
  fetchWaterChanges,
  logWaterChange,
  type WaterChangeEntry,
  type WaterChangePreview,
} from "../api";
import { PageHeader } from "../components/PageHeader";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";

const CHECKLIST_IDS = [
  "ro",
  "mix",
  "match",
  "drain",
  "fill",
  "salinity",
  "log",
] as const;

function todayISO(): string {
  return new Date().toISOString().slice(0, 10);
}

export function WaterChangePage() {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();
  const params = snap?.parameters;
  const defaultPct = params?.last_water_change_pct ?? 10;
  const [pct, setPct] = useState(String(defaultPct));
  const [doneOn, setDoneOn] = useState(todayISO());
  const [note, setNote] = useState("");
  const [preview, setPreview] = useState<WaterChangePreview | null>(null);
  const [entries, setEntries] = useState<WaterChangeEntry[]>([]);
  const [checks, setChecks] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const daysSince = useMemo(() => {
    if (!params?.last_water_change_on) return null;
    const last = new Date(params.last_water_change_on + "T12:00:00");
    const now = new Date();
    return Math.floor((now.getTime() - last.getTime()) / 86400000);
  }, [params?.last_water_change_on]);

  const interval = params?.water_change_interval_days ?? 14;
  const due = daysSince != null && daysSince >= interval;

  const load = useCallback(async () => {
    try {
      const rows = await fetchWaterChanges();
      setEntries(rows);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "error");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (params?.last_water_change_pct != null) {
      setPct(String(params.last_water_change_pct));
    }
  }, [params?.last_water_change_pct]);

  useEffect(() => {
    const n = Number(pct);
    if (!Number.isFinite(n) || n <= 0 || n > 100) {
      setPreview(null);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void fetchWaterChangePreview(n)
        .then((p) => {
          if (!cancelled) setPreview(p);
        })
        .catch(() => {
          if (!cancelled) setPreview(null);
        });
    }, 200);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [pct]);

  const toggleCheck = (id: string) => {
    setChecks((c) => ({ ...c, [id]: !c[id] }));
  };

  const onComplete = async (e: FormEvent) => {
    e.preventDefault();
    const n = Number(pct);
    if (!Number.isFinite(n) || n <= 0 || n > 100) {
      setError(t("wc.err.pct"));
      return;
    }
    setBusy(true);
    try {
      await logWaterChange({
        done_on: doneOn,
        pct: n,
        volume_l: preview?.volume_l,
        salt_g: preview?.salt_g,
        note: note.trim() || undefined,
      });
      setNote("");
      setDoneOn(todayISO());
      setChecks({});
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "error");
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (id: string) => {
    if (!window.confirm(t("wc.confirm_delete"))) return;
    setBusy(true);
    try {
      await deleteWaterChange(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "error");
    } finally {
      setBusy(false);
    }
  };

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  return (
    <div className="page">
      <PageHeader
        title={t("wc.title")}
        lead={t("wc.lead")}
        badge={
          due
            ? t("wc.status.due", { days: String(daysSince ?? 0) })
            : t("wc.status.ok", {
                days: String(daysSince ?? 0),
                due_in: String(interval - (daysSince ?? 0)),
              })
        }
        badgeWarn={due}
        backTo="/"
      />

      <section className="section">
        <h2>{t("wc.calc.title")}</h2>
        <form className="tests-form" onSubmit={(e) => void onComplete(e)}>
          <label className="field">
            <span>{t("wc.field.date")}</span>
            <input type="date" value={doneOn} onChange={(e) => setDoneOn(e.target.value)} />
          </label>
          <label className="field">
            <span>{t("wc.field.pct")}</span>
            <input
              type="number"
              min={0.1}
              max={100}
              step={0.5}
              value={pct}
              onChange={(e) => setPct(e.target.value)}
            />
          </label>
          <label className="field field-wide">
            <span>{t("wc.field.note")}</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          <div className="wc-preview field-wide">
            <div className="derived">
              <div className="sensor-name">{t("wc.preview.volume")}</div>
              <div className="sensor-value">
                {preview ? `${preview.volume_l} L` : "—"}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("wc.preview.salt")}</div>
              <div className="sensor-value">
                {preview ? `${preview.salt_g} g` : "—"}
              </div>
              <div className="hint">
                {preview
                  ? t("wc.preview.salt_hint", {
                      rate: String(preview.salt_g_per_l),
                      ppt: String(preview.target_salinity_ppt),
                    })
                  : ""}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("wc.preview.temp")}</div>
              <div className="sensor-value">
                {preview ? `${preview.target_temp_c} °C` : "—"}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("wc.preview.tank")}</div>
              <div className="sensor-value">
                {preview ? `${preview.tank_volume_l} L` : "—"}
              </div>
            </div>
          </div>
          <div className="dev-actions">
            <button type="submit" className="btn" disabled={busy}>
              {busy ? t("btn.saving") : t("wc.complete")}
            </button>
          </div>
        </form>
        {error ? <p className="form-error">{error}</p> : null}
      </section>

      <section className="section">
        <h2>{t("wc.checklist.title")}</h2>
        <p className="lead">{t("wc.checklist.lead")}</p>
        <ul className="wc-checklist">
          {CHECKLIST_IDS.map((id) => (
            <li key={id}>
              <label className="wc-check">
                <input
                  type="checkbox"
                  checked={!!checks[id]}
                  onChange={() => toggleCheck(id)}
                />
                <span>{t(`wc.check.${id}`)}</span>
              </label>
            </li>
          ))}
        </ul>
      </section>

      <section className="section">
        <h2>{t("wc.history.title")}</h2>
        {entries.length === 0 ? (
          <div className="ams-empty soft">{t("wc.empty")}</div>
        ) : (
          <div className="tests-table-wrap">
            <table className="tests-table">
              <thead>
                <tr>
                  <th>{t("wc.field.date")}</th>
                  <th>{t("wc.field.pct")}</th>
                  <th>{t("wc.preview.volume")}</th>
                  <th>{t("wc.preview.salt")}</th>
                  <th>{t("wc.field.note")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {entries.map((e) => (
                  <tr key={e.id}>
                    <td>
                      {new Date(e.done_on + "T12:00:00").toLocaleDateString(
                        locale === "ru" ? "ru-RU" : "en-GB",
                      )}
                    </td>
                    <td>{e.pct}%</td>
                    <td>{e.volume_l} L</td>
                    <td>{e.salt_g} g</td>
                    <td className="note-cell">{e.note || "—"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={busy}
                        onClick={() => void onDelete(e.id)}
                      >
                        {t("wc.delete")}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
