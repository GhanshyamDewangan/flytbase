"""
Hugging Face Spaces entrypoint.
Integrates FastAPI (/api/v1/*) + compiled React SaaS frontend (frontend/dist)
with Gradio 5 + ZeroGPU (@spaces.GPU) while keeping Gradio's healthcheck routes intact.
"""

import os
import sys
import time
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

os.environ.setdefault("FOOTAGE_DIR", str(ROOT_DIR / "footage"))
os.environ.setdefault("FRAMES_OUTPUT_DIR", str(BACKEND_DIR / "data" / "frames"))
os.environ.setdefault("YOLO_MODEL_PATH", str(BACKEND_DIR / "models" / "yolov8n.onnx"))

try:
    import gradio as gr
except ImportError:
    gr = None

try:
    import spaces
except ImportError:
    spaces = None

import uvicorn  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app.api.v1.router import api_v1_router  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.exceptions import register_exception_handlers  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
from app.repositories.seed import seed_initial_data  # noqa: E402


def _attach_react_and_api(target_app, *, spa_at_root: bool) -> None:
    """Attach /api/v1/*, /assets/*, and React SPA routes to a FastAPI app."""
    settings = get_settings()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)

    if target_app is not fastapi_app:
        existing_routes = list(target_app.router.routes)
        target_app.router.routes.clear()
        register_exception_handlers(target_app)
        target_app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    else:
        existing_routes = []

    if FRONTEND_DIST.exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            target_app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="react_assets")

        @target_app.get("/dashboard", include_in_schema=False)
        @target_app.get("/dashboard/{full_path:path}", include_in_schema=False)
        async def serve_dashboard(full_path: str = ""):
            return FileResponse(FRONTEND_DIST / "index.html")

        if spa_at_root:
            @target_app.get("/{full_path:path}", include_in_schema=False)
            async def serve_spa(full_path: str):
                candidate = (FRONTEND_DIST / full_path).resolve()
                if full_path and candidate.is_file() and candidate.is_relative_to(FRONTEND_DIST.resolve()):
                    return FileResponse(candidate)
                return FileResponse(FRONTEND_DIST / "index.html")

    if existing_routes:
        target_app.router.routes.extend(existing_routes)


if __name__ == "__main__":
    if gr is not None and spaces is not None:
        @spaces.GPU
        def _zerogpu_health() -> str:
            return "Drone Security Analyst ZeroGPU ready"

        with gr.Blocks(fill_height=True, css=".gradio-container { padding: 0 !important; max-width: 100% !important; }") as _hf_blocks:
            gr.HTML(
                '<iframe src="/dashboard" style="width:100%;height:97vh;border:none;display:block;"></iframe>'
            )
            with gr.Row(visible=False):
                btn = gr.Button("Status")
                out = gr.Textbox()
                btn.click(_zerogpu_health, outputs=out)

        _hf_blocks.launch(
            prevent_thread_lock=True,
            quiet=True,
        )
        _attach_react_and_api(_hf_blocks.server.config.app, spa_at_root=False)
        print("[HF Startup] Mounted React /dashboard + FastAPI /api/v1 on Gradio ZeroGPU", flush=True)
        while True:
            time.sleep(3600)
    else:
        _attach_react_and_api(fastapi_app, spa_at_root=True)
        port = int(os.environ.get("PORT", "7860"))
        uvicorn.run(fastapi_app, host="0.0.0.0", port=port)
