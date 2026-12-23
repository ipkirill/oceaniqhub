import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.routes import router
from app.core.config import get_settings
from app.integrations.mqtt_ha import MqttHaBridge
from app.sensors.factory import create_sensor_backend
from app.services.hub import HubService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("oceaniqhub")

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.environment == "pi":
        logging.getLogger().setLevel(logging.WARNING)
        logging.getLogger("oceaniqhub").setLevel(logging.WARNING)
    backend = create_sensor_backend(settings)
    hub = HubService(settings, backend)
    mqtt = MqttHaBridge(settings, hub)
    hub.bind_mqtt(mqtt)
    app.state.settings = settings
    app.state.hub = hub
    app.state.mqtt = mqtt
    await hub.startup()
    await mqtt.startup()
    logger.info(
        "OceaniqHub %s started (%s / %s)",
        __version__,
        settings.environment,
        settings.sensor_backend,
    )
    try:
        yield
    finally:
        await mqtt.shutdown()
        await hub.shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list + ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.websocket("/ws")
    async def ws_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        hub: HubService = app.state.hub
        q = hub.subscribe()
        try:
            snap = hub.snapshot()
            if not snap.sensors:
                snap = await hub.refresh()
            await websocket.send_json({"type": "snapshot", "data": snap.model_dump(mode="json")})
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=25.0)
                    await websocket.send_json(msg)
                except asyncio.TimeoutError:
                    await websocket.send_json({"type": "ping"})
        except WebSocketDisconnect:
            pass
        finally:
            hub.unsubscribe(q)

    if FRONTEND_DIST.exists():
        assets = FRONTEND_DIST / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            index = FRONTEND_DIST / "index.html"
            file_path = FRONTEND_DIST / full_path
            if full_path and file_path.exists() and file_path.is_file():
                return FileResponse(file_path)
            return FileResponse(index)

    return app


app = create_app()