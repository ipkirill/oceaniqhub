export type SensorStatus = "ok" | "warn" | "critical" | "offline";
export type OperatingMode = "normal" | "feed" | "maintenance" | "emergency";
export type AlarmPriority = "E" | "A" | "W" | "C";
export type AlarmState = "NORMAL" | "UNACK" | "ACK" | "CLEARED_UNACK";
export type JournalSeverity = "info" | "warn" | "crit";
export type JournalCategory = "mode" | "equipment" | "safety" | "parameters" | "system" | string;

export interface SensorReading {
  id: string;
  kind: string;
  label: string;
  value: number;
  unit: string;
  status: SensorStatus;
  timestamp: string;
  group?: string;
  min_safe?: number | null;
  max_safe?: number | null;
}

export interface ActuatorState {
  id: string;
  label: string;
  kind: string;
  on: boolean;
  controllable: boolean;
  auto?: boolean;
  note: string;
}

export interface DerivedMetric {
  id: string;
  label: string;
  value: number | string;
  unit: string;
  hint: string;
  params?: Record<string, string | number>;
}

export interface ModeState {
  mode: OperatingMode;
  feed_remaining_sec: number;
  reason: string;
  feed_preset?: string | null;
  feed_note?: string | null;
}

export interface SceneSnapshot {
  id?: string | null;
  label: string;
  until?: string | null;
  remaining_sec: number;
}

export type SceneId = "feed" | "maintenance" | "night" | "exhibit" | "normal";

export interface AlarmRecord {
  tag: string;
  priority: AlarmPriority;
  state: AlarmState;
  code: string;
  params?: Record<string, string | number>;
  description: string;
  raised_at: string;
  updated_at: string;
}

export interface AlarmHistoryEvent {
  ts: string;
  action: string;
  tag: string;
  priority: AlarmPriority;
  detail: string;
}

export interface AlarmPanel {
  alarms: AlarmRecord[];
  history: AlarmHistoryEvent[];
  unack_count: number;
  active_count: number;
  horn: boolean;
  horn_silence: boolean;
  banner: string;
  banner_level: "ok" | "warn" | "alarm";
}

export interface JournalEvent {
  id: string;
  ts: string;
  category: JournalCategory;
  code: string;
  severity: JournalSeverity;
  message: string;
  params?: Record<string, string | number | boolean | string[]>;
}

export interface TankParameters {
  hero_title: string;
  aquarium_description: string;
  system_description: string;
  tank_volume_l: number;
  target_temp_c: number;
  temp_hysteresis_c: number;
  temp_alarm_low_c: number;
  temp_alarm_high_c: number;
  cooler_on_above_c: number;
  target_salinity_ppt: number;
  salinity_alarm_low_ppt: number;
  salinity_alarm_high_ppt: number;
  ph_alarm_low: number;
  ph_alarm_high: number;
  ato_enabled: boolean;
  ato_daily_ml_limit: number;
  ato_ml_per_minute: number;
  ato_reservoir_alarm_pct: number;
  lights_on: string;
  lights_off: string;
  skimmer_night_off: boolean;
  skimmer_off_start: string;
  skimmer_off_end: string;
  feed_duration_min: number;
  alk_dkh?: number | null;
  ca_ppm?: number | null;
  mg_ppm?: number | null;
  no3_ppm?: number | null;
  po4_ppm?: number | null;
  chemistry_tested_on?: string | null;
  last_water_change_on?: string | null;
  water_change_interval_days: number;
  last_water_change_pct?: number;
  salt_g_per_l?: number;
}

export type DeviceDriver = "mock" | "tcp" | "none";
export type DeviceKind =
  | "jebao_pump"
  | "jebao_wavemaker"
  | "jebao_doser"
  | "skimmer"
  | "heater"
  | "cooler"
  | "ato"
  | "lights";

export interface DeviceCatalogItem {
  kind: DeviceKind;
  role: string;
  label: string;
  description: string;
  default_driver: DeviceDriver;
}

export interface ConnectionConfig {
  host: string;
  port: number;
  timeout_sec: number;
  reconnect_sec: number;
  auto_reconnect: boolean;
  poll_interval_sec: number;
}

export interface PumpConfig {
  speed_pct: number;
  min_speed_pct: number;
  max_speed_pct: number;
  power_on: boolean;
  feed_pause: boolean;
  maintenance_off: boolean;
  emergency_off: boolean;
  power_on_boot: boolean;
  ramp_sec: number;
}

