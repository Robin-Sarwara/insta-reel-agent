"""Deterministic Playwright HTML/CSS/SVG -> FFmpeg 1080x1920 @ 30fps renderer for Story2D Reels."""

from __future__ import annotations

import base64
import json
import logging
import subprocess
from pathlib import Path
from typing import Any

import cv2
from PIL import Image

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.studio.media_analysts import probe_media_ffmpeg

logger = logging.getLogger(__name__)

TEMPLATE_PATH = Path(__file__).parent / "stage_template.html"
STAGE_W = 1080
STAGE_H = 1920


def build_stage_html(
    *,
    handle: str,
    title: str,
    fps: int,
    total_duration_sec: float,
    timed_scenes: list[dict[str, Any]],
    out_html_path: Path,
) -> Path:
    """Inject timed scene JSON into `stage_template.html` and write standalone `preview.html`."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    payload = {
        "title": title,
        "handle": handle,
        "fps": int(fps),
        "total_duration_sec": round(float(total_duration_sec), 3),
        "scenes": timed_scenes,
    }
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</script", "<\\/script")
    html = template.replace("/*__STORY_DATA_JSON__*/ {}", safe_json)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    out_html_path.write_text(html, encoding="utf-8")
    return out_html_path


def _build_qc_contact_sheet(mp4_path: Path, out_jpg: Path, timed_scenes: list[dict[str, Any]]) -> Path | None:
    """Save a crisp 2x3 QC contact sheet capturing the mid-action peak of up to 6 scenes."""
    cap = cv2.VideoCapture(str(mp4_path))
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    sample_times: list[float] = []
    for sc in timed_scenes[:6]:
        s0 = float(sc["start_sec"])
        s1 = float(sc["end_sec"])
        sample_times.append(s0 + (s1 - s0) * 0.65)
    while len(sample_times) < min(6, max(1, len(timed_scenes))):
        sample_times.append(sample_times[-1])

    tiles: list[Image.Image] = []
    for ts in sample_times:
        f_idx = min(max(0, total_frames - 1), int(round(ts * fps)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
        ok, fr = cap.read()
        if ok:
            im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            im.thumbnail((540, 960), Image.Resampling.LANCZOS)
            tiles.append(im)
    cap.release()
    if not tiles:
        return None

    cols = min(3, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    tw, th = tiles[0].size
    sheet = Image.new("RGB", (tw * cols, th * rows), (12, 16, 24))
    for idx, im in enumerate(tiles):
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    sheet.save(out_jpg, format="JPEG", quality=88)
    return out_jpg


def _pick_browser_launch_kwargs() -> dict[str, Any]:
    """Use native Chrome/Edge on Windows or system Chrome/Chromium on Linux if installed."""
    edge_paths = (
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    )
    chrome_paths = (
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    )
    linux_paths = (
        Path("/usr/bin/google-chrome"),
        Path("/usr/bin/google-chrome-stable"),
        Path("/usr/bin/chromium"),
        Path("/usr/bin/chromium-browser"),
        Path("/usr/bin/microsoft-edge"),
    )
    kwargs: dict[str, Any] = {
        "headless": True,
        "args": [
            "--disable-gpu-sandbox",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-background-timer-throttling",
        ],
    }
    if any(p.exists() for p in chrome_paths):
        kwargs["channel"] = "chrome"
    elif any(p.exists() for p in edge_paths):
        kwargs["channel"] = "msedge"
    else:
        for lp in linux_paths:
            if lp.exists():
                kwargs["executable_path"] = str(lp)
                break
    return kwargs


def render_story2d_html_to_mp4(
    settings: Settings,
    *,
    html_path: Path,
    audio_path: Path,
    out_mp4_path: Path,
    timed_scenes: list[dict[str, Any]],
    total_duration_sec: float,
    fps: int = 30,
) -> dict[str, Any]:
    """Render `html_path` frame-by-frame via Playwright CDP straight into FFmpeg H.264/AAC MP4."""
    from playwright.sync_api import sync_playwright

    if not html_path.exists():
        raise FileNotFoundError(f"Stage HTML not found: {html_path}")
    if not audio_path.exists():
        raise FileNotFoundError(f"Master audio not found: {audio_path}")

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_log = out_mp4_path.parent / "_story2d_ffmpeg.log"
    total_frames = max(1, int(round(float(total_duration_sec) * float(fps))))

    cmd = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel", "warning",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(int(fps)),
        "-i", "-",
        "-i", str(audio_path.resolve()),
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level", "4.2",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        "-shortest",
        "-movflags", "+faststart",
        str(out_mp4_path.resolve()),
    ]

    logger.info(
        "Rendering Story2D %dx%d @ %dfps | %d scenes | %.2fs (%d frames)",
        STAGE_W, STAGE_H, fps, len(timed_scenes), total_duration_sec, total_frames,
    )

    launch_kwargs = _pick_browser_launch_kwargs()
    file_url = html_path.resolve().as_uri()
    next_pct = 25

    with ffmpeg_log.open("wb") as log_fh:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=log_fh,
        )
        assert proc.stdin is not None
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(**launch_kwargs)
                context = browser.new_context(viewport={"width": STAGE_W, "height": STAGE_H}, device_scale_factor=1)
                page = context.new_page()
                page.goto(file_url, wait_until="load")
                cdp = context.new_cdp_session(page)
                for f_idx in range(total_frames):
                    t_sec = f_idx / float(fps)
                    page.evaluate("t => window.renderAt(t)", t_sec)
                    shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92})
                    proc.stdin.write(base64.b64decode(shot["data"]))
                    pct = int(((f_idx + 1) * 100) / total_frames)
                    if pct >= next_pct:
                        logger.info("Story2D render progress: %d%% (%d/%d frames)", pct, f_idx + 1, total_frames)
                        next_pct += 25
                browser.close()
            proc.stdin.close()
        except Exception:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            proc.kill()
            proc.wait()
            raise
        rc = proc.wait()

    if rc != 0 or not out_mp4_path.exists():
        err_tail = ffmpeg_log.read_text(encoding="utf-8", errors="replace")[-1200:] if ffmpeg_log.exists() else ""
        raise RuntimeError(f"FFmpeg Story2D render failed ({rc}): {err_tail}")

    probe = probe_media_ffmpeg(out_mp4_path)
    qc_sheet = _build_qc_contact_sheet(out_mp4_path, out_mp4_path.parent / "qc_preview.jpg", timed_scenes)
    return {
        "video_path": str(out_mp4_path),
        "qc_sheet_path": str(qc_sheet) if qc_sheet else "",
        "duration_sec": float(probe.get("duration_sec") or 0.0),
        "width": int(probe.get("width") or 0),
        "height": int(probe.get("height") or 0),
        "fps": float(probe.get("fps") or 0.0),
        "has_audio": bool(probe.get("has_audio")),
        "file_size_mb": round(out_mp4_path.stat().st_size / (1024 * 1024), 2),
        "scenes_rendered": len(timed_scenes),
    }
