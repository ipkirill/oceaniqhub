# Event journal

Operator-facing timeline, separate from the alarm history.

## What is logged

| Category | Examples |
|---|---|
| `system` | Hub start |
| `mode` | Feed / Maintenance / Normal / Emergency (incl. feed timer end) |
| `equipment` | Manual actuator override |
| `safety` | Leak emergency latch, top-off daily limit |
| `parameters` | Saved setpoint keys |

Heater/cooler auto cycles are **not** logged (noise).

## API

- `GET /api/journal?category=mode&limit=100`
- Also embedded in live snapshot as `journal` (newest first, ~80 rows)

## UI

- `/journal` — filter chips + timeline
- Dashboard — last few events + link
