import { useCallback, useEffect, useState } from "react";
import {
  fetchHardwareStatus,
  fetchHostStatus,
  type HardwareStatus,
  type HostStatus,
} from "../../api";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

function fmtUptime(sec: number | null | undefined): string {
  if (sec == null || sec < 0) return "—";
  const d = Math.floor(sec / 86400);
  const h = Math.floor((sec % 86400) / 3600);
  const m = Math.floor((sec % 3600) / 60);
  if (d > 0) return `${d}d ${h}h`;
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

export function SettingsHostPage() {
  const { t } = useLocale();
  const [host, setHost] = useState<HostStatus | null>(null);
  const [hw, setHw] = useState<HardwareStatus | null>(null);

  const reload = useCallback(() => {
    void fetchHostStatus()
      .then(setHost)
      .catch(() => setHost(null));
    void fetchHardwareStatus()
      .then(setHw)
      .catch(() => setHw(null));
  }, []);

  useEffect(() => {
    reload();
    const id = window.setInterval(reload, 5000);
    return () => window.clearInterval(id);
  }, [reload]);

  const channelErrors = Object.entries(hw?.channel_errors ?? {});
  const relayErrors = Object.entries(hw?.relay_errors ?? {});
  const isHardware = (hw?.backend ?? host?.sensor_backend) === "hardware";

  return (
    <SettingsShell title={t("host.section")} lead={t("host.section.lead")}>
      <section className="section">
        <div className="section-head">
          <div />
          <button type="button" className="btn btn-sm" onClick={() => reload()}>
            {t("host.refresh")}
          </button>
        </div>
        {!host ? (
          <div className="ams-empty soft">{t("host.unavailable")}</div>
        ) : (
          <div className="derived-grid host-grid">
            <div className="derived">
              <div className="sensor-name">{t("host.hostname")}</div>
              <div className="sensor-value">{host.hostname}</div>
              <div className="hint">
                {host.is_raspberry_pi ? t("host.pi_yes") : host.os_release || host.platform}
                {host.arch ? ` · ${host.arch}` : ""}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.ip")}</div>
              <div className="sensor-value">{host.ipv4.length ? host.ipv4[0] : "—"}</div>
              <div className="hint">
                {host.ipv4.length > 1 ? host.ipv4.slice(1).join(", ") : t("host.ip_hint")}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.cpu")}</div>
              <div
                className={`sensor-value${
                  host.cpu_pct != null && host.cpu_pct >= 85 ? " warn-pill" : ""
                }`}
              >
                {host.cpu_pct != null ? `${host.cpu_pct}%` : "—"}
              </div>
              <div className="hint">
                {host.load_1 != null
                  ? t("host.load", {
                      a: String(host.load_1),
                      b: String(host.load_5 ?? "—"),
                      c: String(host.load_15 ?? "—"),
                    })
                  : t("host.cpu_cores", { n: String(host.cpu_count) })}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.temp")}</div>
              <div
                className={`sensor-value${
                  host.cpu_temp_c != null && host.cpu_temp_c >= 75 ? " warn-pill" : ""
                }`}
              >
                {host.cpu_temp_c != null ? `${host.cpu_temp_c}°C` : "—"}
              </div>
              <div className="hint">{t("host.temp_hint")}</div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.mem")}</div>
              <div
                className={`sensor-value${
                  host.mem_pct != null && host.mem_pct >= 90 ? " warn-pill" : ""
                }`}
              >
                {host.mem_pct != null ? `${host.mem_pct}%` : "—"}
              </div>
              <div className="hint">
                {host.mem_used_mb != null && host.mem_total_mb != null
                  ? t("host.mem_hint", {
                      used: String(Math.round(host.mem_used_mb)),
                      total: String(Math.round(host.mem_total_mb)),
                    })
                  : "—"}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.disk")}</div>
              <div
                className={`sensor-value${
                  host.disk_pct != null && host.disk_pct >= 90 ? " warn-pill" : ""
                }`}
              >
                {host.disk_pct != null ? `${host.disk_pct}%` : "—"}
              </div>
              <div className="hint">
                {host.disk_used_gb != null && host.disk_total_gb != null
                  ? t("host.disk_hint", {
                      used: String(host.disk_used_gb),
                      total: String(host.disk_total_gb),
                    })
                  : "—"}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.uptime")}</div>
              <div className="sensor-value">{fmtUptime(host.uptime_sec)}</div>
              <div className="hint">
                {t("host.hub_uptime", { time: fmtUptime(host.hub_uptime_sec) })}
              </div>
            </div>
            <div className="derived">
              <div className="sensor-name">{t("host.app")}</div>
              <div className="sensor-value">v{host.app_version || "—"}</div>
              <div className="hint">
                {host.environment}/{host.sensor_backend}
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2>{t("hw.section")}</h2>
            <p className="lead">{t("hw.section.lead")}</p>
          </div>
        </div>
        {!hw ? (
          <div className="ams-empty soft">{t("hw.unavailable")}</div>
        ) : !isHardware ? (
          <div className="ams-empty soft">
            {hw.note || t("hw.mock_mode", { backend: hw.backend || "mock" })}
          </div>
        ) : (
          <>
            <div className="derived-grid host-grid">
              <div className="derived">
                <div className="sensor-name">{t("hw.gpio")}</div>
                <div className="sensor-value">{hw.gpio || "—"}</div>
                <div className="hint">{hw.gpio_error || t("hw.ok")}</div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("hw.ads")}</div>
                <div className="sensor-value">{hw.ads || "—"}</div>
                <div className="hint">{hw.ads_error || t("hw.ok")}</div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("hw.w1")}</div>
                <div className="sensor-value">
                  {(hw.w1_roms ?? []).length ? String((hw.w1_roms ?? []).length) : "0"}
                </div>
                <div className="hint">
                  {(hw.w1_roms ?? []).length
                    ? (hw.w1_roms ?? []).join(", ")
                    : t("hw.w1_none")}
                </div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("hw.config")}</div>
                <div className="sensor-value soft-path">{hw.path || "—"}</div>
                <div className="hint">{t("hw.config_hint")}</div>
              </div>
            </div>
            {channelErrors.length > 0 ? (
              <div className="hw-errors">
                <h3>{t("hw.channel_errors")}</h3>
                <ul>
                  {channelErrors.map(([id, err]) => (
                    <li key={id}>
                      <code>{id}</code> — {err}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {relayErrors.length > 0 ? (
              <div className="hw-errors">
                <h3>{t("hw.relay_errors")}</h3>
                <ul>
                  {relayErrors.map(([id, err]) => (
                    <li key={id}>
                      <code>{id}</code> — {err}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </>
        )}
      </section>
    </SettingsShell>
  );
}
