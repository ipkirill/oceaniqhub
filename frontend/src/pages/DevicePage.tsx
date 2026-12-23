import { useEffect, useMemo, useState, type Dispatch, type SetStateAction } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import {
  deleteDevice,
  deviceCommand,
  patchDevice,
  type DeviceConfig,
  type DeviceSnapshot,
  type DoserChannelConfig,
} from "../api";
import { PageHeader } from "../components/PageHeader";
import { LabelWithHint } from "../components/ParamHint";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";

type Draft = Omit<
  Partial<DeviceConfig>,
  "connection" | "pump" | "wavemaker" | "doser" | "skimmer" | "heater" | "cooler" | "ato" | "lights"
> & {
  connection?: Partial<DeviceConfig["connection"]>;
  pump?: Partial<NonNullable<DeviceConfig["pump"]>>;
  wavemaker?: Partial<NonNullable<DeviceConfig["wavemaker"]>>;
  doser?: Partial<NonNullable<DeviceConfig["doser"]>> & {
    channels?: DoserChannelConfig[];
  };
  skimmer?: Partial<NonNullable<DeviceConfig["skimmer"]>>;
  heater?: Partial<NonNullable<DeviceConfig["heater"]>>;
  cooler?: Partial<NonNullable<DeviceConfig["cooler"]>>;
  ato?: Partial<NonNullable<DeviceConfig["ato"]>>;
  lights?: Partial<NonNullable<DeviceConfig["lights"]>>;
};

