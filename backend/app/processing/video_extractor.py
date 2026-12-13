from collections import deque
from collections.abc import Generator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import hypot
from pathlib import Path
from typing import Any
import json
import time

import cv2
import httpx
import numpy as np

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.schemas.simulation import FrameInput, TelemetryInput
from app.services.correlation_service import PROPERTY_ZONES

logger = get_logger(__name__)

# COCO class IDs relevant to drone/CCTV perimeter security
_SECURITY_CLASSES: dict[int, str] = {
    0: "PERSON",
    1: "BICYCLE",
    2: "CAR",
    3: "MOTORCYCLE",
    5: "BUS",
    7: "TRUCK",
}


@dataclass
class VideoMetadata:
    filename: str
    size_bytes: int
    fps: float
    total_frames: int
    duration_seconds: float
    width: int
    height: int


@dataclass
class ExtractedVideoStep:
    frame: FrameInput
    telemetry: TelemetryInput
    image_path: str
    cv_summary: dict[str, Any]


@dataclass
class TrackedObject:
    track_id: int
    label: str
    color_name: str | None
    confidence: float
    bbox: tuple[int, int, int, int]
    centroid: tuple[int, int]
    trail: deque[tuple[int, int]]
    moving: bool
    missing_frames: int = 0


class SimpleCentroidTracker:
    """Euclidean centroid tracker assigning persistent IDs and motion state across frames."""

    def __init__(self, max_distance: float = 80.0, max_missing: int = 10) -> None:
        self.max_distance = max_distance
        self.max_missing = max_missing
        self._next_id = 1
        self.tracks: dict[int, TrackedObject] = {}

    def update(
        self, detections: list[tuple[tuple[int, int, int, int], str, str | None, float]]
    ) -> list[TrackedObject]:
        if not detections:
            for tid in list(self.tracks.keys()):
                self.tracks[tid].missing_frames += 1
                if self.tracks[tid].missing_frames > self.max_missing:
                    del self.tracks[tid]
            return []

        used_tracks: set[int] = set()
        for bbox, label, color_name, conf in detections:
            x, y, w, h = bbox
            cx, cy = x + w // 2, y + h // 2

            best_tid: int | None = None
            best_dist = self.max_distance
            for tid, tr in self.tracks.items():
                if tid in used_tracks:
                    continue
                dist = hypot(cx - tr.centroid[0], cy - tr.centroid[1])
                if dist < best_dist:
                    best_dist = dist
                    best_tid = tid

            if best_tid is not None:
                tr = self.tracks[best_tid]
                moved_dist = hypot(cx - tr.centroid[0], cy - tr.centroid[1])
                tr.bbox = bbox
                tr.centroid = (cx, cy)
                tr.trail.append((cx, cy))
                tr.label = label
                tr.confidence = conf
                if color_name:
                    tr.color_name = color_name
                tr.moving = moved_dist > 2.5
                tr.missing_frames = 0
                used_tracks.add(best_tid)
            else:
                tid = self._next_id
                self._next_id += 1
                trail: deque[tuple[int, int]] = deque(maxlen=18)
                trail.append((cx, cy))
                self.tracks[tid] = TrackedObject(
                    track_id=tid,
                    label=label,
                    color_name=color_name,
                    confidence=conf,
                    bbox=bbox,
                    centroid=(cx, cy),
                    trail=trail,
                    moving=False,
                )
                used_tracks.add(tid)

        for tid in list(self.tracks.keys()):
            if tid not in used_tracks:
                self.tracks[tid].missing_frames += 1
                if self.tracks[tid].missing_frames > self.max_missing:
                    del self.tracks[tid]

        return [t for t in self.tracks.values() if t.missing_frames == 0]


def _classify_hsv_color(bgr_patch: np.ndarray) -> str | None:
    if bgr_patch.size == 0:
        return None
    hsv = cv2.cvtColor(bgr_patch, cv2.COLOR_BGR2HSV)
    h, s, v = np.median(hsv.reshape(-1, 3), axis=0)
    if v < 55:
        return "black"
    if s < 40 and v > 175:
        return "white"
    if s < 45:
        return "silver"
    if h < 10 or h >= 170:
        return "red"
    if 10 <= h < 25:
        return "yellow"
    if 35 <= h < 85:
        return "green"
    if 90 <= h < 130:
        return "blue"
    return None


