from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Optional

from app.devices.models import (
    DeviceConfig,
    DeviceDriver,
    DeviceKind,
    DeviceRuntime,
    DeviceSnapshot,
    build_device,
)
from app.devices.radion import MockRadionBridge, RadionScene
from app.devices.store import load_devices, save_devices


class DeviceRegistry:
    """Equipment registry: persisted configs + mock/tcp/radion runtime."""

    def __init__(self) -> None:
        loaded = load_devices()
        # Backfill role for older configs
        fixed: list[DeviceConfig] = []
        dirty = False
        for d in loaded:
            if not d.role:
                from app.devices.models import KIND_META

                d.role = KIND_META.get(d.kind, {}).get("role", d.id)
                dirty = True
            if d.lights and d.lights.driver == "schedule":
                # Prefer Radion bridge for lights devices
                d.lights.driver = "radion_ble"
                dirty = True
            fixed.append(d)
        self._configs: dict[str, DeviceConfig] = {d.id: d for d in fixed}
        if dirty or fixed != loaded:
            save_devices(fixed)
        self._runtime: dict[str, DeviceRuntime] = {}
        self._radion: dict[str, MockRadionBridge] = {}
        for cfg in self._configs.values():
            self._ensure_radion(cfg)
            self._runtime[cfg.id] = self._build_runtime(cfg)

    def list(self) -> list[DeviceSnapshot]:
        return [self.get(d_id) for d_id in self._configs]

    def ids(self) -> list[str]:
        return list(self._configs.keys())

    def find_by_role(self, role: str) -> Optional[DeviceSnapshot]:
        for cfg in self._configs.values():
            if cfg.enabled and cfg.role == role:
                return self.get(cfg.id)
        return None

    def get(self, device_id: str) -> DeviceSnapshot:
        if device_id not in self._configs:
            raise KeyError(device_id)
        cfg = self._configs[device_id]
        rt = self._runtime.get(device_id) or self._build_runtime(cfg)
        self._runtime[device_id] = rt
        return DeviceSnapshot(config=cfg, runtime=rt)

    def _uses_radion(self, cfg: DeviceConfig) -> bool:
        if not cfg.lights:
            return False
        return cfg.lights.driver in ("radion_ble", "mock")

    def _ensure_radion(self, cfg: DeviceConfig) -> Optional[MockRadionBridge]:
        if not self._uses_radion(cfg):
            self._radion.pop(cfg.id, None)
            return None
        assert cfg.lights is not None
        bridge = self._radion.get(cfg.id)
        if bridge is None:
            bridge = MockRadionBridge(cfg.lights.ble_address, cfg.lights.model)
            self._radion[cfg.id] = bridge
        else:
            st = bridge.snapshot()
            if st.ble_address != cfg.lights.ble_address or st.model != cfg.lights.model:
                bridge.connect(cfg.lights.ble_address, cfg.lights.model)
        return bridge

    def _unique_id(self, base: str) -> str:
        slug = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in base.lower()).strip("_")
        slug = slug or "device"
        if slug not in self._configs:
            return slug
        n = 2
        while f"{slug}_{n}" in self._configs:
            n += 1
        return f"{slug}_{n}"

    def create(
        self,
        kind: DeviceKind | str,
        *,
        label: Optional[str] = None,
        driver: DeviceDriver | str = DeviceDriver.MOCK,
        host: str = "192.168.1.50",
        port: int = 12416,
        notes: str = "",
        device_id: Optional[str] = None,
    ) -> DeviceSnapshot:
        kind_e = DeviceKind(kind) if isinstance(kind, str) else kind
        driver_e = DeviceDriver(driver) if isinstance(driver, str) else driver
        from app.devices.models import KIND_META

        base = device_id or KIND_META[kind_e]["role"]
        new_id = self._unique_id(base)
        # One device per hub role (control slot)
        role = KIND_META[kind_e]["role"]
        if any(c.role == role for c in self._configs.values()):
            raise ValueError(f"Role '{role}' already has a device — remove it first or use another tank later")
        cfg = build_device(
            kind_e,
            device_id=new_id,
            label=label,
            driver=driver_e,
            host=host,
            port=port,
            notes=notes,
        )
        self._configs[new_id] = cfg
        save_devices(list(self._configs.values()))
        self._ensure_radion(cfg)
        self._runtime[new_id] = self._build_runtime(cfg)
        return self.get(new_id)

    def delete(self, device_id: str) -> None:
        if device_id not in self._configs:
            raise KeyError(device_id)
        del self._configs[device_id]
        self._runtime.pop(device_id, None)
        self._radion.pop(device_id, None)
        save_devices(list(self._configs.values()))

    def update_config(self, device_id: str, patch: dict[str, Any]) -> DeviceSnapshot:
        cfg = self._configs[device_id]
        data = cfg.model_dump(mode="json")
        for key, value in patch.items():
            if value is None:
                continue
            if key in {
                "connection",
                "pump",
                "wavemaker",
                "doser",
                "skimmer",
                "heater",
                "cooler",
                "ato",
                "lights",
            } and isinstance(value, dict):
                current = data.get(key) or {}
                current.update(value)
                data[key] = current
            else:
                data[key] = value
        updated = DeviceConfig.model_validate(data)
        self._configs[device_id] = updated
        save_devices(list(self._configs.values()))
        self._ensure_radion(updated)
        self._runtime[device_id] = self._build_runtime(updated, previous=self._runtime.get(device_id))
        return self.get(device_id)

    def apply_lights_output(
        self,
        device_id: str,
        pct: int,
        scene: RadionScene,
        *,
        persist_power: bool = True,
        hold: bool = False,
        clear_hold: bool = False,
    ) -> Optional[DeviceSnapshot]:
        """Hub-driven intensity / scene apply for lights role."""
        if device_id not in self._configs:
            return None
        cfg = self._configs[device_id]
        if not cfg.lights:
            return None
        bridge = self._ensure_radion(cfg)
        pct = max(0, min(100, int(pct)))
        power_on = pct > 0
        if persist_power:
            cfg.lights.power_on = power_on
        if bridge:
            if clear_hold:
                bridge.clear_hold()
            if hold:
                bridge.hold(pct, scene)
            else:
                bridge.set_output(pct, scene)
        else:
            cfg.lights.intensity_pct = pct if scene == "schedule" else cfg.lights.intensity_pct
        rt = self._runtime.get(device_id) or self._build_runtime(cfg)
        rt.power_on = power_on if persist_power else (pct > 0)
        rt.speed_pct = pct
        rt.mode = scene
        if bridge:
            st = bridge.snapshot()
            rt.online = st.online and cfg.enabled
            rt.last_error = st.last_error
            rt.last_seen = st.last_seen
            rt.detail = {
                "kind": cfg.kind.value,
                "driver": cfg.driver.value,
                "lights_driver": cfg.lights.driver,
                **bridge.detail(),
            }
        self._configs[device_id] = cfg
        self._runtime[device_id] = rt
        return self.get(device_id)

    def lights_hold(self, device_id: str) -> Optional[tuple[int, RadionScene]]:
        bridge = self._radion.get(device_id)
        if not bridge:
            return None
        return bridge.pop_hold()

    def clear_lights_hold(self, device_id: str) -> None:
        bridge = self._radion.get(device_id)
        if bridge:
            bridge.clear_hold()

    def command(self, device_id: str, action: str, params: Optional[dict[str, Any]] = None) -> DeviceSnapshot:
        params = params or {}
        cfg = self._configs[device_id]
        rt = self._runtime[device_id]
        bridge = self._ensure_radion(cfg)

        if action == "power":
            on = bool(params.get("on", True))
            self._set_power(cfg, on, persist=True)
            rt.power_on = on
            if bridge and cfg.lights:
                if on:
                    bridge.set_output(cfg.lights.intensity_pct, "manual")
                    rt.speed_pct = cfg.lights.intensity_pct
                    rt.mode = "manual"
                else:
                    bridge.set_output(0, "off")
                    rt.speed_pct = 0
                    rt.mode = "off"
        elif action == "set_speed":
            speed = max(0, min(100, int(params.get("speed_pct", 50))))
            if cfg.pump:
                cfg.pump.speed_pct = speed
            if cfg.wavemaker:
                cfg.wavemaker.speed_pct = speed
            if cfg.lights:
                cfg.lights.intensity_pct = speed
                if bridge:
                    bridge.set_output(speed if cfg.lights.power_on else 0, "manual" if cfg.lights.power_on else "off")
            rt.speed_pct = speed
            save_devices(list(self._configs.values()))
        elif action == "set_intensity":
            if not cfg.lights:
                raise ValueError("Device has no lights config")
            speed = max(0, min(100, int(params.get("intensity_pct", params.get("speed_pct", cfg.lights.intensity_pct)))))
            cfg.lights.intensity_pct = speed
            cfg.lights.power_on = speed > 0
            save_devices(list(self._configs.values()))
            self.apply_lights_output(device_id, speed, "manual", persist_power=True, hold=True)
            return self.get(device_id)
        elif action == "feed_dim":
            if not cfg.lights:
                raise ValueError("Device has no lights config")
            pct = int(params.get("pct", cfg.lights.feed_dim_pct))
            self.apply_lights_output(device_id, pct, "feed", persist_power=True, hold=True)
            return self.get(device_id)
        elif action == "moon":
            if not cfg.lights:
                raise ValueError("Device has no lights config")
            pct = int(params.get("pct", cfg.lights.moon_pct))
            cfg.lights.moon_mode = True
            save_devices(list(self._configs.values()))
            self.apply_lights_output(device_id, pct, "moon", persist_power=True, hold=True)
            return self.get(device_id)
        elif action == "clear_override":
            if not cfg.lights:
                raise ValueError("Device has no lights config")
            self.clear_lights_hold(device_id)
            pct = cfg.lights.intensity_pct if cfg.lights.power_on else 0
            scene: RadionScene = "schedule" if pct > 0 else "off"
            self.apply_lights_output(device_id, pct, scene, persist_power=True, clear_hold=True)
            return self.get(device_id)
        elif action == "set_mode":
            mode = str(params.get("mode", "sine"))
            if cfg.wavemaker:
                cfg.wavemaker.mode = mode  # type: ignore[assignment]
                rt.mode = mode
                save_devices(list(self._configs.values()))
        elif action == "simulate_offline":
            if bridge:
                bridge.simulate_offline()
            else:
                rt.online = False
                rt.last_error = "Simulated offline"
        elif action == "simulate_online":
            if bridge:
                bridge.simulate_online()
            else:
                rt.online = True
                rt.last_error = ""
                rt.last_seen = datetime.now(timezone.utc)
        elif action == "reconnect":
            if bridge and cfg.lights:
                bridge.connect(cfg.lights.ble_address, cfg.lights.model)
            else:
                rt.online = cfg.driver == DeviceDriver.MOCK and cfg.enabled
                rt.last_error = "" if rt.online else "TCP driver not implemented yet"
                rt.last_seen = datetime.now(timezone.utc) if rt.online else rt.last_seen
        else:
            raise ValueError(f"Unknown action: {action}")

        self._configs[device_id] = cfg
        self._runtime[device_id] = self._build_runtime(cfg, previous=rt)
        return self.get(device_id)

    def adjust_doser_remaining(self, device_id: str, channel_id: str, delta_ml: float) -> None:
        cfg = self._configs.get(device_id)
        if not cfg or not cfg.doser:
            return
        for ch in cfg.doser.channels:
            if ch.id == channel_id:
                ch.remaining_ml = max(0.0, ch.remaining_ml + delta_ml)
                save_devices(list(self._configs.values()))
                self._runtime[device_id] = self._build_runtime(cfg, previous=self._runtime.get(device_id))
                return

    def set_doser_remaining(self, device_id: str, channel_id: str, remaining_ml: float) -> None:
        cfg = self._configs.get(device_id)
        if not cfg or not cfg.doser:
            raise KeyError(device_id)
        for ch in cfg.doser.channels:
            if ch.id == channel_id:
                ch.remaining_ml = max(0.0, float(remaining_ml))
                save_devices(list(self._configs.values()))
                self._runtime[device_id] = self._build_runtime(cfg, previous=self._runtime.get(device_id))
                return
        raise ValueError(f"Unknown channel: {channel_id}")

    def mark_skimmer_cup_cleaned(
        self,
        device_id: str,
        *,
        level_pct: Optional[float] = None,
        cleaned_on: Optional[date] = None,
    ) -> None:
        cfg = self._configs.get(device_id)
        if not cfg or not cfg.skimmer:
            raise ValueError("Not a skimmer")
        cfg.skimmer.last_cup_clean_on = cleaned_on or date.today()
        if level_pct is None:
            cfg.skimmer.cup_level_pct = 0.0
        else:
            cfg.skimmer.cup_level_pct = max(0.0, min(100.0, float(level_pct)))
        save_devices(list(self._configs.values()))
        self._runtime[device_id] = self._build_runtime(cfg, previous=self._runtime.get(device_id))

    def update_runtime_detail(self, device_id: str, detail: dict[str, Any]) -> None:
        if device_id not in self._runtime:
            return
        rt = self._runtime[device_id]
        rt.detail = {**rt.detail, **detail}
        self._runtime[device_id] = rt

    def apply_hub_power(self, device_id: str, on: bool) -> None:
        if device_id not in self._configs:
            return
        cfg = self._configs[device_id]
        self._set_power(cfg, on, persist=False)
        rt = self._runtime[device_id]
        rt.power_on = on
        bridge = self._ensure_radion(cfg)
        if bridge and cfg.lights:
            if on:
                bridge.set_output(cfg.lights.intensity_pct, "schedule")
                rt.speed_pct = cfg.lights.intensity_pct
                rt.mode = "schedule"
            else:
                bridge.set_output(0, "off")
                rt.speed_pct = 0
                rt.mode = "off"
            st = bridge.snapshot()
            rt.online = st.online and cfg.enabled
            rt.last_error = st.last_error
            rt.last_seen = st.last_seen
        elif cfg.driver == DeviceDriver.MOCK and cfg.enabled:
            rt.online = True
            rt.last_seen = datetime.now(timezone.utc)

    def _set_power(self, cfg: DeviceConfig, on: bool, *, persist: bool) -> None:
        if cfg.pump:
            cfg.pump.power_on = on
        if cfg.wavemaker:
            cfg.wavemaker.power_on = on
        if cfg.doser:
            cfg.doser.power_on = on
        if cfg.skimmer:
            cfg.skimmer.power_on = on
        if cfg.heater:
            cfg.heater.power_on = on
        if cfg.cooler:
            cfg.cooler.power_on = on
        if cfg.ato:
            cfg.ato.power_on = on
        if cfg.lights:
            cfg.lights.power_on = on
        if persist:
            save_devices(list(self._configs.values()))

    def _build_runtime(
        self,
        cfg: DeviceConfig,
        previous: Optional[DeviceRuntime] = None,
    ) -> DeviceRuntime:
        online = cfg.enabled and cfg.driver == DeviceDriver.MOCK
        if cfg.driver == DeviceDriver.TCP:
            online = previous.online if previous else False
        power = False
        speed = None
        mode = None
        detail: dict[str, Any] = {"kind": cfg.kind.value, "driver": cfg.driver.value}
        if cfg.pump:
            power = cfg.pump.power_on
            speed = cfg.pump.speed_pct
        elif cfg.wavemaker:
            power = cfg.wavemaker.power_on
            speed = cfg.wavemaker.speed_pct
            mode = cfg.wavemaker.mode
        elif cfg.doser:
            power = cfg.doser.power_on
            detail["channels"] = [
                {
                    "id": c.id,
                    "name": c.name,
                    "remaining_ml": c.remaining_ml,
                    "ml_per_day": c.ml_per_day,
                }
                for c in cfg.doser.channels
            ]
        elif cfg.skimmer:
            power = cfg.skimmer.power_on
        elif cfg.heater:
            power = cfg.heater.power_on and cfg.heater.enabled
        elif cfg.cooler:
            power = cfg.cooler.power_on and cfg.cooler.enabled
        elif cfg.ato:
            power = cfg.ato.power_on and cfg.ato.enabled
        elif cfg.lights:
            power = cfg.lights.power_on
            speed = cfg.lights.intensity_pct
            bridge = self._ensure_radion(cfg)
            if bridge:
                st = bridge.snapshot()
                online = st.online and cfg.enabled
                speed = st.applied_pct
                mode = st.scene
                power = st.applied_pct > 0 or (cfg.lights.power_on and st.scene not in ("off",))
                if st.scene == "emergency" and st.applied_pct == 0:
                    power = False
                detail.update(bridge.detail())
                detail["lights_driver"] = cfg.lights.driver
                detail["model"] = cfg.lights.model
                if previous and previous.last_error and not st.online:
                    pass
                return DeviceRuntime(
                    id=cfg.id,
                    online=online,
                    power_on=power,
                    speed_pct=speed,
                    mode=mode,
                    last_error=st.last_error
                    if st.last_error
                    else (
                        ""
                        if online
                        else (previous.last_error if previous and previous.last_error else "Not connected")
                    ),
                    last_seen=st.last_seen or (previous.last_seen if previous else None),
                    detail=detail,
                )

        return DeviceRuntime(
            id=cfg.id,
            online=online if cfg.driver != DeviceDriver.NONE else False,
            power_on=power,
            speed_pct=speed,
            mode=mode,
            last_error=(
                ""
                if online or cfg.driver == DeviceDriver.NONE
                else (previous.last_error if previous and previous.last_error else "Not connected")
            ),
            last_seen=datetime.now(timezone.utc) if online else (previous.last_seen if previous else None),
            detail=detail,
        )
