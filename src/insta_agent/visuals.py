"""Visual asset generation: Imagen 4 Fast, Gemini Flash Image fallback, and atmospheric mock."""

from __future__ import annotations

import base64
import logging
import math
import random
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import httpx
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFilter

from insta_agent.config import PILLAR_CONFIG, Settings
from insta_agent.models import Pillar, StylePreset

if TYPE_CHECKING:
    from insta_agent.db import Database

logger = logging.getLogger(__name__)

REEL_WIDTH = 1080
REEL_HEIGHT = 1920
SUPPORTED_VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


@dataclass(frozen=True)
class VisualAsset:
    """Resolved 9:16 visual background (either a static image or moving B-roll video)."""

    kind: Literal["image", "video"]
    path: Path
    source: str


def generate_mock_background(
    output_path: Path,
    *,
    pillar: Pillar = "emotional",
    style_preset: StylePreset = "dark_minimal",
    seed: int | None = None,
) -> Path:
    """Create an atmospheric 1080x1920 moody gradient + bokeh + horizon scene for dry-run/mock."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    palettes: dict[Pillar, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
        "motivational": ((14, 20, 34), (36, 48, 72), (218, 152, 82)),
        "emotional": ((10, 18, 30), (24, 42, 68), (112, 166, 224)),
        "heartbreak": ((14, 10, 24), (38, 22, 52), (210, 108, 128)),
        "nostalgia": ((28, 20, 16), (62, 42, 30), (235, 176, 102)),
        "travel": ((10, 24, 34), (22, 62, 74), (242, 178, 92)),
        "love": ((26, 12, 22), (68, 28, 44), (244, 174, 132)),
        "betrayal": ((12, 12, 18), (34, 24, 42), (186, 94, 118)),
    }
    top_rgb, mid_rgb, glow_rgb = palettes.get(pillar, palettes["emotional"])

    img = Image.new("RGB", (REEL_WIDTH, REEL_HEIGHT))
    px = img.load()
    for y in range(REEL_HEIGHT):
        t = y / (REEL_HEIGHT - 1)
        # Keep center (t ~ 0.35 - 0.65) richly dark so white quote text pops
        if t < 0.55:
            k = t / 0.55
            r = int(top_rgb[0] * (1 - k) + mid_rgb[0] * k * 0.65)
            g = int(top_rgb[1] * (1 - k) + mid_rgb[1] * k * 0.65)
            b = int(top_rgb[2] * (1 - k) + mid_rgb[2] * k * 0.65)
        else:
            k = (t - 0.55) / 0.45
            r = int(mid_rgb[0] * 0.65 * (1 - k) + top_rgb[0] * 0.8 * k)
            g = int(mid_rgb[1] * 0.65 * (1 - k) + top_rgb[1] * 0.8 * k)
            b = int(mid_rgb[2] * 0.65 * (1 - k) + top_rgb[2] * 0.8 * k)
        for x in range(REEL_WIDTH):
            px[x, y] = (r, g, b)

    # Soft atmospheric radial glow in lower third (below text safe zone)
    glow_layer = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    cx = int(REEL_WIDTH * rng.uniform(0.35, 0.65))
    cy = int(REEL_HEIGHT * 0.78)
    for radius, alpha in ((520, 26), (360, 42), (200, 58)):
        gdraw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            fill=(glow_rgb[0], glow_rgb[1], glow_rgb[2], alpha),
        )
    # Bokeh lights / soft stars in upper & lower edges
    for _ in range(28):
        bx = rng.randint(40, REEL_WIDTH - 40)
        by = rng.choice([rng.randint(80, 420), rng.randint(1320, 1820)])
        br = rng.randint(6, 26)
        ba = rng.randint(18, 52)
        gdraw.ellipse((bx - br, by - br, bx + br, by + br), fill=(*glow_rgb, ba))

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=36))
    composed = Image.alpha_composite(img.convert("RGBA"), glow_layer)

    # Subtle distant horizon silhouette line
    silhouette = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(silhouette)
    pts: list[tuple[int, int]] = [(0, REEL_HEIGHT)]
    base_y = int(REEL_HEIGHT * 0.80)
    for x in range(0, REEL_WIDTH + 60, 60):
        dy = int(28 * math.sin(x * 0.007 + 1.2) + rng.randint(-10, 10))
        pts.append((x, base_y + dy))
    pts.append((REEL_WIDTH, REEL_HEIGHT))
    sdraw.polygon(pts, fill=(5, 7, 12, 220))
    composed = Image.alpha_composite(composed, silhouette)

    composed.convert("RGB").save(output_path, format="PNG")
    return output_path


def _fit_portrait_9_16(img: Image.Image) -> Image.Image:
    """Center-crop to 9:16 aspect ratio if needed, then resize cleanly to 1080x1920."""
    target_ratio = REEL_WIDTH / REEL_HEIGHT
    w, h = img.size
    current_ratio = w / max(h, 1)
    if abs(current_ratio - target_ratio) > 0.02:
        if current_ratio > target_ratio:
            new_w = int(h * target_ratio)
            left = max((w - new_w) // 2, 0)
            img = img.crop((left, 0, left + new_w, h))
        else:
            new_h = int(w / target_ratio)
            top = max((h - new_h) // 2, 0)
            img = img.crop((0, top, w, top + new_h))
    return img.resize((REEL_WIDTH, REEL_HEIGHT), Image.Resampling.LANCZOS)


def _generate_gemini_flash_image(
    client: genai.Client,
    model: str,
    prompt: str,
    output_path: Path,
) -> Path | None:
    try:
        res = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="9:16"),
            ),
        )
    except Exception as exc:
        if "imageConfig" not in str(exc) and "aspect_ratio" not in str(exc):
            raise
        res = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
        )
    for part in res.candidates[0].content.parts:
        if getattr(part, "inline_data", None) and part.inline_data.data:
            img = Image.open(BytesIO(part.inline_data.data)).convert("RGB")
            img = _fit_portrait_9_16(img)
            img.save(output_path, format="PNG")
            return output_path
    return None


def generate_background_image(
    settings: Settings,
    prompt: str,
    output_path: Path,
    *,
    pillar: Pillar = "emotional",
    style_preset: StylePreset = "dark_minimal",
    mock: bool = False,
) -> Path:
    """Generate a clean 9:16 text-free background via Gemini Flash Image or Imagen."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if mock or not settings.has_gemini:
        return generate_mock_background(output_path, pillar=pillar, style_preset=style_preset)

    hardened_prompt = (
        f"{prompt.strip()}. Vertical 9:16 composition, atmospheric moody photography, "
        "clean dark negative space in the upper-middle center, strictly NO text, NO words, "
        "NO letters, NO watermarks."
    )
    client = genai.Client(api_key=settings.gemini_api_key)

    if settings.visual_provider == "imagen":
        try:
            config_cls = getattr(types, "GenerateImagesConfig", None) or getattr(
                types, "GenerateImageConfig"
            )
            res = client.models.generate_images(
                model=settings.imagen_model,
                prompt=hardened_prompt,
                config=config_cls(
                    number_of_images=1,
                    output_mime_type="image/png",
                    aspect_ratio="9:16",
                ),
            )
            if res.generated_images:
                gen_img = res.generated_images[0].image
                if getattr(gen_img, "image_bytes", None):
                    img = Image.open(BytesIO(gen_img.image_bytes)).convert("RGB")
                else:
                    img = gen_img
                img = _fit_portrait_9_16(img)
                img.save(output_path, format="PNG")
                return output_path
        except Exception as exc:
            logger.warning("Imagen generation failed (%s); falling back to %s", exc, settings.gemini_image_fallback_model)

    try:
        saved = _generate_gemini_flash_image(
            client, settings.gemini_image_fallback_model, hardened_prompt, output_path
        )
        if saved:
            return saved
    except Exception as exc:
        logger.error("Gemini image generation failed (%s); using procedural atmospheric mock.", exc)

    return generate_mock_background(output_path, pillar=pillar, style_preset=style_preset)


