import { type FormEvent, useCallback, useEffect, useState } from "react";
import {
  createTest,
  deleteTest,
  fetchChemistryBalance,
  fetchChemistryDefaults,
  fetchChemistryDosePreview,
  fetchTestTrends,
  fetchTests,
  type ChemistryBalance,
  type ChemistryDosePreview,
  type ChemistryMetric,
  type DriftHint,
  type TestEntry,
  type TrendsSnapshot,
} from "../api";
import { PageHeader } from "../components/PageHeader";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";
import { TrendChart } from "../lib/format";

const METRICS: Array<{
  key: "alk_dkh" | "ca_ppm" | "mg_ppm" | "no3_ppm" | "po4_ppm";
  series: string;
  step: string;
  unit: string;
}> = [
  { key: "alk_dkh", series: "alk", step: "0.1", unit: "dKH" },
  { key: "ca_ppm", series: "ca", step: "1", unit: "ppm" },
  { key: "mg_ppm", series: "mg", step: "1", unit: "ppm" },
  { key: "no3_ppm", series: "no3", step: "0.1", unit: "ppm" },
  { key: "po4_ppm", series: "po4", step: "0.01", unit: "ppm" },
];

const DOSE_METRICS: ChemistryMetric[] = ["alk", "ca", "mg"];

const FALLBACK_IDEALS: Record<ChemistryMetric, number> = { alk: 8, ca: 420, mg: 1300 };
const FALLBACK_STRENGTHS: Record<ChemistryMetric, number> = { alk: 0.1, ca: 1, mg: 1 };

function todayISO(): string {
  return new Date().toISOString().slice(0, 10);
}

function fmtNum(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  return String(v);
}

function driftText(
  t: (key: string, params?: Record<string, string | number>) => string,
  d: DriftHint,
): string {
  if (d.hint === "stable") {
    return t("tests.drift.stable", { label: d.label });
  }
  const arrow = d.hint === "up" ? "↑" : "↓";
  return t("tests.drift.delta", {
    label: d.label,
    arrow,
    delta: String(Math.abs(d.delta)),
    unit: d.unit,
  });
}

