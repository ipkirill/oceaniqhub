from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "OceaniqHub"
    tank_name: str = "Reef 120L"
    tank_volume_l: int = 120
    environment: Literal["local", "pi"] = "local"
    sensor_backend: Literal["mock", "hardware"] = "mock"

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    mqtt_enabled: bool = False
    mqtt_host: str = "127.0.0.1"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_topic_prefix: str = "oceaniqhub"
    ha_discovery_prefix: str = "homeassistant"

    mock_noise: bool = True
    history_points: int = 180
    sample_interval_sec: float = 2.0

    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_notify_priorities: str = "E,A"
    telegram_digest_enabled: bool = True
    telegram_digest_hour: int = 9

    cloud_device_token: str = ""

    # Access roles (password only, no username). Change these on Pi.
    auth_secret: str = ""
    auth_admin_password: str = "admin"
    auth_developer_password: str = "developer"

    # Pi hardware map (empty = config/hardware.json)
    hardware_config: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()