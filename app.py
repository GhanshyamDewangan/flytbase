"""
Hugging Face Spaces entrypoint (port 7860).
Serves the FastAPI backend (/api/v1/*) and compiled React SaaS frontend (frontend/dist)
together in a single free Gradio/Python Space.
"""

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

# Ensure backend/app package takes precedence over root app.py
sys.path = [str(BACKEND_DIR)] + [
    p for p in sys.path if p not in ("", ".", str(ROOT_DIR), str(BACKEND_DIR))
]
if "app" in sys.modules and not hasattr(sys.modules["app"], "__path__"):
    del sys.modules["app"]

# Default to repo-root paths when running on Hugging Face Spaces
os.environ.setdefault("FOOTAGE_DIR", str(ROOT_DIR / "footage"))
os.environ.setdefault("FRAMES_OUTPUT_DIR", str(BACKEND_DIR / "data" / "frames"))
os.environ.setdefault("YOLO_MODEL_PATH", str(BACKEND_DIR / "models" / "yolov8n.onnx"))

try:
    import gradio as gr  # noqa: F401
except ImportError:
    gr = None
import uvicorn  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app.main import app as fastapi_app  # noqa: E402

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        fastapi_app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

    @fastapi_app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(FRONTEND_DIST.resolve()):
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    uvicorn.run(fastapi_app, host="0.0.0.0", port=port)
