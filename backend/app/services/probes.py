from __future__ import annotations

import json
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT

PROBES_PATH = ROOT / "config" / "probes.json"

ProbeId = Literal["ph", "conductivity", "orp"]


class ProbeCalStatus(str, Enum):
    UNKNOWN = "unknown"
    OK = "ok"
    DUE_SOON = "due_soon"
    OVERDUE = "overdue"


class ProbeRecord(BaseModel):
    id: ProbeId
    label: str
    last_calibrated_on: Optional[date] = None
    interval_days: int = Field(30, ge=1, le=3650)
    installed_on: Optional[date] = None
    expected_life_days: int = Field(365, ge=1, le=3650)
    notes: str = ""


class ProbeSnapshot(BaseModel):
    id: ProbeId
    label: str
    last_calibrated_on: Optional[date] = None
    interval_days: int
    installed_on: Optional[date] = None
    expected_life_days: int
    notes: str = ""
    days_since_cal: Optional[int] = None
    days_installed: Optional[int] = None
    cal_status: ProbeCalStatus = ProbeCalStatus.UNKNOWN
    aging: bool = False
    sensor_id: str  # maps to hub sensor reading id


class ProbesFile(BaseModel):
    version: int = 1
    probes: list[ProbeRecord]


DEFAULTS: dict[str, dict[str, Any]] = {
    "ph": {
        "label": "pH",
        "interval_days": 30,
        "expected_life_days": 365,
        "sensor_id": "ph",
    },
    "conductivity": {
        "label": "EC / conductivity",
        "interval_days": 60,
        "expected_life_days": 730,
        "sensor_id": "conductivity",
    },
    "orp": {
        "label": "ORP",
        "interval_days": 45,
        "expected_life_days": 365,
        "sensor_id": "orp",
    },
}

ALARM_TAGS: dict[str, str] = {
    "ph": "PROBE_PH",
    "conductivity": "PROBE_EC",
    "orp": "PROBE_ORP",
}


def default_probes() -> list[ProbeRecord]:
    today = date.today()
    return [
        ProbeRecord(
            id=pid,  # type: ignore[arg-type]
            label=meta["label"],
            last_calibrated_on=today,
            interval_days=meta["interval_days"],
            installed_on=today,
            expected_life_days=meta["expected_life_days"],
        )
        for pid, meta in DEFAULTS.items()
    ]


def load_probes() -> list[ProbeRecord]:
    if not PROBES_PATH.exists():
        probes = default_probes()
        save_probes(probes)
        return probes
    try:
        raw = json.loads(PROBES_PATH.read_text(encoding="utf-8"))
        file = ProbesFile.model_validate(raw)
        by_id = {p.id: p for p in file.probes}
        # Ensure all known probes exist
        merged: list[ProbeRecord] = []
        dirty = False
        for pid, meta in DEFAULTS.items():
            if pid in by_id:
                merged.append(by_id[pid])
            else:
                today = date.today()
                merged.append(
                    ProbeRecord(
                        id=pid,  # type: ignore[arg-type]
                        label=meta["label"],
                        last_calibrated_on=today,
                        interval_days=meta["interval_days"],
                        installed_on=today,
                        expected_life_days=meta["expected_life_days"],
                    )
                )
                dirty = True
        if dirty or len(merged) != len(file.probes):
            save_probes(merged)
        return merged
    except Exception:
        probes = default_probes()
        save_probes(probes)
        return probes


def save_probes(probes: list[ProbeRecord]) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = ProbesFile(probes=probes).model_dump(mode="json")
    write_config(PROBES_PATH, payload, category=PersistCategory.ESSENTIAL, kind="probes")


def _cal_status(rec: ProbeRecord, today: date) -> tuple[ProbeCalStatus, Optional[int]]:
    if rec.last_calibrated_on is None:
        return ProbeCalStatus.OVERDUE, None
    days = (today - rec.last_calibrated_on).days
    if days < 0:
        days = 0
    if days >= rec.interval_days:
        return ProbeCalStatus.OVERDUE, days
    if days >= int(rec.interval_days * 0.8):
        return ProbeCalStatus.DUE_SOON, days
    return ProbeCalStatus.OK, days


