from abc import ABC, abstractmethod
from typing import Any, Optional

from app.sensors.models import SensorReading


class SensorBackend(ABC):
    @abstractmethod
    async def read_all(self) -> list[SensorReading]:
        raise NotImplementedError

    async def startup(self) -> None:
        return None

    async def shutdown(self) -> None:
        return None

    def health(self) -> Optional[dict[str, Any]]:
        """Optional backend diagnostics for /api/hardware."""
        return None
