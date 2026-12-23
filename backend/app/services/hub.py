from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from app.core.config import Settings
from app.core.parameters import TankParameters, load_parameters, save_parameters
from app.core.parameters import _in_window as _in_time_window
from app.sensors.base import SensorBackend
from app.sensors.hardware import HardwareSensorBackend
from app.sensors.mock import MockSensorBackend
from app.sensors.models import (
    ActuatorState,
    DerivedMetric,
    HistoryPoint,
    ModeState,
    OperatingMode,
    SceneSnapshot,
    SensorHistory,
    SensorReading,
    SensorStatus,
    SystemSnapshot,
)
from app.services.alarms import AlarmCondition, AlarmEngine, AlarmPriority
from app.services.journal import EventJournal, JournalSeverity
from app.services.lab import LAB_CATALOG, LabState, LabScenario, forced_condition_for
from app.services.dosing import DoseActive, DoseQueueItem, DosingState, dose_tag, parse_hhmm
from app.services.probes import ProbeRegistry
from app.services.scenes import (
    BUILTIN as SCENE_BUILTIN,
    ScenePrefs,
    ScenesCatalog,
    SceneState,
    catalog as scenes_catalog,
    load_scene_prefs,
    normalize_scene_id,
)
from app.services.test_log import (
    TestEntry,
    TestEntryCreate,
    TestEntryUpdate,
    TestLogRegistry,
    TrendsSnapshot,
)
from app.services.water_change import (
    WaterChangeCreate,
    WaterChangeEntry,
    WaterChangeRegistry,
    compute_change,
)
from app.services.feeding import (
    FeedExtendRequest,
    FeedingRegistry,
    FeedSession,
    FeedStartRequest,
    FoodLandedRequest,
    resolve_minutes,
)
from app.services.maintenance import MaintenanceRegistry, MaintenanceSnapshot, MaintenanceUpdate
from app.services.photo_log import PhotoEntry, PhotoLogRegistry, PhotoMockRequest, PhotoUpdate
from app.integrations.telegram import TelegramNotifier
from app.integrations.cloud import CloudBridge
from app.devices.registry import DeviceRegistry
from app.devices.radion import RadionScene