def derive_snapshot(rec: ProbeRecord, today: date | None = None) -> ProbeSnapshot:
    today = today or date.today()
    cal_status, days_since = _cal_status(rec, today)
    days_installed: Optional[int] = None
    aging = False
    if rec.installed_on is not None:
        days_installed = max(0, (today - rec.installed_on).days)
        aging = days_installed >= rec.expected_life_days
    meta = DEFAULTS[rec.id]
    return ProbeSnapshot(
        id=rec.id,
        label=rec.label,
        last_calibrated_on=rec.last_calibrated_on,
        interval_days=rec.interval_days,
        installed_on=rec.installed_on,
        expected_life_days=rec.expected_life_days,
        notes=rec.notes,
        days_since_cal=days_since,
        days_installed=days_installed,
        cal_status=cal_status,
        aging=aging,
        sensor_id=meta["sensor_id"],
    )


class ProbeRegistry:
    """Persisted probe calibration + aging state."""

    def __init__(self) -> None:
        self._probes: dict[str, ProbeRecord] = {p.id: p for p in load_probes()}

    def list(self) -> list[ProbeSnapshot]:
        today = date.today()
        return [derive_snapshot(p, today) for p in self._probes.values()]

    def get(self, probe_id: str) -> ProbeSnapshot:
        rec = self._probes.get(probe_id)
        if not rec:
            raise KeyError(probe_id)
        return derive_snapshot(rec)

    def update(self, probe_id: str, patch: dict[str, Any]) -> ProbeSnapshot:
        rec = self._probes.get(probe_id)
        if not rec:
            raise KeyError(probe_id)
        data = rec.model_dump(mode="json")
        allowed = {
            "last_calibrated_on",
            "interval_days",
            "installed_on",
            "expected_life_days",
            "notes",
            "label",
        }
        for k, v in patch.items():
            if k not in allowed:
                continue
            data[k] = v
        updated = ProbeRecord.model_validate(data)
        self._probes[probe_id] = updated
        save_probes(list(self._probes.values()))
        return derive_snapshot(updated)

    def mark_calibrated(
        self,
        probe_id: str,
        *,
        on: Optional[date] = None,
        notes: Optional[str] = None,
    ) -> ProbeSnapshot:
        rec = self._probes.get(probe_id)
        if not rec:
            raise KeyError(probe_id)
        on = on or date.today()
        patch: dict[str, Any] = {"last_calibrated_on": on}
        if notes is not None:
            patch["notes"] = notes
        return self.update(probe_id, patch)

    def alarm_conditions(self) -> list[dict[str, Any]]:
        """Lightweight condition dicts for hub alarm engine."""
        out: list[dict[str, Any]] = []
        for snap in self.list():
            tag = ALARM_TAGS[snap.id]
            if snap.aging:
                out.append(
                    {
                        "tag": tag,
                        "code": "probe_aging",
                        "params": {
                            "probe": snap.id,
                            "days": snap.days_installed or 0,
                            "life": snap.expected_life_days,
                        },
                        "description": f"{snap.label} probe aging ({snap.days_installed}d / {snap.expected_life_days}d)",
                    }
                )
            elif snap.cal_status == ProbeCalStatus.OVERDUE:
                days = snap.days_since_cal
                if days is None:
                    out.append(
                        {
                            "tag": tag,
                            "code": "probe_never_cal",
                            "params": {"probe": snap.id, "interval": snap.interval_days},
                            "description": f"{snap.label} never calibrated",
                        }
                    )
                else:
                    out.append(
                        {
                            "tag": tag,
                            "code": "probe_cal_due",
                            "params": {
                                "probe": snap.id,
                                "days": days,
                                "interval": snap.interval_days,
                            },
                            "description": f"{snap.label} calibration due ({days}d / {snap.interval_days}d)",
                        }
                    )
        return out