def _find_local_broll_video(settings: Settings, pillar: Pillar) -> Path | None:
    videos_root = settings.assets_dir / "videos"
    pillar_dir = videos_root / pillar
    candidates: list[Path] = []
    if pillar_dir.exists():
        candidates.extend(
            p for p in pillar_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_VIDEO_EXTS
        )
    if not candidates and videos_root.exists():
        candidates.extend(
            p for p in videos_root.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_VIDEO_EXTS
        )
    return random.choice(candidates) if candidates else None


def fetch_pexels_vertical_video(
    settings: Settings,
    query: str,
    output_path: Path,
    *,
    min_duration: int = 6,
) -> Path | None:
    """Fetch a free 9:16 HD/4K vertical B-roll clip from Pexels Videos API."""
    if not settings.has_pexels:
        return None
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(
                "https://api.pexels.com/videos/search",
                headers={"Authorization": settings.pexels_api_key},
                params={
                    "query": query,
                    "orientation": "portrait",
                    "size": "large",
                    "per_page": 12,
                },
            )
            if resp.status_code != 200:
                logger.warning("Pexels API returned %d: %s", resp.status_code, resp.text[:200])
                return None
            videos = resp.json().get("videos") or []
            choices: list[str] = []
            for vid in videos:
                if int(vid.get("duration") or 0) < min_duration:
                    continue
                portrait_files = [
                    f
                    for f in (vid.get("video_files") or [])
                    if int(f.get("height") or 0) > int(f.get("width") or 0)
                    and int(f.get("width") or 0) >= 720
                    and f.get("link")
                ]
                if portrait_files:
                    best = max(portrait_files, key=lambda x: int(x.get("width") or 0) * int(x.get("height") or 0))
                    choices.append(str(best["link"]))
            if not choices:
                return None
            chosen_url = random.choice(choices[:5])
            dl = client.get(chosen_url)
            if dl.status_code == 200 and dl.content:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(dl.content)
                return output_path
    except Exception as exc:
        logger.warning("Pexels B-roll fetch failed (%s)", exc)
    return None


