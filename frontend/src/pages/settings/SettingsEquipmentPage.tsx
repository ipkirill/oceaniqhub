import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  createDevice,
  deleteDevice,
  fetchDeviceCatalog,
  type DeviceCatalogItem,
  type DeviceKind,
} from "../../api";
import { LabelWithHint } from "../../components/ParamHint";
import { useHubContext } from "../../hooks/HubProvider";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

export function SettingsEquipmentPage() {
  const { snap } = useHubContext();
  const { t } = useLocale();
  const navigate = useNavigate();
  const [adding, setAdding] = useState(false);
  const [catalog, setCatalog] = useState<DeviceCatalogItem[]>([]);
  const [pickKind, setPickKind] = useState<DeviceKind | "">("");
  const [newLabel, setNewLabel] = useState("");
  const [newDriver, setNewDriver] = useState("mock");
  const [newHost, setNewHost] = useState("192.168.1.50");
  const [newPort, setNewPort] = useState(12416);
  const [addError, setAddError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void fetchDeviceCatalog()
      .then(setCatalog)
      .catch(() => setCatalog([]));
  }, []);

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  const devices = snap.devices ?? [];
  const selectedMeta = catalog.find((c) => c.kind === pickKind);

  const submitAdd = async () => {
    if (!pickKind) return;
    setBusy(true);
    setAddError("");
    try {
      const created = await createDevice({
        kind: pickKind,
        label: newLabel || selectedMeta?.label,
        driver: newDriver,
        host: newHost,
        port: newPort,
      });
      setAdding(false);
      setPickKind("");
      setNewLabel("");
      navigate(`/settings/equipment/${created.config.id}`);
    } catch (err) {
      setAddError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const removeDevice = async (id: string) => {
    if (!window.confirm(t("equipment.confirm_remove"))) return;
    setBusy(true);
    try {
      await deleteDevice(id);
    } finally {
      setBusy(false);
    }
  };

  return (
    <SettingsShell title={t("settings.equipment_hub")} lead={t("settings.equipment_hub.lead")}>
      <section className="section">
        <div className="section-head">
          <div />
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              setAdding((v) => !v);
              setAddError("");
            }}
          >
            {adding ? t("equipment.cancel_add") : t("equipment.add")}
          </button>
        </div>

        {adding ? (
          <div className="add-device-panel">
            <p className="lead">{t("equipment.add.lead")}</p>
            <div className="kind-picker">
              {catalog.map((item) => {
                const taken = devices.some((d) => d.config.role === item.role);
                return (
                  <button
                    key={item.kind}
                    type="button"
                    disabled={taken}
                    className={`kind-card${pickKind === item.kind ? " active" : ""}${taken ? " taken" : ""}`}
                    onClick={() => {
                      setPickKind(item.kind);
                      setNewLabel(item.label);
                    }}
                  >
                    <strong>{t(`device.kind.${item.kind}`)}</strong>
                    <span>{t(`device.catalog.${item.kind}`)}</span>
                    {taken ? <em>{t("equipment.role_taken")}</em> : null}
                  </button>
                );
              })}
            </div>
            {pickKind ? (
              <div className="form-grid" style={{ marginTop: "1rem" }}>
                <LabelWithHint label={t("device.field.label")} helpKey="help.device.label">
                  <input
                    type="text"
                    value={newLabel}
                    onChange={(e) => setNewLabel(e.target.value)}
                  />
                </LabelWithHint>
                <LabelWithHint label={t("device.field.driver")} helpKey="help.device.driver">
                  <select value={newDriver} onChange={(e) => setNewDriver(e.target.value)}>
                    <option value="mock">mock</option>
                    <option value="tcp">tcp</option>
                  </select>
                </LabelWithHint>
                <LabelWithHint label={t("device.conn.host")} helpKey="help.device.conn.host">
                  <input type="text" value={newHost} onChange={(e) => setNewHost(e.target.value)} />
                </LabelWithHint>
                <LabelWithHint label={t("device.conn.port")} helpKey="help.device.conn.port">
                  <input
                    type="number"
                    value={newPort}
                    onChange={(e) => setNewPort(Number(e.target.value))}
                  />
                </LabelWithHint>
              </div>
            ) : null}
            {addError ? <p className="form-error">{addError}</p> : null}
            <div className="dev-actions">
              <button
                type="button"
                className="btn"
                disabled={!pickKind || busy}
                onClick={() => void submitAdd()}
              >
                {busy ? t("btn.saving") : t("equipment.add_confirm")}
              </button>
            </div>
          </div>
        ) : null}

        {devices.length === 0 && !adding ? (
          <div className="ams-empty soft">{t("equipment.empty")}</div>
        ) : (
          <div className="settings-device-links">
            {devices.map((d) => (
              <div key={d.config.id} className="settings-device-row">
                <Link to={`/settings/equipment/${d.config.id}`} className="settings-device-link">
                  <strong>{d.config.label}</strong>
                  <span>
                    {t(`device.kind.${d.config.kind}`)} ·{" "}
                    {d.runtime.online ? t("equipment.online") : t("equipment.offline")} ·{" "}
                    {d.runtime.power_on ? t("equipment.on") : t("equipment.off")}
                    {d.runtime.speed_pct != null ? ` · ${d.runtime.speed_pct}%` : ""}
                    {d.config.skimmer && d.runtime.detail?.days_since_cup_clean != null
                      ? ` · ${t("skimmer.cup_short", {
                          days: String(d.runtime.detail.days_since_cup_clean),
                        })}`
                      : ""}
                  </span>
                </Link>
                <button
                  type="button"
                  className="btn btn-sm danger"
                  disabled={busy}
                  onClick={() => void removeDevice(d.config.id)}
                >
                  {t("equipment.remove")}
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </SettingsShell>
  );
}
