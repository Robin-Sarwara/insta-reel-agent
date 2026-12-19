"""Visual asset generation: Imagen 4 Fast, Gemini Flash Image fallback, and atmospheric mock."""

from __future__ import annotations

import base64
import hashlib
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
from insta_agent.models import (
    ImagePromptPlan,
    ImageQualityAudit,
    Pillar,
    StylePreset,
    VisualClipSelection,
    VisualScenePlan,
)

if TYPE_CHECKING:
    from insta_agent.db import Database

logger = logging.getLogger(__name__)

REEL_WIDTH = 1080
REEL_HEIGHT = 1920
SUPPORTED_VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


@dataclass(frozen=True)
class VisualAsset:
    """Resolved 9:16 visual background (1+ images, 1+ videos, or interleaved mix)."""

    kind: Literal["image", "video", "mix"]
    path: Path
    source: str
    clip_paths: tuple[Path, ...] = ()
    clip_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class VideoCandidate:
    """Canonical stock video candidate across Pexels, Coverr, and Pixabay."""

    video_id: str
    source: str
    url: str
    is_portrait: bool = True
    title: str = ""
    description: str = ""
    tags: str = ""
    duration_sec: float = 0.0
    query: str = ""
    thumbnail_url: str = ""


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
        "relatable": ((16, 22, 30), (42, 54, 68), (238, 176, 108)),
        "sarcasm": ((12, 16, 22), (34, 44, 58), (138, 214, 198)),
        "peace": ((14, 34, 36), (34, 78, 72), (242, 202, 134)),
        "lyrics": ((16, 30, 26), (36, 68, 56), (228, 188, 128)),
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
    """Center-crop to exact 9:16 aspect ratio if needed, then resize cleanly to 1080x1920."""
    target_ratio = REEL_WIDTH / REEL_HEIGHT
    w, h = img.size
    current_ratio = w / max(h, 1)
    if abs(current_ratio - target_ratio) > 0.001:
        if current_ratio > target_ratio:
            new_w = max(1, int(round(h * target_ratio)))
            left = max((w - new_w) // 2, 0)
            img = img.crop((left, 0, left + new_w, h))
        else:
            new_h = max(1, int(round(w / target_ratio)))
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

    clean_base = prompt.strip().rstrip(".")
    hardened_prompt = (
        f"{clean_base}. Full-screen edge-to-edge vertical 9:16 mobile portrait photorealistic cinema, "
        "calm upper space for text, strictly no black bars, no borders, no text, no letters, no watermarks."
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

    gemini_image_models: list[str] = []
    for m in (settings.gemini_image_fallback_model, "gemini-3.1-flash-image", "gemini-2.5-flash-image"):
        if m and m not in gemini_image_models:
            gemini_image_models.append(m)
    for model_name in gemini_image_models:
        try:
            saved = _generate_gemini_flash_image(
                client, model_name, hardened_prompt, output_path
            )
            if saved:
                return saved
        except Exception as exc:
            logger.warning("Gemini image generation failed on %s (%s)", model_name, exc)

    logger.error("All Gemini image models failed; using procedural atmospheric mock.")
    return generate_mock_background(output_path, pillar=pillar, style_preset=style_preset)


def _find_local_broll_videos(
    settings: Settings,
    pillar: Pillar,
    limit: int = 4,
    exclude_ids: set[str] | None = None,
) -> list[Path]:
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
    if not candidates:
        return []
    blocked = exclude_ids or set()
    fresh = [p for p in candidates if f"local:{p.name}" not in blocked]
    if not fresh:
        return []
    random.shuffle(fresh)
    return fresh[:limit]


def _find_local_broll_video(settings: Settings, pillar: Pillar) -> Path | None:
    clips = _find_local_broll_videos(settings, pillar, limit=1)
    return clips[0] if clips else None


def _download_video_url(url: str, output_path: Path) -> Path | None:
    try:
        with httpx.Client(timeout=35.0, follow_redirects=True) as client:
            dl = client.get(url)
            content_type = (dl.headers.get("content-type") or "").lower()
            if "text/html" in content_type:
                logger.debug("Skipping non-video HTML response (%s)", output_path.name)
                return None
            if dl.status_code == 200 and len(dl.content) > 40_000:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(dl.content)
                return output_path
    except Exception as exc:
        logger.debug("Video download failed (%s): %s", output_path.name, exc)
    return None


def fetch_pexels_video_candidates(
    settings: Settings,
    query: str,
    *,
    min_duration: int = 4,
    orientation: str = "portrait",
    limit: int = 8,
    exclude_ids: set[str] | None = None,
) -> list[VideoCandidate]:
    """Return candidate HD/4K video clips from Pexels Videos API with random pagination."""
    if not settings.has_pexels:
        return []
    blocked = exclude_ids or set()
    page = random.choice([1, 1, 2, 3])
    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            resp = client.get(
                "https://api.pexels.com/videos/search",
                headers={"Authorization": settings.pexels_api_key},
                params={
                    "query": query,
                    "orientation": orientation,
                    "size": "large",
                    "per_page": 20,
                    "page": page,
                },
            )
            if resp.status_code != 200:
                logger.warning("Pexels API returned %d: %s", resp.status_code, resp.text[:200])
                return []
            videos = resp.json().get("videos") or []
            if not videos and page != 1:
                resp = client.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": settings.pexels_api_key},
                    params={
                        "query": query,
                        "orientation": orientation,
                        "size": "large",
                        "per_page": 20,
                        "page": 1,
                    },
                )
                if resp.status_code == 200:
                    videos = resp.json().get("videos") or []

            fresh: list[VideoCandidate] = []
            fallback: list[VideoCandidate] = []
            for vid in videos:
                if int(vid.get("duration") or 0) < min_duration:
                    continue
                files = vid.get("video_files") or []
                if orientation == "portrait":
                    matched = [
                        f for f in files
                        if int(f.get("height") or 0) > int(f.get("width") or 0)
                        and int(f.get("width") or 0) >= 720
                        and f.get("link")
                    ]
                else:
                    matched = [
                        f for f in files
                        if int(f.get("width") or 0) >= 1280 and f.get("link")
                    ]
                if not matched:
                    matched = [f for f in files if int(f.get("width") or 0) >= 720 and f.get("link")]
                if matched:
                    # Pick crisp HD (~1080px wide) without oversized 80MB 4K raw files
                    preferred = sorted(
                        matched,
                        key=lambda x: abs(int(x.get("width") or 0) - 1080),
                    )
                    best = preferred[0]
                    link = str(best["link"])
                    vid_id = vid.get("id")
                    canonical_id = (
                        f"pexels:{vid_id}"
                        if vid_id
                        else f"pexels:{hashlib.sha1(link.encode('utf-8')).hexdigest()[:12]}"
                    )
                    is_port = int(best.get("height") or 0) > int(best.get("width") or 0)
                    slug_title = str(vid.get("url") or "").rstrip("/").split("/")[-1].replace("-", " ")[:120]
                    cand = VideoCandidate(
                        video_id=canonical_id,
                        source="pexels_video",
                        url=link,
                        is_portrait=is_port,
                        title=slug_title,
                        duration_sec=float(vid.get("duration") or 0.0),
                        query=query,
                        thumbnail_url=str(vid.get("image") or "").strip(),
                    )
                    if canonical_id in blocked:
                        fallback.append(cand)
                    else:
                        fresh.append(cand)
            random.shuffle(fresh)
            random.shuffle(fallback)
            combined = fresh if len(fresh) >= limit else [*fresh, *fallback]
            return combined[:limit]
    except Exception as exc:
        logger.warning("Pexels URL search failed (%s)", exc)
    return []


def fetch_pexels_video_urls(
    settings: Settings,
    query: str,
    *,
    min_duration: int = 4,
    orientation: str = "portrait",
    limit: int = 8,
) -> list[str]:
    """Return candidate HD/4K video URLs from Pexels Videos API."""
    return [
        c.url
        for c in fetch_pexels_video_candidates(
            settings,
            query,
            min_duration=min_duration,
            orientation=orientation,
            limit=limit,
        )
    ]


def fetch_pexels_vertical_video(
    settings: Settings,
    query: str,
    output_path: Path,
    *,
    min_duration: int = 5,
) -> Path | None:
    """Fetch a free 9:16 HD B-roll clip from Pexels Videos API."""
    for url in fetch_pexels_video_urls(settings, query, min_duration=min_duration, orientation="portrait", limit=5):
        saved = _download_video_url(url, output_path)
        if saved:
            return saved
    return None


def generate_cloudflare_flux_image(
    settings: Settings,
    prompt: str,
    output_path: Path,
    *,
    db: Database | None = None,
) -> Path | None:
    """Generate a native 9:16 photorealistic background via Cloudflare Workers AI FLUX.2 (or FLUX.1 fallback)."""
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

    clean_base = prompt.strip().rstrip(".")
    hardened_prompt = (
        f"{clean_base}. Full-screen edge-to-edge vertical 9:16 mobile portrait natural candid 35mm photography, "
        "authentic real-world textures, calm uncluttered upper space for text, strictly no black bars, no borders, "
        "no text, no letters, no watermarks."
    )[:2000]

    model_id = (settings.cloudflare_flux_model or "@cf/black-forest-labs/flux-2-klein-9b").strip()
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{settings.cloudflare_account_id}/ai/run/{model_id}"
    )
    auth_headers = {"Authorization": f"Bearer {settings.cloudflare_api_token}"}
    is_flux2 = "flux-2" in model_id.lower()

    try:
        with httpx.Client(timeout=90.0) as client:
            if is_flux2:
                # FLUX.2 models on Cloudflare Workers AI expect multipart/form-data and support native 9:16 portrait
                resp = client.post(
                    url,
                    headers=auth_headers,
                    data={"prompt": hardened_prompt, "width": "768", "height": "1344"},
                )
            else:
                resp = client.post(
                    url,
                    headers={**auth_headers, "Content-Type": "application/json"},
                    json={"prompt": hardened_prompt, "steps": settings.cloudflare_flux_steps},
                )
            if resp.status_code != 200:
                logger.warning("Cloudflare FLUX (%s) returned %d: %s", model_id, resp.status_code, resp.text[:250])
                return None

            content_type = (resp.headers.get("content-type") or "").lower()
            if "image/" in content_type:
                raw_bytes = resp.content
            else:
                data = resp.json()
                if not data.get("success"):
                    logger.warning("Cloudflare FLUX (%s) failed: %s", model_id, data.get("errors"))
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
        logger.warning("Cloudflare FLUX (%s) error (%s)", model_id, exc)
        return None


