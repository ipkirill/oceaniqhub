"""Tank photo / visual log — upload + mock frames for coral growth comparison."""

from __future__ import annotations

import json
import struct
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.core.config import ROOT

PHOTO_LOG_PATH = ROOT / "config" / "photo_log.json"
PHOTOS_DIR = ROOT / "media" / "photos"
DEFAULT_MAX_PHOTOS = 60
MAX_UPLOAD_BYTES = 12 * 1024 * 1024

PhotoSource = Literal["upload", "mock"]


class PhotoEntry(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    taken_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    note: str = ""
    filename: str = ""
    content_type: str = "image/jpeg"
    width: Optional[int] = None
    height: Optional[int] = None
    source: PhotoSource = "upload"
    bytes_size: int = 0


class PhotoUpdate(BaseModel):
    note: Optional[str] = None
    taken_at: Optional[datetime] = None


class PhotoMockRequest(BaseModel):
    note: str = ""
    taken_at: Optional[datetime] = None


class PhotoLogFile(BaseModel):
    version: int = 1
    max_photos: int = DEFAULT_MAX_PHOTOS
    entries: list[PhotoEntry] = Field(default_factory=list)


def _ext_for(content_type: str, name: str = "") -> str:
    ct = (content_type or "").lower()
    lower = name.lower()
    if "png" in ct or lower.endswith(".png"):
        return ".png"
    if "webp" in ct or lower.endswith(".webp"):
        return ".webp"
    return ".jpg"


def _sniff_png_size(data: bytes) -> tuple[Optional[int], Optional[int]]:
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)
    return None, None


def _sniff_jpeg_size(data: bytes) -> tuple[Optional[int], Optional[int]]:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None, None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return int(w), int(h)
        if marker == 0xD9:
            break
        if marker in (0xD8, 0x01) or (0xD0 <= marker <= 0xD7):
            i += 2
            continue
        if i + 4 > len(data):
            break
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        i += 2 + length
    return None, None


def _image_size(data: bytes, content_type: str) -> tuple[Optional[int], Optional[int]]:
    if "png" in content_type:
        return _sniff_png_size(data)
    w, h = _sniff_jpeg_size(data)
    if w:
        return w, h
    return _sniff_png_size(data)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def make_mock_png(width: int = 640, height: int = 360, *, label_seed: int = 0) -> bytes:
    """Solid teal banded PNG without Pillow (demo placeholder)."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            r = 4 + (x * 3 + label_seed) % 20
            g = 40 + (y * 2) % 40
            b = 55 + (x + y + label_seed) % 50
            raw.extend((r & 0xFF, g & 0xFF, b & 0xFF))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _png_chunk(b"IEND", b"")
    )


def _save(entries: list[PhotoEntry], max_photos: int = DEFAULT_MAX_PHOTOS) -> None:
    from app.services.persist import PersistCategory, write_config

    payload = PhotoLogFile(
        max_photos=max_photos,
        entries=sorted(entries, key=lambda e: e.taken_at, reverse=True),
    )
    write_config(
        PHOTO_LOG_PATH,
        payload.model_dump(mode="json"),
        category=PersistCategory.LOG,
        kind="photo_log",
    )


def _load() -> tuple[list[PhotoEntry], int]:
    if not PHOTO_LOG_PATH.exists():
        return [], DEFAULT_MAX_PHOTOS
    try:
        raw = json.loads(PHOTO_LOG_PATH.read_text(encoding="utf-8"))
        file = PhotoLogFile.model_validate(raw)
        return (
            sorted(file.entries, key=lambda e: e.taken_at, reverse=True),
            max(1, min(file.max_photos, 500)),
        )
    except Exception:
        return [], DEFAULT_MAX_PHOTOS


class PhotoLogRegistry:
    def __init__(self, max_photos: int = DEFAULT_MAX_PHOTOS) -> None:
        entries, stored_max = _load()
        self._entries = entries
        self._max = stored_max or max_photos
        PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def max_photos(self) -> int:
        return self._max

    def list(self, limit: int = 60) -> list[PhotoEntry]:
        return self._entries[: max(1, min(limit, 200))]

    def get(self, photo_id: str) -> PhotoEntry:
        for e in self._entries:
            if e.id == photo_id:
                return e
        raise KeyError(photo_id)

    def path_for(self, entry: PhotoEntry) -> Path:
        return PHOTOS_DIR / entry.filename

    def add_bytes(
        self,
        data: bytes,
        *,
        content_type: str = "image/jpeg",
        note: str = "",
        taken_at: Optional[datetime] = None,
        source: PhotoSource = "upload",
        original_name: str = "",
    ) -> PhotoEntry:
        if not data:
            raise ValueError("empty image")
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError("image too large (max 12 MB)")
        ct = (content_type or "application/octet-stream").lower()
        if ct == "image/jpg":
            ct = "image/jpeg"
        if ct not in ("image/jpeg", "image/png", "image/webp"):
            raise ValueError("only jpeg/png/webp allowed")
        pid = uuid.uuid4().hex[:12]
        ext = _ext_for(ct, original_name)
        filename = f"{pid}{ext}"
        w, h = _image_size(data, ct)
        PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
        (PHOTOS_DIR / filename).write_bytes(data)
        entry = PhotoEntry(
            id=pid,
            taken_at=taken_at or datetime.now(timezone.utc),
            note=note or "",
            filename=filename,
            content_type=ct,
            width=w,
            height=h,
            source=source,
            bytes_size=len(data),
        )
        self._entries.insert(0, entry)
        self._rotate()
        _save(self._entries, self._max)
        return entry

    def add_mock(self, *, note: str = "", taken_at: Optional[datetime] = None) -> PhotoEntry:
        when = taken_at or datetime.now(timezone.utc)
        seed = int(when.timestamp()) % 256
        data = make_mock_png(label_seed=seed)
        return self.add_bytes(
            data,
            content_type="image/png",
            note=note or f"Mock shot {when.strftime('%Y-%m-%d %H:%M')}",
            taken_at=when,
            source="mock",
        )

    def update(self, photo_id: str, patch: PhotoUpdate) -> PhotoEntry:
        for i, e in enumerate(self._entries):
            if e.id != photo_id:
                continue
            data = e.model_dump()
            if patch.note is not None:
                data["note"] = patch.note
            if patch.taken_at is not None:
                data["taken_at"] = patch.taken_at
            updated = PhotoEntry.model_validate(data)
            self._entries[i] = updated
            self._entries.sort(key=lambda x: x.taken_at, reverse=True)
            _save(self._entries, self._max)
            return updated
        raise KeyError(photo_id)

    def delete(self, photo_id: str) -> None:
        for i, e in enumerate(self._entries):
            if e.id != photo_id:
                continue
            try:
                self.path_for(e).unlink(missing_ok=True)
            except OSError:
                pass
            del self._entries[i]
            _save(self._entries, self._max)
            return
        raise KeyError(photo_id)

    def _rotate(self) -> None:
        while len(self._entries) > self._max:
            old = self._entries.pop()
            try:
                self.path_for(old).unlink(missing_ok=True)
            except OSError:
                pass
