"""YouTube Data API v3 uploader (resumable upload, Shorts auto-detect, thumbnail, OAuth helper)."""

from __future__ import annotations

import logging
import mimetypes
import urllib.parse
import webbrowser
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Sequence

import httpx
from PIL import Image

from insta_agent.config import Settings
from insta_agent.studio.media_analysts import probe_media_ffmpeg

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
UPLOAD_INIT_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
THUMBNAIL_SET_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB resumable chunks (multiple of 256 KB)


@dataclass(frozen=True)
class YouTubeUploadResult:
    video_id: str
    url: str
    is_short: bool
    title: str
    privacy_status: str
    category_id: str
    thumbnail_uploaded: bool = False


def refresh_youtube_access_token(settings: Settings) -> str:
    """Exchange YOUTUBE_REFRESH_TOKEN for a short-lived Google OAuth Bearer access token."""
    if not settings.has_youtube:
        raise RuntimeError(
            "YouTube credentials missing. Set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN."
        )
    resp = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": settings.youtube_refresh_token.strip(),
            "client_id": settings.youtube_client_id.strip(),
            "client_secret": settings.youtube_client_secret.strip(),
        },
        timeout=25.0,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"YouTube OAuth token refresh failed ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    token = str(data.get("access_token") or "").strip()
    if not token:
        raise RuntimeError("YouTube OAuth token response missing access_token.")
    return token


def get_authenticated_channel_info(access_token: str) -> dict[str, str]:
    """Fetch the authenticated YouTube channel's ID and title."""
    resp = httpx.get(
        CHANNELS_URL,
        headers={"Authorization": f"Bearer {access_token}"},
        params={"part": "snippet", "mine": "true"},
        timeout=20.0,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"YouTube channel lookup failed ({resp.status_code}): {resp.text[:250]}")
    items = resp.json().get("items") or []
    if not items:
        return {"channel_id": "", "channel_title": "Unknown Channel"}
    it = items[0]
    return {
        "channel_id": str(it.get("id") or ""),
        "channel_title": str((it.get("snippet") or {}).get("title") or "Unknown Channel"),
    }


def detect_is_youtube_short(video_path: Path) -> tuple[bool, int, int, float]:
    """Return `(is_short, width, height, duration_sec)` using vertical aspect + <= 180s heuristic."""
    pr = probe_media_ffmpeg(video_path)
    w = int(pr.get("width") or 0)
    h = int(pr.get("height") or 0)
    dur = float(pr.get("duration_sec") or 0.0)
    rot = int(pr.get("rotation_deg") or 0) % 360
    if rot in (90, 270):
        w, h = h, w
    is_short = (h > w > 0) and (0.0 < dur <= 180.0)
    return is_short, w, h, dur


