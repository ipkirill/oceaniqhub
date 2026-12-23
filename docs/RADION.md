# Radion BLE bridge

OceaniqHub drives EcoTech-style lights through a **Radion bridge** abstraction.

Today: **mock BLE** (same idea as Jebao mock TCP).  
Later on Pi: real BLE GATT behind the same commands. Full Mobius spectrum editor is deferred.

## Scenes

Hub picks a scene each control tick:

| Scene | When | Output |
|---|---|---|
| `schedule` | Normal / maintenance, inside photoperiod | `intensity_pct` |
| `moon` | Outside photoperiod + moon mode ON | `moon_pct` |
| `off` | Outside photoperiod, moon OFF | `0` |
| `feed` | Feed mode + apply feed dim | `feed_dim_pct` |
| `emergency` | Emergency + apply emergency dim | `emergency_dim_pct` (0 = off) |
| `manual` | Device page force commands | operator value |

Scene transitions are journaled (`equipment` / `lights_scene`).

## Config (`LightsConfig`)

- `driver`: `radion_ble` (default) | `mock` | `schedule`
- `model`: XR15 / XR30 / G5 / G6 / other
- `ble_address`: mock MAC string
- Photoperiod: `schedule_on` / `schedule_off`
- `intensity_pct`, `feed_dim_pct`, `apply_feed_dim`
- `emergency_off`, `emergency_dim_pct`
- `moon_mode`, `moon_pct`

Add equipment in **Settings → Lights**. Device page: `/settings/equipment/{id}`.

## Commands

`POST /api/devices/{id}/command`

| Action | Params | Effect |
|---|---|---|
| `power` | `{ on }` | On → intensity / Off → 0 |
| `set_intensity` | `{ intensity_pct }` | Manual scene |
| `feed_dim` | optional `{ pct }` | Force feed scene |
| `moon` | optional `{ pct }` | Force moon + enable moon mode |
| `clear_override` | — | Back toward schedule / off |
| `simulate_online` / `simulate_offline` | — | Mock link |
| `reconnect` | — | Re-bind mock BLE address |

Manual force commands (`feed_dim`, `moon`, `set_intensity`) set a **hold** so the hub does not overwrite them on the next tick. `clear_override`, Feed mode, and Emergency clear the hold.

## Module map

- [`backend/app/devices/radion.py`](../backend/app/devices/radion.py) — `MockRadionBridge`
- [`backend/app/devices/registry.py`](../backend/app/devices/registry.py) — bridge per lights device
- [`backend/app/services/hub.py`](../backend/app/services/hub.py) — `_apply_lights_scene`

## Out of scope (for now)

- Real EcoTech / Mobius BLE GATT
- Per-channel spectrum / color points
- Multi-fixture groups
