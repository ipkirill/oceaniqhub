# Probe calibration & aging

Track calibration and service life for **pH**, **EC (conductivity)** and **ORP** probes.

This is an operator log + reminder system — not a hardware buffer wizard. Mark “calibrated today” after you run a real cal with Mobius / Atlas / etc.

## Defaults

| Probe | Cal interval | Expected life |
|---|---|---|
| pH | 30d | 365d |
| conductivity | 60d | 730d |
| ORP | 45d | 365d |

Fresh install seeds `last_calibrated_on` and `installed_on` to today (no instant alarms).

## Status

| Status | Meaning |
|---|---|
| `ok` | Within cal interval |
| `due_soon` | ≥ 80% of interval (UI chip only) |
| `overdue` | Past interval → Caution `probe_cal_due` |
| never calibrated | Caution `probe_never_cal` |
| `aging` | Installed age ≥ expected life → Caution `probe_aging` (wins over cal on same tag) |

One alarm tag per probe: `PROBE_PH`, `PROBE_EC`, `PROBE_ORP`.

## Persistence

`config/probes.json` via [`backend/app/services/probes.py`](../backend/app/services/probes.py).

## API

- `GET /api/probes`
- `PATCH /api/probes/{id}` — interval, life, installed_on, notes, last_calibrated_on
- `POST /api/probes/{id}/calibrate` `{ on?, notes? }`

Live snapshot includes `probes[]` over WebSocket.

## UI

- **Settings → Probe calibration** — mark calibrated, edit intervals/notes
- **Dashboard** sensor cards (pH / conductivity / ORP) — short `cal Nd` / `cal due` link
