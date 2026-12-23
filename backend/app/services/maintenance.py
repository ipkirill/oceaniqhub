from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT

MAINTENANCE_PATH = ROOT / "config" / "maintenance.json"

DEFAULTS: list[dict[str, Any]] = [
    {"id": "filter_socks", "label": "Filter socks", "interval_days": 14},
    {"id": "glass", "label": "Glass clean", "interval_days": 7},
    {"id": "sump_check", "label": "Sump check", "interval_days": 30},
]


class MaintenanceTask(BaseModel):
    id: str
    label: str
    interval_days: int = Field(7, ge=1, le=3650)
    last_done_on: Optional[date] = Field(default_factory=date.today)


class MaintenanceSnapshot(BaseModel):
    id: str
    label: str
    interval_days: int
    last_done_on: Optional[date] = None
    days_since: Optional[int] = None
    days_until_due: Optional[int] = None
    due: bool = False


class MaintenanceUpdate(BaseModel):
    label: Optional[str] = None
    interval_days: Optional[int] = Field(default=None, ge=1, le=3650)
    last_done_on: Optional[date] = None


class MaintenanceFile(BaseModel):
    version: int = 1
    tasks: list[MaintenanceTask] = Field(default_factory=list)


def _save(tasks: list[MaintenanceTask]) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = MaintenanceFile(tasks=tasks)
    write_config(
        MAINTENANCE_PATH,
        payload.model_dump(mode="json"),
        category=PersistCategory.LOG,
        kind="maintenance",
    )


def _default_tasks() -> list[MaintenanceTask]:
    today = date.today()
    return [
        MaintenanceTask(
            id=d["id"],
            label=d["label"],
            interval_days=d["interval_days"],
            last_done_on=today,
        )
        for d in DEFAULTS
    ]


def _load() -> list[MaintenanceTask]:
    if not MAINTENANCE_PATH.exists():
        tasks = _default_tasks()
        _save(tasks)
        return tasks
    try:
        raw = json.loads(MAINTENANCE_PATH.read_text(encoding="utf-8"))
        file = MaintenanceFile.model_validate(raw)
        by_id = {t.id: t for t in file.tasks}
        merged: list[MaintenanceTask] = []
        dirty = False
        for d in DEFAULTS:
            if d["id"] in by_id:
                merged.append(by_id[d["id"]])
            else:
                dirty = True
                merged.append(
                    MaintenanceTask(
                        id=d["id"],
                        label=d["label"],
                        interval_days=d["interval_days"],
                        last_done_on=date.today(),
                    )
                )
        # keep any custom extras
        known = {d["id"] for d in DEFAULTS}
        for t in file.tasks:
            if t.id not in known:
                merged.append(t)
        if dirty or len(merged) != len(file.tasks):
            _save(merged)
        return merged
    except Exception:
        tasks = _default_tasks()
        _save(tasks)
        return tasks


def _snapshot(task: MaintenanceTask) -> MaintenanceSnapshot:
    days_since = None
    days_until = None
    due = False
    if task.last_done_on:
        days_since = (date.today() - task.last_done_on).days
        days_until = task.interval_days - days_since
        due = days_since >= task.interval_days
    else:
        due = True
    return MaintenanceSnapshot(
        id=task.id,
        label=task.label,
        interval_days=task.interval_days,
        last_done_on=task.last_done_on,
        days_since=days_since,
        days_until_due=days_until,
        due=due,
    )


class MaintenanceRegistry:
    def __init__(self) -> None:
        self._tasks = _load()

    def list(self) -> list[MaintenanceSnapshot]:
        return [_snapshot(t) for t in self._tasks]

    def get(self, task_id: str) -> MaintenanceSnapshot:
        for t in self._tasks:
            if t.id == task_id:
                return _snapshot(t)
        raise KeyError(task_id)

    def mark_done(self, task_id: str, on: Optional[date] = None) -> MaintenanceSnapshot:
        for t in self._tasks:
            if t.id == task_id:
                t.last_done_on = on or date.today()
                _save(self._tasks)
                return _snapshot(t)
        raise KeyError(task_id)

    def update(self, task_id: str, patch: MaintenanceUpdate) -> MaintenanceSnapshot:
        for t in self._tasks:
            if t.id == task_id:
                data = t.model_dump()
                for k, v in patch.model_dump(exclude_unset=True).items():
                    data[k] = v
                updated = MaintenanceTask.model_validate(data)
                idx = self._tasks.index(t)
                self._tasks[idx] = updated
                _save(self._tasks)
                return _snapshot(updated)
        raise KeyError(task_id)

    def alarm_conditions(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for snap in self.list():
            if not snap.due:
                continue
            out.append(
                {
                    "tag": f"MAINT_{snap.id.upper()}",
                    "code": "maintenance_due",
                    "params": {
                        "task": snap.label,
                        "days": snap.days_since if snap.days_since is not None else 0,
                        "interval": snap.interval_days,
                    },
                    "description": f"Maintenance due: {snap.label}",
                }
            )
        return out
