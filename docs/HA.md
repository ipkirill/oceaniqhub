# Home Assistant (MQTT)

OceaniqHub talks to Home Assistant through **MQTT discovery**. Configure the broker under **Settings → Home Assistant** (`config/ha.json`). On first run the file is seeded from `MQTT_*` / `HA_DISCOVERY_PREFIX` in `.env`.

## What is published

| Sync toggle | Entities |
|---|---|
| Sensors | `sensor` per probe reading |
| Actuators | `switch` per controllable actuator |
| Derived | numeric derived metrics |
| Mode | operating mode + feed remaining |
| **Alarms** | panel sensor, horn `binary_sensor`, unack count, **one `binary_sensor` per alarm tag** |
| Alarm events | non-retained `oceaniqhub/alarms/event` (RAISE / ACK / CLEAR / …) |

Alarm tags: **ON** while `UNACK` / `ACK` / `CLEARED_UNACK`, **OFF** when cleared. Attributes include `priority`, `state`, `code`, `description`.

Filter which priorities go to HA with `alarm_priorities` (default `E,A,W,C`).

## Topics (defaults)

- Discovery: `homeassistant/.../oceaniqhub_*/config`
- State prefix: `oceaniqhub/`
- Alarm panel: `oceaniqhub/alarms/panel/state`
- Horn: `oceaniqhub/alarms/horn/state`
- Per tag: `oceaniqhub/alarms/tag/{tag}/state` + `/attr`
- Events: `oceaniqhub/alarms/event`

## API

- `GET /api/ha` — status (password masked)
- `PATCH /api/ha` — update prefs (admin); password write-only
- `POST /api/ha/test` — short broker connect test (admin)

## Quick start

1. MQTT broker reachable from the hub (Mosquitto / HA add-on).
2. Settings → Home Assistant → enable sync, set host/port, save password if needed.
3. Turn **Alarms (panel + per tag)** on.
4. In HA, entities appear under device **OceaniqHub**.

Env fallback (still supported for seed / headless):

```env
MQTT_ENABLED=true
MQTT_HOST=homeassistant.local
MQTT_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=
MQTT_TOPIC_PREFIX=oceaniqhub
HA_DISCOVERY_PREFIX=homeassistant
```

After the first start, **Settings UI / `config/ha.json` wins** over env for enablement and broker settings.
