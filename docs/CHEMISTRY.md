# Advanced chemistry helpers

Advisory ionic-balance hints and Alk / Ca / Mg dose-to-target calculator. Lives on the **Tests** page (`/tests`). Does **not** write to the doser schedule.

## Balance hints

From latest `TankParameters` (`alk_dkh`, `ca_ppm`, `mg_ppm`):

| Check | Soft ok | Warn outside |
|---|---|---|
| Alk | 7–9 dKH | 6.5–10 |
| Ca | 380–450 ppm | 360–480 |
| Mg | 1250–1400 ppm | 1200–1450 |
| Mg:Ca | ≈ 3.0× (±15%) | adjust Mg first |
| Alk vs Ca | — | high Alk + low Ca (or reverse) → ionic imbalance |

Hints are `{ code, severity, params }` for i18n (`chem.*` keys).

## Dose calculator

```
deficit = max(0, target − current)
ml = deficit × volume_l / strength
ml_per_day = ml / days
```

`strength` = units (dKH or ppm) raised by **1 ml** of product in **1 L** of water.

| Metric | Default strength | Ideal target |
|---|---|---|
| Alk | 0.1 dKH·L/ml | 8 dKH |
| Ca | 1.0 ppm·L/ml | 420 ppm |
| Mg | 1.0 ppm·L/ml | 1300 ppm |

Default spread: **7 days**. Override strength to match the bottle label.

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/api/chemistry/balance` | hints from hub params |
| GET | `/api/chemistry/dose-preview` | `metric`, `current`, `target`, `volume_l`, `strength`, `days` |
| GET | `/api/chemistry/defaults` | ideals / strengths / days |

Guest-readable (like water-change preview). No persistence, no journal on preview.

## UI

Tests → **Helpers**: balance chips + dose form with live preview. Explicit note that the doser is unchanged.

## Files

| Path | Role |
|---|---|
| `backend/app/services/chemistry_helpers.py` | Math + hint codes |
| `backend/app/api/routes.py` | `/api/chemistry/*` |
| `frontend/src/pages/TestsPage.tsx` | Helpers section |

## Out of scope

- Auto-apply to doser / `dose_now`
- NO₃ / PO₄ dosing
- Product catalog import
- Separate nav route