export interface WavemakerConfig {
  mode: "constant" | "pulse" | "sine" | "random" | "feed";
  speed_pct: number;
  min_speed_pct: number;
  max_speed_pct: number;
  power_on: boolean;
  pulse_on_sec: number;
  pulse_off_sec: number;
  night_mode: boolean;
  night_speed_pct: number;
  night_start: string;
  night_end: string;
  feed_pause: boolean;
  feed_pause_sec: number;
  maintenance_off: boolean;
  emergency_off: boolean;
}

export interface DoserChannelConfig {
  id: string;
  name: string;
  enabled: boolean;
  ml_per_day: number;
  ml_per_minute: number;
  dose_times: string[];
  bottle_ml: number;
  remaining_ml: number;
  calibration_factor: number;
  low_level_ml: number;
}

export interface DoserConfig {
  channels: DoserChannelConfig[];
  inter_channel_delay_sec: number;
  power_on: boolean;
  pause_on_feed: boolean;
  pause_on_maintenance: boolean;
  pause_on_emergency: boolean;
  prime_ml: number;
}

export interface SkimmerConfig {
  power_on: boolean;
  night_off: boolean;
  night_start: string;
  night_end: string;
  air_valve_pct: number;
  cup_clean_interval_days: number;
  last_cup_clean_on?: string | null;
  cup_level_pct?: number;
  cup_level_alarm_pct?: number;
  emergency_off: boolean;
}

export interface HeaterConfig {
  power_on: boolean;
  rated_watts: number;
  max_on_sec: number;
  failsafe_temp_c: number;
  probe_id: string;
  enabled: boolean;
}

export interface CoolerConfig {
  power_on: boolean;
  min_run_sec: number;
  fan_speed_pct: number;
  enabled: boolean;
}

export interface AtoDeviceConfig {
  power_on: boolean;
  enabled: boolean;
  max_run_sec: number;
  cooldown_sec: number;
  daily_ml_limit: number;
  ml_per_minute: number;
  reservoir_alarm_pct: number;
  reservoir_capacity_l: number;
  salinity_lockout: boolean;
  salinity_rise_ppt: number;
  pause_on_feed: boolean;
  pause_on_maintenance: boolean;
  pause_on_emergency: boolean;
}

export interface LightsConfig {
  power_on: boolean;
  driver: "schedule" | "radion_ble" | "mock";
  model: "XR15" | "XR30" | "G5" | "G6" | "other";
  ble_address: string;
  schedule_on: string;
  schedule_off: string;
  intensity_pct: number;
  feed_dim_pct: number;
  apply_feed_dim: boolean;
  emergency_off: boolean;
  emergency_dim_pct: number;
  moon_mode: boolean;
  moon_pct: number;
}

export interface DeviceConfig {
  id: string;
  kind: DeviceKind;
  label: string;
  role: string;
  enabled: boolean;
  driver: DeviceDriver;
  notes: string;
  connection: ConnectionConfig;
  pump?: PumpConfig | null;
  wavemaker?: WavemakerConfig | null;
  doser?: DoserConfig | null;
  skimmer?: SkimmerConfig | null;
  heater?: HeaterConfig | null;
  cooler?: CoolerConfig | null;
  ato?: AtoDeviceConfig | null;
  lights?: LightsConfig | null;
}

export interface DeviceRuntime {
  id: string;
  online: boolean;
  power_on: boolean;
  speed_pct?: number | null;
  mode?: string | null;
  last_error: string;
  last_seen?: string | null;
  detail?: Record<string, unknown>;
}

export interface DeviceSnapshot {
  config: DeviceConfig;
  runtime: DeviceRuntime;
}

export interface SystemSnapshot {
  tank_name: string;
  tank_volume_l: number;
  environment: string;
  sensor_backend: string;
  mqtt_enabled: boolean;
  timestamp: string;
  sensors: SensorReading[];
  actuators: ActuatorState[];
  alarms: AlarmRecord[];
  alarm_panel: AlarmPanel;
  journal: JournalEvent[];
  devices: DeviceSnapshot[];
  probes: ProbeSnapshot[];
  parameters: TankParameters;
  derived: DerivedMetric[];
  mode: ModeState;
  scene?: SceneSnapshot;
}

export type ProbeId = "ph" | "conductivity" | "orp";
export type ProbeCalStatus = "unknown" | "ok" | "due_soon" | "overdue";

