"""Pillow single-block typography overlays, cover generator, and FFmpeg Reel renderer."""

from __future__ import annotations

import logging
import random
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from insta_agent.config import STYLE_PRESETS, Settings, resolve_ffmpeg_exe
from insta_agent.models import Language, StylePreset

logger = logging.getLogger(__name__)

REEL_WIDTH = 1080
REEL_HEIGHT = 1920
REEL_DURATION_SEC = 6.8
REEL_REVEAL_DURATION_SEC = 10.0
REEL_FPS = 30
SAFE_TEXT_MAX_WIDTH = 780  # Leaves horizontal room for IG right-side icons & margins
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def get_reel_duration_sec(hook: str, payoff: str = "") -> float:
    """Return 10.0s for 2-part timed reveal Reels and 6.8s for single-block Reels."""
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
            return ImageFont.truetype(str(font_path), size=size)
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
        full_w = draw.textbbox((0, 0), full_text, font=font)[2]
        if full_w <= max_width or len(words) == 1:
            lines.append(full_text)
            continue

        # Compute minimum greedy line count so we preserve minimal lines with balanced widths
        greedy_cnt = 1
        cur = words[0]
        for w in words[1:]:
            cand = f"{cur} {w}"
            if draw.textbbox((0, 0), cand, font=font)[2] <= max_width:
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
                seg_w = draw.textbbox((0, 0), seg, font=font)[2]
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
) -> int:
    """Draw word-wrapped text with a soft multi-pass drop shadow; returns bottom Y."""
    shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    lines = _wrap_text(sdraw, text, font, max_width)
    if not lines:
        return center_y

    line_heights: list[int] = []
    line_widths: list[int] = []
    for line in lines:
        bbox = sdraw.textbbox((0, 0), line, font=font)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(max(bbox[3] - bbox[1], 40))

    total_h = sum(line_heights) + line_spacing * max(len(lines) - 1, 0)
    y = center_y - total_h // 2

    cur_y = y
    for line, lw, lh in zip(lines, line_widths, line_heights):
        x = center_x - lw // 2
        sdraw.text((x, cur_y + 4), line, font=font, fill=(0, 0, 0, 215))
        cur_y += lh + line_spacing

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6))
    canvas.alpha_composite(shadow_layer)

    fdraw = ImageDraw.Draw(canvas)
    cur_y = y
    for line, lw, lh in zip(lines, line_widths, line_heights):
        x = center_x - lw // 2
        fdraw.text((x, cur_y), line, font=font, fill=fill)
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
    img = Image.open(background_path).convert("RGBA")
    if img.size != (REEL_WIDTH, REEL_HEIGHT):
        img = img.resize((REEL_WIDTH, REEL_HEIGHT), Image.Resampling.LANCZOS)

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


