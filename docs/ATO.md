# Auto top-off (ATO) — advanced safeguards

**ATO** = *Auto Top-Off* — автодолив пресной воды (RO/DI), чтобы компенсировать испарение и держать солёность стабильной.

Hub-side supervision for auto top-off. Device knobs live on the auto top-off equipment page; the hub enforces them every control tick.

## Safeguards

| Safeguard | Behavior |
|---|---|
| Float HIGH | Top-off OFF |
| Jug % ≤ alarm | Top-off OFF |
| Daily ml limit | Top-off OFF + Warning `ATO_DAILY_LIMIT` |
| Max run / cycle | Continuous ON capped at `max_run_sec` → OFF + cooldown |
| Cooldown | After cycle end or max-run, top-off stays OFF for `cooldown_sec` |
| Salinity-rise lockout | If salinity rises ≥ `salinity_rise_ppt` from cycle baseline → Warning `ATO_SALINITY_LOCK` until recovery or Clear |

Max-run cooldown also raises Warning `ATO_CYCLE_LIMIT` while cooldown is active.

## Salinity lock clear

- Auto: salinity ≤ baseline + `0.25 × rise`
- Operator: device command `clear_ato_lock`
- Mode **Normal**: clears lock

## Estimates

- `ato_reservoir_l` = `reservoir_capacity_l × (jug_% / 100)`
- `ato_days_remaining` = litres / evaporation L/day (from today’s top-off ml extrapolated) — omitted if evaporation &lt; 0.05 L/day

Published on snapshot `derived` and auto top-off `runtime.detail`.

## Runtime detail

`cycle_sec`, `cooldown_remaining_sec`, `salinity_locked`, `block_reason`, `reservoir_l`, `days_remaining`, `max_run_sec`, `capacity_l`

## Defaults

`max_run_sec=45`, `cooldown_sec=120`, `salinity_rise_ppt=0.3`, `reservoir_capacity_l=10`