def sanitize_youtube_tags(
    tags: Sequence[str],
    *,
    max_total_chars: int = 450,
    max_tags: int = 30,
) -> list[str]:
    """Clean, deduplicate, and enforce YouTube's 500-char tag budget (counting multi-word quote overhead)."""
    import re

    out: list[str] = []
    seen: set[str] = set()
    total = 0
    for raw in tags:
        txt = str(raw or "")
        # Strip non-BMP symbols/emojis and forbidden/problematic punctuation
        txt = "".join(ch for ch in txt if ord(ch) <= 0xFFFF and (ord(ch) >= 32 or ch == " "))
        txt = re.sub(r'[<>"#,;\r\n\t]+', " ", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        if len(txt) < 2 or len(txt) > 60:
            continue
        low = txt.lower()
        if low in seen:
            continue
        # YouTube quotes multi-word tags internally (`"foo bar"` -> +2 chars) and joins with commas (+1 char)
        cost = len(txt) + (2 if " " in txt else 0) + (1 if out else 0)
        if total + cost > max_total_chars or len(out) >= max_tags:
            continue
        seen.add(low)
        out.append(txt)
        total += cost
    return out


def _ultra_clean_fallback_tags(tags: Sequence[str], *, max_tags: int = 12, max_total_chars: int = 260) -> list[str]:
    """Strict ASCII-alphanumeric fallback tag list used if YouTube ever rejects tags with `invalidTags`."""
    import re

    cleaned: list[str] = []
    for raw in tags:
        ascii_only = re.sub(r"[^A-Za-z0-9 ]+", " ", str(raw or ""))
        ascii_only = re.sub(r"\s+", " ", ascii_only).strip()
        if len(ascii_only) >= 2:
            cleaned.append(ascii_only)
    return sanitize_youtube_tags(cleaned, max_total_chars=max_total_chars, max_tags=max_tags)


def prepare_thumbnail_under_2mb(thumb_path: Path, work_dir: Path) -> Path:
    """Ensure custom thumbnail is a valid JPEG/PNG <= 2 MB (YouTube API limit)."""
    if thumb_path.stat().st_size <= 2 * 1024 * 1024 and thumb_path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
        return thumb_path
    work_dir.mkdir(parents=True, exist_ok=True)
    out = work_dir / "yt_thumb_ready.jpg"
    with Image.open(thumb_path) as im:
        rgb = im.convert("RGB")
        if rgb.width > 1280 or rgb.height > 720:
            rgb.thumbnail((1280, 720), Image.Resampling.LANCZOS)
        for q in (90, 82, 72, 60):
            rgb.save(out, format="JPEG", quality=q, optimize=True)
            if out.stat().st_size <= 2 * 1024 * 1024:
                return out
    return out


def upload_youtube_thumbnail(access_token: str, video_id: str, thumb_path: Path, *, work_dir: Path) -> bool:
    """Upload custom thumbnail; returns False gracefully if channel isn't verified for thumbnails."""
    ready = prepare_thumbnail_under_2mb(thumb_path, work_dir)
    mime = "image/png" if ready.suffix.lower() == ".png" else "image/jpeg"
    resp = httpx.post(
        THUMBNAIL_SET_URL,
        params={"videoId": video_id, "uploadType": "media"},
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": mime},
        content=ready.read_bytes(),
        timeout=60.0,
    )
    if resp.status_code in (200, 201):
        return True
    logger.warning("YouTube thumbnail upload skipped/failed (%s): %s", resp.status_code, resp.text[:240])
    return False


def upload_youtube_video(
    settings: Settings,
    *,
    video_path: Path,
    title: str,
    description: str = "",
    tags: Sequence[str] = (),
    privacy_status: str = "public",
    category_id: str = "22",
    made_for_kids: bool = False,
    thumbnail_path: Path | None = None,
    is_short: bool | None = None,
    work_dir: Path | None = None,
) -> YouTubeUploadResult:
    """Upload a video to YouTube using resumable chunked transfer via YouTube Data API v3."""
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise FileNotFoundError(f"Video file not found or empty: {video_path}")

    detected_short, _w, _h, _dur = detect_is_youtube_short(video_path)
    final_is_short = detected_short if is_short is None else bool(is_short)

    clean_title = (title or video_path.stem).strip()
    clean_desc = (description or "").strip()
    if final_is_short and "#shorts" not in clean_title.lower() and "#shorts" not in clean_desc.lower():
        if len(clean_title) <= 92:
            clean_title = f"{clean_title} #Shorts"
        else:
            clean_desc = f"{clean_desc}\n\n#Shorts".strip()
    clean_title = clean_title[:100].strip()
    clean_desc = clean_desc[:5000].strip()
    clean_tags = sanitize_youtube_tags(tags)
    privacy = privacy_status.strip().lower()
    if privacy not in {"public", "unlisted", "private"}:
        privacy = settings.youtube_default_privacy

    access_token = refresh_youtube_access_token(settings)
    file_size = video_path.stat().st_size
    mime_type = mimetypes.guess_type(str(video_path))[0] or "video/mp4"

    body: dict[str, Any] = {
        "snippet": {
            "title": clean_title,
            "description": clean_desc,
            "tags": clean_tags,
            "categoryId": str(category_id or settings.youtube_default_category_id or "22"),
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": bool(made_for_kids),
        },
    }

    with httpx.Client(timeout=180.0) as client:
        init_headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": mime_type,
        }
        init_resp = client.post(
            UPLOAD_INIT_URL,
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers=init_headers,
            json=body,
        )
        if init_resp.status_code == 400 and "invalidTags" in init_resp.text:
            safe_tags = _ultra_clean_fallback_tags(clean_tags, max_tags=12, max_total_chars=260)
            logger.warning(
                "YouTube returned invalidTags for %d tags; retrying upload init with %d ultra-clean fallback tags.",
                len(clean_tags),
                len(safe_tags),
            )
            body["snippet"]["tags"] = safe_tags
            init_resp = client.post(
                UPLOAD_INIT_URL,
                params={"uploadType": "resumable", "part": "snippet,status"},
                headers=init_headers,
                json=body,
            )
        if init_resp.status_code not in (200, 201):
            raise RuntimeError(f"YouTube resumable upload init failed ({init_resp.status_code}): {init_resp.text[:300]}")
        upload_url = init_resp.headers.get("Location") or ""
        if not upload_url:
            raise RuntimeError("YouTube resumable upload response missing Location header.")

        video_id = ""
        with video_path.open("rb") as fh:
            offset = 0
            while offset < file_size:
                chunk = fh.read(CHUNK_SIZE)
                if not chunk:
                    break
                end_byte = offset + len(chunk) - 1
                headers = {
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end_byte}/{file_size}",
                    "Content-Type": mime_type,
                }
                put_resp = None
                for attempt in range(3):
                    try:
                        put_resp = client.put(upload_url, headers=headers, content=chunk)
                        if put_resp.status_code in (200, 201, 308):
                            break
                    except Exception as exc:
                        if attempt == 2:
                            raise RuntimeError(f"YouTube chunk upload failed at byte {offset}: {exc}") from exc
                if put_resp is None:
                    raise RuntimeError(f"YouTube chunk upload got no response at byte {offset}.")
                if put_resp.status_code in (200, 201):
                    video_id = str(put_resp.json().get("id") or "").strip()
                    break
                if put_resp.status_code == 308:
                    offset = end_byte + 1
                    continue
                raise RuntimeError(
                    f"YouTube upload chunk rejected ({put_resp.status_code}): {put_resp.text[:300]}"
                )

    if not video_id:
        raise RuntimeError("YouTube upload finished without returning a video ID.")

    thumb_ok = False
    if thumbnail_path and thumbnail_path.exists():
        thumb_ok = upload_youtube_thumbnail(
            access_token,
            video_id,
            thumbnail_path,
            work_dir=work_dir or video_path.parent,
        )

    url = f"https://youtube.com/shorts/{video_id}" if final_is_short else f"https://youtu.be/{video_id}"
    return YouTubeUploadResult(
        video_id=video_id,
        url=url,
        is_short=final_is_short,
        title=clean_title,
        privacy_status=privacy,
        category_id=str(category_id or "22"),
        thumbnail_uploaded=thumb_ok,
    )


