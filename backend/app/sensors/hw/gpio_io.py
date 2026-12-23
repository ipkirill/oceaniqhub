"""Digital GPIO in/out — gpiozero on Pi, safe stub elsewhere."""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.sensors.hw.config import DigitalInput, DigitalOutput

logger = logging.getLogger("oceaniqhub.hardware.gpio")


class DigitalGpio:
    def __init__(self) -> None:
        self._backend = "stub"
        self._inputs: dict[str, tuple[Any, DigitalInput]] = {}
        self._outputs: dict[str, Any] = {}
        self._out_cfg: dict[str, DigitalOutput] = {}
        self._error: Optional[str] = None
        self._gpiozero: Any = None
        try:
            import gpiozero

            self._gpiozero = gpiozero
            self._backend = "gpiozero"
        except Exception as exc:
            self._error = f"gpiozero unavailable: {exc}"
            logger.info("GPIO stub active (%s)", self._error)

    @property
    def backend_name(self) -> str:
        return self._backend

    @property
    def last_error(self) -> Optional[str]:
        return self._error

    def setup_input(self, name: str, cfg: DigitalInput) -> None:
        if not cfg.enabled or self._gpiozero is None:
            return
        try:
            # DigitalInputDevice.value is 1 when active per active_state
            active_state = True if cfg.active_high else False
            pull = True if cfg.pull_up else None
            din = self._gpiozero.DigitalInputDevice(
                cfg.pin,
                pull_up=pull,
                active_state=active_state,
            )
            self._inputs[name] = (din, cfg)
        except Exception as exc:
            self._error = f"input {name} GPIO{cfg.pin}: {exc}"
            logger.warning(self._error)

    def setup_output(self, name: str, cfg: DigitalOutput) -> None:
        self._out_cfg[name] = cfg
        if not cfg.enabled or self._gpiozero is None:
            return
        try:
            out = self._gpiozero.DigitalOutputDevice(
                cfg.pin,
                active_high=not cfg.active_low,
                initial_value=False if cfg.initial_off else True,
            )
            self._outputs[name] = out
        except Exception as exc:
            self._error = f"output {name} GPIO{cfg.pin}: {exc}"
            logger.warning(self._error)

    def read_active(self, name: str) -> tuple[Optional[bool], Optional[str]]:
        pair = self._inputs.get(name)
        if pair is None:
            if self._backend == "stub":
                return None, self._error or "GPIO stub (not on Pi)"
            return None, f"input {name} not configured"
        din, _cfg = pair
        try:
            return bool(din.is_active), None
        except Exception as exc:
            return None, str(exc)

    def set_output(self, name: str, on: bool) -> Optional[str]:
        cfg = self._out_cfg.get(name)
        if cfg is None or not cfg.enabled:
            return f"relay {name} not configured"
        out = self._outputs.get(name)
        if out is None:
            return self._error or "GPIO stub — relay not driven"
        try:
            if on:
                out.on()
            else:
                out.off()
            return None
        except Exception as exc:
            return str(exc)

    def close(self) -> None:
        for din, _ in self._inputs.values():
            try:
                din.close()
            except Exception:
                pass
        for out in self._outputs.values():
            try:
                out.close()
            except Exception:
                pass
        self._inputs.clear()
        self._outputs.clear()
