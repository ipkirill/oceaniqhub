import type { AlarmPanel, AlarmRecord } from "../api";

export function alarmMessage(
  t: (key: string, params?: Record<string, string | number>) => string,
  sensorLabel: (id: string) => string,
  a: Pick<AlarmRecord, "code" | "params" | "description">,
): string {
  const merged: Record<string, string | number> = { ...(a.params ?? {}) };
  if (typeof merged.sensor === "string") {
    merged.sensor = sensorLabel(merged.sensor);
  }
  if (typeof merged.probe === "string") {
    const probeKey = `probe.${merged.probe}`;
    const probeLabel = t(probeKey);
    merged.probe = probeLabel === probeKey ? merged.probe : probeLabel;
  }
  const key = `alarm.${a.code}`;
  const translated = t(key, merged);
  return translated === key ? a.description || a.code : translated;
}

export function alarmBanner(
  t: (key: string, params?: Record<string, string | number>) => string,
  panel: Pick<AlarmPanel, "banner_level" | "unack_count" | "active_count">,
): string {
  const n = panel.banner_level === "alarm" ? panel.unack_count : panel.active_count;
  return t(`alarms.banner.${panel.banner_level}`, { n });
}
