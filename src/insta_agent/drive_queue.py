"""Shared Google Drive queue reader for `AI Reel Agent Content` (local gdrive CLI + cloud REST API).

Supports:
- Local machine: connected `gdrive` plugin CLI (automatic retry on transient 403 rate limits)
- GitHub Actions / unattended cloud: Google Drive REST v3 API via either OAuth refresh token
  (`GOOGLE_DRIVE_REFRESH_TOKEN` + `GOOGLE_DRIVE_CLIENT_ID` + `GOOGLE_DRIVE_CLIENT_SECRET`)
  or Service Account JSON (`GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON`).
"""

from __future__ import annotations

import json
import logging
import random
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence

import httpx

from insta_agent.config import Settings

logger = logging.getLogger(__name__)

DRIVE_ROOT_FOLDER_ID = "170B7SvELQWyOPqIO0Wwqc3ZNbxfRbj6S"
ARCHIVE_FOLDER_KEYWORDS = ("archive", "landscape archive", "ready to delete", "to delete", "trash")
COMIC_STORY_KEYWORDS = ("comic stories", "comic story", "stories")

# (display_name, known_folder_id, is_ground_vehicle)
KNOWN_DRIVE_CATEGORIES: tuple[tuple[str, str, bool], ...] = (
    ("Cars", "1iYQS2JUeesKo1U_ahRD15cQ3gOeBwlwu", True),
    ("Superheroes", "1yoF-X0WswTuC9eJbYRFKkr6JR6SvGifl", False),
    ("Bikes", "10oNQs3qblXKd3cIarGE6NKqEZv35Pj4L", True),
    ("Luxury SUVs", "1Zk5MbhBcyxsPTPshhlB2HIlFvpPRNIsj", True),
    ("Trucks", "1t8mG-M0ynqFMuHcogItI7aKYtJo7Q-9c", True),
    ("Fighter Jets", "1nHmGThJC825t1EHsKUK1qVDFbb0SveE8", False),
    ("Yachts", "114V1FjvE2g8uPjStJg-IJXr5q55g10cV", False),
)

GROUND_VEHICLE_NAMES = {"cars", "car", "bikes", "bike", "superbikes", "luxury suvs", "suvs", "suv", "trucks", "truck"}
SUPPORTED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".m4v", ".webm"}
SUPPORTED_MIME_PREFIXES = ("image/", "video/")

DRIVE_API_BASE = "https://www.googleapis.com/drive/v3"
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


@dataclass(frozen=True)
class DriveItem:
    id: str
    name: str
    is_folder: bool
    mime_type: str = ""
    size_label: str = ""


def is_ground_vehicle_category(category_name: str) -> bool:
    """Return True when a Drive category holds ground vehicles (cars/bikes/SUVs/trucks)."""
    low = (category_name or "").strip().lower()
    if low in GROUND_VEHICLE_NAMES:
        return True
    return any(tok in low for tok in ("car", "bike", "suv", "truck", "auto", "motor"))


