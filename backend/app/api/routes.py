from datetime import date, datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from app.core.parameters import TankParameters
from app.sensors.models import ActuatorState, ModeState, OperatingMode, SensorHistory, SystemSnapshot
from app.devices.models import DeviceCatalogItem, DeviceSnapshot, device_catalog
from app.services.alarms import AlarmSnapshot
from app.services.journal import JournalEvent, JournalSeverity
from app.services.lab import LabState
from app.services.probes import ProbeSnapshot
from app.services.test_log import (
    TestEntry,
    TestEntryCreate,
    TestEntryUpdate,
    TrendsSnapshot,
)
from app.services.water_change import WaterChangeCreate, WaterChangeEntry
from app.services.chemistry_helpers import (
    BalanceSnapshot,
    DosePreview,
    build_balance,
    dose_preview,
    defaults_payload,
)
from app.services.feeding import (
    FeedExtendRequest,
    FeedSession,
    FeedStartRequest,
    FoodLandedRequest,
)
from app.services.maintenance import MaintenanceSnapshot, MaintenanceUpdate
from app.services.photo_log import PhotoEntry, PhotoMockRequest, PhotoUpdate
from app.services.scenes import ScenesCatalog
from app.services.export_backup import (
    alarms_csv,
    backup_json_bytes,
    filename_stamp,
    journal_csv,
    tests_csv,
)
from app.services.host_status import HostStatus, collect_host_status
from app.integrations.cloud import CloudPrefsUpdate, CloudStatus
from app.integrations.mqtt_ha import HaPrefsUpdate, HaStatus
from app.services.auth import (
    AuthSession,
    AuthStatus,
    CurrentRole,
    RequireAdmin,
    RequireDeveloper,
    Role,
    UnlockRequest,
    status_from_request,
    unlock_with_password,
)
from app import __version__


router = APIRouter(prefix="/api")


class ActuatorUpdate(BaseModel):
    on: bool


class LeakSim(BaseModel):
    active: bool


class LevelSim(BaseModel):
    percent: float = Field(ge=0, le=100)


class ReservoirSim(BaseModel):
    percent: float = Field(ge=0, le=100)


class TempBiasSim(BaseModel):
    delta_c: float = Field(ge=-5, le=5)


class LabScenarioUpdate(BaseModel):
    active: bool


class ModeUpdate(BaseModel):
    mode: OperatingMode
    reason: str = ""


class ParametersUpdate(BaseModel):
    hero_title: Optional[str] = None
    aquarium_description: Optional[str] = None
    system_description: Optional[str] = None
    tank_volume_l: Optional[int] = None
    target_temp_c: Optional[float] = None
    temp_hysteresis_c: Optional[float] = None
    temp_alarm_low_c: Optional[float] = None
    temp_alarm_high_c: Optional[float] = None
    cooler_on_above_c: Optional[float] = None
    target_salinity_ppt: Optional[float] = None
    salinity_alarm_low_ppt: Optional[float] = None
    salinity_alarm_high_ppt: Optional[float] = None
    ph_alarm_low: Optional[float] = None
    ph_alarm_high: Optional[float] = None
    orp_alarm_low_mv: Optional[float] = None
    orp_alarm_high_mv: Optional[float] = None
    ato_enabled: Optional[bool] = None
    ato_max_run_sec: Optional[int] = None
    ato_daily_ml_limit: Optional[int] = None
    ato_ml_per_minute: Optional[float] = None
    ato_reservoir_alarm_pct: Optional[float] = None
    lights_on: Optional[str] = None
    lights_off: Optional[str] = None
    skimmer_night_off: Optional[bool] = None
    skimmer_off_start: Optional[str] = None
    skimmer_off_end: Optional[str] = None
    feed_duration_min: Optional[int] = None
    maintenance_pumps_off: Optional[bool] = None
    alk_dkh: Optional[float] = None
    ca_ppm: Optional[float] = None
    mg_ppm: Optional[float] = None
    no3_ppm: Optional[float] = None
    po4_ppm: Optional[float] = None
    chemistry_tested_on: Optional[date] = None
    last_water_change_on: Optional[date] = None
    water_change_interval_days: Optional[int] = None
    last_water_change_pct: Optional[float] = None
    salt_g_per_l: Optional[float] = None


