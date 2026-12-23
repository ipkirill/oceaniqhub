import { motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  activateScene,
  endFeed,
  extendFeed,
  fetchFeedLog,
  fetchMaintenance,
  foodLanded,
  markMaintenanceDone,
  setActuator,
  setMode,
  startFeed,
  type FeedSession,
  type MaintenanceTask,
} from "../api";
import { PageHeader } from "../components/PageHeader";
import { ParamHint } from "../components/ParamHint";
import { useAuth } from "../hooks/AuthProvider";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";
import { translateNote } from "../i18n";
import { formatValue, LiveChart, Sparkline } from "../lib/format";

const HERO_IDS = ["water_temp", "ph", "salinity", "orp"] as const;
const SAFETY_IDS = ["leak", "float_low", "float_high", "ato_reservoir", "water_level"] as const;
const SECONDARY_GROUPS = ["water", "climate", "power"] as const;

function fmtFeedTime(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function deviceMeta(
  d: {
    config: {
      ato?: unknown;
      doser?: unknown;
      skimmer?: unknown;
    };
    runtime: {
      online: boolean;
      power_on: boolean;
      speed_pct?: number | null;
      mode?: string | null;
      detail?: Record<string, unknown> | null;
    };
  },
  a: { note?: string } | undefined,
  t: (key: string, params?: Record<string, string | number>) => string,
  locale: "ru" | "en",
): string {
  const parts: string[] = [
    d.runtime.online ? t("equipment.online") : t("equipment.offline"),
    d.runtime.power_on ? t("equipment.on") : t("equipment.off"),
  ];
  if (d.runtime.speed_pct != null) parts.push(`${d.runtime.speed_pct}%`);
  if (d.runtime.mode) parts.push(d.runtime.mode);
  if (d.config.ato && d.runtime.detail?.reservoir_l != null) {
    parts.push(`${d.runtime.detail.reservoir_l}L`);
  }
  if (d.config.ato && d.runtime.detail?.days_remaining != null) {
    parts.push(t("ato.days_short", { days: String(d.runtime.detail.days_remaining) }));
  }
  if (d.config.ato && d.runtime.detail?.salinity_locked) {
    parts.push(t("ato.sal_lock_short"));
  }
  if (d.config.doser && d.runtime.detail?.active) {
    parts.push(t("doser.dosing_short"));
  }
  if (d.config.doser && !d.runtime.detail?.active && Array.isArray(d.runtime.detail?.channels)) {
    const chs = d.runtime.detail.channels as Array<{ days_left?: number | null }>;
    const days = chs.map((c) => c.days_left).filter((v): v is number => typeof v === "number");
    if (days.length) parts.push(t("doser.days_short", { days: String(Math.min(...days)) }));
  }
  if (d.config.skimmer && d.runtime.detail?.days_since_cup_clean != null) {
    parts.push(t("skimmer.cup_short", { days: String(d.runtime.detail.days_since_cup_clean) }));
  }
  if (d.config.skimmer && d.runtime.detail?.cup_level_high) {
    parts.push(t("skimmer.level_short", { level: String(d.runtime.detail.cup_level_pct ?? "?") }));
  }
  if (a?.note) {
    const note = translateNote(locale, a.note) || a.note;
    if (note) parts.push(note);
  }
  return parts.join(" · ");
}

export function DashboardPage() {
  const { snap, history } = useHubContext();
  const { locale, t } = useLocale();
  const { canAdmin, openUnlock } = useAuth();
  const [feedLog, setFeedLog] = useState<FeedSession[]>([]);
  const [feedBusy, setFeedBusy] = useState(false);
  const [sceneBusy, setSceneBusy] = useState(false);
  const [maintTasks, setMaintTasks] = useState<MaintenanceTask[]>([]);
  const [maintBusy, setMaintBusy] = useState<string | null>(null);
  const [showMoreSensors, setShowMoreSensors] = useState(false);

  const loadFeedLog = useCallback(async () => {
    try {
      setFeedLog(await fetchFeedLog(5));
    } catch {
      /* ignore */
    }
  }, []);

  const loadMaint = useCallback(async () => {
    try {
      setMaintTasks(await fetchMaintenance());
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    void loadFeedLog();
    void loadMaint();
  }, [loadFeedLog, loadMaint, snap?.mode.mode, snap?.timestamp]);

  const dueMaint = useMemo(() => maintTasks.filter((task) => task.due), [maintTasks]);

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  const byId = Object.fromEntries(snap.sensors.map((s) => [s.id, s]));
  const sensorLabel = (id: string) => t(`sensor.${id}`);
  const activeMode = snap.mode.mode;
  const feeding = activeMode === "feed";
  const heroSet = new Set<string>(HERO_IDS);

  const runFeed = async (fn: () => Promise<unknown>) => {
    if (!canAdmin) {
      openUnlock("admin");
      return;
    }
    setFeedBusy(true);
    try {
      await fn();
      await loadFeedLog();
    } finally {
      setFeedBusy(false);
    }
  };

  const runWrite = (fn: () => void) => {
    if (!canAdmin) {
      openUnlock("admin");
      return;
    }
    fn();
  };

  const runScene = async (id: "night" | "exhibit" | "normal") => {
    if (!canAdmin) {
      openUnlock("admin");
      return;
    }
    setSceneBusy(true);
    try {
      await activateScene(id);
      await loadFeedLog();
    } finally {
      setSceneBusy(false);
    }
  };

  const sceneId = snap.scene?.id ?? null;
  const sceneTimer =
    (sceneId === "night" || sceneId === "exhibit") && (snap.scene?.remaining_sec ?? 0) > 0
      ? fmtFeedTime(snap.scene!.remaining_sec)
      : null;

  const safetySet = new Set<string>(SAFETY_IDS);
  const safetySensors = SAFETY_IDS.map((id) => byId[id]).filter(Boolean);
  const secondarySensors = SECONDARY_GROUPS.flatMap((group) =>
    snap.sensors.filter(
      (s) => (s.group ?? "water") === group && !heroSet.has(s.id) && !safetySet.has(s.id),
    ),
  );

  return (
    <div className="dash page">
      <PageHeader
        title={snap.parameters.hero_title || snap.tank_name}
        lead={
          snap.parameters.aquarium_description ||
          t("hero.aquarium_fallback", {
            tank: snap.tank_name,
            volume: snap.tank_volume_l,
          })
        }
      >
        <div className="mode-dock" role="group" aria-label={t("pill.mode")}>
          {feeding ? (
            <>
              <div className="mode-group mode-group-feed is-live">
                <div className="mode-group-head">
                  <span className="mode-group-label">{t("mode.group.feed")}</span>
                  <span className="mode-group-hint">{t("mode.group.feed_active")}</span>
                </div>
                <div className="mode-tiles">
                  <div className="mode-tile mode-feed is-active is-status" aria-live="polite">
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M5 14c2.5-1 5-1 7 0s4.5 1 7 0"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                        <path
                          d="M7 10.5c1.2-.6 2.5-.6 3.5 0M13.5 10.5c1.2-.6 2.5-.6 3.5 0"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                        />
                        <circle cx="12" cy="17.5" r="1.2" fill="currentColor" />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>
                        {snap.mode.feed_preset
                          ? t(`feed.preset.${snap.mode.feed_preset}`)
                          : t("feed.preset.custom")}
                      </strong>
                      <em>
                        {snap.mode.feed_remaining_sec > 0
                          ? fmtFeedTime(snap.mode.feed_remaining_sec)
                          : t("mode.group.feed_active")}
                      </em>
                    </span>
                  </div>
                  <button
                    type="button"
                    className="mode-tile mode-feed"
                    disabled={feedBusy}
                    onClick={() => void runFeed(() => extendFeed(5))}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M12 7v10M7 12h10"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("feed.extend")}</strong>
                      <em>{t("mode.tile.extend_hint")}</em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="mode-tile mode-feed"
                    disabled={feedBusy}
                    onClick={() => void runFeed(() => foodLanded())}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M12 5v8M9 10l3 3 3-3"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                        <path
                          d="M6 18h12"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("feed.food_landed")}</strong>
                      <em>{t("mode.tile.landed_hint")}</em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="mode-tile mode-normal"
                    disabled={feedBusy}
                    onClick={() => void runFeed(() => endFeed())}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M7 7l10 10M17 7 7 17"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("feed.end")}</strong>
                      <em>{t("mode.tile.end_hint")}</em>
                    </span>
                  </button>
                </div>
              </div>
            </>
          ) : (
            <>
              <div className="mode-group mode-group-feed">
                <div className="mode-group-head">
                  <span className="mode-group-label">{t("mode.group.feed")}</span>
                  <span className="mode-group-hint">{t("mode.group.feed_hint")}</span>
                </div>
                <div className="mode-tiles">
                  <button
                    type="button"
                    className="mode-tile mode-feed"
                    disabled={feedBusy || sceneBusy}
                    onClick={() => void runFeed(() => startFeed({ preset: "quick" }))}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M5 14c2.5-1 5-1 7 0s4.5 1 7 0"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                        <circle cx="8" cy="10" r="1" fill="currentColor" />
                        <circle cx="12" cy="9" r="1" fill="currentColor" />
                        <circle cx="16" cy="10" r="1" fill="currentColor" />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("feed.preset.quick")}</strong>
                      <em>{t("mode.tile.feed_quick_hint")}</em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="mode-tile mode-feed"
                    disabled={feedBusy || sceneBusy}
                    onClick={() => void runFeed(() => startFeed({ preset: "normal" }))}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M5 15c3-1.2 6-1.2 9 0s5 1.2 7 0"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                        <path
                          d="M7 11c1.5-.7 3-.7 4.5 0M13 11c1.5-.7 3-.7 4.5 0"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("feed.preset.normal")}</strong>
                      <em>{t("mode.tile.feed_normal_hint")}</em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="mode-tile mode-feed"
                    disabled={feedBusy || sceneBusy}
                    onClick={() => void runFeed(() => startFeed({ preset: "long" }))}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <circle
                          cx="12"
                          cy="12"
                          r="7"
                          stroke="currentColor"
                          strokeWidth="1.6"
                        />
                        <path
                          d="M12 8v4.5L15 15"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("feed.preset.long")}</strong>
                      <em>{t("mode.tile.feed_long_hint")}</em>
                    </span>
                  </button>
                </div>
              </div>

              <div className="mode-group mode-group-ops">
                <div className="mode-group-head">
                  <span className="mode-group-label">{t("mode.group.ops")}</span>
                  <span className="mode-group-hint">{t("mode.group.ops_hint")}</span>
                </div>
                <div className="mode-tiles">
                  <button
                    type="button"
                    className={`mode-tile mode-maintenance${activeMode === "maintenance" ? " is-active" : ""}`}
                    disabled={feedBusy || sceneBusy}
                    onClick={() => runWrite(() => void setMode("maintenance"))}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M14.5 6.5a3 3 0 0 0 3 3L20 12l-2 2-2.5-2.5a3 3 0 0 0-3-3L10 6l2-2 2.5 2.5Z"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          strokeLinejoin="round"
                        />
                        <path
                          d="M5 19l5.5-5.5"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("mode.maintenance")}</strong>
                      <em>{t("mode.tile.maint_hint")}</em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`mode-tile mode-night${sceneId === "night" ? " is-active" : ""}`}
                    disabled={feedBusy || sceneBusy}
                    onClick={() => void runScene("night")}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M15.5 4.5A7.5 7.5 0 1 0 19 14.5 6 6 0 0 1 15.5 4.5Z"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("scenes.night")}</strong>
                      <em>
                        {sceneId === "night" && sceneTimer
                          ? sceneTimer
                          : t("mode.tile.night_hint")}
                      </em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`mode-tile mode-exhibit${sceneId === "exhibit" ? " is-active" : ""}`}
                    disabled={feedBusy || sceneBusy}
                    onClick={() => void runScene("exhibit")}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M4 16c2-5 5-8 8-8s6 3 8 8"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                        />
                        <path
                          d="M8 10.5c1.2-1.5 2.5-2.2 4-2.2s2.8.7 4 2.2"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          strokeLinecap="round"
                        />
                        <circle cx="12" cy="7" r="1.3" fill="currentColor" />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("scenes.exhibit")}</strong>
                      <em>
                        {sceneId === "exhibit" && sceneTimer
                          ? sceneTimer
                          : t("mode.tile.exhibit_hint")}
                      </em>
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`mode-tile mode-normal${activeMode === "normal" && !sceneId ? " is-active" : ""}${activeMode === "emergency" ? " is-urgent" : ""}`}
                    disabled={feedBusy || sceneBusy}
                    onClick={() => {
                      if (sceneId === "night" || sceneId === "exhibit") {
                        void runScene("normal");
                      } else {
                        runWrite(() => void setMode("normal"));
                      }
                    }}
                  >
                    <span className="mode-tile-icon" aria-hidden>
                      <svg viewBox="0 0 24 24" fill="none">
                        <path
                          d="M5 13.5 10 18l9-11"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                    <span className="mode-tile-text">
                      <strong>{t("mode.normal_short")}</strong>
                      <em>{t("mode.tile.normal_hint")}</em>
                    </span>
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </PageHeader>

      <section className="section dash-charts">
        <div className="section-head">
          <div>
            <h2>{t("dash.charts")}</h2>
            <p className="lead">{t("dash.charts.lead")}</p>
          </div>
        </div>
        <div className="chart-spotlight">
          {HERO_IDS.map((id, i) => {
            const s = byId[id];
            if (!s) return null;
            return (
              <motion.article
                key={id}
                className="chart-card"
                data-status={s.status}
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.08 + i * 0.06, duration: 0.45 }}
              >
                <div className="chart-card-top">
                  <div className="sensor-name">
                    <span>{sensorLabel(id)}</span>
                    <ParamHint helpKey={`help.sensor.${id}`} />
                  </div>
                  <div className={`status-chip ${s.status}`}>{s.status}</div>
                </div>
                <div className="chart-card-value">
                  {formatValue(s.value, s.unit)}
                  {s.unit !== "bool" && <span className="metric-unit">{s.unit}</span>}
                </div>
                <LiveChart points={history[id] ?? []} status={s.status} />
              </motion.article>
            );
          })}
        </div>
      </section>

      {(dueMaint.length > 0 || snap.derived.length > 0) && (
        <section className="section dash-glance">
          <div className="section-head">
            <div>
              <h2>{t("dash.glance")}</h2>
              <p className="lead">{t("dash.glance.lead")}</p>
            </div>
            <div className="dash-glance-links">
              <Link to="/tests" className="btn btn-touch">
                {t("tests.open")}
              </Link>
              <Link to="/water-change" className="btn btn-touch">
                {t("wc.open")}
              </Link>
              <Link to="/photos" className="btn btn-touch">
                {t("photos.open")}
              </Link>
            </div>
          </div>

          {dueMaint.length > 0 ? (
            <div className="glance-due">
              {dueMaint.map((task) => {
                const labelKey = `maint.task.${task.id}`;
                const label = t(labelKey);
                const display = label === labelKey ? task.label : label;
                return (
                  <div key={task.id} className="glance-chip due">
                    <div>
                      <strong>{display}</strong>
                      <span>
                        {task.days_since != null
                          ? t("maint.age", { days: String(task.days_since) })
                          : t("maint.never")}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="btn btn-touch"
                      disabled={maintBusy === task.id}
                      onClick={() => {
                        if (!canAdmin) {
                          openUnlock("admin");
                          return;
                        }
                        void (async () => {
                          setMaintBusy(task.id);
                          try {
                            await markMaintenanceDone(task.id);
                            await loadMaint();
                          } finally {
                            setMaintBusy(null);
                          }
                        })();
                      }}
                    >
                      {t("maint.done")}
                    </button>
                  </div>
                );
              })}
            </div>
          ) : null}

          <div className="glance-rail">
            {snap.derived.map((m) => {
              const chem =
                m.id === "alk" ||
                m.id === "ca" ||
                m.id === "mg" ||
                m.id === "no3" ||
                m.id === "po4" ||
                m.id.startsWith("drift_");
              const isWc = m.id === "days_since_wc";
              const isCup = m.id === "skimmer_cup_days";
              const label = t(`derived.${m.id}`);
              const displayLabel = label === `derived.${m.id}` ? m.label || m.id : label;
              const skimmer = (snap.devices ?? []).find((d) => d.config.skimmer);
              const due = (isWc || isCup) && m.hint === "due";
              return (
                <div key={m.id} className={`glance-chip${due ? " due" : ""}`}>
                  <div className="sensor-name">
                    <span>
                      {chem ? (
                        <Link to="/tests" className="derived-link">
                          {displayLabel}
                        </Link>
                      ) : isWc ? (
                        <Link to="/water-change" className="derived-link">
                          {displayLabel}
                        </Link>
                      ) : isCup && skimmer ? (
                        <Link
                          to={`/settings/equipment/${skimmer.config.id}`}
                          className="derived-link"
                        >
                          {displayLabel}
                        </Link>
                      ) : (
                        displayLabel
                      )}
                    </span>
                  </div>
                  <div className="sensor-value">
                    {typeof m.value === "number" && m.unit !== "days"
                      ? formatValue(m.value, m.unit || "ppt")
                      : m.value}
                    {m.unit && <span className="metric-unit">{m.unit}</span>}
                  </div>
                  <div className="hint">
                    {isWc && m.hint === "due"
                      ? t("derived.days_since_wc.due", m.params)
                      : isCup && m.hint === "due"
                        ? t("derived.skimmer_cup_days.due", m.params)
                        : t(`derived.${m.id}.hint`, m.params)}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {safetySensors.length > 0 ? (
        <section className="section dash-safety">
          <div className="section-head">
            <div>
              <h2>{t("group.safety")}</h2>
              <p className="lead">{t("group.safety.lead")}</p>
            </div>
          </div>
          <div className="safety-row">
            {safetySensors.map((s) => (
              <div key={s.id} className="safety-tile" data-status={s.status}>
                <div className="sensor-name">{sensorLabel(s.id)}</div>
                <div className="sensor-value">
                  {formatValue(s.value, s.unit)}
                  {s.unit !== "bool" && <span className="metric-unit">{s.unit}</span>}
                </div>
                <div className={`status-chip ${s.status}`}>{s.status}</div>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="section">
        <div className="section-head">
          <div>
            <h2>{t("section.equipment")}</h2>
            <p className="lead">{t("section.equipment.lead")}</p>
          </div>
          <Link to="/settings/equipment" className="btn btn-touch">
            {t("equipment.manage")}
          </Link>
        </div>
        {(snap.devices ?? []).length === 0 ? (
          <div className="ams-empty soft">
            {t("equipment.empty_dash")}{" "}
            <Link to="/settings/equipment">{t("equipment.add")}</Link>
          </div>
        ) : (
          <div className="actuator-list dash-actuators">
            {(snap.devices ?? []).map((d) => {
              const a = snap.actuators.find((x) => x.id === d.config.id);
              return (
                <div key={d.config.id} className="actuator">
                  <div>
                    <h3>
                      <span className="actuator-title">
                        <Link to={`/settings/equipment/${d.config.id}`} className="actuator-link">
                          {d.config.label}
                        </Link>
                        <ParamHint helpKey={`help.actuator.${d.config.role || d.config.id}`} />
                      </span>
                      {a?.auto ? <em className="auto-tag">auto</em> : null}
                    </h3>
                    <span className="device-reading">{deviceMeta(d, a, t, locale)}</span>
                  </div>
                  <button
                    className="toggle"
                    data-on={d.runtime.power_on}
                    aria-pressed={d.runtime.power_on}
                    onClick={() =>
                      runWrite(() => void setActuator(d.config.id, !d.runtime.power_on))
                    }
                    title={
                      canAdmin
                        ? d.runtime.power_on
                          ? t("toggle.off")
                          : t("toggle.on")
                        : t("auth.unlock_hint")
                    }
                  />
                </div>
              );
            })}
          </div>
        )}
      </section>

      {secondarySensors.length > 0 ? (
        <section className="section dash-more">
          <div className="section-head">
            <div>
              <h2>{t("dash.more_sensors")}</h2>
              <p className="lead">{t("dash.more_sensors.lead")}</p>
            </div>
            <button
              type="button"
              className="btn btn-touch"
              onClick={() => setShowMoreSensors((v) => !v)}
            >
              {showMoreSensors ? t("dash.collapse") : t("dash.expand")}
            </button>
          </div>
          {showMoreSensors ? (
            <div className="sensor-grid">
              {secondarySensors.map((s, i) => (
                <motion.div
                  key={s.id}
                  className="sensor"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.02 * i, duration: 0.3 }}
                >
                  <div className="sensor-top">
                    <div className="sensor-name">
                      <span>{sensorLabel(s.id)}</span>
                      <ParamHint helpKey={`help.sensor.${s.id}`} />
                    </div>
                    <div className={`status-chip ${s.status}`}>{s.status}</div>
                  </div>
                  <div className="sensor-value">
                    {formatValue(s.value, s.unit)}
                    {s.unit !== "bool" && <span className="metric-unit">{s.unit}</span>}
                  </div>
                  {(() => {
                    const probe = (snap.probes ?? []).find((p) => p.sensor_id === s.id);
                    if (!probe) return null;
                    const statusKey = probe.aging ? "aging" : probe.cal_status;
                    const label =
                      probe.cal_status === "overdue" || probe.aging
                        ? t("probe.cal_due_short")
                        : probe.days_since_cal != null
                          ? t("probe.cal_age_short", { days: probe.days_since_cal })
                          : t("probe.cal_unknown_short");
                    return (
                      <div className={`probe-hint status-${statusKey}`}>
                        <Link to="/settings/probes">{label}</Link>
                      </div>
                    );
                  })()}
                  <Sparkline points={history[s.id] ?? []} />
                </motion.div>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="section dash-activity">
        <div className="section-head">
          <div>
            <h2>{t("dash.activity")}</h2>
            <p className="lead">{t("dash.activity.lead")}</p>
          </div>
          <Link to="/journal" className="btn btn-touch">
            {t("journal.open")}
          </Link>
        </div>
        <div className="activity-grid">
          <div className="activity-col glass-panel">
            <h3>{t("feed.section")}</h3>
            {feedLog.length === 0 ? (
              <div className="ams-empty soft">{t("feed.empty")}</div>
            ) : (
              <div className="journal-list compact">
                {feedLog.slice(0, 3).map((e) => (
                  <article key={e.id} className="journal-item sev-info">
                    <time dateTime={e.started_at}>
                      {new Date(e.started_at).toLocaleString(locale === "ru" ? "ru-RU" : "en-GB", {
                        hour12: false,
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </time>
                    <span className="journal-cat cat-mode">
                      {t(`feed.preset.${e.preset}`)} · {e.minutes}m
                    </span>
                    <p>
                      {e.food_landed_at
                        ? t("feed.log.landed", { note: e.food_note || "—" })
                        : e.ended_at
                          ? t("feed.log.done")
                          : t("feed.log.active")}
                    </p>
                  </article>
                ))}
              </div>
            )}
          </div>
          <div className="activity-col glass-panel">
            <h3>{t("journal.section")}</h3>
            <div className="journal-list compact">
              {(snap.journal ?? []).slice(0, 4).length === 0 ? (
                <div className="ams-empty soft">{t("journal.empty")}</div>
              ) : (
                (snap.journal ?? []).slice(0, 4).map((e) => (
                  <article key={e.id} className={`journal-item sev-${e.severity}`}>
                    <time dateTime={e.ts}>
                      {new Date(e.ts).toLocaleTimeString(locale === "ru" ? "ru-RU" : "en-GB", {
                        hour12: false,
                      })}
                    </time>
                    <span className={`journal-cat cat-${e.category}`}>
                      {t(`journal.filter.${e.category}`)}
                    </span>
                    <p>{e.message}</p>
                  </article>
                ))
              )}
            </div>
          </div>
        </div>
      </section>

      <footer className="footer">
        <span>{t("footer.mqtt")}</span>
        <span>
          {t("footer.updated", {
            time: new Date(snap.timestamp).toLocaleTimeString(locale === "ru" ? "ru-RU" : "en-US"),
          })}
        </span>
      </footer>
    </div>
  );
}
