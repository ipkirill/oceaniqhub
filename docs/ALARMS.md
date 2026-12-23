# Alarms

An alarm stays on screen until someone accepts it and its cause is gone. The interface shows plain words (New, Accepted, Signal); the codes below are what the API and Home Assistant use.

## States

| State | Meaning |
|---|---|
| `NORMAL` | No active condition (row not shown) |
| `UNACK` | Condition active, not acknowledged |
| `ACK` | Condition still active, operator ACKed |
| `CLEARED_UNACK` | Condition cleared, still needs ACK |

Flow: `NORMAL → UNACK → ACK → NORMAL`, or `UNACK → CLEARED_UNACK → NORMAL` after ACK.

## Priorities

- **E** Emergency (leak, emergency latch)
- **A** Alarm (HIGH float, critical sensors, top-off jug critical, return pump)
- **W** Warning (LOW float, warn sensors, top-off daily limit)
- **C** Caution (water-change due)

## Operator actions

- **Accept** / **Accept all** — acknowledge (`ACK`) new rows
- **Turn signal off** — mute the signal (`horn`) only; the alarm stays

Horn = `unack_count > 0 && !horn_silence`. Silence auto-clears when unack returns to 0.

## API

- `GET /api/alarms`
- `POST /api/alarms/{tag}/ack`
- `POST /api/alarms/ack_all`
- `POST /api/alarms/horn_silence` `{ "silenced": true }`

### Alarm lab (Settings)

Toggle scenarios on/off without one-shot fire-and-forget:

- `GET /api/lab` — catalog + active flags
- `POST /api/lab/{scenario_id}` `{ "active": true|false }`
- `POST /api/lab/reset` — clear all injects, forced tags, emergency latch

Sensor scenarios (leak, sump, top-off, temp) lock mock injects until turned off. Forced scenarios (`ph_low`, `test_e`, …) inject conditions without changing sensors. Cleared conditions follow the normal flow (`CLEARED_UNACK` until ACK).

Live snapshot includes `alarms` + `alarm_panel` over WebSocket.

## Home Assistant

When **Settings → Home Assistant → Alarms** sync is on, the MQTT bridge publishes the alarm panel, horn, and a `binary_sensor` per tag. See `docs/HA.md`.

## UI

- Dashboard: compact banner + top active rows → link to `/alarms`
- `/alarms`: banner, stats, table, ACK controls, history