export function TestsPage() {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();
  const [windowDays, setWindowDays] = useState<30 | 90>(30);
  const [entries, setEntries] = useState<TestEntry[]>([]);
  const [trends, setTrends] = useState<TrendsSnapshot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [testedOn, setTestedOn] = useState(todayISO());
  const [note, setNote] = useState("");
  const [vals, setVals] = useState<Record<string, string>>({
    alk_dkh: "",
    ca_ppm: "",
    mg_ppm: "",
    no3_ppm: "",
    po4_ppm: "",
  });

  const [balance, setBalance] = useState<ChemistryBalance | null>(null);
  const [doseMetric, setDoseMetric] = useState<ChemistryMetric>("alk");
  const [doseCurrent, setDoseCurrent] = useState("");
  const [doseTarget, setDoseTarget] = useState(String(FALLBACK_IDEALS.alk));
  const [doseVolume, setDoseVolume] = useState("");
  const [doseStrength, setDoseStrength] = useState(String(FALLBACK_STRENGTHS.alk));
  const [doseDays, setDoseDays] = useState("7");
  const [dosePreview, setDosePreview] = useState<ChemistryDosePreview | null>(null);
  const [ideals, setIdeals] = useState(FALLBACK_IDEALS);
  const [strengths, setStrengths] = useState(FALLBACK_STRENGTHS);

  const load = useCallback(async () => {
    try {
      const [list, tr, bal] = await Promise.all([
        fetchTests(windowDays),
        fetchTestTrends(windowDays),
        fetchChemistryBalance(),
      ]);
      setEntries(list);
      setTrends(tr);
      setBalance(bal);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "error");
    }
  }, [windowDays]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void fetchChemistryDefaults()
      .then((d) => {
        setIdeals(d.ideals);
        setStrengths(d.strengths);
        setDoseDays(String(d.days));
      })
      .catch(() => undefined);
  }, []);

  const params = snap?.parameters;
  const paramAlk = params?.alk_dkh;
  const paramCa = params?.ca_ppm;
  const paramMg = params?.mg_ppm;
  const paramVol = params?.tank_volume_l;

  // Prefill when metric changes or latest chemistry values update
  useEffect(() => {
    const cur =
      doseMetric === "alk" ? paramAlk : doseMetric === "ca" ? paramCa : paramMg;
    setDoseCurrent(cur != null ? String(cur) : "");
    setDoseTarget(String(ideals[doseMetric]));
    setDoseStrength(String(strengths[doseMetric]));
  }, [doseMetric, ideals, strengths, paramAlk, paramCa, paramMg]);

  useEffect(() => {
    if (paramVol != null) {
      setDoseVolume((prev) => (prev ? prev : String(paramVol)));
    }
  }, [paramVol]);

  useEffect(() => {
    const current = Number(doseCurrent);
    const target = Number(doseTarget);
    const volume_l = Number(doseVolume);
    const strength = Number(doseStrength);
    const days = Number(doseDays);
    if (
      !Number.isFinite(current) ||
      !Number.isFinite(target) ||
      !Number.isFinite(volume_l) ||
      volume_l <= 0 ||
      !Number.isFinite(strength) ||
      strength <= 0 ||
      !Number.isFinite(days) ||
      days < 1
    ) {
      setDosePreview(null);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void fetchChemistryDosePreview({
        metric: doseMetric,
        current,
        target,
        volume_l,
        strength,
        days: Math.floor(days),
      })
        .then((p) => {
          if (!cancelled) setDosePreview(p);
        })
        .catch(() => {
          if (!cancelled) setDosePreview(null);
        });
    }, 200);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [doseMetric, doseCurrent, doseTarget, doseVolume, doseStrength, doseDays]);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const body: Record<string, string | number> = { tested_on: testedOn };
    let any = false;
    for (const m of METRICS) {
      const raw = vals[m.key]?.trim();
      if (raw) {
        body[m.key] = Number(raw);
        any = true;
      }
    }
    if (note.trim()) body.note = note.trim();
    if (!any) {
      setError(t("tests.err.need_metric"));
      return;
    }
    setBusy(true);
    try {
      await createTest(body as Parameters<typeof createTest>[0]);
      setVals({ alk_dkh: "", ca_ppm: "", mg_ppm: "", no3_ppm: "", po4_ppm: "" });
      setNote("");
      setTestedOn(todayISO());
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "error");
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (id: string) => {
    if (!window.confirm(t("tests.confirm_delete"))) return;
    setBusy(true);
    try {
      await deleteTest(id);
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
        title={t("tests.title")}
        lead={t("tests.lead")}
        badge={t("tests.pill")}
        backTo="/"
      />

      <section className="section">
        <h2>{t("tests.form.title")}</h2>
        <form className="tests-form" onSubmit={(e) => void onSubmit(e)}>
          <label className="field">
            <span>{t("tests.field.date")}</span>
            <input type="date" value={testedOn} onChange={(e) => setTestedOn(e.target.value)} />
          </label>
          {METRICS.map((m) => (
            <label key={m.key} className="field">
              <span>{t(`tests.field.${m.series}`)}</span>
              <input
                type="number"
                step={m.step}
                value={vals[m.key]}
                placeholder={m.unit}
                onChange={(e) => setVals((v) => ({ ...v, [m.key]: e.target.value }))}
              />
            </label>
          ))}
          <label className="field field-wide">
            <span>{t("tests.field.note")}</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          <div className="dev-actions">
            <button type="submit" className="btn" disabled={busy}>
              {busy ? t("btn.saving") : t("tests.form.save")}
            </button>
          </div>
        </form>
        {error ? <p className="form-error">{error}</p> : null}
      </section>

      <section className="section">
        <h2>{t("chem.helpers.title")}</h2>
        <p className="lead">{t("chem.helpers.lead")}</p>

        <h3 className="chem-subhead">{t("chem.balance.title")}</h3>
        {!balance?.has_data ? (
          <p className="lead soft">{t("chem.balance.empty")}</p>
        ) : (
          <>
            {balance.chemistry_tested_on ? (
              <p className="hint">
                {t("chem.balance.tested", {
                  date: new Date(balance.chemistry_tested_on + "T12:00:00").toLocaleDateString(
                    locale === "ru" ? "ru-RU" : "en-GB",
                  ),
                })}
              </p>
            ) : null}
            <ul className="drift-list">
              {balance.hints.map((h) => (
                <li key={h.code + h.severity} className={`drift-item drift-${h.severity === "ok" ? "stable" : h.severity === "warn" ? "down" : "up"}`}>
                  {t(h.code, h.params)}
                </li>
              ))}
            </ul>
          </>
        )}

        <h3 className="chem-subhead">{t("chem.dose.title")}</h3>
        <div className="tests-form chem-dose-form">
          <label className="field">
            <span>{t("chem.dose.metric")}</span>
            <select
              value={doseMetric}
              onChange={(e) => setDoseMetric(e.target.value as ChemistryMetric)}
            >
              {DOSE_METRICS.map((m) => (
                <option key={m} value={m}>
                  {t(`tests.field.${m}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>{t("chem.dose.current")}</span>
            <input
              type="number"
              step="any"
              value={doseCurrent}
              onChange={(e) => setDoseCurrent(e.target.value)}
            />
          </label>
          <label className="field">
            <span>{t("chem.dose.target")}</span>
            <input
              type="number"
              step="any"
              value={doseTarget}
              onChange={(e) => setDoseTarget(e.target.value)}
            />
          </label>
          <label className="field">
            <span>{t("chem.dose.volume")}</span>
            <input
              type="number"
              step="1"
              min="1"
              value={doseVolume}
              onChange={(e) => setDoseVolume(e.target.value)}
            />
          </label>
          <label className="field">
            <span>{t("chem.dose.strength")}</span>
            <input
              type="number"
              step="any"
              min="0.001"
              value={doseStrength}
              onChange={(e) => setDoseStrength(e.target.value)}
            />
          </label>
          <label className="field">
            <span>{t("chem.dose.days")}</span>
            <input
              type="number"
              step="1"
              min="1"
              value={doseDays}
              onChange={(e) => setDoseDays(e.target.value)}
            />
          </label>
        </div>
        <p className="hint">{t("chem.dose.strength_hint")}</p>
        {dosePreview ? (
          <div className="derived-grid host-grid">
            <div className="derived">
              <div className="sensor-name">{t("chem.dose.ml")}</div>
              <div className="sensor-value">
                {dosePreview.already_at_or_above ? "—" : `${dosePreview.ml} ml`}
              </div>
              <div className="hint">
                {dosePreview.already_at_or_above
                  ? t("chem.dose.above")
                  : t("chem.dose.deficit", {
                      deficit: String(dosePreview.deficit),
                      unit: dosePreview.unit,
                    })}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("chem.dose.ml_day")}</div>
              <div className="sensor-value">
                {dosePreview.already_at_or_above ? "—" : `${dosePreview.ml_per_day} ml`}
              </div>
              <div className="hint">
                {dosePreview.days}d · strength {dosePreview.strength}
              </div>
            </div>
          </div>
        ) : null}
        <p className="hint">{t("chem.dose.note")}</p>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2>{t("tests.trends.title")}</h2>
            <p className="lead">{t("tests.trends.lead")}</p>
          </div>
          <div className="filter-row">
            <button
              type="button"
              className={`btn btn-sm${windowDays === 30 ? " active" : ""}`}
              onClick={() => setWindowDays(30)}
            >
              30
            </button>
            <button
              type="button"
              className={`btn btn-sm${windowDays === 90 ? " active" : ""}`}
              onClick={() => setWindowDays(90)}
            >
              90
            </button>
          </div>
        </div>
        {trends?.drift?.length ? (
          <ul className="drift-list">
            {trends.drift.map((d) => (
              <li key={d.metric} className={`drift-item drift-${d.hint}`}>
                {driftText(t, d)}
              </li>
            ))}
          </ul>
        ) : (
          <p className="lead soft">{t("tests.drift.empty")}</p>
        )}
        <div className="trend-grid">
          {METRICS.map((m) => (
            <div key={m.series} className="trend-card">
              <h3>{t(`tests.field.${m.series}`)}</h3>
              <TrendChart points={trends?.series?.[m.series] ?? []} unit={m.unit} />
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2>{t("tests.table.title")}</h2>
        {entries.length === 0 ? (
          <div className="ams-empty soft">{t("tests.empty")}</div>
        ) : (
          <div className="tests-table-wrap">
            <table className="tests-table">
              <thead>
                <tr>
                  <th>{t("tests.field.date")}</th>
                  {METRICS.map((m) => (
                    <th key={m.key}>{t(`tests.field.${m.series}`)}</th>
                  ))}
                  <th>{t("tests.field.note")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {entries.map((e) => (
                  <tr key={e.id}>
                    <td>
                      {new Date(e.tested_on + "T12:00:00").toLocaleDateString(
                        locale === "ru" ? "ru-RU" : "en-GB",
                      )}
                    </td>
                    {METRICS.map((m) => (
                      <td key={m.key}>{fmtNum(e[m.key] as number | null | undefined)}</td>
                    ))}
                    <td className="note-cell">{e.note || "—"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={busy}
                        onClick={() => void onDelete(e.id)}
                      >
                        {t("tests.delete")}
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
