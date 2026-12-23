from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.core.config import ROOT

TEST_LOG_PATH = ROOT / "config" / "test_log.json"

MetricKey = Literal["alk_dkh", "ca_ppm", "mg_ppm", "no3_ppm", "po4_ppm"]

METRIC_KEYS: tuple[MetricKey, ...] = ("alk_dkh", "ca_ppm", "mg_ppm", "no3_ppm", "po4_ppm")

METRIC_META: dict[MetricKey, dict[str, Any]] = {
    "alk_dkh": {"series": "alk", "label": "Alk", "unit": "dKH", "threshold": 0.3},
    "ca_ppm": {"series": "ca", "label": "Ca", "unit": "ppm", "threshold": 15.0},
    "mg_ppm": {"series": "mg", "label": "Mg", "unit": "ppm", "threshold": 30.0},
    "no3_ppm": {"series": "no3", "label": "NO₃", "unit": "ppm", "threshold": 2.0},
    "po4_ppm": {"series": "po4", "label": "PO₄", "unit": "ppm", "threshold": 0.02},
}


class TestEntry(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    tested_on: date = Field(default_factory=date.today)
    alk_dkh: Optional[float] = None
    ca_ppm: Optional[float] = None
    mg_ppm: Optional[float] = None
    no3_ppm: Optional[float] = None
    po4_ppm: Optional[float] = None
    note: str = ""

    @model_validator(mode="after")
    def _at_least_one_metric(self) -> "TestEntry":
        if all(getattr(self, k) is None for k in METRIC_KEYS):
            raise ValueError("At least one measurement required")
        return self


class TestEntryCreate(BaseModel):
    tested_on: Optional[date] = None
    alk_dkh: Optional[float] = None
    ca_ppm: Optional[float] = None
    mg_ppm: Optional[float] = None
    no3_ppm: Optional[float] = None
    po4_ppm: Optional[float] = None
    note: str = ""

    @model_validator(mode="after")
    def _at_least_one_metric(self) -> "TestEntryCreate":
        if all(getattr(self, k) is None for k in METRIC_KEYS):
            raise ValueError("At least one measurement required")
        return self


class TestEntryUpdate(BaseModel):
    tested_on: Optional[date] = None
    alk_dkh: Optional[float] = None
    ca_ppm: Optional[float] = None
    mg_ppm: Optional[float] = None
    no3_ppm: Optional[float] = None
    po4_ppm: Optional[float] = None
    note: Optional[str] = None


class TrendPoint(BaseModel):
    date: date
    value: float


class DriftHint(BaseModel):
    metric: str
    delta: float
    unit: str
    hint: str  # stable | up | down
    label: str


class TrendsSnapshot(BaseModel):
    window_days: int
    series: dict[str, list[TrendPoint]]
    drift: list[DriftHint]


class TestLogFile(BaseModel):
    version: int = 1
    entries: list[TestEntry] = Field(default_factory=list)


def _save(entries: list[TestEntry]) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = TestLogFile(entries=sorted(entries, key=lambda e: e.tested_on, reverse=True))
    write_config(
        TEST_LOG_PATH,
        payload.model_dump(mode="json"),
        category=PersistCategory.LOG,
        kind="test_log",
    )


def _load() -> list[TestEntry]:
    if not TEST_LOG_PATH.exists():
        _save([])
        return []
    try:
        raw = json.loads(TEST_LOG_PATH.read_text(encoding="utf-8"))
        file = TestLogFile.model_validate(raw)
        return sorted(file.entries, key=lambda e: e.tested_on, reverse=True)
    except Exception:
        return []


class TestLogRegistry:
    def __init__(self) -> None:
        self._entries = _load()

    def list(self, days: Optional[int] = None) -> list[TestEntry]:
        rows = list(self._entries)
        if days is not None and days > 0:
            cutoff = date.today() - timedelta(days=days)
            rows = [e for e in rows if e.tested_on >= cutoff]
        return rows

    def get(self, entry_id: str) -> TestEntry:
        for e in self._entries:
            if e.id == entry_id:
                return e
        raise KeyError(entry_id)

    def latest(self) -> Optional[TestEntry]:
        return self._entries[0] if self._entries else None

    def add(self, body: TestEntryCreate) -> TestEntry:
        entry = TestEntry(
            tested_on=body.tested_on or date.today(),
            alk_dkh=body.alk_dkh,
            ca_ppm=body.ca_ppm,
            mg_ppm=body.mg_ppm,
            no3_ppm=body.no3_ppm,
            po4_ppm=body.po4_ppm,
            note=body.note or "",
        )
        self._entries.append(entry)
        self._entries.sort(key=lambda e: e.tested_on, reverse=True)
        _save(self._entries)
        return entry

    def update(self, entry_id: str, patch: TestEntryUpdate) -> TestEntry:
        idx = next((i for i, e in enumerate(self._entries) if e.id == entry_id), None)
        if idx is None:
            raise KeyError(entry_id)
        data = self._entries[idx].model_dump()
        for k, v in patch.model_dump(exclude_unset=True).items():
            data[k] = v
        updated = TestEntry.model_validate(data)
        self._entries[idx] = updated
        self._entries.sort(key=lambda e: e.tested_on, reverse=True)
        _save(self._entries)
        return updated

    def delete(self, entry_id: str) -> None:
        before = len(self._entries)
        self._entries = [e for e in self._entries if e.id != entry_id]
        if len(self._entries) == before:
            raise KeyError(entry_id)
        _save(self._entries)

    def trends(self, window_days: int = 30) -> TrendsSnapshot:
        window_days = 90 if window_days >= 90 else 30
        cutoff = date.today() - timedelta(days=window_days)
        rows = sorted(
            [e for e in self._entries if e.tested_on >= cutoff],
            key=lambda e: e.tested_on,
        )
        series: dict[str, list[TrendPoint]] = {meta["series"]: [] for meta in METRIC_META.values()}
        for e in rows:
            for key, meta in METRIC_META.items():
                val = getattr(e, key)
                if val is not None:
                    series[meta["series"]].append(TrendPoint(date=e.tested_on, value=float(val)))
        return TrendsSnapshot(
            window_days=window_days,
            series=series,
            drift=self.drift_hints(),
        )

    def drift_hints(self) -> list[DriftHint]:
        """Weekly delta: last value vs nearest value ~7 days earlier (look back 14d)."""
        today = date.today()
        lookback = today - timedelta(days=14)
        rows = sorted(
            [e for e in self._entries if e.tested_on >= lookback],
            key=lambda e: e.tested_on,
        )
        hints: list[DriftHint] = []
        for key, meta in METRIC_META.items():
            points = [(e.tested_on, float(getattr(e, key))) for e in rows if getattr(e, key) is not None]
            if len(points) < 2:
                continue
            latest_d, latest_v = points[-1]
            target = latest_d - timedelta(days=7)
            older = points[:-1]
            older.sort(key=lambda p: abs((p[0] - target).days))
            base_d, base_v = older[0]
            if (latest_d - base_d).days < 3:
                continue
            delta = round(latest_v - base_v, 3)
            thr = float(meta["threshold"])
            if abs(delta) < thr:
                hint = "stable"
            elif delta > 0:
                hint = "up"
            else:
                hint = "down"
            hints.append(
                DriftHint(
                    metric=meta["series"],
                    delta=delta,
                    unit=meta["unit"],
                    hint=hint,
                    label=meta["label"],
                )
            )
        return hints

    def params_patch_from_latest(self) -> dict[str, Any]:
        """Latest non-null value per metric + chemistry_tested_on from newest entry."""
        if not self._entries:
            return {}
        patch: dict[str, Any] = {"chemistry_tested_on": self._entries[0].tested_on}
        for key in METRIC_KEYS:
            for e in self._entries:  # already newest-first
                val = getattr(e, key)
                if val is not None:
                    patch[key] = val
                    break
        return patch