export function DevicePage() {
  const { deviceId } = useParams<{ deviceId: string }>();
  const { snap } = useHubContext();
  const { t } = useLocale();
  const navigate = useNavigate();
  const [draft, setDraft] = useState<Draft>({});
  const [saving, setSaving] = useState(false);

  const live = useMemo(
    () => (snap?.devices ?? []).find((d) => d.config.id === deviceId) ?? null,
    [snap, deviceId],
  );

  useEffect(() => {
    setDraft({});
  }, [deviceId, live?.config.id]);

  if (!snap) return <div className="loading">OceaniqHub</div>;
  if (!deviceId) return <Navigate to="/equipment" replace />;
  if (!live) {
    return (
      <section className="section">
        <p className="lead">{t("equipment.not_found")}</p>
        <Link to="/settings/equipment" className="btn btn-sm">
          {t("settings.equipment_hub")}
        </Link>
      </section>
    );
  }

  const cfg = live.config;
  const rt = live.runtime;

  const mergeNested = <K extends keyof DeviceConfig>(
    key: K,
    patch: Record<string, unknown>,
  ) => {
    setDraft((d) => ({
      ...d,
      [key]: { ...((d[key] as object) ?? {}), ...patch },
    }));
  };

  const save = async () => {
    setSaving(true);
    try {
      await patchDevice(cfg.id, draft as Record<string, unknown>);
      setDraft({});
    } finally {
      setSaving(false);
    }
  };

  const cmd = async (action: string, params?: Record<string, unknown>) => {
    await deviceCommand(cfg.id, action, params);
  };

  const title = cfg.label;
  const dirty = Object.keys(draft).length > 0;

  const remove = async () => {
    if (!window.confirm(t("equipment.confirm_remove"))) return;
    await deleteDevice(cfg.id);
    navigate("/settings/equipment");
  };

  return (
    <div className="page">
      <PageHeader
        title={title}
        lead={`${t(`device.kind.${cfg.kind}`)} · ${cfg.driver}${cfg.notes ? ` — ${cfg.notes}` : ""}`}
        badge={rt.online ? t("equipment.online") : t("equipment.offline")}
        badgeWarn={!rt.online}
        backTo="/settings/equipment"
        backLabel={t("settings.back")}
      />

      <section className="section">
        <h2>{t("device.section.live")}</h2>
        <p className="lead">{t("device.section.live.lead")}</p>
        <div className="device-live">
          <div className="derived">
            <div className="sensor-name">{t("equipment.power")}</div>
            <div className="sensor-value">{rt.power_on ? t("equipment.on") : t("equipment.off")}</div>
          </div>
          {rt.speed_pct != null ? (
            <div className="derived">
              <div className="sensor-name">
                {cfg.lights ? t("device.lights.applied") : t("equipment.speed")}
              </div>
              <div className="sensor-value">{rt.speed_pct}%</div>
            </div>
          ) : null}
          {rt.mode ? (
            <div className="derived">
              <div className="sensor-name">
                {cfg.lights ? t("device.lights.scene") : t("equipment.mode")}
              </div>
              <div className="sensor-value">{rt.mode}</div>
            </div>
          ) : null}
          {cfg.lights && typeof rt.detail?.ble_address === "string" ? (
            <div className="derived">
              <div className="sensor-name">{t("device.lights.ble")}</div>
              <div className="sensor-value sensor-value-sm">{String(rt.detail.ble_address)}</div>
            </div>
          ) : null}
          {cfg.lights && (cfg.lights.model || rt.detail?.model) ? (
            <div className="derived">
              <div className="sensor-name">{t("device.lights.model")}</div>
              <div className="sensor-value">
                {String(rt.detail?.model ?? cfg.lights.model)}
              </div>
            </div>
          ) : null}
          {cfg.ato ? (
            <>
              <div className="derived">
                <div className="sensor-name">{t("device.ato.block")}</div>
                <div className="sensor-value sensor-value-sm">
                  {(() => {
                    const reason = String(rt.detail?.block_reason ?? "");
                    if (!reason) return "—";
                    const key = `ato.block.${reason}`;
                    const label = t(key);
                    return label === key ? reason : label;
                  })()}
                </div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("device.ato.cooldown_left")}</div>
                <div className="sensor-value">
                  {Number(rt.detail?.cooldown_remaining_sec ?? 0)}s
                </div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("device.ato.cycle")}</div>
                <div className="sensor-value">{Number(rt.detail?.cycle_sec ?? 0)}s</div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("device.ato.res_l")}</div>
                <div className="sensor-value">
                  {rt.detail?.reservoir_l != null ? `${rt.detail.reservoir_l} L` : "—"}
                </div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("device.ato.days_left")}</div>
                <div className="sensor-value">
                  {rt.detail?.days_remaining != null ? `${rt.detail.days_remaining}d` : "—"}
                </div>
              </div>
              {rt.detail?.salinity_locked ? (
                <div className="derived">
                  <div className="sensor-name">{t("device.ato.sal_lock")}</div>
                  <div className="sensor-value warn-pill">{t("equipment.on")}</div>
                </div>
              ) : null}
            </>
          ) : null}
          {cfg.doser ? (
            <>
              <div className="derived">
                <div className="sensor-name">{t("device.doser.next")}</div>
                <div className="sensor-value sensor-value-sm">
                  {(() => {
                    const active = rt.detail?.active as
                      | { channel_id?: string; ml?: number }
                      | null
                      | undefined;
                    if (active?.channel_id) {
                      return t("device.doser.active_ch", {
                        channel: String(active.channel_id),
                        ml: String(active.ml ?? ""),
                      });
                    }
                    if (rt.detail?.paused) return t("device.doser.paused");
                    const next = rt.detail?.next_dose as
                      | { channel_id?: string; status?: string }
                      | null
                      | undefined;
                    if (next?.channel_id) {
                      return `${next.channel_id}${next.status ? ` (${next.status})` : ""}`;
                    }
                    return "—";
                  })()}
                </div>
              </div>
              {Array.isArray(rt.detail?.channels)
                ? (rt.detail.channels as Array<{
                    id: string;
                    name?: string;
                    remaining_ml?: number;
                    days_left?: number | null;
                    low?: boolean;
                  }>).map((ch) => (
                    <div key={ch.id} className="derived">
                      <div className="sensor-name">{ch.name || ch.id}</div>
                      <div className={`sensor-value${ch.low ? " warn-pill" : ""}`}>
                        {ch.remaining_ml != null ? `${ch.remaining_ml} ml` : "—"}
                        {ch.days_left != null ? ` · ${ch.days_left}d` : ""}
                        {ch.low ? ` · ${t("device.doser.low")}` : ""}
                      </div>
                    </div>
                  ))
                : null}
            </>
          ) : null}
          {cfg.skimmer ? (
            <>
              <div className="derived">
                <div className="sensor-name">{t("device.skimmer.cup_age")}</div>
                <div className={`sensor-value${rt.detail?.cup_due ? " warn-pill" : ""}`}>
                  {rt.detail?.days_since_cup_clean != null
                    ? `${rt.detail.days_since_cup_clean}d`
                    : "—"}
                  {rt.detail?.cup_due ? ` · ${t("device.skimmer.cup_due")}` : ""}
                </div>
              </div>
              <div className="derived">
                <div className="sensor-name">{t("device.skimmer.cup_level")}</div>
                <div className={`sensor-value${rt.detail?.cup_level_high ? " warn-pill" : ""}`}>
                  {rt.detail?.cup_level_pct != null ? `${rt.detail.cup_level_pct}%` : "—"}
                </div>
              </div>
            </>
          ) : null}
          <div className="derived">
            <div className="sensor-name">{t("equipment.link")}</div>
            <div className="sensor-value">
              {rt.online ? t("equipment.online") : t("equipment.offline")}
            </div>
          </div>
        </div>
        <div className="dev-actions">
          <button type="button" className="btn" onClick={() => void cmd("power", { on: true })}>
            {t("equipment.on")}
          </button>
          <button type="button" className="btn" onClick={() => void cmd("power", { on: false })}>
            {t("equipment.off")}
          </button>
          {cfg.ato ? (
            <button
              type="button"
              className="btn"
              disabled={!rt.detail?.salinity_locked}
              onClick={() => void cmd("clear_ato_lock")}
            >
              {t("device.cmd.clear_ato_lock")}
            </button>
          ) : null}
          {cfg.doser
            ? cfg.doser.channels.map((ch) => (
                <span key={ch.id} className="dev-actions-group">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void cmd("dose_now", { channel_id: ch.id })}
                  >
                    {t("device.cmd.dose_now", { channel: ch.name || ch.id })}
                  </button>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void cmd("refill_bottle", { channel_id: ch.id })}
                  >
                    {t("device.cmd.refill_bottle", { channel: ch.name || ch.id })}
                  </button>
                </span>
              ))
            : null}
          {cfg.skimmer ? (
            <button type="button" className="btn" onClick={() => void cmd("cup_cleaned")}>
              {t("device.cmd.cup_cleaned")}
            </button>
          ) : null}
          {cfg.lights ? (
            <>
              <button
                type="button"
                className="btn"
                onClick={() =>
                  void cmd("set_intensity", {
                    intensity_pct: cfg.lights?.intensity_pct ?? 80,
                  })
                }
              >
                {t("device.cmd.apply_intensity")}
              </button>
              <button type="button" className="btn" onClick={() => void cmd("feed_dim")}>
                {t("device.cmd.feed_dim")}
              </button>
              <button type="button" className="btn" onClick={() => void cmd("moon")}>
                {t("device.cmd.moon")}
              </button>
              <button type="button" className="btn" onClick={() => void cmd("clear_override")}>
                {t("device.cmd.clear_override")}
              </button>
            </>
          ) : null}
          <button type="button" className="btn" onClick={() => void cmd("simulate_online")}>
            {t("device.cmd.online")}
          </button>
          <button type="button" className="btn" onClick={() => void cmd("simulate_offline")}>
            {t("device.cmd.offline")}
          </button>
          <button type="button" className="btn" onClick={() => void cmd("reconnect")}>
            {t("device.cmd.reconnect")}
          </button>
        </div>
      </section>

      <section className="section">
        <h2>{t("device.section.general")}</h2>
        <div className="form-grid">
          <LabelWithHint label={t("device.field.label")} helpKey="help.device.label">
            <input
              type="text"
              value={(draft.label as string | undefined) ?? cfg.label}
              onChange={(e) => setDraft((d) => ({ ...d, label: e.target.value }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("device.field.enabled")} helpKey="help.device.enabled">
            <select
              value={String(draft.enabled ?? cfg.enabled)}
              onChange={(e) => setDraft((d) => ({ ...d, enabled: e.target.value === "true" }))}
            >
              <option value="true">{t("equipment.yes")}</option>
              <option value="false">{t("equipment.no")}</option>
            </select>
          </LabelWithHint>
          <LabelWithHint label={t("device.field.driver")} helpKey="help.device.driver">
            <select
              value={(draft.driver as string | undefined) ?? cfg.driver}
              onChange={(e) => setDraft((d) => ({ ...d, driver: e.target.value as DeviceConfig["driver"] }))}
            >
              <option value="mock">mock</option>
              <option value="tcp">tcp</option>
              <option value="none">none</option>
            </select>
          </LabelWithHint>
          <LabelWithHint className="span-2" label={t("device.field.notes")} helpKey="help.device.notes">
            <input
              type="text"
              value={(draft.notes as string | undefined) ?? cfg.notes}
              onChange={(e) => setDraft((d) => ({ ...d, notes: e.target.value }))}
            />
          </LabelWithHint>
        </div>
      </section>

      <section className="section">
        <h2>{t("device.section.connection")}</h2>
        <p className="lead">{t("device.section.connection.lead")}</p>
        <div className="form-grid">
          {(
            [
              ["host", "text"],
              ["port", "number"],
              ["timeout_sec", "number"],
              ["reconnect_sec", "number"],
              ["poll_interval_sec", "number"],
            ] as const
          ).map(([key, type]) => (
            <LabelWithHint key={key} label={t(`device.conn.${key}`)} helpKey={`help.device.conn.${key}`}>
              <input
                type={type}
                step={type === "number" ? "0.1" : undefined}
                value={
                  (draft.connection?.[key] as string | number | undefined) ??
                  (cfg.connection[key] as string | number)
                }
                onChange={(e) =>
                  mergeNested("connection", {
                    [key]: type === "number" ? Number(e.target.value) : e.target.value,
                  })
                }
              />
            </LabelWithHint>
          ))}
          <LabelWithHint label={t("device.conn.auto_reconnect")} helpKey="help.device.conn.auto_reconnect">
            <select
              value={String(draft.connection?.auto_reconnect ?? cfg.connection.auto_reconnect)}
              onChange={(e) =>
                mergeNested("connection", { auto_reconnect: e.target.value === "true" })
              }
            >
              <option value="true">{t("equipment.yes")}</option>
              <option value="false">{t("equipment.no")}</option>
            </select>
          </LabelWithHint>
        </div>
      </section>

      {cfg.pump ? <PumpFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} cmd={cmd} /> : null}
      {cfg.wavemaker ? (
        <WavemakerFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} cmd={cmd} />
      ) : null}
      {cfg.doser ? <DoserFields cfg={cfg} draft={draft} setDraft={setDraft} t={t} /> : null}
      {cfg.skimmer ? <SkimmerFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} /> : null}
      {cfg.heater ? <HeaterFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} /> : null}
      {cfg.cooler ? <CoolerFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} /> : null}
      {cfg.ato ? <AtoFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} /> : null}
      {cfg.lights ? <LightsFields cfg={cfg} draft={draft} mergeNested={mergeNested} t={t} /> : null}

      <div className="device-save-bar">
        <button type="button" className="btn" disabled={saving || !dirty} onClick={() => void save()}>
          {saving ? t("btn.saving") : t("btn.save")}
        </button>
        {dirty ? <span className="lead">{t("device.unsaved")}</span> : null}
        <button type="button" className="btn danger" onClick={() => void remove()}>
          {t("equipment.remove")}
        </button>
      </div>
    </div>
  );
}

