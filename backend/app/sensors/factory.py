from app.core.config import Settings
from app.sensors.base import SensorBackend
from app.sensors.hardware import HardwareSensorBackend
from app.sensors.mock import MockSensorBackend


def create_sensor_backend(settings: Settings) -> SensorBackend:
    if settings.sensor_backend == "hardware":
        return HardwareSensorBackend(settings)
    return MockSensorBackend(settings)