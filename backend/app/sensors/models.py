from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.core.parameters import TankParameters
from app.devices.models import DeviceSnapshot
from app.services.alarms import AlarmRecord, AlarmSnapshot
from app.services.journal import JournalEvent
from app.services.probes import ProbeSnapshot


class SensorKind(str, Enum):
    TEMPERATURE = "temperature"
    PH = "ph"
    SALINITY = "salinity"
    CONDUCTIVITY = "conductivity"
    SPECIFIC_GRAVITY = "specific_gravity"
    ORP = "orp"
    WATER_LEVEL = "water_level"
    ATO_RESERVOIR = "ato_reservoir"
    FLOAT_LOW = "float_low"
    FLOAT_HIGH = "float_high"
    LEAK = "leak"
    AIR_TEMP = "air_temp"
    AIR_HUMIDITY = "air_humidity"
    CABINET_TEMP = "cabinet_temp"
    PRESSURE = "pressure"
    RETURN_CURRENT = "return_current"
    SYSTEM_POWER = "system_power"


class SensorStatus(str, Enum):
    OK = "ok"
    WARN = "warn"
    CRITICAL = "critical"
    OFFLINE = "offline"


class SensorGroup(str, Enum):
    WATER = "water"
    SAFETY = "safety"
    CLIMATE = "climate"
    POWER = "power"


class SensorReading(BaseModel):
    id: str
    kind: SensorKind
    label: str
    value: float
    unit: str
    status: SensorStatus
    timestamp: datetime
    group: SensorGroup = SensorGroup.WATER
    min_safe: Optional[float] = None
    max_safe: Optional[float] = None
    meta: dict[str, Any] = Field(default_factory=dict)


class HistoryPoint(BaseModel):
    timestamp: datetime
    value: float


class SensorHistory(BaseModel):
    id: str
    points: list[HistoryPoint]


class ActuatorState(BaseModel):
    id: str
    label: str
    kind: str
    on: bool
    controllable: bool = True
    auto: bool = False
    note: str = ""


class DerivedMetric(BaseModel):
    id: str
    label: str = ""
    value: float | str
    unit: str = ""
    hint: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class OperatingMode(str, Enum):
    NORMAL = "normal"
    FEED = "feed"
    MAINTENANCE = "maintenance"
    EMERGENCY = "emergency"


class ModeState(BaseModel):
    mode: OperatingMode = OperatingMode.NORMAL
    feed_remaining_sec: int = 0
    reason: str = ""
    feed_preset: Optional[str] = None
    feed_note: Optional[str] = None


class SceneSnapshot(BaseModel):
    id: Optional[str] = None
    label: str = ""
    until: Optional[datetime] = None
    remaining_sec: int = 0


class SystemSnapshot(BaseModel):
    tank_name: str
    tank_volume_l: int
    environment: str
    sensor_backend: str
    mqtt_enabled: bool
    timestamp: datetime
    sensors: list[SensorReading]
    actuators: list[ActuatorState]
    alarms: list[AlarmRecord]
    alarm_panel: AlarmSnapshot
    journal: list[JournalEvent] = Field(default_factory=list)
    devices: list[DeviceSnapshot] = Field(default_factory=list)
    probes: list[ProbeSnapshot] = Field(default_factory=list)
    parameters: TankParameters
    derived: list[DerivedMetric]
    mode: ModeState
    scene: SceneSnapshot = Field(default_factory=SceneSnapshot)
