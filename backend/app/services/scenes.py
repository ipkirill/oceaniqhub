"""One-tap aquarium scenes — orchestration over modes + device holds."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.core.config import ROOT

SCENES_PATH = ROOT / "config" / "scenes.json"

SceneId = Literal["feed", "maintenance", "night", "exhibit", "normal"]

BUILTIN: list[dict] = [
    {"id": "feed", "label": "Feed", "timed": False},
    {"id": "maintenance", "label": "Maintenance", "timed": False},
    {"id": "night", "label": "Night", "timed": True},
    {"id": "exhibit", "label": "Exhibit", "timed": True},
    {"id": "normal", "label": "Normal", "timed": False},
]

# Legacy API id
SCENE_ALIASES = {"party": "exhibit"}


class ScenePrefs(BaseModel):
    version: int = 1
    # 0 = until manually cleared
    night_minutes: float = 0
    exhibit_minutes: float = 120
    # None → use device moon_pct / 100
    night_light_pct: Optional[int] = None
    exhibit_light_pct: int = Field(100, ge=0, le=100)
    # None → use wavemaker night_speed_pct / max_speed
    night_wave_pct: Optional[int] = None
    exhibit_wave_pct: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def _migrate_party(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        mapping = (
            ("party_minutes", "exhibit_minutes"),
            ("party_light_pct", "exhibit_light_pct"),
            ("party_wave_pct", "exhibit_wave_pct"),
        )
        out = dict(data)
        for old, new in mapping:
            if old in out and new not in out:
                out[new] = out.pop(old)
            else:
                out.pop(old, None)
        return out


class SceneInfo(BaseModel):
    id: SceneId
    label: str
    timed: bool = False
    active: bool = False


class SceneState(BaseModel):
    id: Optional[str] = None
    label: str = ""
    until: Optional[datetime] = None
    remaining_sec: int = 0


class ScenesCatalog(BaseModel):
    scenes: list[SceneInfo]
    active: SceneState
    prefs: ScenePrefs


def normalize_scene_id(scene_id: str) -> str:
    sid = (scene_id or "").strip().lower()
    return SCENE_ALIASES.get(sid, sid)


def load_scene_prefs() -> ScenePrefs:
    if not SCENES_PATH.exists():
        prefs = ScenePrefs()
        save_scene_prefs(prefs)
        return prefs
    try:
        return ScenePrefs.model_validate(json.loads(SCENES_PATH.read_text(encoding="utf-8")))
    except Exception:
        return ScenePrefs()


def save_scene_prefs(prefs: ScenePrefs) -> None:
    from app.services.persist import PersistCategory, write_config

    write_config(
        SCENES_PATH,
        prefs.model_dump(mode="json"),
        category=PersistCategory.ESSENTIAL,
        kind="scenes",
    )


def catalog(active: SceneState, prefs: ScenePrefs) -> ScenesCatalog:
    scenes = [
        SceneInfo(
            id=s["id"],  # type: ignore[arg-type]
            label=s["label"],
            timed=bool(s["timed"]),
            active=active.id == s["id"],
        )
        for s in BUILTIN
    ]
    return ScenesCatalog(scenes=scenes, active=active, prefs=prefs)
