from __future__ import annotations

import json
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT

WATER_CHANGES_PATH = ROOT / "config" / "water_changes.json"


class WaterChangeEntry(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    done_on: date = Field(default_factory=date.today)
    pct: float = Field(10.0, ge=0.1, le=100.0)
    volume_l: float = Field(ge=0.0)
    salt_g: float = Field(ge=0.0)
    note: str = ""


class WaterChangeCreate(BaseModel):
    done_on: Optional[date] = None
    pct: float = Field(10.0, ge=0.1, le=100.0)
    volume_l: Optional[float] = None
    salt_g: Optional[float] = None
    note: str = ""
    tank_volume_l: Optional[float] = None
    salt_g_per_l: Optional[float] = None


class WaterChangeFile(BaseModel):
    version: int = 1
    entries: list[WaterChangeEntry] = Field(default_factory=list)


def compute_change(
    *,
    tank_volume_l: float,
    pct: float,
    salt_g_per_l: float,
) -> tuple[float, float]:
    volume_l = round(max(0.0, tank_volume_l) * max(0.0, pct) / 100.0, 2)
    salt_g = round(volume_l * max(0.0, salt_g_per_l), 1)
    return volume_l, salt_g


def _save(entries: list[WaterChangeEntry]) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = WaterChangeFile(entries=sorted(entries, key=lambda e: e.done_on, reverse=True))
    write_config(
        WATER_CHANGES_PATH,
        payload.model_dump(mode="json"),
        category=PersistCategory.LOG,
        kind="water_changes",
    )


def _load() -> list[WaterChangeEntry]:
    if not WATER_CHANGES_PATH.exists():
        _save([])
        return []
    try:
        raw = json.loads(WATER_CHANGES_PATH.read_text(encoding="utf-8"))
        file = WaterChangeFile.model_validate(raw)
        return sorted(file.entries, key=lambda e: e.done_on, reverse=True)
    except Exception:
        return []


class WaterChangeRegistry:
    def __init__(self) -> None:
        self._entries = _load()

    def list(self, days: Optional[int] = None) -> list[WaterChangeEntry]:
        rows = list(self._entries)
        if days is not None and days > 0:
            from datetime import timedelta

            cutoff = date.today() - timedelta(days=days)
            rows = [e for e in rows if e.done_on >= cutoff]
        return rows

    def add(
        self,
        body: WaterChangeCreate,
        *,
        tank_volume_l: float,
        salt_g_per_l: float,
    ) -> WaterChangeEntry:
        pct = float(body.pct)
        vol = body.volume_l
        salt = body.salt_g
        if vol is None or salt is None:
            calc_vol, calc_salt = compute_change(
                tank_volume_l=body.tank_volume_l if body.tank_volume_l is not None else tank_volume_l,
                pct=pct,
                salt_g_per_l=body.salt_g_per_l if body.salt_g_per_l is not None else salt_g_per_l,
            )
            if vol is None:
                vol = calc_vol
            if salt is None:
                salt = calc_salt
        entry = WaterChangeEntry(
            done_on=body.done_on or date.today(),
            pct=pct,
            volume_l=float(vol),
            salt_g=float(salt),
            note=body.note or "",
        )
        self._entries.append(entry)
        self._entries.sort(key=lambda e: e.done_on, reverse=True)
        _save(self._entries)
        return entry

    def delete(self, entry_id: str) -> None:
        before = len(self._entries)
        self._entries = [e for e in self._entries if e.id != entry_id]
        if len(self._entries) == before:
            raise KeyError(entry_id)
        _save(self._entries)
