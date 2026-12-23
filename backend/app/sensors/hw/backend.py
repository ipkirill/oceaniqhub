"""Hardware sensor + relay backend for Raspberry Pi."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.config import Settings
from app.core.parameters import TankParameters
from app.sensors.base import SensorBackend
from app.sensors.hw.ads1115 import Ads1115Reader
from app.sensors.hw.config import (
    HardwareMap,
    hardware_config_path,
    hardware_map_summary,
    load_hardware_map,
)
from app.sensors.hw.gpio_io import DigitalGpio
from app.sensors.hw.w1 import list_w1_roms, read_ds18b20_c
from app.sensors.models import SensorGroup, SensorKind, SensorReading, SensorStatus

logger = logging.getLogger("oceaniqhub.hardware")


def _status(value: float, lo: float | None, hi: float | None) -> SensorStatus:
    if lo is None and hi is None:
        return SensorStatus.OK
    if lo is not None and value < lo:
        return SensorStatus.CRITICAL if value < lo - (abs(lo) * 0.02 + 0.2) else SensorStatus.WARN
    if hi is not None and value > hi:
        return SensorStatus.CRITICAL if value > hi + (abs(hi) * 0.02 + 0.2) else SensorStatus.WARN
    return SensorStatus.OK


def ppt_to_sg(ppt: float) -> float:
    return 1.0 + ppt * 0.00076


class HardwareSensorBackend(SensorBackend):
    """Reads Pi I/O; missing sensors report offline without crashing the hub."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.map: HardwareMap = load_hardware_map(settings)
        self._params: TankParameters = TankParameters()
        self._gpio = DigitalGpio()
        self._ads = Ads1115Reader(self.map.ads)
        self._channel_errors: dict[str, str] = {}
        self._relay_errors: dict[str, str] = {}
        self._started = False

    def bind_parameters(self, params: TankParameters) -> None:
        self._params = params

    async def startup(self) -> None:
        if self._started:
            return
        m = self.map
        self._gpio.setup_input("leak", m.leak)
        self._gpio.setup_input("float_low", m.float_low)
        self._gpio.setup_input("float_high", m.float_high)
        for name, out in m.relays.items():
            self._gpio.setup_output(name, out)
        self._started = True
        logger.info(
            "Hardware backend started (gpio=%s ads=%s w1=%s)",
            self._gpio.backend_name,
            self._ads.backend_name,
            list_w1_roms() or "none",
        )

    async def shutdown(self) -> None:
        # Fail-safe: drop relays
        for name in list(self.map.relays.keys()):
            err = self._gpio.set_output(name, False)
            if err:
                self._relay_errors[name] = err
        self._gpio.close()
        self._started = False

    def apply_relay(self, role: str, on: bool) -> None:
        """Drive heater/cooler/ato relay by role name."""
        key = role.strip().lower()
        if key not in self.map.relays:
            return
        err = self._gpio.set_output(key, on)
        if err:
            self._relay_errors[key] = err
            logger.warning("Relay %s → %s failed: %s", key, on, err)
        else:
            self._relay_errors.pop(key, None)

    def health(self) -> dict[str, Any]:
        return {
            "backend": "hardware",
            "gpio": self._gpio.backend_name,
            "gpio_error": self._gpio.last_error,
            "ads": self._ads.backend_name,
            "ads_error": self._ads.last_error,
            "w1_roms": list_w1_roms(),
            "channel_errors": dict(self._channel_errors),
            "relay_errors": dict(self._relay_errors),
            "map": hardware_map_summary(self.map),
            "path": str(hardware_config_path(self.settings)),
        }

    def _offline(
        self,
        sid: str,
        kind: SensorKind,
        label: str,
        unit: str,
        group: SensorGroup,
        now: datetime,
        err: str,
        lo: float | None = None,
        hi: float | None = None,
    ) -> SensorReading:
        self._channel_errors[sid] = err
        return SensorReading(
            id=sid,
            kind=kind,
            label=label,
            value=0.0,
            unit=unit,
            status=SensorStatus.OFFLINE,
            timestamp=now,
            group=group,
            min_safe=lo,
            max_safe=hi,
            meta={"error": err},
        )

    def _ok_reading(
        self,
        sid: str,
        kind: SensorKind,
        label: str,
        value: float,
        unit: str,
        group: SensorGroup,
        now: datetime,
        status: SensorStatus,
        lo: float | None = None,
        hi: float | None = None,
        meta: Optional[dict[str, Any]] = None,
        precision: int = 2,
    ) -> SensorReading:
        self._channel_errors.pop(sid, None)
        return SensorReading(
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
            meta=meta or {},
        )

    async def read_all(self) -> list[SensorReading]:
        if not self._started:
            await self.startup()
        now = datetime.now(timezone.utc)
        params = self._params
        out: list[SensorReading] = []

        # --- temperatures ---
        if self.map.water_temp.enabled:
            temp, err = read_ds18b20_c(self.map.water_temp.rom)
            if temp is None:
                out.append(
                    self._offline(
                        "water_temp",
                        SensorKind.TEMPERATURE,
                        "Water temperature",
                        "°C",
                        SensorGroup.WATER,
                        now,
                        err or "read failed",
                        params.temp_alarm_low_c,
                        params.temp_alarm_high_c,
                    )
                )
            else:
                out.append(
                    self._ok_reading(
                        "water_temp",
                        SensorKind.TEMPERATURE,
                        "Water temperature",
                        temp,
                        "°C",
                        SensorGroup.WATER,
                        now,
                        _status(temp, params.temp_alarm_low_c, params.temp_alarm_high_c),
                        params.temp_alarm_low_c,
                        params.temp_alarm_high_c,
                    )
                )
        else:
            out.append(
                self._offline(
                    "water_temp",
                    SensorKind.TEMPERATURE,
                    "Water temperature",
                    "°C",
                    SensorGroup.WATER,
                    now,
                    "disabled in hardware.json",
                    params.temp_alarm_low_c,
                    params.temp_alarm_high_c,
                )
            )

        if self.map.cabinet_temp.enabled:
            cab, err = read_ds18b20_c(self.map.cabinet_temp.rom)
            if cab is None:
                out.append(
                    self._offline(
                        "cabinet_temp",
                        SensorKind.CABINET_TEMP,
                        "Cabinet temperature",
                        "°C",
                        SensorGroup.CLIMATE,
                        now,
                        err or "read failed",
                        15.0,
                        40.0,
                    )
                )
            else:
                out.append(
                    self._ok_reading(
                        "cabinet_temp",
                        SensorKind.CABINET_TEMP,
                        "Cabinet temperature",
                        cab,
                        "°C",
                        SensorGroup.CLIMATE,
                        now,
                        _status(cab, 15.0, 40.0),
                        15.0,
                        40.0,
                    )
                )
        else:
            out.append(
                self._offline(
                    "cabinet_temp",
                    SensorKind.CABINET_TEMP,
                    "Cabinet temperature",
                    "°C",
                    SensorGroup.CLIMATE,
                    now,
                    "disabled in hardware.json",
                    15.0,
                    40.0,
                )
            )

        # --- ADS chemistry ---
        ph_v: Optional[float] = None
        ph_val, ph_v, ph_err = self._ads.read_channel(self.map.ads.ph)
        if ph_val is None:
            out.append(
                self._offline(
                    "ph",
                    SensorKind.PH,
                    "pH",
                    "pH",
                    SensorGroup.WATER,
                    now,
                    ph_err or "offline",
                    params.ph_alarm_low,
                    params.ph_alarm_high,
                )
            )
        else:
            out.append(
                self._ok_reading(
                    "ph",
                    SensorKind.PH,
                    "pH",
                    ph_val,
                    "pH",
                    SensorGroup.WATER,
                    now,
                    _status(ph_val, params.ph_alarm_low, params.ph_alarm_high),
                    params.ph_alarm_low,
                    params.ph_alarm_high,
                    meta={"volts": round(ph_v, 4) if ph_v is not None else None},
                )
            )

        orp_val, orp_v, orp_err = self._ads.read_channel(self.map.ads.orp)
        if orp_val is None:
            out.append(
                self._offline(
                    "orp",
                    SensorKind.ORP,
                    "ORP",
                    "mV",
                    SensorGroup.WATER,
                    now,
                    orp_err or "offline",
                    params.orp_alarm_low_mv,
                    params.orp_alarm_high_mv,
                )
            )
        else:
            out.append(
                self._ok_reading(
                    "orp",
                    SensorKind.ORP,
                    "ORP",
                    orp_val,
                    "mV",
                    SensorGroup.WATER,
                    now,
                    _status(orp_val, params.orp_alarm_low_mv, params.orp_alarm_high_mv),
                    params.orp_alarm_low_mv,
                    params.orp_alarm_high_mv,
                    meta={"volts": round(orp_v, 4) if orp_v is not None else None},
                    precision=1,
                )
            )

        ec_val, ec_v, ec_err = self._ads.read_channel(self.map.ads.conductivity)
        if ec_val is None:
            for sid, kind, label, unit in (
                ("conductivity", SensorKind.CONDUCTIVITY, "Conductivity", "µS/cm"),
                ("salinity", SensorKind.SALINITY, "Salinity", "ppt"),
                ("sg", SensorKind.SPECIFIC_GRAVITY, "Specific gravity", "SG"),
            ):
                lo = hi = None
                if sid == "salinity":
                    lo, hi = params.salinity_alarm_low_ppt, params.salinity_alarm_high_ppt
                elif sid == "conductivity":
                    lo = params.salinity_alarm_low_ppt * self.map.conductivity_to_ppt
                    hi = params.salinity_alarm_high_ppt * self.map.conductivity_to_ppt
                elif sid == "sg":
                    lo, hi = ppt_to_sg(params.salinity_alarm_low_ppt), ppt_to_sg(
                        params.salinity_alarm_high_ppt
                    )
                out.append(
                    self._offline(
                        sid, kind, label, unit, SensorGroup.WATER, now, ec_err or "offline", lo, hi
                    )
                )
        else:
            ppt = ec_val / self.map.conductivity_to_ppt if self.map.conductivity_to_ppt else 0.0
            sg = ppt_to_sg(ppt)
            out.append(
                self._ok_reading(
                    "conductivity",
                    SensorKind.CONDUCTIVITY,
                    "Conductivity",
                    ec_val,
                    "µS/cm",
                    SensorGroup.WATER,
                    now,
                    _status(
                        ec_val,
                        params.salinity_alarm_low_ppt * self.map.conductivity_to_ppt,
                        params.salinity_alarm_high_ppt * self.map.conductivity_to_ppt,
                    ),
                    params.salinity_alarm_low_ppt * self.map.conductivity_to_ppt,
                    params.salinity_alarm_high_ppt * self.map.conductivity_to_ppt,
                    meta={"volts": round(ec_v, 4) if ec_v is not None else None},
                    precision=0,
                )
            )
            out.append(
                self._ok_reading(
                    "salinity",
                    SensorKind.SALINITY,
                    "Salinity",
                    ppt,
                    "ppt",
                    SensorGroup.WATER,
                    now,
                    _status(ppt, params.salinity_alarm_low_ppt, params.salinity_alarm_high_ppt),
                    params.salinity_alarm_low_ppt,
                    params.salinity_alarm_high_ppt,
                )
            )
            out.append(
                self._ok_reading(
                    "sg",
                    SensorKind.SPECIFIC_GRAVITY,
                    "Specific gravity",
                    sg,
                    "SG",
                    SensorGroup.WATER,
                    now,
                    _status(
                        sg,
                        ppt_to_sg(params.salinity_alarm_low_ppt),
                        ppt_to_sg(params.salinity_alarm_high_ppt),
                    ),
                    ppt_to_sg(params.salinity_alarm_low_ppt),
                    ppt_to_sg(params.salinity_alarm_high_ppt),
                    precision=3,
                )
            )

        # --- digital safety ---
        leak_active, leak_err = self._gpio.read_active("leak")
        if leak_active is None:
            out.append(
                self._offline(
                    "leak", SensorKind.LEAK, "Leak sensor", "bool", SensorGroup.SAFETY, now, leak_err or "offline"
                )
            )
        else:
            out.append(
                self._ok_reading(
                    "leak",
                    SensorKind.LEAK,
                    "Leak sensor",
                    1.0 if leak_active else 0.0,
                    "bool",
                    SensorGroup.SAFETY,
                    now,
                    SensorStatus.CRITICAL if leak_active else SensorStatus.OK,
                    None,
                    0.5,
                    precision=0,
                )
            )

        float_low, fl_err = self._gpio.read_active("float_low")
        float_high, fh_err = self._gpio.read_active("float_high")

        if float_low is None:
            out.append(
                self._offline(
                    "float_low",
                    SensorKind.FLOAT_LOW,
                    "Sump float LOW",
                    "bool",
                    SensorGroup.SAFETY,
                    now,
                    fl_err or "offline",
                )
            )
        else:
            out.append(
                self._ok_reading(
                    "float_low",
                    SensorKind.FLOAT_LOW,
                    "Sump float LOW",
                    1.0 if float_low else 0.0,
                    "bool",
                    SensorGroup.SAFETY,
                    now,
                    SensorStatus.WARN if float_low else SensorStatus.OK,
                    precision=0,
                )
            )

        if float_high is None:
            out.append(
                self._offline(
                    "float_high",
                    SensorKind.FLOAT_HIGH,
                    "Sump float HIGH",
                    "bool",
                    SensorGroup.SAFETY,
                    now,
                    fh_err or "offline",
                )
            )
        else:
            out.append(
                self._ok_reading(
                    "float_high",
                    SensorKind.FLOAT_HIGH,
                    "Sump float HIGH",
                    1.0 if float_high else 0.0,
                    "bool",
                    SensorGroup.SAFETY,
                    now,
                    SensorStatus.WARN if float_high else SensorStatus.OK,
                    precision=0,
                )
            )

        # Derive sump level band from floats when continuous sensor absent
        if float_low is not None and float_high is not None:
            if float_high:
                level = 92.0
            elif float_low:
                level = 48.0
            else:
                level = 72.0
            out.append(
                self._ok_reading(
                    "water_level",
                    SensorKind.WATER_LEVEL,
                    "Sump level",
                    level,
                    "%",
                    SensorGroup.SAFETY,
                    now,
                    _status(level, 40.0, 95.0),
                    40.0,
                    95.0,
                    meta={"derived_from": "floats"},
                    precision=0,
                )
            )
        else:
            out.append(
                self._offline(
                    "water_level",
                    SensorKind.WATER_LEVEL,
                    "Sump level",
                    "%",
                    SensorGroup.SAFETY,
                    now,
                    "floats offline — cannot derive level",
                    40.0,
                    95.0,
                )
            )

        # Unwired channels stay offline (hooks for later)
        for sid, kind, label, unit, group, lo, hi in (
            (
                "ato_reservoir",
                SensorKind.ATO_RESERVOIR,
                "Top-off jug",
                "%",
                SensorGroup.SAFETY,
                params.ato_reservoir_alarm_pct,
                100.0,
            ),
            ("air_temp", SensorKind.AIR_TEMP, "Room temperature", "°C", SensorGroup.CLIMATE, 18.0, 30.0),
            ("air_humidity", SensorKind.AIR_HUMIDITY, "Room humidity", "%", SensorGroup.CLIMATE, 30.0, 70.0),
            ("pressure", SensorKind.PRESSURE, "Barometric pressure", "hPa", SensorGroup.CLIMATE, 980.0, 1040.0),
            ("return_current", SensorKind.RETURN_CURRENT, "Return pump current", "A", SensorGroup.POWER, 0.2, 2.5),
            ("system_power", SensorKind.SYSTEM_POWER, "System power", "W", SensorGroup.POWER, 20.0, 400.0),
        ):
            out.append(
                self._offline(
                    sid,
                    kind,
                    label,
                    unit,
                    group,
                    now,
                    "not wired in this hardware map",
                    lo,
                    hi,
                )
            )

        return out