type FieldProps = {
  cfg: DeviceConfig;
  draft: Draft;
  mergeNested: (key: keyof DeviceConfig, patch: Record<string, unknown>) => void;
  t: (key: string, params?: Record<string, string | number>) => string;
  cmd?: (action: string, params?: Record<string, unknown>) => Promise<void>;
};

function PumpFields({ cfg, draft, mergeNested, t, cmd }: FieldProps) {
  const p = { ...cfg.pump!, ...draft.pump };
  return (
    <section className="section">
      <h2>{t("device.section.pump")}</h2>
      <div className="form-grid">
        <Num
          label={t("device.pump.speed")}
          help="help.device.pump.speed"
          value={p.speed_pct}
          onChange={(v) => mergeNested("pump", { speed_pct: v })}
        />
        <Num
          label={t("device.pump.min")}
          help="help.device.pump.min"
          value={p.min_speed_pct}
          onChange={(v) => mergeNested("pump", { min_speed_pct: v })}
        />
        <Num
          label={t("device.pump.max")}
          help="help.device.pump.max"
          value={p.max_speed_pct}
          onChange={(v) => mergeNested("pump", { max_speed_pct: v })}
        />
        <Num
          label={t("device.pump.ramp")}
          help="help.device.pump.ramp"
          value={p.ramp_sec}
          step="0.5"
          onChange={(v) => mergeNested("pump", { ramp_sec: v })}
        />
        <Bool
          label={t("device.pump.feed_pause")}
          help="help.device.pump.feed_pause"
          value={p.feed_pause}
          onChange={(v) => mergeNested("pump", { feed_pause: v })}
          t={t}
        />
        <Bool
          label={t("device.pump.maint_off")}
          help="help.device.pump.maint_off"
          value={p.maintenance_off}
          onChange={(v) => mergeNested("pump", { maintenance_off: v })}
          t={t}
        />
        <Bool
          label={t("device.pump.emerg_off")}
          help="help.device.pump.emerg_off"
          value={p.emergency_off}
          onChange={(v) => mergeNested("pump", { emergency_off: v })}
          t={t}
        />
      </div>
      {cmd ? (
        <div className="dev-actions">
          <button
            type="button"
            className="btn"
            onClick={() => void cmd("set_speed", { speed_pct: p.speed_pct })}
          >
            {t("device.cmd.apply_speed")}
          </button>
        </div>
      ) : null}
    </section>
  );
}