def generate_cloudflare_flux_image(
    settings: Settings,
    prompt: str,
    output_path: Path,
    *,
    db: Database | None = None,
) -> Path | None:
    """Generate a moody background via Cloudflare Workers AI FLUX.1 [schnell] within free-tier cap."""
    if not settings.has_cloudflare_ai:
        return None
    if db is not None:
        used = db.get_daily_usage("cloudflare_flux")
        if used >= settings.cloudflare_max_images_per_day:
            logger.warning(
                "Cloudflare daily safety cap reached (%d/%d); falling back to next visual provider.",
                used,
                settings.cloudflare_max_images_per_day,
            )
            return None

    hardened_prompt = (
        f"{prompt.strip()}. Moody cinematic atmospheric photography, vertical composition, "
        "dark uncluttered negative space in the upper-middle center, strictly NO text, "
        "NO words, NO letters, NO watermarks."
    )[:2000]

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{settings.cloudflare_account_id}/ai/run/{settings.cloudflare_flux_model}"
    )
    headers = {
        "Authorization": f"Bearer {settings.cloudflare_api_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": hardened_prompt,
        "steps": settings.cloudflare_flux_steps,
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                logger.warning("Cloudflare FLUX returned %d: %s", resp.status_code, resp.text[:250])
                return None
            data = resp.json()
            if not data.get("success"):
                logger.warning("Cloudflare FLUX failed: %s", data.get("errors"))
                return None
            b64_img = (data.get("result") or {}).get("image")
            if not b64_img:
                return None

        raw_bytes = base64.b64decode(b64_img)
        img = Image.open(BytesIO(raw_bytes)).convert("RGB")
        img = _fit_portrait_9_16(img)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path, format="PNG")
        if db is not None:
            db.increment_daily_usage("cloudflare_flux")
        return output_path
    except Exception as exc:
        logger.warning("Cloudflare FLUX error (%s)", exc)
        return None


