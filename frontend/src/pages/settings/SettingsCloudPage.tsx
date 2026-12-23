import { useCallback, useEffect, useState } from "react";
import {
  fetchCloudStatus,
  patchCloud,
  testCloud,
  type CloudStatus,
} from "../../api";
import { LabelWithHint } from "../../components/ParamHint";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

export function SettingsCloudPage() {
  const { t } = useLocale();
  const [status, setStatus] = useState<CloudStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [token, setToken] = useState("");
  const [error, setError] = useState("");

  const reload = useCallback(() => {
    void fetchCloudStatus()
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);

  useEffect(() => {
    reload();
    const id = window.setInterval(reload, 8000);
    return () => window.clearInterval(id);
  }, [reload]);

  const save = async (patch: Parameters<typeof patchCloud>[0]) => {
    setBusy(true);
    setError("");
    try {
      const next = await patchCloud(patch);
      setStatus(next);
      setToken("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  if (!status) {
    return (
      <SettingsShell title={t("cloud.section")} lead={t("cloud.section.lead")}>
        <div className="ams-empty soft">{t("cloud.unavailable")}</div>
      </SettingsShell>
    );
  }

  return (
    <SettingsShell title={t("cloud.section")} lead={t("cloud.section.lead")}>
      <section className="section">
        <div className="derived-grid host-grid">
          <div className="derived">
            <div className="sensor-name">{t("cloud.status")}</div>
            <div className={`sensor-value${status.reachable ? "" : " warn-pill"}`}>
              {!status.enabled
                ? t("cloud.off")
                : status.reachable
                  ? t("cloud.online")
                  : t("cloud.offline")}
            </div>
            <div className="hint">
              {status.last_error || t("cloud.queue", { n: String(status.queue_len) })}
            </div>
          </div>
          <div className="derived">
            <div className="sensor-name">{t("cloud.last_sync")}</div>
            <div className="sensor-value">
              {status.last_sync_at
                ? new Date(status.last_sync_at).toLocaleString()
                : "—"}
            </div>
            <div className="hint">{t("cloud.token_state", { mask: status.token_masked || "—" })}</div>
          </div>
        </div>
      </section>

      <section className="section">
        <h2>{t("cloud.connection")}</h2>
        <div className="form-grid">
          <LabelWithHint label={t("cloud.enabled")} helpKey="help.cloud.enabled">
            <select
              value={status.enabled ? "true" : "false"}
              disabled={busy}
              onChange={(e) => void save({ enabled: e.target.value === "true" })}
            >
              <option value="false">{t("equipment.no")}</option>
              <option value="true">{t("equipment.yes")}</option>
            </select>
          </LabelWithHint>
          <LabelWithHint label={t("cloud.base_url")} helpKey="help.cloud.base_url">
            <input
              type="url"
              placeholder="https://cloud.example.com"
              defaultValue={status.base_url}
              key={status.base_url}
              onBlur={(e) => {
                if (e.target.value !== status.base_url) void save({ base_url: e.target.value });
              }}
            />
          </LabelWithHint>
          <LabelWithHint label={t("cloud.tank_id")} helpKey="help.cloud.tank_id">
            <input
              type="text"
              defaultValue={status.tank_id}
              key={status.tank_id}
              onBlur={(e) => {
                if (e.target.value !== status.tank_id) void save({ tank_id: e.target.value });
              }}
            />
          </LabelWithHint>
          <LabelWithHint label={t("cloud.device_token")} helpKey="help.cloud.device_token">
            <input
              type="password"
              autoComplete="off"
              placeholder={status.token_configured ? status.token_masked : t("cloud.token_placeholder")}
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
          </LabelWithHint>
          <LabelWithHint label={t("cloud.verify_tls")} helpKey="help.cloud.verify_tls">
            <select
              value={status.verify_tls ? "true" : "false"}
              disabled={busy}
              onChange={(e) => void save({ verify_tls: e.target.value === "true" })}
            >
              <option value="true">{t("equipment.yes")}</option>
              <option value="false">{t("equipment.no")}</option>
            </select>
          </LabelWithHint>
          <LabelWithHint label={t("cloud.sd_mode")} helpKey="help.cloud.sd_mode">
            <select
              value={status.sd_mode}
              disabled={busy}
              onChange={(e) =>
                void save({
                  sd_mode: e.target.value as CloudStatus["sd_mode"],
                })
              }
            >
              <option value="always">{t("cloud.sd.always")}</option>
              <option value="essential_offline">{t("cloud.sd.essential_offline")}</option>
              <option value="memory">{t("cloud.sd.memory")}</option>
            </select>
          </LabelWithHint>
        </div>
        <div className="dev-actions">
          <button
            type="button"
            className="btn"
            disabled={busy || !token}
            onClick={() => void save({ device_token: token })}
          >
            {t("cloud.save_token")}
          </button>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => {
              setBusy(true);
              setError("");
              void testCloud()
                .then(setStatus)
                .catch((err) => setError(err instanceof Error ? err.message : String(err)))
                .finally(() => setBusy(false));
            }}
          >
            {t("cloud.test")}
          </button>
        </div>
        {error ? <p className="form-error">{error}</p> : null}
      </section>

      <section className="section">
        <h2>{t("cloud.sync")}</h2>
        <p className="lead">{t("cloud.sync.lead")}</p>
        <div className="form-grid">
          {(
            [
              ["sync_journal", "cloud.sync_journal"],
              ["sync_alarms", "cloud.sync_alarms"],
              ["sync_config", "cloud.sync_config"],
              ["sync_sensors", "cloud.sync_sensors"],
            ] as const
          ).map(([key, label]) => (
            <LabelWithHint key={key} label={t(label)} helpKey={`help.cloud.${key}`}>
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
        </div>
      </section>
    </SettingsShell>
  );
}
