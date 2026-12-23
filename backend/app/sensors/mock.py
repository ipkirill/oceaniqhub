from __future__ import annotations

import math
import random
from datetime import datetime, timezone

from app.core.config import Settings
from app.core.parameters import TankParameters
from app.sensors.base import SensorBackend
from app.sensors.models import SensorGroup, SensorKind, SensorReading, SensorStatus


def _status(value: float, lo: float | None, hi: float | None) -> SensorStatus:
    if lo is None and hi is None:
        return SensorStatus.OK
    if lo is not None and value < lo:
        return SensorStatus.CRITICAL if value < lo - (abs(lo) * 0.02 + 0.2) else SensorStatus.WARN
    if hi is not None and value > hi:
        return SensorStatus.CRITICAL if value > hi + (abs(hi) * 0.02 + 0.2) else SensorStatus.WARN
    return SensorStatus.OK


def ppt_to_conductivity(ppt: float) -> float:
    # Rough seawater approximation around 25C for mock/UI (µS/cm)
    return ppt * 1520.0


def ppt_to_sg(ppt: float) -> float:
    # Approximate SG at ~25C
    return 1.0 + ppt * 0.00076


class MockSensorBackend(SensorBackend):
    """Generates realistic reef-tank readings for local UI development."""

    # Float hysteresis (classic reed switch behaviour)
    FLOAT_LOW_ON = 58.0
    FLOAT_LOW_OFF = 66.0
    FLOAT_HIGH_ON = 86.0
    FLOAT_HIGH_OFF = 80.0

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._t0 = datetime.now(timezone.utc).timestamp()
        self._leak = False
        self._level = 72.0
        self._ato_reservoir = 68.0
        self._temp_bias = 0.0
        self._level_locked = False
        self._ato_locked = False
        self._params: TankParameters | None = None
        self._return_on = True
        self._ato_running = False
        self._float_low = False
        self._float_high = False

    def bind_parameters(self, params: TankParameters) -> None:
        self._params = params

    def inject_leak(self, active: bool) -> None:
        self._leak = active

    def set_level(self, percent: float, *, lock: bool = True) -> None:
        self._level = max(0.0, min(100.0, percent))
        self._level_locked = lock
        self._sync_floats()

    def set_ato_reservoir(self, percent: float, *, lock: bool = True) -> None:
        self._ato_reservoir = max(0.0, min(100.0, percent))
        self._ato_locked = lock

    def set_temp_bias(self, delta_c: float) -> None:
        self._temp_bias = delta_c

    def set_return_on(self, on: bool) -> None:
        self._return_on = on

    def set_ato_running(self, on: bool) -> None:
        """Hub ATO pump state — when on, mock sump level rises."""
        self._ato_running = on

    def reset_lab_injects(self) -> None:
        self._leak = False
        self._level = 72.0
        self._ato_reservoir = 68.0
        self._temp_bias = 0.0
        self._level_locked = False
        self._ato_locked = False
        self._ato_running = False
        self._sync_floats()

    def lab_snapshot(self) -> dict:
        return {
            "leak": self._leak,
            "level": self._level,
            "level_locked": self._level_locked,
            "ato_reservoir": self._ato_reservoir,
            "ato_locked": self._ato_locked,
            "ato_running": self._ato_running,
            "temp_bias": self._temp_bias,
        }

    def _sync_floats(self) -> None:
        """Hysteresis so the low float does not chatter around the trip point."""
        if self._float_low:
            if self._level >= self.FLOAT_LOW_OFF:
                self._float_low = False
        elif self._level < self.FLOAT_LOW_ON:
            self._float_low = True

        if self._float_high:
            if self._level <= self.FLOAT_HIGH_OFF:
                self._float_high = False
        elif self._level > self.FLOAT_HIGH_ON:
            self._float_high = True

    async def read_all(self) -> list[SensorReading]:
        now = datetime.now(timezone.utc)
        elapsed = now.timestamp() - self._t0
        noise = 1.0 if self.settings.mock_noise else 0.0
        params = self._params or TankParameters()

        water_temp = (
            25.4
            + 0.35 * math.sin(elapsed / 1800)
            + self._temp_bias
            + random.uniform(-0.05, 0.05) * noise
        )
        ph = 8.15 + 0.08 * math.sin(elapsed / 2400 + 1.2) + random.uniform(-0.01, 0.01) * noise
        salinity = 35.1 + 0.05 * math.sin(elapsed / 5000) + random.uniform(-0.02, 0.02) * noise
        orp = 340 + 12 * math.sin(elapsed / 3200 + 0.4) + random.uniform(-2, 2) * noise
        air_temp = 24.2 + 0.6 * math.sin(elapsed / 2000) + random.uniform(-0.1, 0.1) * noise
        humidity = 58 + 4 * math.sin(elapsed / 2800) + random.uniform(-0.5, 0.5) * noise
        cabinet = 27.5 + 0.8 * math.sin(elapsed / 1600) + random.uniform(-0.1, 0.1) * noise
        pressure = 1013 + 3 * math.sin(elapsed / 4000) + random.uniform(-0.4, 0.4) * noise

        # Evaporation (mild) + ATO fill when hub pump is on (or backup if float low)
        if not self._level_locked:
            self._level = max(
                42.0,
                min(92.0, self._level + random.uniform(-0.06, 0.015) * noise),
            )
            if self._ato_running and not self._leak:
                # ~1.5 % / tick while ATO runs (~ every 2s → realistic refill)
                self._level = min(80.0, self._level + 1.5)
                if not self._ato_locked:
                    self._ato_reservoir = max(0.0, self._ato_reservoir - 0.45)
            elif self._float_low and params.ato_enabled and not self._leak:
                # Backup auto-top-off if hub ATO is blocked / missing
                self._level = min(76.0, self._level + 1.1)
                if not self._ato_locked:
                    self._ato_reservoir = max(0.0, self._ato_reservoir - 0.3)

        self._sync_floats()
        float_low = self._float_low
        float_high = self._float_high

        conductivity = ppt_to_conductivity(salinity)
        sg = ppt_to_sg(salinity)

        return_current = (0.0 if not self._return_on else 1.35 + random.uniform(-0.05, 0.05) * noise)
        # Rough household estimate: return + skimmer + lights + misc
        system_power = (0 if not self._return_on else 48) + 22 + 65 + random.uniform(-3, 3) * noise

        specs: list[tuple] = [
            ("water_temp", SensorKind.TEMPERATURE, "Water temperature", water_temp, "°C",
             params.temp_alarm_low_c, params.temp_alarm_high_c, SensorGroup.WATER),
            ("ph", SensorKind.PH, "pH", ph, "pH", params.ph_alarm_low, params.ph_alarm_high, SensorGroup.WATER),
            ("salinity", SensorKind.SALINITY, "Salinity", salinity, "ppt",
             params.salinity_alarm_low_ppt, params.salinity_alarm_high_ppt, SensorGroup.WATER),
            ("conductivity", SensorKind.CONDUCTIVITY, "Conductivity", conductivity, "µS/cm",
             ppt_to_conductivity(params.salinity_alarm_low_ppt),
             ppt_to_conductivity(params.salinity_alarm_high_ppt), SensorGroup.WATER),
            ("sg", SensorKind.SPECIFIC_GRAVITY, "Specific gravity", sg, "SG",
             ppt_to_sg(params.salinity_alarm_low_ppt), ppt_to_sg(params.salinity_alarm_high_ppt), SensorGroup.WATER),
            ("orp", SensorKind.ORP, "ORP", orp, "mV", params.orp_alarm_low_mv, params.orp_alarm_high_mv, SensorGroup.WATER),
            ("water_level", SensorKind.WATER_LEVEL, "Sump level", self._level, "%", 40.0, 95.0, SensorGroup.SAFETY),
            ("float_low", SensorKind.FLOAT_LOW, "Sump float LOW", 1.0 if float_low else 0.0, "bool", None, None, SensorGroup.SAFETY),
            ("float_high", SensorKind.FLOAT_HIGH, "Sump float HIGH", 1.0 if float_high else 0.0, "bool", None, None, SensorGroup.SAFETY),
            ("ato_reservoir", SensorKind.ATO_RESERVOIR, "Top-off jug", self._ato_reservoir, "%",
             params.ato_reservoir_alarm_pct, 100.0, SensorGroup.SAFETY),
            ("leak", SensorKind.LEAK, "Leak sensor", 1.0 if self._leak else 0.0, "bool", None, 0.5, SensorGroup.SAFETY),
            ("air_temp", SensorKind.AIR_TEMP, "Room temperature", air_temp, "°C", 18.0, 30.0, SensorGroup.CLIMATE),
            ("air_humidity", SensorKind.AIR_HUMIDITY, "Room humidity", humidity, "%", 30.0, 70.0, SensorGroup.CLIMATE),
            ("cabinet_temp", SensorKind.CABINET_TEMP, "Cabinet temperature", cabinet, "°C", 15.0, 40.0, SensorGroup.CLIMATE),
            ("pressure", SensorKind.PRESSURE, "Barometric pressure", pressure, "hPa", 980.0, 1040.0, SensorGroup.CLIMATE),
            ("return_current", SensorKind.RETURN_CURRENT, "Return pump current", return_current, "A", 0.2, 2.5, SensorGroup.POWER),
            ("system_power", SensorKind.SYSTEM_POWER, "System power", system_power, "W", 20.0, 400.0, SensorGroup.POWER),
        ]

        readings: list[SensorReading] = []
        for sid, kind, label, value, unit, lo, hi, group in specs:
            if kind == SensorKind.LEAK:
                status = SensorStatus.CRITICAL if self._leak else SensorStatus.OK
                value = 1.0 if self._leak else 0.0
            elif kind in {SensorKind.FLOAT_LOW, SensorKind.FLOAT_HIGH}:
                active = value >= 1
                if kind == SensorKind.FLOAT_HIGH and active:
                    status = SensorStatus.WARN
                elif kind == SensorKind.FLOAT_LOW and active:
                    status = SensorStatus.WARN
                else:
                    status = SensorStatus.OK
            elif kind == SensorKind.ATO_RESERVOIR:
                status = SensorStatus.CRITICAL if value <= params.ato_reservoir_alarm_pct else (
                    SensorStatus.WARN if value <= params.ato_reservoir_alarm_pct * 2 else SensorStatus.OK
                )
            elif kind == SensorKind.RETURN_CURRENT and self._return_on and value < 0.25:
                status = SensorStatus.CRITICAL
            else:
                status = _status(value, lo, hi)

            precision = 3 if unit == "SG" else (2 if unit not in {"bool", "%", "W"} else (0 if unit in {"bool", "%", "W"} else 2))
            readings.append(
                SensorReading(
                    id=sid,
                    kind=kind,
                    label=label,
                    value=round(float(value), precision),
                    unit=unit,
                    status=status,
                    timestamp=now,
                    group=group,
                    min_safe=lo,
                    max_safe=hi,
                )
            )
        return readings