def _draw_annotations(
    frame_bgr: np.ndarray,
    tracked: list[TrackedObject],
    zone: str,
    lighting: str,
    frame_idx: int,
    engine_label: str,
) -> tuple[np.ndarray, dict[str, Any]]:
    annotated = frame_bgr.copy()
    person_count = 0
    vehicle_count = 0
    bike_count = 0
    dominant_color: str | None = None

    for tr in tracked:
        x, y, cw, ch = tr.bbox
        if tr.label == "PERSON":
            person_count += 1
            box_color = (34, 197, 94)  # Green
        elif tr.label in ("BICYCLE", "MOTORCYCLE", "BIKE"):
            bike_count += 1
            box_color = (0, 165, 255)  # Amber
        else:
            vehicle_count += 1
            box_color = (235, 160, 40)  # Cyan/Blue
            if tr.color_name and dominant_color is None:
                dominant_color = tr.color_name

        cv2.rectangle(annotated, (x, y), (x + cw, y + ch), box_color, 2)

        pts = list(tr.trail)
        for i in range(1, len(pts)):
            cv2.line(annotated, pts[i - 1], pts[i], box_color, 2)

        state = "Moving" if tr.moving else "Stationary"
        is_veh = tr.label not in ("PERSON",)
        color_prefix = f"{tr.color_name.upper()} " if (is_veh and tr.color_name) else ""
        conf_pct = int(round(tr.confidence * 100))
        text = f"{color_prefix}{tr.label} #{tr.track_id} ({conf_pct}%) | {state}"

        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        label_y = max(y - 8, th + 6)
        cv2.rectangle(annotated, (x, label_y - th - 6), (x + tw + 8, label_y + 2), box_color, -1)
        cv2.putText(
            annotated,
            text,
            (x + 4, label_y - 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (15, 23, 42),
            1,
            cv2.LINE_AA,
        )

    cv2.rectangle(annotated, (0, 0), (annotated.shape[1], 30), (15, 23, 42), -1)
    hud = (
        f"DRONE-FLYT-01 | {zone.upper()} | {engine_label} | "
        f"PERSON:{person_count} VEHICLE:{vehicle_count} BIKE:{bike_count} | {lighting.upper()} | F#{frame_idx}"
    )
    cv2.putText(
        annotated,
        hud,
        (10, 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.44,
        (241, 245, 249),
        1,
        cv2.LINE_AA,
    )

    return annotated, {
        "detector": engine_label,
        "lighting": lighting,
        "person_count": person_count,
        "vehicle_like_count": vehicle_count,
        "bike_count": bike_count,
        "motion_regions": len(tracked),
        "dominant_color": dominant_color,
    }


class OpenCVVideoExtractor:
    """Real YOLOv8n ONNX + OpenCV DNN object detector and centroid tracker."""

    VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}

    def __init__(self) -> None:
        self.settings = get_settings()
        self._ensure_lfs_assets()
        self._yolo_net = self._load_yolo_net()
        self._stream_cache: dict[tuple[str, str], list[bytes]] = {}
        self._tracks_cache: dict[str, dict[str, Any]] = {}

    def _ensure_lfs_assets(self) -> None:
        """Ensure YOLOv8n ONNX and sample CCTV MP4s exist as real binaries (handles Render root=backend & Git LFS)."""
        media_base = "https://media.githubusercontent.com/media/GhanshyamDewangan/flytbase/main"
        targets: list[tuple[Path, str]] = [
            (
                Path(__file__).resolve().parents[2] / "models" / "yolov8n.onnx",
                f"{media_base}/backend/models/yolov8n.onnx",
            )
        ]
        footage_root = self._footage_root()
        footage_root.mkdir(parents=True, exist_ok=True)
        known_videos = [
            "gemini_generated_video_4ff202e2.mp4",
            "gemini_generated_video_79002c85.mp4",
            "gemini_generated_video_9a477094.mp4",
        ]
        for vname in known_videos:
            targets.append((footage_root / vname, f"{media_base}/footage/{vname}"))

        for fp in footage_root.iterdir():
            if fp.is_file() and fp.suffix.lower() in self.VIDEO_EXTENSIONS and fp.name not in known_videos:
                targets.append((fp, f"{media_base}/footage/{fp.name}"))

        for local_path, url in targets:
            if not local_path.exists() or local_path.stat().st_size < 2048:
                try:
                    local_path.parent.mkdir(parents=True, exist_ok=True)
                    with httpx.Client(follow_redirects=True, timeout=45.0) as client:
                        resp = client.get(url)
                        if resp.status_code == 200 and len(resp.content) > 2048:
                            local_path.write_bytes(resp.content)
                            logger.info("Hydrated asset %s (%d bytes)", local_path.name, len(resp.content))
                except Exception as exc:
                    logger.warning("Failed to hydrate asset %s: %s", local_path.name, exc)

    def _load_yolo_net(self) -> Any | None:
        candidates = [
            Path(self.settings.yolo_model_path),
            Path(__file__).resolve().parents[2] / "models" / "yolov8n.onnx",
        ]
        for p in candidates:
            resolved = p.resolve()
            if resolved.exists():
                try:
                    net = cv2.dnn.readNetFromONNX(str(resolved))
                    logger.info("Loaded YOLOv8n ONNX model from %s", resolved)
                    return net
                except Exception as exc:
                    logger.warning("Failed to load YOLOv8n ONNX (%s): %s", resolved, exc)
        return None

    def _footage_root(self) -> Path:
        configured = Path(self.settings.footage_dir)
        if configured.exists():
            return configured.resolve()
        repo_footage = Path(__file__).resolve().parents[3] / "footage"
        return repo_footage.resolve()

    def _frames_root(self) -> Path:
        configured = Path(self.settings.frames_output_dir)
        if not configured.is_absolute():
            # Anchor relative path inside backend/ so root app.py and backend/ share frames
            configured = Path(__file__).resolve().parents[2] / configured
        path = configured.resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    def list_videos(self) -> list[VideoMetadata]:
        root = self._footage_root()
        if not root.exists():
            return []

        items: list[VideoMetadata] = []
        for file_path in sorted(root.iterdir()):
            if not file_path.is_file() or file_path.suffix.lower() not in self.VIDEO_EXTENSIONS:
                continue
            cap = cv2.VideoCapture(str(file_path))
            if not cap.isOpened():
                continue
            try:
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
                duration = round(total / fps, 2) if fps > 0 else 0.0
                items.append(
                    VideoMetadata(
                        filename=file_path.name,
                        size_bytes=file_path.stat().st_size,
                        fps=round(fps, 2),
                        total_frames=total,
                        duration_seconds=duration,
                        width=width,
                        height=height,
                    )
                )
            finally:
                cap.release()
        return items

    def _detect_yolo(
        self, frame_bgr: np.ndarray, conf_threshold: float = 0.24
    ) -> list[tuple[tuple[int, int, int, int], str, str | None, float]]:
        h, w = frame_bgr.shape[:2]
        blob = cv2.dnn.blobFromImage(
            cv2.resize(frame_bgr, (640, 640)),
            1.0 / 255.0,
            (640, 640),
            swapRB=True,
            crop=False,
        )
        self._yolo_net.setInput(blob)
        outputs = self._yolo_net.forward()[0]  # (84, 8400)
        preds = outputs.T  # (8400, 84)

        scores = preds[:, 4:]
        cls_ids = np.argmax(scores, axis=1)
        confs = scores[np.arange(len(preds)), cls_ids]

        valid_mask = (confs >= conf_threshold) & np.isin(cls_ids, list(_SECURITY_CLASSES.keys()))
        if not np.any(valid_mask):
            return []

        filtered_preds = preds[valid_mask]
        filtered_cls = cls_ids[valid_mask]
        filtered_confs = confs[valid_mask]

        is_normalized = float(np.max(filtered_preds[:, :4])) <= 1.5
        x_scale = float(w) if is_normalized else (w / 640.0)
        y_scale = float(h) if is_normalized else (h / 640.0)

        boxes: list[list[int]] = []
        confidences: list[float] = []
        labels: list[str] = []

        for row, cid, conf in zip(filtered_preds, filtered_cls, filtered_confs, strict=False):
            cx, cy, bw, bh = row[:4]
            x1 = max(0, int((cx - bw / 2.0) * x_scale))
            y1 = max(0, int((cy - bh / 2.0) * y_scale))
            box_w = max(1, min(w - x1, int(bw * x_scale)))
            box_h = max(1, min(h - y1, int(bh * y_scale)))
            boxes.append([x1, y1, box_w, box_h])
            confidences.append(float(conf))
            labels.append(_SECURITY_CLASSES[int(cid)])

        indices = cv2.dnn.NMSBoxes(boxes, confidences, conf_threshold, 0.45)
        if len(indices) == 0:
            return []

        results: list[tuple[tuple[int, int, int, int], str, str | None, float]] = []
        for idx in np.array(indices).flatten():
            bx, by, bw, bh = boxes[idx]
            color_name = _classify_hsv_color(frame_bgr[by : by + bh, bx : bx + bw])
            results.append(((bx, by, bw, bh), labels[idx], color_name, confidences[idx]))
        return results

    def _detect_mog2(
        self, frame_bgr: np.ndarray, bg_subtractor: Any
    ) -> list[tuple[tuple[int, int, int, int], str, str | None, float]]:
        h, w = frame_bgr.shape[:2]
        frame_area = float(h * w)
        fg_mask = bg_subtractor.apply(frame_bgr)
        _, fg_mask = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        fg_mask = cv2.dilate(fg_mask, kernel, iterations=2)

        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: list[tuple[tuple[int, int, int, int], str, str | None, float]] = []
        for c in contours:
            area = cv2.contourArea(c)
            if area < frame_area * 0.0025:
                continue
            x, y, cw, ch = cv2.boundingRect(c)
            aspect = cw / max(ch, 1)
            area_ratio = area / max(frame_area, 1.0)
            if aspect < 0.85 and area_ratio < 0.08:
                label = "PERSON"
            elif 0.85 <= aspect <= 1.35 and area_ratio < 0.025:
                label = "MOTORCYCLE"
            else:
                label = "CAR"
            color_name = _classify_hsv_color(frame_bgr[y : y + ch, x : x + cw])
            detections.append(((x, y, cw, ch), label, color_name, 0.72))
        return detections

    def _detect_frame(
        self, frame_bgr: np.ndarray, bg_subtractor: Any
    ) -> tuple[list[tuple[tuple[int, int, int, int], str, str | None, float]], str, str]:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        mean_brightness = float(np.mean(hsv[:, :, 2]))
        lighting = "low_light" if mean_brightness < 75 else "daylight"

        if self._yolo_net is not None:
            return self._detect_yolo(frame_bgr), lighting, "YOLOV8N + TRACKER"
        return self._detect_mog2(frame_bgr, bg_subtractor), lighting, "MOG2 + TRACKER"

    def stream_annotated_mjpeg(
        self, filename: str, zone: str = "Main Gate"
    ) -> Generator[bytes, None, None]:
        """Yield MJPEG frames with real YOLOv8n/OpenCV detections, caching frames for smooth playback."""
        video_path = (self._footage_root() / filename).resolve()
        if not video_path.exists() or video_path.parent != self._footage_root():
            raise NotFoundError("Video", filename)

        cache_key = (filename, zone)
        if cache_key in self._stream_cache and self._stream_cache[cache_key]:
            while True:
                for jpg_bytes in self._stream_cache[cache_key]:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + jpg_bytes + b"\r\n"
                    )
                    time.sleep(0.08)

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return

        bg_sub = cv2.createBackgroundSubtractorMOG2(history=120, varThreshold=32, detectShadows=True)
        tracker = SimpleCentroidTracker()
        frame_idx = 0
        cached_frames: list[bytes] = []

        try:
            while True:
                ok, frame_bgr = cap.read()
                if not ok or frame_bgr is None:
                    if cached_frames:
                        self._stream_cache[cache_key] = cached_frames
                        break
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    frame_idx = 0
                    continue

                frame_idx += 1
                # Sample every 5th frame for fast CPU inference & smooth playback
                if frame_idx % 5 != 1:
                    continue

                h, w = frame_bgr.shape[:2]
                if w > 640:
                    frame_bgr = cv2.resize(frame_bgr, (640, int(h * (640.0 / w))))

                detections, lighting, engine_label = self._detect_frame(frame_bgr, bg_sub)
                tracked = tracker.update(detections)
                annotated, _ = _draw_annotations(
                    frame_bgr, tracked, zone, lighting, frame_idx, engine_label
                )

                ok_jpg, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 72])
                if ok_jpg:
                    jpg_bytes = buf.tobytes()
                    cached_frames.append(jpg_bytes)
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + jpg_bytes + b"\r\n"
                    )
        finally:
            cap.release()

        # Stream smoothly from RAM cache on subsequent loops (~0% CPU)
        while cache_key in self._stream_cache:
            for jpg_bytes in self._stream_cache[cache_key]:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpg_bytes + b"\r\n"
                )
                time.sleep(0.08)

    def get_video_tracks(self, filename: str) -> dict[str, Any]:
        """Return per-frame YOLOv8n + OpenCV CentroidTracker metadata (normalized 0..1 coords)."""
        if filename in self._tracks_cache:
            return self._tracks_cache[filename]

        bundled_tracks = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "tracks"
            / f"{Path(filename).stem}.tracks.json"
        )
        if bundled_tracks.exists():
            try:
                data = json.loads(bundled_tracks.read_text(encoding="utf-8"))
                self._tracks_cache[filename] = data
                return data
            except Exception as exc:
                logger.warning("Failed to read bundled tracks %s: %s", bundled_tracks.name, exc)

        root = self._footage_root()
        video_path = (root / filename).resolve()
        if not video_path.exists() or video_path.parent != root:
            raise NotFoundError("Video", filename)

        tracks_file = video_path.with_suffix(".tracks.json")
        if tracks_file.exists():
            try:
                data = json.loads(tracks_file.read_text(encoding="utf-8"))
                self._tracks_cache[filename] = data
                return data
            except Exception as exc:
                logger.warning("Failed to read cached tracks %s: %s", tracks_file.name, exc)

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return {"filename": filename, "fps": 24.0, "duration_seconds": 0.0, "frames": []}

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        bg_sub = cv2.createBackgroundSubtractorMOG2(history=120, varThreshold=32, detectShadows=True)
        tracker = SimpleCentroidTracker()
        frame_idx = 0
        frames_out: list[dict[str, Any]] = []
        engine_label = "YOLOV8N + TRACKER" if self._yolo_net is not None else "MOG2 + TRACKER"

        try:
            while True:
                ok, frame_bgr = cap.read()
                if not ok or frame_bgr is None:
                    break
                frame_idx += 1
                if frame_idx % 2 != 1:
                    continue

                h, w = frame_bgr.shape[:2]
                if w > 640:
                    frame_bgr = cv2.resize(frame_bgr, (640, int(h * (640.0 / w))))
                fh, fw = frame_bgr.shape[:2]

                detections, lighting, engine_label = self._detect_frame(frame_bgr, bg_sub)
                tracked = tracker.update(detections)

                person_count = 0
                vehicle_count = 0
                bike_count = 0
                objects_out: list[dict[str, Any]] = []

                for tr in tracked:
                    lbl = tr.label.upper()
                    if lbl == "PERSON":
                        person_count += 1
                    elif lbl in ("BICYCLE", "MOTORCYCLE"):
                        bike_count += 1
                    else:
                        vehicle_count += 1

                    x, y, bw, bh = tr.bbox
                    objects_out.append({
                        "track_id": tr.track_id,
                        "label": lbl,
                        "color": tr.color_name.upper() if tr.color_name else None,
                        "confidence": round(float(tr.confidence), 3),
                        "moving": tr.moving,
                        "bbox": [
                            round(x / fw, 4),
                            round(y / fh, 4),
                            round(bw / fw, 4),
                            round(bh / fh, 4),
                        ],
                        "trail": [
                            [round(px / fw, 4), round(py / fh, 4)] for px, py in tr.trail
                        ],
                    })

                frames_out.append({
                    "t": round((frame_idx - 1) / fps, 3),
                    "frame_idx": frame_idx,
                    "lighting": lighting,
                    "person_count": person_count,
                    "vehicle_count": vehicle_count,
                    "bike_count": bike_count,
                    "objects": objects_out,
                })
        finally:
            cap.release()

        payload: dict[str, Any] = {
            "filename": filename,
            "fps": round(fps, 2),
            "duration_seconds": round(total_frames / fps, 2) if fps > 0 else 0.0,
            "detector": engine_label,
            "frames": frames_out,
        }
        try:
            tracks_file.write_text(json.dumps(payload), encoding="utf-8")
        except Exception as exc:
            logger.warning("Could not write tracks cache %s: %s", tracks_file.name, exc)
        self._tracks_cache[filename] = payload
        return payload

    def extract_and_analyze(
        self,
        *,
        filename: str,
        zone: str = "Main Gate",
        drone_id: str = "DRONE-FLYT-01",
        sample_interval_seconds: float = 2.0,
        max_frames: int = 6,
        start_time: datetime | None = None,
    ) -> list[ExtractedVideoStep]:
        video_path = (self._footage_root() / filename).resolve()
        if not video_path.exists() or video_path.parent != self._footage_root():
            raise NotFoundError("Video", filename)

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"Unable to open video file '{filename}'.")

        base_ts = start_time or datetime.now(timezone.utc)
        lat, lon = PROPERTY_ZONES.get(zone, (37.4220, -122.0841))
        frames_dir = self._frames_root()
        raw_stem = video_path.stem.upper()
        stem = raw_stem[-8:] if len(raw_stem) > 10 else raw_stem

        bg_sub = cv2.createBackgroundSubtractorMOG2(history=120, varThreshold=32, detectShadows=True)
        tracker = SimpleCentroidTracker()

        steps: list[ExtractedVideoStep] = []
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
            sample_step = max(1, int(round(fps * sample_interval_seconds)))
            frame_idx = 0
            sample_num = 0

            while sample_num < max_frames:
                ok, frame_bgr = cap.read()
                if not ok or frame_bgr is None:
                    break

                h, w = frame_bgr.shape[:2]
                if w > 720:
                    frame_bgr = cv2.resize(frame_bgr, (720, int(h * (720.0 / w))))

                detections, lighting, engine_label = self._detect_frame(frame_bgr, bg_sub)
                tracked = tracker.update(detections)

                if frame_idx % sample_step == 0:
                    sample_num += 1
                    offset_sec = round(frame_idx / fps, 2) if fps > 0 else float(sample_num)
                    ts = base_ts + timedelta(seconds=offset_sec)
                    frame_id = f"VID-{stem}-{sample_num:03d}"

                    annotated, cv_summary = _draw_annotations(
                        frame_bgr, tracked, zone, lighting, frame_idx, engine_label
                    )
                    image_path = frames_dir / f"{frame_id}.jpg"
                    cv2.imwrite(str(image_path), annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])

                    description = self._build_cv_description(
                        filename=filename,
                        zone=zone,
                        offset_sec=offset_sec,
                        cv_summary=cv_summary,
                    )

                    entity_hints: dict[str, str] = {}
                    if cv_summary["person_count"] > 0:
                        entity_hints["person"] = f"person:cctv-{stem.lower()}"
                    if cv_summary["vehicle_like_count"] > 0:
                        color_tag = cv_summary["dominant_color"] or "unknown"
                        entity_hints["vehicle"] = f"veh:cctv-{color_tag}-{stem.lower()}"

                    steps.append(
                        ExtractedVideoStep(
                            frame=FrameInput(
                                frame_id=frame_id,
                                drone_id=drone_id,
                                timestamp=ts,
                                description=description,
                                source_type="vision_model",
                                entity_hints=entity_hints,
                                extra_metadata={
                                    "video_file": filename,
                                    "timestamp_offset_sec": offset_sec,
                                    "image_url": f"/api/v1/frames/{frame_id}/image",
                                    "cv_metrics": cv_summary,
                                },
                            ),
                            telemetry=TelemetryInput(
                                frame_id=frame_id,
                                timestamp=ts,
                                drone_id=drone_id,
                                latitude=lat,
                                longitude=lon,
                                altitude=30.0,
                                heading=90.0,
                                speed=0.0,
                                drone_status="cctv_hover",
                                monitored_zone=zone,
                            ),
                            image_path=str(image_path),
                            cv_summary=cv_summary,
                        )
                    )

                frame_idx += 1
        finally:
            cap.release()

        return steps

    @staticmethod
    def _build_cv_description(
        *,
        filename: str,
        zone: str,
        offset_sec: float,
        cv_summary: dict[str, Any],
    ) -> str:
        parts = [f"CCTV footage '{filename}' at {offset_sec}s in {zone} ({cv_summary['lighting']} lighting)."]
        if cv_summary["person_count"] > 0:
            parts.append(f"YOLOv8n detected {cv_summary['person_count']} person(s) in {zone}.")
        if cv_summary["vehicle_like_count"] > 0:
            color = cv_summary["dominant_color"]
            color_txt = f"{color} " if color else ""
            parts.append(
                f"Detected {cv_summary['vehicle_like_count']} {color_txt}vehicle(s) in {zone}."
            )
        if cv_summary.get("bike_count", 0) > 0:
            parts.append(f"Detected {cv_summary['bike_count']} two-wheeler/bike(s) in {zone}.")
        if (
            cv_summary["person_count"] == 0
            and cv_summary["vehicle_like_count"] == 0
            and cv_summary.get("bike_count", 0) == 0
        ):
            parts.append(f"Routine visual scan in {zone} with no detections.")
        return " ".join(parts)