def _verify_generated_image_quality(
    settings: Settings,
    image_path: Path,
    *,
    expected_prompt: str,
    quote_text: str = "",
) -> ImageQualityAudit | None:
    """Vision QA Gate: reject merged limbs, mangled hands, uncanny plastic AI look, or unwanted text."""
    if not (settings.has_gemini and image_path.exists()):
        return None
    try:
        img_bytes = image_path.read_bytes()
        if len(img_bytes) < 10_000:
            return None
        client = genai.Client(api_key=settings.gemini_api_key)
        qa_prompt = f"""
Inspect this generated Instagram Reel background image strictly for visual quality and human anatomy defects.
Target scene: {expected_prompt[:300]}
Quote/lyrics context: {quote_text[:200]}

Be RUTHLESS on human anatomy:
1. `has_anatomy_or_hand_defects`: True if ANY person has merged bodies/heads, extra arms, twisted/melted hands, wrong finger counts, distorted eyes/faces, or physically impossible hugging poses.
2. `looks_like_real_photo`: True ONLY if it looks like a natural real-life DSLR/35mm photograph (False if it looks glossy, plastic, waxy, or obviously AI-generated).
3. `matches_subject_and_emotion`: True if the image genuinely fits the requested subject and emotion.
4. `has_unwanted_text`: True if visible text, letters, gibberish signs, or watermarks appear.
5. `quality_score` (1.0 to 10.0): Overall visual realism and Instagram aesthetics.
6. `passed`: True ONLY IF `has_anatomy_or_hand_defects` is False, `looks_like_real_photo` is True, `matches_subject_and_emotion` is True, `has_unwanted_text` is False, and `quality_score >= 7.0`.
7. `issue_summary`: One short sentence explaining any defect (or 'Clean natural photo').
"""
        resp = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=[
                types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
                qa_prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ImageQualityAudit,
                temperature=0.0,
            ),
        )
        audit = ImageQualityAudit.model_validate_json(resp.text)
        logger.info(
            "Image Vision QA (%s): passed=%s score=%.1f anatomy_defect=%s real_photo=%s | %s",
            image_path.name,
            audit.passed,
            audit.quality_score,
            audit.has_anatomy_or_hand_defects,
            audit.looks_like_real_photo,
            audit.issue_summary[:100],
        )
        return audit
    except Exception as exc:
        logger.debug("Image Vision QA skipped (%s): %s", image_path.name, exc)
        return None


