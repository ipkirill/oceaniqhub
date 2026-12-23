# Manual test log

Kit readings for reef chemistry with history, 30/90-day trends and weekly drift hints.

## Metrics

| Field | Unit | Series key |
|---|---|---|
| `alk_dkh` | dKH | `alk` |
| `ca_ppm` | ppm | `ca` |
| `mg_ppm` | ppm | `mg` |
| `no3_ppm` | ppm | `no3` |
| `po4_ppm` | ppm | `po4` |

Each entry: `id`, `tested_on` (date), optional metrics, `note`. At least one metric required.

Persisted in `config/test_log.json`.

## Sync to parameters

Creating/updating/deleting entries refreshes **latest** values on `TankParameters`:

- Per metric: newest non-null reading in the log (`alk_dkh`, `ca_ppm`, `mg_ppm`, `no3_ppm`, `po4_ppm`)
- `chemistry_tested_on` = date of the newest entry overall

Settings can still override latest values without writing a log row. History lives only in the test log.

## Trends & drift

`GET /api/tests/trends?window=30|90`:

- `series` — dated points per metric inside the window
- `drift` — weekly Δ (latest vs nearest sample ~7 days earlier, lookback 14 days)

Thresholds for “moved”: Alk ≥ 0.3 dKH, Ca ≥ 15 ppm, Mg ≥ 30 ppm, NO₃ ≥ 2 ppm, PO₄ ≥ 0.02 ppm. Smaller changes → `stable`.

Non-stable drifts also appear on the dashboard as derived chips.

## API

| Method | Path |
|---|---|
| GET | `/api/tests?days=` |
| POST | `/api/tests` |
| PATCH | `/api/tests/{id}` |
| DELETE | `/api/tests/{id}` |
| GET | `/api/tests/trends?window=30\|90` |

Journal: `test_logged`, `test_updated`, `test_deleted` (category `parameters`).

## UI

Route `/tests` — form, **Helpers** (balance + dose calculator — see `docs/CHEMISTRY.md`), drift chips, SVG charts, history table. Nav **Tests**. Dashboard derived chemistry links here.
