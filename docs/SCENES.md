# Scenes

Orchestration overlays for lights / wave on top of existing **modes**. Feed and Maintenance stay on the mode strip as before; **Night** and **Exhibit** (выставочный вид) are soft scenes on Normal.

There is no separate Scenes row in the UI — controls live in the dashboard mode strip.

## Built-ins

| id | Effect |
|---|---|
| `feed` | Starts normal feed preset (also via Feed 5m / Feed / Feed 30m) |
| `maintenance` | Enters maintenance mode |
| `night` | Normal + lights hold at moon % + wavemaker night speed; `night_minutes` (`0` = until clear) |
| `exhibit` | Выставочный вид: bright lights + strong wave; default `exhibit_minutes=120`. Legacy API alias: `party` |
| `normal` | Clears overlay / ends feed / leaves maintenance |

Emergency is unchanged.

## Prefs

`config/scenes.json`:

```json
{
  "night_minutes": 0,
  "exhibit_minutes": 120,
  "night_light_pct": null,
  "exhibit_light_pct": 100,
  "night_wave_pct": null,
  "exhibit_wave_pct": null
}
```

`null` light/wave values fall back to device `moon_pct` / `night_speed_pct` / `max_speed_pct`. Old `party_*` keys migrate automatically.

## API

| Method | Path |
|---|---|
| GET | `/api/scenes` |
| POST | `/api/scenes/{id}` |
| POST | `/api/scenes/clear` |

Writes require admin. Snapshot includes `scene: { id, label, until, remaining_sec }`.
