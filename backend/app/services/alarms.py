from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class AlarmPriority(str, Enum):
    E = "E"  # Emergency
    A = "A"  # Alarm
    W = "W"  # Warning
    C = "C"  # Caution


class AlarmState(str, Enum):
    NORMAL = "NORMAL"
    UNACK = "UNACK"
    ACK = "ACK"
    CLEARED_UNACK = "CLEARED_UNACK"


class AlarmRecord(BaseModel):
    tag: str
    priority: AlarmPriority
    state: AlarmState
    code: str
    params: dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    raised_at: datetime
    updated_at: datetime


class AlarmHistoryEvent(BaseModel):
    ts: datetime
    action: str
    tag: str
    priority: AlarmPriority
    detail: str = ""


class AlarmCondition(BaseModel):
    """Desired active condition from sensors / logic."""

    tag: str
    priority: AlarmPriority
    code: str
    params: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class AlarmSnapshot(BaseModel):
    alarms: list[AlarmRecord]
    history: list[AlarmHistoryEvent]
    unack_count: int
    active_count: int
    horn: bool
    horn_silence: bool
    banner: str
    banner_level: str  # ok | warn | alarm


class AlarmEngine:
    """Alarm state machine: an alarm stays until it is accepted and its cause is gone."""

    def __init__(self, history_size: int = 100, on_event: Optional[Any] = None) -> None:
        self._tags: dict[str, AlarmRecord] = {}
        self._history: deque[AlarmHistoryEvent] = deque(maxlen=history_size)
        self._horn_silence = False
        self._on_event = on_event

    @property
    def horn_silence(self) -> bool:
        return self._horn_silence

    def set_horn_silence(self, silenced: bool) -> None:
        self._horn_silence = silenced
        if self.unack_count() == 0:
            self._horn_silence = False

    def unack_count(self) -> int:
        return sum(
            1
            for a in self._tags.values()
            if a.state in {AlarmState.UNACK, AlarmState.CLEARED_UNACK}
        )

    def active_count(self) -> int:
        return sum(1 for a in self._tags.values() if a.state != AlarmState.NORMAL)

    def horn(self) -> bool:
        return self.unack_count() > 0 and not self._horn_silence

    def active_alarms(self) -> list[AlarmRecord]:
        rows = [a for a in self._tags.values() if a.state != AlarmState.NORMAL]
        order = {AlarmPriority.E: 0, AlarmPriority.A: 1, AlarmPriority.W: 2, AlarmPriority.C: 3}
        state_order = {
            AlarmState.UNACK: 0,
            AlarmState.CLEARED_UNACK: 1,
            AlarmState.ACK: 2,
            AlarmState.NORMAL: 3,
        }
        rows.sort(key=lambda a: (state_order[a.state], order[a.priority], a.raised_at))
        return rows

    def history(self) -> list[AlarmHistoryEvent]:
        return list(reversed(self._history))

    def banner(self) -> tuple[str, str]:
        unack = self.unack_count()
        active = self.active_count()
        if unack > 0:
            return (f"New alarms: {unack}", "alarm")
        if active > 0:
            return (f"Accepted, still active: {active}", "warn")
        return ("All good", "ok")

    def snapshot(self) -> AlarmSnapshot:
        text, level = self.banner()
        if self.unack_count() == 0:
            self._horn_silence = False
        return AlarmSnapshot(
            alarms=self.active_alarms(),
            history=self.history()[:40],
            unack_count=self.unack_count(),
            active_count=self.active_count(),
            horn=self.horn(),
            horn_silence=self._horn_silence,
            banner=text,
            banner_level=level,
        )

    def _log(self, action: str, tag: str, priority: AlarmPriority, detail: str = "") -> None:
        event = AlarmHistoryEvent(
            ts=datetime.now(timezone.utc),
            action=action,
            tag=tag,
            priority=priority,
            detail=detail,
        )
        self._history.append(event)
        if self._on_event is not None:
            try:
                self._on_event(event)
            except Exception:
                pass

    def sync(self, conditions: list[AlarmCondition]) -> None:
        """Apply current physical/logical conditions (raise/clear)."""
        now = datetime.now(timezone.utc)
        wanted = {c.tag: c for c in conditions}

        for tag, cond in wanted.items():
            existing = self._tags.get(tag)
            if existing is None or existing.state == AlarmState.NORMAL:
                rec = AlarmRecord(
                    tag=tag,
                    priority=cond.priority,
                    state=AlarmState.UNACK,
                    code=cond.code,
                    params=cond.params,
                    description=cond.description,
                    raised_at=now,
                    updated_at=now,
                )
                self._tags[tag] = rec
                self._log("RAISE", tag, cond.priority, cond.description or cond.code)
            elif existing.state == AlarmState.CLEARED_UNACK:
                # Condition returned before ACK — go back to UNACK
                existing.state = AlarmState.UNACK
                existing.priority = cond.priority
                existing.code = cond.code
                existing.params = cond.params
                existing.description = cond.description
                existing.updated_at = now
                self._log("RAISE", tag, cond.priority, "re-activated")
            else:
                # UNACK or ACK — refresh meta, keep state
                existing.priority = cond.priority
                existing.code = cond.code
                existing.params = cond.params
                existing.description = cond.description
                existing.updated_at = now

        for tag, existing in list(self._tags.items()):
            if tag in wanted or existing.state == AlarmState.NORMAL:
                continue
            if existing.state == AlarmState.ACK:
                existing.state = AlarmState.NORMAL
                existing.updated_at = now
                self._log("CLEAR", tag, existing.priority, "condition cleared after ACK")
            elif existing.state == AlarmState.UNACK:
                existing.state = AlarmState.CLEARED_UNACK
                existing.updated_at = now
                self._log("GONE_UNACK", tag, existing.priority, "cleared, still needs ACK")

        if self.unack_count() == 0:
            self._horn_silence = False

    def ack(self, tag: str) -> Optional[AlarmRecord]:
        rec = self._tags.get(tag)
        if not rec or rec.state == AlarmState.NORMAL:
            return None
        now = datetime.now(timezone.utc)
        if rec.state == AlarmState.UNACK:
            rec.state = AlarmState.ACK
            rec.updated_at = now
            self._log("ACK", tag, rec.priority)
        elif rec.state == AlarmState.CLEARED_UNACK:
            rec.state = AlarmState.NORMAL
            rec.updated_at = now
            self._log("ACK_CLR", tag, rec.priority, "acknowledged cleared alarm")
        if self.unack_count() == 0:
            self._horn_silence = False
        return rec

    def ack_all(self) -> int:
        count = 0
        for tag, rec in list(self._tags.items()):
            if rec.state in {AlarmState.UNACK, AlarmState.CLEARED_UNACK}:
                self.ack(tag)
                count += 1
        self._horn_silence = True
        return count