def _pick_pixabay_tier(
    videos_map: dict[str, dict],
) -> tuple[str, bool] | None:
    """Select the cleanest HD/portrait video tier (<= 30 MB) from a Pixabay hit."""
    portrait_tiers: list[tuple[int, str]] = []
    hd_tiers: list[tuple[int, str]] = []
    for tier in ("large", "medium", "small"):
        entry = videos_map.get(tier) or {}
        w = int(entry.get("width") or 0)
        h = int(entry.get("height") or 0)
        size_bytes = int(entry.get("size") or 0)
        link = str(entry.get("url") or "").strip()
        if not link or w <= 0 or h <= 0 or size_bytes > 30_000_000:
            continue
        if h > w and w >= 720:
            portrait_tiers.append((abs(w - 1080), link))
        elif w >= 1280 and h >= 720:
            hd_tiers.append((abs(h - 1080), link))

    if portrait_tiers:
        portrait_tiers.sort(key=lambda item: item[0])
        return portrait_tiers[0][1], True
    if hd_tiers:
        hd_tiers.sort(key=lambda item: item[0])
        return hd_tiers[0][1], False
    return None


def _parse_pixabay_hits(
    hits: list[dict],
    *,
    min_duration: int,
    exclude_ids: set[str],
    seen_ids: set[str],
    query: str = "",
) -> tuple[list[VideoCandidate], list[VideoCandidate], list[VideoCandidate]]:
    portrait_fresh: list[VideoCandidate] = []
    hd_fresh: list[VideoCandidate] = []
    excluded_fallback: list[VideoCandidate] = []
    for hit in hits:
        dur = float(hit.get("duration") or 0)
        if dur < min_duration:
            continue
        videos_map = hit.get("videos") or {}
        picked = _pick_pixabay_tier(videos_map)
        if not picked:
            continue
        link, is_portrait = picked
        hit_id = hit.get("id")
        canonical_id = (
            f"pixabay:{hit_id}"
            if hit_id
            else f"pixabay:{hashlib.sha1(link.encode('utf-8')).hexdigest()[:12]}"
        )
        if canonical_id in seen_ids:
            continue
        seen_ids.add(canonical_id)
        thumb = str(((videos_map.get("small") or videos_map.get("medium") or {})).get("thumbnail") or "").strip()
        cand = VideoCandidate(
            video_id=canonical_id,
            source="pixabay_video",
            url=link,
            is_portrait=is_portrait,
            tags=str(hit.get("tags") or "").strip(),
            duration_sec=dur,
            query=query,
            thumbnail_url=thumb,
        )
        if canonical_id in exclude_ids:
            excluded_fallback.append(cand)
        elif is_portrait:
            portrait_fresh.append(cand)
        else:
            hd_fresh.append(cand)
    return portrait_fresh, hd_fresh, excluded_fallback


def fetch_pixabay_video_candidates(
    settings: Settings,
    query: str,
    *,
    min_duration: int = 4,
    orientation: str = "portrait",
    limit: int = 8,
    exclude_ids: set[str] | None = None,
) -> list[VideoCandidate]:
    """Return diverse HD/4K video candidates from Pixabay across randomized pages/orders."""
    if not settings.has_pixabay:
        return []
    blocked = exclude_ids or set()
    page = random.choice([1, 1, 2, 3, 4])
    order = random.choice(["popular", "popular", "latest"])
    seen_ids: set[str] = set()
    portrait_fresh: list[VideoCandidate] = []
    hd_fresh: list[VideoCandidate] = []
    excluded_fallback: list[VideoCandidate] = []

    def _query_once(req_page: int, req_order: str) -> None:
        resp = client.get(
            "https://pixabay.com/api/videos/",
            params={
                "key": settings.pixabay_api_key,
                "q": query,
                "video_type": "film",
                "per_page": 30,
                "page": req_page,
                "order": req_order,
            },
        )
        if resp.status_code != 200:
            logger.warning("Pixabay Videos API returned %d: %s", resp.status_code, resp.text[:200])
            return
        hits = resp.json().get("hits") or []
        p_new, h_new, ex_new = _parse_pixabay_hits(
            hits,
            min_duration=min_duration,
            exclude_ids=blocked,
            seen_ids=seen_ids,
            query=query,
        )
        portrait_fresh.extend(p_new)
        hd_fresh.extend(h_new)
        excluded_fallback.extend(ex_new)

    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            _query_once(page, order)
            if (len(portrait_fresh) + len(hd_fresh)) < 3 and (page != 1 or order != "popular"):
                _query_once(1, "popular")

        random.shuffle(portrait_fresh)
        random.shuffle(hd_fresh)
        random.shuffle(excluded_fallback)

        ordered: list[VideoCandidate] = []
        if orientation == "landscape":
            ordered.extend(hd_fresh)
            ordered.extend(portrait_fresh)
        elif len(portrait_fresh) >= 6:
            ordered.extend(portrait_fresh)
            ordered.extend(hd_fresh)
        else:
            # Unlock full 500-clip library by interleaving portrait & crisp 16:9 HD clips (center-cropped cleanly to 9:16)
            for idx in range(max(len(portrait_fresh), len(hd_fresh))):
                if idx < len(portrait_fresh):
                    ordered.append(portrait_fresh[idx])
                if idx < len(hd_fresh):
                    ordered.append(hd_fresh[idx])

        if len(ordered) < limit:
            ordered.extend(excluded_fallback)
        return ordered[:limit]
    except Exception as exc:
        logger.warning("Pixabay URL search failed (%s)", exc)
    return []


def fetch_pixabay_video_urls(
    settings: Settings,
    query: str,
    *,
    min_duration: int = 4,
    limit: int = 8,
) -> list[str]:
    """Return candidate HD/4K vertical (or HD fallback) B-roll URLs from Pixabay Videos API."""
    return [
        c.url
        for c in fetch_pixabay_video_candidates(
            settings,
            query,
            min_duration=min_duration,
            limit=limit,
        )
    ]


