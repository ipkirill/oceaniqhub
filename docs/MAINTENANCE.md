# Skimmer cup / maintenance reminders

Interval timers for the skimmer collection cup (on the skimmer device) plus a short list of general tank chores. Both raise **Caution** alarms when overdue; no sensors required.

## Skimmer cup

Fields on `SkimmerConfig`:

| Field | Default | Meaning |
|---|---|---|
| `cup_clean_interval_days` | 7 | Days between cleans |
| `last_cup_clean_on` | date | Last empty/clean |
| `cup_level_pct` | 0 | Manual fill estimate 0–100 |
| `cup_level_alarm_pct` | 80 | Caution when level ≥ this |

Each hub tick evaluates:

| Condition | Tag | Code | Priority |
|---|---|---|---|
| days since clean ≥ interval (or never cleaned) | `SKIMMER_CUP` | `skimmer_cup_due` | Caution |
| `cup_level_pct ≥ cup_level_alarm_pct` | `SKIMMER_CUP_LEVEL` | `skimmer_cup_level` | Caution |

Device command `cup_cleaned` with optional `{ level_pct?: 0 }`:

- sets `last_cup_clean_on` to today
- sets `cup_level_pct` (default 0)
- journal `skimmer_cup_cleaned`
- persists via the device registry

Runtime skimmer `detail`: `days_since_cup_clean`, `days_until_due`, `cup_level_pct`, `cup_due`, `cup_level_high`.

Derived metric `skimmer_cup_days` (hint `due` when overdue).

Night-off for the skimmer is unchanged.

## General maintenance tasks

Module `backend/app/services/maintenance.py` → `config/maintenance.json`.

Defaults (skimmer cup is **not** duplicated here):

| id | Label | Interval |
|---|---|---|
| `filter_socks` | Filter socks | 14d |
| `glass` | Glass clean | 7d |
| `sump_check` | Sump check | 30d |

Entry: `id`, `label`, `interval_days`, `last_done_on`.

### API

| Method | Path | Body |
|---|---|---|
| GET | `/api/maintenance` | — |
| POST | `/api/maintenance/{id}/done` | `{ on? }` (ISO date, default today) |
| PATCH | `/api/maintenance/{id}` | `{ label?, interval_days?, last_done_on? }` |

When overdue: Caution tag `MAINT_{ID}` / code `maintenance_due`. Journal on done: `maintenance_done`.

## UI

- **Device page (skimmer):** last clean date, level %, alarm %, live days/level strip, **Cup cleaned**
- **Dashboard:** derived cup chip; Maintenance section (list + Done); equipment row shows `cup Xd`
- **Settings equipment row:** short `cup Xd` hint

## Out of scope

Cup level sensor, auto skimmer shutoff on level, cup photos.
