import { useCallback, useEffect, useState } from "react";
import { fetchHaStatus, patchHa, testHa, type HaStatus } from "../../api";
import { LabelWithHint } from "../../components/ParamHint";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

export function SettingsHaPage() {
  const { t } = useLocale();
  const [status, setStatus] = useState<HaStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const reload = useCallback(() => {
    void fetchHaStatus()
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);

  useEffect(() => {
    reload();
    const id = window.setInterval(reload, 8000);
    return () => window.clearInterval(id);
  }, [reload]);

  const save = async (patch: Parameters<typeof patchHa>[0]) => {
    setBusy(true);
    setError("");
    try {
      const next = await patchHa(patch);
      setStatus(next);
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  if (!status) {
    return (
      <SettingsShell title={t("ha.section")} lead={t("ha.section.lead")}>
        <div className="ams-empty soft">{t("ha.unavailable")}</div>
      </SettingsShell>
    );
  }

  return (
    <SettingsShell title={t("ha.section")} lead={t("ha.section.lead")}>
      <section className="section">
        <div className="derived-grid host-grid">
          <div className="derived">
            <div className="sensor-name">{t("ha.status")}</div>
            <div className={`sensor-value${!status.enabled || status.connected ? "" : " warn-pill"}`}>
              {!status.enabled
                ? t("ha.off")
                : status.connected
                  ? t("ha.online")
                  : t("ha.offline")}
            </div>
            <div className="hint">
              {status.last_error ||
                t("ha.tags", { n: String(status.discovered_alarm_tags) })}
            </div>
          </div>
          <div className="derived">
            <div className="sensor-name">{t("ha.last_publish")}</div>
            <div className="sensor-value">
              {status.last_publish_at
                ? new Date(status.last_publish_at).toLocaleString()
                : "—"}
            </div>
            <div className="hint">
              {t("ha.broker", { host: status.host, port: String(status.port) })}
            </div>
          </div>
        </div>
      </section>

      <section className="section">
        <h2>{t("ha.connection")}</h2>
        <div className="form-grid">
          <LabelWithHint label={t("ha.enabled")} helpKey="help.ha.enabled">
            <select
              value={status.enabled ? "true" : "false"}
              disabled={busy}
              onChange={(e) => void save({ enabled: e.target.value === "true" })}
            >
              <option value="false">{t("equipment.no")}</option>
              <option value="true">{t("equipment.yes")}</option>
            </select>
          </LabelWithHint>
          <LabelWithHint label={t("ha.host")} helpKey="help.ha.host">
            <input
              type="text"
              defaultValue={status.host}
              key={`host-${status.host}`}
              onBlur={(e) => {
                if (e.target.value !== status.host) void save({ host: e.target.value });
              }}
            />
          </LabelWithHint>
          <LabelWithHint label={t("ha.port")} helpKey="help.ha.port">
            <input
              type="number"
              min={1}
              max={65535}
              defaultValue={status.port}
              key={`port-${status.port}`}
              onBlur={(e) => {
                const port = Number(e.target.value);
                if (port !== status.port) void save({ port });
              }}
            />
          </LabelWithHint>
          <LabelWithHint label={t("ha.username")} helpKey="help.ha.username">
            <input
              type="text"
              autoComplete="off"
              defaultValue={status.username}
              key={`user-${status.username}`}
              onBlur={(e) => {
                if (e.target.value !== status.username) void save({ username: e.target.value });
              }}
            />
          </LabelWithHint>
          <LabelWithHint label={t("ha.password")} helpKey="help.ha.password">
            <input
              type="password"
              autoComplete="new-password"
              placeholder={
                status.password_configured
                  ? status.password_masked
                  : t("ha.password_placeholder")
              }
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </LabelWithHint>
          <LabelWithHint label={t("ha.topic_prefix")} helpKey="help.ha.topic_prefix">
            <input
              type="text"
              defaultValue={status.topic_prefix}
              key={`tp-${status.topic_prefix}`}
              onBlur={(e) => {
                if (e.target.value !== status.topic_prefix) {
                  void save({ topic_prefix: e.target.value });
                }
              }}
            />
          </LabelWithHint>
          <LabelWithHint label={t("ha.discovery_prefix")} helpKey="help.ha.discovery_prefix">
            <input
              type="text"
              defaultValue={status.discovery_prefix}
              key={`dp-${status.discovery_prefix}`}
              onBlur={(e) => {
                if (e.target.value !== status.discovery_prefix) {
                  void save({ discovery_prefix: e.target.value });
                }
              }}
            />
          </LabelWithHint>
        </div>
        <div className="dev-actions">
          <button
            type="button"
            className="btn"
            disabled={busy || !password}
            onClick={() => void save({ password })}
          >
            {t("ha.save_password")}
          </button>
          <button
            type="button"
            className="btn"
            disabled={busy || !status.password_configured}
            onClick={() => void save({ password: "" })}
          >
            {t("ha.clear_password")}
          </button>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => {
              setBusy(true);
              setError("");
              void testHa()
                .then(setStatus)
                .catch((err) => setError(err instanceof Error ? err.message : String(err)))
                .finally(() => setBusy(false));
            }}
          >
            {t("ha.test")}
          </button>
        </div>
        {error ? <p className="form-error">{error}</p> : null}
      </section>

      <section className="section">
        <h2>{t("ha.sync")}</h2>
        <p className="lead">{t("ha.sync.lead")}</p>
        <div className="form-grid">
          {(
            [
              ["sync_sensors", "ha.sync_sensors"],
              ["sync_actuators", "ha.sync_actuators"],
              ["sync_derived", "ha.sync_derived"],
              ["sync_mode", "ha.sync_mode"],
              ["sync_alarms", "ha.sync_alarms"],
              ["sync_alarm_events", "ha.sync_alarm_events"],
            ] as const
          ).map(([key, label]) => (
            <LabelWithHint key={key} label={t(label)} helpKey={`help.ha.${key}`}>
              <select
                value={status[key] ? "true" : "false"}
                disabled={busy}
                onChange={(e) => void save({ [key]: e.target.value === "true" })}
              >
                <option value="true">{t("equipment.yes")}</option>
                <option value="false">{t("equipment.no")}</option>
              </select>
            </LabelWithHint>
          ))}
          <LabelWithHint label={t("ha.alarm_priorities")} helpKey="help.ha.alarm_priorities">
            <input
              type="text"
              defaultValue={status.alarm_priorities}
              key={`pri-${status.alarm_priorities}`}
              placeholder="E,A,W,C"
              onBlur={(e) => {
                if (e.target.value !== status.alarm_priorities) {
                  void save({ alarm_priorities: e.target.value });
                }
              }}
            />
          </LabelWithHint>
        </div>
      </section>
    </SettingsShell>
  );
}