def fetch_coverr_video_candidates(
    settings: Settings,
    query: str,
    *,
    min_duration: int = 4,
    orientation: str = "portrait",
    limit: int = 8,
    exclude_ids: set[str] | None = None,
) -> list[VideoCandidate]:
    """Return free HD/4K stock video candidates from Coverr Content API."""
    if not settings.has_coverr:
        return []
    blocked = exclude_ids or set()
    page = random.choice([0, 0, 1, 2])
    headers = {"Authorization": f"Bearer {settings.coverr_api_key}"}

    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            resp = client.get(
                "https://api.coverr.co/videos",
                headers=headers,
                params={
                    "query": query,
                    "urls": "true",
                    "page": page,
                    "page_size": 20,
                    "filter": "is_premium:false",
                },
            )
            if resp.status_code != 200:
                logger.warning("Coverr API returned %d: %s", resp.status_code, resp.text[:200])
                return []
            hits = resp.json().get("hits") or []
            if not hits and page != 0:
                resp = client.get(
                    "https://api.coverr.co/videos",
                    headers=headers,
                    params={
                        "query": query,
                        "urls": "true",
                        "page": 0,
                        "page_size": 20,
                        "filter": "is_premium:false",
                    },
                )
                if resp.status_code == 200:
                    hits = resp.json().get("hits") or []

            preferred_fresh: list[VideoCandidate] = []
            other_fresh: list[VideoCandidate] = []
            fallback: list[VideoCandidate] = []
            for hit in hits:
                if hit.get("is_premium") is True:
                    continue
                dur = float(hit.get("duration") or 0)
                if dur < min_duration:
                    continue
                urls_obj = hit.get("urls") or {}
                mp4_url = str(urls_obj.get("mp4") or urls_obj.get("mp4_download") or "").strip()
                if not mp4_url:
                    continue
                hit_id = hit.get("id")
                canonical_id = (
                    f"coverr:{hit_id}"
                    if hit_id
                    else f"coverr:{hashlib.sha1(mp4_url.encode('utf-8')).hexdigest()[:12]}"
                )
                is_portrait = bool(hit.get("is_vertical")) or (
                    int(hit.get("max_height") or 0) > int(hit.get("max_width") or 0)
                )
                tags_list = hit.get("tags") or []
                cand = VideoCandidate(
                    video_id=canonical_id,
                    source="coverr_video",
                    url=mp4_url,
                    is_portrait=is_portrait,
                    title=str(hit.get("title") or "").strip(),
                    description=str(hit.get("description") or "").strip()[:180],
                    tags=", ".join(str(t) for t in tags_list[:12]),
                    duration_sec=dur,
                    query=query,
                    thumbnail_url=str(hit.get("thumbnail") or "").strip(),
                )
                if canonical_id in blocked:
                    fallback.append(cand)
                elif (orientation == "portrait" and is_portrait) or (
                    orientation == "landscape" and not is_portrait
                ):
                    preferred_fresh.append(cand)
                else:
                    other_fresh.append(cand)

            random.shuffle(preferred_fresh)
            random.shuffle(other_fresh)
            random.shuffle(fallback)
            combined = [*preferred_fresh, *other_fresh]
            if len(combined) < limit:
                combined.extend(fallback)
            return combined[:limit]
    except Exception as exc:
        logger.warning("Coverr URL search failed (%s)", exc)
    return []


def fetch_pixabay_vertical_video(
    settings: Settings,
    query: str,
    output_path: Path,
    *,
    min_duration: int = 5,
) -> Path | None:
    """Fetch a free HD B-roll clip from Pixabay Videos API."""
    for url in fetch_pixabay_video_urls(settings, query, min_duration=min_duration, limit=6):
        saved = _download_video_url(url, output_path)
        if saved:
            return saved
    return None


def _plan_visual_queries_with_ai(
    settings: Settings,
    *,
    quote_text: str,
    pillar: Pillar,
    visual_prompt: str,
    audio_mood: str,
    primary_query: str,
    count: int = 3,
) -> list[str]:
    """Stage 1 AI Visual Director: plan distinct progression-ordered stock-video search queries."""
    if not (settings.has_gemini and quote_text.strip()):
        return []
    target_n = max(3, int(count))
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        prompt = f"""
You are the Visual Director for an aesthetic Instagram quote Reel ({pillar}).
Plan {target_n} DISTINCT 2-3 word English stock-video search queries (used on Coverr and Pixabay) that visually tell the emotional progression of this exact quote and soundtrack.

Quote on screen: "{quote_text.strip()}"
Soundtrack mood: {audio_mood or PILLAR_CONFIG[pillar]['audio_mood']}
Scene concept: {visual_prompt[:200]}
Initial keyword hint: {primary_query or 'none'}

Rules:
- Clip 1 sets the opening emotional atmosphere, Clip 2 deepens the feeling, Clip 3 gives a poetic closing breath.
- Return {target_n} DIFFERENT visual environments/lighting (never 3 variations of the same word).
- Use concrete, filmable stock-video terms (2-3 words max per query), e.g. "rain night window", "train window dusk", "bonfire night embers", "city lights rain", "ocean waves sunset", "empty highway night", "foggy pine road", "rooftop sunset clouds", "coffee shop rain", "dark clouds twilight".
- NEVER include words like text, quote, typography, talking, or watermark.
- DO NOT default to "mountain" unless the quote itself is explicitly about mountains, hills, or escaping to nature.
"""
        resp = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VisualScenePlan,
                temperature=0.55,
            ),
        )
        plan = VisualScenePlan.model_validate_json(resp.text)
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw_q in plan.queries:
            q = " ".join(str(raw_q).strip().split())
            words = q.split()
            if 1 <= len(words) <= 4 and 3 <= len(q) <= 40:
                key = q.lower()
                if key not in seen:
                    seen.add(key)
                    cleaned.append(q)
            if len(cleaned) >= 4:
                break
        if cleaned:
            logger.info("AI Visual Director planned queries (%s): %s", pillar, cleaned)
        return cleaned
    except Exception as exc:
        logger.debug("AI Visual Director skipped (%s)", exc)
        return []