function WavemakerFields({ cfg, draft, mergeNested, t, cmd }: FieldProps) {
  const w = { ...cfg.wavemaker!, ...draft.wavemaker };
  return (
    <section className="section">
      <h2>{t("device.section.wavemaker")}</h2>
      <div className="form-grid">
        <LabelWithHint label={t("device.wave.mode")} helpKey="help.device.wave.mode">
          <select
            value={w.mode}
            onChange={(e) => mergeNested("wavemaker", { mode: e.target.value })}
          >
            {["constant", "pulse", "sine", "random", "feed"].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </LabelWithHint>
        <Num
          label={t("device.pump.speed")}
          help="help.device.pump.speed"
          value={w.speed_pct}
          onChange={(v) => mergeNested("wavemaker", { speed_pct: v })}
        />
        <Num
          label={t("device.wave.pulse_on")}
          help="help.device.wave.pulse_on"
          value={w.pulse_on_sec}
          step="0.5"
          onChange={(v) => mergeNested("wavemaker", { pulse_on_sec: v })}
        />
        <Num
          label={t("device.wave.pulse_off")}
          help="help.device.wave.pulse_off"
          value={w.pulse_off_sec}
          step="0.5"
          onChange={(v) => mergeNested("wavemaker", { pulse_off_sec: v })}
        />
        <Bool
          label={t("device.wave.night")}
          help="help.device.wave.night"
          value={w.night_mode}
          onChange={(v) => mergeNested("wavemaker", { night_mode: v })}
          t={t}
        />
        <Num
          label={t("device.wave.night_speed")}
          help="help.device.wave.night_speed"
          value={w.night_speed_pct}
          onChange={(v) => mergeNested("wavemaker", { night_speed_pct: v })}
        />
        <Time
          label={t("device.wave.night_start")}
          help="help.device.wave.night_start"
          value={w.night_start}
          onChange={(v) => mergeNested("wavemaker", { night_start: v })}
        />
        <Time
          label={t("device.wave.night_end")}
          help="help.device.wave.night_end"
          value={w.night_end}
          onChange={(v) => mergeNested("wavemaker", { night_end: v })}
        />
        <Num
          label={t("device.wave.feed_sec")}
          help="help.device.wave.feed_sec"
          value={w.feed_pause_sec}
          onChange={(v) => mergeNested("wavemaker", { feed_pause_sec: v })}
        />
      </div>
      {cmd ? (
        <div className="dev-actions">
          <button
            type="button"
            className="btn"
            onClick={() => void cmd("set_mode", { mode: w.mode })}
          >
            {t("device.cmd.apply_mode")}
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => void cmd("set_speed", { speed_pct: w.speed_pct })}
          >
            {t("device.cmd.apply_speed")}
          </button>
        </div>
      ) : null}
    </section>
  );
}

