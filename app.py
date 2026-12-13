"""
Hugging Face Spaces entrypoint.
Runs the native Gradio 5 + ZeroGPU dashboard directly backed by
Supabase PostgreSQL, YOLOv8n + OpenCV, Security Rule Engine, and Groq AI Assistant.
"""

import asyncio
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

os.environ.setdefault("FOOTAGE_DIR", str(ROOT_DIR / "footage"))
os.environ.setdefault("FRAMES_OUTPUT_DIR", str(BACKEND_DIR / "data" / "frames"))
os.environ.setdefault("YOLO_MODEL_PATH", str(BACKEND_DIR / "models" / "yolov8n.onnx"))

import gradio as gr  # noqa: E402

try:
    import spaces
except ImportError:
    spaces = None

from app.agents.assistant import SecurityAssistantAgent  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.processing.pipeline import FrameProcessingPipeline  # noqa: E402
from app.processing.video_extractor import OpenCVVideoExtractor  # noqa: E402
from app.repositories.seed import seed_initial_data  # noqa: E402
from app.services.alert_service import AlertService  # noqa: E402
from app.services.analytics_service import AnalyticsService  # noqa: E402
from app.services.event_service import EventService  # noqa: E402
from app.services.search_service import FrameSearchService  # noqa: E402
from app.services.summary_service import DailySummaryService  # noqa: E402

# Initialize schema & seed rules
Base.metadata.create_all(bind=engine)
with SessionLocal() as _db:
    seed_initial_data(_db)

_extractor = OpenCVVideoExtractor()
_pipeline = FrameProcessingPipeline()
_analytics = AnalyticsService()
_summary = DailySummaryService()
_search = FrameSearchService()
_events = EventService()
_alerts = AlertService()
_assistant = SecurityAssistantAgent()


def _gpu_decorator(fn):
    return spaces.GPU(fn) if spaces is not None else fn


def load_overview():
    with SessionLocal() as db:
        ov = _analytics.get_overview(db)
        ds = _summary.generate_daily_summary(db)
        metrics_md = (
            f"### Live Surveillance Metrics (Supabase PostgreSQL)\n"
            f"- **Frames Processed:** {ov.total_frames}\n"
            f"- **Correlated Events:** {ov.total_events}\n"
            f"- **Vehicles Detected:** {ov.vehicles_detected}\n"
            f"- **Persons Detected:** {ov.persons_detected}\n"
            f"- **Active Alerts:** {ov.active_alerts} (High Priority: {ov.high_priority_incidents})\n\n"
            f"### Daily Summary ({ds.date})\n{ds.narrative_summary}"
        )
        return metrics_md


@_gpu_decorator
def analyze_cctv(filename: str, zone: str, max_frames: int):
    if not filename:
        return "Select a video file first.", []
    steps = _extractor.extract_and_analyze(
        filename=filename, zone=zone, sample_interval_seconds=2.0, max_frames=int(max_frames)
    )

    async def _run():
        processed = 0
        alerts_count = 0
        with SessionLocal() as db:
            for st in steps:
                res = await _pipeline.process_frame(db, st.frame, st.telemetry)
                if not res.duplicate:
                    processed += 1
                    alerts_count += len(res.alerts)
        return processed, alerts_count

    processed, alerts_count = asyncio.run(_run())
    gallery = [(st.image_path, f"{st.frame.frame_id} | {st.frame.description}") for st in steps]
    status = (
        f"Extracted {len(steps)} frame(s) from `{filename}` in **{zone}** "
        f"({processed} newly ingested, {alerts_count} alert(s) triggered)."
    )
    return status, gallery


def search_frames_ui(query: str, zone: str):
    with SessionLocal() as db:
        items, total = _search.list_frames(
            db, q=query or None, zone=None if zone == "All" else zone, limit=20
        )
        rows = [
            [
                f.frame_id,
                f.captured_at.strftime("%Y-%m-%d %H:%M:%S UTC"),
                f.monitored_zone,
                ", ".join(f"{o.color or ''} {o.category}".strip() for o in f.detected_objects),
                f.raw_description,
            ]
            for f in items
        ]
        return f"Found **{total}** matching frame(s).", rows


def load_alerts_ui():
    with SessionLocal() as db:
        items, _ = _alerts.list_alerts(db, limit=30)
        return [
            [
                a.alert_id,
                a.severity.upper(),
                a.status,
                a.location,
                a.title,
                ", ".join(a.supporting_frame_ids),
                a.reason,
            ]
            for a in items
        ]


def acknowledge_alert_ui(alert_id: str):
    if not alert_id.strip():
        return "Enter an Alert ID.", load_alerts_ui()
    with SessionLocal() as db:
        res = _alerts.acknowledge_alert(db, alert_id.strip())
        return f"Alert `{res.alert_id}` marked **{res.status}**.", load_alerts_ui()


def resolve_alert_ui(alert_id: str):
    if not alert_id.strip():
        return "Enter an Alert ID.", load_alerts_ui()
    with SessionLocal() as db:
        res = _alerts.resolve_alert(db, alert_id.strip())
        return f"Alert `{res.alert_id}` marked **{res.status}**.", load_alerts_ui()