def plan_image_prompts_with_ai(
    settings: Settings,
    *,
    quote_text: str,
    pillar: Pillar,
    visual_prompt: str = "",
    audio_mood: str = "",
    count: int = 1,
) -> list[str]:
    """Image Prompt Director subagent: read the quote/lyrics and write one precise text-to-image prompt per scene.

    Returns `count` final prompts (style anchor already merged in), or `[]` if the director is unavailable
    so callers can fall back to the generic pillar prompt.
    """
    if not (settings.has_gemini and quote_text.strip()):
        return []
    target_n = max(1, min(6, int(count)))
    pillar_tone = PILLAR_CONFIG[pillar]["visual_tone"] if pillar in PILLAR_CONFIG else ""
    prompt = f"""
You are the Emotion-Aware Image Prompt Director for an Instagram Reel. You do NOT draw — you deeply understand the exact meaning and emotion of the quote or song lyrics (Hindi, Hinglish, Punjabi, Urdu, or English) and write the exact user prompt for a text-to-image model (FLUX / Imagen / Gemini Image).

QUOTE / SONG LYRICS shown in the Reel (ABSOLUTE SOURCE OF TRUTH):
\"\"\"{quote_text.strip()[:900]}\"\"\"
Category: {pillar} | Song / mood: {audio_mood or PILLAR_CONFIG.get(pillar, {}).get('audio_mood', '')}
Low-priority fallback hint (IGNORE if the lyrics/quote already tell you what to show): {visual_prompt[:140]} | {pillar_tone[:120]}

STEP 1 — READ & FEEL THE LYRICS/QUOTE FIRST:
- Translate any Hindi / Hinglish / Punjabi / Urdu words accurately into their true emotional and literal meaning:
  * "maa / maaye / maaye meriya / ammi / mother" -> warm, deep love for a MOTHER (mother and child together).
  * "papa / baapu / pita / father" -> love/respect for a FATHER (father and child together).
  * "dost / yaar / bachpan" -> close FRIENDS or childhood togetherness.
  * "pyaar / ishq / mohabbat / tu hi / sahiba / saath" -> romantic COUPLE love.
  * "dard / dil toota / chod ke / bewafa / akela / tanha / rona / yaad / heartbreak / betrayal / sad" -> deep SADNESS, HEARTBREAK, or LONELINESS (a visibly heartbroken lone person).
  * "safar / pahad / mountains / highway / train / samundar / ocean / sukoon / peace / travel" -> the EXACT journey or scenery mentioned (e.g. dramatic mountains if about mountains, open highway/train if about travel, calm ocean/forest if about peace).
- Fill `detected_emotion`, `literal_meaning`, and `mandatory_subject` for each of the {target_n} scene(s).

STEP 2 — MANDATORY HERO SUBJECT RULES (NEVER BREAK THESE):
- MOTHER / PARENTS / FAMILY LYRICS: `mandatory_subject` and `image_prompt` MUST prominently show BOTH the parent and child together in a natural, anatomically clear medium-wide pose (e.g. "An Indian mother in a cream cotton saree walking beside her young child holding hands on a sunlit village path", or "An Indian mother sitting beside her child on a sunlit veranda, both smiling warmly"). Prefer clean side-by-side / walking-hand-in-hand / medium-wide candid shots instead of tightly tangled close-up hugs (which cause merged arms). NEVER replace them with an empty room, empty chair, or tea cup!
- SAD / HEARTBREAK / BETRAYAL / LONELY LYRICS: `mandatory_subject` and `image_prompt` MUST prominently show a visibly heartbroken, sad, broken lone person expressing that emotion (e.g. "A heartbroken young person sitting alone on rain-soaked steps at night, head bowed, cold blue streetlamp reflections" or "A sad lonely man standing by a rainy window at dusk, shoulders slumped, eyes cast down"). NEVER replace the broken person with an empty chair, coffee mug, or generic landscape!
- ROMANTIC LOVE / FRIENDSHIP LYRICS: MUST prominently show a loving couple or close friends together in a clean natural candid pose (walking hand-in-hand at golden hour, sitting side-by-side watching sunset, laughing together).
- TRAVEL / MOUNTAINS / NATURE / MOTIVATION: MUST show the exact place or action mentioned (e.g. towering misty Himalayan mountains / winding mountain pass if about mountains; lone determined traveler standing on a cliff at sunrise for motivation/comeback).
- STRICT ANTI-CLICHÉ & ANTI-PLASTIC BAN: NEVER generate generic filler objects (empty chair, empty coffee cup, empty living room, random waterfall) when the quote/lyrics is about people, family, love, or heartbreak. Always describe natural candid documentary 35mm photography with authentic real-world textures (NEVER glossy/CGI/plastic AI look).

STEP 3 — WRITE A CRISP FLUX-OPTIMIZED `image_prompt` (35–55 WORDS MAX):
- Put `mandatory_subject` in the VERY FIRST 12 WORDS so the image model renders the exact hero subject unmistakably (FLUX prioritizes the opening tokens).
- When depicting two people (like mother and child), explicitly keep BOTH people clearly separated side-by-side in natural medium or full-body framing (e.g. "An Indian mother in a soft cream saree walking hand-in-hand with her young daughter on a sunlit country path") — NEVER write tightly entangled close-up hugs or vague overlapping silhouettes.
- Include setting, emotion-matched lighting & colour palette (warm golden glow for mother/love; cold blue rain & deep shadows for heartbreak; crisp alpine sunrise for mountains/travel; warm dawn rim-light for motivation).
- Place the subject naturally in the lower two-thirds so the upper sky/background stays calm for text.
- Do NOT write "vertical 9:16", "no text", "no watermarks", or repeat camera words inside `image_prompt` (those are added automatically).
- Keep `style_anchor` ultra-short (<= 10 words, e.g. "warm golden hour 35mm film light, shallow bokeh").
- If {target_n} > 1, progress the story across scenes with distinct angles/moments while keeping the exact same hero subject & emotion.
"""
    model_candidates: list[str] = []
    for m in (settings.gemini_text_model, settings.gemini_utility_model):
        if m and m not in model_candidates:
            model_candidates.append(m)
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in model_candidates:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ImagePromptPlan,
                    temperature=0.3,
                ),
            )
            plan = ImagePromptPlan.model_validate_json(resp.text)
        except Exception as exc:
            logger.warning("Image Prompt Director failed on %s: %s", model_name, exc)
            continue

        anchor = " ".join(plan.style_anchor.split()).strip().rstrip(".")
        prompts: list[str] = []
        for scene in plan.scenes:
            body = " ".join(str(scene.image_prompt).split()).strip().rstrip(".")
            if len(body.split()) < 8:
                continue
            merged = f"{body}. {anchor}" if anchor else body
            prompts.append(merged)
            logger.info(
                "Image Prompt Director scene %d (%s | emotion=%r | subject=%r): line=%r -> %s",
                len(prompts),
                pillar,
                scene.detected_emotion[:40],
                scene.mandatory_subject[:50],
                scene.source_line[:50],
                body[:140],
            )
            if len(prompts) >= target_n:
                break
        if not prompts:
            continue
        # Pad (rare) by cycling so every requested image still gets a text-matched prompt.
        while len(prompts) < target_n:
            prompts.append(prompts[len(prompts) % len(prompts)])
        return prompts
    return []


