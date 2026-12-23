from __future__ import annotations

import json
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT

PARAMS_PATH = ROOT / "config" / "tank_params.json"


class TankParameters(BaseModel):
    """Real control setpoints you can implement on Pi + relays/Jebao."""

    # Dashboard identity (editable in Settings)
    hero_title: str = "Reef 120L"
    aquarium_description: str = (
        "Морской рифовый аквариум 120 л — SPS/LPS, самп, стабильная солёность и температура."
    )
    system_description: str = (
        "OceaniqHub следит за датчиками, safety-сценариями и оборудованием; позже — Raspberry Pi + Jebao/Radion."
    )
    tank_volume_l: int = 120

    # Temperature
    target_temp_c: float = 25.5
    temp_hysteresis_c: float = 0.3
    temp_alarm_low_c: float = 24.0
    temp_alarm_high_c: float = 27.5
    cooler_on_above_c: float = 26.8

    # Chemistry targets / alarms
    target_salinity_ppt: float = 35.0
    salinity_alarm_low_ppt: float = 34.2
    salinity_alarm_high_ppt: float = 35.8
    ph_alarm_low: float = 7.8
    ph_alarm_high: float = 8.5
    orp_alarm_low_mv: float = 250.0
    orp_alarm_high_mv: float = 450.0

    # ATO safety (critical for ready-made ATO under hub supervision)
    ato_enabled: bool = True
    ato_max_run_sec: int = 45
    ato_daily_ml_limit: int = 2500
    ato_ml_per_minute: float = 120.0
    ato_reservoir_alarm_pct: float = 15.0

    # Lighting schedule (Radion override / relay later)
    lights_on: str = "09:00"
    lights_off: str = "21:00"

    # Skimmer
    skimmer_night_off: bool = True
    skimmer_off_start: str = "22:30"
    skimmer_off_end: str = "08:00"

    # Modes
    feed_duration_min: int = 15
    maintenance_pumps_off: bool = True

    # Manual chemistry (latest from test log / Settings override)
    alk_dkh: Optional[float] = 8.5
    ca_ppm: Optional[float] = 430.0
    mg_ppm: Optional[float] = 1350.0
    no3_ppm: Optional[float] = None
    po4_ppm: Optional[float] = None
    chemistry_tested_on: Optional[date] = Field(default_factory=lambda: date.today())

    # Husbandry
    last_water_change_on: Optional[date] = Field(default_factory=lambda: date.today())
    water_change_interval_days: int = 14
    last_water_change_pct: float = 10.0
    salt_g_per_l: float = 35.0

    def lights_should_be_on(self, now: datetime | None = None) -> bool:
        now = now or datetime.now().astimezone()
        return _in_window(now.time(), self.lights_on, self.lights_off)

    def skimmer_should_be_on(self, now: datetime | None = None) -> bool:
        if not self.skimmer_night_off:
            return True
        now = now or datetime.now().astimezone()
        # Night-off window means skimmer OFF inside that window
        return not _in_window(now.time(), self.skimmer_off_start, self.skimmer_off_end)


def _parse_hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(hour=int(h), minute=int(m))


def _in_window(now_t: time, start_s: str, end_s: str) -> bool:
    start = _parse_hhmm(start_s)
    end = _parse_hhmm(end_s)
    if start <= end:
        return start <= now_t < end
    # wraps midnight
    return now_t >= start or now_t < end


def load_parameters() -> TankParameters:
    if PARAMS_PATH.exists():
        try:
            return TankParameters.model_validate_json(PARAMS_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    params = TankParameters()
    save_parameters(params)
    return params


def save_parameters(params: TankParameters) -> None:
    from app.services.persist import PersistCategory, write_config

    write_config(
        PARAMS_PATH,
        params.model_dump(mode="json"),
        category=PersistCategory.ESSENTIAL,
        kind="tank_params",
    )
