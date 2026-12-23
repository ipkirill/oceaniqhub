# Water-change planner

Volume / salt calculator, session checklist, and water-change log. Completing a change updates `last_water_change_on` and clears the due reminder.

## Calculator

| Input | Source |
|---|---|
| System volume L | `tank_volume_l` |
| % change | UI (default `last_water_change_pct`) |
| Salt rate g/L | `salt_g_per_l` (default 35) |

Outputs:

- `volume_l = tank_volume_l × pct / 100`
- `salt_g = volume_l × salt_g_per_l`

Also shows target salinity (`target_salinity_ppt`) and mix temperature hint (`target_temp_c`).

## Checklist

Fixed steps (session UI only — not persisted):

1. RO/DI ready  
2. Salt mixed and aged  
3. Temp / salinity close to tank  
4. Drain  
5. Fill  
6. Check salinity  
7. Log the change  

Clears when you press **Water change done**.

## Log

`config/water_changes.json` — `WaterChangeEntry`: `id`, `done_on`, `pct`, `volume_l`, `salt_g`, `note`.

`POST /api/water-changes` creates an entry and sets:

- `last_water_change_on`
- `last_water_change_pct`

→ `days_since_wc` resets and Caution `water_change_due` clears on the next tick.

## API

| Method | Path |
|---|---|
| GET | `/api/water-changes?days=` |
| GET | `/api/water-changes/preview?pct=` |
| POST | `/api/water-changes` |
| DELETE | `/api/water-changes/{id}` |

Journal: `water_change_logged`, `water_change_deleted`.

## UI

Route `/water-change`, nav **Water change** / **Подмена**. Dashboard `days_since_wc` links here; Settings holds interval, usual %, salt g/L.
