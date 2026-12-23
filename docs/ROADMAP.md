# OceaniqHub — roadmap

Ordered backlog. Finish the current item, then move to the next.

## Architecture note

**One Raspberry Pi = one aquarium.** The hub is single-tank locally. Multi-aquarium access is **only** via future Oceaniq Cloud (one user account → many tanks; each tank enrolls one hub device). Local multi-tank on one Pi is **not** planned.

## Done

### 1. Alarms
See `docs/ALARMS.md`.

### 2. Event journal
See `docs/JOURNAL.md`.

### 3. Telegram / push notifications
See `docs/TELEGRAM.md`. Enable with `TELEGRAM_*` in `.env`.

### 4. Jebao local TCP driver (mock scaffold)
See `docs/EQUIPMENT.md`. Mock driver + per-device settings pages; real TCP when hardware is chosen.

### 5. Radion BLE bridge
See `docs/RADION.md`. Mock BLE: schedule / feed dim / emergency dim + status in UI. Real BLE + Mobius spectrum later.

### 6. Probe calibration & aging
See `docs/PROBES.md`. pH / EC / ORP last cal, intervals, aging Caution alarms, Settings UI.

### 7. Auto top-off (ATO) advanced safeguards
See `docs/ATO.md`. Max run, cooldown, salinity-rise lockout, jug litres / days remaining.

### 8. Hub-side dosing schedule
See `docs/DOSING.md`. Alk / Ca / Mg ml/day, inter-channel delays, bottle remaining — hub-driven (mock/Jebao).

### 9. Manual test log + trends
See `docs/TESTS.md`. dKH / Ca / Mg / NO₃ / PO₄ entries, 30/90-day charts, weekly drift hints.

### 10. Water-change planner
See `docs/WATER_CHANGE.md`. Volume calculator, salt mix checklist, reminder tied to interval.

### 11. Feeding assistant
See `docs/FEEDING.md`. Preset feed scenes + auto-resume; optional “food landed” note.

### 12. Skimmer cup / maintenance reminders
See `docs/MAINTENANCE.md`. Cup interval / level Caution alarms + general chores list.

### 13. Photo / visual log
See `docs/PHOTOS.md`. Upload + mock shots, date gallery, A/B compare; SD rotation + cloud meta enqueue.

### 14. Raspberry Pi hardware backend
See `docs/HARDWARE.md`. DS18B20 / GPIO floats+leak / ADS1115 chemistry / GPIO relays; offline-safe when chips missing.

### 17. Scenes
See `docs/SCENES.md`. Night + Exhibit (выставочный) on the mode strip; Feed / Maintenance unchanged.

### 18. Export / backup
See `docs/EXPORT.md`. Local JSON snapshot + CSV (tests / alarms / journal); Settings → Export.

### 19. Advanced chemistry helpers
See `docs/CHEMISTRY.md`. Ionic balance hints + Alk/Ca/Mg dose calculator on Tests; no doser write.

## Next (in order)

_(Roadmap catch-up complete for the local hub backlog listed above. Deferred items below.)_

## Explicitly deferred

- **Oceaniq Cloud Go server (#15)** — hub client + SD-wear already in-repo; Go multi-tank web/app later. Design: `docs/CLOUD.md`.
- **Local multi-tank (#16)** — rejected: one Pi ↔ one tank; multi-aquarium only through Oceaniq Cloud.
- Full lab analyzers (Alkatronic-class) as first-class drivers
- **Mandatory** cloud accounts / cloud lock-in (optional Oceaniq Cloud sync remains optional)
- Full Mobius spectrum editor parity early
- DIY PWM LED / DIY dosing pumps as the default path
