from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT

FEED_LOG_PATH = ROOT / "config" / "feed_log.json"

FeedPresetId = Literal["quick", "normal", "long", "custom"]

PRESET_MINUTES: dict[str, Optional[int]] = {
    "quick": 5,
    "normal": None,  # use feed_duration_min
    "long": 30,
}


class FeedSession(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    preset: str = "normal"
    minutes: float = 15.0
    ended_at: Optional[datetime] = None
    note: str = ""
    food_landed_at: Optional[datetime] = None
    food_note: str = ""


class FeedStartRequest(BaseModel):
    preset: Optional[str] = None
    minutes: Optional[float] = None
    note: str = ""


class FeedExtendRequest(BaseModel):
    minutes: float = Field(5.0, gt=0, le=120)


class FoodLandedRequest(BaseModel):
    note: str = ""


class FeedLogFile(BaseModel):
    version: int = 1
    sessions: list[FeedSession] = Field(default_factory=list)


def resolve_minutes(preset: Optional[str], minutes: Optional[float], feed_duration_min: int) -> tuple[str, float]:
    if minutes is not None and minutes > 0:
        pid = preset if preset in PRESET_MINUTES else "custom"
        return pid, float(minutes)
    pid = preset if preset in PRESET_MINUTES else "normal"
    fixed = PRESET_MINUTES.get(pid)
    if fixed is None:
        return "normal", float(feed_duration_min)
    return pid, float(fixed)


def _save(sessions: list[FeedSession]) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = FeedLogFile(
        sessions=sorted(sessions, key=lambda s: s.started_at, reverse=True)[:200]
    )
    write_config(
        FEED_LOG_PATH,
        payload.model_dump(mode="json"),
        category=PersistCategory.LOG,
        kind="feed_log",
    )


def _load() -> list[FeedSession]:
    if not FEED_LOG_PATH.exists():
        _save([])
        return []
    try:
        raw = json.loads(FEED_LOG_PATH.read_text(encoding="utf-8"))
        file = FeedLogFile.model_validate(raw)
        return sorted(file.sessions, key=lambda s: s.started_at, reverse=True)
    except Exception:
        return []


class FeedingRegistry:
    def __init__(self) -> None:
        self._sessions = _load()
        self._active_id: Optional[str] = None

    def list(self, limit: int = 10) -> list[FeedSession]:
        return self._sessions[: max(1, min(limit, 100))]

    def active(self) -> Optional[FeedSession]:
        if not self._active_id:
            # recover open session from disk
            for s in self._sessions:
                if s.ended_at is None:
                    self._active_id = s.id
                    return s
            return None
        for s in self._sessions:
            if s.id == self._active_id:
                return s
        return None

    def start(self, *, preset: str, minutes: float, note: str = "") -> FeedSession:
        # close any dangling open session
        now = datetime.now(timezone.utc)
        for s in self._sessions:
            if s.ended_at is None:
                s.ended_at = now
        session = FeedSession(
            preset=preset,
            minutes=minutes,
            note=note or "",
            started_at=now,
        )
        self._sessions.insert(0, session)
        self._active_id = session.id
        _save(self._sessions)
        return session

    def extend_active(self, extra_minutes: float) -> Optional[FeedSession]:
        active = self.active()
        if not active:
            return None
        active.minutes = float(active.minutes) + float(extra_minutes)
        _save(self._sessions)
        return active

    def food_landed(self, note: str = "") -> Optional[FeedSession]:
        active = self.active()
        if not active:
            return None
        active.food_landed_at = datetime.now(timezone.utc)
        if note:
            active.food_note = note
        _save(self._sessions)
        return active

    def end_active(self) -> Optional[FeedSession]:
        active = self.active()
        if not active:
            return None
        if active.ended_at is None:
            active.ended_at = datetime.now(timezone.utc)
        self._active_id = None
        _save(self._sessions)
        return active
