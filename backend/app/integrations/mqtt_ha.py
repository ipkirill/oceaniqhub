"""Home Assistant MQTT bridge — discovery + state, including alarms.

Non-secret connection prefs live in config/ha.json (seeded from MQTT_* env on first run).
Password is stored in the same file (local hub); API status masks it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from typing import TYPE_CHECKING

from pydantic import BaseModel

from app.core.config import ROOT, Settings
from app.sensors.models import SensorReading, SystemSnapshot
from app.services.alarms import AlarmHistoryEvent, AlarmPriority, AlarmRecord, AlarmState

if TYPE_CHECKING:
    from app.services.hub import HubService

logger = logging.getLogger(__name__)

HA_PATH = ROOT / "config" / "ha.json"
_TAG_SAFE = re.compile(r"[^a-z0-9_]+")


class HaPrefs(BaseModel):
    enabled: bool = False
    host: str = "127.0.0.1"
    port: int = 1883
    username: str = ""
    password: str = ""
    topic_prefix: str = "oceaniqhub"
    discovery_prefix: str = "homeassistant"
    sync_sensors: bool = True
    sync_actuators: bool = True
    sync_derived: bool = True
    sync_mode: bool = True
    sync_alarms: bool = True
    sync_alarm_events: bool = True
    alarm_priorities: str = "E,A,W,C"


class HaPrefsUpdate(BaseModel):
    enabled: Optional[bool] = None
    host: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None  # write-only; empty string clears
    topic_prefix: Optional[str] = None
    discovery_prefix: Optional[str] = None
    sync_sensors: Optional[bool] = None
    sync_actuators: Optional[bool] = None
    sync_derived: Optional[bool] = None
    sync_mode: Optional[bool] = None
    sync_alarms: Optional[bool] = None
    sync_alarm_events: Optional[bool] = None
    alarm_priorities: Optional[str] = None


class HaStatus(BaseModel):
    enabled: bool
    host: str
    port: int
    username: str
    topic_prefix: str
    discovery_prefix: str
    sync_sensors: bool
    sync_actuators: bool
    sync_derived: bool
    sync_mode: bool
    sync_alarms: bool
    sync_alarm_events: bool
    alarm_priorities: str
    password_configured: bool
    password_masked: str = ""
    connected: bool = False
    last_publish_at: Optional[datetime] = None
    last_error: str = ""
    discovered_alarm_tags: int = 0


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 4:
        return "••••"
    return f"••••{value[-4:]}"


def _seed_prefs(settings: Settings) -> HaPrefs:
    return HaPrefs(
        enabled=settings.mqtt_enabled,
        host=settings.mqtt_host or "127.0.0.1",
        port=settings.mqtt_port or 1883,
        username=settings.mqtt_username or "",
        password=settings.mqtt_password or "",
        topic_prefix=settings.mqtt_topic_prefix or "oceaniqhub",
        discovery_prefix=settings.ha_discovery_prefix or "homeassistant",
    )


def _load_prefs(settings: Settings) -> HaPrefs:
    if HA_PATH.exists():
        try:
            raw = json.loads(HA_PATH.read_text(encoding="utf-8"))
            return HaPrefs.model_validate(raw)
        except Exception:
            logger.warning("ha.json corrupt — reseeding from env defaults")
    prefs = _seed_prefs(settings)
    _save_prefs(prefs)
    return prefs


def _save_prefs(prefs: HaPrefs) -> None:
    HA_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(prefs.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    HA_PATH.write_text(text, encoding="utf-8")


def _sanitize_tag(tag: str) -> str:
    raw = tag.strip().lower().replace("-", "_").replace(" ", "_")
    safe = _TAG_SAFE.sub("_", raw).strip("_")
    return safe or "unknown"


def _parse_priorities(raw: str) -> set[AlarmPriority]:
    out: set[AlarmPriority] = set()
    for part in (raw or "").split(","):
        p = part.strip().upper()
        if not p:
            continue
        try:
            out.add(AlarmPriority(p))
        except ValueError:
            continue
    return out or {AlarmPriority.E, AlarmPriority.A, AlarmPriority.W, AlarmPriority.C}


class MqttHaBridge:
    """Publishes hub state + Home Assistant MQTT discovery payloads."""

    def __init__(self, settings: Settings, hub: "HubService") -> None:
        self.settings = settings
        self.hub = hub
        self.prefs = _load_prefs(settings)
        self._task: Optional[asyncio.Task[None]] = None
        self._client = None
        self._connected = False
        self._last_publish_at: Optional[datetime] = None
        self._last_error = ""
        self._generation = 0
        self._known_alarm_tags: set[str] = set()
        self._event_queue: asyncio.Queue[AlarmHistoryEvent] = asyncio.Queue(maxsize=200)
        self._wake = asyncio.Event()

    @property
    def is_enabled(self) -> bool:
        return bool(self.prefs.enabled)

    def status(self) -> HaStatus:
        return HaStatus(
            enabled=self.prefs.enabled,
            host=self.prefs.host,
            port=self.prefs.port,
            username=self.prefs.username,
            topic_prefix=self.prefs.topic_prefix,
            discovery_prefix=self.prefs.discovery_prefix,
            sync_sensors=self.prefs.sync_sensors,
            sync_actuators=self.prefs.sync_actuators,
            sync_derived=self.prefs.sync_derived,
            sync_mode=self.prefs.sync_mode,
            sync_alarms=self.prefs.sync_alarms,
            sync_alarm_events=self.prefs.sync_alarm_events,
            alarm_priorities=self.prefs.alarm_priorities,
            password_configured=bool(self.prefs.password),
            password_masked=_mask_secret(self.prefs.password),
            connected=self._connected and self.prefs.enabled,
            last_publish_at=self._last_publish_at,
            last_error=self._last_error,
            discovered_alarm_tags=len(self._known_alarm_tags),
        )

    async def update(self, body: HaPrefsUpdate) -> HaStatus:
        data = self.prefs.model_dump(mode="json")
        patch = body.model_dump(exclude_unset=True)
        if "password" in patch:
            pw = patch.pop("password")
            if pw is None:
                pass
            elif pw == "":
                data["password"] = ""
            else:
                data["password"] = pw
        for key, value in patch.items():
            if value is not None:
                data[key] = value
        if "port" in data:
            port = int(data["port"])
            if port < 1 or port > 65535:
                raise ValueError("port must be 1–65535")
            data["port"] = port
        host = str(data.get("host") or "").strip()
        if not host:
            raise ValueError("host is required")
        data["host"] = host
        data["topic_prefix"] = str(data.get("topic_prefix") or "oceaniqhub").strip() or "oceaniqhub"
        data["discovery_prefix"] = (
            str(data.get("discovery_prefix") or "homeassistant").strip() or "homeassistant"
        )
        pri = _parse_priorities(str(data.get("alarm_priorities") or "E,A,W,C"))
        data["alarm_priorities"] = ",".join(p.value for p in sorted(pri, key=lambda x: x.value))
        self.prefs = HaPrefs.model_validate(data)
        _save_prefs(self.prefs)
        await self.restart()
        return self.status()

    async def test_connection(self) -> HaStatus:
        """Try a short MQTT connect; does not leave the bridge disabled."""
        if not self.prefs.enabled:
            self._last_error = "HA sync is disabled"
            return self.status()
        try:
            from aiomqtt import Client
        except ImportError:
            self._last_error = "aiomqtt not installed"
            return self.status()
        try:
            async with Client(
                hostname=self.prefs.host,
                port=self.prefs.port,
                username=self.prefs.username or None,
                password=self.prefs.password or None,
            ):
                self._last_error = ""
                self._connected = True
                logger.info("MQTT test OK %s:%s", self.prefs.host, self.prefs.port)
        except Exception as exc:
            self._last_error = str(exc)
            self._connected = False
            logger.warning("MQTT test failed: %s", exc)
        return self.status()

    def enqueue_alarm_event(self, event: AlarmHistoryEvent) -> None:
        if not self.prefs.enabled or not self.prefs.sync_alarms or not self.prefs.sync_alarm_events:
            return
        if event.priority not in _parse_priorities(self.prefs.alarm_priorities):
            return
        try:
            self._event_queue.put_nowait(event)
        except asyncio.QueueFull:
            try:
                _ = self._event_queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
            try:
                self._event_queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("MQTT alarm event queue full — dropped %s/%s", event.action, event.tag)

    async def startup(self) -> None:
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._run(), name="mqtt-ha")

    async def shutdown(self) -> None:
        self._generation += 1
        self._wake.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self._client = None
        self._connected = False

    async def restart(self) -> None:
        await self.shutdown()
        await self.startup()

    async def _run(self) -> None:
        try:
            from aiomqtt import Client
        except ImportError:
            self._last_error = "aiomqtt not installed"
            logger.warning("aiomqtt not available — HA bridge idle")
            return

        while True:
            gen = self._generation
            if not self.prefs.enabled:
                self._connected = False
                logger.info("MQTT / HA sync disabled — bridge idle")
                self._wake.clear()
                await self._wake.wait()
                continue

            try:
                async with Client(
                    hostname=self.prefs.host,
                    port=self.prefs.port,
                    username=self.prefs.username or None,
                    password=self.prefs.password or None,
                ) as client:
                    if gen != self._generation:
                        continue
                    self._client = client
                    self._connected = True
                    self._last_error = ""
                    prefix = self.prefs.topic_prefix
                    discovery = self.prefs.discovery_prefix
                    logger.info("MQTT connected to %s:%s", self.prefs.host, self.prefs.port)
                    await self._publish_discovery(client, discovery, prefix)
                    q = self.hub.subscribe()
                    try:
                        while gen == self._generation and self.prefs.enabled:
                            await self._drain_events(client, prefix)
                            try:
                                msg = await asyncio.wait_for(q.get(), timeout=0.5)
                            except asyncio.TimeoutError:
                                continue
                            if msg.get("type") != "snapshot":
                                continue
                            snap = SystemSnapshot.model_validate(msg["data"])
                            await self._publish_state(client, prefix, discovery, snap)
                    finally:
                        self.hub.unsubscribe(q)
            except asyncio.CancelledError:
                self._connected = False
                raise
            except Exception as exc:
                self._connected = False
                self._client = None
                self._last_error = str(exc)
                logger.warning("MQTT bridge error: %s — retry in 5s", exc)
                await asyncio.sleep(5)
            finally:
                self._client = None
                if self.prefs.enabled:
                    self._connected = False

    async def _drain_events(self, client, prefix: str) -> None:
        while True:
            try:
                event = self._event_queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            await self._publish_alarm_event(client, prefix, event)

    async def _publish_discovery(self, client, discovery: str, prefix: str) -> None:
        snap = await self.hub.refresh()
        device = self._device_info()
        if self.prefs.sync_sensors:
            for sensor in snap.sensors:
                payload = self._discovery_payload(sensor, device, prefix)
                topic = f"{discovery}/sensor/oceaniqhub_{sensor.id}/config"
                await client.publish(topic, json.dumps(payload), retain=True)

        if self.prefs.sync_actuators:
            for actuator in snap.actuators:
                payload = {
                    "name": f"Oceaniq {actuator.label}",
                    "unique_id": f"oceaniqhub_{actuator.id}",
                    "state_topic": f"{prefix}/actuator/{actuator.id}/state",
                    "command_topic": f"{prefix}/actuator/{actuator.id}/set",
                    "payload_on": "ON",
                    "payload_off": "OFF",
                    "device": device,
                }
                topic = f"{discovery}/switch/oceaniqhub_{actuator.id}/config"
                await client.publish(topic, json.dumps(payload), retain=True)

        if self.prefs.sync_derived:
            for metric in snap.derived:
                if isinstance(metric.value, (int, float)):
                    payload = {
                        "name": f"Oceaniq {metric.label}",
                        "unique_id": f"oceaniqhub_derived_{metric.id}",
                        "state_topic": f"{prefix}/derived/{metric.id}/state",
                        "unit_of_measurement": metric.unit or None,
                        "state_class": "measurement",
                        "device": device,
                        "value_template": "{{ value_json.value }}",
                    }
                    topic = f"{discovery}/sensor/oceaniqhub_derived_{metric.id}/config"
                    await client.publish(topic, json.dumps(payload), retain=True)

        if self.prefs.sync_mode:
            mode_payload = {
                "name": "Oceaniq mode",
                "unique_id": "oceaniqhub_mode",
                "state_topic": f"{prefix}/mode/state",
                "device": device,
                "value_template": "{{ value_json.mode }}",
                "json_attributes_topic": f"{prefix}/mode/state",
            }
            await client.publish(
                f"{discovery}/sensor/oceaniqhub_mode/config",
                json.dumps(mode_payload),
                retain=True,
            )

        if self.prefs.sync_alarms:
            await self._publish_alarm_discovery(client, discovery, prefix, device)
            for alarm in snap.alarm_panel.alarms:
                await self._ensure_alarm_tag_discovery(client, discovery, prefix, device, alarm.tag)

    def _device_info(self) -> dict[str, Any]:
        return {
            "identifiers": ["oceaniqhub"],
            "name": "OceaniqHub",
            "manufacturer": "Oceaniq",
            "model": "Hub",
            "sw_version": "0.1.0",
        }

    async def _publish_alarm_discovery(self, client, discovery: str, prefix: str, device: dict) -> None:
        panel = {
            "name": "Oceaniq alarm panel",
            "unique_id": "oceaniqhub_alarm_panel",
            "state_topic": f"{prefix}/alarms/panel/state",
            "device": device,
            "value_template": "{{ value_json.banner }}",
            "json_attributes_topic": f"{prefix}/alarms/panel/state",
            "icon": "mdi:alarm-light",
        }
        await client.publish(
            f"{discovery}/sensor/oceaniqhub_alarm_panel/config",
            json.dumps(panel),
            retain=True,
        )
        horn = {
            "name": "Oceaniq alarm horn",
            "unique_id": "oceaniqhub_alarm_horn",
            "state_topic": f"{prefix}/alarms/horn/state",
            "payload_on": "ON",
            "payload_off": "OFF",
            "device": device,
            "device_class": "problem",
            "icon": "mdi:bullhorn",
        }
        await client.publish(
            f"{discovery}/binary_sensor/oceaniqhub_alarm_horn/config",
            json.dumps(horn),
            retain=True,
        )
        unack = {
            "name": "Oceaniq unack alarms",
            "unique_id": "oceaniqhub_alarm_unack",
            "state_topic": f"{prefix}/alarms/panel/state",
            "device": device,
            "value_template": "{{ value_json.unack_count }}",
            "json_attributes_topic": f"{prefix}/alarms/panel/state",
            "state_class": "measurement",
            "icon": "mdi:bell-alert",
        }
        await client.publish(
            f"{discovery}/sensor/oceaniqhub_alarm_unack/config",
            json.dumps(unack),
            retain=True,
        )

    async def _ensure_alarm_tag_discovery(
        self, client, discovery: str, prefix: str, device: dict, tag: str
    ) -> None:
        if tag in self._known_alarm_tags:
            return
        safe = _sanitize_tag(tag)
        payload = {
            "name": f"Oceaniq alarm {tag}",
            "unique_id": f"oceaniqhub_alarm_{safe}",
            "state_topic": f"{prefix}/alarms/tag/{safe}/state",
            "json_attributes_topic": f"{prefix}/alarms/tag/{safe}/attr",
            "payload_on": "ON",
            "payload_off": "OFF",
            "device": device,
            "device_class": "problem",
            "icon": "mdi:alert",
        }
        await client.publish(
            f"{discovery}/binary_sensor/oceaniqhub_alarm_{safe}/config",
            json.dumps(payload),
            retain=True,
        )
        self._known_alarm_tags.add(tag)

    def _discovery_payload(self, sensor: SensorReading, device: dict, prefix: str) -> dict:
        unit = None if sensor.unit == "bool" else sensor.unit
        device_class = None
        state_class = "measurement"
        if sensor.kind.value in {"temperature", "air_temp", "cabinet_temp"}:
            device_class = "temperature"
        elif sensor.kind.value == "air_humidity":
            device_class = "humidity"
        elif sensor.kind.value == "leak":
            state_class = "measurement"

        return {
            "name": f"Oceaniq {sensor.label}",
            "unique_id": f"oceaniqhub_{sensor.id}",
            "state_topic": f"{prefix}/sensor/{sensor.id}/state",
            "unit_of_measurement": unit,
            "device_class": device_class,
            "state_class": state_class,
            "device": device,
            "value_template": "{{ value_json.value }}",
            "json_attributes_topic": f"{prefix}/sensor/{sensor.id}/state",
        }

    async def _publish_state(
        self, client, prefix: str, discovery: str, snap: SystemSnapshot
    ) -> None:
        if self.prefs.sync_sensors:
            for sensor in snap.sensors:
                payload = {
                    "value": sensor.value,
                    "unit": sensor.unit,
                    "status": sensor.status.value,
                    "timestamp": sensor.timestamp.isoformat(),
                }
                await client.publish(
                    f"{prefix}/sensor/{sensor.id}/state",
                    json.dumps(payload),
                    retain=False,
                )
        if self.prefs.sync_actuators:
            for actuator in snap.actuators:
                await client.publish(
                    f"{prefix}/actuator/{actuator.id}/state",
                    "ON" if actuator.on else "OFF",
                    retain=True,
                )
        if self.prefs.sync_derived:
            for metric in snap.derived:
                if isinstance(metric.value, (int, float)):
                    await client.publish(
                        f"{prefix}/derived/{metric.id}/state",
                        json.dumps({"value": metric.value, "unit": metric.unit, "hint": metric.hint}),
                    )
        if self.prefs.sync_mode:
            await client.publish(
                f"{prefix}/mode/state",
                json.dumps(
                    {
                        "mode": snap.mode.mode.value,
                        "feed_remaining_sec": snap.mode.feed_remaining_sec,
                        "reason": snap.mode.reason,
                    }
                ),
            )
        if self.prefs.sync_alarms:
            await self._publish_alarms(client, prefix, discovery, snap)

        self._last_publish_at = datetime.now(timezone.utc)

    def _priority_allowed(self, priority: AlarmPriority) -> bool:
        return priority in _parse_priorities(self.prefs.alarm_priorities)

    def _alarm_payload(self, alarm: AlarmRecord) -> dict[str, Any]:
        return {
            "tag": alarm.tag,
            "priority": alarm.priority.value,
            "state": alarm.state.value,
            "code": alarm.code,
            "description": alarm.description,
            "params": alarm.params,
            "raised_at": alarm.raised_at.isoformat(),
            "updated_at": alarm.updated_at.isoformat(),
            "active": alarm.state != AlarmState.NORMAL,
        }

    async def _publish_alarms(
        self, client, prefix: str, discovery: str, snap: SystemSnapshot
    ) -> None:
        device = self._device_info()
        panel = snap.alarm_panel
        allowed = [a for a in panel.alarms if self._priority_allowed(a.priority)]
        panel_payload = {
            "banner": panel.banner,
            "banner_level": panel.banner_level,
            "unack_count": panel.unack_count,
            "active_count": panel.active_count,
            "horn": panel.horn,
            "horn_silence": panel.horn_silence,
            "alarms": [self._alarm_payload(a) for a in allowed],
            "timestamp": snap.timestamp.isoformat(),
        }
        await client.publish(
            f"{prefix}/alarms/panel/state",
            json.dumps(panel_payload),
            retain=True,
        )
        await client.publish(
            f"{prefix}/alarms/horn/state",
            "ON" if panel.horn else "OFF",
            retain=True,
        )

        active_tags = {a.tag for a in allowed}
        for alarm in allowed:
            await self._ensure_alarm_tag_discovery(client, discovery, prefix, device, alarm.tag)
            safe = _sanitize_tag(alarm.tag)
            await client.publish(
                f"{prefix}/alarms/tag/{safe}/state",
                "ON",
                retain=True,
            )
            await client.publish(
                f"{prefix}/alarms/tag/{safe}/attr",
                json.dumps(self._alarm_payload(alarm)),
                retain=True,
            )

        # Clear previously known tags that are no longer active (within filter).
        for tag in list(self._known_alarm_tags):
            if tag in active_tags:
                continue
            safe = _sanitize_tag(tag)
            await client.publish(f"{prefix}/alarms/tag/{safe}/state", "OFF", retain=True)
            await client.publish(
                f"{prefix}/alarms/tag/{safe}/attr",
                json.dumps(
                    {
                        "tag": tag,
                        "state": AlarmState.NORMAL.value,
                        "active": False,
                    }
                ),
                retain=True,
            )

    async def _publish_alarm_event(self, client, prefix: str, event: AlarmHistoryEvent) -> None:
        payload = {
            "ts": event.ts.isoformat(),
            "action": event.action,
            "tag": event.tag,
            "priority": event.priority.value,
            "detail": event.detail,
        }
        await client.publish(f"{prefix}/alarms/event", json.dumps(payload), retain=False)
        # Ensure discovery exists for RAISE tags so HA can automate immediately.
        if self.prefs.sync_alarms and event.action in {"RAISE", "CLEAR", "GONE_UNACK", "ACK", "ACK_CLR"}:
            device = self._device_info()
            await self._ensure_alarm_tag_discovery(
                client, self.prefs.discovery_prefix, prefix, device, event.tag
            )
