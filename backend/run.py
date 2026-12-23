"""ASGI entry helper — prefer: python -m uvicorn app.main:app --reload"""

from pathlib import Path

import uvicorn

from app.core.config import get_settings


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        reload_dirs=[str(Path(__file__).resolve().parent)],
    )
