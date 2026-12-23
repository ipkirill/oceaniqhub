from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, time
from typing import Any, Optional


def parse_hhmm(value: str) -> Optional[time]:
    try:
        parts = value.strip().split(":")
        return time(hour=int(parts[0]), minute=int(parts[1]))
    except Exception:
        return None


def dose_tag(channel_id: str) -> str:
    return f"DOSE_{channel_id.upper()}"


@dataclass
class DoseQueueItem:
    channel_id: str
    ml: float
    due_at: datetime
    duration_sec: float
    fire_key: str = ""
    manual: bool = False


@dataclass
class DoseActive:
    channel_id: str
    ml: float
    ends_at: datetime
    device_id: str
    fire_key: str = ""
    manual: bool = False


@dataclass
class DosingState:
    fired: set[str] = field(default_factory=set)
    queue: list[DoseQueueItem] = field(default_factory=list)
    active: Optional[DoseActive] = None
    empty_skip: set[str] = field(default_factory=set)  # channel ids skipped for empty today
    day: Optional[date] = None

    def roll_day(self, day: date) -> None:
        if self.day != day:
            self.day = day
            self.fired.clear()
            self.empty_skip.clear()
