"""Host / Raspberry Pi system status (stdlib only)."""

from __future__ import annotations

import os
import platform
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

_BOOT_MONO = time.monotonic()
_PROC_STAT_PREV: Optional[tuple[float, float]] = None  # (idle, total)


class HostStatus(BaseModel):
    hostname: str
    platform: str
    arch: str
    os_release: str = ""
    is_raspberry_pi: bool = False
    ipv4: list[str] = Field(default_factory=list)
    cpu_count: int = 0
    load_1: Optional[float] = None
    load_5: Optional[float] = None
    load_15: Optional[float] = None
    cpu_pct: Optional[float] = None
    cpu_temp_c: Optional[float] = None
    mem_total_mb: Optional[float] = None
    mem_used_mb: Optional[float] = None
    mem_pct: Optional[float] = None
    disk_total_gb: Optional[float] = None
    disk_used_gb: Optional[float] = None
    disk_pct: Optional[float] = None
    uptime_sec: Optional[int] = None
    hub_uptime_sec: int = 0
    app_version: str = ""
    environment: str = ""
    sensor_backend: str = ""
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def _ipv4_addrs() -> list[str]:
    found: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in found:
                found.append(ip)
    except OSError:
        pass
    # Prefer primary route address when available
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            primary = s.getsockname()[0]
            if primary and primary not in found and not primary.startswith("127."):
                found.insert(0, primary)
    except OSError:
        pass
    return found


def _load_avg() -> tuple[Optional[float], Optional[float], Optional[float]]:
    try:
        a, b, c = os.getloadavg()
        return round(a, 2), round(b, 2), round(c, 2)
    except (AttributeError, OSError):
        return None, None, None


def _cpu_pct_linux() -> Optional[float]:
    """Instantaneous CPU % from /proc/stat deltas (vs previous call)."""
    global _PROC_STAT_PREV
    path = Path("/proc/stat")
    if not path.exists():
        return None
    try:
        line = path.read_text(encoding="utf-8").splitlines()[0]
        parts = line.split()
        # cpu user nice system idle iowait irq softirq steal …
        nums = [int(x) for x in parts[1:8]]
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
        total = sum(nums)
    except (OSError, ValueError, IndexError):
        return None
    prev = _PROC_STAT_PREV
    _PROC_STAT_PREV = (float(idle), float(total))
    if prev is None:
        return None
    d_idle = idle - prev[0]
    d_total = total - prev[1]
    if d_total <= 0:
        return None
    return round(max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0)), 1)


def _cpu_temp_c() -> Optional[float]:
    candidates = [
        Path("/sys/class/thermal/thermal_zone0/temp"),
        Path("/sys/devices/virtual/thermal/thermal_zone0/temp"),
    ]
    for p in candidates:
        if not p.exists():
            continue
        try:
            raw = int(p.read_text(encoding="utf-8").strip())
            # millidegrees on Pi / most Linux boards
            return round(raw / 1000.0 if raw > 200 else float(raw), 1)
        except (OSError, ValueError):
            continue
    return None


def _mem_linux() -> tuple[Optional[float], Optional[float], Optional[float]]:
    path = Path("/proc/meminfo")
    if not path.exists():
        return None, None, None
    try:
        data: dict[str, int] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if ":" not in line:
                continue
            key, rest = line.split(":", 1)
            data[key] = int(rest.strip().split()[0])  # kB
        total = data.get("MemTotal")
        avail = data.get("MemAvailable")
        if total is None:
            return None, None, None
        if avail is None:
            free = data.get("MemFree", 0)
            buffers = data.get("Buffers", 0)
            cached = data.get("Cached", 0)
            avail = free + buffers + cached
        used = max(0, total - avail)
        total_mb = round(total / 1024.0, 1)
        used_mb = round(used / 1024.0, 1)
        pct = round(used / total * 100.0, 1) if total else None
        return total_mb, used_mb, pct
    except (OSError, ValueError):
        return None, None, None


