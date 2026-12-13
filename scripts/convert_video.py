from pathlib import Path
import cv2

root = Path(__file__).resolve().parents[1]
webm = root / "demo_walkthrough.webm"
mp4 = root / "demo_walkthrough.mp4"

cap = cv2.VideoCapture(str(webm))
fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
if fps <= 1.0 or fps > 60.0:
    fps = 25.0
w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280)
h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)

out = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
n = 0
while True:
    ok, f = cap.read()
    if not ok or f is None:
        break
    out.write(f)
    n += 1
    if n == 60:
        cv2.imwrite(str(root / "scripts" / "verify_overview.jpg"), f)
    if n == 350:
        cv2.imwrite(str(root / "scripts" / "verify_live.jpg"), f)
cap.release()
out.release()
print(f"Converted {n} frames at {fps:.1f} FPS -> {mp4} ({mp4.stat().st_size} bytes)")