def fetch_related_youtube_video_tags(
    settings: Settings,
    query: str,
    *,
    max_results: int = 10,
    region_code: str = "IN",
) -> dict[str, Any]:
    """Search top-viewed related YouTube videos and mine their proven tags & hashtags."""
    import collections
    import re

    clean_q = (query or "").strip()
    if not clean_q or not settings.has_youtube:
        return {"query": clean_q, "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []}

    try:
        access_token = refresh_youtube_access_token(settings)
        headers = {"Authorization": f"Bearer {access_token}"}
        with httpx.Client(timeout=20.0) as client:
            sr = client.get(
                SEARCH_URL,
                params={
                    "part": "snippet",
                    "q": clean_q,
                    "type": "video",
                    "order": "viewCount",
                    "maxResults": max(1, min(15, int(max_results))),
                    "regionCode": region_code,
                },
                headers=headers,
            )
            if sr.status_code != 200:
                logger.warning("YouTube related search failed (%s): %s", sr.status_code, sr.text[:200])
                return {"query": clean_q, "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []}
            vids = [
                str(it["id"]["videoId"])
                for it in (sr.json().get("items") or [])
                if isinstance(it.get("id"), dict) and it["id"].get("videoId")
            ]
            if not vids:
                return {"query": clean_q, "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []}

            vr = client.get(
                VIDEOS_URL,
                params={"part": "snippet,statistics", "id": ",".join(vids)},
                headers=headers,
            )
            if vr.status_code != 200:
                logger.warning("YouTube videos.list failed (%s): %s", vr.status_code, vr.text[:200])
                return {"query": clean_q, "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []}

            tag_counts: collections.Counter[str] = collections.Counter()
            ht_counts: collections.Counter[str] = collections.Counter()
            top_titles: list[str] = []
            items = vr.json().get("items") or []
            for v in items:
                sn = v.get("snippet") or {}
                t_str = str(sn.get("title") or "").strip()
                if t_str:
                    top_titles.append(t_str)
                for raw_t in sn.get("tags") or []:
                    clean_t = str(raw_t or "").strip().lower()
                    if 2 <= len(clean_t) <= 40:
                        tag_counts[clean_t] += 1
                combined = f"{t_str} {sn.get('description') or ''}"
                seen_in_vid: set[str] = set()
                for ht in re.findall(r"#([A-Za-z0-9_]{2,32})", combined):
                    low = ht.lower()
                    if low not in seen_in_vid:
                        seen_in_vid.add(low)
                        ht_counts[low] += 1

            return {
                "query": clean_q,
                "sample_count": len(items),
                "top_tags": tag_counts.most_common(30),
                "top_hashtags": ht_counts.most_common(25),
                "top_titles": top_titles[:8],
            }
    except Exception as exc:
        logger.warning("YouTube related-video tag lookup failed for %r: %s", clean_q, exc)
        return {"query": clean_q, "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []}


def update_youtube_video_metadata(
    settings: Settings,
    *,
    video_id: str,
    title: str,
    description: str,
    tags: Sequence[str],
    category_id: str = "22",
) -> dict[str, Any]:
    """Update an existing YouTube video's title, description, tags, and category via videos.update."""
    access_token = refresh_youtube_access_token(settings)
    clean_title = (title or "").strip()[:100].strip()
    clean_desc = (description or "").strip()[:5000].strip()
    clean_tags = sanitize_youtube_tags(tags)
    body = {
        "id": video_id.strip(),
        "snippet": {
            "title": clean_title,
            "description": clean_desc,
            "tags": clean_tags,
            "categoryId": str(category_id or settings.youtube_default_category_id or "22"),
        },
    }
    resp = httpx.put(
        VIDEOS_URL,
        params={"part": "snippet"},
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        json=body,
        timeout=25.0,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"YouTube metadata update failed ({resp.status_code}): {resp.text[:300]}")
    sn = (resp.json().get("snippet") or {})
    return {
        "video_id": video_id.strip(),
        "title": sn.get("title") or clean_title,
        "tags": sn.get("tags") or clean_tags,
        "category_id": sn.get("categoryId") or category_id,
    }


def run_interactive_youtube_oauth(client_id: str, client_secret: str, *, open_browser: bool = True) -> dict[str, str]:
    """Run one-time local browser OAuth consent flow to obtain a permanent YOUTUBE_REFRESH_TOKEN."""
    captured: dict[str, str] = {}

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if "code" in qs:
                captured["code"] = qs["code"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h2>YouTube connected! You can close this browser tab and return to terminal.</h2>")
            else:
                captured["error"] = qs.get("error", ["unknown"])[0]
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"<h2>OAuth failed or cancelled.</h2>")

        def log_message(self, fmt: str, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}"
    params = {
        "client_id": client_id.strip(),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
    print(f"\nOpen this URL to authorize your YouTube channel:\n{url}\n")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    server.handle_request()
    server.server_close()
    if "code" not in captured:
        raise RuntimeError(f"YouTube OAuth failed: {captured.get('error', 'no authorization code received')}")

    tok_resp = httpx.post(
        TOKEN_URL,
        data={
            "code": captured["code"],
            "client_id": client_id.strip(),
            "client_secret": client_secret.strip(),
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=25.0,
    )
    if tok_resp.status_code != 200:
        raise RuntimeError(f"Token exchange failed ({tok_resp.status_code}): {tok_resp.text[:300]}")
    tok_json = tok_resp.json()
    refresh_token = str(tok_json.get("refresh_token") or "").strip()
    access_token = str(tok_json.get("access_token") or "").strip()
    if not refresh_token:
        raise RuntimeError("No refresh_token returned. Ensure OAuth consent prompt='consent' and access_type='offline'.")

    ch = get_authenticated_channel_info(access_token) if access_token else {"channel_id": "", "channel_title": ""}
    return {
        "refresh_token": refresh_token,
        "channel_id": ch["channel_id"],
        "channel_title": ch["channel_title"],
    }
