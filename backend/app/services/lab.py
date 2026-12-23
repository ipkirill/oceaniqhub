from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.services.alarms import AlarmCondition, AlarmPriority


class LabScenario(BaseModel):
    id: str
    label: str
    description: str
    priority: AlarmPriority
    tag: str
    active: bool = False


class LabState(BaseModel):
    scenarios: list[LabScenario]
    leak: bool = False
    level: Optional[float] = None
    level_locked: bool = False
    ato_reservoir: Optional[float] = None
    ato_locked: bool = False
    temp_bias: float = 0.0
    forced_tags: list[str] = Field(default_factory=list)
    emergency: bool = False


# Catalog of raisable/clearable lab tests
LAB_CATALOG: list[dict[str, Any]] = [
    {
        "id": "leak",
        "label": "Water leak",
        "description": "Leak rope + emergency latch",
        "priority": AlarmPriority.E,
        "tag": "WATER_LEAK",
    },
    {
        "id": "sump_high",
        "label": "Sump HIGH",
        "description": "Float HIGH / sump overfill",
        "priority": AlarmPriority.A,
        "tag": "SUMP_HIGH",
    },
    {
        "id": "sump_low",
        "label": "Sump LOW",
        "description": "Float LOW / needs top-off",
        "priority": AlarmPriority.W,
        "tag": "SUMP_LOW",
    },
    {
        "id": "ato_empty",
        "label": "Top-off jug empty",
        "description": "Jug critically low",
        "priority": AlarmPriority.A,
        "tag": "ATO_RESERVOIR",
    },
    {
        "id": "overheat",
        "label": "Water overheat",
        "description": "Temp bias +3°C → critical",
        "priority": AlarmPriority.A,
        "tag": "WATER_TEMP",
    },
    {
        "id": "underheat",
        "label": "Water too cold",
        "description": "Temp bias −3°C → critical",
        "priority": AlarmPriority.A,
        "tag": "WATER_TEMP",
    },
    {
        "id": "ph_low",
        "label": "pH critical (forced)",
        "description": "Forced alarm without changing sensor",
        "priority": AlarmPriority.A,
        "tag": "PH",
    },
    {
        "id": "salinity_high",
        "label": "Salinity critical (forced)",
        "description": "Forced salinity alarm",
        "priority": AlarmPriority.A,
        "tag": "SALINITY",
    },
    {
        "id": "return_pump",
        "label": "Return pump fault (forced)",
        "description": "Forced return current anomaly",
        "priority": AlarmPriority.A,
        "tag": "RETURN_PUMP",
    },
    {
        "id": "ato_daily",
        "label": "Top-off daily limit (forced)",
        "description": "Forced daily volume limit",
        "priority": AlarmPriority.W,
        "tag": "ATO_DAILY_LIMIT",
    },
    {
        "id": "water_change",
        "label": "Water change due (forced)",
        "description": "Forced caution reminder",
        "priority": AlarmPriority.C,
        "tag": "WATER_CHANGE",
    },
    {
        "id": "test_e",
        "label": "TEST · Emergency",
        "description": "Synthetic E without sensors",
        "priority": AlarmPriority.E,
        "tag": "TEST_E",
    },
    {
        "id": "test_a",
        "label": "TEST · Alarm",
        "description": "Synthetic A without sensors",
        "priority": AlarmPriority.A,
        "tag": "TEST_A",
    },
    {
        "id": "test_w",
        "label": "TEST · Warning",
        "description": "Synthetic W without sensors",
        "priority": AlarmPriority.W,
        "tag": "TEST_W",
    },
]


def forced_condition_for(scenario_id: str) -> Optional[AlarmCondition]:
    """Conditions injected purely via force (no sensor path)."""
    meta = {s["id"]: s for s in LAB_CATALOG}.get(scenario_id)
    if not meta:
        return None
    mapping = {
        "ph_low": AlarmCondition(
            tag="PH",
            priority=AlarmPriority.A,
            code="sensor_critical",
            params={"sensor": "ph", "value": 7.2, "unit": "pH"},
            description="Lab force: pH critical",
        ),
        "salinity_high": AlarmCondition(
            tag="SALINITY",
            priority=AlarmPriority.A,
            code="sensor_critical",
            params={"sensor": "salinity", "value": 37.5, "unit": "ppt"},
            description="Lab force: salinity critical",
        ),
        "return_pump": AlarmCondition(
            tag="RETURN_PUMP",
            priority=AlarmPriority.A,
            code="return_current_anomaly",
            description="Lab force: return pump anomaly",
        ),
        "ato_daily": AlarmCondition(
            tag="ATO_DAILY_LIMIT",
            priority=AlarmPriority.W,
            code="ato_daily_limit",
            description="Lab force: top-off daily limit",
        ),
        "water_change": AlarmCondition(
            tag="WATER_CHANGE",
            priority=AlarmPriority.C,
            code="water_change_due",
            params={"days": 99},
            description="Lab force: water change due",
        ),
        "test_e": AlarmCondition(
            tag="TEST_E",
            priority=AlarmPriority.E,
            code="emergency",
            params={"reason": "lab_test"},
            description="Lab TEST emergency",
        ),
        "test_a": AlarmCondition(
            tag="TEST_A",
            priority=AlarmPriority.A,
            code="sensor_critical",
            params={"sensor": "lab", "value": 1, "unit": ""},
            description="Lab TEST alarm",
        ),
        "test_w": AlarmCondition(
            tag="TEST_W",
            priority=AlarmPriority.W,
            code="sensor_warn",
            params={"sensor": "lab", "value": 1, "unit": ""},
            description="Lab TEST warning",
        ),
    }
    return mapping.get(scenario_id)