class ProbeUpdate(BaseModel):
    last_calibrated_on: Optional[date] = None
    interval_days: Optional[int] = Field(default=None, ge=1, le=3650)
    installed_on: Optional[date] = None
    expected_life_days: Optional[int] = Field(default=None, ge=1, le=3650)
    notes: Optional[str] = None
    label: Optional[str] = None


class ProbeCalibrate(BaseModel):
    on: Optional[date] = None
    notes: Optional[str] = None


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "oceaniqhub"}


@router.get("/auth/me", response_model=AuthStatus)
async def auth_me(
    status: Annotated[AuthStatus, Depends(status_from_request)],
) -> AuthStatus:
    return status


@router.post("/auth/unlock", response_model=AuthSession)
async def auth_unlock(body: UnlockRequest, request: Request) -> AuthSession:
    settings = request.app.state.settings
    session = unlock_with_password(body.password, settings)
    hub = request.app.state.hub
    hub.journal.log(
        "system",
        "auth_unlock",
        f"Unlocked as {session.role.value}",
        params={"role": session.role.value},
    )
    return session


@router.post("/auth/lock", response_model=AuthStatus)
async def auth_lock(request: Request, role: CurrentRole) -> AuthStatus:
    # Client discards token; endpoint exists for symmetry / journaling
    if role != Role.GUEST:
        request.app.state.hub.journal.log(
            "system",
            "auth_lock",
            "Session locked to guest",
            params={"from_role": role.value},
        )
    settings = request.app.state.settings
    return AuthStatus(
        role=Role.GUEST,
        expires_at=0,
        admin_configured=bool((settings.auth_admin_password or "").strip()),
        developer_configured=bool((settings.auth_developer_password or "").strip()),
    )


@router.get("/system", response_model=HostStatus)
async def system_host(request: Request) -> HostStatus:
    settings = request.app.state.settings
    return collect_host_status(
        app_version=__version__,
        environment=settings.environment,
        sensor_backend=settings.sensor_backend,
    )


class HardwareStatus(BaseModel):
    backend: str
    gpio: str = ""
    gpio_error: Optional[str] = None
    ads: str = ""
    ads_error: Optional[str] = None
    w1_roms: list[str] = Field(default_factory=list)
    channel_errors: dict[str, str] = Field(default_factory=dict)
    relay_errors: dict[str, str] = Field(default_factory=dict)
    map: dict = Field(default_factory=dict)
    path: str = ""
    note: str = ""
    detail: Optional[dict] = None


@router.get("/hardware", response_model=HardwareStatus)
async def hardware_status(request: Request) -> HardwareStatus:
    raw = request.app.state.hub.hardware_status()
    return HardwareStatus.model_validate(raw)


@router.get("/cloud", response_model=CloudStatus)
async def cloud_status(request: Request) -> CloudStatus:
    return request.app.state.hub.cloud.status()


