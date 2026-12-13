"""
Automated browser walkthrough recorder for Drone Security Analyst.
Records a 1280x720 demo video of the live running dashboard (localhost:5173)
and encodes it to H.264 MP4 (demo_walkthrough.mp4) for universal playback & voiceover.
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parents[1]
TEMP_VIDEO_DIR = ROOT_DIR / "scripts" / "_tmp_video"
OUT_WEBM = ROOT_DIR / "demo_walkthrough.webm"
OUT_MP4 = ROOT_DIR / "demo_walkthrough.mp4"


def find_playwright_ffmpeg() -> str | None:
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    if not base.exists():
        return None
    for exe in base.glob("ffmpeg-*/ffmpeg-win64.exe"):
        return str(exe)
    return None


def convert_to_h264_mp4(webm_path: Path, mp4_path: Path) -> None:
    ffmpeg_exe = find_playwright_ffmpeg()
    if ffmpeg_exe:
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(webm_path),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(mp4_path),
            ],
            check=True,
        )
        print(f"Encoded H.264 MP4 -> {mp4_path}")
    else:
        shutil.copy2(webm_path, mp4_path)


def smooth_scroll(page, target_y: int, steps: int = 10, pause: float = 0.08) -> None:
    for i in range(1, steps + 1):
        y = int(target_y * (i / steps))
        page.evaluate(
            f"document.querySelector('main')?.scrollTo({{ top: {y}, behavior: 'instant' }})"
        )
        time.sleep(pause)


def main() -> None:
    if TEMP_VIDEO_DIR.exists():
        shutil.rmtree(TEMP_VIDEO_DIR)
    TEMP_VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(TEMP_VIDEO_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        # 1. Overview Dashboard (wait for real Supabase data to load)
        page.goto("http://localhost:5173/", wait_until="domcontentloaded")
        page.wait_for_selector("h1", timeout=15000)
        time.sleep(4.5)
        smooth_scroll(page, 460)
        time.sleep(4.0)
        smooth_scroll(page, 0)
        time.sleep(2.0)

        # 2. Live & CCTV (YOLOv8n + OpenCV Tracking)
        page.click("a[href='/live']")
        time.sleep(3.0)
        smooth_scroll(page, 260)
        time.sleep(9.0)

        # Switch to second CCTV video
        select = page.locator("select").nth(1)
        if select.locator("option").count() > 1:
            val = select.locator("option").nth(1).get_attribute("value")
            if val:
                select.select_option(val)
                time.sleep(7.0)

        # Click Analyze Footage to demonstrate live processing
        analyze_btn = page.locator("button:has-text('Analyze Footage')")
        if analyze_btn.count() > 0:
            analyze_btn.click()
            time.sleep(4.0)

        smooth_scroll(page, 680)
        time.sleep(3.0)

        # 3. Frame Explorer
        page.click("a[href='/frames']")
        time.sleep(3.0)
        for idx in (0, 5):
            btn = page.locator("button:has-text('VID-')").nth(idx)
            if btn.count() > 0:
                btn.click()
                time.sleep(4.0)

        # Search filter demo
        search_box = page.locator("input[placeholder*='Search']")
        if search_box.count() > 0:
            search_box.fill("Warehouse")
            time.sleep(3.0)
            clear_btn = page.locator("button:has-text('Clear Filters')")
            if clear_btn.count() > 0:
                clear_btn.click()
                time.sleep(2.0)

        # 4. Events
        page.click("a[href='/events']")
        time.sleep(3.0)
        smooth_scroll(page, 420)
        time.sleep(3.0)

        # 5. Timeline
        page.click("a[href='/timeline']")
        time.sleep(3.0)
        smooth_scroll(page, 450)
        time.sleep(3.0)

        # 6. Security Alerts
        page.click("a[href='/alerts']")
        time.sleep(3.0)
        ack_btn = page.locator("button:has-text('Acknowledge')").first
        if ack_btn.count() > 0:
            ack_btn.click()
            time.sleep(2.5)

        # 7. Analytics
        page.click("a[href='/analytics']")
        time.sleep(3.5)
        smooth_scroll(page, 480)
        time.sleep(3.5)

        # 8. Settings & Rules
        page.click("a[href='/settings']")
        time.sleep(3.0)
        smooth_scroll(page, 300)
        time.sleep(2.5)

        # 9. Floating AI Assistant (open, ask questions, drag)
        page.click("button:has-text('AI Assistant')")
        time.sleep(2.0)
        page.click("button:has-text('What happened today?')")
        time.sleep(5.0)
        page.click("button:has-text('How many vehicles entered?')")
        time.sleep(5.0)
        page.click("button:has-text('Which alerts are unresolved?')")
        time.sleep(5.0)

        header = page.locator("text=AI Security Assistant").first
        box = header.bounding_box()
        if box:
            cx = box["x"] + box["width"] / 2
            cy = box["y"] + box["height"] / 2
            page.mouse.move(cx, cy)
            page.mouse.down()
            page.mouse.move(cx - 240, cy - 60, steps=18)
            page.mouse.up()
            time.sleep(2.5)

        video_path = Path(page.video.path())
        context.close()
        browser.close()

    shutil.copy2(video_path, OUT_WEBM)
    convert_to_h264_mp4(OUT_WEBM, OUT_MP4)
    shutil.rmtree(TEMP_VIDEO_DIR, ignore_errors=True)
    print(f"Done! Saved H.264 MP4: {OUT_MP4} ({OUT_MP4.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
