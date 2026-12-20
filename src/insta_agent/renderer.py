"""Pillow single-block typography overlays, cover generator, and FFmpeg Reel renderer."""

from __future__ import annotations

import io
import logging
import random
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from insta_agent.config import STYLE_PRESETS, Settings, resolve_ffmpeg_exe
from insta_agent.models import Language, LyricCue, ReelTemplate, StylePreset

logger = logging.getLogger(__name__)

REEL_WIDTH = 1080
REEL_HEIGHT = 1920
REEL_DURATION_SEC = 6.5
REEL_REVEAL_DURATION_SEC = 7.5
REEL_MONTAGE_DURATION_SEC = 8.0
REEL_LYRIC_SYNC_DURATION_SEC = 14.0
REEL_FPS = 30
SAFE_TEXT_MAX_WIDTH = 780  # Leaves horizontal room for IG right-side icons & margins
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

# Matches Unicode emoji sequences including ZWJ, variation selectors (U+FE0F), skin tones & keycaps
_EMOJI_RUN_RE = re.compile(
    r"(?:"
    r"[\U0001F1E6-\U0001F1FF]{2}"                                       # Regional flags
    r"|[0-9#*]\uFE0F?\u20E3"                                            # Keycaps
    r"|(?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u231A-\u23FA\u2B05-\u2B55\u203C\u2049\u2122\u2139\u2194-\u21AA\u2934-\u2935\u3030\u303D\u3297\u3299]"
    r"(?:\uFE0F)?(?:[\U0001F3FB-\U0001F3FF])?"
    r"(?:\u200D[\U0001F300-\U0001FAFF\u2600-\u27BF\u231A-\u23FA\u2B05-\u2B55\u200D\uFE0F\U0001F3FB-\U0001F3FF]+)*)"
    r")"
)
_EMOJI_CACHE_MEM: dict[str, Image.Image | None] = {}
_EMOJI_CACHE_DIR = Path("data") / "_emoji_cache"


def _has_emoji(text: str) -> bool:
    return bool(text and _EMOJI_RUN_RE.search(text))


def _split_text_and_emoji(text: str) -> list[tuple[bool, str]]:
    """Split `text` into ordered `(is_emoji, chunk)` runs."""
    if not text:
        return []
    out: list[tuple[bool, str]] = []
    pos = 0
    for m in _EMOJI_RUN_RE.finditer(text):
        if m.start() > pos:
            out.append((False, text[pos : m.start()]))
        out.append((True, m.group(0)))
        pos = m.end()
    if pos < len(text):
        out.append((False, text[pos:]))
    return out


def _emoji_to_twemoji_codes(seq: str) -> list[str]:
    """Return candidate Twemoji hex filenames for `seq` (without/with `fe0f` variation selector)."""
    cps = [f"{ord(ch):x}" for ch in seq]
    cands: list[str] = []
    # Twemoji strips lone `fe0f` unless part of a ZWJ (`200d`) sequence
    if "200d" not in cps:
        no_fe = "-".join(c for c in cps if c != "fe0f")
        if no_fe:
            cands.append(no_fe)
    full = "-".join(cps)
    if full and full not in cands:
        cands.append(full)
    return cands


def _load_twemoji_rgba(seq: str) -> Image.Image | None:
    """Load crisp 72x72 color Twemoji RGBA PNG (memory + disk cache, CDN fallback)."""
    if seq in _EMOJI_CACHE_MEM:
        return _EMOJI_CACHE_MEM[seq]

    cands = _emoji_to_twemoji_codes(seq)
    if not cands:
        _EMOJI_CACHE_MEM[seq] = None
        return None

    # 1. Local disk cache check
    _EMOJI_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for code in cands:
        cached = _EMOJI_CACHE_DIR / f"{code}.png"
        if cached.exists() and cached.stat().st_size > 120:
            try:
                im = Image.open(cached).convert("RGBA")
                _EMOJI_CACHE_MEM[seq] = im
                return im
            except Exception:
                pass

    # 2. Fetch crisp 72x72 full-color PNG from Twemoji CDN (identical on Windows & Linux CI!)
    try:
        import httpx

        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            for code in cands:
                url = f"https://cdn.jsdelivr.net/gh/jdecked/twemoji@latest/assets/72x72/{code}.png"
                resp = client.get(url)
                if resp.status_code == 200 and len(resp.content) > 120:
                    im = Image.open(io.BytesIO(resp.content)).convert("RGBA")
                    try:
                        (_EMOJI_CACHE_DIR / f"{code}.png").write_bytes(resp.content)
                    except OSError:
                        pass
                    _EMOJI_CACHE_MEM[seq] = im
                    return im
    except Exception as exc:
        logger.debug("Twemoji fetch skipped for %r: %s", seq, exc)

    _EMOJI_CACHE_MEM[seq] = None
    return None


def _emoji_px_for_font(font: ImageFont.FreeTypeFont | ImageFont.ImageFont) -> int:
    sz = int(getattr(font, "size", 42) or 42)
    return max(20, int(round(sz * 1.06)))


def _measure_text_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> int:
    """Measure line width accurately across mixed text + color emoji sequences."""
    if not _has_emoji(text):
        bb = draw.textbbox((0, 0), text, font=font)
        return int(bb[2] - bb[0])
    e_px = _emoji_px_for_font(font)
    pad = max(2, e_px // 14)
    total = 0
    for is_em, chunk in _split_text_and_emoji(text):
        if is_em:
            total += e_px + pad
        else:
            bb = draw.textbbox((0, 0), chunk, font=font)
            # textlength respects trailing/leading spaces accurately!
            total += int(round(draw.textlength(chunk, font=font))) if hasattr(draw, "textlength") else int(bb[2] - bb[0])
    return total


def _draw_mixed_line(
    draw: ImageDraw.ImageDraw,
    emoji_layer: Image.Image | None,
    x_start: int,
    y_top: int,
    line: str,
    *,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    stroke_width: int = 0,
    stroke_fill: tuple[int, int, int, int] = (0, 0, 0, 200),
    shadow_emoji_only: bool = False,
) -> None:
    """Render one line mixing regular font text runs with crisp full-color Twemoji PNGs."""
    if not _has_emoji(line):
        draw.text((x_start, y_top), line, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill if stroke_width > 0 else None)
        return

    e_px = _emoji_px_for_font(font)
    pad = max(2, e_px // 14)
    sample_bb = draw.textbbox((0, 0), "Ag", font=font)
    text_mid_y = y_top + (sample_bb[1] + sample_bb[3]) * 0.5
    e_y = int(round(text_mid_y - e_px * 0.50))

    cx = float(x_start)
    for is_em, chunk in _split_text_and_emoji(line):
        if is_em:
            em_img = _load_twemoji_rgba(chunk)
            if em_img is not None:
                scaled = em_img.resize((e_px, e_px), Image.Resampling.LANCZOS)
                if shadow_emoji_only:
                    # Soft dark silhouette shadow matching text shadow pass
                    alpha = scaled.getchannel("A")
                    sh = Image.new("RGBA", (e_px, e_px), (0, 0, 0, min(210, fill[3])))
                    sh.putalpha(alpha.point(lambda a: int(a * (fill[3] / 255.0))))
                    if emoji_layer is not None:
                        emoji_layer.alpha_composite(sh, (int(round(cx)), e_y))
                elif emoji_layer is not None:
                    emoji_layer.alpha_composite(scaled, (int(round(cx)), e_y))
            cx += e_px + pad
        else:
            draw.text(
                (int(round(cx)), y_top),
                chunk,
                font=font,
                fill=fill,
                stroke_width=stroke_width,
                stroke_fill=stroke_fill if stroke_width > 0 else None,
            )
            adv = float(draw.textlength(chunk, font=font)) if hasattr(draw, "textlength") else float(draw.textbbox((0, 0), chunk, font=font)[2])
            cx += adv


def get_reel_duration_sec(
    hook: str,
    payoff: str = "",
    template: ReelTemplate = "minimal_single",
) -> float:
    """Return 14.0s for lyric_sync, 8.0s for montage/drop/letterbox/rapid_list, 7.5s for 2-part reveals, and 6.5s for single-block."""
    if template == "lyric_sync":
        return REEL_LYRIC_SYNC_DURATION_SEC
    if template in {"scenic_montage", "black_drop", "cinema_letterbox", "rapid_list"}:
        return REEL_MONTAGE_DURATION_SEC
    if _is_reveal_payoff(payoff) and not DEVANAGARI_RE.search(f"{hook} {payoff}"):
        return REEL_REVEAL_DURATION_SEC
    return REEL_DURATION_SEC


@dataclass(frozen=True)
class RenderArtifacts:
    video_path: Path
    cover_path: Path
    duration_sec: float


def _find_font_path(settings: Settings, role: str, *, italic: bool = False) -> Path | None:
    fonts_dir = settings.assets_dir / "fonts"
    norm_role = role.strip().lower()
    explicit_map: dict[str, tuple[str, str]] = {
        "playfair": ("PlayfairDisplay-SemiBold.ttf", "PlayfairDisplay-SemiBoldItalic.ttf"),
        "serif": ("PlayfairDisplay-SemiBold.ttf", "PlayfairDisplay-SemiBoldItalic.ttf"),
        "lora": ("Lora-SemiBold.ttf", "Lora-SemiBoldItalic.ttf"),
        "poppins": ("Poppins-SemiBold.ttf", "Poppins-SemiBoldItalic.ttf"),
        "sans": ("Poppins-SemiBold.ttf", "Poppins-SemiBoldItalic.ttf"),
        "dmsans": ("DMSans-Medium.ttf", "DMSans-Medium.ttf"),
        "garamond": ("EBGaramond-Medium.ttf", "EBGaramond-Italic.ttf"),
        "oswald": ("Oswald-Medium.ttf", "Oswald-Medium.ttf"),
        "courier": ("CourierPrime-Regular.ttf", "CourierPrime-Italic.ttf"),
        "caveat": ("Caveat-SemiBold.ttf", "Caveat-SemiBold.ttf"),
        "montserrat": ("Montserrat-Medium.ttf", "Montserrat-Medium.ttf"),
    }
    if fonts_dir.exists():
        if norm_role in explicit_map:
            regular_name, italic_name = explicit_map[norm_role]
            preferred = fonts_dir / (italic_name if italic else regular_name)
            if preferred.exists():
                return preferred
        custom_fonts = sorted(
            p for p in fonts_dir.iterdir() if p.is_file() and p.suffix.lower() in {".ttf", ".otf"}
        )
        if custom_fonts:
            for p in custom_fonts:
                if norm_role in p.stem.lower():
                    return p
            return custom_fonts[0]

    win_fonts = Path("C:/Windows/Fonts")
    is_serif = norm_role in {"serif", "playfair", "lora"}
    candidates: list[str]
    if is_serif:
        candidates = (
            ["georgiai.ttf", "georgiab.ttf", "georgia.ttf"]
            if italic
            else ["georgiab.ttf", "georgia.ttf", "timesbd.ttf"]
        )
    else:
        candidates = (
            ["segoeuii.ttf", "segoeuib.ttf", "segoeui.ttf"]
            if italic
            else ["segoeuib.ttf", "arialbd.ttf", "segoeui.ttf"]
        )
    for name in candidates:
        p = win_fonts / name
        if p.exists():
            return p

    linux_candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        ]
        if is_serif
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    )
    for path_str in linux_candidates:
        p = Path(path_str)
        if p.exists():
            return p
    return None


