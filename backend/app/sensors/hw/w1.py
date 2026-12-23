"""DS18B20 via Linux 1-Wire sysfs (/sys/bus/w1/devices/)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("oceaniqhub.hardware.w1")

W1_ROOT = Path("/sys/bus/w1/devices")


def list_w1_roms() -> list[str]:
    if not W1_ROOT.exists():
        return []
    roms: list[str] = []
    for p in sorted(W1_ROOT.iterdir()):
        name = p.name
        if name.startswith("w1_bus_master"):
            continue
        if (p / "w1_slave").exists() or (p / "temperature").exists():
            roms.append(name)
    return roms


def read_ds18b20_c(rom: str = "") -> tuple[Optional[float], Optional[str]]:
    """Return (celsius, error). Empty rom picks the first device."""
    try:
        if not W1_ROOT.exists():
            return None, "1-Wire sysfs missing (enable with raspi-config)"
        target = rom.strip()
        if not target:
            roms = list_w1_roms()
            if not roms:
                return None, "no DS18B20 found on 1-Wire bus"
            target = roms[0]
        base = W1_ROOT / target
        temp_path = base / "temperature"
        if temp_path.exists():
            raw = temp_path.read_text(encoding="utf-8").strip()
            # millidegrees C
            return int(raw) / 1000.0, None
        slave = base / "w1_slave"
        if not slave.exists():
            return None, f"device {target} not found"
        text = slave.read_text(encoding="utf-8")
        if "YES" not in text.split("\n")[0]:
            return None, f"CRC fail on {target}"
        for line in text.splitlines():
            if "t=" in line:
                milli = int(line.split("t=")[-1].strip())
                return milli / 1000.0, None
        return None, f"no temperature in {target}"
    except Exception as exc:
        logger.debug("DS18B20 read failed: %s", exc)
        return None, str(exc)