export interface ProbeSnapshot {
  id: ProbeId;
  label: string;
  last_calibrated_on: string | null;
  interval_days: number;
  installed_on: string | null;
  expected_life_days: number;
  notes: string;
  days_since_cal: number | null;
  days_installed: number | null;
  cal_status: ProbeCalStatus;
  aging: boolean;
  sensor_id: string;
}

export interface HistoryPoint {
  timestamp: string;
  value: number;
}

export interface SensorHistory {
  id: string;
  points: HistoryPoint[];
}

const API_BASE = import.meta.env.VITE_API_URL ?? "";

const AUTH_TOKEN_KEY = "oceaniqhub.auth.token";

export type AuthRole = "guest" | "admin" | "developer";

export interface AuthStatus {
  role: AuthRole;
  expires_at: number;
  admin_configured: boolean;
  developer_configured: boolean;
}

export interface AuthSession {
  role: AuthRole;
  token: string;
  expires_at: number;
}

type ForbiddenHandler = () => void;
let forbiddenHandler: ForbiddenHandler | null = null;

export function setForbiddenHandler(handler: ForbiddenHandler | null): void {
  forbiddenHandler = handler;
}

export function getAuthToken(): string | null {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
  else localStorage.removeItem(AUTH_TOKEN_KEY);
}

export async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = getAuthToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
    headers.set("X-Oceaniq-Token", token);
  }
  const res = await fetch(input, { ...init, headers });
  if (res.status === 403) forbiddenHandler?.();
  if (res.headers.get("X-Oceaniq-Demo") === "blocked") {
    window.dispatchEvent(new Event("oceaniq-demo-blocked"));
  }
  return res;
}

export async function fetchAuthMe(): Promise<AuthStatus> {
  const res = await apiFetch(`${API_BASE}/api/auth/me`);
  if (!res.ok) throw new Error("Failed to load auth");
  return res.json();
}

export async function unlockWithPassword(password: string): Promise<AuthSession> {
  const res = await apiFetch(`${API_BASE}/api/auth/unlock`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "wrong password");
  }
  const session = (await res.json()) as AuthSession;
  setAuthToken(session.token);
  return session;
}

export async function lockSession(): Promise<AuthStatus> {
  try {
    const res = await apiFetch(`${API_BASE}/api/auth/lock`, { method: "POST" });
    if (res.ok) {
      setAuthToken(null);
      return res.json();
    }
  } catch {
    /* ignore */
  }
  setAuthToken(null);
  return {
    role: "guest",
    expires_at: 0,
    admin_configured: true,
    developer_configured: true,
  };
}


export async function fetchHistory(): Promise<SensorHistory[]> {
  const res = await apiFetch(`${API_BASE}/api/history`);
  if (!res.ok) throw new Error("Failed to load history");
  return res.json();
}

export async function setActuator(id: string, on: boolean): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/actuators/${id}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ on }),
  });
  if (!res.ok) throw new Error("Failed to update actuator");
}

export async function setMode(mode: OperatingMode, reason = ""): Promise<void> {
  await apiFetch(`${API_BASE}/api/mode`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode, reason }),
  });
}

export interface ScenesCatalog {
  scenes: { id: SceneId; label: string; timed: boolean; active: boolean }[];
  active: SceneSnapshot;
}