def pick_next_unedited_folder(
    folders: Sequence[DriveItem],
    edited_ids: set[str],
) -> DriveItem | None:
    """Return the first non-archive subject folder not present in `edited_ids`."""
    candidates = [
        f
        for f in folders
        if f.is_folder and not any(k in f.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
    ]
    for f in candidates:
        if f.id not in edited_ids:
            return f
    return None


def _get_drive_access_token(settings: Settings) -> str:
    """Obtain a short-lived Google Drive Bearer token from Service Account JSON or OAuth refresh token."""
    sa_raw = settings.google_drive_service_account_json.strip()
    if sa_raw:
        from google.auth.transport.requests import Request as GoogleAuthRequest
        from google.oauth2 import service_account

        info = json.loads(sa_raw)
        creds = service_account.Credentials.from_service_account_info(info, scopes=DRIVE_SCOPES)
        creds.refresh(GoogleAuthRequest())
        return str(creds.token)

    refresh = settings.google_drive_refresh_token.strip()
    client_id = settings.google_drive_client_id.strip()
    client_secret = settings.google_drive_client_secret.strip()
    if refresh and client_id and client_secret:
        resp = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh,
                "client_id": client_id,
                "client_secret": client_secret,
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        return str(resp.json()["access_token"])

    raise RuntimeError("No Google Drive API credentials configured.")


def _parse_gdrive_ls_output(stdout: str) -> list[DriveItem]:
    """Parse tabular output of `gdrive readonly ls <folder_id>` into structured `DriveItem`s."""
    items: list[DriveItem] = []
    for raw_line in (stdout or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("ID ") or line.startswith("---"):
            continue
        # Columns separated by 2+ spaces: ID | Name | Type | Size
        parts = re.split(r"\s{2,}", line)
        if len(parts) < 3:
            continue
        item_id, name, kind = parts[0].strip(), parts[1].strip(), parts[2].strip().lower()
        size_lbl = parts[3].strip() if len(parts) >= 4 else ""
        if not item_id or not name or item_id.lower() == "id":
            continue
        items.append(
            DriveItem(
                id=item_id,
                name=name,
                is_folder=(kind == "folder"),
                mime_type=("application/vnd.google-apps.folder" if kind == "folder" else kind),
                size_label=size_lbl,
            )
        )
    return items


def _run_gdrive_cli(args: Sequence[str], *, retries: int = 3) -> subprocess.CompletedProcess[str]:
    """Run local `gdrive` CLI with retry/backoff on transient 403 RATE_LIMIT_EXCEEDED."""
    exe = shutil.which("gdrive")
    if not exe:
        raise RuntimeError("`gdrive` CLI is not installed in PATH.")
    last_proc: subprocess.CompletedProcess[str] | None = None
    for attempt in range(retries):
        proc = subprocess.run([exe, *args], capture_output=True, text=True, check=False)
        last_proc = proc
        if proc.returncode == 0:
            return proc
        err_txt = f"{proc.stderr or ''} {proc.stdout or ''}"
        if ("RATE_LIMIT_EXCEEDED" in err_txt or "rateLimitExceeded" in err_txt) and attempt < retries - 1:
            wait_s = 2.0 * (attempt + 1)
            logger.info("Drive rate limit hit; retrying in %.1fs (%d/%d)...", wait_s, attempt + 1, retries)
            time.sleep(wait_s)
            continue
        break
    assert last_proc is not None
    raise RuntimeError((last_proc.stderr or last_proc.stdout or "gdrive command failed").strip())


def is_drive_available(settings: Settings) -> tuple[bool, str]:
    """Check whether Google Drive can be accessed via REST API creds or local `gdrive` CLI."""
    if settings.has_drive_api:
        return True, "api"
    if shutil.which("gdrive"):
        return True, "cli"
    return False, "No Google Drive credentials or local gdrive CLI found."


def list_drive_children(settings: Settings, folder_id: str) -> list[DriveItem]:
    """List child folders and files inside a Google Drive folder."""
    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        items: list[DriveItem] = []
        page_token: str | None = None
        with httpx.Client(timeout=25.0) as client:
            while True:
                params = {
                    "q": f"'{folder_id}' in parents and trashed = false",
                    "fields": "nextPageToken,files(id,name,mimeType,size)",
                    "pageSize": "100",
                    "orderBy": "folder,name",
                }
                if page_token:
                    params["pageToken"] = page_token
                resp = client.get(f"{DRIVE_API_BASE}/files", headers=headers, params=params)
                resp.raise_for_status()
                data = resp.json()
                for f in data.get("files") or []:
                    mime = str(f.get("mimeType") or "")
                    items.append(
                        DriveItem(
                            id=str(f["id"]),
                            name=str(f["name"]),
                            is_folder=(mime == "application/vnd.google-apps.folder"),
                            mime_type=mime,
                            size_label=str(f.get("size") or ""),
                        )
                    )
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
        return items

    proc = _run_gdrive_cli(["readonly", "ls", folder_id])
    return _parse_gdrive_ls_output(proc.stdout)


def list_drive_categories(
    settings: Settings,
    *,
    include_stories: bool = False,
) -> list[DriveItem]:
    """Return category folders under `AI Reel Agent Content` (excludes Comic Stories from `edit`!)."""
    root_id = settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID
    try:
        children = list_drive_children(settings, root_id)
        folders = [
            c
            for c in children
            if c.is_folder
            and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
            and (include_stories or not any(k in c.name.lower() for k in COMIC_STORY_KEYWORDS))
        ]
        if folders:
            return sorted(folders, key=lambda x: x.name.lower())
    except Exception as exc:
        logger.warning("Could not list Drive root dynamically (%s); using built-in category IDs.", exc)
    return [
        DriveItem(id=fid, name=name, is_folder=True, mime_type="application/vnd.google-apps.folder")
        for name, fid, _ in KNOWN_DRIVE_CATEGORIES
    ]


COMIC_STORIES_ROOT_ID = "1TYxMYCHIDljswPfGRfkbPZszJpIIlJoT"


def find_comic_stories_root_id(settings: Settings) -> str:
    """Locate the `Comic Stories` folder ID under `AI Reel Agent Content`."""
    try:
        for c in list_drive_children(settings, settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID):
            if c.is_folder and any(k in c.name.lower() for k in COMIC_STORY_KEYWORDS):
                return c.id
    except Exception:
        pass
    return COMIC_STORIES_ROOT_ID


def list_comic_story_buckets(settings: Settings) -> list[DriveItem]:
    """Return buckets inside `Comic Stories` (`Series (Multi-Part)`, `Standalone (1-Part)`)."""
    root_id = find_comic_stories_root_id(settings)
    items = list_drive_children(settings, root_id)
    return sorted([c for c in items if c.is_folder], key=lambda x: x.name.lower())


def download_comic_story_part_dir(
    settings: Settings,
    folder_id: str,
    dest_dir: Path,
) -> Path:
    """Download ALL scene PNGs, WAV voiceover, Google Docs scripts, and `integration_edit_script.json`."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    children = list_drive_children(settings, folder_id)
    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=120.0, follow_redirects=True) as client:
            for item in children:
                if item.is_folder:
                    continue
                if item.mime_type == "application/vnd.google-apps.document":
                    out_p = dest_dir / f"{item.name}.txt"
                    resp = client.get(
                        f"{DRIVE_API_BASE}/files/{item.id}/export",
                        headers=headers,
                        params={"mimeType": "text/plain"},
                    )
                else:
                    out_p = dest_dir / item.name
                    resp = client.get(
                        f"{DRIVE_API_BASE}/files/{item.id}",
                        headers=headers,
                        params={"alt": "media"},
                    )
                resp.raise_for_status()
                out_p.write_bytes(resp.content)
        return dest_dir

    # Local `gdrive` CLI fallback
    for item in children:
        if item.is_folder:
            continue
        if item.mime_type == "application/vnd.google-apps.document":
            continue
        out_p = dest_dir / item.name
        _run_gdrive_cli(["readonly", "download", item.id, "-o", str(out_p)])
    return dest_dir


def list_drive_subfolders(settings: Settings, category_folder_id: str) -> list[DriveItem]:
    """List subject folders inside a category folder (excluding archives)."""
    children = list_drive_children(settings, category_folder_id)
    return sorted(
        [
            c
            for c in children
            if c.is_folder and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
        ],
        key=lambda x: x.name.lower(),
    )


def download_drive_folder_media(
    settings: Settings,
    folder_id: str,
    dest_dir: Path,
    *,
    max_files: int = 15,
) -> list[Path]:
    """Download up to `max_files` image/video assets from a Drive subject folder sorted by name."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    children = list_drive_children(settings, folder_id)
    media_items = sorted(
        [
            c
            for c in children
            if not c.is_folder
            and (
                Path(c.name).suffix.lower() in SUPPORTED_MEDIA_EXTS
                or any(c.mime_type.lower().startswith(p) for p in SUPPORTED_MIME_PREFIXES)
            )
        ],
        key=lambda x: x.name.lower(),
    )[: max(1, int(max_files))]

    if not media_items:
        return []

    downloaded: list[Path] = []
    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=60.0, follow_redirects=True) as client:
            for item in media_items:
                safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", item.name).strip("_") or f"{item.id}.png"
                target = dest_dir / safe_name
                resp = client.get(f"{DRIVE_API_BASE}/files/{item.id}", headers=headers, params={"alt": "media"})
                resp.raise_for_status()
                target.write_bytes(resp.content)
                if target.stat().st_size > 1000:
                    downloaded.append(target)
        return downloaded

    for item in media_items:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", item.name).strip("_") or f"{item.id}.png"
        target = dest_dir / safe_name
        _run_gdrive_cli(["readonly", "download", item.id, "-o", str(target)])
        if target.exists() and target.stat().st_size > 1000:
            downloaded.append(target)
    return downloaded


# --- Autonomous Multi-Account Drive Scheduler Helpers ---

MACHINES_CATEGORY_WEIGHTS: dict[str, float] = {
    "cars": 3.0,
    "bikes": 2.0,
    "luxury suvs": 1.5,
    "trucks": 1.5,
    "fighter jets": 1.5,
    "yachts": 1.0,
}

HEROES_CATEGORY_WEIGHTS: dict[str, float] = {
    "superheroes": 1.0,
}

CRAZY_GROUND_STYLES: tuple[str, ...] = (
    "part_flash_glow",
    "portal_slide_reveal",
    "car_cutout_funk",
    "viral_mashup",
    "stomp_title_strobe",
    "split_panel_velocity",
    "cinema_strip_hype",
    "lyrical_car_edit",
)

CRAZY_GENERAL_STYLES: tuple[str, ...] = (
    "portal_slide_reveal",
    "stomp_title_strobe",
    "car_cutout_funk",
    "viral_mashup",
    "split_panel_velocity",
    "cinema_strip_hype",
    "lyrical_car_edit",
)


@dataclass(frozen=True)
class AutoDriveJob:
    category_id: str
    category_name: str
    folder_id: str
    folder_name: str
    is_ground_vehicle: bool
    viral_style: str


def allowed_categories_for_destination(
    categories: Sequence[DriveItem],
    account_dest: Literal["machines", "heroes"],
) -> list[DriveItem]:
    """Filter Drive categories strictly to the target Instagram account's niche."""
    weights = MACHINES_CATEGORY_WEIGHTS if account_dest == "machines" else HEROES_CATEGORY_WEIGHTS
    out: list[DriveItem] = []
    for cat in categories:
        low = cat.name.strip().lower()
        if any(k in low for k in ARCHIVE_FOLDER_KEYWORDS):
            continue
        if any(k in low for k in COMIC_STORY_KEYWORDS):
            continue
        if account_dest == "machines" and "hero" in low:
            continue
        if low in weights or (
            account_dest == "machines"
            and any(tok in low for tok in ("car", "bike", "suv", "truck", "jet", "yacht", "supercar"))
        ) or (
            account_dest == "heroes" and "hero" in low
        ):
            out.append(cat)
    return out


def pick_crazy_edit_style(
    *,
    is_ground_vehicle: bool,
    recent_styles: Sequence[str] = (),
    rng: random.Random | None = None,
) -> str:
    """Pick a high-energy crazy edit style, avoiding back-to-back repeats (last 3 runs)."""
    pool = list(CRAZY_GROUND_STYLES if is_ground_vehicle else CRAZY_GENERAL_STYLES)
    gen = rng or random.Random()
    avoid_count = min(3, max(0, len(pool) - 1))
    recent_avoid = {str(s).strip() for s in list(recent_styles)[:avoid_count] if str(s).strip()}
    fresh = [s for s in pool if s not in recent_avoid]
    if not fresh:
        last_one = str(recent_styles[0]).strip() if recent_styles else ""
        fresh = [s for s in pool if s != last_one] or pool
    return gen.choice(fresh)


def choose_next_auto_drive_job(
    settings: Settings,
    db: object,
    *,
    account_dest: Literal["machines", "heroes"] = "machines",
    category_override: str = "",
    folder_id_override: str = "",
    style_override: str = "",
    rng: random.Random | None = None,
) -> AutoDriveJob | None:
    """Select the next Drive category, unedited subject folder, and non-repeating crazy edit style."""
    gen = rng or random.Random()
    edited_ids: set[str] = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]
    recent_styles: list[str] = list(db.get_recent_edit_styles(limit=5))  # type: ignore[attr-defined]
    recent_cats: list[str] = (
        list(db.get_recent_drive_categories(limit=4))  # type: ignore[attr-defined]
        if hasattr(db, "get_recent_drive_categories")
        else []
    )

    all_cats = list_drive_categories(settings, include_stories=False)
    cats = allowed_categories_for_destination(all_cats, account_dest)
    if not cats:
        return None

    weights_map = MACHINES_CATEGORY_WEIGHTS if account_dest == "machines" else HEROES_CATEGORY_WEIGHTS

    if category_override.strip():
        low_ov = category_override.strip().lower()
        chosen_cats = [c for c in cats if low_ov in c.name.lower() or c.name.lower() in low_ov]
        if not chosen_cats:
            return None
        candidates = chosen_cats
    else:
        candidates = list(cats)

    # Probe subfolders for candidate categories so we never stall on an empty folder
    avail_with_unedited: list[tuple[DriveItem, DriveItem, float]] = []
    avail_any: list[tuple[DriveItem, DriveItem, float]] = []
    for cat in candidates:
        try:
            subs = list_drive_subfolders(settings, cat.id)
        except Exception as exc:
            logger.warning("Skipping Drive category '%s' (%s)", cat.name, exc)
            continue
        if not subs:
            continue
        if folder_id_override.strip():
            match = next((s for s in subs if s.id == folder_id_override.strip()), None)
            if match is not None:
                is_gv = is_ground_vehicle_category(cat.name)
                style = style_override.strip() or pick_crazy_edit_style(
                    is_ground_vehicle=is_gv, recent_styles=recent_styles, rng=gen,
                )
                return AutoDriveJob(
                    category_id=cat.id,
                    category_name=cat.name,
                    folder_id=match.id,
                    folder_name=match.name,
                    is_ground_vehicle=is_gv,
                    viral_style=style,
                )
            continue
        next_sf = pick_next_unedited_folder(subs, edited_ids)
        w = float(weights_map.get(cat.name.strip().lower(), 1.0))
        if next_sf is not None:
            avail_with_unedited.append((cat, next_sf, w))
        avail_any.append((cat, next_sf or subs[0], w))

    pool = avail_with_unedited or avail_any
    if not pool:
        return None

    # Avoid repeating the very last category when another category is ready
    last_cat_low = recent_cats[0].strip().lower() if recent_cats else ""
    if len(pool) > 1 and last_cat_low:
        varied = [entry for entry in pool if entry[0].name.strip().lower() != last_cat_low]
        if varied:
            pool = varied

    cat_pick, sf_pick, _ = gen.choices(pool, weights=[e[2] for e in pool], k=1)[0]
    is_gv = is_ground_vehicle_category(cat_pick.name)
    style_pick = style_override.strip() or pick_crazy_edit_style(
        is_ground_vehicle=is_gv,
        recent_styles=recent_styles,
        rng=gen,
    )
    return AutoDriveJob(
        category_id=cat_pick.id,
        category_name=cat_pick.name,
        folder_id=sf_pick.id,
        folder_name=sf_pick.name,
        is_ground_vehicle=is_gv,
        viral_style=style_pick,
    )