function DoserFields({
  cfg,
  draft,
  setDraft,
  t,
}: {
  cfg: DeviceConfig;
  draft: Draft;
  setDraft: Dispatch<SetStateAction<Draft>>;
  t: (key: string, params?: Record<string, string | number>) => string;
}) {
  const base = cfg.doser!;
  const channels = draft.doser?.channels ?? base.channels;
  const inter = draft.doser?.inter_channel_delay_sec ?? base.inter_channel_delay_sec;
  const prime = draft.doser?.prime_ml ?? base.prime_ml;

  const updateChannel = (idx: number, patch: Partial<DoserChannelConfig>) => {
    const next = channels.map((c, i) => (i === idx ? { ...c, ...patch } : c));
    setDraft((d) => ({ ...d, doser: { ...d.doser, channels: next } }));
  };

  return (
    <section className="section">
      <h2>{t("device.section.doser")}</h2>
      <div className="form-grid">
        <Num
          label={t("device.doser.delay")}
          help="help.device.doser.delay"
          value={inter}
          onChange={(v) =>
            setDraft((d) => ({ ...d, doser: { ...d.doser, inter_channel_delay_sec: v } }))
          }
        />
        <Num
          label={t("device.doser.prime")}
          help="help.device.doser.prime"
          value={prime}
          step="0.1"
          onChange={(v) => setDraft((d) => ({ ...d, doser: { ...d.doser, prime_ml: v } }))}
        />
        <Bool
          label={t("device.doser.pause_maint")}
          help="help.device.doser.pause_maint"
          value={draft.doser?.pause_on_maintenance ?? base.pause_on_maintenance}
          onChange={(v) =>
            setDraft((d) => ({ ...d, doser: { ...d.doser, pause_on_maintenance: v } }))
          }
          t={t}
        />
        <Bool
          label={t("device.doser.pause_emerg")}
          help="help.device.doser.pause_emerg"
          value={draft.doser?.pause_on_emergency ?? base.pause_on_emergency}
          onChange={(v) =>
            setDraft((d) => ({ ...d, doser: { ...d.doser, pause_on_emergency: v } }))
          }
          t={t}
        />
      </div>
      {channels.map((ch, idx) => (
        <div key={ch.id} className="doser-channel">
          <h3>
            {ch.name} <span className="ams-tag">({ch.id})</span>
          </h3>
          <div className="form-grid">
            <LabelWithHint label={t("device.doser.ch_name")} helpKey="help.device.doser.ch_name">
              <input
                type="text"
                value={ch.name}
                onChange={(e) => updateChannel(idx, { name: e.target.value })}
              />
            </LabelWithHint>
            <Bool
              label={t("device.field.enabled")}
              help="help.device.enabled"
              value={ch.enabled}
              onChange={(v) => updateChannel(idx, { enabled: v })}
              t={t}
            />
            <Num
              label={t("device.doser.ml_day")}
              help="help.device.doser.ml_day"
              value={ch.ml_per_day}
              step="0.1"
              onChange={(v) => updateChannel(idx, { ml_per_day: v })}
            />
            <Num
              label={t("device.doser.ml_min")}
              help="help.device.doser.ml_min"
              value={ch.ml_per_minute}
              step="0.1"
              onChange={(v) => updateChannel(idx, { ml_per_minute: v })}
            />
            <Num
              label={t("device.doser.bottle")}
              help="help.device.doser.bottle"
              value={ch.bottle_ml}
              onChange={(v) => updateChannel(idx, { bottle_ml: v })}
            />
            <Num
              label={t("device.doser.remaining")}
              help="help.device.doser.remaining"
              value={ch.remaining_ml}
              onChange={(v) => updateChannel(idx, { remaining_ml: v })}
            />
            <Num
              label={t("device.doser.calib")}
              help="help.device.doser.calib"
              value={ch.calibration_factor}
              step="0.01"
              onChange={(v) => updateChannel(idx, { calibration_factor: v })}
            />
            <LabelWithHint label={t("device.doser.times")} helpKey="help.device.doser.times">
              <input
                type="text"
                value={ch.dose_times.join(", ")}
                onChange={(e) =>
                  updateChannel(idx, {
                    dose_times: e.target.value
                      .split(",")
                      .map((s) => s.trim())
                      .filter(Boolean),
                  })
                }
              />
            </LabelWithHint>
          </div>
        </div>
      ))}
    </section>
  );
}