export async function activateScene(id: SceneId | string): Promise<ScenesCatalog> {
  const res = await apiFetch(`${API_BASE}/api/scenes/${encodeURIComponent(id)}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function clearScene(): Promise<ScenesCatalog> {
  const res = await apiFetch(`${API_BASE}/api/scenes/clear`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export interface FeedSession {
  id: string;
  started_at: string;
  preset: string;
  minutes: number;
  ended_at?: string | null;
  note?: string;
  food_landed_at?: string | null;
  food_note?: string;
}

export async function startFeed(body: {
  preset?: string;
  minutes?: number;
  note?: string;
}): Promise<ModeState> {
  const res = await apiFetch(`${API_BASE}/api/feed/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function extendFeed(minutes = 5): Promise<ModeState> {
  const res = await apiFetch(`${API_BASE}/api/feed/extend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ minutes }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function endFeed(): Promise<ModeState> {
  const res = await apiFetch(`${API_BASE}/api/feed/end`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function foodLanded(note = ""): Promise<FeedSession> {
  const res = await apiFetch(`${API_BASE}/api/feed/food-landed`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ note }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchFeedLog(limit = 10): Promise<FeedSession[]> {
  const res = await apiFetch(`${API_BASE}/api/feed/log?limit=${limit}`);
  if (!res.ok) throw new Error("Failed to load feed log");
  return res.json();
}

export interface MaintenanceTask {
  id: string;
  label: string;
  interval_days: number;
  last_done_on?: string | null;
  days_since?: number | null;
  days_until_due?: number | null;
  due: boolean;
}

export async function fetchMaintenance(): Promise<MaintenanceTask[]> {
  const res = await apiFetch(`${API_BASE}/api/maintenance`);
  if (!res.ok) throw new Error("Failed to load maintenance");
  return res.json();
}

export async function markMaintenanceDone(taskId: string): Promise<MaintenanceTask> {
  const res = await apiFetch(`${API_BASE}/api/maintenance/${encodeURIComponent(taskId)}/done`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function patchParameters(patch: Partial<TankParameters>): Promise<void> {
  await apiFetch(`${API_BASE}/api/parameters`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
}

export interface TestEntry {
  id: string;
  tested_on: string;
  alk_dkh?: number | null;
  ca_ppm?: number | null;
  mg_ppm?: number | null;
  no3_ppm?: number | null;
  po4_ppm?: number | null;
  note?: string;
}

export interface TestEntryInput {
  tested_on?: string;
  alk_dkh?: number | null;
  ca_ppm?: number | null;
  mg_ppm?: number | null;
  no3_ppm?: number | null;
  po4_ppm?: number | null;
  note?: string;
}

export interface TrendPoint {
  date: string;
  value: number;
}

export interface DriftHint {
  metric: string;
  delta: number;
  unit: string;
  hint: "stable" | "up" | "down" | string;
  label: string;
}

export interface TrendsSnapshot {
  window_days: number;
  series: Record<string, TrendPoint[]>;
  drift: DriftHint[];
}

export async function fetchTests(days?: number): Promise<TestEntry[]> {
  const q = days != null ? `?days=${days}` : "";
  const res = await apiFetch(`${API_BASE}/api/tests${q}`);
  if (!res.ok) throw new Error("Failed to load tests");
  return res.json();
}

export async function fetchTestTrends(window = 30): Promise<TrendsSnapshot> {
  const res = await apiFetch(`${API_BASE}/api/tests/trends?window=${window}`);
  if (!res.ok) throw new Error("Failed to load trends");
  return res.json();
}

export async function createTest(body: TestEntryInput): Promise<TestEntry> {
  const res = await apiFetch(`${API_BASE}/api/tests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to create test");
  }
  return res.json();
}

export async function deleteTest(id: string): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/tests/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete test");
}

export type ChemistryMetric = "alk" | "ca" | "mg";
export type ChemistryHintSeverity = "ok" | "info" | "warn";

export interface ChemistryHint {
  code: string;
  severity: ChemistryHintSeverity;
  params: Record<string, string>;
}

export interface ChemistryBalance {
  alk_dkh?: number | null;
  ca_ppm?: number | null;
  mg_ppm?: number | null;
  tank_volume_l: number;
  chemistry_tested_on?: string | null;
  hints: ChemistryHint[];
  has_data: boolean;
}

export interface ChemistryDosePreview {
  metric: ChemistryMetric;
  current: number;
  target: number;
  volume_l: number;
  strength: number;
  days: number;
  deficit: number;
  ml: number;
  ml_per_day: number;
  unit: string;
  already_at_or_above: boolean;
}

export interface ChemistryDefaults {
  ideals: Record<ChemistryMetric, number>;
  strengths: Record<ChemistryMetric, number>;
  days: number;
}

export async function fetchChemistryBalance(): Promise<ChemistryBalance> {
  const res = await apiFetch(`${API_BASE}/api/chemistry/balance`);
  if (!res.ok) throw new Error("Failed to load chemistry balance");
  return res.json();
}

export async function fetchChemistryDefaults(): Promise<ChemistryDefaults> {
  const res = await apiFetch(`${API_BASE}/api/chemistry/defaults`);
  if (!res.ok) throw new Error("Failed to load chemistry defaults");
  return res.json();
}

export async function fetchChemistryDosePreview(q: {
  metric: ChemistryMetric;
  current?: number;
  target?: number;
  volume_l?: number;
  strength?: number;
  days?: number;
}): Promise<ChemistryDosePreview> {
  const params = new URLSearchParams({ metric: q.metric });
  if (q.current != null) params.set("current", String(q.current));
  if (q.target != null) params.set("target", String(q.target));
  if (q.volume_l != null) params.set("volume_l", String(q.volume_l));
  if (q.strength != null) params.set("strength", String(q.strength));
  if (q.days != null) params.set("days", String(q.days));
  const res = await apiFetch(`${API_BASE}/api/chemistry/dose-preview?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export interface WaterChangeEntry {
  id: string;
  done_on: string;
  pct: number;
  volume_l: number;
  salt_g: number;
  note?: string;
}

export interface WaterChangeInput {
  done_on?: string;
  pct: number;
  volume_l?: number;
  salt_g?: number;
  note?: string;
}

export interface WaterChangePreview {
  pct: number;
  tank_volume_l: number;
  volume_l: number;
  salt_g: number;
  salt_g_per_l: number;
  target_salinity_ppt: number;
  target_temp_c: number;
}

export async function fetchWaterChanges(days?: number): Promise<WaterChangeEntry[]> {
  const q = days != null ? `?days=${days}` : "";
  const res = await apiFetch(`${API_BASE}/api/water-changes${q}`);
  if (!res.ok) throw new Error("Failed to load water changes");
  return res.json();
}

export async function fetchWaterChangePreview(pct: number): Promise<WaterChangePreview> {
  const res = await apiFetch(`${API_BASE}/api/water-changes/preview?pct=${pct}`);
  if (!res.ok) throw new Error("Failed to preview water change");
  return res.json();
}

export async function logWaterChange(body: WaterChangeInput): Promise<WaterChangeEntry> {
  const res = await apiFetch(`${API_BASE}/api/water-changes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to log water change");
  }
  return res.json();
}

export async function deleteWaterChange(id: string): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/water-changes/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete water change");
}

