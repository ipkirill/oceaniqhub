"""Oceaniq Cloud client scaffold — sync outbox to future Go backend.

Secrets live in env (CLOUD_DEVICE_TOKEN). Non-secret prefs in config/cloud.json.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field

from app.core.config import ROOT, Settings
from app.services.persist import SdMode, gate as persist_gate

logger = logging.getLogger("oceaniqhub.cloud")

CLOUD_PATH = ROOT / "config" / "cloud.json"
OUTBOX_MAX = 500
FLUSH_INTERVAL_SEC = 15.0


class CloudPrefs(BaseModel):
    enabled: bool = False
    base_url: str = ""
    tank_id: str = ""
    verify_tls: bool = True
    sd_mode: SdMode = SdMode.ALWAYS
    sync_journal: bool = True
    sync_alarms: bool = True
    sync_config: bool = True
    sync_sensors: bool = False


class CloudPrefsUpdate(BaseModel):
    enabled: Optional[bool] = None
    base_url: Optional[str] = None
    tank_id: Optional[str] = None
    verify_tls: Optional[bool] = None
    sd_mode: Optional[SdMode] = None
    sync_journal: Optional[bool] = None
    sync_alarms: Optional[bool] = None
    sync_config: Optional[bool] = None
    sync_sensors: Optional[bool] = None
    device_token: Optional[str] = None  # write-only; empty string clears


class CloudStatus(BaseModel):
    enabled: bool
    base_url: str
    tank_id: str
    verify_tls: bool
    sd_mode: SdMode
    sync_journal: bool
    sync_alarms: bool
    sync_config: bool
    sync_sensors: bool
    token_configured: bool
    token_masked: str = ""
    reachable: bool = False
    last_sync_at: Optional[datetime] = None
    last_error: str = ""
    queue_len: int = 0
    allow_insecure: bool = False


def _default_sd_mode(environment: str) -> SdMode:
    return SdMode.ESSENTIAL_OFFLINE if environment == "pi" else SdMode.ALWAYS


def _mask_token(token: str) -> str:
    if not token:
        return ""
    if len(token) <= 4:
        return "••••"
    return f"••••{token[-4:]}"


def _load_prefs(environment: str = "local") -> CloudPrefs:
    if CLOUD_PATH.exists():
        try:
            raw = json.loads(CLOUD_PATH.read_text(encoding="utf-8"))
            return CloudPrefs.model_validate(raw)
        except Exception:
            logger.warning("cloud.json corrupt — using defaults")
    return CloudPrefs(sd_mode=_default_sd_mode(environment))


def _save_prefs(prefs: CloudPrefs) -> None:
    # Always allow writing cloud prefs (bootstrap); bypass gate category trick:
    # use ESSENTIAL — when cloud healthy, SD skip would lose settings. Force write.
    CLOUD_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(prefs.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    CLOUD_PATH.write_text(text, encoding="utf-8")


def _validate_base_url(url: str, *, verify_tls: bool, allow_insecure: bool) -> str:
    url = (url or "").strip().rstrip("/")
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("base_url must be http(s)://host[:port]")
    if parsed.scheme == "http" and verify_tls and not allow_insecure:
        raise ValueError("HTTP only allowed when verify_tls is off or CLOUD_ALLOW_INSECURE=true")
    return url


class CloudBridge:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.allow_insecure = os.getenv("CLOUD_ALLOW_INSECURE", "").lower() in (
            "1",
            "true",
            "yes",
        )
        self._token = (os.getenv("CLOUD_DEVICE_TOKEN") or settings.cloud_device_token or "").strip()
        self.prefs = _load_prefs(settings.environment)
        if settings.environment == "pi" and self.prefs.sd_mode == SdMode.ALWAYS:
            # Fresh pi install: nudge toward SD-safe default if file was never customized
            if not CLOUD_PATH.exists():
                self.prefs.sd_mode = SdMode.ESSENTIAL_OFFLINE
        self._outbox: deque[dict[str, Any]] = deque(maxlen=OUTBOX_MAX)
        self._reachable = False
        self._last_sync_at: Optional[datetime] = None
        self._last_error = ""
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        self._apply_persist_gate()

    def _apply_persist_gate(self) -> None:
        persist_gate.configure(
            sd_mode=self.prefs.sd_mode,
            cloud_enabled=self.prefs.enabled,
            enqueue=self._enqueue_config if self.prefs.sync_config else None,
        )
        persist_gate.set_cloud_reachable(self._reachable if self.prefs.enabled else False)

    def _enqueue_config(self, kind: str, payload: dict[str, Any]) -> None:
        if not self.prefs.enabled or not self.prefs.sync_config:
            return
        self.enqueue("config", kind, payload)

    @property
    def token(self) -> str:
        return self._token

    def status(self) -> CloudStatus:
        return CloudStatus(
            enabled=self.prefs.enabled,
            base_url=self.prefs.base_url,
            tank_id=self.prefs.tank_id,
            verify_tls=self.prefs.verify_tls,
            sd_mode=self.prefs.sd_mode,
            sync_journal=self.prefs.sync_journal,
            sync_alarms=self.prefs.sync_alarms,
            sync_config=self.prefs.sync_config,
            sync_sensors=self.prefs.sync_sensors,
            token_configured=bool(self._token),
            token_masked=_mask_token(self._token),
            reachable=self._reachable,
            last_sync_at=self._last_sync_at,
            last_error=self._last_error,
            queue_len=len(self._outbox),
            allow_insecure=self.allow_insecure,
        )

    def update(self, body: CloudPrefsUpdate) -> CloudStatus:
        data = self.prefs.model_dump()
        patch = body.model_dump(exclude_unset=True)
        token = patch.pop("device_token", None)
        if "base_url" in patch:
            patch["base_url"] = _validate_base_url(
                patch["base_url"] or "",
                verify_tls=patch.get("verify_tls", self.prefs.verify_tls),
                allow_insecure=self.allow_insecure,
            )
        data.update(patch)
        self.prefs = CloudPrefs.model_validate(data)
        if token is not None:
            self._token = token.strip()
            # Persist hint only via env file is operator's job; we keep in-memory + optional write
            # to a side file is avoided — document CLOUD_DEVICE_TOKEN. For UI convenience store
            # in process env for this run; recommend .env for reboot.
            os.environ["CLOUD_DEVICE_TOKEN"] = self._token
        _save_prefs(self.prefs)
        self._apply_persist_gate()
        return self.status()

    def enqueue(self, stream: str, kind: str, payload: dict[str, Any]) -> None:
        if not self.prefs.enabled:
            return
        if stream == "journal" and not self.prefs.sync_journal:
            return
        if stream == "alarms" and not self.prefs.sync_alarms:
            return
        if stream == "sensors" and not self.prefs.sync_sensors:
            return
        if stream == "config" and not self.prefs.sync_config:
            return
        # photos always queued when cloud enabled (object storage later)
        item = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "stream": stream,
            "kind": kind,
            "tank_id": self.prefs.tank_id,
            "payload": payload,
        }
        if len(self._outbox) >= OUTBOX_MAX:
            # Drop oldest; if offline spill one line to SD spool
            dropped = self._outbox.popleft()
            if not self._reachable:
                persist_gate.spill_spool_line(dropped)
        self._outbox.append(item)

    def enqueue_journal(self, event: dict[str, Any]) -> None:
        self.enqueue("journal", event.get("code") or "event", event)

    def enqueue_alarm(self, event: dict[str, Any]) -> None:
        self.enqueue("alarms", event.get("code") or "alarm", event)

    async def startup(self) -> None:
        self._stop.clear()
        # Re-ingest spool into outbox
        for rec in persist_gate.drain_spool():
            if len(self._outbox) < OUTBOX_MAX:
                self._outbox.append(rec)
        self._task = asyncio.create_task(self._loop(), name="cloud-flush")
        if self.prefs.enabled:
            await self._ping()

    async def shutdown(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                if self.prefs.enabled:
                    await self._flush()
            except Exception:
                logger.debug("cloud flush error", exc_info=True)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=FLUSH_INTERVAL_SEC)
            except asyncio.TimeoutError:
                pass

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json", "User-Agent": "OceaniqHub/0.1"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        if self.prefs.tank_id:
            h["X-Oceaniq-Tank-Id"] = self.prefs.tank_id
        return h

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=httpx.Timeout(10.0),
            verify=self.prefs.verify_tls,
            headers=self._headers(),
        )

    async def _ping(self) -> bool:
        if not self.prefs.enabled or not self.prefs.base_url:
            self._reachable = False
            persist_gate.set_cloud_reachable(False)
            self._last_error = "cloud disabled or base_url empty" if self.prefs.enabled else ""
            return False
        url = f"{self.prefs.base_url}/v1/health"
        try:
            async with self._client() as client:
                res = await client.get(url)
            if res.status_code < 500:
                self._reachable = True
                persist_gate.set_cloud_reachable(True)
                self._last_error = "" if res.status_code < 400 else f"health HTTP {res.status_code}"
                return res.status_code < 400
            self._reachable = False
            persist_gate.set_cloud_reachable(False)
            self._last_error = f"health HTTP {res.status_code}"
            return False
        except Exception as exc:
            self._reachable = False
            persist_gate.set_cloud_reachable(False)
            # Never include token in error text
            self._last_error = type(exc).__name__
            return False

    async def test_connection(self) -> CloudStatus:
        await self._ping()
        if self._reachable and self.prefs.base_url:
            me = f"{self.prefs.base_url}/v1/devices/me"
            try:
                async with self._client() as client:
                    res = await client.get(me)
                if res.status_code == 404:
                    # Scaffold: cloud not implemented yet — health alone is enough for "reachable"
                    self._last_error = "devices/me not implemented yet (expected until Go cloud)"
                elif res.status_code >= 400:
                    self._last_error = f"devices/me HTTP {res.status_code}"
            except Exception as exc:
                self._last_error = type(exc).__name__
        return self.status()

    async def _flush(self) -> None:
        if not self._outbox:
            await self._ping()
            return
        ok = await self._ping()
        if not ok:
            return
        batch = []
        while self._outbox and len(batch) < 50:
            batch.append(self._outbox.popleft())
        url = f"{self.prefs.base_url}/v1/ingest"
        try:
            async with self._client() as client:
                res = await client.post(url, json={"items": batch})
            if res.status_code in (404, 501):
                # Go cloud not built — keep queue drained for health path; re-queue if 5xx
                self._last_sync_at = datetime.now(timezone.utc)
                self._last_error = "ingest endpoint not ready (scaffold)"
                return
            if res.status_code >= 400:
                for item in reversed(batch):
                    self._outbox.appendleft(item)
                self._last_error = f"ingest HTTP {res.status_code}"
                self._reachable = False
                persist_gate.set_cloud_reachable(False)
                return
            self._last_sync_at = datetime.now(timezone.utc)
            self._last_error = ""
        except Exception as exc:
            for item in reversed(batch):
                self._outbox.appendleft(item)
            self._last_error = type(exc).__name__
            self._reachable = False
            persist_gate.set_cloud_reachable(False)
