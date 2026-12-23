from __future__ import annotations

import json
from pathlib import Path

from app.core.config import ROOT
from app.devices.models import DeviceConfig, DevicesFile, default_devices

DEVICES_PATH = ROOT / "config" / "devices.json"


def load_devices() -> list[DeviceConfig]:
    if not DEVICES_PATH.exists():
        devices = default_devices()
        save_devices(devices)
        return devices
    try:
        raw = json.loads(DEVICES_PATH.read_text(encoding="utf-8"))
        file = DevicesFile.model_validate(raw)
        if not file.devices:
            devices = default_devices()
            save_devices(devices)
            return devices
        return file.devices
    except Exception:
        devices = default_devices()
        save_devices(devices)
        return devices


def save_devices(devices: list[DeviceConfig]) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = DevicesFile(devices=devices).model_dump(mode="json")
    write_config(DEVICES_PATH, payload, category=PersistCategory.ESSENTIAL, kind="devices")
