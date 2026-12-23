from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class DeviceDriver(str, Enum):
    MOCK = "mock"
    TCP = "tcp"
    NONE = "none"


class DeviceKind(str, Enum):
    JEBAO_PUMP = "jebao_pump"
    JEBAO_WAVEMAKER = "jebao_wavemaker"
    JEBAO_DOSER = "jebao_doser"
    SKIMMER = "skimmer"
    HEATER = "heater"
    COOLER = "cooler"
    ATO = "ato"
    LIGHTS = "lights"


class ConnectionConfig(BaseModel):
    host: str = "192.168.1.50"
    port: int = 12416
    timeout_sec: float = 3.0
    reconnect_sec: float = 10.0
    auto_reconnect: bool = True
    poll_interval_sec: float = 5.0


class PumpConfig(BaseModel):
    speed_pct: int = Field(80, ge=0, le=100)
    min_speed_pct: int = Field(20, ge=0, le=100)
    max_speed_pct: int = Field(100, ge=0, le=100)
    power_on: bool = True
    feed_pause: bool = True
    maintenance_off: bool = True
    emergency_off: bool = True
    power_on_boot: bool = True
    ramp_sec: float = 2.0


class WavemakerConfig(BaseModel):
    mode: Literal["constant", "pulse", "sine", "random", "feed"] = "sine"
    speed_pct: int = Field(70, ge=0, le=100)
    min_speed_pct: int = Field(15, ge=0, le=100)
    max_speed_pct: int = Field(100, ge=0, le=100)
    power_on: bool = True
    pulse_on_sec: float = 3.0
    pulse_off_sec: float = 2.0
    night_mode: bool = True
    night_speed_pct: int = Field(30, ge=0, le=100)
    night_start: str = "22:00"
    night_end: str = "08:00"
    feed_pause: bool = True
    feed_pause_sec: int = 600
    maintenance_off: bool = True
    emergency_off: bool = True


class DoserChannelConfig(BaseModel):
    id: str
    name: str
    enabled: bool = True
    ml_per_day: float = 0.0
    ml_per_minute: float = 1.0
    dose_times: list[str] = Field(default_factory=list)
    bottle_ml: float = 500.0
    remaining_ml: float = 500.0
    calibration_factor: float = 1.0
    low_level_ml: float = 50.0


class DoserConfig(BaseModel):
    channels: list[DoserChannelConfig] = Field(
        default_factory=lambda: [
            DoserChannelConfig(id="alk", name="Alkalinity", ml_per_day=24.0, dose_times=["10:00", "18:00"]),
            DoserChannelConfig(id="ca", name="Calcium", ml_per_day=20.0, dose_times=["10:30", "18:30"]),
            DoserChannelConfig(id="mg", name="Magnesium", ml_per_day=5.0, dose_times=["11:00"]),
        ]
    )
    inter_channel_delay_sec: float = 30.0
    power_on: bool = True
    pause_on_feed: bool = False
    pause_on_maintenance: bool = True
    pause_on_emergency: bool = True
    prime_ml: float = 2.0


class SkimmerConfig(BaseModel):
    power_on: bool = True
    night_off: bool = True
    night_start: str = "22:30"
    night_end: str = "08:00"
    air_valve_pct: int = Field(50, ge=0, le=100)
    cup_clean_interval_days: int = Field(7, ge=1, le=365)
    last_cup_clean_on: Optional[date] = Field(default_factory=date.today)
    cup_level_pct: float = Field(0.0, ge=0, le=100)
    cup_level_alarm_pct: float = Field(80.0, ge=0, le=100)
    emergency_off: bool = False


class HeaterConfig(BaseModel):
    power_on: bool = True
    rated_watts: int = 200
    max_on_sec: int = 0  # 0 = unlimited
    failsafe_temp_c: float = 28.0
    probe_id: str = "water_temp"
    enabled: bool = True


class CoolerConfig(BaseModel):
    power_on: bool = True
    min_run_sec: int = 60
    fan_speed_pct: int = Field(100, ge=0, le=100)
    enabled: bool = True


class AtoDeviceConfig(BaseModel):
    power_on: bool = True
    enabled: bool = True
    max_run_sec: int = 45
    cooldown_sec: int = 120
    daily_ml_limit: int = 2500
    ml_per_minute: float = 120.0
    reservoir_alarm_pct: float = 15.0
    reservoir_capacity_l: float = 10.0
    salinity_lockout: bool = True
    salinity_rise_ppt: float = 0.3
    pause_on_feed: bool = True
    pause_on_maintenance: bool = True
    pause_on_emergency: bool = True


class LightsConfig(BaseModel):
    power_on: bool = True
    driver: Literal["schedule", "radion_ble", "mock"] = "radion_ble"
    model: Literal["XR15", "XR30", "G5", "G6", "other"] = "XR15"
    ble_address: str = "AA:BB:CC:DD:EE:01"
    schedule_on: str = "09:00"
    schedule_off: str = "21:00"
    intensity_pct: int = Field(80, ge=0, le=100)
    feed_dim_pct: int = Field(20, ge=0, le=100)
    apply_feed_dim: bool = True
    emergency_off: bool = True
    emergency_dim_pct: int = Field(0, ge=0, le=100)
    moon_mode: bool = False
    moon_pct: int = Field(5, ge=0, le=100)