function SkimmerFields({ cfg, draft, mergeNested, t }: FieldProps) {
  const s = { ...cfg.skimmer!, ...draft.skimmer };
  return (
    <section className="section">
      <h2>{t("device.section.skimmer")}</h2>
      <div className="form-grid">
        <Bool
          label={t("device.skimmer.night_off")}
          help="help.device.skimmer.night_off"
          value={s.night_off}
          onChange={(v) => mergeNested("skimmer", { night_off: v })}
          t={t}
        />
        <Time
          label={t("device.skimmer.night_start")}
          help="help.device.skimmer.night_start"
          value={s.night_start}
          onChange={(v) => mergeNested("skimmer", { night_start: v })}
        />
        <Time
          label={t("device.skimmer.night_end")}
          help="help.device.skimmer.night_end"
          value={s.night_end}
          onChange={(v) => mergeNested("skimmer", { night_end: v })}
        />
        <Num
          label={t("device.skimmer.air")}
          help="help.device.skimmer.air"
          value={s.air_valve_pct}
          onChange={(v) => mergeNested("skimmer", { air_valve_pct: v })}
        />
        <Num
          label={t("device.skimmer.cup_days")}
          help="help.device.skimmer.cup_days"
          value={s.cup_clean_interval_days}
          onChange={(v) => mergeNested("skimmer", { cup_clean_interval_days: v })}
        />
        <LabelWithHint label={t("device.skimmer.last_clean")} helpKey="help.device.skimmer.last_clean">
          <input
            type="date"
            value={s.last_cup_clean_on ?? ""}
            onChange={(e) => mergeNested("skimmer", { last_cup_clean_on: e.target.value || null })}
          />
        </LabelWithHint>
        <Num
          label={t("device.skimmer.cup_level")}
          help="help.device.skimmer.cup_level"
          value={s.cup_level_pct ?? 0}
          onChange={(v) => mergeNested("skimmer", { cup_level_pct: v })}
        />
        <Num
          label={t("device.skimmer.cup_alarm")}
          help="help.device.skimmer.cup_alarm"
          value={s.cup_level_alarm_pct ?? 80}
          onChange={(v) => mergeNested("skimmer", { cup_level_alarm_pct: v })}
        />
      </div>
    </section>
  );
}