export async function fetchProbes(): Promise<ProbeSnapshot[]> {
  const res = await apiFetch(`${API_BASE}/api/probes`);
  if (!res.ok) throw new Error("Failed to load probes");
  return res.json();
}

export async function patchProbe(
  id: string,
  patch: Partial<{
    last_calibrated_on: string | null;
    interval_days: number;
    installed_on: string | null;
    expected_life_days: number;
    notes: string;
    label: string;
  }>,
): Promise<ProbeSnapshot> {
  const res = await apiFetch(`${API_BASE}/api/probes/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error("Failed to update probe");
  return res.json();
}

export async function calibrateProbe(
  id: string,
  body: { on?: string; notes?: string } = {},
): Promise<ProbeSnapshot> {
  const res = await apiFetch(`${API_BASE}/api/probes/${encodeURIComponent(id)}/calibrate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error("Failed to mark probe calibrated");
  return res.json();
}

export async function patchDevice(
  id: string,
  patch: Record<string, unknown>,
): Promise<DeviceSnapshot> {
  const res = await apiFetch(`${API_BASE}/api/devices/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error("Failed to update device");
  return res.json();
}

export async function fetchDeviceCatalog(): Promise<DeviceCatalogItem[]> {
  const res = await apiFetch(`${API_BASE}/api/devices/catalog`);
  if (!res.ok) throw new Error("Failed to load catalog");
  return res.json();
}

export async function createDevice(body: {
  kind: string;
  label?: string;
  driver?: string;
  host?: string;
  port?: number;
  notes?: string;
}): Promise<DeviceSnapshot> {
  const res = await apiFetch(`${API_BASE}/api/devices`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to add device");
  }
  return res.json();
}

export async function deleteDevice(id: string): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/devices/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to remove device");
}

export async function deviceCommand(
  id: string,
  action: string,
  params?: Record<string, unknown>,
): Promise<DeviceSnapshot> {
  const res = await apiFetch(`${API_BASE}/api/devices/${encodeURIComponent(id)}/command`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, params }),
  });
  if (!res.ok) throw new Error("Failed to run device command");
  return res.json();
}

export async function ackAlarm(tag: string): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/alarms/${encodeURIComponent(tag)}/ack`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to ACK alarm");
}

export async function ackAllAlarms(): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/alarms/ack_all`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to ACK ALL");
}

export async function setHornSilence(silenced: boolean): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/alarms/horn_silence`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ silenced }),
  });
  if (!res.ok) throw new Error("Failed to set horn silence");
}