def _render_single_quote_overlay(
    settings: Settings,
    quote_text: str,
    author_text: str,
    out_png: Path,
    *,
    style_preset: StylePreset = "dark_minimal",
    center_x: int = 515,
    work_dir: Path | None = None,
) -> Path:
    """Render the complete quote + optional author attribution onto one transparent 9:16 PNG."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    clean_quote = quote_text.strip()
    clean_author = author_text.strip()

    if DEVANAGARI_RE.search(f"{clean_quote} {clean_author}"):
        combined = f"{clean_quote}\n\n{clean_author}" if clean_author else clean_quote
        font_sz = 50 if len(combined) <= 100 else 44
        return _render_wpf_text_overlay(
            combined,
            out_png,
            font_size=font_sz,
            color_rgba=preset["hook_color"],  # type: ignore[arg-type]
            center_y=930,
            center_x=center_x,
            work_dir=work_dir or out_png.parent,
        )

    canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    # Subtle soft feathered radial scrim behind quote center so text pops cleanly over bright frames
    scrim = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    scrim_draw = ImageDraw.Draw(scrim)
    scrim_y = 920 if clean_author else 950
    scrim_draw.ellipse(
        (center_x - 450, scrim_y - 310, center_x + 450, scrim_y + 340),
        fill=(4, 6, 12, 100),
    )
    scrim = scrim.filter(ImageFilter.GaussianBlur(radius=95))
    canvas.alpha_composite(scrim)

    font_role = str(preset["font_role"])
    if len(clean_quote) <= 75:
        quote_size = 56
    elif len(clean_quote) <= 135:
        quote_size = 50
    else:
        quote_size = 44

    quote_font = _load_font(settings, font_role, size=quote_size, italic=False)
    quote_center_y = 900 if clean_author else 950
    quote_bottom = _draw_centered_block(
        canvas,
        clean_quote,
        font=quote_font,
        fill=preset["hook_color"],  # type: ignore[arg-type]
        center_y=quote_center_y,
        line_spacing=24,
        center_x=center_x,
    )

    if clean_author:
        if preset.get("accent_line"):
            draw = ImageDraw.Draw(canvas)
            line_y = quote_bottom + 30
            draw.line([(center_x - 65, line_y), (center_x + 65, line_y)], fill=(255, 255, 255, 130), width=2)
            author_y = line_y + 52
        else:
            author_y = quote_bottom + 56
        author_font = _load_font(settings, font_role, size=36, italic=True)
        _draw_centered_block(
            canvas,
            clean_author,
            font=author_font,
            fill=preset["payoff_color"],  # type: ignore[arg-type]
            center_y=author_y,
            line_spacing=12,
            center_x=center_x,
        )
    elif preset.get("accent_line"):
        draw = ImageDraw.Draw(canvas)
        line_y = quote_bottom + 34
        draw.line([(center_x - 32, line_y), (center_x + 32, line_y)], fill=(255, 255, 255, 115), width=2)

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
    center_x: int = 515,
) -> tuple[Path, Path]:
    """Render separate 0s hook PNG and 2.4s reveal payoff PNG centered cleanly together."""
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    clean_hook = hook_text.strip()
    clean_payoff = payoff_text.strip()

    hook_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    scrim = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    scrim_draw = ImageDraw.Draw(scrim)
    scrim_draw.ellipse(
        (center_x - 450, 940 - 330, center_x + 450, 940 + 360),
        fill=(4, 6, 12, 108),
    )
    scrim = scrim.filter(ImageFilter.GaussianBlur(radius=95))
    hook_canvas.alpha_composite(scrim)

    font_role = str(preset["font_role"])
    hook_size = 54 if len(clean_hook) <= 75 else (48 if len(clean_hook) <= 135 else 44)
    payoff_size = max(hook_size - 4, 40)
    hook_font = _load_font(settings, font_role, size=hook_size, italic=False)
    payoff_font = _load_font(settings, font_role, size=payoff_size, italic=False)

    probe_draw = ImageDraw.Draw(hook_canvas)
    hook_h = _measure_block_height(probe_draw, clean_hook, hook_font, SAFE_TEXT_MAX_WIDTH, 22)
    payoff_h = _measure_block_height(probe_draw, clean_payoff, payoff_font, SAFE_TEXT_MAX_WIDTH, 22)
    gap = 72
    total_h = hook_h + gap + payoff_h
    top_y = max(320, 940 - total_h // 2)
    hook_center_y = top_y + hook_h // 2
    payoff_center_y = top_y + hook_h + gap + payoff_h // 2

    hook_bottom = _draw_centered_block(
        hook_canvas,
        clean_hook,
        font=hook_font,
        fill=preset["hook_color"],  # type: ignore[arg-type]
        center_y=hook_center_y,
        line_spacing=22,
        center_x=center_x,
    )
    hook_png.parent.mkdir(parents=True, exist_ok=True)
    hook_canvas.save(hook_png, format="PNG")

    payoff_canvas = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(payoff_canvas)
    line_y = hook_bottom + 32
    pdraw.line([(center_x - 36, line_y), (center_x + 36, line_y)], fill=(255, 255, 255, 130), width=2)
    _draw_centered_block(
        payoff_canvas,
        clean_payoff,
        font=payoff_font,
        fill=preset["payoff_color"],  # type: ignore[arg-type]
        center_y=payoff_center_y,
        line_spacing=22,
        center_x=center_x,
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
) -> Path:
    """Render a crisp 1080x1920 grid cover featuring the complete quote + optional author/reveal centered."""
    del language
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["dark_minimal"])
    bg = Image.open(background_path).convert("RGBA")
    if bg.size != (REEL_WIDTH, REEL_HEIGHT):
        bg = bg.resize((REEL_WIDTH, REEL_HEIGHT), Image.Resampling.LANCZOS)

    tint = Image.new("RGBA", bg.size, preset["overlay_tint"])  # type: ignore[arg-type]
    bg = Image.alpha_composite(bg, tint)

    tmp_dir = work_dir or cover_path.parent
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
            work_dir=tmp_dir,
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


def render_reel_video(
    settings: Settings,
    *,
    background_path: Path | None = None,
    background_video_path: Path | None = None,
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
    language: Language = "en",
    work_dir: Path | None = None,
) -> RenderArtifacts:
    """Assemble a 1080x1920 30fps H.264/AAC MP4 Reel showing the complete quote all at once (or 2-part 10s reveal)."""
    if background_path is None and background_video_path is None:
        raise ValueError("Either background_path or background_video_path must be provided.")

    resolved_duration = (
        float(duration_sec) if duration_sec is not None else get_reel_duration_sec(hook, payoff)
    )
    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = work_dir or (output_video_path.parent / "_render_tmp")
    tmp.mkdir(parents=True, exist_ok=True)

    frames = int(round(resolved_duration * REEL_FPS))
    zoom_step = round(0.15 / max(frames, 1), 6)
    fade_out_start = round(max(resolved_duration - 0.9, 0.5), 2)

    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    # 1. Background prep + Grid Cover
    if background_video_path is not None:
        cover_base = tmp / "video_cover_frame.png"
        _extract_video_cover_frame(ffmpeg_exe, background_video_path, cover_base)
        render_cover_image(
            settings,
            cover_base,
            hook,
            output_cover_path,
            style_preset,
            language=language,
            work_dir=tmp,
            author=payoff,
        )
        bg_input_args = ["-stream_loop", "-1", "-t", str(resolved_duration), "-i", str(background_video_path)]
        bg_filter = (
            f"[0:v]scale={REEL_WIDTH}:{REEL_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={REEL_WIDTH}:{REEL_HEIGHT},fps={REEL_FPS},"
            f"eq=brightness=-0.16:contrast=1.12:saturation=0.82,vignette=PI/4.0,format=rgba[bg];"
        )
    else:
        assert background_path is not None
        bg_2x_path = tmp / "bg_2x.png"
        _prepare_styled_background(background_path, bg_2x_path, style_preset, upscale_2x=True)
        render_cover_image(
            settings,
            background_path,
            hook,
            output_cover_path,
            style_preset,
            language=language,
            work_dir=tmp,
            author=payoff,
        )
        bg_input_args = ["-i", str(bg_2x_path)]
        bg_filter = (
            f"[0:v]zoompan=z='min(zoom+{zoom_step},1.15)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={REEL_WIDTH}x{REEL_HEIGHT}:fps={REEL_FPS},"
            f"vignette=PI/4.5,format=rgba[bg];"
        )

    # 2. Single-block or 2-part (0s -> 2.8s in 10s Reel) timed reveal overlay(s)
    reveal_mode = _is_reveal_payoff(payoff) and not DEVANAGARI_RE.search(f"{hook} {payoff}")
    if reveal_mode:
        hook_overlay = tmp / "hook_overlay.png"
        payoff_overlay = tmp / "payoff_overlay.png"
        _render_reveal_overlays(
            settings,
            hook,
            payoff,
            hook_overlay,
            payoff_overlay,
            style_preset=style_preset,
            center_x=515,
        )
        overlay_inputs = [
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
        audio_idx = 3
        overlay_filter = (
            f"[1:v]format=rgba,fade=t=in:st={fade_in_start}:d=0.40:alpha=1[qh];"
            f"[2:v]format=rgba,fade=t=in:st=2.80:d=0.45:alpha=1[qp];"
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
            center_x=515,
            work_dir=tmp,
        )
        overlay_inputs = ["-loop", "1", "-t", str(resolved_duration), "-i", str(quote_overlay)]
        audio_idx = 2
        overlay_filter = (
            f"[1:v]format=rgba,fade=t=in:st={fade_in_start}:d=0.45:alpha=1[q];"
            f"[bg][q]overlay=0:0:shortest=1,format=yuv420p[vout];"
        )

    # 3. FFmpeg composition + music track + strict Instagram MP4
    cmd: list[str] = [
        ffmpeg_exe,
        "-y",
        *bg_input_args,
        *overlay_inputs,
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

    filter_complex = (
        f"{bg_filter}"
        f"{overlay_filter}"
        f"{audio_filter}"
    )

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