function HeaterFields({ cfg, draft, mergeNested, t }: FieldProps) {
  const h = { ...cfg.heater!, ...draft.heater };
  return (
    <section className="section">
      <h2>{t("device.section.heater")}</h2>
      <p className="lead">{t("device.heater.lead")}</p>
      <div className="form-grid">
        <Bool
          label={t("device.field.enabled")}
          help="help.device.enabled"
          value={h.enabled}
          onChange={(v) => mergeNested("heater", { enabled: v })}
          t={t}
        />
        <Num
          label={t("device.heater.watts")}
          help="help.device.heater.watts"
          value={h.rated_watts}
          onChange={(v) => mergeNested("heater", { rated_watts: v })}
        />
        <Num
          label={t("device.heater.failsafe")}
          help="help.device.heater.failsafe"
          value={h.failsafe_temp_c}
          step="0.1"
          onChange={(v) => mergeNested("heater", { failsafe_temp_c: v })}
        />
        <Num
          label={t("device.heater.max_on")}
          help="help.device.heater.max_on"
          value={h.max_on_sec}
          onChange={(v) => mergeNested("heater", { max_on_sec: v })}
        />
        <LabelWithHint label={t("device.heater.probe")} helpKey="help.device.heater.probe">
          <input
            type="text"
            value={h.probe_id}
            onChange={(e) => mergeNested("heater", { probe_id: e.target.value })}
          />
        </LabelWithHint>
      </div>
    </section>
  );
}

function CoolerFields({ cfg, draft, mergeNested, t }: FieldProps) {
  const c = { ...cfg.cooler!, ...draft.cooler };
  return (
    <section className="section">
      <h2>{t("device.section.cooler")}</h2>
      <p className="lead">{t("device.cooler.lead")}</p>
      <div className="form-grid">
        <Bool
          label={t("device.field.enabled")}
          help="help.device.enabled"
          value={c.enabled}
          onChange={(v) => mergeNested("cooler", { enabled: v })}
          t={t}
        />
        <Num
          label={t("device.cooler.min_run")}
          help="help.device.cooler.min_run"
          value={c.min_run_sec}
          onChange={(v) => mergeNested("cooler", { min_run_sec: v })}
        />
        <Num
          label={t("device.cooler.fan")}
          help="help.device.cooler.fan"
          value={c.fan_speed_pct}
          onChange={(v) => mergeNested("cooler", { fan_speed_pct: v })}
        />
      </div>
    </section>
  );
}

function AtoFields({ cfg, draft, mergeNested, t }: FieldProps) {
  const a = { ...cfg.ato!, ...draft.ato };
  return (
    <section className="section">
      <h2>{t("device.section.ato")}</h2>
      <div className="form-grid">
        <Bool
          label={t("device.field.enabled")}
          help="help.device.enabled"
          value={a.enabled}
          onChange={(v) => mergeNested("ato", { enabled: v })}
          t={t}
        />
        <Num
          label={t("device.ato.max_run")}
          help="help.device.ato.max_run"
          value={a.max_run_sec}
          onChange={(v) => mergeNested("ato", { max_run_sec: v })}
        />
        <Num
          label={t("device.ato.cooldown")}
          help="help.device.ato.cooldown"
          value={a.cooldown_sec}
          onChange={(v) => mergeNested("ato", { cooldown_sec: v })}
        />
        <Num
          label={t("device.ato.daily")}
          help="help.device.ato.daily"
          value={a.daily_ml_limit}
          onChange={(v) => mergeNested("ato", { daily_ml_limit: v })}
        />
        <Num
          label={t("device.ato.rate")}
          help="help.device.ato.rate"
          value={a.ml_per_minute}
          onChange={(v) => mergeNested("ato", { ml_per_minute: v })}
        />
        <Num
          label={t("device.ato.res_alarm")}
          help="help.device.ato.res_alarm"
          value={a.reservoir_alarm_pct}
          onChange={(v) => mergeNested("ato", { reservoir_alarm_pct: v })}
        />
        <Num
          label={t("device.ato.res_cap")}
          help="help.device.ato.res_cap"
          value={a.reservoir_capacity_l}
          step="0.1"
          onChange={(v) => mergeNested("ato", { reservoir_capacity_l: v })}
        />
        <Bool
          label={t("device.ato.sal_lock")}
          help="help.device.ato.sal_lock"
          value={a.salinity_lockout}
          onChange={(v) => mergeNested("ato", { salinity_lockout: v })}
          t={t}
        />
        <Num
          label={t("device.ato.sal_rise")}
          help="help.device.ato.sal_rise"
          value={a.salinity_rise_ppt}
          step="0.05"
          onChange={(v) => mergeNested("ato", { salinity_rise_ppt: v })}
        />
      </div>
    </section>
  );
}