export async function simulateLeak(active: boolean): Promise<void> {
  await apiFetch(`${API_BASE}/api/simulate/leak`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ active }),
  });
}

export async function simulateLevel(percent: number): Promise<void> {
  await apiFetch(`${API_BASE}/api/simulate/level`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ percent }),
  });
}

export async function simulateAtoReservoir(percent: number): Promise<void> {
  await apiFetch(`${API_BASE}/api/simulate/ato_reservoir`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ percent }),
  });
}

export async function simulateTempBias(delta_c: number): Promise<void> {
  await apiFetch(`${API_BASE}/api/simulate/temp_bias`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ delta_c }),
  });
}

export type LabScenario = {
  id: string;
  label: string;
  description: string;
  priority: "E" | "A" | "W" | "C";
  tag: string;
  active: boolean;
};

export type LabState = {
  scenarios: LabScenario[];
  leak: boolean;
  level: number | null;
  level_locked: boolean;
  ato_reservoir: number | null;
  ato_locked: boolean;
  temp_bias: number;
  forced_tags: string[];
  emergency: boolean;
};

export async function fetchLab(): Promise<LabState> {
  const res = await apiFetch(`${API_BASE}/api/lab`);
  if (!res.ok) throw new Error("Failed to load lab");
  return res.json();
}

export interface HostStatus {
  hostname: string;
  platform: string;
  arch: string;
  os_release: string;
  is_raspberry_pi: boolean;
  ipv4: string[];
  cpu_count: number;
  load_1?: number | null;
  load_5?: number | null;
  load_15?: number | null;
  cpu_pct?: number | null;
  cpu_temp_c?: number | null;
  mem_total_mb?: number | null;
  mem_used_mb?: number | null;
  mem_pct?: number | null;
  disk_total_gb?: number | null;
  disk_used_gb?: number | null;
  disk_pct?: number | null;
  uptime_sec?: number | null;
  hub_uptime_sec: number;
  app_version: string;
  environment: string;
  sensor_backend: string;
  collected_at: string;
}

export async function fetchHostStatus(): Promise<HostStatus> {
  const res = await apiFetch(`${API_BASE}/api/system`);
  if (!res.ok) throw new Error("Failed to load host status");
  return res.json();
}

export interface HardwareStatus {
  backend: string;
  gpio?: string;
  gpio_error?: string | null;
  ads?: string;
  ads_error?: string | null;
  w1_roms?: string[];
  channel_errors?: Record<string, string>;
  relay_errors?: Record<string, string>;
  map?: Record<string, unknown>;
  path?: string;
  note?: string;
  detail?: Record<string, unknown> | null;
}

export async function fetchHardwareStatus(): Promise<HardwareStatus> {
  const res = await apiFetch(`${API_BASE}/api/hardware`);
  if (!res.ok) throw new Error("Failed to load hardware status");
  return res.json();
}

export type SdMode = "always" | "essential_offline" | "memory";

export interface CloudStatus {
  enabled: boolean;
  base_url: string;
  tank_id: string;
  verify_tls: boolean;
  sd_mode: SdMode;
  sync_journal: boolean;
  sync_alarms: boolean;
  sync_config: boolean;
  sync_sensors: boolean;
  token_configured: boolean;
  token_masked: string;
  reachable: boolean;
  last_sync_at?: string | null;
  last_error: string;
  queue_len: number;
  allow_insecure: boolean;
}

export type CloudPatch = Partial<{
  enabled: boolean;
  base_url: string;
  tank_id: string;
  verify_tls: boolean;
  sd_mode: SdMode;
  sync_journal: boolean;
  sync_alarms: boolean;
  sync_config: boolean;
  sync_sensors: boolean;
  device_token: string;
}>;

export async function fetchCloudStatus(): Promise<CloudStatus> {
  const res = await apiFetch(`${API_BASE}/api/cloud`);
  if (!res.ok) throw new Error("Failed to load cloud status");
  return res.json();
}