class DeviceConfig(BaseModel):
    id: str
    kind: DeviceKind
    label: str
    role: str = ""  # hub control slot: return_pump, wavemaker, heater, …
    enabled: bool = True
    driver: DeviceDriver = DeviceDriver.MOCK
    notes: str = ""
    connection: ConnectionConfig = Field(default_factory=ConnectionConfig)
    pump: Optional[PumpConfig] = None
    wavemaker: Optional[WavemakerConfig] = None
    doser: Optional[DoserConfig] = None
    skimmer: Optional[SkimmerConfig] = None
    heater: Optional[HeaterConfig] = None
    cooler: Optional[CoolerConfig] = None
    ato: Optional[AtoDeviceConfig] = None
    lights: Optional[LightsConfig] = None


class DeviceRuntime(BaseModel):
    id: str
    online: bool = False
    power_on: bool = False
    speed_pct: Optional[int] = None
    mode: Optional[str] = None
    last_error: str = ""
    last_seen: Optional[datetime] = None
    detail: dict[str, Any] = Field(default_factory=dict)


class DeviceSnapshot(BaseModel):
    config: DeviceConfig
    runtime: DeviceRuntime


class DeviceCatalogItem(BaseModel):
    kind: DeviceKind
    role: str
    label: str
    description: str
    default_driver: DeviceDriver = DeviceDriver.MOCK


class DevicesFile(BaseModel):
    version: int = 1
    devices: list[DeviceConfig]


KIND_META: dict[DeviceKind, dict[str, str]] = {
    DeviceKind.JEBAO_PUMP: {
        "role": "return_pump",
        "label": "Return pump",
        "description": "Jebao-style DC return pump — speed, feed/emergency pause (mock/tcp).",
    },
    DeviceKind.JEBAO_WAVEMAKER: {
        "role": "wavemaker",
        "label": "Wavemaker",
        "description": "Jebao-style wavemaker — wave modes, night speed, feed pause.",
    },
    DeviceKind.JEBAO_DOSER: {
        "role": "doser",
        "label": "Doser",
        "description": "Jebao-style multi-channel doser — Alk/Ca/Mg schedules.",
    },
    DeviceKind.SKIMMER: {
        "role": "skimmer",
        "label": "Skimmer",
        "description": "Protein skimmer with optional night-off window.",
    },
    DeviceKind.HEATER: {
        "role": "heater",
        "label": "Heater",
        "description": "Heater with failsafe and duty tracking (uses tank temp setpoint).",
    },
    DeviceKind.COOLER: {
        "role": "cooler",
        "label": "Cooler / fans",
        "description": "Fans or chiller assist above cooler setpoint.",
    },
    DeviceKind.ATO: {
        "role": "ato",
        "label": "Auto top-off",
        "description": "Auto top-off with daily limit, reservoir and salinity lockout.",
    },
    DeviceKind.LIGHTS: {
        "role": "lights",
        "label": "Lights",
        "description": "Radion-style lights (BLE mock) — schedule, feed dim, emergency dim.",
    },
}


def device_catalog() -> list[DeviceCatalogItem]:
    return [
        DeviceCatalogItem(
            kind=k,
            role=meta["role"],
            label=meta["label"],
            description=meta["description"],
        )
        for k, meta in KIND_META.items()
    ]


def default_devices() -> list[DeviceConfig]:
    """Fresh install starts empty — operator adds equipment in Settings."""
    return []


def build_device(
    kind: DeviceKind,
    *,
    device_id: str,
    label: Optional[str] = None,
    driver: DeviceDriver = DeviceDriver.MOCK,
    host: str = "192.168.1.50",
    port: int = 12416,
    notes: str = "",
) -> DeviceConfig:
    meta = KIND_META[kind]
    conn = ConnectionConfig(host=host, port=port)
    cfg = DeviceConfig(
        id=device_id,
        kind=kind,
        label=label or meta["label"],
        role=meta["role"],
        driver=driver,
        notes=notes,
        connection=conn,
    )
    if kind == DeviceKind.JEBAO_PUMP:
        cfg.pump = PumpConfig()
        cfg.notes = notes or "Jebao DC-style return (mock)."
    elif kind == DeviceKind.JEBAO_WAVEMAKER:
        cfg.wavemaker = WavemakerConfig()
        cfg.notes = notes or "Jebao MCP-style wavemaker (mock)."
    elif kind == DeviceKind.JEBAO_DOSER:
        cfg.doser = DoserConfig()
        cfg.notes = notes or "Jebao MD-style doser (mock)."
    elif kind == DeviceKind.SKIMMER:
        cfg.skimmer = SkimmerConfig()
    elif kind == DeviceKind.HEATER:
        cfg.heater = HeaterConfig()
    elif kind == DeviceKind.COOLER:
        cfg.cooler = CoolerConfig()
    elif kind == DeviceKind.ATO:
        cfg.ato = AtoDeviceConfig()
    elif kind == DeviceKind.LIGHTS:
        cfg.lights = LightsConfig()
        cfg.notes = notes or "Radion BLE mock — dim / feed / emergency from hub."
    return cfg
