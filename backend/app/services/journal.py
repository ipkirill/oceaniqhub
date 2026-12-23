from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class JournalSeverity(str, Enum):
    INFO = "info"
    WARN = "warn"
    CRIT = "crit"


class JournalEvent(BaseModel):
    id: str
    ts: datetime
    category: str  # mode | equipment | safety | parameters | system
    code: str
    severity: JournalSeverity = JournalSeverity.INFO
    message: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class EventJournal:
    """Operator-facing event timeline (not the alarm history)."""

    def __init__(
        self,
        size: int = 250,
        on_event: Optional[Any] = None,
    ) -> None:
        self._events: deque[JournalEvent] = deque(maxlen=size)
        self._seq = 0
        self._on_event = on_event

    def log(
        self,
        category: str,
        code: str,
        message: str = "",
        *,
        severity: JournalSeverity = JournalSeverity.INFO,
        params: Optional[dict[str, Any]] = None,
    ) -> JournalEvent:
        self._seq += 1
        event = JournalEvent(
            id=f"j{self._seq}",
            ts=datetime.now(timezone.utc),
            category=category,
            code=code,
            severity=severity,
            message=message,
            params=params or {},
        )
        self._events.append(event)
        if self._on_event is not None:
            try:
                self._on_event(event)
            except Exception:
                pass
        return event

    def list(
        self,
        *,
        category: Optional[str] = None,
        limit: int = 100,
    ) -> list[JournalEvent]:
        rows = list(reversed(self._events))
        if category and category != "all":
            rows = [e for e in rows if e.category == category]
        return rows[:limit]
