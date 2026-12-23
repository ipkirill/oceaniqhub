from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

import httpx

from app.core.config import Settings
from app.services.alarms import AlarmPriority, AlarmSnapshot, AlarmState
from app.services.journal import EventJournal, JournalSeverity

logger = logging.getLogger("oceaniqhub.telegram")


class TelegramNotifier:
    """Push E/A alarm raises (+ optional daily digest) via Telegram Bot API."""

    def __init__(self, settings: Settings, journal: EventJournal) -> None:
        self.settings = settings
        self.journal = journal
        self._sent: set[str] = set()
        self._last_digest_day: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return bool(
            self.settings.telegram_enabled
            and self.settings.telegram_bot_token
            and self.settings.telegram_chat_id
        )

    def _priorities(self) -> set[AlarmPriority]:
        raw = (self.settings.telegram_notify_priorities or "E,A").upper()
        out: set[AlarmPriority] = set()
        for part in raw.replace(" ", "").split(","):
            if part in AlarmPriority.__members__:
                out.add(AlarmPriority[part])
        return out or {AlarmPriority.E, AlarmPriority.A}

    async def process_alarms(self, panel: AlarmSnapshot) -> None:
        if not self.enabled:
            return
        allowed = self._priorities()
        active_keys: set[str] = set()
        for alarm in panel.alarms:
            if alarm.state not in {AlarmState.UNACK, AlarmState.ACK, AlarmState.CLEARED_UNACK}:
                continue
            key = f"{alarm.tag}:{alarm.raised_at.isoformat()}"
            active_keys.add(key)
            if alarm.state != AlarmState.UNACK:
                continue
            if alarm.priority not in allowed:
                continue
            if key in self._sent:
                continue
            text = (
                f"🚨 OceaniqHub {alarm.priority.value}\n"
                f"{alarm.tag} · {alarm.state.value}\n"
                f"{alarm.description or alarm.code}"
            )
            ok = await self._send(text)
            if ok:
                self._sent.add(key)
                self.journal.log(
                    "system",
                    "telegram_sent",
                    f"Telegram notify {alarm.tag}",
                    params={"tag": alarm.tag, "priority": alarm.priority.value},
                )
        self._sent &= active_keys

    async def maybe_daily_digest(self, panel: AlarmSnapshot, mode: str, tank: str) -> None:
        if not self.enabled or not self.settings.telegram_digest_enabled:
            return
        now = datetime.now().astimezone()
        if now.hour != self.settings.telegram_digest_hour:
            return
        day = now.date().isoformat()
        if self._last_digest_day == day:
            return
        lines = [
            f"🌊 OceaniqHub digest — {tank}",
            f"Mode: {mode}",
            f"Active alarms: {panel.active_count} · new: {panel.unack_count}",
        ]
        for a in panel.alarms[:8]:
            lines.append(f"· {a.priority.value} {a.tag} {a.state.value}")
        ok = await self._send("\n".join(lines))
        if ok:
            self._last_digest_day = day
            self.journal.log(
                "system",
                "telegram_digest",
                "Daily Telegram digest sent",
                severity=JournalSeverity.INFO,
            )

    async def _send(self, text: str) -> bool:
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        payload = {
            "chat_id": self.settings.telegram_chat_id,
            "text": text,
            "disable_notification": False,
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(url, json=payload)
            if res.status_code >= 400:
                logger.warning("Telegram send failed: %s %s", res.status_code, res.text[:200])
                return False
            return True
        except Exception:
            logger.exception("Telegram send error")
            return False
