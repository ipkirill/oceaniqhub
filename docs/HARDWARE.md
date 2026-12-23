# Raspberry Pi hardware backend

OceaniqHub can read real sensors and drive relays on a Raspberry Pi. Local Mac/dev stays on `SENSOR_BACKEND=mock`.

## Enable on the Pi

```bash
# Raspberry Pi OS
sudo raspi-config
# Interface Options → enable I2C and 1-Wire

cd /path/to/OceaniqHub
.venv/bin/pip install -r backend/requirements.txt -r backend/requirements-pi.txt
```

`.env`:

```env
ENVIRONMENT=pi
SENSOR_BACKEND=hardware
# HARDWARE_CONFIG=config/hardware.json   # optional override
```

Restart the hub. Settings → Host shows GPIO / ADS1115 / 1-Wire status. Missing chips report sensors as **offline** — the hub keeps running.

## Default BOM (`config/hardware.json`)

| Function | Interface | Default |
|---|---|---|
| Water temperature | DS18B20 (1-Wire) | first ROM on bus |
| Cabinet temperature | DS18B20 | disabled |
| Leak rope | GPIO BCM **17** | active HIGH, pull-up |
| Sump float LOW | GPIO BCM **27** | active HIGH, pull-up |
| Sump float HIGH | GPIO BCM **22** | active HIGH, pull-up |
| pH | ADS1115 ch0 | `value = V * scale + offset` |
| ORP | ADS1115 ch1 | mV via scale/offset |
| Conductivity → salinity / SG | ADS1115 ch2 | µS/cm → ppt via `conductivity_to_ppt` |
| Heater relay | GPIO BCM **5** | active LOW |
| Cooler relay | GPIO BCM **6** | active LOW |
| Top-off relay | GPIO BCM **13** | active LOW |

Sump **level %** is derived from the float pair when no continuous level sensor is wired. Room climate, top-off jug %, return current, and system power stay offline until you add drivers.

## Calibration

Probe boards rarely output engineering units directly. Edit ADS channel `scale` / `offset` in `hardware.json`:

```text
value = volts * scale + offset
```

Example: if pH board outputs ~1.65 V at pH 7 and ~2.0 V at pH 10, fit scale/offset accordingly. ORP and EC boards similarly. Use Settings → Probes for calibration **dates**; electrical scale stays in hardware.json.

Pin `water_temp.rom` to a specific `28-…` id when multiple DS18B20 are on the bus (`ls /sys/bus/w1/devices`).

## Relays / safety

- Hub drives `heater` / `cooler` / `ato` relays when those device roles change power (auto logic or manual override).
- On shutdown the backend attempts to turn relays **OFF**.
- Prefer SSR/relay boards with opto isolation. Keep heaters on a thermal fuse / independent thermostat where possible.
- Active-low is the default (`active_low: true`) for common relay HATs — flip if your board is active-high.

## API

`GET /api/hardware` — driver backends, detected 1-Wire ROMs, channel/relay errors, pin map summary.

## Files

- [`backend/app/sensors/hw/`](../backend/app/sensors/hw/) — drivers
- [`config/hardware.json`](../config/hardware.json) — pin map
- [`backend/requirements-pi.txt`](../backend/requirements-pi.txt) — optional Pi packages