function LightsFields({ cfg, draft, mergeNested, t }: FieldProps) {
  const l = { ...cfg.lights!, ...draft.lights };
  return (
    <section className="section">
      <h2>{t("device.section.lights")}</h2>
      <div className="form-grid">
        <LabelWithHint label={t("device.lights.driver")} helpKey="help.device.lights.driver">
          <select
            value={l.driver}
            onChange={(e) => mergeNested("lights", { driver: e.target.value })}
          >
            <option value="radion_ble">radion_ble</option>
            <option value="mock">mock</option>
            <option value="schedule">schedule</option>
          </select>
        </LabelWithHint>
        <LabelWithHint label={t("device.lights.model")} helpKey="help.device.lights.model">
          <select
            value={l.model ?? "XR15"}
            onChange={(e) => mergeNested("lights", { model: e.target.value })}
          >
            <option value="XR15">XR15</option>
            <option value="XR30">XR30</option>
            <option value="G5">G5</option>
            <option value="G6">G6</option>
            <option value="other">other</option>
          </select>
        </LabelWithHint>
        <LabelWithHint label={t("device.lights.ble")} helpKey="help.device.lights.ble">
          <input
            type="text"
            value={l.ble_address ?? ""}
            onChange={(e) => mergeNested("lights", { ble_address: e.target.value })}
            placeholder="AA:BB:CC:DD:EE:01"
          />
        </LabelWithHint>
        <Time
          label={t("device.lights.on")}
          help="help.device.lights.on"
          value={l.schedule_on}
          onChange={(v) => mergeNested("lights", { schedule_on: v })}
        />
        <Time
          label={t("device.lights.off")}
          help="help.device.lights.off"
          value={l.schedule_off}
          onChange={(v) => mergeNested("lights", { schedule_off: v })}
        />
        <Num
          label={t("device.lights.intensity")}
          help="help.device.lights.intensity"
          value={l.intensity_pct}
          onChange={(v) => mergeNested("lights", { intensity_pct: v })}
        />
        <Num
          label={t("device.lights.feed_dim")}
          help="help.device.lights.feed_dim"
          value={l.feed_dim_pct}
          onChange={(v) => mergeNested("lights", { feed_dim_pct: v })}
        />
        <Bool
          label={t("device.lights.apply_feed_dim")}
          help="help.device.lights.apply_feed_dim"
          value={l.apply_feed_dim ?? true}
          onChange={(v) => mergeNested("lights", { apply_feed_dim: v })}
          t={t}
        />
        <Num
          label={t("device.lights.emergency_dim")}
          help="help.device.lights.emergency_dim"
          value={l.emergency_dim_pct ?? 0}
          onChange={(v) => mergeNested("lights", { emergency_dim_pct: v })}
        />
        <Bool
          label={t("device.lights.emergency_off")}
          help="help.device.lights.emergency_off"
          value={l.emergency_off ?? true}
          onChange={(v) => mergeNested("lights", { emergency_off: v })}
          t={t}
        />
        <Bool
          label={t("device.lights.moon")}
          help="help.device.lights.moon"
          value={l.moon_mode}
          onChange={(v) => mergeNested("lights", { moon_mode: v })}
          t={t}
        />
        <Num
          label={t("device.lights.moon_pct")}
          help="help.device.lights.moon_pct"
          value={l.moon_pct}
          onChange={(v) => mergeNested("lights", { moon_pct: v })}
        />
      </div>
    </section>
  );
}

function Num({
  label,
  help,
  value,
  onChange,
  step = "1",
}: {
  label: string;
  help: string;
  value: number;
  onChange: (v: number) => void;
  step?: string;
}) {
  return (
    <LabelWithHint label={label} helpKey={help}>
      <input type="number" step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </LabelWithHint>
  );
}

function Time({
  label,
  help,
  value,
  onChange,
}: {
  label: string;
  help: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <LabelWithHint label={label} helpKey={help}>
      <input type="time" value={value} onChange={(e) => onChange(e.target.value)} />
    </LabelWithHint>
  );
}

function Bool({
  label,
  help,
  value,
  onChange,
  t,
}: {
  label: string;
  help: string;
  value: boolean;
  onChange: (v: boolean) => void;
  t: (key: string) => string;
}) {
  return (
    <LabelWithHint label={label} helpKey={help}>
      <select value={String(value)} onChange={(e) => onChange(e.target.value === "true")}>
        <option value="true">{t("equipment.yes")}</option>
        <option value="false">{t("equipment.no")}</option>
      </select>
    </LabelWithHint>
  );
}

// silence unused type import in some TS configs
export type { DeviceSnapshot };