def _curate_video_candidates_with_ai(
    settings: Settings,
    candidates: list[VideoCandidate],
    *,
    count: int,
    quote_text: str,
    pillar: Pillar,
    visual_prompt: str,
    audio_mood: str,
    orientation: str,
) -> list[VideoCandidate]:
    """Stage 2 AI Visual Curator: pick the most quote-matched, visually diverse clips in playback order."""
    if not (settings.has_gemini and quote_text.strip()) or len(candidates) <= count:
        return candidates
    shortlist = candidates[:18]
    want_n = min(len(shortlist), max(1, count) + 2)
    lines = [
        (
            f"[{idx}] src={c.source} | orient={'portrait' if c.is_portrait else 'landscape'} "
            f"| dur={c.duration_sec:.0f}s | q={c.query!r} | title={c.title[:80]!r} "
            f"| tags={c.tags[:110]!r} | desc={c.description[:120]!r}"
        )
        for idx, c in enumerate(shortlist)
    ]
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        prompt = f"""
You are the Film Editor selecting the exact {count} background video clips (+ backup indices) for an Instagram quote Reel ({pillar}).
Return {want_n} zero-based indices from the candidate list below in exact playback order (Clip 1 -> Clip 2 -> Clip 3, then backups).

Quote on screen: "{quote_text.strip()}"
Soundtrack mood: {audio_mood or PILLAR_CONFIG[pillar]['audio_mood']}
Target atmosphere: {visual_prompt[:200]}
Preferred orientation: {orientation}

Available unused stock clips (from Coverr & Pixabay):
{chr(10).join(lines)}

Strict selection rules:
1. Pick clips whose title, tags, and description genuinely match THIS quote's emotion and visual poetry.
2. Ensure strong scene variety across the first {count} clips (different subjects/shots, not repetitive angles of the exact same clip).
3. Reject corporate offices, business meetings, people smiling at laptops, cartoons/3D animations, gym workouts, food ads, or bright harsh daytime stock clichés.
4. Blend Coverr and Pixabay naturally whenever both offer strong cinematic mood; prefer `{orientation}` framing when quality is equal, though crisp 16:9 Coverr/Pixabay shots also look cinematic when cropped.
"""
        resp = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VisualClipSelection,
                temperature=0.25,
            ),
        )
        sel = VisualClipSelection.model_validate_json(resp.text)
        reordered: list[VideoCandidate] = []
        seen_idx: set[int] = set()
        for idx in sel.selected_indices:
            if 0 <= idx < len(shortlist) and idx not in seen_idx:
                seen_idx.add(idx)
                reordered.append(shortlist[idx])
        if not reordered:
            return candidates
        for idx, cand in enumerate(candidates):
            if idx >= len(shortlist) or idx not in seen_idx:
                reordered.append(cand)
        logger.info(
            "AI Visual Curator selected %s | reason=%s",
            [c.video_id for c in reordered[:count]],
            sel.reasoning[:160],
        )
        return reordered
    except Exception as exc:
        logger.debug("AI Visual Curator skipped (%s)", exc)
        return candidates


def fetch_multiple_broll_videos(
    settings: Settings,
    queries: list[str],
    out_dir: Path,
    *,
    count: int = 3,
    pillar: Pillar = "emotional",
    provider: str = "mix",
    orientation: str = "portrait",
    exclude_video_ids: set[str] | None = None,
    quote_text: str = "",
    visual_prompt: str = "",
    audio_mood: str = "",
) -> tuple[list[Path], str, list[str]]:
    """Gather up to `count` distinct, AI-curated, non-repeating HD B-roll clips across `queries`."""
    blocked = set(exclude_video_ids or ())
    local_clips = _find_local_broll_videos(settings, pillar, limit=count, exclude_ids=blocked)
    if len(local_clips) >= count:
        selected_local = local_clips[:count]
        return selected_local, "local_video", [f"local:{p.name}" for p in selected_local]

    per_query_pools: list[list[VideoCandidate]] = []
    for q in queries:
        px_cands: list[VideoCandidate] = []
        cv_cands: list[VideoCandidate] = []
        pb_cands: list[VideoCandidate] = []
        if provider in {"pexels_video", "mix"} and settings.has_pexels:
            px_cands = fetch_pexels_video_candidates(
                settings, q, min_duration=4, orientation=orientation, limit=5, exclude_ids=blocked
            )
        if provider in {"coverr_video", "mix"} and settings.has_coverr:
            cv_cands = fetch_coverr_video_candidates(
                settings, q, min_duration=4, orientation=orientation, limit=5, exclude_ids=blocked
            )
        if provider in {"pixabay_video", "mix"} and settings.has_pixabay:
            pb_cands = fetch_pixabay_video_candidates(
                settings, q, min_duration=4, orientation=orientation, limit=5, exclude_ids=blocked
            )

        q_pool: list[VideoCandidate] = []
        max_len = max(len(px_cands), len(cv_cands), len(pb_cands), 0)
        for idx in range(max_len):
            for plist in (px_cands, cv_cands, pb_cands):
                if idx < len(plist):
                    q_pool.append(plist[idx])
        if q_pool:
            per_query_pools.append(q_pool)

    # Round-robin across queries: pick 1st clip from query A, 1st from query B, 1st from query C, then 2nd round
    seen_ids: set[str] = {f"local:{p.name}" for p in local_clips}
    seen_urls: set[str] = set()
    fresh_ordered: list[VideoCandidate] = []
    fallback_ordered: list[VideoCandidate] = []
    max_rounds = max((len(p) for p in per_query_pools), default=0)
    for round_idx in range(max_rounds):
        for q_pool in per_query_pools:
            if round_idx >= len(q_pool):
                continue
            cand = q_pool[round_idx]
            if cand.video_id in seen_ids or cand.url in seen_urls:
                continue
            seen_ids.add(cand.video_id)
            seen_urls.add(cand.url)
            if cand.video_id in blocked:
                fallback_ordered.append(cand)
            else:
                fresh_ordered.append(cand)

    remaining_needed = max(0, count - len(local_clips))
    if len(fresh_ordered) > remaining_needed and quote_text.strip() and settings.has_gemini:
        fresh_ordered = _curate_video_candidates_with_ai(
            settings,
            fresh_ordered,
            count=max(1, remaining_needed),
            quote_text=quote_text,
            pillar=pillar,
            visual_prompt=visual_prompt,
            audio_mood=audio_mood,
            orientation=orientation,
        )

    downloaded: list[Path] = list(local_clips)
    sources_used: list[str] = ["local_video"] * len(local_clips)
    clip_ids_used: list[str] = [f"local:{p.name}" for p in local_clips]
    out_dir.mkdir(parents=True, exist_ok=True)
    for cand in [*fresh_ordered, *fallback_ordered]:
        if len(downloaded) >= count:
            break
        clip_path = out_dir / f"broll_{len(downloaded)}.mp4"
        saved = _download_video_url(cand.url, clip_path)
        if saved:
            downloaded.append(saved)
            sources_used.append(cand.source)
            clip_ids_used.append(cand.video_id)

    if not downloaded:
        return [], "", []
    primary_source = sources_used[0] if len(set(sources_used)) == 1 else "+".join(sorted(set(sources_used)))
    return downloaded, primary_source, clip_ids_used