export async function patchCloud(patch: CloudPatch): Promise<CloudStatus> {
  const res = await apiFetch(`${API_BASE}/api/cloud`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function testCloud(): Promise<CloudStatus> {
  const res = await apiFetch(`${API_BASE}/api/cloud/test`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export interface HaStatus {
  enabled: boolean;
  host: string;
  port: number;
  username: string;
  topic_prefix: string;
  discovery_prefix: string;
  sync_sensors: boolean;
  sync_actuators: boolean;
  sync_derived: boolean;
  sync_mode: boolean;
  sync_alarms: boolean;
  sync_alarm_events: boolean;
  alarm_priorities: string;
  password_configured: boolean;
  password_masked: string;
  connected: boolean;
  last_publish_at?: string | null;
  last_error: string;
  discovered_alarm_tags: number;
}

export type HaPatch = Partial<{
  enabled: boolean;
  host: string;
  port: number;
  username: string;
  password: string;
  topic_prefix: string;
  discovery_prefix: string;
  sync_sensors: boolean;
  sync_actuators: boolean;
  sync_derived: boolean;
  sync_mode: boolean;
  sync_alarms: boolean;
  sync_alarm_events: boolean;
  alarm_priorities: string;
}>;

export async function fetchHaStatus(): Promise<HaStatus> {
  const res = await apiFetch(`${API_BASE}/api/ha`);
  if (!res.ok) throw new Error("Failed to load Home Assistant status");
  return res.json();
}

export async function patchHa(patch: HaPatch): Promise<HaStatus> {
  const res = await apiFetch(`${API_BASE}/api/ha`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function testHa(): Promise<HaStatus> {
  const res = await apiFetch(`${API_BASE}/api/ha/test`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export type ExportKind = "backup" | "tests" | "alarms" | "journal";

const EXPORT_PATHS: Record<ExportKind, string> = {
  backup: "/api/export/backup.json",
  tests: "/api/export/tests.csv",
  alarms: "/api/export/alarms.csv",
  journal: "/api/export/journal.csv",
};

function filenameFromDisposition(header: string | null, fallback: string): string {
  if (!header) return fallback;
  const m = /filename="([^"]+)"/i.exec(header);
  return m?.[1] || fallback;
}

/** Admin-gated file download (JSON backup or CSV). */
export async function downloadExport(kind: ExportKind): Promise<void> {
  const res = await apiFetch(`${API_BASE}${EXPORT_PATHS[kind]}`);
  if (!res.ok) throw new Error(await res.text());
  const blob = await res.blob();
  const fallback =
    kind === "backup" ? "oceaniqhub-backup.json" : `oceaniqhub-${kind}.csv`;
  const name = filenameFromDisposition(res.headers.get("Content-Disposition"), fallback);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export interface PhotoEntry {
  id: string;
  taken_at: string;
  note: string;
  filename: string;
  content_type: string;
  width?: number | null;
  height?: number | null;
  source: "upload" | "mock";
  bytes_size: number;
}

export function photoFileUrl(id: string): string {
  return `${API_BASE}/api/photos/${encodeURIComponent(id)}/file`;
}

export async function fetchPhotos(limit = 60): Promise<PhotoEntry[]> {
  const res = await apiFetch(`${API_BASE}/api/photos?limit=${limit}`);
  if (!res.ok) throw new Error("Failed to load photos");
  return res.json();
}

export async function uploadPhoto(file: File, note = ""): Promise<PhotoEntry> {
  const body = new FormData();
  body.append("file", file);
  if (note) body.append("note", note);
  const res = await apiFetch(`${API_BASE}/api/photos`, { method: "POST", body });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function mockPhoto(note = ""): Promise<PhotoEntry> {
  const res = await apiFetch(`${API_BASE}/api/photos/mock`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ note }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function patchPhoto(
  id: string,
  patch: { note?: string; taken_at?: string },
): Promise<PhotoEntry> {
  const res = await apiFetch(`${API_BASE}/api/photos/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deletePhoto(id: string): Promise<void> {
  const res = await apiFetch(`${API_BASE}/api/photos/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await res.text());
}

export async function setLabScenario(id: string, active: boolean): Promise<LabState> {
  const res = await apiFetch(`${API_BASE}/api/lab/${encodeURIComponent(id)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ active }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to set lab scenario");
  }
  return res.json();
}

export async function resetLab(): Promise<LabState> {
  const res = await apiFetch(`${API_BASE}/api/lab/reset`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to reset lab");
  return res.json();
}

export function wsUrl(): string {
  if (import.meta.env.VITE_WS_URL) return import.meta.env.VITE_WS_URL;
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  if (import.meta.env.DEV) return `${proto}://127.0.0.1:8000/ws`;
  return `${proto}://${window.location.host}${API_BASE}/ws`;
}
