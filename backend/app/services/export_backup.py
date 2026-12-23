"""Local export / backup — JSON bundle + CSV slices for spreadsheets."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Literal

from app.services.scenes import load_scene_prefs

if TYPE_CHECKING:
    from app.services.hub import HubService

ExportKind = Literal["backup", "tests", "alarms", "journal"]


def _dump(model: Any) -> Any:
    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")
    return model


def build_backup(hub: HubService) -> dict[str, Any]:
    """Full tank snapshot for download / future restore (no secrets)."""
    now = datetime.now(timezone.utc)
    cloud = hub.cloud.status()
    cloud_prefs = {
        "enabled": cloud.enabled,
        "base_url": cloud.base_url,
        "tank_id": cloud.tank_id,
        "verify_tls": cloud.verify_tls,
        "sd_mode": cloud.sd_mode,
        "sync_journal": cloud.sync_journal,
        "sync_alarms": cloud.sync_alarms,
        "sync_config": cloud.sync_config,
        "sync_sensors": cloud.sync_sensors,
        # intentionally omit device token
    }
    ha_prefs: dict[str, Any] = {}
    mqtt = getattr(hub, "_mqtt", None)
    if mqtt is not None:
        ha = mqtt.status()
        ha_prefs = {
            "enabled": ha.enabled,
            "host": ha.host,
            "port": ha.port,
            "username": ha.username,
            "topic_prefix": ha.topic_prefix,
            "discovery_prefix": ha.discovery_prefix,
            "sync_sensors": ha.sync_sensors,
            "sync_actuators": ha.sync_actuators,
            "sync_derived": ha.sync_derived,
            "sync_mode": ha.sync_mode,
            "sync_alarms": ha.sync_alarms,
            "sync_alarm_events": ha.sync_alarm_events,
            "alarm_priorities": ha.alarm_priorities,
            # intentionally omit password
        }
    devices = [_dump(snap.config) for snap in hub.devices.list()]
    return {
        "version": 1,
        "exported_at": now.isoformat(),
        "format": "oceaniqhub.backup",
        "tank": {
            "name": hub.params.hero_title or hub.settings.tank_name,
            "tank_id": cloud.tank_id or "",
            "volume_l": hub.params.tank_volume_l or hub.settings.tank_volume_l,
        },
        "parameters": _dump(hub.params),
        "devices": devices,
        "probes": [_dump(p) for p in hub.probes.list()],
        "scenes": _dump(load_scene_prefs()),
        "cloud_prefs": cloud_prefs,
        "ha_prefs": ha_prefs,
        "alarms_history": [_dump(e) for e in hub.alarms.history()],
        "alarms_active": [_dump(a) for a in hub.alarms.snapshot().alarms],
        "journal": [_dump(e) for e in hub.journal.list(limit=250)],
        "tests": [_dump(e) for e in hub.list_tests()],
        "feed_log": [_dump(e) for e in hub.list_feed_log(limit=200)],
        "water_changes": [_dump(e) for e in hub.list_water_changes()],
        "maintenance": [_dump(e) for e in hub.list_maintenance()],
        # Cloud-ingest-shaped mirror for future Go upload
        "ingest_hint": {
            "items_example": {
                "ts": now.isoformat(),
                "stream": "config",
                "kind": "backup",
                "tank_id": cloud.tank_id or "",
                "payload": {"format": "oceaniqhub.backup", "version": 1},
            }
        },
    }


def backup_json_bytes(hub: HubService) -> bytes:
    return (json.dumps(build_backup(hub), indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _csv_text(headers: list[str], rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    # BOM helps Excel open UTF-8
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


def tests_csv(hub: HubService) -> str:
    headers = ["id", "tested_on", "alk_dkh", "ca_ppm", "mg_ppm", "no3_ppm", "po4_ppm", "note"]
    rows: list[list[Any]] = []
    for e in hub.list_tests():
        rows.append(
            [
                e.id,
                e.tested_on.isoformat() if e.tested_on else "",
                e.alk_dkh if e.alk_dkh is not None else "",
                e.ca_ppm if e.ca_ppm is not None else "",
                e.mg_ppm if e.mg_ppm is not None else "",
                e.no3_ppm if e.no3_ppm is not None else "",
                e.po4_ppm if e.po4_ppm is not None else "",
                e.note or "",
            ]
        )
    return _csv_text(headers, rows)


def alarms_csv(hub: HubService) -> str:
    headers = ["ts", "action", "tag", "priority", "detail"]
    rows: list[list[Any]] = []
    for e in hub.alarms.history():
        rows.append(
            [
                e.ts.isoformat() if hasattr(e.ts, "isoformat") else str(e.ts),
                e.action,
                e.tag,
                e.priority.value if hasattr(e.priority, "value") else e.priority,
                e.detail or "",
            ]
        )
    return _csv_text(headers, rows)


def journal_csv(hub: HubService) -> str:
    headers = ["id", "ts", "category", "code", "severity", "message"]
    rows: list[list[Any]] = []
    for e in hub.journal.list(limit=250):
        rows.append(
            [
                e.id,
                e.ts.isoformat() if hasattr(e.ts, "isoformat") else str(e.ts),
                e.category,
                e.code,
                e.severity.value if hasattr(e.severity, "value") else e.severity,
                e.message or "",
            ]
        )
    return _csv_text(headers, rows)


def filename_stamp(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.strftime("%Y%m%d")
