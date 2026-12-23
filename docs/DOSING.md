# Hub-side dosing schedule

The hub runs Alk / Ca / Mg doses from each doser channel’s `dose_times`, with inter-channel delays and bottle remaining — including mock / Jebao drivers. Config lives on the doser equipment page (`DoserConfig`).

## Dose math

Per enabled channel, each scheduled `HH:MM` slot:

`ml = (ml_per_day / max(len(dose_times), 1)) × calibration_factor`

Pulse duration (mock pump window):

`duration_sec = max(1, (ml / ml_per_minute) × 60)`

Channels enqueue with `inter_channel_delay_sec` between the end of one pulse and the start of the next.

## Tick behaviour

Every hub tick (after control logic):

1. Complete any active dose whose window ended → subtract `ml` from `remaining_ml`, journal `dose_dispensed`, mark the fire key.
2. If not paused and mode is **Normal**, scan enabled channels for local-time crossings of `dose_times` (no boot catch-up dump — past slots are marked fired).
3. Start the next queued item when `due_at ≤ now` and nothing is active.
4. If `remaining_ml < ml`, skip the dose, journal `dose_skipped_empty`, raise Warning `dose_bottle_empty` (tag `DOSE_{CHANNEL}`).

## Pause rules

Dosing is paused when the doser is powered off / disabled, or:

| Mode | Flag |
|---|---|
| Feed | `pause_on_feed` |
| Maintenance | `pause_on_maintenance` |
| Emergency | `pause_on_emergency` |

While paused, the schedule does not enqueue new slots and the queue does not start; an already-running pulse still finishes and depletes the bottle.

## Alarms

| Code | Priority | When |
|---|---|---|
| `dose_bottle_low` | Caution | `remaining_ml ≤ low_level_ml` |
| `dose_bottle_empty` | Warning | Dose skipped because bottle empty |

Tags: `DOSE_ALK`, `DOSE_CA`, `DOSE_MG` (from channel id).

## Commands

`POST /api/devices/{id}/command`:

| Action | Params |
|---|---|
| `dose_now` | `{ channel_id }` — enqueue one pulse (slot-sized ml) |
| `refill_bottle` | `{ channel_id, remaining_ml? }` — default full `bottle_ml`; clears empty-skip |

## Runtime detail

Published on the doser device:

- `paused`, `active`, `queue`, `next_dose`
- `channels[]`: `id`, `name`, `remaining_ml`, `bottle_ml`, `low_level_ml`, `ml_per_day`, `days_left` (`remaining / ml_per_day`), `low`

## Defaults

Alk 24 ml/day @ 10:00 + 18:00, Ca 20 @ 10:30 + 18:30, Mg 5 @ 11:00, inter-channel delay 30 s.
