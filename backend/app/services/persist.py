"""SD-wear aware config writes for Raspberry Pi.

Categories:
  essential — tank_params, devices, probes, cloud prefs
  log — test/feed/wc/maintenance journals

sd_mode:
  always — write every save (dev / Mac)
  essential_offline — skip SD when cloud is healthy; logs never hit SD
  memory — never write SD (tmpfs / extreme)
"""

from __future__ import annotations

import json
import logging
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional

from app.core.config import ROOT

logger = logging.getLogger("oceaniqhub.persist")

SPOOL_PATH = ROOT / "config" / "offline_spool.jsonl"
SPOOL_MAX_LINES = 200


class PersistCategory(str, Enum):
    ESSENTIAL = "essential"
    LOG = "log"


class SdMode(str, Enum):
    ALWAYS = "always"
    ESSENTIAL_OFFLINE = "essential_offline"
    MEMORY = "memory"


EnqueueFn = Callable[[str, dict[str, Any]], None]


class PersistGate:
    def __init__(self) -> None:
        self.sd_mode: SdMode = SdMode.ALWAYS
        self.cloud_enabled: bool = False
        self.cloud_reachable: bool = False
        self._enqueue: Optional[EnqueueFn] = None

    def configure(
        self,
        *,
        sd_mode: SdMode | str,
        cloud_enabled: bool,
        enqueue: Optional[EnqueueFn] = None,
    ) -> None:
        self.sd_mode = SdMode(sd_mode) if not isinstance(sd_mode, SdMode) else sd_mode
        self.cloud_enabled = cloud_enabled
        if enqueue is not None:
            self._enqueue = enqueue

    def set_cloud_reachable(self, ok: bool) -> None:
        self.cloud_reachable = ok

    def cloud_healthy(self) -> bool:
        return self.cloud_enabled and self.cloud_reachable

    def should_write_sd(self, category: PersistCategory) -> bool:
        if self.sd_mode == SdMode.ALWAYS:
            return True
        if self.sd_mode == SdMode.MEMORY:
            return False
        # essential_offline
        if category == PersistCategory.ESSENTIAL:
            return not self.cloud_healthy()
        return False  # LOG never writes full JSON in this mode

    def write_json(
        self,
        path: Path,
        payload: dict[str, Any] | list[Any],
        *,
        category: PersistCategory,
        kind: str,
    ) -> bool:
        """Serialize JSON. Returns True if bytes were written to SD."""
        if self._enqueue is not None:
            try:
                body = payload if isinstance(payload, dict) else {"items": payload}
                self._enqueue(kind, {"path": path.name, "category": category.value, **body})
            except Exception:
                logger.debug("cloud enqueue failed for %s", kind, exc_info=True)

        if not self.should_write_sd(category):
            logger.debug("skip SD write %s (%s, mode=%s)", path.name, category.value, self.sd_mode.value)
            return False

        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        path.write_text(text, encoding="utf-8")
        return True

    def spill_spool_line(self, record: dict[str, Any]) -> None:
        """Last-resort SD append when RAM outbox is full and offline."""
        if self.sd_mode == SdMode.MEMORY:
            return
        try:
            SPOOL_PATH.parent.mkdir(parents=True, exist_ok=True)
            with SPOOL_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._trim_spool()
        except OSError:
            logger.warning("offline spool write failed", exc_info=True)

    def drain_spool(self) -> list[dict[str, Any]]:
        if not SPOOL_PATH.exists():
            return []
        try:
            lines = SPOOL_PATH.read_text(encoding="utf-8").splitlines()
            out: list[dict[str, Any]] = []
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
            SPOOL_PATH.unlink(missing_ok=True)
            return out
        except OSError:
            return []

    def _trim_spool(self) -> None:
        try:
            if not SPOOL_PATH.exists():
                return
            lines = SPOOL_PATH.read_text(encoding="utf-8").splitlines()
            if len(lines) <= SPOOL_MAX_LINES:
                return
            keep = lines[-SPOOL_MAX_LINES:]
            SPOOL_PATH.write_text("\n".join(keep) + "\n", encoding="utf-8")
        except OSError:
            pass


gate = PersistGate()


def write_config(
    path: Path,
    payload: dict[str, Any] | list[Any],
    *,
    category: PersistCategory,
    kind: str,
) -> bool:
    return gate.write_json(path, payload, category=category, kind=kind)