_PILLAR_BROLL_QUERIES: dict[Pillar, list[str]] = {
    "motivational": [
        "lonely road dawn",
        "city skyline sunrise",
        "ocean cliffs sunrise",
        "runner silhouette dawn",
        "foggy bridge morning",
        "misty mountains sunrise",
        "night city highway",
        "golden horizon clouds",
    ],
    "emotional": [
        "rain night window",
        "foggy pine forest road",
        "rainy street lights night",
        "train window evening",
        "calm ocean twilight",
        "autumn leaves wind",
        "empty bench park dusk",
        "warm coffee rain window",
    ],
    "heartbreak": [
        "rain night street",
        "bonfire night embers",
        "dark ocean waves night",
        "empty highway twilight",
        "wet asphalt neon lights",
        "lonely railway tracks dusk",
        "candle flame dark room",
        "storm clouds dark sky",
    ],
    "nostalgia": [
        "train window sunset",
        "golden hour park trees",
        "evening street lights warm",
        "sunset beach silhouette",
        "old bridge golden hour",
        "foggy valley morning",
        "warm clouds twilight",
        "bicycle road sunset",
    ],
    "travel": [
        "winding coastal road",
        "train window valley",
        "river valley forest aerial",
        "desert highway sunset",
        "ocean cliffs dusk",
        "misty pine road",
        "mountain pass clouds",
        "open road golden hour",
    ],
    "love": [
        "golden hour sunset sky",
        "warm evening beach waves",
        "candlelight rain window",
        "sunset silhouette horizon",
        "starry night sky clouds",
        "soft fairy lights bokeh",
        "twilight lake reflection",
        "warm sunset clouds",
    ],
    "betrayal": [
        "dark highway night drive",
        "foggy forest dark",
        "night rain bokeh street",
        "stormy sea twilight",
        "empty subway night",
        "dark city lights rain",
        "shadow alley streetlights",
        "midnight clouds moon",
    ],
    "relatable": [
        "train window evening",
        "rainy cafe window night",
        "night bonfire embers",
        "highway headlights dusk",
        "calm ocean sunset waves",
        "foggy pine forest road",
        "rooftop sunset clouds",
        "peaceful river valley",
        "misty mountain clouds",
    ],
    "sarcasm": [
        "neon street night rain",
        "train window evening",
        "calm ocean sunset waves",
        "dark clouds dramatic sky",
        "empty highway night lights",
        "moody city skyline",
        "rainy cafe window night",
        "twilight mountains fog",
    ],
    "peace": [
        "misty mountain waterfall",
        "golden sunset ocean waves",
        "sunlit green valley fog",
        "calm forest lake reflection",
        "sunlight through green trees",
        "peaceful morning meadow",
        "rooftop golden sunset clouds",
        "calm river flowing forest",
    ],
    "lyrics": [
        "lush green mountain waterfall",
        "misty forest valley clouds",
        "golden hour lake sunset",
        "raindrops on green leaves",
        "scenic mountain road fog",
        "calm ocean waves sunset",
        "train window green valley",
        "sunlit clouds twilight sky",
    ],
}

_MULTI_IMAGE_ANGLES: tuple[str, ...] = (
    "opening wide atmospheric establishing shot",
    "intimate moody close-up lighting and texture",
    "serene twilight horizon reflection view",
    "soft cinematic dusk clouds stillness",
    "quiet silhouette negative space framing",
    "peaceful golden evening glow finale",
)


def _generate_multi_background_images(
    settings: Settings,
    prompt: str,
    out_dir: Path,
    *,
    count: int,
    pillar: Pillar,
    style_preset: StylePreset,
    db: Database | None,
    mock: bool,
    quote_text: str,
    audio_mood: str,
    provider: str,
    video_search_query: str = "",
) -> tuple[list[Path], str]:
    """Generate 1 to 6 distinct 9:16 portrait images matching the quote & mood."""
    target_n = max(1, min(6, int(count)))
    directed_prompts: list[str] = []
    if not mock and settings.has_gemini and quote_text.strip():
        directed_prompts = plan_image_prompts_with_ai(
            settings,
            quote_text=quote_text,
            pillar=pillar,
            visual_prompt=prompt,
            audio_mood=audio_mood,
            count=target_n,
        )
    scene_hints: list[str] = []
    if not directed_prompts and target_n > 1 and not mock and settings.has_gemini and quote_text.strip():
        scene_hints = _plan_visual_queries_with_ai(
            settings,
            quote_text=quote_text,
            pillar=pillar,
            visual_prompt=prompt,
            audio_mood=audio_mood,
            primary_query=video_search_query.strip(),
            count=target_n,
        )

    use_cf = not mock and provider in {"cloudflare_flux", "mix", "image"} and settings.has_cloudflare_ai
    paths: list[Path] = []
    sources: list[str] = []
    for idx in range(target_n):
        out_path = out_dir / ("background.png" if target_n == 1 else f"bg_img_{idx}.png")
        if idx < len(directed_prompts):
            scene_prompt = directed_prompts[idx]
        elif target_n == 1:
            scene_prompt = prompt
        elif idx < len(scene_hints):
            scene_prompt = f"{prompt.strip()}, scene focus: {scene_hints[idx]}"
        else:
            scene_prompt = f"{prompt.strip()}, {_MULTI_IMAGE_ANGLES[idx % len(_MULTI_IMAGE_ANGLES)]}"

        if mock:
            generate_mock_background(out_path, pillar=pillar, style_preset=style_preset, seed=101 + idx * 17)
            paths.append(out_path)
            sources.append("mock_procedural")
            continue

        if use_cf:
            cf_img = generate_cloudflare_flux_image(settings, scene_prompt, out_path, db=db)
            if cf_img:
                audit = _verify_generated_image_quality(
                    settings,
                    cf_img,
                    expected_prompt=scene_prompt,
                    quote_text=quote_text,
                )
                if audit is None or (
                    audit.passed
                    and not audit.has_anatomy_or_hand_defects
                    and audit.looks_like_real_photo
                    and audit.quality_score >= 7.0
                ):
                    paths.append(cf_img)
                    sources.append("cloudflare_flux")
                    continue
                logger.warning(
                    "Cloudflare FLUX image failed Vision QA (%s, score=%.1f); regenerating with Gemini Image (%s).",
                    audit.issue_summary,
                    audit.quality_score,
                    settings.gemini_image_fallback_model,
                )

        generate_background_image(
            settings,
            scene_prompt,
            out_path,
            pillar=pillar,
            style_preset=style_preset,
            mock=mock,
        )
        paths.append(out_path)
        sources.append(
            "mock_procedural"
            if not settings.has_gemini
            else ("imagen" if provider == "imagen" else "gemini_image")
        )

    unique_sources = list(dict.fromkeys(sources))
    return paths, "+".join(unique_sources) if unique_sources else "gemini_image"


