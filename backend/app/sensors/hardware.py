"""Pi GPIO / I2C / 1-Wire sensor backend.

Prefer importing HardwareSensorBackend from app.sensors.hw; this module
re-exports for factory compatibility.
"""

from app.sensors.hw.backend import HardwareSensorBackend

__all__ = ["HardwareSensorBackend"]