class HubService:
    def __init__(self, settings: Settings, backend: SensorBackend) -> None:
        self.settings = settings
        self.backend = backend
        self.params = load_parameters()
        self._bind_backend_params()

        self._history: dict[str, deque[HistoryPoint]] = defaultdict(
            lambda: deque(maxlen=settings.history_points)
        )
        self._latest: list[SensorReading] = []
        self._derived: list[DerivedMetric] = []
        self.cloud = CloudBridge(settings)
        self._mqtt = None  # set via bind_mqtt(MqttHaBridge)
        self.alarms = AlarmEngine(on_event=self._on_alarm_event)
        self.journal = EventJournal(
            on_event=lambda e: self.cloud.enqueue_journal(e.model_dump(mode="json"))
        )
        self.telegram = TelegramNotifier(settings, self.journal)
        self.devices = DeviceRegistry()
        self.probes = ProbeRegistry()
        self.test_log = TestLogRegistry()
        self.water_changes = WaterChangeRegistry()
        self.feeding = FeedingRegistry()
        self.maintenance = MaintenanceRegistry()
        self.photos = PhotoLogRegistry()
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._task: Optional[asyncio.Task[None]] = None
        self._mode = ModeState()
        self._feed_until: Optional[datetime] = None
        self._ato_ml_today = 0.0
        self._ato_day = date.today()
        self._heater_on_seconds_today = 0.0
        self._last_tick: Optional[datetime] = None
        self._emergency_latched = False
        self._manual_override: set[str] = set()
        self._ato_limit_logged = False
        self._journal_boot_logged = False
        self._lab_active: set[str] = set()
        self._lights_last_scene: Optional[str] = None
        self._ato_cycle_started: Optional[datetime] = None
        self._ato_cooldown_until: Optional[datetime] = None
        self._ato_salinity_baseline: Optional[float] = None
        self._ato_salinity_locked = False
        self._ato_block_reason = ""
        self._ato_cycle_limit_active = False
        self._dosing = DosingState()
        self._scene_prefs = load_scene_prefs()
        self._active_scene: Optional[str] = None
        self._scene_until: Optional[datetime] = None
        self._scene_wave_prev: Optional[tuple[str, int, bool]] = None  # id, speed, power

        self._actuators: list[ActuatorState] = []
        self._sync_actuators_from_devices()

    def _bind_backend_params(self) -> None:
        bind = getattr(self.backend, "bind_parameters", None)
        if callable(bind):
            bind(self.params)

    def bind_mqtt(self, mqtt: Any) -> None:
        """Attach HA MQTT bridge after construction (avoids import cycles)."""
        self._mqtt = mqtt

    def _on_alarm_event(self, event: Any) -> None:
        self.cloud.enqueue_alarm(event.model_dump(mode="json"))
        mqtt = self._mqtt
        if mqtt is not None:
            enqueue = getattr(mqtt, "enqueue_alarm_event", None)
            if callable(enqueue):
                enqueue(event)

    @property
    def mqtt_enabled(self) -> bool:
        mqtt = self._mqtt
        if mqtt is not None:
            return bool(getattr(mqtt, "is_enabled", False))
        return bool(self.settings.mqtt_enabled)

    def _drive_hardware_relay(self, actuator_id: str, on: bool) -> None:
        apply = getattr(self.backend, "apply_relay", None)
        if not callable(apply):
            return
        try:
            snap = self.devices.get(actuator_id)
        except Exception:
            return
        kind = snap.config.kind.value
        if kind in {"heater", "cooler", "ato"}:
            apply(kind, on)

    def hardware_status(self) -> dict[str, Any]:
        if isinstance(self.backend, HardwareSensorBackend):
            return self.backend.health()
        health = self.backend.health() if hasattr(self.backend, "health") else None
        return {
            "backend": self.settings.sensor_backend,
            "detail": health,
            "note": "Hardware diagnostics available when SENSOR_BACKEND=hardware",
        }

    async def startup(self) -> None:
        await self.backend.startup()
        await self.cloud.startup()
        for a in self._actuators:
            self._drive_hardware_relay(a.id, a.on)
        self.journal.log(
            "system",
            "hub_started",
            f"Hub started ({self.settings.environment}/{self.settings.sensor_backend})",
            params={
                "environment": self.settings.environment,
                "sensor_backend": self.settings.sensor_backend,
            },
        )
        self._journal_boot_logged = True
        self._task = asyncio.create_task(self._loop(), name="sensor-loop")

    async def shutdown(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self.cloud.shutdown()
        await self.backend.shutdown()

    async def _loop(self) -> None:
        while True:
            await self.refresh()
            await asyncio.sleep(self.settings.sample_interval_sec)

    def _sensor_map(self, readings: list[SensorReading]) -> dict[str, SensorReading]:
        return {r.id: r for r in readings}

    def _sync_actuators_from_devices(self) -> None:
        kind_map = {
            "jebao_pump": "pump",
            "jebao_wavemaker": "pump",
            "jebao_doser": "doser",
            "skimmer": "skimmer",
            "heater": "heater",
            "cooler": "cooler",
            "ato": "ato",
            "lights": "light",
        }
        prev = {a.id: a for a in self._actuators}
        rows: list[ActuatorState] = []
        for snap in self.devices.list():
            cfg = snap.config
            old = prev.get(cfg.id)
            rows.append(
                ActuatorState(
                    id=cfg.id,
                    label=cfg.label,
                    kind=kind_map.get(cfg.kind.value, cfg.kind.value),
                    on=old.on if old else snap.runtime.power_on,
                    controllable=True,
                    auto=old.auto if old else True,
                    note=old.note if old else (cfg.driver.value if cfg.driver else ""),
                )
            )
        self._actuators = rows

    def _role_id(self, role: str) -> Optional[str]:
        snap = self.devices.find_by_role(role)
        return snap.config.id if snap else None

    def _get_actuator(self, actuator_id: str) -> ActuatorState:
        for a in self._actuators:
            if a.id == actuator_id:
                return a
        raise KeyError(actuator_id)

    def _get_actuator_role(self, role: str) -> Optional[ActuatorState]:
        aid = self._role_id(role)
        if not aid:
            return None
        try:
            return self._get_actuator(aid)
        except KeyError:
            return None

    def _set_auto(self, actuator_id: str, on: bool, note: str | None = None) -> None:
        if actuator_id not in {a.id for a in self._actuators}:
            return
        if actuator_id in self._manual_override and self._mode.mode == OperatingMode.NORMAL:
            return
        a = self._get_actuator(actuator_id)
        a.on = on
        a.auto = True
        if note is not None:
            a.note = note
        self.devices.apply_hub_power(actuator_id, on)
        self._drive_hardware_relay(actuator_id, on)

    def _set_auto_role(self, role: str, on: bool, note: str | None = None) -> None:
        aid = self._role_id(role)
        if aid:
            self._set_auto(aid, on, note)

    def _apply_lights_scene(
        self,
        local_now: datetime,
        *,
        force: Optional[str] = None,
    ) -> None:
        """Drive Radion/schedule lights: schedule | feed | moon | emergency | off."""
        lights_dev = self.devices.find_by_role("lights")
        if not lights_dev or not lights_dev.config.lights:
            return
        cfg = lights_dev.config.lights
        lights_on = cfg.schedule_on or self.params.lights_on
        lights_off = cfg.schedule_off or self.params.lights_off
        in_photo = _in_time_window(local_now.time(), lights_on, lights_off)

        aid = lights_dev.config.id
        # Operator hold (device page force) — emergency/feed clear it
        if force in ("emergency", "feed"):
            self.devices.clear_lights_hold(aid)
        elif force is None:
            held = self.devices.lights_hold(aid)
            if held is not None:
                pct, scene = held
                power = pct > 0
                self._set_auto(aid, power, f"lights_hold:{scene}")
                self.devices.apply_lights_output(aid, pct, scene, persist_power=False, hold=True)
                if scene != self._lights_last_scene:
                    self._lights_last_scene = scene
                    self.journal.log(
                        "equipment",
                        "lights_scene",
                        f"Lights scene → {scene} ({pct}%) hold",
                        params={"scene": scene, "pct": pct, "device": aid, "hold": True},
                    )
                return

        scene: RadionScene = "off"
        pct = 0
        note = "lights_off"

        if force == "emergency":
            if cfg.emergency_off:
                pct = cfg.emergency_dim_pct
                scene = "emergency"
                note = "emergency_lights"
            elif in_photo:
                pct = cfg.intensity_pct
                scene = "schedule"
                note = f"lights_schedule:{lights_on}–{lights_off}"
        elif force == "feed":
            if cfg.apply_feed_dim:
                pct = cfg.feed_dim_pct
                scene = "feed"
                note = "feed_dim"
            elif in_photo:
                pct = cfg.intensity_pct
                scene = "schedule"
                note = f"lights_schedule:{lights_on}–{lights_off}"
            elif cfg.moon_mode:
                pct = cfg.moon_pct
                scene = "moon"
                note = "moon"
        else:
            # Normal / maintenance: photoperiod + optional moon
            if in_photo:
                pct = cfg.intensity_pct
                scene = "schedule"
                note = f"lights_schedule:{lights_on}–{lights_off}"
            elif cfg.moon_mode:
                pct = cfg.moon_pct
                scene = "moon"
                note = "moon"
            else:
                pct = 0
                scene = "off"
                note = "lights_off"

        # Sync actuator panel
        power = pct > 0
        self._set_auto(aid, power, note)
        self.devices.apply_lights_output(aid, pct, scene, persist_power=False)

        if scene != self._lights_last_scene:
            self._lights_last_scene = scene
            self.journal.log(
                "equipment",
                "lights_scene",
                f"Lights scene → {scene} ({pct}%)",
                params={"scene": scene, "pct": pct, "device": aid},
            )

    async def refresh(self) -> SystemSnapshot:
        now = datetime.now(timezone.utc)
        self._roll_daily_counters(now)

        if isinstance(self.backend, MockSensorBackend):
            self.backend.bind_parameters(self.params)
            rp = self._get_actuator_role("return_pump")
            self.backend.set_return_on(rp.on if rp else True)
            ato = self._get_actuator_role("ato")
            self.backend.set_ato_running(bool(ato and ato.on))
        elif isinstance(self.backend, HardwareSensorBackend):
            self.backend.bind_parameters(self.params)

        readings = await self.backend.read_all()
        self._latest = readings
        for r in readings:
            self._history[r.id].append(HistoryPoint(timestamp=r.timestamp, value=r.value))

        self._sync_actuators_from_devices()
        self._update_mode_timers(now)
        self._apply_control_logic(readings, now)
        self._run_dosing_scheduler(now.astimezone(), now)
        self._derived = self._compute_derived(readings, now)
        self.alarms.sync(self._collect_alarm_conditions(readings))
        self._last_tick = now

        snap = self.snapshot()
        await self.telegram.process_alarms(snap.alarm_panel)
        await self.telegram.maybe_daily_digest(
            snap.alarm_panel,
            mode=snap.mode.mode.value,
            tank=snap.tank_name,
        )
        await self._broadcast({"type": "snapshot", "data": snap.model_dump(mode="json")})
        return snap

    def _roll_daily_counters(self, now: datetime) -> None:
        day = now.astimezone().date()
        if day != self._ato_day:
            self._ato_day = day
            self._ato_ml_today = 0.0
            self._heater_on_seconds_today = 0.0
            self._ato_limit_logged = False
        self._dosing.roll_day(day)

    def _update_mode_timers(self, now: datetime) -> None:
        if self._mode.mode == OperatingMode.FEED and self._feed_until:
            remaining = int((self._feed_until - now).total_seconds())
            if remaining <= 0:
                self._end_feed_session(reason="timer", journal_mode_change=True)
                if self._active_scene == "feed":
                    self._set_active_scene(None)
            else:
                self._mode.feed_remaining_sec = remaining
                # keep preset/note on mode object across ticks
                active = self.feeding.active()
                if active:
                    self._mode.feed_preset = active.preset
                    self._mode.feed_note = active.note or None
        if self._scene_until and now >= self._scene_until:
            self.clear_scene(reason="timer")

    def _end_feed_session(self, *, reason: str, journal_mode_change: bool) -> None:
        prev = self._mode.mode
        session = self.feeding.end_active()
        self._feed_until = None
        wid = self._role_id("wavemaker")
        rid = self._role_id("return_pump")
        if wid:
            self._manual_override.discard(wid)
        if rid:
            self._manual_override.discard(rid)
        self._mode = ModeState(mode=OperatingMode.NORMAL, reason=f"Feed ended ({reason})")
        if self._active_scene == "feed":
            self._set_active_scene(None)
        if journal_mode_change and prev == OperatingMode.FEED:
            self.journal.log(
                "mode",
                "mode_changed",
                f"Feed mode finished — resumed normal ({reason})",
                params={"mode": "normal", "from": "feed", "reason": reason},
            )
        if session:
            self.journal.log(
                "mode",
                "feed_ended",
                f"Feed ended ({reason})",
                params={
                    "id": session.id,
                    "preset": session.preset,
                    "minutes": session.minutes,
                    "reason": reason,
                },
            )

    def start_feed(self, body: FeedStartRequest) -> ModeState:
        preset, minutes = resolve_minutes(
            body.preset,
            body.minutes,
            self.params.feed_duration_min,
        )
        if minutes <= 0:
            raise ValueError("minutes must be > 0")
        now = datetime.now(timezone.utc)
        # If already feeding, end previous cleanly without duplicate mode_changed spam
        if self._mode.mode == OperatingMode.FEED:
            self.feeding.end_active()
        session = self.feeding.start(preset=preset, minutes=minutes, note=body.note or "")
        self._feed_until = now + timedelta(minutes=minutes)
        prev = self._mode.mode
        if self._active_scene in {"night", "exhibit", "party"}:
            self._release_scene_device_holds()
        self._set_active_scene("feed")
        self._mode = ModeState(
            mode=OperatingMode.FEED,
            feed_remaining_sec=int(minutes * 60),
            reason=body.note or f"Feed ({preset})",
            feed_preset=preset,
            feed_note=body.note or None,
        )
        self._manual_override.discard(self._role_id("wavemaker") or "wavemaker")
        if prev != OperatingMode.FEED:
            self.journal.log(
                "mode",
                "mode_changed",
                f"Mode {prev.value} → feed",
                params={"from": prev.value, "mode": "feed", "reason": self._mode.reason},
            )
        self.journal.log(
            "mode",
            "feed_started",
            f"Feed started ({preset}, {minutes:g} min)",
            params={
                "id": session.id,
                "preset": preset,
                "minutes": minutes,
                "note": body.note or "",
            },
        )
        return self._mode

    def extend_feed(self, body: FeedExtendRequest) -> ModeState:
        if self._mode.mode != OperatingMode.FEED or not self._feed_until:
            raise ValueError("Not in feed mode")
        self._feed_until = self._feed_until + timedelta(minutes=body.minutes)
        self.feeding.extend_active(body.minutes)
        remaining = max(0, int((self._feed_until - datetime.now(timezone.utc)).total_seconds()))
        self._mode.feed_remaining_sec = remaining
        self.journal.log(
            "mode",
            "feed_extended",
            f"Feed extended +{body.minutes:g} min",
            params={"minutes": body.minutes, "remaining_sec": remaining},
        )
        return self._mode

    def end_feed(self) -> ModeState:
        if self._mode.mode != OperatingMode.FEED:
            raise ValueError("Not in feed mode")
        self._end_feed_session(reason="manual", journal_mode_change=True)
        return self._mode

    def food_landed(self, body: FoodLandedRequest) -> FeedSession:
        if self._mode.mode != OperatingMode.FEED:
            raise ValueError("Not in feed mode")
        session = self.feeding.food_landed(body.note or "")
        if session is None:
            raise ValueError("No active feed session")
        self.journal.log(
            "mode",
            "food_landed",
            body.note or "Food landed",
            params={"id": session.id, "note": body.note or "", "active": True},
        )
        if body.note:
            self._mode.feed_note = body.note
        return session

    def list_feed_log(self, limit: int = 10) -> list[FeedSession]:
        return self.feeding.list(limit=limit)

    def _apply_control_logic(self, readings: list[SensorReading], now: datetime) -> None:
        smap = self._sensor_map(readings)
        leak = smap.get("leak") and smap["leak"].value >= 1
        temp = smap["water_temp"].value if "water_temp" in smap else self.params.target_temp_c
        float_low = smap.get("float_low") and smap["float_low"].value >= 1
        float_high = smap.get("float_high") and smap["float_high"].value >= 1
        reservoir = smap["ato_reservoir"].value if "ato_reservoir" in smap else 100.0
        local_now = now.astimezone()
        prev_mode = self._mode.mode

        # --- Emergency: leak ---
        if leak:
            self._emergency_latched = True
            self._mode = ModeState(mode=OperatingMode.EMERGENCY, reason="leak")
            if prev_mode != OperatingMode.EMERGENCY:
                self.journal.log(
                    "safety",
                    "leak_latch",
                    "Leak detected — emergency latch",
                    severity=JournalSeverity.CRIT,
                    params={"mode": "emergency"},
                )
            for role in ("return_pump", "wavemaker", "ato", "doser", "heater"):
                self._set_auto_role(role, False, "emergency_stop")
            self._apply_lights_scene(local_now, force="emergency")
            return

        if self._emergency_latched and self._mode.mode == OperatingMode.EMERGENCY:
            # Stay latched until operator clears via mode=normal
            self._apply_lights_scene(local_now, force="emergency")
            return

        # --- Feed mode ---
        if self._mode.mode == OperatingMode.FEED:
            self._set_auto_role("wavemaker", False, "feed_mode")
            self._set_auto_role("ato", False, "paused_feed")
            # Keep thermal protection during feed
            on_below = self.params.target_temp_c - self.params.temp_hysteresis_c
            off_above = self.params.target_temp_c + self.params.temp_hysteresis_c
            if temp <= on_below:
                self._set_auto_role("heater", True, "feed_heating")
            elif temp >= off_above:
                self._set_auto_role("heater", False, "feed_target_reached")
            self._set_auto_role(
                "cooler",
                temp >= self.params.cooler_on_above_c,
                "feed_cooling",
            )
            self._apply_lights_scene(local_now, force="feed")
            return

        # --- Maintenance ---
        if self._mode.mode == OperatingMode.MAINTENANCE:
            if self.params.maintenance_pumps_off:
                self._set_auto_role("return_pump", False, "maintenance")
                self._set_auto_role("wavemaker", False, "maintenance")
            self._set_auto_role("ato", False, "maintenance")
            self._set_auto_role("doser", False, "maintenance")
            self._set_auto_role("heater", False, "maintenance")
            # Hold schedule intensity — no special maintenance scene
            self._apply_lights_scene(local_now, force=None)
            return

        # --- Normal automatic control ---
        self._mode = ModeState(mode=OperatingMode.NORMAL, reason="")

        # Heater hysteresis
        on_below = self.params.target_temp_c - self.params.temp_hysteresis_c
        off_above = self.params.target_temp_c + self.params.temp_hysteresis_c
        heater = self._get_actuator_role("heater")
        if temp <= on_below:
            self._set_auto_role("heater", True, f"heat_to:{self.params.target_temp_c}")
        elif temp >= off_above:
            self._set_auto_role("heater", False, f"target_reached:{self.params.target_temp_c}")
        if heater and heater.on and self._last_tick:
            self._heater_on_seconds_today += (now - self._last_tick).total_seconds()

        # Cooler / fans
        self._set_auto_role(
            "cooler",
            temp >= self.params.cooler_on_above_c,
            f"cool_above:{self.params.cooler_on_above_c}",
        )

        self._apply_lights_scene(local_now, force=None)

        # Skimmer night off
        skimmer_should = self.params.skimmer_should_be_on(local_now)
        sk_dev = self.devices.find_by_role("skimmer")
        sk_cfg = sk_dev.config.skimmer if sk_dev else None
        if sk_cfg:
            if not sk_cfg.power_on:
                skimmer_should = False
            elif sk_cfg.night_off:
                skimmer_should = not _in_time_window(
                    local_now.time(), sk_cfg.night_start, sk_cfg.night_end
                )
            else:
                skimmer_should = True
        self._set_auto_role(
            "skimmer",
            skimmer_should,
            "night_off_schedule",
        )
        self._update_skimmer_cup_detail(sk_dev)

        # ATO supervision (prefer device page limits)
        ato_enabled = self.params.ato_enabled
        ato_daily = self.params.ato_daily_ml_limit
        ato_ml_min = self.params.ato_ml_per_minute
        ato_res_alarm = self.params.ato_reservoir_alarm_pct
        max_run_sec = self.params.ato_max_run_sec
        cooldown_sec = 120
        capacity_l = 10.0
        sal_lock_enabled = True
        sal_rise = 0.3
        ato_dev = self.devices.find_by_role("ato")
        ato_cfg = ato_dev.config.ato if ato_dev else None
        if ato_cfg:
            ato_enabled = ato_cfg.enabled and self.params.ato_enabled
            ato_daily = ato_cfg.daily_ml_limit
            ato_ml_min = ato_cfg.ml_per_minute
            ato_res_alarm = ato_cfg.reservoir_alarm_pct
            max_run_sec = ato_cfg.max_run_sec
            cooldown_sec = ato_cfg.cooldown_sec
            capacity_l = ato_cfg.reservoir_capacity_l
            sal_lock_enabled = ato_cfg.salinity_lockout
            sal_rise = ato_cfg.salinity_rise_ppt

        salinity = smap["salinity"].value if "salinity" in smap else None

        # Auto-clear salinity lock when salinity settles near baseline
        if (
            self._ato_salinity_locked
            and sal_lock_enabled
            and salinity is not None
            and self._ato_salinity_baseline is not None
            and salinity <= self._ato_salinity_baseline + sal_rise * 0.25
        ):
            self._ato_salinity_locked = False
            self.journal.log(
                "safety",
                "ato_salinity_unlock",
                "Top-off salinity lock cleared (salinity recovered)",
                params={
                    "salinity": round(salinity, 3),
                    "baseline": round(self._ato_salinity_baseline, 3),
                },
            )

        if self._ato_cooldown_until and now >= self._ato_cooldown_until:
            self._ato_cooldown_until = None
            self._ato_cycle_limit_active = False

        in_cooldown = bool(self._ato_cooldown_until and now < self._ato_cooldown_until)
        block_reason = ""

        base_ok = (
            ato_enabled
            and bool(ato_dev)
            and not float_high
            and reservoir > ato_res_alarm
            and self._ato_ml_today < ato_daily
        )
        if not ato_enabled:
            block_reason = "disabled"
        elif float_high:
            block_reason = "float_high"
        elif reservoir <= ato_res_alarm:
            block_reason = "reservoir"
        elif self._ato_ml_today >= ato_daily:
            block_reason = "daily_limit"
        elif self._ato_salinity_locked:
            block_reason = "salinity_lock"
            base_ok = False
        elif in_cooldown:
            block_reason = "cooldown"
            base_ok = False

        want_on = bool(float_low and base_ok)
        cycle_sec = 0.0

        if want_on:
            if self._ato_cycle_started is None:
                self._ato_cycle_started = now
                if sal_lock_enabled and salinity is not None:
                    self._ato_salinity_baseline = salinity

            cycle_sec = (now - self._ato_cycle_started).total_seconds()

            # Salinity-rise lockout during an active cycle
            if (
                sal_lock_enabled
                and salinity is not None
                and self._ato_salinity_baseline is not None
                and (salinity - self._ato_salinity_baseline) >= sal_rise
            ):
                self._ato_salinity_locked = True
                want_on = False
                block_reason = "salinity_lock"
                self._ato_cycle_started = None
                self._ato_cooldown_until = now + timedelta(seconds=cooldown_sec)
                self.journal.log(
                    "safety",
                    "ato_salinity_lockout",
                    f"Top-off salinity lock — rise ≥ {sal_rise} ppt",
                    severity=JournalSeverity.WARN,
                    params={
                        "salinity": round(salinity, 3),
                        "baseline": round(self._ato_salinity_baseline, 3),
                        "rise": sal_rise,
                    },
                )
            elif cycle_sec >= max_run_sec:
                want_on = False
                block_reason = "max_run"
                self._ato_cycle_started = None
                self._ato_cooldown_until = now + timedelta(seconds=cooldown_sec)
                self._ato_cycle_limit_active = True
                self.journal.log(
                    "safety",
                    "ato_max_run",
                    f"Top-off max run {max_run_sec}s — cooldown {cooldown_sec}s",
                    severity=JournalSeverity.WARN,
                    params={"max_run_sec": max_run_sec, "cooldown_sec": cooldown_sec},
                )

        if want_on:
            self._ato_block_reason = ""
            self._set_auto_role("ato", True, "refilling_sump")
            if self._last_tick:
                dt_min = (now - self._last_tick).total_seconds() / 60.0
                self._ato_ml_today += ato_ml_min * dt_min
        else:
            # End of a running cycle (float cleared / blocked) → cooldown
            if self._ato_cycle_started is not None and block_reason not in ("max_run", "salinity_lock"):
                self._ato_cooldown_until = now + timedelta(seconds=cooldown_sec)
                self._ato_cycle_started = None
            elif self._ato_cycle_started is not None and block_reason in ("max_run", "salinity_lock"):
                self._ato_cycle_started = None

            if not block_reason:
                if float_high or not ato_enabled:
                    block_reason = "level_ok_disabled" if not ato_enabled else "float_high"
                else:
                    block_reason = "standby"
            self._ato_block_reason = block_reason
            note = {
                "cooldown": "ato_cooldown",
                "max_run": "ato_max_run",
                "salinity_lock": "ato_salinity_lock",
                "daily_limit": "ato_daily_limit",
                "reservoir": "ato_reservoir_low",
                "float_high": "float_high",
                "disabled": "level_ok_disabled",
                "standby": "standby",
                "level_ok_disabled": "level_ok_disabled",
            }.get(block_reason, block_reason or "standby")
            self._set_auto_role("ato", False, note)

        if self._ato_ml_today >= ato_daily and not self._ato_limit_logged and ato_dev:
            self._ato_limit_logged = True
            self.journal.log(
                "safety",
                "ato_daily_limit",
                f"Top-off daily limit reached ({int(self._ato_ml_today)} ml)",
                severity=JournalSeverity.WARN,
                params={
                    "ml": round(self._ato_ml_today, 0),
                    "limit": ato_daily,
                },
            )

        # Publish ATO runtime detail for UI
        if ato_dev:
            cooldown_remaining = 0
            if self._ato_cooldown_until and now < self._ato_cooldown_until:
                cooldown_remaining = int((self._ato_cooldown_until - now).total_seconds())
            if self._ato_cycle_started:
                cycle_sec = (now - self._ato_cycle_started).total_seconds()
            reservoir_l = round(capacity_l * (reservoir / 100.0), 2)
            hours_on = max((now.timestamp() % 86400) / 3600.0, 0.1)
            evap_l_day = (self._ato_ml_today / 1000.0) * (24.0 / hours_on)
            days_remaining = None
            if evap_l_day >= 0.05:
                days_remaining = round(reservoir_l / evap_l_day, 1)
            self.devices.update_runtime_detail(
                ato_dev.config.id,
                {
                    "cycle_sec": int(cycle_sec) if want_on or self._ato_cycle_started else 0,
                    "cooldown_remaining_sec": cooldown_remaining,
                    "salinity_locked": self._ato_salinity_locked,
                    "block_reason": self._ato_block_reason,
                    "reservoir_l": reservoir_l,
                    "days_remaining": days_remaining,
                    "max_run_sec": max_run_sec,
                    "capacity_l": capacity_l,
                },
            )

        # Ensure return/wavemaker on in normal unless manually overridden
        rid = self._role_id("return_pump")
        wid = self._role_id("wavemaker")
        if rid and rid not in self._manual_override:
            self._set_auto(rid, True, "normal_circulation")
        if wid and wid not in self._manual_override:
            self._set_auto(wid, True, "normal_flow")

    def _dosing_paused(self) -> bool:
        doser = self.devices.find_by_role("doser")
        if not doser or not doser.config.doser:
            return True
        cfg = doser.config.doser
        if not cfg.power_on or not doser.config.enabled:
            return True
        mode = self._mode.mode
        if mode == OperatingMode.FEED and cfg.pause_on_feed:
            return True
        if mode == OperatingMode.MAINTENANCE and cfg.pause_on_maintenance:
            return True
        if mode == OperatingMode.EMERGENCY and cfg.pause_on_emergency:
            return True
        return False

    def _dose_ml_for_slot(self, channel) -> float:
        slots = max(len(channel.dose_times) or 1, 1)
        return max(0.0, (channel.ml_per_day / slots) * channel.calibration_factor)

    def _dose_duration_sec(self, ml: float, ml_per_minute: float) -> float:
        rate = max(ml_per_minute, 0.01)
        return max(1.0, (ml / rate) * 60.0)

    def _enqueue_dose(
        self,
        *,
        channel_id: str,
        ml: float,
        duration_sec: float,
        now: datetime,
        delay_sec: float,
        fire_key: str = "",
        manual: bool = False,
    ) -> None:
        start = now
        if self._dosing.active:
            start = max(
                start,
                self._dosing.active.ends_at + timedelta(seconds=delay_sec),
            )
        if self._dosing.queue:
            last = self._dosing.queue[-1]
            last_end = last.due_at + timedelta(seconds=last.duration_sec)
            start = max(start, last_end + timedelta(seconds=delay_sec))
        self._dosing.queue.append(
            DoseQueueItem(
                channel_id=channel_id,
                ml=ml,
                due_at=start,
                duration_sec=duration_sec,
                fire_key=fire_key,
                manual=manual,
            )
        )

    def _run_dosing_scheduler(self, local_now: datetime, now: datetime) -> None:
        doser = self.devices.find_by_role("doser")
        if not doser or not doser.config.doser:
            return
        cfg = doser.config.doser
        device_id = doser.config.id
        delay_sec = float(cfg.inter_channel_delay_sec)
        paused = self._dosing_paused()

        # Complete active dose
        if self._dosing.active and now >= self._dosing.active.ends_at:
            active = self._dosing.active
            self.devices.adjust_doser_remaining(device_id, active.channel_id, -active.ml)
            if active.fire_key:
                self._dosing.fired.add(active.fire_key)
            self.journal.log(
                "equipment",
                "dose_dispensed",
                f"Dosed {active.channel_id}: {active.ml:.1f} ml",
                params={
                    "channel": active.channel_id,
                    "ml": round(active.ml, 2),
                    "manual": active.manual,
                },
            )
            self._dosing.active = None

        # Scan schedule for crossed dose times (not while paused)
        if not paused and self._mode.mode == OperatingMode.NORMAL:
            prev_local = self._last_tick.astimezone() if self._last_tick else None
            day_s = local_now.date().isoformat()
            for ch in cfg.channels:
                if not ch.enabled or not ch.dose_times:
                    continue
                ml = self._dose_ml_for_slot(ch)
                if ml <= 0:
                    continue
                duration = self._dose_duration_sec(ml, ch.ml_per_minute)
                for t_s in ch.dose_times:
                    t = parse_hhmm(t_s)
                    if t is None:
                        continue
                    fire_key = f"{day_s}|{ch.id}|{t_s.strip()}"
                    if fire_key in self._dosing.fired:
                        continue
                    if any(q.fire_key == fire_key for q in self._dosing.queue):
                        continue
                    if self._dosing.active and self._dosing.active.fire_key == fire_key:
                        continue
                    crossed = False
                    if prev_local is not None and prev_local.date() == local_now.date():
                        crossed = prev_local.time() < t <= local_now.time()
                    elif prev_local is not None and prev_local.date() != local_now.date():
                        # Midnight wrap: fire morning slots after midnight
                        crossed = local_now.time() >= t
                    else:
                        # First tick / no previous: mark past slots as fired without catch-up dump
                        if local_now.time() >= t:
                            self._dosing.fired.add(fire_key)
                        continue
                    if crossed:
                        self._enqueue_dose(
                            channel_id=ch.id,
                            ml=ml,
                            duration_sec=duration,
                            now=now,
                            delay_sec=delay_sec,
                            fire_key=fire_key,
                        )

        # Start next queued dose
        if not paused and self._dosing.active is None and self._dosing.queue:
            nxt = self._dosing.queue[0]
            if nxt.due_at <= now:
                self._dosing.queue.pop(0)
                ch = next((c for c in cfg.channels if c.id == nxt.channel_id), None)
                if ch is None:
                    pass
                elif ch.remaining_ml + 1e-6 < nxt.ml:
                    self._dosing.empty_skip.add(ch.id)
                    if nxt.fire_key:
                        self._dosing.fired.add(nxt.fire_key)
                    self.journal.log(
                        "equipment",
                        "dose_skipped_empty",
                        f"Dose skipped — {ch.id} bottle empty",
                        severity=JournalSeverity.WARN,
                        params={"channel": ch.id, "need_ml": round(nxt.ml, 2), "remaining": ch.remaining_ml},
                    )
                else:
                    self._dosing.active = DoseActive(
                        channel_id=nxt.channel_id,
                        ml=nxt.ml,
                        ends_at=now + timedelta(seconds=nxt.duration_sec),
                        device_id=device_id,
                        fire_key=nxt.fire_key,
                        manual=nxt.manual,
                    )
                    self._dosing.empty_skip.discard(nxt.channel_id)

        # Actuator note / power
        if self._dosing.active:
            self._set_auto(device_id, True, f"dosing:{self._dosing.active.channel_id}")
        elif paused:
            self._set_auto(device_id, False, "dose_paused")
        elif device_id not in self._manual_override:
            self._set_auto(device_id, True, "dose_armed")

        # Runtime detail
        channels_detail = []
        for ch in cfg.channels:
            days_left = None
            if ch.ml_per_day > 0:
                days_left = round(ch.remaining_ml / ch.ml_per_day, 1)
            channels_detail.append(
                {
                    "id": ch.id,
                    "name": ch.name,
                    "remaining_ml": round(ch.remaining_ml, 1),
                    "bottle_ml": ch.bottle_ml,
                    "low_level_ml": ch.low_level_ml,
                    "ml_per_day": ch.ml_per_day,
                    "days_left": days_left,
                    "low": ch.remaining_ml <= ch.low_level_ml,
                }
            )
        next_dose = None
        if self._dosing.active:
            next_dose = {
                "channel_id": self._dosing.active.channel_id,
                "at": self._dosing.active.ends_at.isoformat(),
                "status": "active",
            }
        elif self._dosing.queue:
            q0 = self._dosing.queue[0]
            next_dose = {
                "channel_id": q0.channel_id,
                "at": q0.due_at.isoformat(),
                "status": "queued",
                "ml": round(q0.ml, 2),
            }
        self.devices.update_runtime_detail(
            device_id,
            {
                "paused": paused,
                "active": (
                    {
                        "channel_id": self._dosing.active.channel_id,
                        "ml": round(self._dosing.active.ml, 2),
                        "ends_at": self._dosing.active.ends_at.isoformat(),
                    }
                    if self._dosing.active
                    else None
                ),
                "queue": [
                    {
                        "channel_id": q.channel_id,
                        "ml": round(q.ml, 2),
                        "due_at": q.due_at.isoformat(),
                    }
                    for q in self._dosing.queue
                ],
                "next_dose": next_dose,
                "channels": channels_detail,
            },
        )

    def enqueue_dose_now(self, device_id: str, channel_id: str) -> None:
        snap = self.devices.get(device_id)
        if not snap.config.doser:
            raise ValueError("Not a doser")
        cfg = snap.config.doser
        ch = next((c for c in cfg.channels if c.id == channel_id), None)
        if not ch:
            raise ValueError(f"Unknown channel: {channel_id}")
        ml = self._dose_ml_for_slot(ch)
        if ml <= 0:
            ml = max(1.0, ch.ml_per_day) * ch.calibration_factor if ch.ml_per_day else 1.0
        duration = self._dose_duration_sec(ml, ch.ml_per_minute)
        self._enqueue_dose(
            channel_id=ch.id,
            ml=ml,
            duration_sec=duration,
            now=datetime.now(timezone.utc),
            delay_sec=float(cfg.inter_channel_delay_sec),
            manual=True,
        )

    def refill_doser_bottle(
        self,
        device_id: str,
        channel_id: str,
        remaining_ml: Optional[float] = None,
    ) -> None:
        snap = self.devices.get(device_id)
        if not snap.config.doser:
            raise ValueError("Not a doser")
        ch = next((c for c in snap.config.doser.channels if c.id == channel_id), None)
        if not ch:
            raise ValueError(f"Unknown channel: {channel_id}")
        fill = ch.bottle_ml if remaining_ml is None else float(remaining_ml)
        self.devices.set_doser_remaining(device_id, channel_id, fill)
        self._dosing.empty_skip.discard(channel_id)
        self.journal.log(
            "equipment",
            "dose_bottle_refilled",
            f"Doser {channel_id} refilled to {fill:.0f} ml",
            params={"channel": channel_id, "ml": fill},
        )

    def _compute_derived(self, readings: list[SensorReading], now: datetime) -> list[DerivedMetric]:
        smap = self._sensor_map(readings)
        metrics: list[DerivedMetric] = []

        # Temperature trend from history (~last 10 minutes if available)
        temp_hist = list(self._history.get("water_temp", []))
        trend = 0.0
        if len(temp_hist) >= 6:
            dt_h = max(
                (temp_hist[-1].timestamp - temp_hist[0].timestamp).total_seconds() / 3600.0,
                1e-6,
            )
            trend = (temp_hist[-1].value - temp_hist[0].value) / dt_h
        metrics.append(
            DerivedMetric(
                id="temp_trend",
                label="Temp trend",
                value=round(trend, 2),
                unit="°C/h",
            )
        )

        ph_hist = [p.value for p in self._history.get("ph", [])]
        if ph_hist:
            metrics.append(
                DerivedMetric(
                    id="ph_swing",
                    label="pH swing",
                    value=round(max(ph_hist) - min(ph_hist), 3),
                    unit="pH",
                )
            )

        if "salinity" in smap:
            delta = smap["salinity"].value - self.params.target_salinity_ppt
            metrics.append(
                DerivedMetric(
                    id="salinity_delta",
                    label="Salinity vs target",
                    value=round(delta, 2),
                    unit="ppt",
                    params={"target": self.params.target_salinity_ppt},
                )
            )

        metrics.append(
            DerivedMetric(
                id="ato_ml_today",
                label="Top-off volume today",
                value=round(self._ato_ml_today, 0),
                unit="ml",
                params={"limit": self.params.ato_daily_ml_limit},
            )
        )

        # Evaporation estimate from ATO (rough)
        hours_on = max((now.timestamp() % 86400) / 3600.0, 0.1)
        evap_l_day = (self._ato_ml_today / 1000.0) * (24.0 / hours_on)
        metrics.append(
            DerivedMetric(
                id="evaporation",
                label="Evaporation estimate",
                value=round(evap_l_day, 2),
                unit="L/day",
            )
        )

        ato_dev = self.devices.find_by_role("ato")
        capacity_l = (
            ato_dev.config.ato.reservoir_capacity_l
            if ato_dev and ato_dev.config.ato
            else 10.0
        )
        reservoir_pct = smap["ato_reservoir"].value if "ato_reservoir" in smap else 0.0
        reservoir_l = round(capacity_l * (reservoir_pct / 100.0), 2)
        metrics.append(
            DerivedMetric(
                id="ato_reservoir_l",
                label="Top-off jug",
                value=reservoir_l,
                unit="L",
                params={"capacity": capacity_l, "pct": round(reservoir_pct, 1)},
            )
        )
        if evap_l_day >= 0.05:
            metrics.append(
                DerivedMetric(
                    id="ato_days_remaining",
                    label="Top-off days remaining",
                    value=round(reservoir_l / evap_l_day, 1),
                    unit="days",
                    params={"evap": round(evap_l_day, 2)},
                )
            )

        metrics.append(
            DerivedMetric(
                id="heater_duty",
                label="Heater runtime today",
                value=round(self._heater_on_seconds_today / 60.0, 1),
                unit="min",
            )
        )

        if self.params.last_water_change_on:
            days = (date.today() - self.params.last_water_change_on).days
            interval = self.params.water_change_interval_days
            due_in = interval - days
            metrics.append(
                DerivedMetric(
                    id="days_since_wc",
                    label="Days since water change",
                    value=days,
                    unit="days",
                    hint="due" if days >= interval else "ok",
                    params={
                        "interval": interval,
                        "due_in": due_in,
                    },
                )
            )

        if self.params.alk_dkh is not None:
            metrics.append(
                DerivedMetric(id="alk", label="Alkalinity", value=self.params.alk_dkh, unit="dKH")
            )
        if self.params.ca_ppm is not None:
            metrics.append(
                DerivedMetric(id="ca", label="Calcium", value=self.params.ca_ppm, unit="ppm")
            )
        if self.params.mg_ppm is not None:
            metrics.append(
                DerivedMetric(id="mg", label="Magnesium", value=self.params.mg_ppm, unit="ppm")
            )
        if self.params.no3_ppm is not None:
            metrics.append(
                DerivedMetric(id="no3", label="Nitrate", value=self.params.no3_ppm, unit="ppm")
            )
        if self.params.po4_ppm is not None:
            metrics.append(
                DerivedMetric(id="po4", label="Phosphate", value=self.params.po4_ppm, unit="ppm")
            )
        for d in self.test_log.drift_hints():
            if d.hint == "stable":
                continue
            arrow = "↑" if d.hint == "up" else "↓"
            metrics.append(
                DerivedMetric(
                    id=f"drift_{d.metric}",
                    label=f"{d.label} drift",
                    value=f"{arrow} {abs(d.delta):g}",
                    unit=f"{d.unit}/wk",
                    hint=d.hint,
                    params={"metric": d.metric, "delta": d.delta},
                )
            )

        if "system_power" in smap:
            metrics.append(
                DerivedMetric(
                    id="kwh_day",
                    label="Energy (est.)",
                    value=round(smap["system_power"].value * 24 / 1000.0, 2),
                    unit="kWh/day",
                )
            )

        sk = self.devices.find_by_role("skimmer")
        if sk and sk.config.skimmer:
            cfg = sk.config.skimmer
            if cfg.last_cup_clean_on:
                days = (date.today() - cfg.last_cup_clean_on).days
                due = days >= cfg.cup_clean_interval_days
                metrics.append(
                    DerivedMetric(
                        id="skimmer_cup_days",
                        label="Skimmer cup age",
                        value=days,
                        unit="days",
                        hint="due" if due else "ok",
                        params={
                            "interval": cfg.cup_clean_interval_days,
                            "level": round(cfg.cup_level_pct, 0),
                        },
                    )
                )

        return metrics

    def _skimmer_cup_stats(self, cfg) -> dict[str, Any]:
        days_since = None
        days_until = None
        cup_due = False
        if cfg.last_cup_clean_on:
            days_since = (date.today() - cfg.last_cup_clean_on).days
            days_until = cfg.cup_clean_interval_days - days_since
            cup_due = days_since >= cfg.cup_clean_interval_days
        else:
            cup_due = True
        level_high = cfg.cup_level_pct >= cfg.cup_level_alarm_pct
        return {
            "days_since_cup_clean": days_since,
            "days_until_due": days_until,
            "cup_level_pct": round(cfg.cup_level_pct, 1),
            "cup_level_alarm_pct": cfg.cup_level_alarm_pct,
            "cup_clean_interval_days": cfg.cup_clean_interval_days,
            "last_cup_clean_on": cfg.last_cup_clean_on.isoformat() if cfg.last_cup_clean_on else None,
            "cup_due": cup_due,
            "cup_level_high": level_high,
        }

    def _update_skimmer_cup_detail(self, sk_dev) -> None:
        if not sk_dev or not sk_dev.config.skimmer:
            return
        detail = self._skimmer_cup_stats(sk_dev.config.skimmer)
        self.devices.update_runtime_detail(sk_dev.config.id, detail)

    def mark_skimmer_cup_cleaned(
        self,
        device_id: str,
        level_pct: Optional[float] = None,
    ) -> None:
        self.devices.mark_skimmer_cup_cleaned(device_id, level_pct=level_pct)
        snap = self.devices.get(device_id)
        level = snap.config.skimmer.cup_level_pct if snap.config.skimmer else 0
        self.journal.log(
            "equipment",
            "skimmer_cup_cleaned",
            "Skimmer cup cleaned",
            params={"device": device_id, "level_pct": level},
        )

    def list_maintenance(self) -> list[MaintenanceSnapshot]:
        return self.maintenance.list()

    def mark_maintenance_done(self, task_id: str, on: Optional[date] = None) -> MaintenanceSnapshot:
        snap = self.maintenance.mark_done(task_id, on=on)
        self.journal.log(
            "parameters",
            "maintenance_done",
            f"Maintenance done: {snap.label}",
            params={"id": snap.id, "task": snap.label},
        )
        return snap

    def update_maintenance(self, task_id: str, body: MaintenanceUpdate) -> MaintenanceSnapshot:
        return self.maintenance.update(task_id, body)

    def list_photos(self, limit: int = 60) -> list[PhotoEntry]:
        return self.photos.list(limit=limit)

    def add_photo_bytes(
        self,
        data: bytes,
        *,
        content_type: str,
        note: str = "",
        taken_at: Optional[datetime] = None,
        original_name: str = "",
        source: str = "upload",
    ) -> PhotoEntry:
        entry = self.photos.add_bytes(
            data,
            content_type=content_type,
            note=note,
            taken_at=taken_at,
            source=source,  # type: ignore[arg-type]
            original_name=original_name,
        )
        self.journal.log(
            "parameters",
            "photo_added",
            f"Photo added ({entry.source})",
            params={"id": entry.id, "source": entry.source},
        )
        self.cloud.enqueue(
            "photos",
            "photo_added",
            entry.model_dump(mode="json"),
        )
        return entry

    def add_mock_photo(self, body: PhotoMockRequest) -> PhotoEntry:
        entry = self.photos.add_mock(note=body.note or "", taken_at=body.taken_at)
        self.journal.log(
            "parameters",
            "photo_added",
            "Mock photo added",
            params={"id": entry.id, "source": "mock"},
        )
        self.cloud.enqueue("photos", "photo_added", entry.model_dump(mode="json"))
        return entry

    def update_photo(self, photo_id: str, body: PhotoUpdate) -> PhotoEntry:
        entry = self.photos.update(photo_id, body)
        self.cloud.enqueue("photos", "photo_updated", entry.model_dump(mode="json"))
        return entry

    def delete_photo(self, photo_id: str) -> None:
        self.photos.delete(photo_id)
        self.journal.log(
            "parameters",
            "photo_deleted",
            "Photo deleted",
            params={"id": photo_id},
        )
        self.cloud.enqueue("photos", "photo_deleted", {"id": photo_id})

    def photo_file(self, photo_id: str) -> tuple[Path, str]:
        entry = self.photos.get(photo_id)
        path = self.photos.path_for(entry)
        if not path.exists():
            raise FileNotFoundError(photo_id)
        return path, entry.content_type

    def _collect_alarm_conditions(self, readings: list[SensorReading]) -> list[AlarmCondition]:
        conditions: list[AlarmCondition] = []

        if self._mode.mode == OperatingMode.EMERGENCY:
            conditions.append(
                AlarmCondition(
                    tag="EMERGENCY",
                    priority=AlarmPriority.E,
                    code="emergency",
                    params={"reason": self._mode.reason or "latched"},
                    description="System emergency latch active",
                )
            )

        for r in readings:
            if r.kind.value == "leak" and r.value >= 1:
                conditions.append(
                    AlarmCondition(
                        tag="WATER_LEAK",
                        priority=AlarmPriority.E,
                        code="leak_detected",
                        description="Leak detected near sump",
                    )
                )
            elif r.id == "float_high" and r.value >= 1:
                conditions.append(
                    AlarmCondition(
                        tag="SUMP_HIGH",
                        priority=AlarmPriority.A,
                        code="float_high",
                        description="Sump HIGH float — top-off locked out",
                    )
                )
            elif r.id == "float_low" and r.value >= 1:
                conditions.append(
                    AlarmCondition(
                        tag="SUMP_LOW",
                        priority=AlarmPriority.W,
                        code="float_low",
                        description="Sump LOW float — top-off should refill",
                    )
                )
            elif r.id == "ato_reservoir" and r.status == SensorStatus.CRITICAL:
                conditions.append(
                    AlarmCondition(
                        tag="ATO_RESERVOIR",
                        priority=AlarmPriority.A,
                        code="ato_reservoir_low",
                        params={"value": r.value},
                        description=f"Top-off jug critical: {r.value}%",
                    )
                )
            elif r.id == "ato_reservoir" and r.status == SensorStatus.WARN:
                conditions.append(
                    AlarmCondition(
                        tag="ATO_RESERVOIR",
                        priority=AlarmPriority.W,
                        code="ato_reservoir_low",
                        params={"value": r.value},
                        description=f"Top-off jug low: {r.value}%",
                    )
                )
            elif r.id == "return_current" and r.status == SensorStatus.CRITICAL:
                conditions.append(
                    AlarmCondition(
                        tag="RETURN_PUMP",
                        priority=AlarmPriority.A,
                        code="return_current_anomaly",
                        description="Return pump current anomaly",
                    )
                )
            elif r.status == SensorStatus.CRITICAL and r.id not in {
                "leak",
                "float_high",
                "float_low",
                "ato_reservoir",
                "return_current",
            }:
                conditions.append(
                    AlarmCondition(
                        tag=r.id.upper(),
                        priority=AlarmPriority.A,
                        code="sensor_critical",
                        params={"sensor": r.id, "value": r.value, "unit": r.unit},
                        description=f"{r.label} critical: {r.value}{r.unit}",
                    )
                )
            elif r.status == SensorStatus.WARN and r.id not in {
                "float_high",
                "float_low",
                "ato_reservoir",
            }:
                conditions.append(
                    AlarmCondition(
                        tag=r.id.upper(),
                        priority=AlarmPriority.W,
                        code="sensor_warn",
                        params={"sensor": r.id, "value": r.value, "unit": r.unit},
                        description=f"{r.label} out of range: {r.value}{r.unit}",
                    )
                )

        if self.params.last_water_change_on:
            days = (date.today() - self.params.last_water_change_on).days
            if days >= self.params.water_change_interval_days:
                conditions.append(
                    AlarmCondition(
                        tag="WATER_CHANGE",
                        priority=AlarmPriority.C,
                        code="water_change_due",
                        params={"days": days},
                        description=f"Water change due ({days} days)",
                    )
                )

        if self._ato_ml_today >= self.params.ato_daily_ml_limit:
            conditions.append(
                AlarmCondition(
                    tag="ATO_DAILY_LIMIT",
                    priority=AlarmPriority.W,
                    code="ato_daily_limit",
                    description="Top-off daily volume limit reached",
                )
            )

        if self._ato_salinity_locked:
            conditions.append(
                AlarmCondition(
                    tag="ATO_SALINITY_LOCK",
                    priority=AlarmPriority.W,
                    code="ato_salinity_lockout",
                    params={
                        "baseline": self._ato_salinity_baseline or 0,
                    },
                    description="Top-off locked — salinity rose during refill",
                )
            )

        if self._ato_cycle_limit_active and self._ato_cooldown_until:
            remaining = max(
                0,
                int((self._ato_cooldown_until - datetime.now(timezone.utc)).total_seconds()),
            )
            conditions.append(
                AlarmCondition(
                    tag="ATO_CYCLE_LIMIT",
                    priority=AlarmPriority.W,
                    code="ato_cycle_limit",
                    params={"cooldown_sec": remaining},
                    description="Top-off hit max run — in cooldown",
                )
            )

        doser = self.devices.find_by_role("doser")
        if doser and doser.config.doser:
            for ch in doser.config.doser.channels:
                tag = dose_tag(ch.id)
                label = ch.name or ch.id
                if ch.id in self._dosing.empty_skip:
                    conditions.append(
                        AlarmCondition(
                            tag=tag,
                            priority=AlarmPriority.W,
                            code="dose_bottle_empty",
                            params={"channel": label},
                            description=f"Dose skipped — {label} bottle empty",
                        )
                    )
                elif ch.remaining_ml <= ch.low_level_ml:
                    conditions.append(
                        AlarmCondition(
                            tag=tag,
                            priority=AlarmPriority.C,
                            code="dose_bottle_low",
                            params={
                                "channel": label,
                                "remaining": round(ch.remaining_ml, 1),
                                "low": ch.low_level_ml,
                            },
                            description=f"Doser {label} bottle low: {ch.remaining_ml:.0f} ml",
                        )
                    )

        sk = self.devices.find_by_role("skimmer")
        if sk and sk.config.skimmer:
            stats = self._skimmer_cup_stats(sk.config.skimmer)
            if stats["cup_due"]:
                conditions.append(
                    AlarmCondition(
                        tag="SKIMMER_CUP",
                        priority=AlarmPriority.C,
                        code="skimmer_cup_due",
                        params={
                            "days": stats["days_since_cup_clean"] or 0,
                            "interval": stats["cup_clean_interval_days"],
                        },
                        description="Skimmer cup clean due",
                    )
                )
            if stats["cup_level_high"]:
                conditions.append(
                    AlarmCondition(
                        tag="SKIMMER_CUP_LEVEL",
                        priority=AlarmPriority.C,
                        code="skimmer_cup_level",
                        params={
                            "level": stats["cup_level_pct"],
                            "alarm": stats["cup_level_alarm_pct"],
                        },
                        description=f"Skimmer cup level high: {stats['cup_level_pct']}%",
                    )
                )

        for raw in self.maintenance.alarm_conditions():
            conditions.append(
                AlarmCondition(
                    tag=raw["tag"],
                    priority=AlarmPriority.C,
                    code=raw["code"],
                    params=raw.get("params") or {},
                    description=raw["description"],
                )
            )

        for raw in self.probes.alarm_conditions():
            conditions.append(
                AlarmCondition(
                    tag=raw["tag"],
                    priority=AlarmPriority.C,
                    code=raw["code"],
                    params=raw.get("params") or {},
                    description=raw["description"],
                )
            )

        for sid in self._lab_active:
            forced = forced_condition_for(sid)
            if forced is not None:
                conditions.append(forced)

        rank = {AlarmPriority.E: 0, AlarmPriority.A: 1, AlarmPriority.W: 2, AlarmPriority.C: 3}
        best: dict[str, AlarmCondition] = {}
        for c in conditions:
            prev = best.get(c.tag)
            if prev is None or rank[c.priority] < rank[prev.priority]:
                best[c.tag] = c
        return list(best.values())

    def snapshot(self) -> SystemSnapshot:
        panel = self.alarms.snapshot()
        return SystemSnapshot(
            tank_name=self.params.hero_title or self.settings.tank_name,
            tank_volume_l=self.params.tank_volume_l or self.settings.tank_volume_l,
            environment=self.settings.environment,
            sensor_backend=self.settings.sensor_backend,
            mqtt_enabled=self.mqtt_enabled,
            timestamp=datetime.now(timezone.utc),
            sensors=self._latest,
            actuators=self._actuators,
            alarms=panel.alarms,
            alarm_panel=panel,
            journal=self.journal.list(limit=80),
            devices=self.devices.list(),
            probes=self.probes.list(),
            parameters=self.params,
            derived=self._derived,
            mode=self._mode,
            scene=self._scene_snapshot(datetime.now(timezone.utc)),
        )

    def history(self, sensor_id: str) -> SensorHistory:
        return SensorHistory(id=sensor_id, points=list(self._history.get(sensor_id, [])))

    def all_history(self) -> list[SensorHistory]:
        return [SensorHistory(id=k, points=list(v)) for k, v in self._history.items()]

    def set_actuator(self, actuator_id: str, on: bool) -> ActuatorState:
        a = self._get_actuator(actuator_id)
        if not a.controllable:
            raise ValueError(f"Actuator {actuator_id} is not controllable yet")
        prev = a.on
        a.on = on
        a.auto = False
        a.note = "manual_override"
        self._manual_override.add(actuator_id)
        self.devices.apply_hub_power(actuator_id, on)
        self._drive_hardware_relay(actuator_id, on)
        self.journal.log(
            "equipment",
            "actuator_override",
            f"{a.label} manually set {'ON' if on else 'OFF'}",
            severity=JournalSeverity.WARN,
            params={"actuator": actuator_id, "on": on, "was_on": prev},
        )
        return a

    def clear_ato_lock(self) -> None:
        was = self._ato_salinity_locked
        self._ato_salinity_locked = False
        self._ato_salinity_baseline = None
        if was:
            self.journal.log(
                "safety",
                "ato_salinity_unlock",
                "Top-off salinity lock cleared (operator)",
                severity=JournalSeverity.INFO,
            )

    def ack_alarm(self, tag: str):
        return self.alarms.ack(tag)

    def ack_all_alarms(self) -> int:
        return self.alarms.ack_all()

    def set_horn_silence(self, silenced: bool) -> None:
        self.alarms.set_horn_silence(silenced)

    def update_parameters(self, patch: dict[str, Any]) -> TankParameters:
        data = self.params.model_dump(mode="json")
        changed = {k: v for k, v in patch.items() if v is not None and data.get(k) != v}
        data.update({k: v for k, v in patch.items() if v is not None})
        self.params = TankParameters.model_validate(data)
        save_parameters(self.params)
        self._bind_backend_params()
        if changed:
            keys = sorted(changed.keys())
            self.journal.log(
                "parameters",
                "parameters_saved",
                f"Parameters updated: {', '.join(keys[:8])}"
                + ("…" if len(keys) > 8 else ""),
                params={"keys": keys},
            )
        return self.params

    def _sync_params_from_test_log(self) -> None:
        patch = self.test_log.params_patch_from_latest()
        if not patch:
            return
        data = self.params.model_dump(mode="json")
        data.update(patch)
        self.params = TankParameters.model_validate(data)
        save_parameters(self.params)
        self._bind_backend_params()

    def list_tests(self, days: Optional[int] = None) -> list[TestEntry]:
        return self.test_log.list(days=days)

    def add_test(self, body: TestEntryCreate) -> TestEntry:
        entry = self.test_log.add(body)
        self._sync_params_from_test_log()
        fields = [k for k in ("alk_dkh", "ca_ppm", "mg_ppm", "no3_ppm", "po4_ppm") if getattr(entry, k) is not None]
        self.journal.log(
            "parameters",
            "test_logged",
            f"Test logged {entry.tested_on.isoformat()}: {', '.join(fields)}",
            params={"id": entry.id, "date": entry.tested_on.isoformat(), "fields": fields},
        )
        return entry

    def update_test(self, entry_id: str, body: TestEntryUpdate) -> TestEntry:
        entry = self.test_log.update(entry_id, body)
        self._sync_params_from_test_log()
        self.journal.log(
            "parameters",
            "test_updated",
            f"Test updated {entry.tested_on.isoformat()}",
            params={"id": entry.id, "date": entry.tested_on.isoformat()},
        )
        return entry

    def delete_test(self, entry_id: str) -> None:
        self.test_log.delete(entry_id)
        self._sync_params_from_test_log()
        self.journal.log(
            "parameters",
            "test_deleted",
            f"Test deleted {entry_id}",
            params={"id": entry_id},
        )

    def test_trends(self, window_days: int = 30) -> TrendsSnapshot:
        return self.test_log.trends(window_days=window_days)

    def list_water_changes(self, days: Optional[int] = None) -> list[WaterChangeEntry]:
        return self.water_changes.list(days=days)

    def log_water_change(self, body: WaterChangeCreate) -> WaterChangeEntry:
        entry = self.water_changes.add(
            body,
            tank_volume_l=float(self.params.tank_volume_l),
            salt_g_per_l=float(self.params.salt_g_per_l),
        )
        self.update_parameters(
            {
                "last_water_change_on": entry.done_on,
                "last_water_change_pct": entry.pct,
            }
        )
        self.journal.log(
            "parameters",
            "water_change_logged",
            f"Water change {entry.pct:g}% ({entry.volume_l:g} L) on {entry.done_on.isoformat()}",
            params={
                "id": entry.id,
                "date": entry.done_on.isoformat(),
                "pct": entry.pct,
                "volume_l": entry.volume_l,
                "salt_g": entry.salt_g,
            },
        )
        return entry

    def delete_water_change(self, entry_id: str) -> None:
        self.water_changes.delete(entry_id)
        self.journal.log(
            "parameters",
            "water_change_deleted",
            f"Water change deleted {entry_id}",
            params={"id": entry_id},
        )

    def water_change_preview(self, pct: float) -> dict[str, float]:
        vol, salt = compute_change(
            tank_volume_l=float(self.params.tank_volume_l),
            pct=pct,
            salt_g_per_l=float(self.params.salt_g_per_l),
        )
        return {
            "pct": pct,
            "tank_volume_l": float(self.params.tank_volume_l),
            "volume_l": vol,
            "salt_g": salt,
            "salt_g_per_l": float(self.params.salt_g_per_l),
            "target_salinity_ppt": float(self.params.target_salinity_ppt),
            "target_temp_c": float(self.params.target_temp_c),
        }

    def _scene_snapshot(self, now: datetime) -> SceneSnapshot:
        labels = {s["id"]: s["label"] for s in SCENE_BUILTIN}
        remaining = 0
        if self._scene_until:
            remaining = max(0, int((self._scene_until - now).total_seconds()))
        sid = self._active_scene
        return SceneSnapshot(
            id=sid,
            label=labels.get(sid or "", sid or ""),
            until=self._scene_until,
            remaining_sec=remaining,
        )

    def _set_active_scene(self, scene_id: Optional[str], until: Optional[datetime] = None) -> None:
        self._active_scene = scene_id
        self._scene_until = until if scene_id else None

    def list_scenes(self) -> ScenesCatalog:
        now = datetime.now(timezone.utc)
        snap = self._scene_snapshot(now)
        active = SceneState(
            id=snap.id,
            label=snap.label,
            until=snap.until,
            remaining_sec=snap.remaining_sec,
        )
        return scenes_catalog(active, self._scene_prefs)

    def activate_scene(self, scene_id: str) -> ScenesCatalog:
        sid = normalize_scene_id(scene_id)
        if sid not in {"feed", "maintenance", "night", "exhibit", "normal"}:
            raise ValueError(f"Unknown scene: {scene_id}")
        prefs = self._scene_prefs
        now = datetime.now(timezone.utc)

        if sid == "normal":
            return self.clear_scene(reason="scene_normal")

        if sid == "feed":
            self._release_scene_device_holds()
            self.start_feed(FeedStartRequest(preset="normal", note="scene:feed"))
            self._set_active_scene("feed")
            self.journal.log(
                "mode",
                "scene_activated",
                "Scene → Feed",
                params={"scene": "feed"},
            )
            return self.list_scenes()

        if sid == "maintenance":
            self._release_scene_device_holds()
            self.set_mode(OperatingMode.MAINTENANCE, reason="scene:maintenance")
            self._set_active_scene("maintenance")
            self.journal.log(
                "mode",
                "scene_activated",
                "Scene → Maintenance",
                params={"scene": "maintenance"},
            )
            return self.list_scenes()

        # night / exhibit — soft overlays on normal
        if self._mode.mode == OperatingMode.FEED:
            self.end_feed()
        elif self._mode.mode == OperatingMode.MAINTENANCE:
            self.set_mode(OperatingMode.NORMAL, reason=f"scene:{sid}")
        elif self._mode.mode == OperatingMode.EMERGENCY:
            raise ValueError("Clear emergency before activating Night/Exhibit")

        self._release_scene_device_holds()
        minutes = prefs.night_minutes if sid == "night" else prefs.exhibit_minutes
        until = now + timedelta(minutes=minutes) if minutes and minutes > 0 else None
        self._apply_atmosphere_scene(sid, prefs)
        self._set_active_scene(sid, until)
        self.journal.log(
            "mode",
            "scene_activated",
            f"Scene → {sid}",
            params={"scene": sid, "until": until.isoformat() if until else None},
        )
        return self.list_scenes()

    def clear_scene(self, reason: str = "clear") -> ScenesCatalog:
        prev = self._active_scene
        self._release_scene_device_holds()
        self._set_active_scene(None)
        if self._mode.mode == OperatingMode.FEED:
            self.end_feed()
        elif self._mode.mode == OperatingMode.MAINTENANCE:
            self.set_mode(OperatingMode.NORMAL, reason=f"scene:{reason}")
        if prev:
            self.journal.log(
                "mode",
                "scene_cleared",
                f"Scene cleared ({prev})",
                params={"scene": prev, "reason": reason},
            )
        return self.list_scenes()

    def _release_scene_device_holds(self) -> None:
        lights = self.devices.find_by_role("lights")
        if lights:
            self.devices.clear_lights_hold(lights.config.id)
        if self._scene_wave_prev:
            wid, speed, power = self._scene_wave_prev
            try:
                self.devices.command(wid, "set_speed", {"speed_pct": speed})
                self.devices.command(wid, "power", {"on": power})
            except Exception:
                pass
            self._scene_wave_prev = None

    def _apply_atmosphere_scene(self, sid: str, prefs: ScenePrefs) -> None:
        lights = self.devices.find_by_role("lights")
        if lights and lights.config.lights:
            cfg = lights.config.lights
            if sid == "night":
                pct = prefs.night_light_pct if prefs.night_light_pct is not None else cfg.moon_pct
                scene_tag = "moon"
            else:
                pct = prefs.exhibit_light_pct
                scene_tag = "manual"
            self.devices.apply_lights_output(
                lights.config.id,
                int(pct),
                scene_tag,  # type: ignore[arg-type]
                persist_power=True,
                hold=True,
            )
            self._set_auto(lights.config.id, pct > 0, f"scene:{sid}")

        wave = self.devices.find_by_role("wavemaker")
        if wave and wave.config.wavemaker:
            wm = wave.config.wavemaker
            self._scene_wave_prev = (wave.config.id, wm.speed_pct, wm.power_on)
            if sid == "night":
                speed = (
                    prefs.night_wave_pct
                    if prefs.night_wave_pct is not None
                    else wm.night_speed_pct
                )
            else:
                speed = (
                    prefs.exhibit_wave_pct
                    if prefs.exhibit_wave_pct is not None
                    else wm.max_speed_pct
                )
            self.devices.command(wave.config.id, "power", {"on": True})
            self.devices.command(wave.config.id, "set_speed", {"speed_pct": int(speed)})
            self._set_auto(wave.config.id, True, f"scene:{sid}")

    def set_mode(self, mode: OperatingMode, reason: str = "") -> ModeState:
        now = datetime.now(timezone.utc)
        prev = self._mode.mode
        if mode == OperatingMode.FEED:
            return self.start_feed(FeedStartRequest(preset="normal", note=reason or ""))
        elif mode == OperatingMode.MAINTENANCE:
            if prev == OperatingMode.FEED:
                ended = self.feeding.end_active()
                if ended:
                    self.journal.log(
                        "mode",
                        "feed_ended",
                        "Feed ended (maintenance)",
                        params={"id": ended.id, "reason": "maintenance"},
                    )
            self._feed_until = None
            self._mode = ModeState(mode=OperatingMode.MAINTENANCE, reason=reason or "Maintenance")
            if not reason.startswith("scene:"):
                self._release_scene_device_holds()
                self._set_active_scene("maintenance")
        elif mode == OperatingMode.NORMAL:
            if prev == OperatingMode.FEED:
                ended = self.feeding.end_active()
                if ended:
                    self.journal.log(
                        "mode",
                        "feed_ended",
                        "Feed ended (normal)",
                        params={"id": ended.id, "reason": "normal"},
                    )
            self._feed_until = None
            self._emergency_latched = False
            self._manual_override.clear()
            if self._ato_salinity_locked:
                self._ato_salinity_locked = False
                self.journal.log(
                    "safety",
                    "ato_salinity_unlock",
                    "Top-off salinity lock cleared (mode normal)",
                )
            self._mode = ModeState(mode=OperatingMode.NORMAL, reason=reason or "Cleared")
            if isinstance(self.backend, MockSensorBackend):
                self.backend.inject_leak(False)
            if not reason.startswith("scene:"):
                self._release_scene_device_holds()
                self._set_active_scene(None)
        elif mode == OperatingMode.EMERGENCY:
            if prev == OperatingMode.FEED:
                ended = self.feeding.end_active()
                if ended:
                    self.journal.log(
                        "mode",
                        "feed_ended",
                        "Feed ended (emergency)",
                        params={"id": ended.id, "reason": "emergency"},
                    )
            self._feed_until = None
            self._emergency_latched = True
            self._mode = ModeState(mode=OperatingMode.EMERGENCY, reason=reason or "Manual emergency")
        if prev != self._mode.mode:
            sev = (
                JournalSeverity.CRIT
                if self._mode.mode == OperatingMode.EMERGENCY
                else JournalSeverity.INFO
            )
            self.journal.log(
                "mode",
                "mode_changed",
                f"Mode {prev.value} → {self._mode.mode.value}",
                severity=sev,
                params={
                    "from": prev.value,
                    "mode": self._mode.mode.value,
                    "reason": self._mode.reason,
                },
            )
        return self._mode

    def lab_state(self) -> LabState:
        mock = self.backend.lab_snapshot() if isinstance(self.backend, MockSensorBackend) else {}
        scenarios = [
            LabScenario(
                id=item["id"],
                label=item["label"],
                description=item["description"],
                priority=item["priority"],
                tag=item["tag"],
                active=item["id"] in self._lab_active,
            )
            for item in LAB_CATALOG
        ]
        return LabState(
            scenarios=scenarios,
            leak=bool(mock.get("leak", False)),
            level=mock.get("level"),
            level_locked=bool(mock.get("level_locked", False)),
            ato_reservoir=mock.get("ato_reservoir"),
            ato_locked=bool(mock.get("ato_locked", False)),
            temp_bias=float(mock.get("temp_bias", 0.0)),
            forced_tags=sorted(
                {
                    item["tag"]
                    for item in LAB_CATALOG
                    if item["id"] in self._lab_active and forced_condition_for(item["id"]) is not None
                }
            ),
            emergency=self._mode.mode == OperatingMode.EMERGENCY,
        )

    def set_lab_scenario(self, scenario_id: str, active: bool) -> LabState:
        known = {item["id"] for item in LAB_CATALOG}
        if scenario_id not in known:
            raise ValueError(f"Unknown lab scenario: {scenario_id}")

        if active:
            if scenario_id == "sump_high":
                self._deactivate_lab_side_effect("sump_low")
            elif scenario_id == "sump_low":
                self._deactivate_lab_side_effect("sump_high")
            elif scenario_id == "overheat":
                self._deactivate_lab_side_effect("underheat")
            elif scenario_id == "underheat":
                self._deactivate_lab_side_effect("overheat")
            self._lab_active.add(scenario_id)
            self._apply_lab_scenario(scenario_id, True)
        else:
            self._lab_active.discard(scenario_id)
            self._apply_lab_scenario(scenario_id, False)

        self.journal.log(
            "lab",
            "lab_scenario",
            f"Lab {scenario_id} {'ON' if active else 'OFF'}",
            severity=JournalSeverity.WARN if active else JournalSeverity.INFO,
            params={"scenario": scenario_id, "active": active},
        )
        return self.lab_state()

    def reset_lab(self) -> LabState:
        for sid in list(self._lab_active):
            self._apply_lab_scenario(sid, False)
        self._lab_active.clear()
        if isinstance(self.backend, MockSensorBackend):
            self.backend.reset_lab_injects()
        if self._mode.mode == OperatingMode.EMERGENCY or self._emergency_latched:
            self.set_mode(OperatingMode.NORMAL, "lab reset")
        self.journal.log("lab", "lab_reset", "Lab tests reset", severity=JournalSeverity.INFO)
        return self.lab_state()

    def _deactivate_lab_side_effect(self, scenario_id: str) -> None:
        if scenario_id not in self._lab_active:
            return
        self._lab_active.discard(scenario_id)
        self._apply_lab_scenario(scenario_id, False)

    def _apply_lab_scenario(self, scenario_id: str, active: bool) -> None:
        mock = isinstance(self.backend, MockSensorBackend)

        if scenario_id == "leak":
            if mock:
                self.backend.inject_leak(active)
            if not active and (self._emergency_latched or self._mode.mode == OperatingMode.EMERGENCY):
                self.set_mode(OperatingMode.NORMAL, "lab clear leak")
            return

        if scenario_id == "sump_high":
            if mock:
                if active:
                    self.backend.set_level(90.0, lock=True)
                elif "sump_low" not in self._lab_active:
                    self.backend.set_level(72.0, lock=False)
            return

        if scenario_id == "sump_low":
            if mock:
                if active:
                    self.backend.set_level(45.0, lock=True)
                elif "sump_high" not in self._lab_active:
                    self.backend.set_level(72.0, lock=False)
            return

        if scenario_id == "ato_empty":
            if mock:
                if active:
                    self.backend.set_ato_reservoir(10.0, lock=True)
                else:
                    self.backend.set_ato_reservoir(68.0, lock=False)
            return

        if scenario_id == "overheat":
            if mock:
                self.backend.set_temp_bias(3.0 if active else 0.0)
            return

        if scenario_id == "underheat":
            if mock:
                self.backend.set_temp_bias(-3.0 if active else 0.0)
            return

        # Forced synthetic alarms need no sensor inject — tracked via _lab_active.

    def simulate_leak(self, active: bool) -> None:
        self.set_lab_scenario("leak", active)

    def simulate_level(self, percent: float) -> None:
        if percent >= 86:
            self.set_lab_scenario("sump_high", True)
        elif percent <= 58:
            self.set_lab_scenario("sump_low", True)
        else:
            self._deactivate_lab_side_effect("sump_high")
            self._deactivate_lab_side_effect("sump_low")
            if isinstance(self.backend, MockSensorBackend):
                self.backend.set_level(percent, lock=False)

    def simulate_ato_reservoir(self, percent: float) -> None:
        if percent <= 15:
            self.set_lab_scenario("ato_empty", True)
        else:
            self._deactivate_lab_side_effect("ato_empty")
            if isinstance(self.backend, MockSensorBackend):
                self.backend.set_ato_reservoir(percent, lock=False)

    def simulate_temp_bias(self, delta_c: float) -> None:
        if delta_c >= 1.5:
            self.set_lab_scenario("overheat", True)
        elif delta_c <= -1.5:
            self.set_lab_scenario("underheat", True)
        else:
            self._deactivate_lab_side_effect("overheat")
            self._deactivate_lab_side_effect("underheat")
            if isinstance(self.backend, MockSensorBackend):
                self.backend.set_temp_bias(delta_c)

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=8)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    async def _broadcast(self, message: dict[str, Any]) -> None:
        dead: list[asyncio.Queue[dict[str, Any]]] = []
        for q in self._subscribers:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                try:
                    _ = q.get_nowait()
                    q.put_nowait(message)
                except Exception:
                    dead.append(q)
        for q in dead:
            self._subscribers.discard(q)