def load_events_ui():
    with SessionLocal() as db:
        items, _ = _events.list_events(db, limit=30)
        return [
            [
                e.event_id,
                e.event_type,
                " -> ".join(e.zones_visited),
                e.observation_count,
                ", ".join(e.supporting_frame_ids),
                e.summary,
            ]
            for e in items
        ]


def ask_assistant_ui(message: str, history: list):
    if not message.strip():
        return history, ""
    with SessionLocal() as db:
        resp = asyncio.run(_assistant.chat(db, message, session_id="hf_space"))
        cite = f"\n\n*Tools: {', '.join(resp.tools_used)}*" if resp.tools_used else ""
        if resp.supporting_frame_ids:
            cite += f"\n*Frames: {', '.join(resp.supporting_frame_ids[:10])}*"
        history = history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": resp.answer + cite},
        ]
        return history, ""


_videos = [v.filename for v in _extractor.list_videos()]
_zones = ["Main Gate", "Parking Area", "Warehouse", "Garage", "Boundary Area", "Loading Zone"]

with gr.Blocks(title="Drone Security Analyst — FlytBase") as demo:
    gr.Markdown("# Drone Security Analyst — Agentic AI Surveillance Platform")
    gr.Markdown("Powered by **YOLOv8n + OpenCV**, **Supabase PostgreSQL**, and **Groq AI**.")

    with gr.Tab("Overview"):
        overview_md = gr.Markdown(value=load_overview)
        refresh_ov = gr.Button("Refresh Metrics")
        refresh_ov.click(load_overview, outputs=overview_md)

    with gr.Tab("Live CCTV & YOLOv8n"):
        with gr.Row():
            vid_dd = gr.Dropdown(choices=_videos, value=_videos[0] if _videos else None, label="CCTV Video")
            zone_dd = gr.Dropdown(choices=_zones, value="Main Gate", label="Monitored Zone")
            max_f = gr.Slider(1, 10, value=5, step=1, label="Frames to Sample")
        run_vid = gr.Button("Analyze Footage (YOLOv8n + Groq)", variant="primary")
        vid_status = gr.Markdown()
        vid_gallery = gr.Gallery(label="YOLOv8n Annotated Frames", columns=3, height=420)
        run_vid.click(analyze_cctv, inputs=[vid_dd, zone_dd, max_f], outputs=[vid_status, vid_gallery])

    with gr.Tab("Frame Explorer"):
        with gr.Row():
            q_in = gr.Textbox(label="Search Query", placeholder="e.g. Warehouse, person, silver...")
            z_in = gr.Dropdown(choices=["All"] + _zones, value="All", label="Zone")
        search_btn = gr.Button("Search Frames")
        search_msg = gr.Markdown()
        frames_tbl = gr.Dataframe(
            headers=["Frame ID", "Timestamp", "Zone", "Detected Objects", "Description"],
            interactive=False,
        )
        search_btn.click(search_frames_ui, inputs=[q_in, z_in], outputs=[search_msg, frames_tbl])

    with gr.Tab("Events"):
        refresh_ev = gr.Button("Refresh Events")
        events_tbl = gr.Dataframe(
            headers=["Event ID", "Type", "Zones Visited", "Frames Count", "Frame IDs", "Summary"],
            value=load_events_ui,
            interactive=False,
        )
        refresh_ev.click(load_events_ui, outputs=events_tbl)

    with gr.Tab("Security Alerts"):
        with gr.Row():
            aid_in = gr.Textbox(label="Alert ID", placeholder="ALT-XXXXXXXX")
            ack_btn = gr.Button("Acknowledge")
            res_btn = gr.Button("Resolve")
            ref_al_btn = gr.Button("Refresh Alerts")
        al_msg = gr.Markdown()
        alerts_tbl = gr.Dataframe(
            headers=["Alert ID", "Severity", "Status", "Location", "Title", "Frames", "Reason"],
            value=load_alerts_ui,
            interactive=False,
        )
        ack_btn.click(acknowledge_alert_ui, inputs=aid_in, outputs=[al_msg, alerts_tbl])
        res_btn.click(resolve_alert_ui, inputs=aid_in, outputs=[al_msg, alerts_tbl])
        ref_al_btn.click(load_alerts_ui, outputs=alerts_tbl)

    with gr.Tab("AI Security Assistant"):
        chatbot = gr.Chatbot(type="messages", height=400)
        with gr.Row():
            chat_in = gr.Textbox(
                placeholder="Ask: What happened today? / How many vehicles entered? / Which alerts are unresolved?",
                show_label=False,
                scale=4,
            )
            send_btn = gr.Button("Ask", variant="primary", scale=1)
        send_btn.click(ask_assistant_ui, inputs=[chat_in, chatbot], outputs=[chatbot, chat_in])
        chat_in.submit(ask_assistant_ui, inputs=[chat_in, chatbot], outputs=[chatbot, chat_in])


if __name__ == "__main__":
    demo.launch()