def _fetch_broll_clips(
    settings: Settings,
    *,
    prompt: str,
    pillar: Pillar,
    out_dir: Path,
    db: Database | None,
    provider: str,
    video_search_query: str,
    count: int,
    orientation: str,
    quote_text: str,
    audio_mood: str,
) -> tuple[list[Path], str, list[str]]:
    fallback_queries = list(
        _PILLAR_BROLL_QUERIES.get(pillar, ["rainy cafe window night", "train window evening", "sunset sky"])
    )
    random.shuffle(fallback_queries)
    ai_queries = _plan_visual_queries_with_ai(
        settings,
        quote_text=quote_text,
        pillar=pillar,
        visual_prompt=prompt,
        audio_mood=audio_mood,
        primary_query=video_search_query.strip(),
        count=max(3, int(count)),
    )
    candidate_queries: list[str] = []
    seen_q_lower: set[str] = set()
    for raw_q in [*ai_queries, video_search_query.strip(), *fallback_queries]:
        q_clean = raw_q.strip()
        if q_clean and q_clean.lower() not in seen_q_lower:
            seen_q_lower.add(q_clean.lower())
            candidate_queries.append(q_clean)

    exclude_ids = (
        db.get_recent_video_ids(last_n_reels=settings.video_repeat_window_reels)
        if db is not None
        else set()
    )
    broll_provider = "mix" if provider in {"cloudflare_flux", "gemini_image", "imagen"} else provider
    return fetch_multiple_broll_videos(
        settings,
        candidate_queries[:4],
        out_dir,
        count=max(1, int(count)),
        pillar=pillar,
        provider=broll_provider,
        orientation=orientation,
        exclude_video_ids=exclude_ids,
        quote_text=quote_text,
        visual_prompt=prompt,
        audio_mood=audio_mood,
    )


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
    clip_count: int = 1,
    orientation: str = "portrait",
    quote_text: str = "",
    audio_mood: str = "",
    bg_mode: Literal["video", "image", "mix"] | None = None,
) -> VisualAsset:
    """Acquire 1+ moving video(s), 1+ static image(s), or an interleaved video+image mix."""
    out_dir.mkdir(parents=True, exist_ok=True)
    provider = visual_provider_override or settings.visual_provider
    has_video_api = settings.has_pexels or settings.has_pixabay or settings.has_coverr
    requested_count = max(1, min(6, int(clip_count)))

    if bg_mode == "image":
        imgs, img_src = _generate_multi_background_images(
            settings,
            prompt,
            out_dir,
            count=requested_count,
            pillar=pillar,
            style_preset=style_preset,
            db=db,
            mock=mock,
            quote_text=quote_text,
            audio_mood=audio_mood,
            provider=provider,
            video_search_query=video_search_query,
        )
        return VisualAsset(
            kind="image",
            path=imgs[0],
            source=img_src,
            clip_paths=tuple(imgs),
        )

    if bg_mode == "mix":
        if requested_count >= 2 and (not mock) and has_video_api:
            n_videos = (requested_count + 1) // 2
            n_images = requested_count - n_videos
            clips, vid_src, clip_ids = _fetch_broll_clips(
                settings,
                prompt=prompt,
                pillar=pillar,
                out_dir=out_dir,
                db=db,
                provider=provider,
                video_search_query=video_search_query,
                count=n_videos,
                orientation=orientation,
                quote_text=quote_text,
                audio_mood=audio_mood,
            )
            need_imgs = max(n_images, requested_count - len(clips))
            imgs, img_src = _generate_multi_background_images(
                settings,
                prompt,
                out_dir,
                count=need_imgs,
                pillar=pillar,
                style_preset=style_preset,
                db=db,
                mock=mock,
                quote_text=quote_text,
                audio_mood=audio_mood,
                provider=provider,
                video_search_query=video_search_query,
            )
            interleaved: list[Path] = []
            max_len = max(len(clips), len(imgs))
            for idx in range(max_len):
                if idx < len(clips):
                    interleaved.append(clips[idx])
                if idx < len(imgs):
                    interleaved.append(imgs[idx])
            interleaved = interleaved[:requested_count]
            has_vid = any(p in clips for p in interleaved)
            has_img = any(p in imgs for p in interleaved)
            if has_vid and has_img:
                return VisualAsset(
                    kind="mix",
                    path=interleaved[0],
                    source=f"{vid_src}+{img_src}",
                    clip_paths=tuple(interleaved),
                    clip_ids=tuple(clip_ids),
                )
            if clips:
                return VisualAsset(
                    kind="video",
                    path=clips[0],
                    source=vid_src or "pixabay_video",
                    clip_paths=tuple(clips),
                    clip_ids=tuple(clip_ids),
                )
            return VisualAsset(
                kind="image",
                path=imgs[0],
                source=img_src,
                clip_paths=tuple(imgs),
            )
        if requested_count == 1 and (not mock) and has_video_api:
            clips, vid_src, clip_ids = _fetch_broll_clips(
                settings,
                prompt=prompt,
                pillar=pillar,
                out_dir=out_dir,
                db=db,
                provider=provider,
                video_search_query=video_search_query,
                count=1,
                orientation=orientation,
                quote_text=quote_text,
                audio_mood=audio_mood,
            )
            if clips:
                return VisualAsset(
                    kind="video",
                    path=clips[0],
                    source=vid_src or "pixabay_video",
                    clip_paths=tuple(clips),
                    clip_ids=tuple(clip_ids),
                )
        imgs, img_src = _generate_multi_background_images(
            settings,
            prompt,
            out_dir,
            count=requested_count,
            pillar=pillar,
            style_preset=style_preset,
            db=db,
            mock=mock,
            quote_text=quote_text,
            audio_mood=audio_mood,
            provider=provider,
            video_search_query=video_search_query,
        )
        return VisualAsset(
            kind="image",
            path=imgs[0],
            source=img_src,
            clip_paths=tuple(imgs),
        )

    want_video = (
        not mock
        and (
            bg_mode == "video"
            or provider in {"pixabay_video", "pexels_video", "coverr_video"}
            or (provider == "mix" and (has_video_api or requested_count > 1))
        )
    )

    if want_video:
        clips, src, clip_ids = _fetch_broll_clips(
            settings,
            prompt=prompt,
            pillar=pillar,
            out_dir=out_dir,
            db=db,
            provider=provider,
            video_search_query=video_search_query,
            count=requested_count,
            orientation=orientation,
            quote_text=quote_text,
            audio_mood=audio_mood,
        )
        if clips:
            return VisualAsset(
                kind="video",
                path=clips[0],
                source=src or "pixabay_video",
                clip_paths=tuple(clips),
                clip_ids=tuple(clip_ids),
            )

    img_count = requested_count if bg_mode == "video" else 1
    imgs, img_src = _generate_multi_background_images(
        settings,
        prompt,
        out_dir,
        count=img_count,
        pillar=pillar,
        style_preset=style_preset,
        db=db,
        mock=mock,
        quote_text=quote_text,
        audio_mood=audio_mood,
        provider=provider,
        video_search_query=video_search_query,
    )
    return VisualAsset(
        kind="image",
        path=imgs[0],
        source=img_src,
        clip_paths=(tuple(imgs) if img_count > 1 else ()),
    )
