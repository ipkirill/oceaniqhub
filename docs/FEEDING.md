# Feeding assistant

Preset feed scenes on top of hub Feed mode: start with a duration, extend, mark food landed, end early — auto-resume to Normal when the timer expires.

## Presets

| id | Minutes |
|---|---|
| `quick` | 5 |
| `normal` | `feed_duration_min` (Settings, default 15) |
| `long` | 30 |
| `custom` | explicit `minutes` in the start request |

`POST /api/mode` with `feed` still works and starts the **normal** preset.

## Behaviour while FEED

Unchanged control logic: wavemaker + auto top-off paused; lights may dim if configured; thermal protection stays on. Timer lives in `_feed_until`.

## API

| Method | Path | Body |
|---|---|---|
| POST | `/api/feed/start` | `{ preset?, minutes?, note? }` |
| POST | `/api/feed/extend` | `{ minutes }` (default 5) |
| POST | `/api/feed/end` | — |
| POST | `/api/feed/food-landed` | `{ note? }` (requires active feed) |
| GET | `/api/feed/log?limit=` | recent sessions |

`ModeState` includes `feed_remaining_sec`, `feed_preset`, `feed_note`.

## Log

`config/feed_log.json` — `FeedSession`: `id`, `started_at`, `preset`, `minutes`, `ended_at`, `note`, `food_landed_at`, `food_note`.

End via timer, **End feed**, or leaving Feed for Normal/Maintenance/Emergency sets `ended_at`.

Journal: `feed_started`, `feed_extended`, `feed_ended`, `food_landed` (+ existing `mode_changed`).

## UI

Dashboard mode strip: Quick / Normal / Long when idle; while feeding — countdown, **+5 min**, **Food landed**, **End feed**. Compact “Feeding” section lists the last few sessions.
