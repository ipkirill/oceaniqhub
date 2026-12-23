"""ADS1115 ADC — optional Adafruit CircuitPython stack; soft-fail off-Pi."""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.sensors.hw.config import AdsChannel, AdsConfig

logger = logging.getLogger("oceaniqhub.hardware.ads")


class Ads1115Reader:
    def __init__(self, cfg: AdsConfig) -> None:
        self.cfg = cfg
        self._ads: Any = None
        self._AnalogIn: Any = None
        self._channels: dict[int, Any] = {}
        self._error: Optional[str] = None
        self._backend = "stub"
        if not cfg.enabled:
            self._error = "ADS1115 disabled in hardware.json"
            return
        try:
            import board
            import busio
            import adafruit_ads1x15.ads1115 as ADS
            from adafruit_ads1x15.analog_in import AnalogIn

            i2c = busio.I2C(board.SCL, board.SDA)
            ads = ADS.ADS1115(i2c, address=cfg.i2c_address)
            # Map gain float → library constant when possible
            gain_map = {
                2 / 3: ADS.PGAIN_TWOTHIRDS,
                1.0: ADS.PGAIN_ONE,
                2.0: ADS.PGAIN_TWO,
                4.0: ADS.PGAIN_FOUR,
                8.0: ADS.PGAIN_EIGHT,
                16.0: ADS.PGAIN_SIXTEEN,
            }
            ads.gain = gain_map.get(cfg.gain, ADS.PGAIN_ONE)
            pin_map = {0: ADS.P0, 1: ADS.P1, 2: ADS.P2, 3: ADS.P3}
            self._ads = ads
            self._AnalogIn = AnalogIn
            self._pin_map = pin_map
            self._backend = "ads1115"
            logger.info("ADS1115 ready at %s", hex(cfg.i2c_address))
        except Exception as exc:
            self._error = f"ADS1115 unavailable: {exc}"
            logger.info(self._error)

    @property
    def backend_name(self) -> str:
        return self._backend

    @property
    def last_error(self) -> Optional[str]:
        return self._error

    def read_channel(self, ch: AdsChannel) -> tuple[Optional[float], Optional[float], Optional[str]]:
        """Return (engineering_value, volts, error)."""
        if not ch.enabled:
            return None, None, "channel disabled"
        if self._ads is None:
            return None, None, self._error or "ADS1115 not initialized"
        try:
            pin = self._pin_map[ch.channel]
            if ch.channel not in self._channels:
                self._channels[ch.channel] = self._AnalogIn(self._ads, pin)
            ain = self._channels[ch.channel]
            volts = float(ain.voltage)
            value = volts * ch.scale + ch.offset
            return value, volts, None
        except Exception as exc:
            return None, None, str(exc)
