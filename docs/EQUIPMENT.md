# Equipment

## UX

Equipment lives under **Settings** (not a top-level nav item).

1. Settings → **Add equipment**
2. Pick type (Jebao pump / wavemaker / doser / skimmer / heater / cooler / auto top-off / lights / Radion)
3. Name + driver (`mock` / `tcp`) + host/port (lights: BLE address on device page)
4. Opens device settings page
5. Device appears on the **Dashboard** with live readings (online / power / speed / mode) and toggle

One device per control **role** (e.g. only one return pump slot). Remove to free the slot.

## Persistence

`config/devices.json` — starts empty on fresh install.

## API

- `GET /api/devices/catalog`
- `GET /api/devices`
- `POST /api/devices` `{ kind, label?, driver?, host?, port? }`
- `DELETE /api/devices/{id}`
- `PATCH /api/devices/{id}`
- `POST /api/devices/{id}/command`

## Drivers

| Driver | Now |
|---|---|
| `mock` | Online, accepts power/speed/mode |
| `tcp` | Host/port saved; real TCP later |
| lights `radion_ble` / `mock` | Radion BLE mock bridge — see `docs/RADION.md` |