def _load_font(
    settings: Settings, role: str, size: int, *, italic: bool = False
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_path = _find_font_path(settings, role, italic=italic)
    if font_path:
        try:
            font = ImageFont.truetype(str(font_path), size=size)
            # Ensure Google variable fonts render at crisp Medium/SemiBold rather than Thin/Regular default
            try:
                axes = font.get_variation_axes()
                if axes:
                    target_w = 580 if "caveat" in role.lower() else 500
                    vals: list[float] = []
                    for ax in axes:
                        tag = ax.get("tag")
                        mn = float(ax.get("minimum", 400))
                        mx = float(ax.get("maximum", 700))
                        if tag == b"wght" or str(ax.get("name", "")).lower() == "weight":
                            vals.append(max(mn, min(mx, float(target_w))))
                        else:
                            vals.append(float(ax.get("default", mn)))
                    font.set_variation_by_axes(vals)
            except Exception:
                pass
            return font
        except Exception as exc:
            logger.warning("Could not load font %s: %s", font_path, exc)
    return ImageFont.load_default()


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """Word-wrap text with balanced line widths while preserving explicit newlines."""
    lines: list[str] = []
    for raw_line in text.strip().splitlines():
        words = raw_line.strip().split()
        if not words:
            continue

        # Fast path when everything fits on one line
        full_text = " ".join(words)
        full_w = _measure_text_width(draw, full_text, font)
        if full_w <= max_width or len(words) == 1:
            lines.append(full_text)
            continue

        # Compute minimum greedy line count so we preserve minimal lines with balanced widths
        greedy_cnt = 1
        cur = words[0]
        for w in words[1:]:
            cand = f"{cur} {w}"
            if _measure_text_width(draw, cand, font) <= max_width:
                cur = cand
            else:
                greedy_cnt += 1
                cur = w

        target_w = full_w / max(greedy_cnt, 1)
        n = len(words)
        best: dict[int, tuple[int, float, int]] = {n: (0, 0.0, n)}
        for i in range(n - 1, -1, -1):
            best_state: tuple[int, float, int] | None = None
            for j in range(i + 1, n + 1):
                seg = " ".join(words[i:j])
                seg_w = _measure_text_width(draw, seg, font)
                if seg_w > max_width and j > i + 1:
                    break
                nxt_lines, nxt_cost, _ = best[j]
                line_cost = (target_w - min(seg_w, max_width)) ** 2
                if j == n and (j - i) == 1 and seg_w < target_w * 0.55:
                    line_cost += 60000.0  # Strongly discourage lone orphan final words
                cand_state = (1 + nxt_lines, line_cost + nxt_cost, j)
                if best_state is None or cand_state < best_state:
                    best_state = cand_state
            assert best_state is not None
            best[i] = best_state

        idx = 0
        while idx < n:
            nxt = best[idx][2]
            lines.append(" ".join(words[idx:nxt]))
            idx = nxt
    return lines


def _fit_image_cover(
    img: Image.Image,
    target_w: int = REEL_WIDTH,
    target_h: int = REEL_HEIGHT,
    resample: Image.Resampling = Image.Resampling.LANCZOS,
) -> Image.Image:
    """Center-crop to target aspect ratio before resizing so images never stretch or squash vertically."""
    w, h = img.size
    if w <= 0 or h <= 0:
        return img.resize((target_w, target_h), resample)
    target_ratio = target_w / max(target_h, 1)
    current_ratio = w / h
    if abs(current_ratio - target_ratio) > 0.001:
        if current_ratio > target_ratio:
            new_w = max(1, int(round(h * target_ratio)))
            left = max((w - new_w) // 2, 0)
            img = img.crop((left, 0, left + new_w, h))
        else:
            new_h = max(1, int(round(w / target_ratio)))
            top = max((h - new_h) // 2, 0)
            img = img.crop((0, top, w, top + new_h))
    if img.size != (target_w, target_h):
        img = img.resize((target_w, target_h), resample)
    return img


def _sample_bg_stats(
    bg_images: Sequence[Path],
    *,
    center_x: int = 525,
    center_y: int = 860,
) -> tuple[float, float, tuple[float, float, float]]:
    """Sample mean luminance, busyness std-dev, and RGB behind the quote text box."""
    if not bg_images:
        return 70.0, 22.0, (65.0, 68.0, 75.0)
    lumas: list[float] = []
    stds: list[float] = []
    rs: list[float] = []
    gs: list[float] = []
    bs: list[float] = []
    x0 = max(0, center_x - 360)
    x1 = min(REEL_WIDTH, center_x + 360)
    y0 = max(0, center_y - 160)
    y1 = min(REEL_HEIGHT, center_y + 160)
    for p in bg_images:
        try:
            if not p.exists():
                continue
            with Image.open(p) as raw:
                im = _fit_image_cover(raw.convert("RGB"), REEL_WIDTH, REEL_HEIGHT, Image.Resampling.BILINEAR)
                crop = im.crop((x0, y0, x1, y1))
                st = ImageStat.Stat(crop)
                mr, mg, mb = st.mean[:3]
                luma = 0.299 * mr + 0.587 * mg + 0.114 * mb
                luma_std = sum(st.stddev[:3]) / 3.0
                lumas.append(luma)
                stds.append(luma_std)
                rs.append(mr)
                gs.append(mg)
                bs.append(mb)
        except Exception:
            continue
    if not lumas:
        return 70.0, 22.0, (65.0, 68.0, 75.0)
    n = len(lumas)
    return (
        sum(lumas) / n,
        sum(stds) / n,
        (sum(rs) / n, sum(gs) / n, sum(bs) / n),
    )


def _choose_adaptive_text_style(
    base_hook_color: tuple[int, int, int, int],
    base_payoff_color: tuple[int, int, int, int],
    bg_stats: tuple[float, float, tuple[float, float, float]] | None,
) -> tuple[
    tuple[int, int, int, int],
    tuple[int, int, int, int],
    int,
    tuple[int, int, int, int],
    int,
]:
    """Choose text fill, contrast outline, and soft local scrim from background brightness & clutter."""
    if bg_stats is None:
        return base_hook_color, base_payoff_color, 1, (6, 8, 14, 195), 55

    mean_luma, std_luma, (mr, mg, mb) = bg_stats
    is_base_gold = base_hook_color[0] > 230 and base_hook_color[1] > 185 and base_hook_color[2] < 160

    # 1. Very bright & calm background (fog, snow, bright daylight clouds): switch to dark ink
    if mean_luma >= 182 and std_luma < 45:
        return (18, 22, 30, 255), (38, 44, 54, 255), 1, (255, 255, 255, 165), 0

    # 2. High-clutter / busy highlights (city lights, illuminated trees, glittering water): boost contrast
    if std_luma >= 40:
        if is_base_gold:
            hook_c = base_hook_color
        elif mb > mr + 10:
            hook_c = (255, 230, 132, 255)
        else:
            hook_c = (255, 255, 255, 255)
        payoff_c = (242, 236, 220, 255)
        return hook_c, payoff_c, 2, (8, 10, 14, 230), 130

    # 3. Cool twilight / blue dusk scene: warm ivory / soft gold pops nicely
    if mean_luma < 182 and mb > mr + 15:
        hook_c = base_hook_color if is_base_gold else (255, 240, 188, 255)
        payoff_c = (242, 236, 220, 255)
        return hook_c, payoff_c, 1, (6, 8, 14, 205), 75

    # 4. Warm sunset / dark moody background: crisp white or golden preset with light outline & gentle halo
    hook_c = base_hook_color if is_base_gold else (255, 255, 255, 255)
    return hook_c, base_payoff_color, 1, (6, 8, 14, 205), 75


def _draw_centered_block(
    canvas: Image.Image,
    text: str,
    *,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    center_y: int,
    max_width: int = SAFE_TEXT_MAX_WIDTH,
    line_spacing: int = 18,
    center_x: int = 515,
    stroke_width: int = 1,
    stroke_fill: tuple[int, int, int, int] = (6, 8, 14, 200),
    local_scrim_alpha: int = 0,
) -> int:
    """Draw word-wrapped text with optional tight local scrim, 2-pass shadow, and outline; returns bottom Y."""
    shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    lines = _wrap_text(sdraw, text, font, max_width)
    if not lines:
        return center_y

    line_heights: list[int] = []
    line_widths: list[int] = []
    for line in lines:
        bbox = sdraw.textbbox((0, 0), "Ag" if _has_emoji(line) else line, font=font)
        line_widths.append(_measure_text_width(sdraw, line, font))
        min_h = _emoji_px_for_font(font) if _has_emoji(line) else 40
        line_heights.append(max(bbox[3] - bbox[1], min_h, 40))

    total_h = sum(line_heights) + line_spacing * max(len(lines) - 1, 0)
    y = center_y - total_h // 2

    if local_scrim_alpha > 0:
        max_lw = max(line_widths, default=200)
        scrim = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        scrim_draw = ImageDraw.Draw(scrim)
        sx0 = max(0, center_x - max_lw // 2 - 65)
        sx1 = min(canvas.width, center_x + max_lw // 2 + 65)
        sy0 = max(0, y - 45)
        sy1 = min(canvas.height, y + total_h + 45)
        scrim_draw.ellipse((sx0, sy0, sx1, sy1), fill=(4, 6, 12, int(local_scrim_alpha)))
        scrim = scrim.filter(ImageFilter.GaussianBlur(radius=42))
        canvas.alpha_composite(scrim)

    # 2-pass feathered local shadow so text reads crisply over bright skies without darkening the frame
    halo_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(halo_layer)
    cur_y = y
    for line, lw, lh in zip(lines, line_widths, line_heights):
        x = center_x - lw // 2
        _draw_mixed_line(hdraw, halo_layer, x, cur_y + 2, line, font=font, fill=(0, 0, 0, 185), shadow_emoji_only=True)
        _draw_mixed_line(sdraw, shadow_layer, x, cur_y + 3, line, font=font, fill=(0, 0, 0, 230), shadow_emoji_only=True)
        cur_y += lh + line_spacing

    halo_layer = halo_layer.filter(ImageFilter.GaussianBlur(radius=10))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=3))
    canvas.alpha_composite(halo_layer)
    canvas.alpha_composite(shadow_layer)

    fdraw = ImageDraw.Draw(canvas)
    cur_y = y
    for line, lw, lh in zip(lines, line_widths, line_heights):
        x = center_x - lw // 2
        _draw_mixed_line(
            fdraw,
            canvas,
            x,
            cur_y,
            line,
            font=font,
            fill=fill,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill,
            shadow_emoji_only=False,
        )
        cur_y += lh + line_spacing

    return y + total_h


def _prepare_styled_background(
    background_path: Path,
    output_path: Path,
    style_preset: StylePreset,
    *,
    upscale_2x: bool = True,
) -> Path:
    """Apply preset tint + subtle film grain and optionally upscale 2x for jitter-free zoompan."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    img = _fit_image_cover(
        Image.open(background_path).convert("RGBA"),
        REEL_WIDTH,
        REEL_HEIGHT,
        Image.Resampling.LANCZOS,
    )

    tint_rgba = preset["overlay_tint"]
    tint_layer = Image.new("RGBA", img.size, tint_rgba)  # type: ignore[arg-type]
    img = Image.alpha_composite(img, tint_layer).convert("RGB")

    grain_strength = int(preset["grain_strength"])  # type: ignore[arg-type]
    if grain_strength > 0:
        rng = random.Random(42)
        noise = Image.new("RGB", (REEL_WIDTH // 2, REEL_HEIGHT // 2))
        noise.putdata(
            [
                (
                    128 + rng.randint(-grain_strength, grain_strength),
                    128 + rng.randint(-grain_strength, grain_strength),
                    128 + rng.randint(-grain_strength, grain_strength),
                )
                for _ in range((REEL_WIDTH // 2) * (REEL_HEIGHT // 2))
            ]
        )
        noise = noise.resize((REEL_WIDTH, REEL_HEIGHT), Image.Resampling.BILINEAR)
        img = Image.blend(img, noise, alpha=0.07)

    if upscale_2x:
        img = img.resize((REEL_WIDTH * 2, REEL_HEIGHT * 2), Image.Resampling.LANCZOS)

    img.save(output_path, format="PNG")
    return output_path


def _rgba_to_hex(rgba: tuple[int, int, int, int]) -> str:
    r, g, b, _ = rgba
    return f"#{r:02X}{g:02X}{b:02X}"


def _render_wpf_text_overlay(
    text: str,
    out_png: Path,
    *,
    font_size: int,
    color_rgba: tuple[int, int, int, int],
    center_y: int,
    center_x: int = 515,
    italic: bool = False,
    work_dir: Path,
) -> Path:
    """Fallback renderer for complex Unicode scripts via Windows WPF."""
    work_dir.mkdir(parents=True, exist_ok=True)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    txt_file = work_dir / f"{out_png.stem}.txt"
    ps_file = work_dir / f"{out_png.stem}.ps1"
    txt_file.write_text(text.strip(), encoding="utf-8")

    color_hex = _rgba_to_hex(color_rgba)
    font_style = "Italic" if italic else "Normal"
    left = int(center_x - 390)

    ps_code = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase
$text = [System.IO.File]::ReadAllText('{txt_file.resolve()}', [System.Text.Encoding]::UTF8)

$canvas = New-Object System.Windows.Controls.Canvas
$canvas.Width = {REEL_WIDTH}
$canvas.Height = {REEL_HEIGHT}
$canvas.Background = [System.Windows.Media.Brushes]::Transparent

$tb = New-Object System.Windows.Controls.TextBlock
$tb.Text = $text
$tb.Width = {SAFE_TEXT_MAX_WIDTH}
$tb.TextWrapping = [System.Windows.TextWrapping]::Wrap
$tb.TextAlignment = [System.Windows.TextAlignment]::Center
$tb.FontFamily = New-Object System.Windows.Media.FontFamily('Nirmala UI')
$tb.FontSize = {font_size}
$tb.FontWeight = [System.Windows.FontWeights]::Bold
$tb.FontStyle = [System.Windows.FontStyles]::{font_style}
$tb.LineHeight = {int(font_size * 1.38)}
$tb.Foreground = (New-Object System.Windows.Media.BrushConverter).ConvertFromString('{color_hex}')

$shadow = New-Object System.Windows.Media.Effects.DropShadowEffect
$shadow.Color = [System.Windows.Media.Colors]::Black
$shadow.BlurRadius = 14
$shadow.ShadowDepth = 4
$shadow.Opacity = 0.88
$tb.Effect = $shadow

$tb.Measure([System.Windows.Size]::new({SAFE_TEXT_MAX_WIDTH}, {REEL_HEIGHT}))
$h = $tb.DesiredSize.Height
$top = [Math]::Round({center_y} - ($h / 2.0))

[System.Windows.Controls.Canvas]::SetLeft($tb, {left})
[System.Windows.Controls.Canvas]::SetTop($tb, $top)
$null = $canvas.Children.Add($tb)

$canvas.Measure([System.Windows.Size]::new({REEL_WIDTH}, {REEL_HEIGHT}))
$canvas.Arrange([System.Windows.Rect]::new(0, 0, {REEL_WIDTH}, {REEL_HEIGHT}))
$canvas.UpdateLayout()

$rtb = New-Object System.Windows.Media.Imaging.RenderTargetBitmap({REEL_WIDTH}, {REEL_HEIGHT}, 96, 96, [System.Windows.Media.PixelFormats]::Pbgra32)
$rtb.Render($canvas)

$enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
$enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($rtb))
$fs = [System.IO.File]::Open('{out_png.resolve()}', [System.IO.FileMode]::Create)
try {{
    $enc.Save($fs)
}} finally {{
    $fs.Close()
}}
"""
    ps_file.write_text(ps_code, encoding="utf-8")
    proc = subprocess.run(
        ["powershell", "-STA", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"WPF text overlay render failed:\n{proc.stderr}\n{proc.stdout}")
    return out_png


def _resolve_preset_font_size(preset: dict[str, object], text_len: int) -> int:
    base = int(preset.get("font_size", 42))  # type: ignore[arg-type]
    if text_len <= 60:
        return base
    if text_len <= 125:
        return max(base - 3, 30)
    return max(base - 6, 28)


def _render_single_quote_overlay(
    settings: Settings,
    quote_text: str,
    author_text: str,
    out_png: Path,
    *,
    style_preset: StylePreset = "dark_minimal",
    center_x: int = 525,
    center_y_override: int | None = None,
    work_dir: Path | None = None,
    bg_stats: tuple[float, float, tuple[float, float, float]] | None = None,
) -> Path:
    """Render clean minimal/editorial quote overlay adapted to background brightness & clutter."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    clean_quote = quote_text.strip()
    clean_author = author_text.strip()
    y_ratio = float(preset.get("text_y_ratio", 0.46))  # type: ignore[arg-type]
    default_center_y = center_y_override if center_y_override is not None else int(REEL_HEIGHT * y_ratio)

    hook_fill, payoff_fill, stroke_w, stroke_c, scrim_a = _choose_adaptive_text_style(
        preset["hook_color"],  # type: ignore[arg-type]
        preset["payoff_color"],  # type: ignore[arg-type]
        bg_stats,
    )

    if DEVANAGARI_RE.search(f"{clean_quote} {clean_author}"):
        combined = f"{clean_quote}\n\n{clean_author}" if clean_author else clean_quote
        font_sz = 44 if len(combined) <= 100 else 38
        return _render_wpf_text_overlay(
            combined,
            out_png,
            font_size=font_sz,
            color_rgba=hook_fill,
            center_y=default_center_y,
            center_x=center_x,
            work_dir=work_dir or out_png.parent,
        )

    canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    font_role = str(preset["font_role"])
    italic = bool(preset.get("italic", False))
    quote_size = _resolve_preset_font_size(preset, len(clean_quote))
    line_sp = max(14, int(quote_size * 0.40))

    quote_font = _load_font(settings, font_role, size=quote_size, italic=italic)
    quote_center_y = default_center_y - 26 if clean_author else default_center_y
    quote_bottom = _draw_centered_block(
        canvas,
        clean_quote,
        font=quote_font,
        fill=hook_fill,
        center_y=quote_center_y,
        line_spacing=line_sp,
        center_x=center_x,
        stroke_width=stroke_w,
        stroke_fill=stroke_c,
        local_scrim_alpha=scrim_a,
    )

    if clean_author:
        if preset.get("accent_line"):
            draw = ImageDraw.Draw(canvas)
            line_y = quote_bottom + 24
            draw.line([(center_x - 45, line_y), (center_x + 45, line_y)], fill=(255, 255, 255, 130), width=2)
            author_y = line_y + 44
        else:
            author_y = quote_bottom + 42
        author_font = _load_font(settings, font_role, size=max(quote_size - 8, 28), italic=True)
        _draw_centered_block(
            canvas,
            clean_author,
            font=author_font,
            fill=payoff_fill,
            center_y=author_y,
            line_spacing=12,
            center_x=center_x,
            stroke_width=stroke_w,
            stroke_fill=stroke_c,
            local_scrim_alpha=0,
        )
    elif preset.get("accent_line"):
        draw = ImageDraw.Draw(canvas)
        line_y = quote_bottom + 26
        draw.line([(center_x - 28, line_y), (center_x + 28, line_y)], fill=(255, 255, 255, 115), width=2)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def _is_reveal_payoff(payoff: str) -> bool:
    """True when payoff is a second-beat narrative reveal (not empty or an author credit)."""
    clean = payoff.strip()
    return bool(clean) and not clean.startswith(("—", "-", "~"))


def _measure_block_height(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    line_spacing: int,
) -> int:
    lines = _wrap_text(draw, text, font, max_width)
    if not lines:
        return 0
    heights = [max(draw.textbbox((0, 0), ln, font=font)[3] - draw.textbbox((0, 0), ln, font=font)[1], 40) for ln in lines]
    return sum(heights) + line_spacing * max(len(lines) - 1, 0)


def _render_reveal_overlays(
    settings: Settings,
    hook_text: str,
    payoff_text: str,
    hook_png: Path,
    payoff_png: Path,
    *,
    style_preset: StylePreset = "dark_minimal",
    center_x: int = 525,
    center_y_override: int | None = None,
    bg_stats: tuple[float, float, tuple[float, float, float]] | None = None,
) -> tuple[Path, Path]:
    """Render separate hook PNG and reveal payoff PNG adapted to background brightness & clutter."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    clean_hook = hook_text.strip()
    clean_payoff = payoff_text.strip()

    hook_fill, payoff_fill, stroke_w, stroke_c, scrim_a = _choose_adaptive_text_style(
        preset["hook_color"],  # type: ignore[arg-type]
        preset["payoff_color"],  # type: ignore[arg-type]
        bg_stats,
    )

    hook_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    font_role = str(preset["font_role"])
    italic = bool(preset.get("italic", False))
    hook_size = _resolve_preset_font_size(preset, len(clean_hook))
    payoff_size = max(_resolve_preset_font_size(preset, len(clean_payoff)) - 2, 28)
    line_sp = max(14, int(hook_size * 0.38))

    hook_font = _load_font(settings, font_role, size=hook_size, italic=italic)
    payoff_font = _load_font(settings, font_role, size=payoff_size, italic=italic)

    y_ratio = float(preset.get("text_y_ratio", 0.46))  # type: ignore[arg-type]
    anchor_y = center_y_override if center_y_override is not None else int(REEL_HEIGHT * y_ratio)

    probe_draw = ImageDraw.Draw(hook_canvas)
    hook_h = _measure_block_height(probe_draw, clean_hook, hook_font, SAFE_TEXT_MAX_WIDTH, line_sp)
    payoff_h = _measure_block_height(probe_draw, clean_payoff, payoff_font, SAFE_TEXT_MAX_WIDTH, line_sp)
    gap = 56
    total_h = hook_h + gap + payoff_h
    top_y = max(300, anchor_y - total_h // 2)
    hook_center_y = top_y + hook_h // 2
    payoff_center_y = top_y + hook_h + gap + payoff_h // 2

    hook_bottom = _draw_centered_block(
        hook_canvas,
        clean_hook,
        font=hook_font,
        fill=hook_fill,
        center_y=hook_center_y,
        line_spacing=line_sp,
        center_x=center_x,
        stroke_width=stroke_w,
        stroke_fill=stroke_c,
        local_scrim_alpha=scrim_a,
    )
    hook_png.parent.mkdir(parents=True, exist_ok=True)
    hook_canvas.save(hook_png, format="PNG")

    payoff_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    if preset.get("accent_line"):
        pdraw = ImageDraw.Draw(payoff_canvas)
        line_y = hook_bottom + 26
        pdraw.line([(center_x - 32, line_y), (center_x + 32, line_y)], fill=(255, 255, 255, 130), width=2)
    _draw_centered_block(
        payoff_canvas,
        clean_payoff,
        font=payoff_font,
        fill=payoff_fill,
        center_y=payoff_center_y,
        line_spacing=line_sp,
        center_x=center_x,
        stroke_width=stroke_w,
        stroke_fill=stroke_c,
        local_scrim_alpha=scrim_a,
    )
    payoff_png.parent.mkdir(parents=True, exist_ok=True)
    payoff_canvas.save(payoff_png, format="PNG")
    return hook_png, payoff_png


def _parse_rapid_list_items(payoff: str) -> list[str]:
    """Parse pipe-separated rapid-fire drop items (with newline fallback) for rapid_list template."""
    raw = payoff.strip()
    if not raw:
        return []
    if "|" in raw:
        return [part.strip() for part in raw.split("|") if part.strip()]
    return [part.strip() for part in raw.splitlines() if part.strip()]


def _render_rapid_list_overlays(
    settings: Settings,
    hook_text: str,
    items: Sequence[str],
    work_dir: Path,
    *,
    style_preset: StylePreset = "golden_editorial",
    center_x: int = 525,
    bg_stats: tuple[float, float, tuple[float, float, float]] | None = None,
) -> tuple[Path, list[Path]]:
    """Render Part 1 black-screen question PNG and Part 2..N punchy item drop PNGs."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["golden_editorial"])
    font_role = str(preset["font_role"])
    italic = bool(preset.get("italic", False))

    hook_png = work_dir / "rapid_hook_overlay.png"
    hook_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    hook_font = _load_font(settings, "garamond", size=46, italic=False)
    _draw_centered_block(
        hook_canvas,
        hook_text.strip(),
        font=hook_font,
        fill=(248, 248, 250, 255),
        center_y=940,
        line_spacing=18,
        center_x=REEL_WIDTH // 2,
        stroke_width=0,
        local_scrim_alpha=0,
    )
    hook_png.parent.mkdir(parents=True, exist_ok=True)
    hook_canvas.save(hook_png, format="PNG")

    item_fill, _pf, stroke_w, stroke_c, scrim_a = _choose_adaptive_text_style(
        preset["hook_color"],  # type: ignore[arg-type]
        preset["payoff_color"],  # type: ignore[arg-type]
        bg_stats,
    )
    y_ratio = float(preset.get("text_y_ratio", 0.44))  # type: ignore[arg-type]
    item_center_y = int(REEL_HEIGHT * min(y_ratio, 0.45))

    item_pngs: list[Path] = []
    for idx, item in enumerate(items):
        clean_item = item.strip()
        item_sz = _resolve_preset_font_size(preset, len(clean_item))
        if len(clean_item) <= 18:
            item_sz = max(item_sz, 58)
        item_font = _load_font(settings, font_role, size=item_sz, italic=italic)
        item_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
        _draw_centered_block(
            item_canvas,
            clean_item,
            font=item_font,
            fill=item_fill,
            center_y=item_center_y,
            line_spacing=max(14, int(item_sz * 0.34)),
            center_x=center_x,
            stroke_width=stroke_w,
            stroke_fill=stroke_c,
            local_scrim_alpha=scrim_a,
        )
        item_png = work_dir / f"rapid_item_{idx}.png"
        item_canvas.save(item_png, format="PNG")
        item_pngs.append(item_png)

    return hook_png, item_pngs


def _distribute_words_across_span(
    text: str,
    start_sec: float,
    end_sec: float,
    dur: float,
) -> list[tuple[float, float, str]]:
    """Split line text proportionally by character length when explicit word timings aren't supplied."""
    tokens = [tok for tok in text.split() if tok]
    if not tokens:
        return []
    weights = [max(2, len(tok)) for tok in tokens]
    total_w = sum(weights)
    span = max(0.30, end_sec - start_sec)
    words_out: list[tuple[float, float, str]] = []
    cur = start_sec
    for idx, (tok, wt) in enumerate(zip(tokens, weights)):
        w_dur = (span * (wt / total_w)) if idx < len(tokens) - 1 else max(0.12, end_sec - cur)
        ws = round(max(0.0, min(cur, dur - 0.14)), 2)
        we = round(max(ws + 0.12, min(cur + w_dur, dur - 0.04)), 2)
        words_out.append((ws, we, tok))
        cur = we
    return words_out


def _normalize_lyric_cues(
    lyric_cues: Sequence[
        LyricCue
        | tuple[float, float, str]
        | tuple[float, float, str, Sequence[tuple[float, float, str]]]
    ]
    | None,
    hook: str,
    payoff: str,
    duration_sec: float,
) -> list[tuple[float, float, str, list[tuple[float, float, str]]]]:
    """Normalize lyric lines & word-level timestamps into monotonic (start, end, text, words) tuples."""
    cleaned: list[tuple[float, float, str, list[tuple[float, float, str]]]] = []
    floor_t = 0.0
    if lyric_cues:
        def _cue_key(item: object) -> float:
            if isinstance(item, LyricCue):
                return float(item.start_sec)
            return float(item[0])  # type: ignore[index]

        for raw in sorted(lyric_cues, key=_cue_key):
            raw_words_seq: Sequence[tuple[float, float, str]] = ()
            if isinstance(raw, LyricCue):
                raw_s, raw_e, raw_t = float(raw.start_sec), float(raw.end_sec), raw.text
                raw_words_seq = [(float(w.start_sec), float(w.end_sec), w.word) for w in raw.words]
            elif len(raw) >= 4:  # type: ignore[arg-type]
                raw_s, raw_e, raw_t, raw_words_seq = float(raw[0]), float(raw[1]), str(raw[2]), raw[3]  # type: ignore[misc]
            else:
                raw_s, raw_e, raw_t = float(raw[0]), float(raw[1]), str(raw[2])  # type: ignore[misc]

            txt = DEVANAGARI_RE.sub("", str(raw_t or "")).strip()
            txt = re.sub(r"\s+", " ", txt)
            if not txt or floor_t >= duration_sec - 0.45:
                continue

            word_list: list[tuple[float, float, str]] = []
            if raw_words_seq:
                w_floor = floor_t
                for ws, we, wt in raw_words_seq:
                    w_clean = DEVANAGARI_RE.sub("", str(wt or "")).strip()
                    if not w_clean:
                        continue
                    s_clamped = round(max(w_floor, min(float(ws), duration_sec - 0.14)), 2)
                    e_clamped = round(max(s_clamped + 0.12, min(float(we), duration_sec - 0.04)), 2)
                    if e_clamped <= s_clamped:
                        continue
                    word_list.append((s_clamped, e_clamped, w_clean))
                    w_floor = e_clamped
            if not word_list:
                st = max(floor_t, min(raw_s, max(floor_t, duration_sec - 0.55)))
                en = max(st + 0.45, min(raw_e, duration_sec - 0.06))
                word_list = _distribute_words_across_span(txt, st, en, duration_sec)
            if not word_list:
                continue

            full_line = " ".join(w[2] for w in word_list)
            cleaned.append((word_list[0][0], word_list[-1][1], full_line, word_list))
            floor_t = round(word_list[-1][1] + 0.04, 2)
    if cleaned:
        return cleaned

    fallback_lines: list[str] = []
    for raw_block in (hook, payoff):
        for seg in re.split(r"[|\n]+", str(raw_block or "")):
            s_clean = DEVANAGARI_RE.sub("", seg).strip()
            if s_clean:
                fallback_lines.append(s_clean)
    if not fallback_lines:
        fallback_lines = ["Pure peace in every note"]
    span = max(2.5, duration_sec - 0.8)
    step = span / len(fallback_lines)
    out_fb: list[tuple[float, float, str, list[tuple[float, float, str]]]] = []
    fb_floor = 0.0
    for i, txt in enumerate(fallback_lines):
        st = max(fb_floor, 0.4 + i * step)
        en = min(duration_sec - 0.10, 0.4 + (i + 1) * step - 0.08)
        w_list = _distribute_words_across_span(txt, st, en, duration_sec)
        if w_list:
            out_fb.append((w_list[0][0], w_list[-1][1], " ".join(w[2] for w in w_list), w_list))
            fb_floor = w_list[-1][1] + 0.04
    return out_fb


def _resolve_lyric_font_spec(style_preset: StylePreset) -> tuple[str, bool]:
    """Choose the best aesthetic lyric editorial font + italic style for a preset."""
    mapping: dict[str, tuple[str, bool]] = {
        "poetic_serif": ("playfair", True),
        "cinematic_film": ("playfair", True),
        "golden_editorial": ("lora", True),
        "whisper_minimal": ("poppins", False),
        "dark_minimal": ("poppins", False),
        "midnight_glow": ("poppins", False),
        "diary_handwritten": ("caveat", False),
        "typewriter_indie": ("garamond", True),
    }
    return mapping.get(style_preset, ("playfair", True))


def _layout_lyric_line_words(
    draw: ImageDraw.ImageDraw,
    words: Sequence[str],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    *,
    max_width: int = 820,
    center_x: int = 540,
    center_y: int = 960,
    line_spacing: int = 20,
) -> list[tuple[int, int, int, int, str]]:
    """Compute fixed (x, y, w, h, word) boxes for balanced 1-2 line rows so words never shift frame-to-frame."""
    if not words:
        return []
    rows: list[list[int]] = []
    wrapped = _wrap_text(draw, " ".join(words), font, max_width)
    word_idx = 0
    for row_str in wrapped:
        row_tokens = row_str.split()
        row_indices: list[int] = []
        for _tok in row_tokens:
            if word_idx < len(words):
                row_indices.append(word_idx)
                word_idx += 1
        if row_indices:
            rows.append(row_indices)
    if word_idx < len(words):
        if not rows:
            rows.append(list(range(word_idx, len(words))))
        else:
            rows[-1].extend(range(word_idx, len(words)))

    space_w = max(8, draw.textbbox((0, 0), "a b", font=font)[2] - draw.textbbox((0, 0), "ab", font=font)[2])
    sample_bb = draw.textbbox((0, 0), "Ag", font=font)
    line_h = max(44, sample_bb[3] - sample_bb[1])
    total_h = line_h * len(rows) + line_spacing * max(len(rows) - 1, 0)
    start_y = center_y - total_h // 2

    placed: list[tuple[int, int, int, int, str]] = []
    for r_i, r_word_indices in enumerate(rows):
        row_text = " ".join(words[k] for k in r_word_indices)
        rbb = draw.textbbox((0, 0), row_text, font=font)
        row_w = max(10, rbb[2] - rbb[0])
        cur_x = center_x - row_w // 2
        cur_y = start_y + r_i * (line_h + line_spacing)
        for k in r_word_indices:
            tok = words[k]
            wbb = draw.textbbox((0, 0), tok, font=font)
            tw = max(4, wbb[2] - wbb[0])
            th = max(line_h, wbb[3] - wbb[1])
            placed.append((cur_x - wbb[0], cur_y, tw, th, tok))
            cur_x += tw + space_w
    return placed


def _make_song_label_layer(
    settings: Settings,
    song_label: str,
) -> Image.Image:
    """Create a subtle transparent 1080x1920 layer containing only the bottom song attribution label."""
    canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    clean = re.sub(r"[\(\[\{][^\)\]\}]*[\)\]\}]", "", str(song_label or "")).strip()
    clean = re.sub(r"\s+", " ", clean)[:38]
    if not clean:
        return canvas
    label_txt = f"{clean}"
    font = _load_font(settings, "montserrat", size=22, italic=False)
    shadow = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    bb = sdraw.textbbox((0, 0), label_txt, font=font)
    tw = bb[2] - bb[0]
    lx = (REEL_WIDTH - tw) // 2 - bb[0]
    ly = int(REEL_HEIGHT * 0.585)
    sdraw.text((lx, ly + 2), label_txt, font=font, fill=(0, 0, 0, 210))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6))
    canvas = Image.alpha_composite(canvas, shadow)
    draw = ImageDraw.Draw(canvas)
    draw.text((lx, ly), label_txt, font=font, fill=(255, 255, 255, 215))
    return canvas


def _render_lyric_sync_overlay_video(
    settings: Settings,
    ffmpeg_exe: str,
    cues: Sequence[tuple[float, float, str, list[tuple[float, float, str]]]],
    work_dir: Path,
    duration_sec: float,
    *,
    style_preset: StylePreset = "poetic_serif",
    song_label: str = "",
) -> Path:
    """Render progressive word-by-word popping subtitles into a zero-drift 30fps RGBA overlay MOV."""
    work_dir.mkdir(parents=True, exist_ok=True)
    font_role, italic = _resolve_lyric_font_spec(style_preset)
    base_song_layer = _make_song_label_layer(settings, song_label)

    def _to_png_bytes(img: Image.Image) -> bytes:
        buf = io.BytesIO()
        img.save(buf, format="PNG", compress_level=1)
        return buf.getvalue()

    blank_bytes = _to_png_bytes(base_song_layer)
    probe_draw = ImageDraw.Draw(Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0)))

    intervals: list[tuple[float, float, bytes]] = []
    for line_idx, (_l_start, _l_end, full_line, words) in enumerate(cues):
        if not words:
            continue
        char_len = len(full_line)
        sz = 60 if char_len <= 26 else (54 if char_len <= 40 else 48)
        if font_role == "caveat":
            sz += 10
        font = _load_font(settings, font_role, size=sz, italic=italic)
        word_tokens = [w[2] for w in words]
        placed = _layout_lyric_line_words(
            probe_draw,
            word_tokens,
            font,
            max_width=840,
            center_x=REEL_WIDTH // 2,
            center_y=int(REEL_HEIGHT * 0.50),
            line_spacing=max(16, int(sz * 0.36)),
        )
        next_line_start = (
            cues[line_idx + 1][0]
            if line_idx + 1 < len(cues)
            else duration_sec
        )

        for active_idx, (ws, we, _tok) in enumerate(words):
            visible_placed = placed[: active_idx + 1]
            # Soft cinema dark shadow behind all words currently visible on screen
            shadow_layer = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
            sh_draw = ImageDraw.Draw(shadow_layer)
            for wx, wy, _tw, _th, tok in visible_placed:
                sh_draw.text((wx, wy + 4), tok, font=font, fill=(0, 0, 0, 195))
            shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=9))
            frame_img = Image.alpha_composite(base_song_layer, shadow_layer)

            # Warm luminous outer glow directly behind newly popping active word
            if active_idx < len(placed):
                gx, gy, _gtw, _gth, gtok = placed[active_idx]
                glow_layer = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
                gdraw = ImageDraw.Draw(glow_layer)
                gdraw.text((gx, gy), gtok, font=font, fill=(255, 242, 205, 175))
                glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=12))
                frame_img = Image.alpha_composite(frame_img, glow_layer)

            fdraw = ImageDraw.Draw(frame_img)
            for idx_w, (wx, wy, _tw, _th, wtok) in enumerate(visible_placed):
                if idx_w < active_idx:
                    fdraw.text((wx, wy), wtok, font=font, fill=(255, 255, 255, 235))
                else:
                    fdraw.text((wx, wy), wtok, font=font, fill=(255, 252, 240, 255))
                    fdraw.text((wx + 1, wy), wtok, font=font, fill=(255, 252, 240, 120))

            step_bytes = _to_png_bytes(frame_img)
            s_t = max(0.0, float(ws))
            if active_idx + 1 < len(words):
                e_t = max(s_t + 0.04, min(duration_sec, float(words[active_idx + 1][0])))
            else:
                max_tail = min(duration_sec, max(float(we) + 0.30, s_t + 0.25))
                e_t = max(s_t + 0.04, min(max_tail, next_line_start - 0.06))
            intervals.append((s_t, e_t, step_bytes))

    overlay_mov = work_dir / "lyrics_overlay.mov"
    total_frames = max(1, int(round(duration_sec * REEL_FPS)))

    def _encode_overlay(codec_args: list[str]) -> subprocess.CompletedProcess[bytes]:
        overlay_err = work_dir / "overlay_ffmpeg.log"
        with overlay_err.open("wb") as err_fh:
            proc = subprocess.Popen(
                [
                    ffmpeg_exe,
                    "-y",
                    "-f",
                    "image2pipe",
                    "-framerate",
                    str(REEL_FPS),
                    "-vcodec",
                    "png",
                    "-i",
                    "pipe:0",
                    *codec_args,
                    str(overlay_mov),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=err_fh,
            )
            assert proc.stdin is not None
            iv_idx = 0
            try:
                for f in range(total_frames):
                    t = f / REEL_FPS
                    while iv_idx < len(intervals) and t >= intervals[iv_idx][1]:
                        iv_idx += 1
                    if iv_idx < len(intervals) and intervals[iv_idx][0] <= t < intervals[iv_idx][1]:
                        proc.stdin.write(intervals[iv_idx][2])
                    else:
                        proc.stdin.write(blank_bytes)
            except BrokenPipeError:
                pass
            finally:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
            returncode = proc.wait()
        err_b = overlay_err.read_bytes() if overlay_err.exists() else b""
        return subprocess.CompletedProcess(proc.args, returncode, b"", err_b)

    res = _encode_overlay(["-c:v", "qtrle", "-pix_fmt", "argb"])
    if res.returncode != 0 or not overlay_mov.exists():
        logger.warning("qtrle overlay encoding failed (%s); falling back to png MOV.", (res.stderr or b"")[-300:])
        res2 = _encode_overlay(["-c:v", "png", "-pix_fmt", "rgba"])
        if res2.returncode != 0 or not overlay_mov.exists():
            raise RuntimeError(f"Lyric overlay MOV encoding failed: {(res2.stderr or b'')[-400:]!r}")
    return overlay_mov


def _render_black_drop_overlays(
    settings: Settings,
    hook_text: str,
    payoff_text: str,
    hook_png: Path,
    payoff_png: Path,
    *,
    style_preset: StylePreset = "golden_editorial",
    center_x: int = 525,
    bg_stats: tuple[float, float, tuple[float, float, float]] | None = None,
) -> tuple[Path, Path]:
    """Render Part 1 crisp question PNG (for black screen) & Part 2 punchline PNG (for scenic drop)."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["golden_editorial"])
    font_role = str(preset["font_role"])
    italic = bool(preset.get("italic", False))

    hook_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    hook_font = _load_font(settings, "garamond", size=44, italic=False)
    _draw_centered_block(
        hook_canvas,
        hook_text.strip(),
        font=hook_font,
        fill=(248, 248, 250, 255),
        center_y=940,
        line_spacing=18,
        center_x=REEL_WIDTH // 2,
        stroke_width=0,
        local_scrim_alpha=0,
    )
    hook_png.parent.mkdir(parents=True, exist_ok=True)
    hook_canvas.save(hook_png, format="PNG")

    payoff_fill, _pf, stroke_w, stroke_c, scrim_a = _choose_adaptive_text_style(
        preset["hook_color"],  # type: ignore[arg-type]
        preset["payoff_color"],  # type: ignore[arg-type]
        bg_stats,
    )
    payoff_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    payoff_sz = _resolve_preset_font_size(preset, len(payoff_text.strip()))
    payoff_font = _load_font(settings, font_role, size=payoff_sz, italic=italic)
    y_ratio = float(preset.get("text_y_ratio", 0.44))  # type: ignore[arg-type]
    _draw_centered_block(
        payoff_canvas,
        payoff_text.strip(),
        font=payoff_font,
        fill=payoff_fill,
        center_y=int(REEL_HEIGHT * min(y_ratio, 0.45)),
        line_spacing=max(14, int(payoff_sz * 0.36)),
        center_x=center_x,
        stroke_width=stroke_w,
        stroke_fill=stroke_c,
        local_scrim_alpha=scrim_a,
    )
    payoff_png.parent.mkdir(parents=True, exist_ok=True)
    payoff_canvas.save(payoff_png, format="PNG")
    return hook_png, payoff_png


def render_cover_image(
    settings: Settings,
    background_path: Path,
    hook: str,
    cover_path: Path,
    style_preset: StylePreset = "dark_minimal",
    language: Language = "en",
    work_dir: Path | None = None,
    author: str = "",
    template: ReelTemplate = "minimal_single",
    bg_stats: tuple[float, float, tuple[float, float, float]] | None = None,
) -> Path:
    """Render a crisp 1080x1920 grid cover matching the reel's typography and framing."""
    del language
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    src = _fit_image_cover(
        Image.open(background_path).convert("RGBA"),
        REEL_WIDTH,
        REEL_HEIGHT,
        Image.Resampling.LANCZOS,
    )

    if template == "cinema_letterbox":
        bg = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 255))
        win_w, win_h = REEL_WIDTH, 680
        cw = win_w
        ch = int(src.height * (win_w / src.width))
        resized = src.resize((cw, ch), Image.Resampling.LANCZOS)
        top = max((ch - win_h) // 2, 0)
        window_img = resized.crop((0, top, win_w, top + win_h))
        tint = Image.new("RGBA", window_img.size, preset["overlay_tint"])  # type: ignore[arg-type]
        window_img = Image.alpha_composite(window_img, tint)
        bg.paste(window_img, (0, 620))
    else:
        tint = Image.new("RGBA", src.size, preset["overlay_tint"])  # type: ignore[arg-type]
        bg = Image.alpha_composite(src, tint)

    tmp_dir = work_dir or cover_path.parent
    center_override = 1435 if template == "cinema_letterbox" else None
    y_ratio = float(preset.get("text_y_ratio", 0.46))  # type: ignore[arg-type]
    sample_y = center_override if center_override is not None else int(REEL_HEIGHT * y_ratio)
    effective_stats = (
        (10.0, 2.0, (8.0, 8.0, 10.0))
        if template == "cinema_letterbox"
        else (bg_stats or _sample_bg_stats([background_path], center_x=REEL_WIDTH // 2, center_y=sample_y))
    )

    if _is_reveal_payoff(author) and not DEVANAGARI_RE.search(f"{hook} {author}"):
        cover_hook_ov = tmp_dir / "_cover_hook_overlay.png"
        cover_payoff_ov = tmp_dir / "_cover_payoff_overlay.png"
        _render_reveal_overlays(
            settings,
            hook,
            author,
            cover_hook_ov,
            cover_payoff_ov,
            style_preset=style_preset,
            center_x=REEL_WIDTH // 2,
            center_y_override=center_override,
            bg_stats=effective_stats,
        )
        bg = Image.alpha_composite(bg, Image.open(cover_hook_ov).convert("RGBA"))
        bg = Image.alpha_composite(bg, Image.open(cover_payoff_ov).convert("RGBA"))
    else:
        cover_overlay = tmp_dir / "_cover_quote_overlay.png"
        _render_single_quote_overlay(
            settings,
            hook,
            author,
            cover_overlay,
            style_preset=style_preset,
            center_x=REEL_WIDTH // 2,
            center_y_override=center_override,
            work_dir=tmp_dir,
            bg_stats=effective_stats,
        )
        bg = Image.alpha_composite(bg, Image.open(cover_overlay).convert("RGBA"))
    cover_path.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(cover_path, format="PNG")
    return cover_path


def _extract_video_cover_frame(ffmpeg_exe: str, video_path: Path, out_png: Path) -> Path:
    """Extract a 9:16 frame from a B-roll video to build the Instagram Grid Cover."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    for seek in ("1.0", "0.0"):
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-ss",
                seek,
                "-i",
                str(video_path),
                "-vframes",
                "1",
                "-vf",
                f"scale={REEL_WIDTH}:{REEL_HEIGHT}:force_original_aspect_ratio=increase,crop={REEL_WIDTH}:{REEL_HEIGHT}",
                str(out_png),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
            return out_png
    raise RuntimeError(f"Could not extract cover frame from video {video_path}")


def _probe_audio_duration_sec(ffmpeg_exe: str, audio_path: Path) -> float:
    """Return audio duration in seconds (0.0 if unknown)."""
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(audio_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    match = re.search(r"Duration:\s+(\d+):(\d+):(\d+\.\d+)", proc.stderr or "")
    if not match:
        return 0.0
    h, m, s = match.groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def _is_image_path(path: Path) -> bool:
    return path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}


def _build_bg_stage(
    ffmpeg_exe: str,
    *,
    video_clips: list[Path],
    bg_2x_path: Path | None,
    styled_image_map: dict[Path, Path] | None = None,
    target_w: int,
    target_h: int,
    stage_dur: float,
    start_input_idx: int,
    label: str,
) -> tuple[list[str], str, int, str]:
    """Build normalized FFmpeg background inputs and filter string for 1+ video/image clips or static image."""
    out_label = f"{label}_bg"
    if video_clips:
        k = len(video_clips)
        seg_dur = round(stage_dur / k, 3)
        input_args: list[str] = []
        filter_parts: list[str] = []
        for idx, clip in enumerate(video_clips):
            seg_t = round(seg_dur + 0.15, 3) if idx == k - 1 else seg_dur
            in_idx = start_input_idx + idx
            if _is_image_path(clip):
                img_src = (styled_image_map or {}).get(clip, clip)
                frames_cnt = max(1, int(round(seg_t * REEL_FPS)))
                z_step = round(0.15 / frames_cnt, 6)
                input_args.extend(["-i", str(img_src)])
                pre_crop = (
                    f"crop=w='min(iw,trunc(ih*{target_w}/{target_h}/2)*2)':"
                    f"h='min(ih,trunc(iw*{target_h}/{target_w}/2)*2)',"
                )
                filter_parts.append(
                    f"[{in_idx}:v]{pre_crop}zoompan=z='min(zoom+{z_step},1.15)':"
                    f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames_cnt}:s={target_w}x{target_h}:fps={REEL_FPS},"
                    f"setsar=1,vignette=PI/5.5,trim=duration={seg_t:.3f},setpts=PTS-STARTPTS,format=rgba[{label}_c{idx}];"
                )
            else:
                clip_dur = _probe_audio_duration_sec(ffmpeg_exe, clip)
                seek_arg = ["-ss", "0.5"] if clip_dur > (seg_dur + 1.0) else []
                input_args.extend(["-stream_loop", "-1", *seek_arg, "-t", f"{seg_t:.3f}", "-i", str(clip)])
                filter_parts.append(
                    f"[{in_idx}:v]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
                    f"crop={target_w}:{target_h},setsar=1,fps={REEL_FPS},"
                    f"eq=brightness=-0.04:contrast=1.08:saturation=1.06,vignette=PI/6.0,"
                    f"trim=duration={seg_t:.3f},setpts=PTS-STARTPTS,format=rgba[{label}_c{idx}];"
                )
        if k > 1:
            concat_ins = "".join(f"[{label}_c{i}]" for i in range(k))
            filter_parts.append(
                f"{concat_ins}concat=n={k}:v=1:a=0,trim=duration={stage_dur:.3f},setpts=PTS-STARTPTS[{out_label}];"
            )
        else:
            filter_parts.append(
                f"[{label}_c0]trim=duration={stage_dur:.3f},setpts=PTS-STARTPTS[{out_label}];"
            )
        return input_args, "".join(filter_parts), start_input_idx + k, out_label

    assert bg_2x_path is not None
    frames_cnt = max(1, int(round(stage_dur * REEL_FPS)))
    z_step = round(0.15 / frames_cnt, 6)
    input_args = ["-i", str(bg_2x_path)]
    pre_crop = (
        f"crop=w='min(iw,trunc(ih*{target_w}/{target_h}/2)*2)':"
        f"h='min(ih,trunc(iw*{target_h}/{target_w}/2)*2)',"
    )
    filter_str = (
        f"[{start_input_idx}:v]{pre_crop}zoompan=z='min(zoom+{z_step},1.15)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames_cnt}:s={target_w}x{target_h}:fps={REEL_FPS},"
        f"setsar=1,vignette=PI/5.5,format=rgba[{out_label}];"
    )
    return input_args, filter_str, start_input_idx + 1, out_label


def render_reel_video(
    settings: Settings,
    *,
    background_path: Path | None = None,
    background_video_path: Path | None = None,
    background_video_paths: Sequence[Path] | None = None,
    hook: str,
    payoff: str = "",
    output_video_path: Path,
    output_cover_path: Path,
    audio_path: Path | None = None,
    use_silent_audio: bool = False,
    audio_start_sec: float | None = None,
    fade_in_start: float = 0.25,
    duration_sec: float | None = None,
    style_preset: StylePreset = "dark_minimal",
    template: ReelTemplate = "minimal_single",
    language: Language = "en",
    work_dir: Path | None = None,
    lyric_cues: Sequence[
        LyricCue
        | tuple[float, float, str]
        | tuple[float, float, str, Sequence[tuple[float, float, str]]]
    ]
    | None = None,
    song_label: str = "",
) -> RenderArtifacts:
    """Assemble a 1080x1920 30fps H.264/AAC MP4 Reel using 4 viral templates & multi-clip video."""
    video_clips: list[Path] = (
        [Path(p) for p in background_video_paths if p]
        if background_video_paths
        else ([background_video_path] if background_video_path is not None else [])
    )
    if background_path is None and not video_clips:
        raise ValueError("Either background_path or background_video_path(s) must be provided.")

    resolved_duration = (
        float(duration_sec)
        if duration_sec is not None
        else get_reel_duration_sec(hook, payoff, template=template)
    )
    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = work_dir or (output_video_path.parent / "_render_tmp")
    tmp.mkdir(parents=True, exist_ok=True)

    fade_out_start = round(max(resolved_duration - 0.9, 0.5), 2)
    fade_in_start = min(fade_in_start, max(0.05, round(resolved_duration * 0.1, 2)))
    reveal_payoff_st = min(2.60, round(resolved_duration * 0.38, 2))
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    # Determine whether black_drop or rapid_list can cleanly split across parts
    has_ascii_reveal = _is_reveal_payoff(payoff) and not DEVANAGARI_RE.search(f"{hook} {payoff}")
    rapid_items = _parse_rapid_list_items(payoff)
    active_template: ReelTemplate = template
    drop_hook = hook.strip()
    drop_payoff = payoff.strip()
    if active_template == "rapid_list":
        if len(rapid_items) >= 2 and not DEVANAGARI_RE.search(f"{hook} {payoff}"):
            pass
        elif has_ascii_reveal:
            active_template = "black_drop"
        else:
            active_template = "minimal_single"
    if active_template == "black_drop":
        if has_ascii_reveal:
            pass
        elif "\n" in drop_hook and not DEVANAGARI_RE.search(drop_hook):
            first, rest = drop_hook.split("\n", 1)
            drop_hook, drop_payoff = first.strip(), rest.strip()
        else:
            active_template = "minimal_single"

    # 1. Cover frame prep & background brightness/busyness sampling across up to 4 clips/images
    bg_2x_path: Path | None = None
    styled_image_map: dict[Path, Path] = {}
    sample_frames: list[Path] = []
    if video_clips:
        for ci, item in enumerate(video_clips):
            if _is_image_path(item):
                img_2x = tmp / f"bg_media_{ci}_2x.png"
                _prepare_styled_background(item, img_2x, style_preset, upscale_2x=True)
                styled_image_map[item] = img_2x
                if len(sample_frames) < 4:
                    sample_frames.append(item)
            elif len(sample_frames) < 4:
                sf = tmp / f"sample_frame_{ci}.png"
                _extract_video_cover_frame(ffmpeg_exe, item, sf)
                sample_frames.append(sf)
        cover_bg_src = sample_frames[0]
    else:
        assert background_path is not None
        bg_2x_path = tmp / "bg_2x.png"
        _prepare_styled_background(background_path, bg_2x_path, style_preset, upscale_2x=True)
        cover_bg_src = background_path
        sample_frames = [background_path]

    preset_cfg = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    sample_y = 1435 if active_template == "cinema_letterbox" else int(REEL_HEIGHT * float(preset_cfg.get("text_y_ratio", 0.46)))  # type: ignore[arg-type]
    bg_stats = (
        (10.0, 2.0, (8.0, 8.0, 10.0))
        if active_template == "cinema_letterbox"
        else _sample_bg_stats(sample_frames, center_x=525, center_y=sample_y)
    )

    resolved_cues = (
        _normalize_lyric_cues(lyric_cues, hook, payoff, resolved_duration)
        if active_template == "lyric_sync"
        else []
    )
    cover_hook = hook
    if active_template == "lyric_sync" and resolved_cues:
        non_pov = [t for _s, _e, t, _w in resolved_cues if not t.lower().startswith("pov")]
        cover_hook = non_pov[0] if non_pov else resolved_cues[0][2]

    render_cover_image(
        settings,
        cover_bg_src,
        cover_hook,
        output_cover_path,
        style_preset,
        language=language,
        work_dir=tmp,
        author=("" if active_template in {"rapid_list", "lyric_sync"} else payoff),
        template=active_template,
        bg_stats=bg_stats,
    )

    # 2. Build template-specific background + overlay inputs & filters
    cmd_inputs: list[str] = []
    filter_parts: list[str] = []

    if active_template == "black_drop":
        black_dur = min(2.25, round(resolved_duration * 0.32, 2))
        scene_dur = round(max(resolved_duration - black_dur, 1.5), 3)
        hook_overlay = tmp / "drop_hook_overlay.png"
        payoff_overlay = tmp / "drop_payoff_overlay.png"
        _render_black_drop_overlays(
            settings,
            drop_hook,
            drop_payoff,
            hook_overlay,
            payoff_overlay,
            style_preset=style_preset,
            center_x=525,
            bg_stats=bg_stats,
        )
        cmd_inputs.extend(
            [
                "-loop",
                "1",
                "-t",
                f"{black_dur:.2f}",
                "-i",
                str(hook_overlay),
                "-loop",
                "1",
                "-t",
                f"{scene_dur:.3f}",
                "-i",
                str(payoff_overlay),
            ]
        )
        bg_args, bg_flt, audio_idx, scene_lbl = _build_bg_stage(
            ffmpeg_exe,
            video_clips=video_clips,
            bg_2x_path=bg_2x_path,
            styled_image_map=styled_image_map,
            target_w=REEL_WIDTH,
            target_h=REEL_HEIGHT,
            stage_dur=scene_dur,
            start_input_idx=2,
            label="bd",
        )
        cmd_inputs.extend(bg_args)
        filter_parts.append(bg_flt)
        filter_parts.append(
            f"color=c=black:s={REEL_WIDTH}x{REEL_HEIGHT}:d={black_dur:.2f}:r={REEL_FPS},format=rgba[bd_blk];"
            f"[0:v]format=rgba,fade=t=in:st=0.20:d=0.35:alpha=1[qh];"
            f"[bd_blk][qh]overlay=0:0:shortest=1[part1];"
            f"[1:v]format=rgba,fade=t=in:st=0.18:d=0.40:alpha=1[qp];"
            f"[{scene_lbl}][qp]overlay=0:0:shortest=1[part2];"
            f"[part1][part2]concat=n=2:v=1:a=0,trim=duration={resolved_duration:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout];"
        )
    elif active_template == "rapid_list":
        black_dur = min(2.15, round(resolved_duration * 0.30, 2))
        scene_dur = round(max(resolved_duration - black_dur, 1.8), 3)
        hook_overlay, item_overlays = _render_rapid_list_overlays(
            settings,
            hook.strip(),
            rapid_items,
            tmp,
            style_preset=style_preset,
            center_x=525,
            bg_stats=bg_stats,
        )
        n_items = len(item_overlays)
        base_item_dur = round(scene_dur / n_items, 3)
        item_durs = [
            round(scene_dur - base_item_dur * (n_items - 1), 3) if i == n_items - 1 else base_item_dur
            for i in range(n_items)
        ]
        cmd_inputs.extend(["-loop", "1", "-t", f"{black_dur:.2f}", "-i", str(hook_overlay)])
        for item_ov, i_dur in zip(item_overlays, item_durs):
            cmd_inputs.extend(["-loop", "1", "-t", f"{i_dur:.3f}", "-i", str(item_ov)])

        cur_idx = 1 + n_items
        filter_parts.append(
            f"color=c=black:s={REEL_WIDTH}x{REEL_HEIGHT}:d={black_dur:.2f}:r={REEL_FPS},format=rgba[rl_blk];"
            f"[0:v]format=rgba,fade=t=in:st=0.18:d=0.35:alpha=1[rl_hk];"
            f"[rl_blk][rl_hk]overlay=0:0:shortest=1[rl_seg0];"
        )
        seg_labels = ["[rl_seg0]"]
        for i, i_dur in enumerate(item_durs):
            clip_arg = [video_clips[i % len(video_clips)]] if video_clips else []
            bg_args, bg_flt, cur_idx, scene_lbl = _build_bg_stage(
                ffmpeg_exe,
                video_clips=clip_arg,
                bg_2x_path=bg_2x_path,
                styled_image_map=styled_image_map,
                target_w=REEL_WIDTH,
                target_h=REEL_HEIGHT,
                stage_dur=i_dur,
                start_input_idx=cur_idx,
                label=f"rl{i}",
            )
            cmd_inputs.extend(bg_args)
            filter_parts.append(bg_flt)
            ov_in = 1 + i
            filter_parts.append(
                f"[{ov_in}:v]format=rgba,fade=t=in:st=0.04:d=0.15:alpha=1[rl_ov{i}];"
                f"[{scene_lbl}][rl_ov{i}]overlay=0:0:shortest=1[rl_seg{i + 1}];"
            )
            seg_labels.append(f"[rl_seg{i + 1}]")
        audio_idx = cur_idx
        concat_ins = "".join(seg_labels)
        filter_parts.append(
            f"{concat_ins}concat=n={len(seg_labels)}:v=1:a=0,trim=duration={resolved_duration:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout];"
        )
    elif active_template == "lyric_sync":
        bg_args, bg_flt, ov_idx, bg_lbl = _build_bg_stage(
            ffmpeg_exe,
            video_clips=video_clips,
            bg_2x_path=bg_2x_path,
            styled_image_map=styled_image_map,
            target_w=REEL_WIDTH,
            target_h=REEL_HEIGHT,
            stage_dur=resolved_duration,
            start_input_idx=0,
            label="ls",
        )
        cmd_inputs.extend(bg_args)
        filter_parts.append(bg_flt)
        overlay_mov = _render_lyric_sync_overlay_video(
            settings,
            ffmpeg_exe,
            resolved_cues,
            tmp,
            resolved_duration,
            style_preset=style_preset,
            song_label=song_label,
        )
        cmd_inputs.extend(["-i", str(overlay_mov)])
        filter_parts.append(
            f"[{ov_idx}:v]format=rgba,trim=duration={resolved_duration:.3f},setpts=PTS-STARTPTS[lov];"
            f"[{bg_lbl}][lov]overlay=0:0:shortest=1,format=yuv420p[vout];"
        )
        audio_idx = ov_idx + 1
    else:
        if active_template == "cinema_letterbox":
            bg_args, bg_flt, ov_idx, cine_lbl = _build_bg_stage(
                ffmpeg_exe,
                video_clips=video_clips,
                bg_2x_path=bg_2x_path,
                styled_image_map=styled_image_map,
                target_w=REEL_WIDTH,
                target_h=680,
                stage_dur=resolved_duration,
                start_input_idx=0,
                label="cin",
            )
            cmd_inputs.extend(bg_args)
            filter_parts.append(bg_flt)
            filter_parts.append(
                f"color=c=black:s={REEL_WIDTH}x{REEL_HEIGHT}:d={resolved_duration:.3f}:r={REEL_FPS},format=rgba[base];"
                f"[base][{cine_lbl}]overlay=0:620:shortest=1[bg];"
            )
            center_override = 1435
        else:
            bg_args, bg_flt, ov_idx, vid_lbl = _build_bg_stage(
                ffmpeg_exe,
                video_clips=video_clips,
                bg_2x_path=bg_2x_path,
                styled_image_map=styled_image_map,
                target_w=REEL_WIDTH,
                target_h=REEL_HEIGHT,
                stage_dur=resolved_duration,
                start_input_idx=0,
                label="vid",
            )
            cmd_inputs.extend(bg_args)
            filter_parts.append(bg_flt)
            filter_parts.append(f"[{vid_lbl}]copy[bg];")
            center_override = None

        if has_ascii_reveal:
            hook_overlay = tmp / "hook_overlay.png"
            payoff_overlay = tmp / "payoff_overlay.png"
            _render_reveal_overlays(
                settings,
                hook,
                payoff,
                hook_overlay,
                payoff_overlay,
                style_preset=style_preset,
                center_x=525,
                center_y_override=center_override,
                bg_stats=bg_stats,
            )
            cmd_inputs.extend(
                [
                    "-loop",
                    "1",
                    "-t",
                    str(resolved_duration),
                    "-i",
                    str(hook_overlay),
                    "-loop",
                    "1",
                    "-t",
                    str(resolved_duration),
                    "-i",
                    str(payoff_overlay),
                ]
            )
            audio_idx = ov_idx + 2
            filter_parts.append(
                f"[{ov_idx}:v]format=rgba,fade=t=in:st={fade_in_start}:d=0.40:alpha=1[qh];"
                f"[{ov_idx + 1}:v]format=rgba,fade=t=in:st={reveal_payoff_st}:d=0.45:alpha=1[qp];"
                f"[bg][qh]overlay=0:0:shortest=1[bg1];"
                f"[bg1][qp]overlay=0:0:shortest=1,format=yuv420p[vout];"
            )
        else:
            quote_overlay = tmp / "quote_overlay.png"
            _render_single_quote_overlay(
                settings,
                hook,
                payoff,
                quote_overlay,
                style_preset=style_preset,
                center_x=525,
                center_y_override=center_override,
                work_dir=tmp,
                bg_stats=bg_stats,
            )
            cmd_inputs.extend(["-loop", "1", "-t", str(resolved_duration), "-i", str(quote_overlay)])
            audio_idx = ov_idx + 1
            filter_parts.append(
                f"[{ov_idx}:v]format=rgba,fade=t=in:st={fade_in_start}:d=0.45:alpha=1[q];"
                f"[bg][q]overlay=0:0:shortest=1,format=yuv420p[vout];"
            )

    # 3. FFmpeg composition + music track + strict Instagram MP4
    cmd: list[str] = [
        ffmpeg_exe,
        "-y",
        *cmd_inputs,
    ]

    if use_silent_audio or audio_path is None:
        cmd.extend(
            [
                "-f",
                "lavfi",
                "-t",
                str(resolved_duration),
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
            ]
        )
        audio_filter = f"[{audio_idx}:a]atrim=0:{resolved_duration},asetpts=PTS-STARTPTS[aout]"
    else:
        offset_args: list[str] = []
        if audio_start_sec is not None:
            if audio_start_sec > 0.1:
                offset_args = ["-ss", f"{audio_start_sec:.2f}"]
        elif audio_path.suffix.lower() in {".mp4", ".m4a"}:
            aud_dur = _probe_audio_duration_sec(ffmpeg_exe, audio_path)
            if aud_dur > 45.0:
                offset_args = ["-ss", "15"]
            elif aud_dur > 22.0:
                offset_args = ["-ss", "2"]
        cmd.extend([*offset_args, "-stream_loop", "-1", "-i", str(audio_path)])
        audio_filter = (
            f"[{audio_idx}:a]atrim=0:{resolved_duration},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_start}:d=0.85[aout]"
        )

    filter_complex = "".join(filter_parts) + audio_filter

    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-t",
            str(resolved_duration),
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-level",
            "4.0",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(REEL_FPS),
            "-b:v",
            "5M",
            "-maxrate",
            "6M",
            "-bufsize",
            "10M",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            "-movflags",
            "+faststart",
            str(output_video_path),
        ]
    )

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg render failed (code {proc.returncode}):\n{proc.stderr[-1500:]}")

    return RenderArtifacts(
        video_path=output_video_path,
        cover_path=output_cover_path,
        duration_sec=resolved_duration,
    )


def verify_mp4(video_path: Path, settings: Settings | None = None) -> dict[str, object]:
    """Inspect rendered MP4 via `ffmpeg -i` and return stream metadata."""
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(video_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    info = proc.stderr
    dur_match = re.search(r"Duration:\s+(\d+):(\d+):(\d+\.\d+)", info)
    duration_sec = 0.0
    if dur_match:
        h, m, s = dur_match.groups()
        duration_sec = int(h) * 3600 + int(m) * 60 + float(s)

    video_match = re.search(r"Video:\s+([^,\s]+).*?(\d{3,4}x\d{3,4}).*?(\d+(?:\.\d+)?)\s+fps", info)
    audio_match = re.search(r"Audio:\s+([^,\s]+)", info)

    return {
        "exists": video_path.exists(),
        "size_bytes": video_path.stat().st_size if video_path.exists() else 0,
        "duration_sec": round(duration_sec, 2),
        "video_codec": video_match.group(1) if video_match else None,
        "resolution": video_match.group(2) if video_match else None,
        "fps": float(video_match.group(3)) if video_match else None,
        "audio_codec": audio_match.group(1) if audio_match else None,
    }