def _mem_darwin() -> tuple[Optional[float], Optional[float], Optional[float]]:
    try:
        import subprocess

        out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
        total = int(out)
        vm = subprocess.check_output(["vm_stat"], text=True)
        page = 4096
        stats: dict[str, int] = {}
        for line in vm.splitlines():
            if "page size of" in line.lower():
                digits = "".join(ch for ch in line if ch.isdigit())
                if digits:
                    page = int(digits)
                continue
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            digits = "".join(ch for ch in v if ch.isdigit())
            if digits:
                stats[k.strip()] = int(digits)
        free = (
            stats.get("Pages free", 0)
            + stats.get("Pages inactive", 0)
            + stats.get("Pages speculative", 0)
        ) * page
        used = max(0, total - free)
        total_mb = round(total / (1024**2), 1)
        used_mb = round(used / (1024**2), 1)
        pct = round(used / total * 100.0, 1) if total else None
        return total_mb, used_mb, pct
    except Exception:
        return None, None, None


def _disk(path: str = "/") -> tuple[Optional[float], Optional[float], Optional[float]]:
    try:
        usage = os.statvfs(path)
        total = usage.f_blocks * usage.f_frsize
        free = usage.f_bavail * usage.f_frsize
        used = total - free
        if total <= 0:
            return None, None, None
        return (
            round(total / (1024**3), 2),
            round(used / (1024**3), 2),
            round(used / total * 100.0, 1),
        )
    except OSError:
        return None, None, None


def _uptime_sec() -> Optional[int]:
    path = Path("/proc/uptime")
    if path.exists():
        try:
            return int(float(path.read_text(encoding="utf-8").split()[0]))
        except (OSError, ValueError, IndexError):
            pass
    if platform.system() == "Darwin":
        try:
            import subprocess

            out = subprocess.check_output(["sysctl", "-n", "kern.boottime"], text=True)
            sec = int(out.split("sec =")[1].split(",")[0].strip())
            return max(0, int(time.time()) - sec)
        except Exception:
            pass
    return None


def _is_raspberry_pi() -> bool:
    model = Path("/proc/device-tree/model")
    if model.exists():
        try:
            text = model.read_text(encoding="utf-8", errors="ignore")
            return "raspberry" in text.lower()
        except OSError:
            pass
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        try:
            return "Raspberry Pi" in cpuinfo.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass
    return False


def _os_release() -> str:
    pretty = Path("/etc/os-release")
    if pretty.exists():
        try:
            for line in pretty.read_text(encoding="utf-8").splitlines():
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
    return f"{platform.system()} {platform.release()}"


def collect_host_status(
    *,
    app_version: str = "",
    environment: str = "",
    sensor_backend: str = "",
) -> HostStatus:
    load1, load5, load15 = _load_avg()
    cpu_pct = _cpu_pct_linux()
    if cpu_pct is None and load1 is not None:
        cpus = os.cpu_count() or 1
        cpu_pct = round(min(100.0, (load1 / cpus) * 100.0), 1)
    mem_total, mem_used, mem_pct = _mem_linux()
    if mem_total is None and platform.system() == "Darwin":
        mem_total, mem_used, mem_pct = _mem_darwin()
    disk_total, disk_used, disk_pct = _disk("/")
    return HostStatus(
        hostname=socket.gethostname(),
        platform=platform.system(),
        arch=platform.machine(),
        os_release=_os_release(),
        is_raspberry_pi=_is_raspberry_pi(),
        ipv4=_ipv4_addrs(),
        cpu_count=os.cpu_count() or 0,
        load_1=load1,
        load_5=load5,
        load_15=load15,
        cpu_pct=cpu_pct,
        cpu_temp_c=_cpu_temp_c(),
        mem_total_mb=mem_total,
        mem_used_mb=mem_used,
        mem_pct=mem_pct,
        disk_total_gb=disk_total,
        disk_used_gb=disk_used,
        disk_pct=disk_pct,
        uptime_sec=_uptime_sec(),
        hub_uptime_sec=int(time.monotonic() - _BOOT_MONO),
        app_version=app_version,
        environment=environment,
        sensor_backend=sensor_backend,
    )


def host_status_dict(**kwargs: Any) -> dict[str, Any]:
    return collect_host_status(**kwargs).model_dump(mode="json")