def fetch_pixabay_vertical_video(
    settings: Settings,
    query: str,
    output_path: Path,
    *,
    min_duration: int = 6,
) -> Path | None:
    """Fetch a free HD/4K portrait (or fallback HD) B-roll clip from Pixabay Videos API."""
    if not settings.has_pixabay:
        return None
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(
                "https://pixabay.com/api/videos/",
                params={
                    "key": settings.pixabay_api_key,
                    "q": query,
                    "video_type": "film",
                    "per_page": 30,
                },
            )
            if resp.status_code != 200:
                logger.warning("Pixabay Videos API returned %d: %s", resp.status_code, resp.text[:200])
                return None
            hits = resp.json().get("hits") or []
            portrait_choices: list[str] = []
            hd_fallback_choices: list[str] = []
            for hit in hits:
                if int(hit.get("duration") or 0) < min_duration:
                    continue
                videos_map = hit.get("videos") or {}
                for tier in ("large", "medium", "small"):
                    entry = videos_map.get(tier) or {}
                    w = int(entry.get("width") or 0)
                    h = int(entry.get("height") or 0)
                    size_bytes = int(entry.get("size") or 0)
                    link = str(entry.get("url") or "").strip()
                    if not link or w <= 0 or h <= 0:
                        continue
                    if size_bytes > 25_000_000:
                        continue
                    if h > w and w >= 720:
                        portrait_choices.append(link)
                        break
                    if w >= 1280 and not hd_fallback_choices:
                        hd_fallback_choices.append(link)

            pool = portrait_choices[:6] if portrait_choices else hd_fallback_choices[:6]
            if not pool:
                return None
            chosen_url = random.choice(pool)
            dl = client.get(chosen_url)
            if dl.status_code == 200 and dl.content:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(dl.content)
                return output_path
    except Exception as exc:
        logger.warning("Pixabay B-roll fetch failed (%s)", exc)
    return None


def acquire_visual_asset(
    settings: Settings,
    *,
    prompt: str,
    pillar: Pillar,
    style_preset: StylePreset,
    out_dir: Path,
    db: Database | None = None,
    mock: bool = False,
    visual_provider_override: str | None = None,
    video_search_query: str = "",
) -> VisualAsset:
    """Acquire vertical B-roll video or AI background image based on `visual_provider`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    provider = visual_provider_override or settings.visual_provider
    want_video = (
        not mock
        and (
            provider in {"pixabay_video", "pexels_video"}
            or (provider == "mix" and random.random() < 0.5)
        )
    )

    if want_video:
        video_out = out_dir / "broll.mp4"
        query_map: dict[Pillar, list[str]] = {
            "motivational": ["dark misty mountain sunrise", "night city street", "mountain mist dawn"],
            "emotional": ["rain night window", "city lights rain night", "rain drops glass"],
            "heartbreak": ["rain night", "ocean waves night", "lonely road night"],
            "nostalgia": ["golden hour sunset", "sunset evening park", "sunset clouds warm"],
            "travel": ["mountain road sunset", "ocean cliffs drone", "train window mountains", "misty mountains sunrise"],
            "love": ["romantic sunset silhouette", "golden hour ocean sunset", "candlelight night aesthetic", "rain window warm lights"],
        }
        fallback_query = random.choice(query_map.get(pillar, ["rain night"]))
        candidate_queries: list[str] = []
        if video_search_query.strip():
            candidate_queries.append(video_search_query.strip())
        if fallback_query not in candidate_queries:
            candidate_queries.append(fallback_query)

        for query in candidate_queries:
            if provider == "pixabay_video" or (provider == "mix" and settings.has_pixabay):
                px_vid = fetch_pixabay_vertical_video(settings, query, video_out)
                if px_vid:
                    return VisualAsset(kind="video", path=px_vid, source="pixabay_video")
            fetched = fetch_pexels_vertical_video(settings, query, video_out)
            if fetched:
                return VisualAsset(kind="video", path=fetched, source="pexels_video")

        local_vid = _find_local_broll_video(settings, pillar)
        if local_vid:
            return VisualAsset(kind="video", path=local_vid, source="local_video")

    bg_path = out_dir / "background.png"
    if not mock and provider in {"cloudflare_flux", "mix"} and settings.has_cloudflare_ai:
        cf_img = generate_cloudflare_flux_image(settings, prompt, bg_path, db=db)
        if cf_img:
            return VisualAsset(kind="image", path=cf_img, source="cloudflare_flux")

    generate_background_image(
        settings,
        prompt,
        bg_path,
        pillar=pillar,
        style_preset=style_preset,
        mock=mock,
    )
    img_source = "mock_procedural" if (mock or not settings.has_gemini) else (
        "imagen" if provider == "imagen" else "gemini_image"
    )
    return VisualAsset(kind="image", path=bg_path, source=img_source)
