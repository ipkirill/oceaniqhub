from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


RadionScene = Literal["off", "schedule", "feed", "moon", "emergency", "manual"]


class RadionState(BaseModel):
    online: bool = False
    applied_pct: int = Field(0, ge=0, le=100)
    target_pct: int = Field(0, ge=0, le=100)
    scene: RadionScene = "off"
    ble_address: str = ""
    model: str = "XR15"
    last_error: str = ""
    last_seen: Optional[datetime] = None
    bridge: str = "radion_mock"


class RadionBridge(ABC):
    """EcoTech Radion control surface — mock now, real BLE later on Pi."""

    @abstractmethod
    def connect(self, ble_address: str, model: str = "XR15") -> RadionState: ...

    @abstractmethod
    def disconnect(self) -> RadionState: ...

    @abstractmethod
    def set_output(self, pct: int, scene: RadionScene) -> RadionState: ...

    @abstractmethod
    def simulate_offline(self, reason: str = "Simulated offline") -> RadionState: ...

    @abstractmethod
    def simulate_online(self) -> RadionState: ...

    @abstractmethod
    def snapshot(self) -> RadionState: ...


class MockRadionBridge(RadionBridge):
    """In-process stand-in for Mobius / Radion BLE GATT."""

    def __init__(self, ble_address: str = "AA:BB:CC:DD:EE:01", model: str = "XR15") -> None:
        self._state = RadionState(
            online=True,
            ble_address=ble_address,
            model=model,
            last_seen=datetime.now(timezone.utc),
        )
        self._hold: Optional[tuple[int, RadionScene]] = None

    def connect(self, ble_address: str, model: str = "XR15") -> RadionState:
        self._state.ble_address = ble_address
        self._state.model = model
        self._state.online = True
        self._state.last_error = ""
        self._state.last_seen = datetime.now(timezone.utc)
        return self.snapshot()

    def disconnect(self) -> RadionState:
        self._state.online = False
        self._state.last_error = "Disconnected"
        return self.snapshot()

    def set_output(self, pct: int, scene: RadionScene) -> RadionState:
        pct = max(0, min(100, int(pct)))
        self._state.target_pct = pct
        if not self._state.online:
            self._state.last_error = self._state.last_error or "Not connected"
            return self.snapshot()
        self._state.applied_pct = pct
        if pct <= 0 and scene in ("off", "schedule"):
            self._state.scene = "off"
        elif pct <= 0 and scene == "emergency":
            self._state.scene = "emergency"
        else:
            self._state.scene = scene
        self._state.last_error = ""
        self._state.last_seen = datetime.now(timezone.utc)
        return self.snapshot()

    def hold(self, pct: int, scene: RadionScene) -> RadionState:
        """Sticky operator override until clear_hold or hub emergency/feed."""
        self._hold = (max(0, min(100, int(pct))), scene)
        return self.set_output(pct, scene)

    def clear_hold(self) -> None:
        self._hold = None

    def pop_hold(self) -> Optional[tuple[int, RadionScene]]:
        return self._hold

    def simulate_offline(self, reason: str = "Simulated offline") -> RadionState:
        self._state.online = False
        self._state.last_error = reason
        return self.snapshot()

    def simulate_online(self) -> RadionState:
        self._state.online = True
        self._state.last_error = ""
        self._state.last_seen = datetime.now(timezone.utc)
        return self.snapshot()

    def snapshot(self) -> RadionState:
        return self._state.model_copy(deep=True)

    def detail(self) -> dict[str, Any]:
        s = self.snapshot()
        data = s.model_dump(mode="json")
        if self._hold:
            data["hold"] = True
            data["hold_scene"] = self._hold[1]
            data["hold_pct"] = self._hold[0]
        return data