# --- Autonomous Comic Story Queue (Strict Multi-Part Sequence Ordering) ---


@dataclass(frozen=True)
class StoryQueueItem:
    bucket_name: str
    story_title: str
    part_label: str
    part_folder_id: str
    is_series: bool
    part_index: int
    total_parts: int


def _extract_part_number(name: str) -> tuple[int, str]:
    m = re.search(r"(\d+)", name or "")
    return (int(m.group(1)) if m else 999, (name or "").lower())


def choose_next_comic_story_item(
    settings: Settings,
    db: object,
    *,
    part_folder_id_override: str = "",
) -> StoryQueueItem | None:
    """Pick the next unpublished Comic Story part in strict sequence order.

    Rule:
    1. If a multi-part series is already in progress (some parts recorded, next unedited),
       ALWAYS return the next sequential part (Part 2 -> Part 3) before starting anything else.
    2. Otherwise pick the next unstarted series (Part 1), then next unedited Standalone story.
    """
    edited_ids: set[str] = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]
    buckets = list_comic_story_buckets(settings)
    if not buckets:
        return None

    in_progress_series: list[StoryQueueItem] = []
    unstarted_series: list[StoryQueueItem] = []
    standalones: list[StoryQueueItem] = []

    for bucket in buckets:
        b_low = bucket.name.strip().lower()
        is_series_bucket = "series" in b_low or "multi" in b_low
        stories = sorted(
            [c for c in list_drive_children(settings, bucket.id) if c.is_folder],
            key=lambda x: x.name.lower(),
        )
        for st in stories:
            if any(k in st.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS):
                continue
            children = list_drive_children(settings, st.id)
            part_folders = sorted(
                [c for c in children if c.is_folder and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)],
                key=lambda x: _extract_part_number(x.name),
            )
            if part_folders:
                total = len(part_folders)
                if part_folder_id_override.strip():
                    for idx, pf in enumerate(part_folders, start=1):
                        if pf.id == part_folder_id_override.strip():
                            return StoryQueueItem(
                                bucket_name=bucket.name,
                                story_title=st.name,
                                part_label=pf.name,
                                part_folder_id=pf.id,
                                is_series=True,
                                part_index=idx,
                                total_parts=total,
                            )
                done_count = sum(1 for pf in part_folders if pf.id in edited_ids)
                next_pf = next((pf for pf in part_folders if pf.id not in edited_ids), None)
                if next_pf is not None:
                    idx = part_folders.index(next_pf) + 1
                    item = StoryQueueItem(
                        bucket_name=bucket.name,
                        story_title=st.name,
                        part_label=next_pf.name,
                        part_folder_id=next_pf.id,
                        is_series=True,
                        part_index=idx,
                        total_parts=total,
                    )
                    if done_count > 0:
                        in_progress_series.append(item)
                    else:
                        unstarted_series.append(item)
            else:
                if part_folder_id_override.strip() and st.id == part_folder_id_override.strip():
                    return StoryQueueItem(
                        bucket_name=bucket.name,
                        story_title=st.name,
                        part_label="Full Story",
                        part_folder_id=st.id,
                        is_series=is_series_bucket,
                        part_index=1,
                        total_parts=1,
                    )
                if st.id not in edited_ids:
                    standalones.append(
                        StoryQueueItem(
                            bucket_name=bucket.name,
                            story_title=st.name,
                            part_label="Full Story",
                            part_folder_id=st.id,
                            is_series=False,
                            part_index=1,
                            total_parts=1,
                        )
                    )

    if part_folder_id_override.strip():
        return None
    if in_progress_series:
        return in_progress_series[0]
    if unstarted_series:
        return unstarted_series[0]
    if standalones:
        return standalones[0]
    return None