@router.patch("/cloud", response_model=CloudStatus)
async def cloud_patch(
    _role: RequireAdmin,
    body: CloudPrefsUpdate, request: Request
) -> CloudStatus:
    try:
        return request.app.state.hub.cloud.update(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/cloud/test", response_model=CloudStatus)
async def cloud_test(
    _role: RequireAdmin,
    request: Request
) -> CloudStatus:
    return await request.app.state.hub.cloud.test_connection()


@router.get("/ha", response_model=HaStatus)
async def ha_status(request: Request) -> HaStatus:
    return request.app.state.mqtt.status()


@router.patch("/ha", response_model=HaStatus)
async def ha_patch(
    _role: RequireAdmin,
    body: HaPrefsUpdate,
    request: Request,
) -> HaStatus:
    try:
        return await request.app.state.mqtt.update(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/ha/test", response_model=HaStatus)
async def ha_test(
    _role: RequireAdmin,
    request: Request,
) -> HaStatus:
    return await request.app.state.mqtt.test_connection()


@router.get("/snapshot", response_model=SystemSnapshot)
async def snapshot(request: Request) -> SystemSnapshot:
    hub = request.app.state.hub
    if not hub.snapshot().sensors:
        return await hub.refresh()
    return hub.snapshot()


@router.get("/history", response_model=list[SensorHistory])
async def history(request: Request) -> list[SensorHistory]:
    return request.app.state.hub.all_history()


@router.get("/history/{sensor_id}", response_model=SensorHistory)
async def history_one(sensor_id: str, request: Request) -> SensorHistory:
    return request.app.state.hub.history(sensor_id)


@router.get("/parameters", response_model=TankParameters)
async def get_parameters(request: Request) -> TankParameters:
    return request.app.state.hub.params


@router.patch("/parameters", response_model=TankParameters)
async def patch_parameters(
    _role: RequireAdmin,
    body: ParametersUpdate, request: Request
) -> TankParameters:
    hub = request.app.state.hub
    updated = hub.update_parameters(body.model_dump(exclude_unset=True))
    await hub.refresh()
    return updated


@router.post("/mode", response_model=ModeState)
async def set_mode(
    _role: RequireAdmin,
    body: ModeUpdate, request: Request
) -> ModeState:
    hub = request.app.state.hub
    state = hub.set_mode(body.mode, body.reason)
    await hub.refresh()
    return state


@router.get("/scenes", response_model=ScenesCatalog)
async def list_scenes(request: Request) -> ScenesCatalog:
    return request.app.state.hub.list_scenes()


@router.post("/scenes/clear", response_model=ScenesCatalog)
async def clear_scene(request: Request, _role: RequireAdmin) -> ScenesCatalog:
    hub = request.app.state.hub
    catalog = hub.clear_scene(reason="api")
    await hub.refresh()
    return catalog


@router.post("/scenes/{scene_id}", response_model=ScenesCatalog)
async def activate_scene(
    _role: RequireAdmin,
    scene_id: str,
    request: Request,
) -> ScenesCatalog:
    hub = request.app.state.hub
    try:
        catalog = hub.activate_scene(scene_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return catalog


@router.post("/actuators/{actuator_id}", response_model=ActuatorState)
async def set_actuator(
    _role: RequireAdmin,
    actuator_id: str, body: ActuatorUpdate, request: Request
) -> ActuatorState:
    hub = request.app.state.hub
    try:
        state = hub.set_actuator(actuator_id, body.on)
    except KeyError:
        raise HTTPException(status_code=404, detail="Actuator not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return state


class HornSilenceUpdate(BaseModel):
    silenced: bool


@router.get("/alarms", response_model=AlarmSnapshot)
async def get_alarms(request: Request) -> AlarmSnapshot:
    return request.app.state.hub.alarms.snapshot()


@router.get("/journal", response_model=list[JournalEvent])
async def get_journal(
    request: Request,
    category: Optional[str] = None,
    limit: int = 100,
) -> list[JournalEvent]:
    return request.app.state.hub.journal.list(category=category, limit=min(limit, 250))


@router.get("/devices", response_model=list[DeviceSnapshot])
async def list_devices(request: Request) -> list[DeviceSnapshot]:
    return request.app.state.hub.devices.list()


@router.get("/devices/catalog", response_model=list[DeviceCatalogItem])
async def devices_catalog() -> list[DeviceCatalogItem]:
    return device_catalog()


class DeviceCreate(BaseModel):
    kind: str
    label: Optional[str] = None
    driver: str = "mock"
    host: str = "192.168.1.50"
    port: int = 12416
    notes: str = ""


@router.post("/devices", response_model=DeviceSnapshot)
async def create_device(
    _role: RequireAdmin,
    body: DeviceCreate, request: Request
) -> DeviceSnapshot:
    hub = request.app.state.hub
    try:
        snap = hub.devices.create(
            body.kind,
            label=body.label,
            driver=body.driver,
            host=body.host,
            port=body.port,
            notes=body.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    hub.journal.log(
        "equipment",
        "device_added",
        f"Added device: {snap.config.label}",
        params={"device": snap.config.id, "kind": snap.config.kind.value},
    )
    await hub.refresh()
    return hub.devices.get(snap.config.id)


@router.delete("/devices/{device_id}")
async def delete_device(
    _role: RequireAdmin,
    device_id: str, request: Request
) -> dict:
    hub = request.app.state.hub
    try:
        hub.devices.delete(device_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Device not found") from None
    hub.journal.log(
        "equipment",
        "device_removed",
        f"Removed device: {device_id}",
        params={"device": device_id},
    )
    await hub.refresh()
    return {"ok": True, "id": device_id}


@router.get("/devices/{device_id}", response_model=DeviceSnapshot)
async def get_device(device_id: str, request: Request) -> DeviceSnapshot:
    try:
        return request.app.state.hub.devices.get(device_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Device not found") from None


class DeviceUpdate(BaseModel):
    enabled: Optional[bool] = None
    label: Optional[str] = None
    driver: Optional[str] = None
    notes: Optional[str] = None
    connection: Optional[dict] = None
    pump: Optional[dict] = None
    wavemaker: Optional[dict] = None
    doser: Optional[dict] = None
    skimmer: Optional[dict] = None
    heater: Optional[dict] = None
    cooler: Optional[dict] = None
    ato: Optional[dict] = None
    lights: Optional[dict] = None


@router.patch("/devices/{device_id}", response_model=DeviceSnapshot)
async def patch_device(
    _role: RequireAdmin,
    device_id: str, body: DeviceUpdate, request: Request
) -> DeviceSnapshot:
    hub = request.app.state.hub
    try:
        snap = hub.devices.update_config(device_id, body.model_dump(exclude_unset=True))
    except KeyError:
        raise HTTPException(status_code=404, detail="Device not found") from None
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Keep tank_params in sync for fields hub still reads from there
    sync: dict = {}
    if body.lights:
        if "schedule_on" in body.lights:
            sync["lights_on"] = body.lights["schedule_on"]
        if "schedule_off" in body.lights:
            sync["lights_off"] = body.lights["schedule_off"]
    if body.skimmer:
        if "night_off" in body.skimmer:
            sync["skimmer_night_off"] = body.skimmer["night_off"]
        if "night_start" in body.skimmer:
            sync["skimmer_off_start"] = body.skimmer["night_start"]
        if "night_end" in body.skimmer:
            sync["skimmer_off_end"] = body.skimmer["night_end"]
    if body.ato:
        mapping = {
            "enabled": "ato_enabled",
            "daily_ml_limit": "ato_daily_ml_limit",
            "ml_per_minute": "ato_ml_per_minute",
            "reservoir_alarm_pct": "ato_reservoir_alarm_pct",
            "max_run_sec": "ato_max_run_sec",
        }
        for src, dst in mapping.items():
            if src in body.ato:
                sync[dst] = body.ato[src]
    if sync:
        hub.update_parameters(sync)

    hub.journal.log(
        "equipment",
        "device_config_saved",
        f"Device settings saved: {device_id}",
        params={"device": device_id},
    )
    await hub.refresh()
    return hub.devices.get(device_id)


class DeviceCommand(BaseModel):
    action: str
    params: Optional[dict] = None


@router.post("/devices/{device_id}/command", response_model=DeviceSnapshot)
async def device_command(
    _role: RequireAdmin,
    device_id: str, body: DeviceCommand, request: Request
) -> DeviceSnapshot:
    hub = request.app.state.hub
    try:
        if body.action == "clear_ato_lock":
            hub.clear_ato_lock()
            hub.devices.get(device_id)  # ensure device exists
        elif body.action == "dose_now":
            params = body.params or {}
            channel_id = params.get("channel_id")
            if not channel_id:
                raise ValueError("channel_id required")
            hub.enqueue_dose_now(device_id, str(channel_id))
        elif body.action == "refill_bottle":
            params = body.params or {}
            channel_id = params.get("channel_id")
            if not channel_id:
                raise ValueError("channel_id required")
            rem = params.get("remaining_ml")
            hub.refill_doser_bottle(
                device_id,
                str(channel_id),
                None if rem is None else float(rem),
            )
        elif body.action == "cup_cleaned":
            params = body.params or {}
            level = params.get("level_pct")
            hub.mark_skimmer_cup_cleaned(
                device_id,
                None if level is None else float(level),
            )
        else:
            hub.devices.command(device_id, body.action, body.params)
    except KeyError:
        raise HTTPException(status_code=404, detail="Device not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    hub.journal.log(
        "equipment",
        "device_command",
        f"{device_id}: {body.action}",
        params={"device": device_id, "action": body.action},
    )
    await hub.refresh()
    return hub.devices.get(device_id)


@router.post("/alarms/{tag}/ack", response_model=AlarmSnapshot)
async def ack_alarm(
    _role: RequireAdmin,
    tag: str, request: Request
) -> AlarmSnapshot:
    hub = request.app.state.hub
    if hub.ack_alarm(tag) is None:
        raise HTTPException(status_code=404, detail="Alarm tag not found or already normal")
    await hub.refresh()
    return hub.alarms.snapshot()


@router.post("/alarms/ack_all", response_model=AlarmSnapshot)
async def ack_all_alarms(
    _role: RequireAdmin,
    request: Request
) -> AlarmSnapshot:
    hub = request.app.state.hub
    hub.ack_all_alarms()
    await hub.refresh()
    return hub.alarms.snapshot()


@router.post("/alarms/horn_silence", response_model=AlarmSnapshot)
async def horn_silence(
    _role: RequireAdmin,
    body: HornSilenceUpdate, request: Request
) -> AlarmSnapshot:
    hub = request.app.state.hub
    hub.set_horn_silence(body.silenced)
    await hub.refresh()
    return hub.alarms.snapshot()


@router.post("/simulate/leak")
async def simulate_leak(
    _role: RequireDeveloper,
    body: LeakSim, request: Request
) -> dict:
    request.app.state.hub.simulate_leak(body.active)
    snap = await request.app.state.hub.refresh()
    return {"ok": True, "alarms": snap.alarms, "mode": snap.mode}


@router.post("/simulate/level")
async def simulate_level(
    _role: RequireDeveloper,
    body: LevelSim, request: Request
) -> dict:
    request.app.state.hub.simulate_level(body.percent)
    snap = await request.app.state.hub.refresh()
    return {"ok": True, "level": body.percent, "alarms": snap.alarms}


@router.post("/simulate/ato_reservoir")
async def simulate_ato_reservoir(
    _role: RequireDeveloper,
    body: ReservoirSim, request: Request
) -> dict:
    request.app.state.hub.simulate_ato_reservoir(body.percent)
    snap = await request.app.state.hub.refresh()
    return {"ok": True, "percent": body.percent, "alarms": snap.alarms}


@router.post("/simulate/temp_bias")
async def simulate_temp_bias(
    _role: RequireDeveloper,
    body: TempBiasSim, request: Request
) -> dict:
    request.app.state.hub.simulate_temp_bias(body.delta_c)
    snap = await request.app.state.hub.refresh()
    return {"ok": True, "delta_c": body.delta_c, "alarms": snap.alarms, "lab": request.app.state.hub.lab_state()}


@router.get("/lab", response_model=LabState)
async def get_lab(
    _role: RequireDeveloper,
    request: Request,
) -> LabState:
    return request.app.state.hub.lab_state()


@router.post("/lab/reset", response_model=LabState)
async def reset_lab(
    _role: RequireDeveloper,
    request: Request
) -> LabState:
    hub = request.app.state.hub
    hub.reset_lab()
    await hub.refresh()
    return hub.lab_state()


@router.post("/lab/{scenario_id}", response_model=LabState)
async def set_lab_scenario(
    _role: RequireDeveloper,
    scenario_id: str, body: LabScenarioUpdate, request: Request
) -> LabState:
    hub = request.app.state.hub
    try:
        hub.set_lab_scenario(scenario_id, body.active)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await hub.refresh()
    return hub.lab_state()


@router.get("/probes", response_model=list[ProbeSnapshot])
async def list_probes(request: Request) -> list[ProbeSnapshot]:
    return request.app.state.hub.probes.list()


@router.patch("/probes/{probe_id}", response_model=ProbeSnapshot)
async def patch_probe(
    _role: RequireAdmin,
    probe_id: str, body: ProbeUpdate, request: Request
) -> ProbeSnapshot:
    hub = request.app.state.hub
    patch = body.model_dump(exclude_unset=True)
    try:
        snap = hub.probes.update(probe_id, patch)
    except KeyError:
        raise HTTPException(status_code=404, detail="Probe not found") from None
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    hub.journal.log(
        "probes",
        "probe_updated",
        f"Probe {probe_id} updated",
        params={"probe": probe_id, "keys": sorted(patch.keys())},
    )
    await hub.refresh()
    return hub.probes.get(probe_id)


@router.post("/probes/{probe_id}/calibrate", response_model=ProbeSnapshot)
async def calibrate_probe(
    _role: RequireAdmin,
    probe_id: str, body: ProbeCalibrate, request: Request
) -> ProbeSnapshot:
    hub = request.app.state.hub
    try:
        snap = hub.probes.mark_calibrated(probe_id, on=body.on, notes=body.notes)
    except KeyError:
        raise HTTPException(status_code=404, detail="Probe not found") from None
    hub.journal.log(
        "probes",
        "probe_calibrated",
        f"Probe {probe_id} calibrated",
        severity=JournalSeverity.INFO,
        params={
            "probe": probe_id,
            "on": str(snap.last_calibrated_on),
        },
    )
    await hub.refresh()
    return hub.probes.get(probe_id)


@router.get("/tests", response_model=list[TestEntry])
async def list_tests(request: Request, days: Optional[int] = None) -> list[TestEntry]:
    return request.app.state.hub.list_tests(days=days)


@router.get("/tests/trends", response_model=TrendsSnapshot)
async def test_trends(request: Request, window: int = 30) -> TrendsSnapshot:
    return request.app.state.hub.test_trends(window_days=window)


@router.post("/tests", response_model=TestEntry)
async def create_test(
    _role: RequireAdmin,
    body: TestEntryCreate, request: Request
) -> TestEntry:
    hub = request.app.state.hub
    try:
        entry = hub.add_test(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return entry


@router.patch("/tests/{entry_id}", response_model=TestEntry)
async def patch_test(
    _role: RequireAdmin,
    entry_id: str, body: TestEntryUpdate, request: Request
) -> TestEntry:
    hub = request.app.state.hub
    try:
        entry = hub.update_test(entry_id, body)
    except KeyError:
        raise HTTPException(status_code=404, detail="Test entry not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return entry


@router.delete("/tests/{entry_id}")
async def delete_test(
    _role: RequireAdmin,
    entry_id: str, request: Request
) -> dict:
    hub = request.app.state.hub
    try:
        hub.delete_test(entry_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Test entry not found") from None
    await hub.refresh()
    return {"ok": True}


@router.get("/chemistry/balance", response_model=BalanceSnapshot)
async def chemistry_balance(request: Request) -> BalanceSnapshot:
    p = request.app.state.hub.params
    tested = p.chemistry_tested_on.isoformat() if p.chemistry_tested_on else None
    return build_balance(
        alk_dkh=p.alk_dkh,
        ca_ppm=p.ca_ppm,
        mg_ppm=p.mg_ppm,
        tank_volume_l=float(p.tank_volume_l or 0),
        chemistry_tested_on=tested,
    )


@router.get("/chemistry/dose-preview", response_model=DosePreview)
async def chemistry_dose_preview(
    request: Request,
    metric: str = "alk",
    current: Optional[float] = None,
    target: Optional[float] = None,
    volume_l: Optional[float] = None,
    strength: Optional[float] = None,
    days: int = 7,
) -> DosePreview:
    if metric not in ("alk", "ca", "mg"):
        raise HTTPException(status_code=400, detail="metric must be alk, ca, or mg")
    p = request.app.state.hub.params
    cur_map = {"alk": p.alk_dkh, "ca": p.ca_ppm, "mg": p.mg_ppm}
    from app.services.chemistry_helpers import default_target

    cur = current if current is not None else cur_map[metric]
    if cur is None:
        raise HTTPException(status_code=400, detail="current is required when param missing")
    tgt = target if target is not None else default_target(metric)  # type: ignore[arg-type]
    vol = volume_l if volume_l is not None else float(p.tank_volume_l or 0)
    try:
        return dose_preview(
            metric=metric,  # type: ignore[arg-type]
            current=float(cur),
            target=float(tgt),
            volume_l=float(vol),
            strength=strength,
            days=days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/chemistry/defaults")
async def chemistry_defaults() -> dict:
    return defaults_payload()


@router.get("/water-changes", response_model=list[WaterChangeEntry])
async def list_water_changes(request: Request, days: Optional[int] = None) -> list[WaterChangeEntry]:
    return request.app.state.hub.list_water_changes(days=days)


@router.get("/water-changes/preview")
async def water_change_preview(request: Request, pct: float = 10.0) -> dict:
    if pct <= 0 or pct > 100:
        raise HTTPException(status_code=400, detail="pct must be between 0.1 and 100")
    return request.app.state.hub.water_change_preview(pct)


@router.post("/water-changes", response_model=WaterChangeEntry)
async def create_water_change(
    _role: RequireAdmin,
    body: WaterChangeCreate, request: Request
) -> WaterChangeEntry:
    hub = request.app.state.hub
    try:
        entry = hub.log_water_change(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return entry


@router.delete("/water-changes/{entry_id}")
async def delete_water_change(
    _role: RequireAdmin,
    entry_id: str, request: Request
) -> dict:
    hub = request.app.state.hub
    try:
        hub.delete_water_change(entry_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Water change not found") from None
    await hub.refresh()
    return {"ok": True}


@router.get("/feed/log", response_model=list[FeedSession])
async def feed_log(request: Request, limit: int = 10) -> list[FeedSession]:
    return request.app.state.hub.list_feed_log(limit=limit)


@router.post("/feed/start", response_model=ModeState)
async def feed_start(
    _role: RequireAdmin,
    body: FeedStartRequest, request: Request
) -> ModeState:
    hub = request.app.state.hub
    try:
        state = hub.start_feed(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return state


@router.post("/feed/extend", response_model=ModeState)
async def feed_extend(
    _role: RequireAdmin,
    body: FeedExtendRequest, request: Request
) -> ModeState:
    hub = request.app.state.hub
    try:
        state = hub.extend_feed(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return state


@router.post("/feed/end", response_model=ModeState)
async def feed_end(
    _role: RequireAdmin,
    request: Request
) -> ModeState:
    hub = request.app.state.hub
    try:
        state = hub.end_feed()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return state


@router.post("/feed/food-landed", response_model=FeedSession)
async def feed_food_landed(
    _role: RequireAdmin,
    body: FoodLandedRequest, request: Request
) -> FeedSession:
    hub = request.app.state.hub
    try:
        session = hub.food_landed(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return session


class MaintenanceDoneBody(BaseModel):
    on: Optional[date] = None


@router.get("/maintenance", response_model=list[MaintenanceSnapshot])
async def list_maintenance(request: Request) -> list[MaintenanceSnapshot]:
    return request.app.state.hub.list_maintenance()


@router.post("/maintenance/{task_id}/done", response_model=MaintenanceSnapshot)
async def maintenance_done(
    _role: RequireAdmin,
    task_id: str,
    request: Request,
    body: Optional[MaintenanceDoneBody] = None
) -> MaintenanceSnapshot:
    hub = request.app.state.hub
    try:
        snap = hub.mark_maintenance_done(task_id, on=body.on if body else None)
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found") from None
    await hub.refresh()
    return snap


@router.patch("/maintenance/{task_id}", response_model=MaintenanceSnapshot)
async def patch_maintenance(
    _role: RequireAdmin,
    task_id: str,
    body: MaintenanceUpdate,
    request: Request
) -> MaintenanceSnapshot:
    hub = request.app.state.hub
    try:
        snap = hub.update_maintenance(task_id, body)
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found") from None
    await hub.refresh()
    return snap


@router.get("/photos", response_model=list[PhotoEntry])
async def list_photos(request: Request, limit: int = 60) -> list[PhotoEntry]:
    return request.app.state.hub.list_photos(limit=limit)


@router.post("/photos", response_model=PhotoEntry)
async def upload_photo(
    _role: RequireAdmin,
    request: Request,
    file: UploadFile = File(...),
    note: str = Form(""),
    taken_at: Optional[str] = Form(None)
) -> PhotoEntry:
    hub = request.app.state.hub
    data = await file.read()
    when = None
    if taken_at:
        try:
            when = datetime.fromisoformat(taken_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="invalid taken_at") from exc
    try:
        entry = hub.add_photo_bytes(
            data,
            content_type=file.content_type or "image/jpeg",
            note=note,
            taken_at=when,
            original_name=file.filename or "",
            source="upload",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await hub.refresh()
    return entry


@router.post("/photos/mock", response_model=PhotoEntry)
async def mock_photo(
    _role: RequireAdmin,
    body: PhotoMockRequest, request: Request
) -> PhotoEntry:
    hub = request.app.state.hub
    entry = hub.add_mock_photo(body)
    await hub.refresh()
    return entry


@router.patch("/photos/{photo_id}", response_model=PhotoEntry)
async def patch_photo(
    _role: RequireAdmin,
    photo_id: str, body: PhotoUpdate, request: Request
) -> PhotoEntry:
    hub = request.app.state.hub
    try:
        entry = hub.update_photo(photo_id, body)
    except KeyError:
        raise HTTPException(status_code=404, detail="Photo not found") from None
    await hub.refresh()
    return entry


@router.delete("/photos/{photo_id}")
async def delete_photo(
    _role: RequireAdmin,
    photo_id: str, request: Request
) -> dict:
    hub = request.app.state.hub
    try:
        hub.delete_photo(photo_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Photo not found") from None
    await hub.refresh()
    return {"ok": True}


@router.get("/photos/{photo_id}/file")
async def photo_file(photo_id: str, request: Request) -> FileResponse:
    hub = request.app.state.hub
    try:
        path, content_type = hub.photo_file(photo_id)
    except (KeyError, FileNotFoundError):
        raise HTTPException(status_code=404, detail="Photo not found") from None
    return FileResponse(
        path,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


def _export_attachment(content: bytes | str, filename: str, media_type: str) -> Response:
    raw = content.encode("utf-8") if isinstance(content, str) else content
    return Response(
        content=raw,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/export/backup.json")
async def export_backup_json(request: Request, _role: RequireAdmin) -> Response:
    hub = request.app.state.hub
    stamp = filename_stamp()
    data = backup_json_bytes(hub)
    hub.journal.log(
        "system",
        "export_downloaded",
        "Exported JSON backup",
        params={"kind": "backup", "bytes": len(data)},
    )
    return _export_attachment(data, f"oceaniqhub-backup-{stamp}.json", "application/json")


@router.get("/export/tests.csv")
async def export_tests_csv(request: Request, _role: RequireAdmin) -> Response:
    hub = request.app.state.hub
    stamp = filename_stamp()
    text = tests_csv(hub)
    hub.journal.log(
        "system",
        "export_downloaded",
        "Exported tests CSV",
        params={"kind": "tests"},
    )
    return _export_attachment(text, f"oceaniqhub-tests-{stamp}.csv", "text/csv; charset=utf-8")


@router.get("/export/alarms.csv")
async def export_alarms_csv(request: Request, _role: RequireAdmin) -> Response:
    hub = request.app.state.hub
    stamp = filename_stamp()
    text = alarms_csv(hub)
    hub.journal.log(
        "system",
        "export_downloaded",
        "Exported alarms CSV",
        params={"kind": "alarms"},
    )
    return _export_attachment(text, f"oceaniqhub-alarms-{stamp}.csv", "text/csv; charset=utf-8")


@router.get("/export/journal.csv")
async def export_journal_csv(request: Request, _role: RequireAdmin) -> Response:
    hub = request.app.state.hub
    stamp = filename_stamp()
    text = journal_csv(hub)
    hub.journal.log(
        "system",
        "export_downloaded",
        "Exported journal CSV",
        params={"kind": "journal"},
    )
    return _export_attachment(text, f"oceaniqhub-journal-{stamp}.csv", "text/csv; charset=utf-8")
