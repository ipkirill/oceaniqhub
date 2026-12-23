"""Hardware pin / channel map for Raspberry Pi backend."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT, Settings

logger = logging.getLogger("oceaniqhub.hardware")

DEFAULT_PATH = ROOT / "config" / "hardware.json"


class DigitalInput(BaseModel):
    """BCM GPIO digital input."""

    pin: int
    active_high: bool = True  # True = HIGH means active (wet / float tripped)
    pull_up: bool = True
    enabled: bool = True


class DigitalOutput(BaseModel):
    """BCM GPIO digital output (relay)."""

    pin: int
    active_low: bool = True  # most relay boards energize on LOW
    enabled: bool = True
    initial_off: bool = True


class OneWireProbe(BaseModel):
    """DS18B20 on 1-Wire bus. Empty rom = first sensor found."""

    rom: str = ""
    enabled: bool = True


class AdsChannel(BaseModel):
    """ADS1115 single-ended channel → engineering units: value = volts * scale + offset."""

    channel: int = Field(ge=0, le=3)
    scale: float = 1.0
    offset: float = 0.0
    enabled: bool = True


class AdsConfig(BaseModel):
    enabled: bool = True
    i2c_address: int = 0x48
    # Gain: ±4.096 V full scale is typical for 0–3.3/5 V probe boards
    gain: float = 1.0  # Adafruit ADS.PGAIN_ONE ≈ 1
    ph: AdsChannel = Field(default_factory=lambda: AdsChannel(channel=0, scale=3.5, offset=0.0))
    orp: AdsChannel = Field(default_factory=lambda: AdsChannel(channel=1, scale=1000.0, offset=0.0))
    # EC board often outputs voltage proportional to µS/cm
    conductivity: AdsChannel = Field(
        default_factory=lambda: AdsChannel(channel=2, scale=20000.0, offset=0.0)
    )


class HardwareMap(BaseModel):
    """Default first-BOM map — edit config/hardware.json on the Pi."""

    version: int = 1
    notes: str = "OceaniqHub Pi I/O map — BCM pin numbers"

    water_temp: OneWireProbe = Field(default_factory=OneWireProbe)
    cabinet_temp: OneWireProbe = Field(
        default_factory=lambda: OneWireProbe(enabled=False)
    )

    leak: DigitalInput = Field(default_factory=lambda: DigitalInput(pin=17, active_high=True))
    float_low: DigitalInput = Field(default_factory=lambda: DigitalInput(pin=27, active_high=True))
    float_high: DigitalInput = Field(default_factory=lambda: DigitalInput(pin=22, active_high=True))

    ads: AdsConfig = Field(default_factory=AdsConfig)

    relays: dict[str, DigitalOutput] = Field(
        default_factory=lambda: {
            "heater": DigitalOutput(pin=5),
            "cooler": DigitalOutput(pin=6),
            "ato": DigitalOutput(pin=13),
        }
    )

    # Rough seawater µS/cm → ppt (matches mock helper)
    conductivity_to_ppt: float = 1520.0


def default_hardware_map() -> HardwareMap:
    return HardwareMap()


def hardware_config_path(settings: Settings) -> Path:
    raw = (settings.hardware_config or "").strip()
    if raw:
        p = Path(raw)
        return p if p.is_absolute() else ROOT / p
    return DEFAULT_PATH


def load_hardware_map(settings: Settings) -> HardwareMap:
    path = hardware_config_path(settings)
    if not path.exists():
        cfg = default_hardware_map()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                cfg.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
            )
            logger.info("Wrote default hardware map to %s", path)
        except OSError as exc:
            logger.warning("Could not write default hardware map: %s", exc)
        return cfg
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return HardwareMap.model_validate(data)
    except Exception as exc:
        logger.error("Failed to load %s (%s) — using defaults", path, exc)
        return default_hardware_map()


def hardware_map_summary(cfg: HardwareMap) -> dict:
    """JSON-safe summary for /api/hardware."""
    return {
        "water_temp": {"rom": cfg.water_temp.rom or "auto", "enabled": cfg.water_temp.enabled},
        "cabinet_temp": {
            "rom": cfg.cabinet_temp.rom or "auto",
            "enabled": cfg.cabinet_temp.enabled,
        },
        "leak": {"pin": cfg.leak.pin, "enabled": cfg.leak.enabled},
        "float_low": {"pin": cfg.float_low.pin, "enabled": cfg.float_low.enabled},
        "float_high": {"pin": cfg.float_high.pin, "enabled": cfg.float_high.enabled},
        "ads": {
            "enabled": cfg.ads.enabled,
            "address": hex(cfg.ads.i2c_address),
            "ph_ch": cfg.ads.ph.channel if cfg.ads.ph.enabled else None,
            "orp_ch": cfg.ads.orp.channel if cfg.ads.orp.enabled else None,
            "ec_ch": cfg.ads.conductivity.channel if cfg.ads.conductivity.enabled else None,
        },
        "relays": {
            name: {"pin": out.pin, "enabled": out.enabled, "active_low": out.active_low}
            for name, out in cfg.relays.items()
        },
    }
