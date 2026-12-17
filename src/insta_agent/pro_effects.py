"""Studio-grade Pro V2 visual effects, OpenCV grading/LUTs, beat detection & zero-box kinetic typography."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Any

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from insta_agent.config import STYLE_PRESETS, Settings
from insta_agent.models import (
    ColorGrade,
    InkMode,
    TextOverlaySpec,
    TextZone,
    TransitionType,
    VideoHighlightClip,
    VisualCompositionAnalysis,
)
from insta_agent.renderer import REEL_HEIGHT, REEL_WIDTH, _load_font, _wrap_text

logger = logging.getLogger(__name__)


def escape_ffmpeg_filter_path(path: Path | str) -> str:
    """Escape a filesystem path for FFmpeg `-filter_complex` string arguments on Windows/POSIX."""
    normalized = str(Path(path).resolve()).replace("\\", "/")
    return normalized.replace(":", "\\:").replace("'", "\\'")


def _imread_unicode(path: Path) -> np.ndarray | None:
    """Load an image in BGR uint8 format safely even with Unicode paths on Windows."""
    try:
        raw = np.fromfile(str(path), dtype=np.uint8)
        if raw.size > 0:
            img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
            if img is not None:
                return img
    except Exception:
        pass
    try:
        with Image.open(path) as pil_img:
            rgb = np.array(pil_img.convert("RGB"), dtype=np.uint8)
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def _s_curve(x: np.ndarray, strength: float = 0.28) -> np.ndarray:
    """Smooth filmic S-curve centered around midtones (expects x in [0, 1])."""
    return np.clip(x + strength * (x * (1.0 - x) * (2.0 * x - 1.0)) * 2.5, 0.0, 1.0)


def _adjust_saturation(rgb: np.ndarray, scale: float) -> np.ndarray:
    """Adjust chroma around perceptual luminance while preserving highlights/blacks."""
    luma = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])[..., None]
    return np.clip(luma + (rgb - luma) * scale, 0.0, 1.0)


def apply_cinema_grade_rgb(rgb: np.ndarray, grade: ColorGrade = "cinematic") -> np.ndarray:
    """Apply filmic color grading, split-toning, and tonal rolloff to an RGB image/grid.

    Accepts `uint8` `[0..255]` or float `[0..1]` arrays of shape `(..., 3)` and
    returns `uint8` `[0..255]`.
    """
    if grade == "natural":
        if rgb.dtype == np.uint8:
            return rgb
        arr_nat = rgb.astype(np.float32)
        if arr_nat.max() <= 1.0:
            arr_nat = arr_nat * 255.0
        return np.clip(np.round(arr_nat), 0, 255).astype(np.uint8)

    arr = rgb.astype(np.float32)
    if arr.max() > 1.0 or rgb.dtype == np.uint8:
        arr = arr / 255.0
    arr = np.clip(arr, 0.0, 1.0)

    luma = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])[..., None]
    shadow_w = np.power(1.0 - luma, 1.65)
    high_w = np.power(luma, 1.75)

    if grade == "cinematic":
        # Subtle lifted film shadows with teal-slate depth + warm cream highlights
        arr = arr * 0.96 + 0.014
        arr = _s_curve(arr, strength=0.30)
        tint_shadows = np.array([-0.032, 0.010, 0.048], dtype=np.float32)
        tint_highs = np.array([0.042, 0.022, -0.028], dtype=np.float32)
        arr = arr + shadow_w * tint_shadows + high_w * tint_highs
        arr = _adjust_saturation(arr, 1.10)
    elif grade == "warm":
        arr = arr * 0.96 + 0.016
        arr = _s_curve(arr, strength=0.22)
        tint_shadows = np.array([0.015, 0.005, -0.018], dtype=np.float32)
        tint_highs = np.array([0.055, 0.028, -0.038], dtype=np.float32)
        arr = arr + shadow_w * tint_shadows + high_w * tint_highs
        arr = _adjust_saturation(arr, 1.12)
    elif grade == "moody":
        arr = arr * 0.93 + 0.006
        arr = _s_curve(arr, strength=0.34)
        tint_shadows = np.array([-0.038, -0.004, 0.055], dtype=np.float32)
        tint_highs = np.array([0.012, 0.016, 0.022], dtype=np.float32)
        arr = arr + shadow_w * tint_shadows + high_w * tint_highs
        arr = _adjust_saturation(arr, 0.84)
    elif grade == "bw":
        mono = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        mono = _s_curve(mono, strength=0.38)
        mono3 = np.stack([mono, mono, mono], axis=-1)
        # Whisper selenium cool-silver split
        silver = np.array([0.99, 1.00, 1.02], dtype=np.float32)
        arr = mono3 * silver
    elif grade == "vibrant":
        arr = _s_curve(arr, strength=0.28)
        arr = _adjust_saturation(arr, 1.24)
    elif grade == "vintage":
        # Kodachrome matte floor + golden cream highs + emerald-teal shadows
        arr = arr * 0.91 + 0.034
        arr = _s_curve(arr, strength=0.20)
        tint_shadows = np.array([-0.018, 0.024, 0.020], dtype=np.float32)
        tint_highs = np.array([0.050, 0.034, -0.024], dtype=np.float32)
        arr = arr + shadow_w * tint_shadows + high_w * tint_highs
        arr = _adjust_saturation(arr, 0.90)

    return np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)


def generate_cinema_lut_cube(
    grade: ColorGrade,
    out_path: Path,
    size: int = 17,
) -> Path:
    """Write an Adobe `.cube` 3D LUT file for FFmpeg's `lut3d` filter."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    axis = np.linspace(0.0, 1.0, size, dtype=np.float32)
    # .cube order: B outer, G middle, R inner
    bb, gg, rr = np.meshgrid(axis, axis, axis, indexing="ij")
    grid_rgb = np.stack([rr, gg, bb], axis=-1).reshape(-1, 1, 3)
    graded = apply_cinema_grade_rgb(grid_rgb, grade).reshape(-1, 3).astype(np.float32) / 255.0

    lines = [
        f'TITLE "pro_editor_{grade}"',
        f"LUT_3D_SIZE {size}",
        "DOMAIN_MIN 0.0 0.0 0.0",
        "DOMAIN_MAX 1.0 1.0 1.0",
    ]
    lines.extend(f"{row[0]:.6f} {row[1]:.6f} {row[2]:.6f}" for row in graded)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def _fit_crop_9x16(bgr: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    """Center-crop and high-quality Lanczos resize any photo into vertical 9:16."""
    h, w = bgr.shape[:2]
    target_ratio = target_w / target_h
    src_ratio = w / max(h, 1)
    if src_ratio > target_ratio:
        new_w = max(1, int(round(h * target_ratio)))
        x0 = max(0, (w - new_w) // 2)
        cropped = bgr[:, x0 : x0 + new_w]
    else:
        new_h = max(1, int(round(w / target_ratio)))
        y0 = max(0, (h - new_h) // 2)
        cropped = bgr[y0 : y0 + new_h, :]
    interp = cv2.INTER_LANCZOS4 if (cropped.shape[1] < target_w or cropped.shape[0] < target_h) else cv2.INTER_AREA
    return cv2.resize(cropped, (target_w, target_h), interpolation=interp)


def enhance_cinema_photo(
    src_path: Path,
    out_path: Path,
    *,
    grade: ColorGrade = "cinematic",
    target_width: int = REEL_WIDTH,
    target_height: int = REEL_HEIGHT,
    dehaze_strength: float = 0.55,
    grain_std: float = 2.0,
) -> Path:
    """Produce a studio-graded 9:16 still using OpenCV Lab CLAHE dehaze, LUT grading, bloom & micro-grain."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bgr = _imread_unicode(src_path)
    if bgr is None:
        raise FileNotFoundError(f"Could not decode image: {src_path}")

    bgr = _fit_crop_9x16(bgr, target_width, target_height)

    # Strict preservation: when grade == "natural", keep original colors completely untouched (zero filter/grain/dehaze)
    if grade == "natural":
        out_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        Image.fromarray(out_rgb, mode="RGB").save(out_path, format="PNG")
        return out_path

    # Selective Lab CLAHE dehaze on luminance to bring crisp depth to misty/overcast landscapes
    if dehaze_strength > 0.0:
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(
            clipLimit=float(0.8 + 1.8 * np.clip(dehaze_strength, 0.0, 1.0)),
            tileGridSize=(8, 8),
        )
        l_clahe = clahe.apply(l_ch)
        alpha = float(np.clip(dehaze_strength, 0.0, 0.85))
        l_blend = np.clip(
            l_ch.astype(np.float32) * (1.0 - alpha) + l_clahe.astype(np.float32) * alpha,
            0,
            255,
        ).astype(np.uint8)
        bgr = cv2.cvtColor(cv2.merge([l_blend, a_ch, b_ch]), cv2.COLOR_LAB2BGR)

    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    graded = apply_cinema_grade_rgb(rgb, grade).astype(np.float32) / 255.0

    # Gentle crisp micro-detail (unsharp mask)
    blur_detail = cv2.GaussianBlur(graded, (0, 0), sigmaX=1.4)
    graded = np.clip(graded + (graded - blur_detail) * 0.22, 0.0, 1.0)

    # Soft atmospheric highlight halation/bloom
    luma = 0.299 * graded[..., 0] + 0.587 * graded[..., 1] + 0.114 * graded[..., 2]
    hi_mask = np.clip((luma - 0.62) / 0.38, 0.0, 1.0)[..., None]
    bloom_src = graded * hi_mask
    bloom = cv2.GaussianBlur(bloom_src, (0, 0), sigmaX=18.0)
    graded = np.clip(graded + bloom * 0.14, 0.0, 1.0)

    # Soft optical edge vignette (keeps center crisp, subtly frames the edges)
    yy = np.linspace(-1.0, 1.0, target_height, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, target_width, dtype=np.float32)[None, :]
    radial = np.sqrt(0.75 * xx * xx + yy * yy)
    vignette = 1.0 - 0.16 * np.clip((radial - 0.55) / 0.70, 0.0, 1.0) ** 1.6
    graded = np.clip(graded * vignette[..., None], 0.0, 1.0)

    # Organic deterministic 35mm micro-grain in luminance
    if grain_std > 0.0:
        rng = np.random.default_rng(42)
        noise = rng.normal(0.0, grain_std / 255.0, (target_height, target_width, 1)).astype(np.float32)
        graded = np.clip(graded + noise, 0.0, 1.0)

    out_rgb = np.clip(np.round(graded * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(out_rgb, mode="RGB").save(out_path, format="PNG")
    return out_path


_REMBG_SESSIONS: dict[str, Any] = {}


def _compute_subject_alpha_mask(
    rgb_small: np.ndarray,
    model_name: str = "isnet-general-use",
) -> np.ndarray | None:
    """Run CPU ONNX subject segmentation (`rembg`) and return uint8 alpha mask `(H, W)`."""
    try:
        import rembg  # type: ignore[import-untyped]
    except Exception as exc:
        logger.debug("rembg not available: %s", exc)
        return None

    for candidate in dict.fromkeys((model_name, "u2net")):
        try:
            if candidate not in _REMBG_SESSIONS:
                _REMBG_SESSIONS[candidate] = rembg.new_session(candidate)
            session = _REMBG_SESSIONS[candidate]
            mask_img = rembg.remove(
                Image.fromarray(rgb_small, mode="RGB"),
                only_mask=True,
                session=session,
            )
            arr = np.array(mask_img.convert("L"), dtype=np.uint8)
            if arr.shape[:2] == rgb_small.shape[:2]:
                return arr
        except Exception as exc:
            logger.warning("rembg segmentation failed with %s: %s", candidate, exc)
    return None


def extract_subject_depth_layers(
    enhanced_img_path: Path,
    out_dir: Path,
    *,
    seg_idx: int = 0,
    model_name: str = "isnet-general-use",
    mock: bool = False,
) -> dict[str, Any]:
    """Segment foreground subject (`seg_{i}_fg.png`) & cleanly inpaint background (`seg_{i}_bg.png`) for 2.5D parallax."""
    if mock:
        return {"has_subject": False}

    bgr = _imread_unicode(enhanced_img_path)
    if bgr is None:
        return {"has_subject": False}

    h, w = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    max_dim = 1024
    scale = min(1.0, max_dim / max(h, w))
    if scale < 1.0:
        sw, sh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        rgb_small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    else:
        rgb_small = rgb

    raw_mask = _compute_subject_alpha_mask(rgb_small, model_name=model_name)
    if raw_mask is None:
        return {"has_subject": False}

    if raw_mask.shape[:2] != (h, w):
        alpha = cv2.resize(raw_mask, (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        alpha = raw_mask.copy()

    # Clean speck noise & measure foreground coverage gate (0.06..0.72)
    morph_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, morph_k)
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, morph_k)

    fg_bool = alpha > 128
    coverage = float(np.mean(fg_bool))
    if not (0.06 <= coverage <= 0.72):
        return {"has_subject": False, "coverage": round(coverage, 3)}

    ys, xs = np.where(fg_bool)
    subject_bbox = (
        round(float(xs.min()) / w, 3),
        round(float(ys.min()) / h, 3),
        round(float(xs.max()) / w, 3),
        round(float(ys.max()) / h, 3),
    )

    alpha_soft = cv2.GaussianBlur(alpha, (0, 0), sigmaX=1.0)

    # Tightly inpaint only ~3px around the subject edge so fg_zoom covers its own footprint with zero blurry halo
    dilate_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    dilated_mask = cv2.dilate((alpha > 20).astype(np.uint8) * 255, dilate_k)

    inpaint_w, inpaint_h = 540, 960
    small_bgr = cv2.resize(bgr, (inpaint_w, inpaint_h), interpolation=cv2.INTER_AREA)
    small_mask = cv2.resize(dilated_mask, (inpaint_w, inpaint_h), interpolation=cv2.INTER_NEAREST)
    inpainted_small = cv2.inpaint(small_bgr, small_mask, inpaintRadius=5, flags=cv2.INPAINT_TELEA)
    inpainted_rgb = cv2.cvtColor(
        cv2.resize(inpainted_small, (w, h), interpolation=cv2.INTER_LANCZOS4),
        cv2.COLOR_BGR2RGB,
    ).astype(np.float32)

    blend_mask = (cv2.GaussianBlur(dilated_mask, (0, 0), sigmaX=2.0).astype(np.float32) / 255.0)[..., None]
    clean_bg = np.clip(
        rgb.astype(np.float32) * (1.0 - blend_mask) + inpainted_rgb * blend_mask,
        0,
        255,
    ).astype(np.uint8)

    out_dir.mkdir(parents=True, exist_ok=True)
    bg_path = out_dir / f"seg_{seg_idx}_bg.png"
    fg_path = out_dir / f"seg_{seg_idx}_fg.png"
    Image.fromarray(clean_bg, mode="RGB").save(bg_path, format="PNG")
    fg_rgba = np.dstack([rgb, alpha_soft])
    Image.fromarray(fg_rgba, mode="RGBA").save(fg_path, format="PNG")

    return {
        "has_subject": True,
        "bg_path": bg_path,
        "fg_path": fg_path,
        "coverage": round(coverage, 3),
        "subject_bbox": subject_bbox,
    }


def build_video_analysis_proxy(
    ffmpeg_exe: str,
    src_video: Path,
    out_proxy: Path,
    *,
    max_duration_sec: float = 180.0,
    max_bytes: int = 16_000_000,
    font_path: Path | None = None,
) -> Path | None:
    """Transcode an uploaded video to a compact timecoded MP4 (video + audio) for Gemini Video Understanding."""
    out_proxy.parent.mkdir(parents=True, exist_ok=True)
    resolved_font = font_path or (Path(__file__).resolve().parent.parent.parent / "assets" / "fonts" / "DMSans-Medium.ttf")
    has_font = resolved_font is not None and Path(resolved_font).exists()
    attempts = [
        ("540", "4", "26"),
        ("480", "2", "30"),
        ("360", "1", "35"),
    ]
    for max_w, fps_val, crf_val in attempts:
        base_vf = f"scale='min({max_w},iw)':-2,fps={fps_val}"
        vf_candidates: list[str] = []
        if has_font:
            escaped = escape_ffmpeg_filter_path(Path(resolved_font))
            vf_candidates.append(
                f"{base_vf},drawtext=fontfile='{escaped}':text='%{{pts\\:flt}}s':"
                f"x=12:y=12:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.75:boxborderw=6"
            )
        vf_candidates.append(base_vf)

        for vf in vf_candidates:
            cmd = [
                ffmpeg_exe,
                "-y",
                "-t",
                f"{max(2.0, max_duration_sec):.1f}",
                "-i",
                str(src_video),
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-vf",
                vf,
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                crf_val,
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "48k",
                "-ac",
                "1",
                "-ar",
                "22050",
                "-movflags",
                "+faststart",
                str(out_proxy),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode == 0 and out_proxy.exists():
                sz = out_proxy.stat().st_size
                if 500 <= sz <= max_bytes:
                    return out_proxy
                break
    return None


def analyze_video_highlights_local(
    video_path: Path,
    *,
    media_id: str,
    duration_sec: float,
    target_total_sec: float | None = None,
    max_clips: int = 4,
) -> list[VideoHighlightClip]:
    """Deterministic OpenCV scene/sharpness/motion analyzer to trim dead parts and pick highlight windows."""
    eff_dur = max(1.2, float(duration_sec or 0.0))
    transitions_cycle: tuple[TransitionType, ...] = (
        "dissolve",
        "smoothleft",
        "zoomin",
        "hblur",
        "smoothright",
    )

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return [
            VideoHighlightClip(
                media_id=media_id,
                start_sec=0.0,
                end_sec=round(eff_dur, 2),
                energy_score=7.0,
                transition_in="cut",
                reason="Full clip kept (video capture unavailable)",
            )
        ]

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if fps <= 0.5 or fps > 120.0:
        fps = 30.0
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
    if duration_sec <= 0.0 and frame_count > 0:
        eff_dur = max(1.2, float(frame_count / fps))

    stride = max(1, int(round(fps * 0.5)))  # ~2.0 Hz sampling (0.5s bins)
    bins: list[tuple[float, float]] = []
    prev_gray: np.ndarray | None = None
    frame_idx = 0
    while True:
        grabbed = cap.grab()
        if not grabbed:
            break
        if frame_idx % stride == 0:
            ok, frame = cap.retrieve()
            if not ok or frame is None:
                frame_idx += 1
                continue
            h, w = frame.shape[:2]
            if w > 240:
                small_h = max(16, int(round(h * (240.0 / w))))
                frame = cv2.resize(frame, (240, small_h), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            luma = float(np.mean(gray))
            if luma < 14.0 or luma > 245.0:
                score = 0.0
            else:
                sharpness = min(1.0, float(cv2.Laplacian(gray, cv2.CV_64F).var()) / 220.0)
                if prev_gray is None or prev_gray.shape != gray.shape:
                    motion = 0.35
                else:
                    motion = float(np.mean(cv2.absdiff(prev_gray, gray))) / 32.0
                if motion < 0.02:
                    motion_score = 0.05
                elif motion <= 0.85:
                    motion_score = min(1.0, 0.35 + (motion / 0.85) * 0.65)
                elif motion <= 1.4:
                    motion_score = 0.85
                else:
                    motion_score = max(0.25, 0.85 - (motion - 1.4) * 0.35)
                score = round(0.55 * sharpness + 0.45 * motion_score, 4)
            prev_gray = gray
            bins.append((round(frame_idx / fps, 2), score))
        frame_idx += 1
    cap.release()

    if not bins:
        return [
            VideoHighlightClip(
                media_id=media_id,
                start_sec=0.0,
                end_sec=round(eff_dur, 2),
                energy_score=7.0,
                transition_in="cut",
                reason="Full clip kept",
            )
        ]

    if len(bins) >= 2 and bins[0][1] > 0.0 and bins[1][1] > 0.0:
        bins[0] = (bins[0][0], bins[1][1])

    # Preserve short clips <= 5.0s as 1 segment while trimming only dead black/blown frames
    if eff_dur <= 5.0:
        active_indices = [i for i, (_, s) in enumerate(bins) if s > 0.0]
        if active_indices:
            st = bins[active_indices[0]][0]
            en = min(eff_dur, bins[active_indices[-1]][0] + 0.5)
            if en - st < 1.5:
                st = max(0.0, min(eff_dur - 1.5, st))
                en = min(eff_dur, st + 1.5)
        else:
            st, en = 0.0, eff_dur
        return [
            VideoHighlightClip(
                media_id=media_id,
                start_sec=round(st, 2),
                end_sec=round(en, 2),
                energy_score=8.0,
                transition_in="cut",
                reason="Clean trimmed short clip",
            )
        ]

    scores = [s for _, s in bins]
    thresh = max(0.18, float(np.median(scores)) * 0.65)
    good_flags = [s >= thresh for s in scores]

    spans: list[tuple[float, float, float]] = []
    cur_start_idx: int | None = None
    for idx, is_good in enumerate(good_flags):
        if is_good and cur_start_idx is None:
            cur_start_idx = idx
        elif (not is_good) and cur_start_idx is not None:
            st = bins[cur_start_idx][0]
            en = min(eff_dur, bins[idx - 1][0] + 0.5)
            if en - st >= 1.0:
                avg_sc = float(np.mean(scores[cur_start_idx:idx]))
                spans.append((st, en, avg_sc))
            cur_start_idx = None
    if cur_start_idx is not None:
        st = bins[cur_start_idx][0]
        en = min(eff_dur, bins[-1][0] + 0.5)
        if en - st >= 1.0:
            avg_sc = float(np.mean(scores[cur_start_idx:]))
            spans.append((st, en, avg_sc))

    # Detect whether distinct active spans were cut from dead frames OR the entire clip is continuously good
    dead_bins_exist = any(not g for g in good_flags)
    if not spans or (not dead_bins_exist and len(spans) == 1 and (spans[0][1] - spans[0][0]) >= eff_dur * 0.85):
        # Partition continuously active clip into crisp 2.8s-3.5s highlight windows
        win_sec = 3.0
        n_windows = max(2, int(eff_dur // win_sec))
        candidates: list[tuple[float, float, float]] = []
        step_sec = max(2.2, eff_dur / n_windows)
        t_cur = 0.0
        while t_cur + 1.5 <= eff_dur + 0.05:
            t_end = min(eff_dur, t_cur + min(3.5, step_sec))
            win_scores = [s for t, s in bins if t_cur <= t < t_end]
            candidates.append((round(t_cur, 2), round(t_end, 2), float(np.mean(win_scores or [0.5]))))
            t_cur += step_sec
        picked = sorted(candidates, key=lambda c: c[2], reverse=True)[:max_clips]
        picked.sort(key=lambda c: c[0])
    else:
        # Cap overly long active spans to <= 4.0s around their peak sub-window, then sort chronologically
        capped: list[tuple[float, float, float]] = []
        for st, en, avg_sc in spans:
            if en - st > 4.0:
                best_sub_st = st
                best_sub_sc = -1.0
                probe_t = st
                while probe_t + 3.5 <= en + 0.05:
                    sub_sc = float(np.mean([s for t, s in bins if probe_t <= t <= probe_t + 3.5] or [avg_sc]))
                    if sub_sc > best_sub_sc:
                        best_sub_sc = sub_sc
                        best_sub_st = probe_t
                    probe_t += 0.5
                capped.append((round(best_sub_st, 2), round(min(en, best_sub_st + 3.5), 2), best_sub_sc))
            else:
                capped.append((round(st, 2), round(en, 2), avg_sc))
        if len(capped) > max_clips:
            capped = sorted(capped, key=lambda c: c[2], reverse=True)[:max_clips]
            capped.sort(key=lambda c: c[0])
        picked = capped

    if not picked:
        return [
            VideoHighlightClip(
                media_id=media_id,
                start_sec=0.0,
                end_sec=round(min(eff_dur, 4.0), 2),
                energy_score=6.5,
                transition_in="cut",
                reason="Fallback primary highlight window",
            )
        ]

    # Respect optional total target duration budget proportionally
    if target_total_sec and target_total_sec >= 2.0:
        cur_sum = sum(en - st for st, en, _ in picked)
        if cur_sum > target_total_sec * 1.15 and len(picked) > 1:
            scale = target_total_sec / cur_sum
            trimmed: list[tuple[float, float, float]] = []
            for st, en, sc in picked:
                new_d = max(1.2, (en - st) * scale)
                trimmed.append((st, round(min(eff_dur, st + new_d), 2), sc))
            picked = trimmed

    out: list[VideoHighlightClip] = []
    for idx, (st, en, avg_sc) in enumerate(picked):
        tr: TransitionType = "cut" if idx == 0 else transitions_cycle[(idx - 1) % len(transitions_cycle)]
        out.append(
            VideoHighlightClip(
                media_id=media_id,
                start_sec=round(max(0.0, st), 2),
                end_sec=round(min(eff_dur, max(st + 1.0, en)), 2),
                energy_score=round(min(10.0, max(4.0, avg_sc * 10.0)), 1),
                transition_in=tr,
                reason="High-sharpness active scene highlight",
            )
        )
    return out


def analyze_image_negative_space(img_path: Path) -> VisualCompositionAnalysis:
    """Fast deterministic OpenCV spatial-clutter & luminance detector for overlay placement."""
    bgr = _imread_unicode(img_path)
    if bgr is None:
        return VisualCompositionAnalysis()

    # Work at 360x640 for speed
    small = _fit_crop_9x16(bgr, 360, 640)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F, ksize=3))

    # Candidate vertical text bands inside 10% horizontal margins
    x0, x1 = int(360 * 0.10), int(360 * 0.90)
    candidates: list[tuple[TextZone, float, float, float, float]] = [
        ("upper_sky", 0.07, 0.25, 0.145, 0.0),
        ("upper_third", 0.18, 0.36, 0.255, 0.015),
        ("center", 0.36, 0.56, 0.455, 0.035),
        ("lower_third", 0.63, 0.80, 0.71, 0.045),  # IG bottom UI safe penalty
    ]

    best_zone: TextZone = "upper_sky"
    best_y_ratio = 0.145
    best_band_ya, best_band_yb = int(640 * 0.07), int(640 * 0.25)
    best_luma = 0.70
    best_score = 1e9

    for zone, y_start, y_end, y_center, penalty in candidates:
        ya, yb = int(640 * y_start), int(640 * y_end)
        patch_gray = gray[ya:yb, x0:x1]
        patch_lap = lap[ya:yb, x0:x1]
        edge_energy = float(np.mean(patch_lap))
        std_luma = float(np.std(patch_gray))
        score = edge_energy * 2.2 + std_luma * 1.1 + penalty
        if score < best_score:
            best_score = score
            best_zone = zone
            best_y_ratio = y_center
            best_band_ya, best_band_yb = ya, yb
            best_luma = float(np.mean(patch_gray))

    # Evaluate left/center/right horizontal sub-windows inside winning vertical band
    best_x_ratio = 0.50
    best_h_score = 1e9
    best_p15 = float(np.percentile(gray[best_band_ya:best_band_yb, x0:x1], 15))
    best_std = float(np.std(gray[best_band_ya:best_band_yb, x0:x1]))
    half_w = int(360 * 0.29)
    for cand_x in (0.40, 0.50, 0.60):
        cx = int(360 * cand_x)
        hx0 = max(0, cx - half_w)
        hx1 = min(360, cx + half_w)
        h_gray = gray[best_band_ya:best_band_yb, hx0:hx1]
        h_lap = lap[best_band_ya:best_band_yb, hx0:hx1]
        h_bias = -0.01 if abs(cand_x - 0.50) < 0.01 else 0.0
        h_std = float(np.std(h_gray))
        h_score = float(np.mean(h_lap)) * 2.2 + h_std * 1.1 + h_bias
        if h_score < best_h_score:
            best_h_score = h_score
            best_x_ratio = cand_x
            best_luma = float(np.mean(h_gray))
            best_p15 = float(np.percentile(h_gray, 15))
            best_std = h_std

    ink: InkMode = "dark_ink" if (best_luma >= 0.70 and best_p15 >= 0.56 and best_std <= 0.16) else "light_ink"
    return VisualCompositionAnalysis(
        safe_zone=best_zone,
        y_ratio=round(best_y_ratio, 3),
        x_ratio=round(best_x_ratio, 3),
        zone_luma=round(best_luma, 3),
        recommended_ink=ink,
        recommended_grade="natural",
        scene_summary=f"Auto-detected clean {best_zone} zone (x={best_x_ratio:.2f}, luma={best_luma:.2f}).",
    )


def detect_audio_beats(
    audio_path: Path,
    ffmpeg_exe: str | None = None,
    *,
    duration_sec: float = 12.0,
    min_gap_sec: float = 0.40,
) -> list[float]:
    """Detect rhythmic energy-onset beat timestamps in seconds using FFmpeg PCM decode + NumPy."""
    exe = ffmpeg_exe or imageio_ffmpeg.get_ffmpeg_exe()
    sr = 16000
    cmd = [
        exe,
        "-v",
        "error",
        "-i",
        str(audio_path),
        "-t",
        f"{max(1.0, duration_sec):.2f}",
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "s16le",
        "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False, timeout=20)
        if proc.returncode != 0 or len(proc.stdout) < sr // 2:
            raise RuntimeError("empty pcm stream")
        samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    except Exception as exc:
        logger.debug("Beat detection fallback (%s)", exc)
        return [round(t, 2) for t in (0.75, 2.5, 4.5, 6.5, 8.5) if t < duration_sec - 0.5]

    hop = 400  # 25ms frame step (40 Hz envelope)
    n_frames = len(samples) // hop
    if n_frames < 8:
        return [0.75]

    frames = samples[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-8)
    onset = np.maximum(0.0, np.diff(rms, prepend=rms[0]))

    # Smooth onset lightly (3-tap) and compare against local rolling mean + std
    kernel = np.array([0.25, 0.5, 0.25], dtype=np.float32)
    onset_s = np.convolve(onset, kernel, mode="same")
    thresh = float(np.mean(onset_s) + 0.95 * np.std(onset_s))

    beats: list[float] = []
    min_frames = max(1, int(round(min_gap_sec * (sr / hop))))
    last_idx = -min_frames
    for idx in range(1, n_frames - 1):
        val = float(onset_s[idx])
        if val > thresh and val >= float(onset_s[idx - 1]) and val >= float(onset_s[idx + 1]):
            if idx - last_idx >= min_frames:
                t_sec = round(idx * hop / sr, 2)
                if 0.30 <= t_sec <= max(0.8, duration_sec - 0.45):
                    beats.append(t_sec)
                    last_idx = idx

    if not beats:
        return [round(t, 2) for t in (0.75, 2.75, 5.0, 7.25) if t < duration_sec - 0.5]
    return beats[:24]


def _resolve_ink_mode(spec: TextOverlaySpec, zone_luma: float | None) -> str:
    if spec.ink_mode in ("dark_ink", "light_ink"):
        return spec.ink_mode
    if zone_luma is not None and zone_luma >= 0.72:
        return "dark_ink"
    return "light_ink"


def measure_timeline_overlay_contrast(
    segments: Sequence[Any],
    seg_starts: Sequence[float],
    *,
    start_sec: float,
    end_sec: float,
    x_ratio: float = 0.5,
    y_ratio: float = 0.455,
    sample_count: int = 5,
) -> dict[str, Any]:
    """Sample real frames over [start_sec, end_sec] under the text box to guarantee readable ink polarity."""
    fallback: dict[str, Any] = {
        "has_samples": False,
        "recommended_ink": "light_ink",
        "busy_bg": True,
        "scrim_alpha": 105,
    }
    if not segments or not seg_starts:
        return fallback

    n_samples = max(1, min(9, int(sample_count)))
    t0 = max(0.0, float(start_sec))
    t1 = max(t0 + 0.05, float(end_sec))
    if n_samples == 1:
        times = [(t0 + t1) * 0.5]
    else:
        times = [t0 + (t1 - t0) * (i / (n_samples - 1)) for i in range(n_samples)]

    cx = max(0.15, min(0.85, float(x_ratio or 0.5)))
    cy = max(0.08, min(0.85, float(y_ratio or 0.455)))
    px_cx = int(round(360 * cx))
    px_cy = int(round(640 * cy))
    half_w = int(360 * 0.36)
    half_h = int(640 * 0.11)
    x0, x1 = max(0, px_cx - half_w), min(360, px_cx + half_w)
    y0, y1 = max(0, px_cy - half_h), min(640, px_cy + half_h)

    img_cache: dict[str, np.ndarray | None] = {}
    cap_cache: dict[str, Any] = {}
    frame_means: list[float] = []
    frame_stds: list[float] = []
    pixel_chunks: list[np.ndarray] = []

    try:
        for t in times:
            seg_idx = 0
            best_dist = 1e9
            for idx, seg in enumerate(segments):
                s_st = float(seg_starts[idx])
                s_en = s_st + float(getattr(seg, "effective_duration_sec", 3.0) or 3.0)
                if s_st <= t <= s_en + 0.02:
                    seg_idx = idx
                    best_dist = 0.0
                    break
                dist = min(abs(t - s_st), abs(t - s_en))
                if dist < best_dist:
                    best_dist = dist
                    seg_idx = idx

            seg = segments[seg_idx]
            bgr: np.ndarray | None = None
            if getattr(seg, "kind", "image") == "image":
                src = getattr(seg, "styled_2x_path", None) or getattr(seg, "source_path", None)
                if src is not None:
                    key = str(src)
                    if key not in img_cache:
                        img_cache[key] = _imread_unicode(Path(src))
                    bgr = img_cache[key]
            else:
                src = getattr(seg, "source_path", None)
                if src is not None:
                    key = str(src)
                    if key not in cap_cache:
                        cap = cv2.VideoCapture(key)
                        cap_cache[key] = cap if cap.isOpened() else None
                    cap = cap_cache[key]
                    if cap is not None:
                        trim_st = float(getattr(seg, "trim_start_sec", 0.0) or 0.0)
                        spd = float(getattr(seg, "speed", 1.0) or 1.0)
                        src_t = max(0.0, trim_st + max(0.0, t - float(seg_starts[seg_idx])) * spd)
                        cap.set(cv2.CAP_PROP_POS_MSEC, src_t * 1000.0)
                        ok, frame = cap.read()
                        if ok and frame is not None:
                            bgr = frame

            if bgr is None:
                continue

            small = _fit_crop_9x16(bgr, 360, 640)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
            patch = gray[y0:y1, x0:x1]
            if patch.size == 0:
                continue
            frame_means.append(float(np.mean(patch)))
            frame_stds.append(float(np.std(patch)))
            pixel_chunks.append(patch.ravel())
    finally:
        for cap in cap_cache.values():
            if cap is not None:
                cap.release()

    if not pixel_chunks:
        return fallback

    all_pixels = np.concatenate(pixel_chunks)
    min_mean_luma = float(min(frame_means))
    mean_luma = float(np.mean(frame_means))
    p15_luma = float(np.percentile(all_pixels, 15))
    p85_luma = float(np.percentile(all_pixels, 85))
    texture_std = float(max(frame_stds))

    is_clean_bright = min_mean_luma >= 0.72 and p15_luma >= 0.58 and texture_std <= 0.16
    recommended_ink = "dark_ink" if is_clean_bright else "light_ink"
    busy_bg = (texture_std >= 0.14) or ((p85_luma - p15_luma) >= 0.38)
    scrim_alpha = int(round(min(150, max(78, 78 + (p85_luma * 45.0) + (texture_std * 110.0)))))

    return {
        "has_samples": True,
        "recommended_ink": recommended_ink,
        "min_mean_luma": round(min_mean_luma, 3),
        "mean_luma": round(mean_luma, 3),
        "p15_luma": round(p15_luma, 3),
        "p85_luma": round(p85_luma, 3),
        "texture_std": round(texture_std, 3),
        "busy_bg": busy_bg,
        "scrim_alpha": scrim_alpha,
    }


def _draw_feathered_scrim(
    canvas: Image.Image,
    band_center_y: int,
    band_height: int,
    *,
    peak_alpha: int = 58,
) -> Image.Image:
    """Composite an invisible wide feathered gradient band (zero visible rectangle edges)."""
    w, h = canvas.size
    yy = np.arange(h, dtype=np.float32)
    sigma = max(40.0, band_height * 0.62)
    profile = np.exp(-0.5 * ((yy - band_center_y) / sigma) ** 2)
    alphas = np.clip(np.round(profile * peak_alpha), 0, 255).astype(np.uint8)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 3] = alphas[:, None]
    scrim_img = Image.fromarray(rgba, mode="RGBA")
    return Image.alpha_composite(canvas, scrim_img)


def _render_behind_subject_display_layer(
    text: str,
    settings: Settings,
    out_path: Path,
    *,
    ink_mode: str,
    width: int,
    height: int,
    y_center_ratio: float,
    target_font_size: int = 145,
    alpha_val: int = 120,
    start_sec: float = 0.0,
    end_sec: float = 4.0,
    kinetic: bool = True,
) -> dict[str, Any]:
    """Render bold magazine display wordmarks meant to sit cleanly behind the segmented subject."""
    display = text.strip().upper()
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    max_w = int(width * 0.86)
    font_sz = max(64, target_font_size)
    font = _load_font(settings, "oswald", font_sz, italic=False)
    lines = _wrap_text(draw, display, font, max_w)
    while len(lines) > 2 and font_sz > 64:
        font_sz = int(font_sz * 0.85)
        font = _load_font(settings, "oswald", font_sz, italic=False)
        lines = _wrap_text(draw, display, font, max_w)
    while font_sz > 58 and any((draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0]) > max_w for ln in lines):
        font_sz = int(font_sz * 0.88)
        font = _load_font(settings, "oswald", font_sz, italic=False)
        lines = _wrap_text(draw, display, font, max_w)

    line_gap = max(10, int(font_sz * 0.14))
    heights = [max(48, draw.textbbox((0, 0), ln, font=font)[3] - draw.textbbox((0, 0), ln, font=font)[1]) for ln in lines]
    widths = [draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0] for ln in lines]
    block_h = sum(heights) + line_gap * max(0, len(lines) - 1)
    y0 = max(int(height * 0.12), min(height - block_h - int(height * 0.18), int(height * y_center_ratio) - block_h // 2))

    color = (22, 28, 36, alpha_val) if ink_mode == "dark_ink" else (252, 250, 246, alpha_val)
    cur_y = y0
    for ln, lw, lh in zip(lines, widths, heights):
        lx = (width - lw) // 2
        draw.text((lx, cur_y), ln, font=font, fill=color)
        cur_y += lh + line_gap

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {
        "path": out_path,
        "start_sec": round(float(start_sec), 2),
        "end_sec": round(float(end_sec), 2),
        "kinetic": kinetic,
        "slide_px": 18,
        "fade_sec": 0.55,
        "behind_subject": True,
    }


def render_zero_box_editorial_layers(
    spec: TextOverlaySpec,
    settings: Settings,
    out_dir: Path,
    idx: int,
    *,
    zone_luma: float | None = None,
    subject_bbox: tuple[float, float, float, float] | None = None,
    enable_eyebrow_behind: bool = False,
    scrim_alpha: int | None = None,
    contrast_boost: bool = False,
    width: int = REEL_WIDTH,
    height: int = REEL_HEIGHT,
) -> list[dict[str, Any]]:
    """Render box-free studio editorial RGBA layer(s) with adaptive ink, horizontal avoidance & depth behind-subject."""
    out_dir.mkdir(parents=True, exist_ok=True)
    style = STYLE_PRESETS.get(spec.style_preset, STYLE_PRESETS["poetic_serif"])
    ink_mode = _resolve_ink_mode(spec, zone_luma)

    # Case A: explicit behind-subject editorial display wordmark
    if spec.behind_subject:
        y_center = float(spec.y_ratio) if spec.y_ratio is not None else (
            max(0.24, min(0.50, subject_bbox[1] - 0.005)) if subject_bbox is not None else 0.36
        )
        alpha_val = 195 if ink_mode == "dark_ink" else 210
        behind_path = out_dir / f"overlay_{idx:02d}_behind.png"
        return [
            _render_behind_subject_display_layer(
                spec.text,
                settings,
                behind_path,
                ink_mode=ink_mode,
                width=width,
                height=height,
                y_center_ratio=y_center,
                target_font_size=int(round(155 * float(spec.font_scale))),
                alpha_val=alpha_val,
                start_sec=spec.start_sec,
                end_sec=spec.end_sec,
                kinetic=spec.kinetic,
            )
        ]

    font_role = str(style.get("font_role", "garamond"))
    italic = bool(style.get("italic", False))
    base_size = int(round(int(style.get("font_size", 48)) * float(spec.font_scale)))

    x_ratio = max(0.34, min(0.66, float(getattr(spec, "x_ratio", 0.5) or 0.5)))
    is_shifted_x = abs(x_ratio - 0.5) >= 0.06
    max_text_w = int(width * (0.66 if is_shifted_x else 0.76))

    probe_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    probe_draw = ImageDraw.Draw(probe_img)
    body_font = _load_font(settings, font_role, max(32, base_size), italic=italic)
    lines = _wrap_text(probe_draw, spec.text.strip(), body_font, max_text_w)
    if len(lines) > 4:
        body_font = _load_font(settings, font_role, max(28, int(base_size * 0.84)), italic=italic)
        lines = _wrap_text(probe_draw, spec.text.strip(), body_font, max_text_w)

    line_heights: list[int] = []
    line_widths: list[int] = []
    for line in lines:
        bbox = probe_draw.textbbox((0, 0), line, font=body_font)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(max(34, bbox[3] - bbox[1]))

    line_gap = max(14, int(base_size * 0.34))
    block_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)

    default_y_map = {"top": 0.145, "center": 0.455, "bottom": 0.71}
    y_ratio = float(spec.y_ratio) if spec.y_ratio is not None else default_y_map.get(spec.position, 0.455)
    y_ratio = max(0.08, min(0.79, y_ratio))

    eyebrow_text = spec.eyebrow.strip()
    use_depth_backdrop = bool(enable_eyebrow_behind and eyebrow_text and subject_bbox is not None and subject_bbox[1] >= 0.28)
    eyebrow_font = _load_font(settings, "dmsans", 22, italic=False)
    eyebrow_gap = 22 if (eyebrow_text and not use_depth_backdrop) else 0
    eyebrow_h = 26 if (eyebrow_text and not use_depth_backdrop) else 0

    total_h = eyebrow_h + eyebrow_gap + block_h
    start_y = max(int(height * 0.07), int(height * y_ratio) - total_h // 2)
    start_y = min(start_y, height - total_h - int(height * 0.14))

    if ink_mode == "dark_ink":
        fg_color = (18, 22, 30, 250)
        eyebrow_color = (42, 50, 60, 225)
        glow_color = (255, 255, 255, 115)
    else:
        fg_color = (255, 255, 255, 255)
        eyebrow_color = (246, 240, 228, 245)
        glow_color = (0, 0, 0, 180)

    margin_x = int(width * 0.08)
    anchor_x = int(width * x_ratio)

    def _clamped_lx(lw: int) -> int:
        return max(margin_x, min(width - margin_x - lw, anchor_x - lw // 2))

    layers: list[dict[str, Any]] = []
    body_start_sec = float(spec.start_sec)

    # Case B vs Case C: Magazine depth backdrop behind segmented subject OR crisp tracked sky eyebrow
    if eyebrow_text and use_depth_backdrop and subject_bbox is not None:
        backdrop_path = out_dir / f"overlay_{idx:02d}_eyebrow_behind.png"
        layers.append(
            _render_behind_subject_display_layer(
                eyebrow_text,
                settings,
                backdrop_path,
                ink_mode=ink_mode,
                width=width,
                height=height,
                y_center_ratio=max(0.26, min(0.50, subject_bbox[1] - 0.005)),
                target_font_size=165,
                alpha_val=165 if ink_mode == "dark_ink" else 175,
                start_sec=body_start_sec,
                end_sec=spec.end_sec,
                kinetic=spec.kinetic,
            )
        )
        if spec.end_sec - spec.start_sec >= 2.6:
            body_start_sec = round(spec.start_sec + 0.25, 2)
    elif eyebrow_text:
        eyebrow_spaced = "  ".join(list(eyebrow_text.upper())) if len(eyebrow_text) <= 22 else eyebrow_text.upper()
        eye_canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        eye_glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        eg_draw = ImageDraw.Draw(eye_glow)
        eb_bbox = eg_draw.textbbox((0, 0), eyebrow_spaced, font=eyebrow_font)
        ew = eb_bbox[2] - eb_bbox[0]
        ex = _clamped_lx(ew)
        if ink_mode == "light_ink":
            eg_draw.text((ex, start_y + 2), eyebrow_spaced, font=eyebrow_font, fill=(0, 0, 0, 180))
            eye_glow = eye_glow.filter(ImageFilter.GaussianBlur(radius=8))
            eye_canvas = Image.alpha_composite(eye_canvas, eye_glow)
            eye_tight = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            et_draw = ImageDraw.Draw(eye_tight)
            et_draw.text((ex, start_y + 1), eyebrow_spaced, font=eyebrow_font, fill=(0, 0, 0, 220))
            eye_tight = eye_tight.filter(ImageFilter.GaussianBlur(radius=2))
            eye_canvas = Image.alpha_composite(eye_canvas, eye_tight)
        else:
            eg_draw.text((ex, start_y + 1), eyebrow_spaced, font=eyebrow_font, fill=glow_color)
            eye_glow = eye_glow.filter(ImageFilter.GaussianBlur(radius=4))
            eye_canvas = Image.alpha_composite(eye_canvas, eye_glow)
        e_draw = ImageDraw.Draw(eye_canvas)
        if ink_mode == "light_ink" and contrast_boost:
            e_draw.text((ex, start_y), eyebrow_spaced, font=eyebrow_font, fill=eyebrow_color, stroke_width=1, stroke_fill=(0, 0, 0, 140))
        else:
            e_draw.text((ex, start_y), eyebrow_spaced, font=eyebrow_font, fill=eyebrow_color)

        eye_path = out_dir / f"overlay_{idx:02d}_eyebrow.png"
        eye_canvas.save(eye_path, format="PNG")
        layers.append(
            {
                "path": eye_path,
                "start_sec": round(body_start_sec, 2),
                "end_sec": round(float(spec.end_sec), 2),
                "kinetic": spec.kinetic,
                "slide_px": 14,
                "fade_sec": 0.45,
                "behind_subject": False,
            }
        )
        if spec.end_sec - spec.start_sec >= 2.6:
            body_start_sec = round(spec.start_sec + 0.25, 2)

    # Main zero-box quote headline
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    body_y0 = start_y + eyebrow_h + eyebrow_gap
    block_center_y = start_y + total_h // 2

    if ink_mode == "light_ink":
        resolved_scrim = int(scrim_alpha) if scrim_alpha is not None else 86
        canvas = _draw_feathered_scrim(canvas, block_center_y, max(240, total_h + 170), peak_alpha=resolved_scrim)

    shadow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    cur_y = body_y0
    for line, lw, lh in zip(lines, line_widths, line_heights):
        lx = _clamped_lx(lw)
        s_draw.text((lx, cur_y + (0 if ink_mode == "dark_ink" else 3)), line, font=body_font, fill=glow_color)
        cur_y += lh + line_gap

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6 if ink_mode == "dark_ink" else 14))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    if ink_mode == "light_ink":
        tight_shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ts_draw = ImageDraw.Draw(tight_shadow)
        cur_y = body_y0
        for line, lw, lh in zip(lines, line_widths, line_heights):
            lx = _clamped_lx(lw)
            ts_draw.text((lx, cur_y + 2), line, font=body_font, fill=(0, 0, 0, 225))
            cur_y += lh + line_gap
        tight_shadow = tight_shadow.filter(ImageFilter.GaussianBlur(radius=3))
        canvas = Image.alpha_composite(canvas, tight_shadow)

    t_draw = ImageDraw.Draw(canvas)
    cur_y = body_y0
    for line, lw, lh in zip(lines, line_widths, line_heights):
        lx = _clamped_lx(lw)
        if ink_mode == "light_ink" and contrast_boost:
            t_draw.text((lx, cur_y), line, font=body_font, fill=fg_color, stroke_width=1, stroke_fill=(0, 0, 0, 140))
        else:
            t_draw.text((lx, cur_y), line, font=body_font, fill=fg_color)
        cur_y += lh + line_gap

    body_path = out_dir / f"overlay_{idx:02d}.png"
    canvas.save(body_path, format="PNG")
    layers.append(
        {
            "path": body_path,
            "start_sec": body_start_sec,
            "end_sec": round(float(spec.end_sec), 2),
            "kinetic": spec.kinetic,
            "slide_px": 22,
            "fade_sec": 0.55,
            "behind_subject": False,
        }
    )
    return layers
