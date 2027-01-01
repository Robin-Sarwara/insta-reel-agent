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

DRIVE_ROOT_FOLDER_ID = ""
HINDIQUOTES_ROOT_ID = ""
ARCHIVE_FOLDER_KEYWORDS = ("archive", "landscape archive", "ready to delete", "to delete", "trash")
COMIC_STORY_KEYWORDS = ("comic stories", "comic story", "stories")
NON_EDIT_CATEGORY_KEYWORDS = ("hindiquotes", "realsarcastic", "real stories", "superheroes", "superhero")

# Optional static category fallback (resolved dynamically from DRIVE_ROOT_FOLDER_ID at runtime)
KNOWN_DRIVE_CATEGORIES: tuple[tuple[str, str, bool], ...] = ()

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

    proc = _run_gdrive_cli(["readonly", "ls", folder_id, "--max", "0", "--json"])
    try:
        raw_list = json.loads(proc.stdout or "[]")
        if isinstance(raw_list, dict):
            raw_list = raw_list.get("files") or raw_list.get("items") or []
        if isinstance(raw_list, list):
            cli_items: list[DriveItem] = []
            for f in raw_list:
                if not isinstance(f, dict) or not f.get("id"):
                    continue
                mime = str(f.get("mimeType") or f.get("mime_type") or f.get("type") or "")
                is_dir = mime in {"application/vnd.google-apps.folder", "folder"}
                cli_items.append(
                    DriveItem(
                        id=str(f["id"]),
                        name=str(f.get("name") or ""),
                        is_folder=is_dir,
                        mime_type=mime,
                        size_label=str(f.get("size") or ""),
                    )
                )
            return cli_items
    except Exception:
        pass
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
            and (
                include_stories
                or (
                    not any(k in c.name.lower() for k in COMIC_STORY_KEYWORDS)
                    and not any(k in c.name.lower() for k in NON_EDIT_CATEGORY_KEYWORDS)
                )
            )
        ]
        if folders:
            return sorted(folders, key=lambda x: x.name.lower())
    except Exception as exc:
        logger.warning("Could not list Drive root dynamically (%s); using built-in category IDs.", exc)
    return [
        DriveItem(id=fid, name=name, is_folder=True, mime_type="application/vnd.google-apps.folder")
        for name, fid, _ in KNOWN_DRIVE_CATEGORIES
    ]


COMIC_STORIES_ROOT_ID = ""


def find_comic_stories_root_id(settings: Settings) -> str:
    """Locate the `Comic Stories` folder ID under `AI Reel Agent Content`."""
    root_id = settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID
    if not root_id:
        return COMIC_STORIES_ROOT_ID
    try:
        for c in list_drive_children(settings, root_id):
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
    account_dest: Literal["machines"] = "machines",
) -> list[DriveItem]:
    """Filter Drive categories strictly to the target Instagram account's niche (Cars & Bikes only)."""
    _ = account_dest
    excluded_machine_tokens = ("hero", "suv", "truck", "jet", "yacht", "plane")
    out: list[DriveItem] = []
    for cat in categories:
        low = cat.name.strip().lower()
        if any(k in low for k in ARCHIVE_FOLDER_KEYWORDS):
            continue
        if any(k in low for k in COMIC_STORY_KEYWORDS):
            continue
        if any(k in low for k in NON_EDIT_CATEGORY_KEYWORDS):
            continue
        if any(tok in low for tok in excluded_machine_tokens):
            continue
        if low in MACHINES_CATEGORY_WEIGHTS or any(
            tok in low for tok in ("car", "bike", "supercar", "superbike")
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
    account_dest: Literal["machines"] = "machines",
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

    weights_map = MACHINES_CATEGORY_WEIGHTS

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


# --- Autonomous Daily `hindiquotes` / RealSarcastic Drive Reel Queue ---


@dataclass(frozen=True)
class DailyDriveReelItem:
    date_str: str
    date_folder_id: str
    slot_index: int
    total_in_folder: int
    file_id: str
    file_name: str
    captions_doc_id: str = ""
    captions_doc_mime: str = ""
    voiceover_file_id: str = ""
    voiceover_file_name: str = ""


def _extract_reel_sort_key(name: str) -> tuple[int, str]:
    m = re.search(r"reel[-_\s]*(\d+)", name or "", flags=re.IGNORECASE)
    if m:
        return (int(m.group(1)), (name or "").lower())
    m2 = re.search(r"(\d+)", name or "")
    return (int(m2.group(1)) if m2 else 999, (name or "").lower())


def find_hindiquotes_root_id(settings: Settings) -> str:
    """Locate the `hindiquotes` / `RealSarcastic` folder ID under `AI Reel Agent Content`."""
    root_id = settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID
    if not root_id:
        return HINDIQUOTES_ROOT_ID
    try:
        for c in list_drive_children(settings, root_id):
            low = c.name.strip().lower()
            if c.is_folder and ("hindiquotes" in low or "realsarcastic" in low):
                return c.id
    except Exception:
        pass
    return HINDIQUOTES_ROOT_ID


def find_hindiquotes_date_folder(settings: Settings, date_str: str) -> DriveItem | None:
    """Find the exact `YYYY-MM-DD` date folder under `hindiquotes`."""
    target = (date_str or "").strip()
    if not target:
        return None
    root_id = find_hindiquotes_root_id(settings)
    for c in list_drive_children(settings, root_id):
        if c.is_folder and c.name.strip() == target:
            return c
    return None


def list_daily_drive_reels(
    settings: Settings,
    *,
    date_str: str,
) -> tuple[DriveItem | None, list[DailyDriveReelItem]]:
    """List ready Reel videos inside `hindiquotes/<YYYY-MM-DD>` sorted by reel number."""
    date_folder = find_hindiquotes_date_folder(settings, date_str)
    if date_folder is None:
        return None, []
    children = list_drive_children(settings, date_folder.id)

    video_exts = {".mp4", ".mov", ".m4v"}
    audio_exts = {".mp3", ".wav", ".m4a"}
    videos = sorted(
        [
            c
            for c in children
            if not c.is_folder
            and (
                Path(c.name).suffix.lower() in video_exts
                or c.mime_type.lower().startswith("video/")
            )
        ],
        key=lambda x: _extract_reel_sort_key(x.name),
    )

    captions_doc = next(
        (
            c
            for c in children
            if not c.is_folder
            and ("caption" in c.name.lower() or "tag" in c.name.lower())
            and (
                c.mime_type == "application/vnd.google-apps.document"
                or Path(c.name).suffix.lower() in {".txt", ".md"}
                or c.mime_type.lower().startswith("text/")
            )
        ),
        None,
    )

    vo_by_num: dict[int, DriveItem] = {}
    for c in children:
        if c.is_folder:
            continue
        low = c.name.lower()
        if "voice" in low and (
            Path(c.name).suffix.lower() in audio_exts or c.mime_type.lower().startswith("audio/")
        ):
            m = re.search(r"reel[-_\s]*(\d+)", low)
            if m:
                vo_by_num[int(m.group(1))] = c

    total = len(videos)
    items: list[DailyDriveReelItem] = []
    for idx, vid in enumerate(videos, start=1):
        r_num, _ = _extract_reel_sort_key(vid.name)
        vo = vo_by_num.get(r_num) or vo_by_num.get(idx)
        items.append(
            DailyDriveReelItem(
                date_str=date_str,
                date_folder_id=date_folder.id,
                slot_index=idx,
                total_in_folder=total,
                file_id=vid.id,
                file_name=vid.name,
                captions_doc_id=(captions_doc.id if captions_doc else ""),
                captions_doc_mime=(captions_doc.mime_type if captions_doc else ""),
                voiceover_file_id=(vo.id if vo else ""),
                voiceover_file_name=(vo.name if vo else ""),
            )
        )
    return date_folder, items


def choose_next_daily_drive_reel(
    settings: Settings,
    db: object,
    *,
    date_str: str = "",
    slot_index: int | None = None,
    file_name_override: str = "",
    force: bool = False,
) -> tuple[str, bool, DailyDriveReelItem | None]:
    """Select the Reel to upload from today's `hindiquotes/<YYYY-MM-DD>` folder.

    Returns `(resolved_date, folder_exists, chosen_item_or_None)`.
    Idempotent by Drive `file_id` so overlapping triggers never double-post the same slot.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    resolved_date = (date_str or "").strip()
    if not resolved_date:
        resolved_date = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d")

    date_folder, items = list_daily_drive_reels(settings, date_str=resolved_date)
    if date_folder is None:
        return resolved_date, False, None
    if not items:
        return resolved_date, True, None

    edited_ids: set[str] = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]

    ov_name = (file_name_override or "").strip().lower()
    if ov_name:
        match = next((it for it in items if it.file_name.strip().lower() == ov_name), None)
        if match is None:
            return resolved_date, True, None
        if not force and match.file_id in edited_ids:
            return resolved_date, True, None
        return resolved_date, True, match

    if slot_index is not None:
        idx = int(slot_index)
        if idx < 1 or idx > len(items):
            return resolved_date, True, None
        target = items[idx - 1]
        if not force and target.file_id in edited_ids:
            return resolved_date, True, None
        return resolved_date, True, target

    for it in items:
        if force or it.file_id not in edited_ids:
            return resolved_date, True, it
    return resolved_date, True, None


def download_daily_drive_reel(
    settings: Settings,
    item: DailyDriveReelItem,
    dest_dir: Path,
) -> tuple[Path, str, Path | None]:
    """Download one daily Reel MP4, its `captions_and_tags` text, and optional voiceover."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    video_path = dest_dir / item.file_name
    captions_text = ""
    vo_path: Path | None = None

    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=120.0, follow_redirects=True) as client:
            v_resp = client.get(
                f"{DRIVE_API_BASE}/files/{item.file_id}",
                headers=headers,
                params={"alt": "media"},
            )
            v_resp.raise_for_status()
            video_path.write_bytes(v_resp.content)

            if item.captions_doc_id:
                try:
                    if item.captions_doc_mime == "application/vnd.google-apps.document":
                        c_resp = client.get(
                            f"{DRIVE_API_BASE}/files/{item.captions_doc_id}/export",
                            headers=headers,
                            params={"mimeType": "text/plain"},
                        )
                    else:
                        c_resp = client.get(
                            f"{DRIVE_API_BASE}/files/{item.captions_doc_id}",
                            headers=headers,
                            params={"alt": "media"},
                        )
                    c_resp.raise_for_status()
                    captions_text = c_resp.content.decode("utf-8", errors="replace")
                except Exception as exc:
                    logger.warning("Could not fetch captions doc %s: %s", item.captions_doc_id, exc)

            if item.voiceover_file_id and item.voiceover_file_name:
                try:
                    a_resp = client.get(
                        f"{DRIVE_API_BASE}/files/{item.voiceover_file_id}",
                        headers=headers,
                        params={"alt": "media"},
                    )
                    a_resp.raise_for_status()
                    vo_path = dest_dir / item.voiceover_file_name
                    vo_path.write_bytes(a_resp.content)
                except Exception as exc:
                    logger.warning("Could not fetch optional voiceover %s: %s", item.voiceover_file_id, exc)
                    vo_path = None
        return video_path, captions_text, vo_path

    # Local `gdrive` CLI fallback
    _run_gdrive_cli(["readonly", "download", item.file_id, "-o", str(video_path)])
    if item.captions_doc_id:
        try:
            cap_out = dest_dir / "_captions_and_tags.txt"
            if item.captions_doc_mime == "application/vnd.google-apps.document":
                _run_gdrive_cli(
                    ["readonly", "export", item.captions_doc_id, "--format", "txt", "-o", str(cap_out)]
                )
            else:
                _run_gdrive_cli(["readonly", "download", item.captions_doc_id, "-o", str(cap_out)])
            if cap_out.exists():
                captions_text = cap_out.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            logger.warning("CLI captions download failed (%s): %s", item.captions_doc_id, exc)
    if item.voiceover_file_id and item.voiceover_file_name:
        try:
            vo_candidate = dest_dir / item.voiceover_file_name
            _run_gdrive_cli(["readonly", "download", item.voiceover_file_id, "-o", str(vo_candidate)])
            if vo_candidate.exists():
                vo_path = vo_candidate
        except Exception as exc:
            logger.warning("CLI voiceover download failed (%s): %s", item.voiceover_file_id, exc)
    return video_path, captions_text, vo_path


# --- Autonomous Daily `Comic Stories/<YYYY-MM-DD>` Queue (Katha Noir) ---


def find_comic_story_date_folder(settings: Settings, date_str: str) -> DriveItem | None:
    """Find the exact `YYYY-MM-DD` date folder under `Comic Stories`."""
    target = (date_str or "").strip()
    if not target:
        return None
    root_id = find_comic_stories_root_id(settings)
    for c in list_drive_children(settings, root_id):
        if c.is_folder and c.name.strip() == target:
            return c
    return None


def list_daily_comic_story_reels(
    settings: Settings,
    *,
    date_str: str,
) -> tuple[DriveItem | None, list[DailyDriveReelItem]]:
    """List ready narrated story Reel MP4s inside `Comic Stories/<YYYY-MM-DD>`."""
    date_folder = find_comic_story_date_folder(settings, date_str)
    if date_folder is None:
        return None, []
    children = list_drive_children(settings, date_folder.id)

    video_exts = {".mp4", ".mov", ".m4v"}
    videos = sorted(
        [
            c
            for c in children
            if not c.is_folder
            and (
                Path(c.name).suffix.lower() in video_exts
                or c.mime_type.lower().startswith("video/")
            )
        ],
        key=lambda x: x.name.lower(),
    )

    script_doc = next(
        (
            c
            for c in children
            if not c.is_folder
            and ("caption" in c.name.lower() or "script" in c.name.lower())
            and (
                c.mime_type == "application/vnd.google-apps.document"
                or Path(c.name).suffix.lower() in {".txt", ".md"}
                or c.mime_type.lower().startswith("text/")
            )
        ),
        None,
    )

    total = len(videos)
    items: list[DailyDriveReelItem] = []
    for idx, vid in enumerate(videos, start=1):
        items.append(
            DailyDriveReelItem(
                date_str=date_str,
                date_folder_id=date_folder.id,
                slot_index=idx,
                total_in_folder=total,
                file_id=vid.id,
                file_name=vid.name,
                captions_doc_id=(script_doc.id if script_doc else ""),
                captions_doc_mime=(script_doc.mime_type if script_doc else ""),
            )
        )
    return date_folder, items


def choose_next_daily_comic_story_reel(
    settings: Settings,
    db: object,
    *,
    date_str: str = "",
    file_name_override: str = "",
    force: bool = False,
) -> tuple[str, bool, DailyDriveReelItem | None]:
    """Select today's ready Katha Noir Reel from `Comic Stories/<YYYY-MM-DD>`.

    Returns `(resolved_date, folder_exists, chosen_item_or_None)`.
    Idempotent by Drive `file_id` so re-runs never double-post the same story Reel.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    resolved_date = (date_str or "").strip()
    if not resolved_date:
        resolved_date = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d")

    date_folder, items = list_daily_comic_story_reels(settings, date_str=resolved_date)
    if date_folder is None:
        return resolved_date, False, None
    if not items:
        return resolved_date, True, None

    edited_ids: set[str] = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]

    ov_name = (file_name_override or "").strip().lower()
    if ov_name:
        match = next((it for it in items if it.file_name.strip().lower() == ov_name), None)
        if match is None:
            return resolved_date, True, None
        if not force and match.file_id in edited_ids:
            return resolved_date, True, None
        return resolved_date, True, match

    for it in items:
        if force or it.file_id not in edited_ids:
            return resolved_date, True, it
    return resolved_date, True, None


# ---------------------------------------------------------------------------
# Autonomous Google Drive -> YouTube Queue (`AI Reel Agent Content / YouTube / YYYY-MM-DD/`)
# ---------------------------------------------------------------------------

_YT_VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm")
_YT_META_EXTS = (".json", ".txt", ".md")
_YT_THUMB_EXTS = (".jpg", ".jpeg", ".png", ".webp")
_YT_META_MIMES = {"application/vnd.google-apps.document", "text/plain", "application/json", "text/markdown"}


@dataclass(frozen=True)
class DailyYouTubeJob:
    date_folder_id: str
    date_folder_name: str
    video_file_id: str
    video_file_name: str
    metadata_file_id: str = ""
    metadata_file_name: str = ""
    metadata_mime_type: str = ""
    thumbnail_file_id: str = ""
    thumbnail_file_name: str = ""
    slot_index: int = 1
    total_videos_in_folder: int = 1
    story_folder_id: str = ""


def _natural_sort_key(name: str) -> list[object]:
    parts = re.split(r"(\d+)", (name or "").lower())
    return [int(p) if p.isdigit() else p for p in parts]


def _is_yt_video(it: DriveItem) -> bool:
    if it.is_folder:
        return False
    low = it.name.lower()
    return low.endswith(_YT_VIDEO_EXTS) or it.mime_type.startswith("video/")


def _is_yt_meta(it: DriveItem) -> bool:
    if it.is_folder:
        return False
    low = it.name.lower()
    return it.mime_type in _YT_META_MIMES or low.endswith(_YT_META_EXTS)


def _is_qc_image(name: str) -> bool:
    low = Path(name or "").stem.strip().lower()
    return (
        low == "qc"
        or low.startswith("qc_")
        or low.startswith("qc-")
        or low.endswith("_qc")
        or "contact_sheet" in low
    )


def _is_yt_thumb(it: DriveItem) -> bool:
    if it.is_folder or _is_qc_image(it.name):
        return False
    low = it.name.lower()
    return low.endswith(_YT_THUMB_EXTS) or it.mime_type.startswith("image/")


def _stem_lower(name: str) -> str:
    return Path(name).stem.strip().lower()


def _version_number(name: str) -> int:
    m = re.search(r"(?:^|[_\-\s])v(\d+)$", _stem_lower(name))
    return int(m.group(1)) if m else 0


def _pick_latest_version_video(videos: Sequence[DriveItem]) -> DriveItem:
    """Select the highest revision (`_v3` > `_v2` > base) from a story folder's videos."""
    return max(videos, key=lambda v: (_version_number(v.name), _natural_sort_key(v.name)))


def _pick_yt_metadata_file(candidates: Sequence[DriveItem]) -> DriveItem | None:
    if not candidates:
        return None
    # 1) Explicit YouTube metadata file first (`youtube_info.md`, `youtube_metadata.json`, etc.)
    for c in candidates:
        low = c.name.lower()
        if "youtube_info" in low or "youtube_meta" in low or "yt_info" in low:
            return c
    # 2) General metadata / YouTube doc
    for c in candidates:
        low = c.name.lower()
        if any(k in low for k in ("metadata", "youtube", "title", "info")):
            return c
    # 3) Script / caption fallback
    for c in candidates:
        low = c.name.lower()
        if any(k in low for k in ("script", "caption", "description", "tag")):
            return c
    if len(candidates) == 1:
        return candidates[0]
    return None


def _pick_yt_thumbnail_file(candidates: Sequence[DriveItem]) -> DriveItem | None:
    non_qc = [c for c in candidates if not _is_qc_image(c.name)]
    if not non_qc:
        return None
    # 1) Explicit YouTube thumbnail first (`youtube_thumbnail.jpg`, `thumb.png`, etc.)
    explicit = [
        c for c in non_qc if any(k in c.name.lower() for k in ("youtube_thumb", "yt_thumb", "thumbnail", "thumb"))
    ]
    if explicit:
        return max(explicit, key=lambda c: (_version_number(c.name), _natural_sort_key(c.name)))
    # 2) Highest-version cover image (`cover_v3.jpg` > `cover_v2.jpg` > `cover.jpg`)
    covers = [c for c in non_qc if "cover" in c.name.lower()]
    if covers:
        return max(covers, key=lambda c: (_version_number(c.name), _natural_sort_key(c.name)))
    if len(non_qc) == 1:
        return non_qc[0]
    return None


def _match_companion(video_name: str, candidates: Sequence[DriveItem], *, allow_shared_fallback: bool) -> DriveItem | None:
    if not candidates:
        return None
    v_stem = _stem_lower(video_name)
    # 1) Exact stem match (e.g., `my_video.mp4` -> `my_video.txt` / `my_video.jpg`)
    for c in candidates:
        if _stem_lower(c.name) == v_stem:
            return c
    # 2) Substring stem match (e.g., `video-1_metadata.txt` or `video-1_thumb.png`)
    for c in candidates:
        c_low = c.name.lower()
        if v_stem and v_stem in c_low:
            return c
    # 3) Shared doc/single thumbnail fallback when unambiguous
    if allow_shared_fallback:
        for c in candidates:
            low = c.name.lower()
            if any(k in low for k in ("youtube_info", "metadata", "title", "caption", "tag", "description", "youtube", "info", "script")):
                return c
        if len(candidates) == 1:
            return candidates[0]
    return None


_EXACT_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def list_daily_youtube_jobs(
    settings: Settings,
    *,
    date_str: str = "",
) -> tuple[DriveItem | None, list[DailyYouTubeJob]]:
    """List upload-ready YouTube videos from Google Drive.

    Supports BOTH:
    1. `Real Stories / YYYY-MM-DD_TopicName/` story folders (picks latest `biography_reel_v*.mp4`,
       `youtube_info.md`, and `youtube_thumbnail.jpg` while ignoring `qc*.jpg`).
    2. Legacy `YouTube / YYYY-MM-DD/` date-bucket folders (flat files and per-video subfolders).
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    root_items = list_drive_children(settings, settings.drive_root_folder_id)
    preferred_names = [
        (settings.youtube_drive_folder_name or "Real Stories").strip().lower(),
        "real stories shorts",
        "real stories",
        "youtube",
    ]
    yt_folder: DriveItem | None = None
    for pname in preferred_names:
        yt_folder = next(
            (it for it in root_items if it.is_folder and it.name.strip().lower() == pname),
            None,
        )
        if yt_folder is not None:
            break
    if yt_folder is None:
        for pname in preferred_names:
            yt_folder = next(
                (it for it in root_items if it.is_folder and pname in it.name.strip().lower()),
                None,
            )
            if yt_folder is not None:
                break
    if yt_folder is None:
        return None, []

    yt_children = list_drive_children(settings, yt_folder.id)
    child_folders = [
        c
        for c in yt_children
        if c.is_folder and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
    ]
    has_exact_date_buckets = any(_EXACT_DATE_RE.match(c.name.strip()) for c in child_folders)

    # Case 1: Exact `YYYY-MM-DD` date-bucket layout (e.g., `YouTube/2026-12-27/`)
    if has_exact_date_buckets:
        target_date = (date_str or "").strip() or datetime.now(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d")
        date_folder = next(
            (it for it in child_folders if it.name.strip() == target_date),
            None,
        )
        if date_folder is None:
            return None, []

        children = list_drive_children(settings, date_folder.id)
        jobs: list[DailyYouTubeJob] = []

        # Flat files directly inside YYYY-MM-DD/
        flat_videos = sorted([c for c in children if _is_yt_video(c)], key=lambda x: _natural_sort_key(x.name))
        flat_metas = [c for c in children if _is_yt_meta(c)]
        flat_thumbs = [c for c in children if _is_yt_thumb(c)]
        for v in flat_videos:
            m = _match_companion(v.name, flat_metas, allow_shared_fallback=True)
            t = _match_companion(v.name, flat_thumbs, allow_shared_fallback=(len(flat_videos) == 1))
            jobs.append(
                DailyYouTubeJob(
                    date_folder_id=date_folder.id,
                    date_folder_name=date_folder.name,
                    video_file_id=v.id,
                    video_file_name=v.name,
                    metadata_file_id=m.id if m else "",
                    metadata_file_name=m.name if m else "",
                    metadata_mime_type=m.mime_type if m else "",
                    thumbnail_file_id=t.id if t else "",
                    thumbnail_file_name=t.name if t else "",
                )
            )

        # Per-video subfolders inside YYYY-MM-DD/<Subfolder>/
        subfolders = sorted(
            [c for c in children if c.is_folder and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)],
            key=lambda x: _natural_sort_key(x.name),
        )
        for sf in subfolders:
            sf_items = list_drive_children(settings, sf.id)
            sf_vids = sorted([c for c in sf_items if _is_yt_video(c)], key=lambda x: _natural_sort_key(x.name))
            if not sf_vids:
                continue
            sf_metas = [c for c in sf_items if _is_yt_meta(c)]
            sf_thumbs = [c for c in sf_items if _is_yt_thumb(c)]
            v = _pick_latest_version_video(sf_vids) if len(sf_vids) > 1 and all(_stem_lower(x.name).startswith(_stem_lower(sf_vids[0].name).split("_v")[0]) for x in sf_vids) else None
            selected_vids = [v] if v is not None else sf_vids
            for vid in selected_vids:
                m = _pick_yt_metadata_file(sf_metas) if len(selected_vids) == 1 else _match_companion(vid.name, sf_metas, allow_shared_fallback=True)
                t = _pick_yt_thumbnail_file(sf_thumbs) if len(selected_vids) == 1 else _match_companion(vid.name, sf_thumbs, allow_shared_fallback=False)
                jobs.append(
                    DailyYouTubeJob(
                        date_folder_id=date_folder.id,
                        date_folder_name=f"{date_folder.name}/{sf.name}",
                        video_file_id=vid.id,
                        video_file_name=vid.name,
                        metadata_file_id=m.id if m else "",
                        metadata_file_name=m.name if m else "",
                        metadata_mime_type=m.mime_type if m else "",
                        thumbnail_file_id=t.id if t else "",
                        thumbnail_file_name=t.name if t else "",
                        story_folder_id=sf.id if len(selected_vids) == 1 else "",
                    )
                )

        total = len(jobs)
        indexed = [
            DailyYouTubeJob(
                date_folder_id=j.date_folder_id,
                date_folder_name=j.date_folder_name,
                video_file_id=j.video_file_id,
                video_file_name=j.video_file_name,
                metadata_file_id=j.metadata_file_id,
                metadata_file_name=j.metadata_file_name,
                metadata_mime_type=j.metadata_mime_type,
                thumbnail_file_id=j.thumbnail_file_id,
                thumbnail_file_name=j.thumbnail_file_name,
                slot_index=idx + 1,
                total_videos_in_folder=total,
                story_folder_id=j.story_folder_id,
            )
            for idx, j in enumerate(jobs)
        ]
        return date_folder, indexed

    # Case 2: Story-folder queue layout (e.g., `Real Stories/Biography/<Person>/` or flat `Real Stories/<Topic>/`)
    filter_date = (date_str or "").strip()
    story_folders = sorted(child_folders, key=lambda x: _natural_sort_key(x.name))
    if filter_date:
        story_folders = [sf for sf in story_folders if filter_date in sf.name]
        if not story_folders:
            return None, []

    jobs_story: list[DailyYouTubeJob] = []

    def _append_story_job(sf_item: DriveItem, sf_children: list[DriveItem], label_prefix: str = "") -> bool:
        sf_vids = [c for c in sf_children if _is_yt_video(c)]
        if not sf_vids:
            return False
        vid = _pick_latest_version_video(sf_vids)
        sf_metas = [c for c in sf_children if _is_yt_meta(c)]
        sf_thumbs = [c for c in sf_children if _is_yt_thumb(c)]
        m = _pick_yt_metadata_file(sf_metas)
        t = _pick_yt_thumbnail_file(sf_thumbs)
        folder_label = f"{label_prefix}/{sf_item.name}" if label_prefix else sf_item.name
        jobs_story.append(
            DailyYouTubeJob(
                date_folder_id=sf_item.id,
                date_folder_name=folder_label,
                video_file_id=vid.id,
                video_file_name=vid.name,
                metadata_file_id=m.id if m else "",
                metadata_file_name=m.name if m else "",
                metadata_mime_type=m.mime_type if m else "",
                thumbnail_file_id=t.id if t else "",
                thumbnail_file_name=t.name if t else "",
                story_folder_id=sf_item.id,
            )
        )
        return True

    for sf in story_folders:
        sf_items = list_drive_children(settings, sf.id)
        if _append_story_job(sf, sf_items):
            continue
        # Descend one level into category subfolders (`Biography/`, `Real Documentaries/`, etc.)
        nested_dirs = sorted(
            [
                c
                for c in sf_items
                if c.is_folder
                and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
                and not _is_test_bio_folder(c.name)
            ],
            key=lambda x: _natural_sort_key(x.name),
        )
        for nd in nested_dirs:
            nd_items = list_drive_children(settings, nd.id)
            _append_story_job(nd, nd_items, label_prefix=sf.name)

    # Prioritize stories that explicitly include `youtube_info.md` in chronological order
    jobs_story.sort(
        key=lambda j: (
            0 if "youtube_info" in (j.metadata_file_name or "").lower() else 1,
            _natural_sort_key(j.date_folder_name),
        )
    )
    total_story = len(jobs_story)
    indexed_story = [
        DailyYouTubeJob(
            date_folder_id=j.date_folder_id,
            date_folder_name=j.date_folder_name,
            video_file_id=j.video_file_id,
            video_file_name=j.video_file_name,
            metadata_file_id=j.metadata_file_id,
            metadata_file_name=j.metadata_file_name,
            metadata_mime_type=j.metadata_mime_type,
            thumbnail_file_id=j.thumbnail_file_id,
            thumbnail_file_name=j.thumbnail_file_name,
            slot_index=idx + 1,
            total_videos_in_folder=total_story,
            story_folder_id=j.story_folder_id,
        )
        for idx, j in enumerate(jobs_story)
    ]
    return yt_folder, indexed_story


def choose_next_daily_youtube_video(
    settings: Settings,
    db: object,
    *,
    date_str: str = "",
    slot_index: int | None = None,
    file_name_override: str = "",
    force: bool = False,
) -> tuple[str, bool, DailyYouTubeJob | None]:
    """Select the next un-uploaded YouTube video with strict file_id + story_folder_id idempotency."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    raw_date = (date_str or "").strip()
    resolved_date = raw_date or datetime.now(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d")
    folder_ref, jobs = list_daily_youtube_jobs(settings, date_str=raw_date)
    if folder_ref is None:
        return resolved_date, False, None
    if not jobs:
        return resolved_date, True, None

    uploaded_ids: set[str] = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]

    def _is_done(j: DailyYouTubeJob) -> bool:
        if j.video_file_id in uploaded_ids:
            return True
        if j.story_folder_id and j.story_folder_id in uploaded_ids:
            return True
        return False

    ov = (file_name_override or "").strip().lower()
    if ov:
        match = next(
            (
                j
                for j in jobs
                if j.video_file_name.strip().lower() == ov or j.date_folder_name.strip().lower() == ov
            ),
            None,
        )
        if match is None:
            match = next(
                (
                    j
                    for j in jobs
                    if ov in j.date_folder_name.strip().lower() or ov in j.video_file_name.strip().lower()
                ),
                None,
            )
        if match is None or (not force and _is_done(match)):
            return resolved_date, True, None
        return resolved_date, True, match

    if slot_index is not None and slot_index >= 1:
        if slot_index > len(jobs):
            return resolved_date, True, None
        pick = jobs[slot_index - 1]
        if not force and _is_done(pick):
            return resolved_date, True, None
        return resolved_date, True, pick

    for j in jobs:
        if force or not _is_done(j):
            return resolved_date, True, j
    return resolved_date, True, None


def download_youtube_job_assets(
    settings: Settings,
    job: DailyYouTubeJob,
    dest_dir: Path,
) -> tuple[Path, str, Path | None]:
    """Download a YouTube job's video MP4, metadata text, and optional thumbnail image."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    video_path = dest_dir / job.video_file_name
    meta_text = ""
    thumb_path: Path | None = None

    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            with client.stream("GET", f"{DRIVE_API_BASE}/files/{job.video_file_id}", headers=headers, params={"alt": "media"}) as resp:
                resp.raise_for_status()
                with video_path.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                        fh.write(chunk)

            if job.metadata_file_id:
                try:
                    if job.metadata_mime_type == "application/vnd.google-apps.document":
                        m_resp = client.get(
                            f"{DRIVE_API_BASE}/files/{job.metadata_file_id}/export",
                            headers=headers,
                            params={"mimeType": "text/plain"},
                        )
                    else:
                        m_resp = client.get(
                            f"{DRIVE_API_BASE}/files/{job.metadata_file_id}",
                            headers=headers,
                            params={"alt": "media"},
                        )
                    if m_resp.status_code == 200:
                        meta_text = m_resp.text
                except Exception as exc:
                    logger.warning("Failed to fetch YouTube metadata file %s: %s", job.metadata_file_id, exc)

            if job.thumbnail_file_id:
                try:
                    t_resp = client.get(
                        f"{DRIVE_API_BASE}/files/{job.thumbnail_file_id}",
                        headers=headers,
                        params={"alt": "media"},
                    )
                    if t_resp.status_code == 200 and len(t_resp.content) > 1000:
                        ext = Path(job.thumbnail_file_name or "thumb.jpg").suffix or ".jpg"
                        thumb_path = dest_dir / f"thumbnail{ext}"
                        thumb_path.write_bytes(t_resp.content)
                except Exception as exc:
                    logger.warning("Failed to fetch YouTube thumbnail %s: %s", job.thumbnail_file_id, exc)
        return video_path, meta_text, thumb_path

    # Local fallback via gdrive CLI
    _run_gdrive_cli(["readonly", "download", job.video_file_id, "-o", str(video_path)])
    if job.metadata_file_id:
        m_out = dest_dir / (job.metadata_file_name or "metadata.txt")
        try:
            if _is_google_doc_mime(job.metadata_mime_type):
                _run_gdrive_cli(["readonly", "export", job.metadata_file_id, str(m_out), "--format", "txt"])
            else:
                _run_gdrive_cli(["readonly", "download", job.metadata_file_id, "-o", str(m_out)])
            if m_out.exists():
                meta_text = m_out.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            logger.warning("Local gdrive metadata download failed: %s", exc)
    if job.thumbnail_file_id:
        t_out = dest_dir / (job.thumbnail_file_name or "thumbnail.jpg")
        try:
            _run_gdrive_cli(["readonly", "download", job.thumbnail_file_id, "-o", str(t_out)])
            if t_out.exists() and t_out.stat().st_size > 1000:
                thumb_path = t_out
        except Exception as exc:
            logger.warning("Local gdrive thumbnail download failed: %s", exc)
    return video_path, meta_text, thumb_path


# ---------------------------------------------------------------------------
# Long-Form YouTube Biopic Assembler Queue (`youtube content / biopics / <Person>/`)
# ---------------------------------------------------------------------------


def _is_google_doc_mime(mime_type: str) -> bool:
    low = (mime_type or "").strip().lower()
    return low in {"application/vnd.google-apps.document", "document"}


@dataclass(frozen=True)
class BiopicProjectJob:
    person_name: str
    folder_id: str
    guide_file_id: str = ""
    guide_file_name: str = ""
    guide_mime_type: str = ""
    upload_doc_id: str = ""
    upload_doc_name: str = ""
    upload_doc_mime_type: str = ""
    thumbnail_file_id: str = ""
    thumbnail_file_name: str = ""
    audio_file_id: str = ""
    audio_file_name: str = ""
    srt_file_id: str = ""
    srt_file_name: str = ""
    images: tuple[DriveItem, ...] = ()
    category_folder: str = "biopics"
    parts: tuple[DriveItem, ...] = ()


def list_youtube_biopic_projects(
    settings: Settings,
    *,
    biopics_parent_name: str = "youtube content",
    biopics_folder_name: str = "",
) -> list[BiopicProjectJob]:
    """Scan `AI Reel Agent Content/youtube content/{biopics,documentry}/<Project>/` for long-form kits."""
    root_items = list_drive_children(settings, settings.drive_root_folder_id)
    yt_content = next(
        (it for it in root_items if it.is_folder and it.name.strip().lower() == biopics_parent_name.lower()),
        None,
    )
    if yt_content is None:
        return []
    yc_kids = list_drive_children(settings, yt_content.id)
    allowed_cats = (
        {biopics_folder_name.strip().lower()}
        if biopics_folder_name.strip()
        else {"biopics", "biopic", "documentry", "documentary", "documentaries"}
    )
    category_dirs = [it for it in yc_kids if it.is_folder and it.name.strip().lower() in allowed_cats]
    if not category_dirs:
        return []

    projects: list[BiopicProjectJob] = []
    for cat_dir in sorted(category_dirs, key=lambda x: _natural_sort_key(x.name)):
        person_folders = sorted(
            [
                it
                for it in list_drive_children(settings, cat_dir.id)
                if it.is_folder and not any(k in it.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
            ],
            key=lambda x: _natural_sort_key(x.name),
        )
        for pf in person_folders:
            children = list_drive_children(settings, pf.id)
            guide_item = next(
                (
                    c
                    for c in children
                    if not c.is_folder
                    and any(k in c.name.lower() for k in ("integr", "sync guide", "sync_guide", "guide"))
                ),
                None,
            )
            upload_item = next(
                (
                    c
                    for c in children
                    if not c.is_folder
                    and any(k in c.name.lower() for k in ("youtube upload", "upload detail", "upload info", "youtube_info", "metadata"))
                ),
                None,
            )
            # Fallback if `gdrive readonly ls` truncated a Google Doc name mid-word
            if guide_item is None:
                guide_item = next(
                    (
                        c
                        for c in children
                        if not c.is_folder and _is_google_doc_mime(c.mime_type) and (upload_item is None or c.id != upload_item.id)
                    ),
                    None,
                )
            thumb_item = _pick_yt_thumbnail_file([c for c in children if not c.is_folder and _is_yt_thumb(c)])

            audio_dir = next((c for c in children if c.is_folder and c.name.strip().lower() == "audio"), None)
            images_dir = next((c for c in children if c.is_folder and c.name.strip().lower() == "images"), None)
            parts_dir = next(
                (
                    c
                    for c in children
                    if c.is_folder and c.name.strip().lower() in {"parts", "video_parts", "clips", "segments"}
                ),
                None,
            )

            parts_tuple: tuple[DriveItem, ...] = ()
            if parts_dir is not None:
                parts_pool = list_drive_children(settings, parts_dir.id)
                parts_tuple = tuple(
                    sorted(
                        [c for c in parts_pool if not c.is_folder and _is_yt_video(c)],
                        key=lambda x: _natural_sort_key(x.name),
                    )
                )

            audio_item: DriveItem | None = None
            srt_item: DriveItem | None = None
            audio_pool = list_drive_children(settings, audio_dir.id) if audio_dir else [c for c in children if not c.is_folder]
            for a in audio_pool:
                low = a.name.lower()
                if audio_item is None and (low.endswith((".mp3", ".wav", ".m4a", ".aac")) or a.mime_type.startswith("audio/")):
                    audio_item = a
                elif srt_item is None and low.endswith(".srt"):
                    srt_item = a

            img_pool = list_drive_children(settings, images_dir.id) if images_dir else []
            imgs = tuple(
                sorted(
                    [c for c in img_pool if not c.is_folder and _is_yt_thumb(c)],
                    key=lambda x: _natural_sort_key(x.name),
                )
            )

            projects.append(
                BiopicProjectJob(
                    person_name=pf.name.strip(),
                    folder_id=pf.id,
                    guide_file_id=guide_item.id if guide_item else "",
                    guide_file_name=guide_item.name if guide_item else "",
                    guide_mime_type=guide_item.mime_type if guide_item else "",
                    upload_doc_id=upload_item.id if upload_item else "",
                    upload_doc_name=upload_item.name if upload_item else "",
                    upload_doc_mime_type=upload_item.mime_type if upload_item else "",
                    thumbnail_file_id=thumb_item.id if thumb_item else "",
                    thumbnail_file_name=thumb_item.name if thumb_item else "",
                    audio_file_id=audio_item.id if audio_item else "",
                    audio_file_name=audio_item.name if audio_item else "",
                    srt_file_id=srt_item.id if srt_item else "",
                    srt_file_name=srt_item.name if srt_item else "",
                    images=imgs,
                    category_folder=cat_dir.name.strip(),
                    parts=parts_tuple,
                )
            )
    return projects


def _download_drive_file_or_doc(
    settings: Settings,
    *,
    file_id: str,
    mime_type: str,
    out_path: Path,
    client: httpx.Client | None = None,
    headers: dict[str, str] | None = None,
    export_txt: bool = False,
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 0 and not export_txt:
        return out_path
    is_doc = export_txt and _is_google_doc_mime(mime_type)
    if settings.has_drive_api and client is not None and headers is not None:
        if is_doc:
            resp = client.get(
                f"{DRIVE_API_BASE}/files/{file_id}/export",
                headers=headers,
                params={"mimeType": "text/plain"},
            )
            resp.raise_for_status()
            out_path.write_bytes(resp.content)
        else:
            with client.stream("GET", f"{DRIVE_API_BASE}/files/{file_id}", headers=headers, params={"alt": "media"}) as resp:
                resp.raise_for_status()
                with out_path.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                        fh.write(chunk)
        return out_path

    if is_doc:
        _run_gdrive_cli(["readonly", "export", file_id, str(out_path), "--format", "txt"])
    else:
        _run_gdrive_cli(["readonly", "download", file_id, "-o", str(out_path)])
    return out_path


def download_biopic_project_assets(
    settings: Settings,
    job: BiopicProjectJob,
    dest_dir: Path,
) -> dict[str, object]:
    """Download a biopic/documentary kit (`parts/*.mp4` or legacy `images/+audio/`), cached locally."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = dest_dir / "audio"
    images_dir = dest_dir / "images"
    parts_dir = dest_dir / "parts"
    if job.parts:
        parts_dir.mkdir(parents=True, exist_ok=True)
    else:
        audio_dir.mkdir(parents=True, exist_ok=True)
        images_dir.mkdir(parents=True, exist_ok=True)

    guide_text = ""
    upload_text = ""
    thumb_path: Path | None = None
    audio_path: Path | None = None
    srt_path: Path | None = None
    part_paths: list[Path] = []

    def _run_downloads(client: httpx.Client | None, headers: dict[str, str] | None) -> None:
        nonlocal guide_text, upload_text, thumb_path, audio_path, srt_path
        if job.guide_file_id:
            g_out = dest_dir / "integration_guide.txt"
            _download_drive_file_or_doc(
                settings,
                file_id=job.guide_file_id,
                mime_type=job.guide_mime_type,
                out_path=g_out,
                client=client,
                headers=headers,
                export_txt=True,
            )
            guide_text = g_out.read_text(encoding="utf-8-sig", errors="replace")

        if job.upload_doc_id:
            u_out = dest_dir / "youtube_upload_details.txt"
            _download_drive_file_or_doc(
                settings,
                file_id=job.upload_doc_id,
                mime_type=job.upload_doc_mime_type,
                out_path=u_out,
                client=client,
                headers=headers,
                export_txt=True,
            )
            upload_text = u_out.read_text(encoding="utf-8-sig", errors="replace")

        if job.thumbnail_file_id:
            t_out = dest_dir / (job.thumbnail_file_name or "thumbnail.jpg")
            _download_drive_file_or_doc(
                settings,
                file_id=job.thumbnail_file_id,
                mime_type="",
                out_path=t_out,
                client=client,
                headers=headers,
            )
            if t_out.exists() and t_out.stat().st_size > 1000:
                thumb_path = t_out

        if job.parts:
            for part in job.parts:
                p_out = parts_dir / part.name
                if not (p_out.exists() and p_out.stat().st_size > 10_000):
                    _download_drive_file_or_doc(
                        settings,
                        file_id=part.id,
                        mime_type=part.mime_type or "video/mp4",
                        out_path=p_out,
                        client=client,
                        headers=headers,
                    )
                part_paths.append(p_out)
            return

        if job.audio_file_id:
            a_out = audio_dir / (job.audio_file_name or "master_audio.mp3")
            _download_drive_file_or_doc(
                settings,
                file_id=job.audio_file_id,
                mime_type="",
                out_path=a_out,
                client=client,
                headers=headers,
            )
            audio_path = a_out

        if job.srt_file_id:
            s_out = audio_dir / (job.srt_file_name or "subtitles.srt")
            _download_drive_file_or_doc(
                settings,
                file_id=job.srt_file_id,
                mime_type="",
                out_path=s_out,
                client=client,
                headers=headers,
            )
            srt_path = s_out

        for img in job.images:
            img_out = images_dir / img.name
            if not (img_out.exists() and img_out.stat().st_size > 500):
                _download_drive_file_or_doc(
                    settings,
                    file_id=img.id,
                    mime_type=img.mime_type,
                    out_path=img_out,
                    client=client,
                    headers=headers,
                )

    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            _run_downloads(client, headers)
    else:
        _run_downloads(None, None)

    return {
        "guide_text": guide_text,
        "upload_text": upload_text,
        "thumbnail_path": thumb_path,
        "audio_path": audio_path,
        "srt_path": srt_path,
        "images_dir": images_dir,
        "images_count": len(list(images_dir.iterdir())) if images_dir.exists() else 0,
        "parts_dir": parts_dir,
        "part_paths": part_paths,
    }


@dataclass(frozen=True)
class Drive2DStoryItem:
    bucket: str
    bucket_folder_name: str
    folder_id: str
    folder_name: str
    video_file_id: str
    video_file_name: str
    info_file_id: str = ""
    info_file_name: str = ""
    info_mime_type: str = ""


def choose_next_2d_animation_reel(
    settings: Settings,
    db: object,
    *,
    bucket: Literal["sarcastic", "emotional"] = "sarcastic",
    folder_name_override: str = "",
    force: bool = False,
) -> tuple[bool, Drive2DStoryItem | None]:
    """Find the next unuploaded 2D animated Reel subfolder under `AI Reel Agent Content / 2d story content`."""
    root_id = settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID
    if not root_id:
        return False, None
    root_children = list_drive_children(settings, root_id)
    anim_root = next(
        (
            c
            for c in root_children
            if c.is_folder
            and any(k in c.name.lower() for k in ("2d story", "2d anim", "2d_story", "2d_anim"))
        ),
        None,
    )
    if anim_root is None:
        return False, None

    bucket_keys = (
        ("sarcastic", "funny", "relatable")
        if bucket == "sarcastic"
        else ("emotional", "moral", "nostalgia")
    )
    bucket_dirs = list_drive_children(settings, anim_root.id)
    bucket_dir = next(
        (
            c
            for c in bucket_dirs
            if c.is_folder and any(k in c.name.lower() for k in bucket_keys)
        ),
        None,
    )
    if bucket_dir is None:
        return False, None

    edited_ids: set[str] = set()
    if not force and hasattr(db, "get_edited_drive_folder_ids"):
        edited_ids = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]

    override_low = (folder_name_override or "").strip().lower()
    override_compact = re.sub(r"[\s_\-]+", "", override_low)
    subfolders = sorted(
        [
            f
            for f in list_drive_children(settings, bucket_dir.id)
            if f.is_folder and not any(k in f.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
        ],
        key=lambda x: _natural_sort_key(x.name),
    )
    for sf in subfolders:
        if override_low:
            sf_low = sf.name.strip().lower()
            sf_compact = re.sub(r"[\s_\-]+", "", sf_low)
            if (
                sf_low != override_low
                and override_low not in sf_low
                and (not override_compact or override_compact not in sf_compact)
            ):
                continue
        if not force and sf.id in edited_ids:
            continue
        files = [c for c in list_drive_children(settings, sf.id) if not c.is_folder]
        vid = next((f for f in files if _is_yt_video(f)), None)
        if vid is None:
            continue
        if not force and vid.id in edited_ids:
            continue
        info = next(
            (
                f
                for f in files
                if any(k in f.name.lower() for k in ("reel_info", "upload", "caption", "info"))
                and (_is_google_doc_mime(f.mime_type) or f.name.lower().endswith((".txt", ".md")))
            ),
            None,
        )
        if info is None:
            info = next(
                (f for f in files if _is_google_doc_mime(f.mime_type) or f.name.lower().endswith((".txt", ".md"))),
                None,
            )
        return True, Drive2DStoryItem(
            bucket=bucket,
            bucket_folder_name=bucket_dir.name.strip(),
            folder_id=sf.id,
            folder_name=sf.name.strip(),
            video_file_id=vid.id,
            video_file_name=vid.name.strip(),
            info_file_id=info.id if info else "",
            info_file_name=info.name.strip() if info else "",
            info_mime_type=info.mime_type if info else "",
        )
    return True, None


def download_2d_animation_reel(
    settings: Settings,
    item: Drive2DStoryItem,
    dest_dir: Path,
) -> tuple[Path, str]:
    """Download a 2D animated Reel MP4 and export/read its `reel_info` text file."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    vid_path = dest_dir / (item.video_file_name or "reel.mp4")
    info_text = ""

    def _run_dl(client: httpx.Client | None, headers: dict[str, str] | None) -> None:
        nonlocal info_text
        _download_drive_file_or_doc(
            settings,
            file_id=item.video_file_id,
            mime_type="video/mp4",
            out_path=vid_path,
            client=client,
            headers=headers,
        )
        if item.info_file_id:
            info_out = dest_dir / "reel_info.txt"
            _download_drive_file_or_doc(
                settings,
                file_id=item.info_file_id,
                mime_type=item.info_mime_type,
                out_path=info_out,
                client=client,
                headers=headers,
                export_txt=True,
            )
            if info_out.exists():
                info_text = info_out.read_text(encoding="utf-8-sig", errors="replace")

    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            _run_dl(client, headers)
    else:
        _run_dl(None, None)

    return vid_path, info_text


# --- Education Reels Round-Robin Queue (`AI Reel Agent Content / education reels/`) ---

SEEDED_UPLOADED_EDUCATION_REELS: tuple[dict[str, str], ...] = (
    {
        "folder_id": "1fOR6kJ6Shw73MHfxaf9ihUWszXWdRNTT",
        "video_file_id": "17Xz8LplXgwCqL1EEryBAX1YLGsBeVjQO",
        "category": "tech",
        "folder_name": "tech/Science_Behind_Phone_Calls",
    },
)


def ensure_seeded_education_uploads(db: object) -> int:
    """Idempotently mark pre-uploaded Education Reels (e.g. Science_Behind_Phone_Calls) in DB."""
    if not (hasattr(db, "get_edited_drive_folder_ids") and hasattr(db, "record_drive_edit")):
        return 0
    existing = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]
    inserted = 0
    for rec in SEEDED_UPLOADED_EDUCATION_REELS:
        fid = rec["folder_id"].strip()
        if fid in existing:
            continue
        db.record_drive_edit(  # type: ignore[attr-defined]
            folder_id=fid,
            folder_name=rec["folder_name"],
            category_name=f"edu_reel:{rec['category']}",
            edit_style="education_drive_reel",
            destination="machines",
            music_title="original_edu_audio",
            video_path="pre_uploaded_manually",
        )
        existing.add(fid)
        inserted += 1
    return inserted


@dataclass(frozen=True)
class DriveEducationReelItem:
    category_folder_id: str
    category_folder_name: str
    folder_id: str
    folder_name: str
    video_file_id: str
    video_file_name: str
    info_file_id: str
    info_file_name: str
    info_mime_type: str
    total_categories: int
    categories_covered_in_cycle: int
    cycle_number: int


def choose_next_education_reel(
    settings: Settings,
    db: object,
    *,
    category_override: str = "",
    folder_override: str = "",
    force: bool = False,
) -> tuple[bool, DriveEducationReelItem | None, dict[str, object]]:
    """Select the next unuploaded Education Reel strictly rotating through all categories before repeating."""
    ensure_seeded_education_uploads(db)
    root_id = settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID
    if not root_id:
        return False, None, {}
    root_children = list_drive_children(settings, root_id)
    edu_root = next(
        (
            c
            for c in root_children
            if c.is_folder
            and any(k in c.name.lower() for k in ("education reel", "education_reel", "educational"))
        ),
        None,
    )
    if edu_root is None:
        return False, None, {}

    categories = sorted(
        [
            c
            for c in list_drive_children(settings, edu_root.id)
            if c.is_folder and not any(k in c.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
        ],
        key=lambda x: _natural_sort_key(x.name),
    )
    if not categories:
        return True, None, {"total_categories": 0, "cycle_number": 1, "categories_covered_in_cycle": 0}

    cat_stats: dict[str, tuple[int, str]] = {}
    if hasattr(db, "get_drive_category_upload_stats"):
        cat_stats = dict(db.get_drive_category_upload_stats(prefix="edu_reel:"))  # type: ignore[attr-defined]

    edited_ids: set[str] = set()
    if not force:
        if hasattr(db, "get_edited_drive_folder_ids"):
            edited_ids = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]
        for rec in SEEDED_UPLOADED_EDUCATION_REELS:
            edited_ids.add(rec["folder_id"])
            edited_ids.add(rec["video_file_id"])

    all_counts = [cat_stats.get(c.name.strip().lower(), (0, ""))[0] for c in categories]
    min_count = min(all_counts) if all_counts else 0
    cycle_number = min_count + 1
    covered_in_cycle = sum(1 for cnt in all_counts if cnt > min_count)
    stats_summary: dict[str, object] = {
        "total_categories": len(categories),
        "cycle_number": cycle_number,
        "categories_covered_in_cycle": covered_in_cycle,
        "category_counts": {c.name.strip(): cat_stats.get(c.name.strip().lower(), (0, ""))[0] for c in categories},
    }

    cat_ov_low = (category_override or "").strip().lower()
    cat_ov_compact = re.sub(r"[\s_\-]+", "", cat_ov_low)
    candidate_cats = []
    for c in categories:
        if cat_ov_low:
            cl = c.name.strip().lower()
            cc = re.sub(r"[\s_\-]+", "", cl)
            if cl != cat_ov_low and cat_ov_low not in cl and (not cat_ov_compact or cat_ov_compact not in cc):
                continue
        candidate_cats.append(c)

    # Strictly prefer lowest upload count, then oldest last_uploaded_at, then natural name order
    candidate_cats.sort(
        key=lambda c: (
            cat_stats.get(c.name.strip().lower(), (0, ""))[0],
            cat_stats.get(c.name.strip().lower(), (0, ""))[1],
            _natural_sort_key(c.name),
        )
    )

    folder_ov_low = (folder_override or "").strip().lower()
    folder_ov_compact = re.sub(r"[\s_\-]+", "", folder_ov_low)

    for cat in candidate_cats:
        subfolders = sorted(
            [
                f
                for f in list_drive_children(settings, cat.id)
                if f.is_folder and not any(k in f.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
            ],
            key=lambda x: _natural_sort_key(x.name),
        )
        for sf in subfolders:
            if folder_ov_low:
                sfl = sf.name.strip().lower()
                sfc = re.sub(r"[\s_\-]+", "", sfl)
                if sfl != folder_ov_low and folder_ov_low not in sfl and (not folder_ov_compact or folder_ov_compact not in sfc):
                    continue
            if not force and sf.id in edited_ids:
                continue
            files = [f for f in list_drive_children(settings, sf.id) if not f.is_folder]
            vid = next((f for f in files if _is_yt_video(f)), None)
            if vid is None:
                continue
            if not force and vid.id in edited_ids:
                continue
            info = next(
                (
                    f
                    for f in files
                    if any(k in f.name.lower() for k in ("reel_info", "upload", "caption", "info"))
                    and (_is_google_doc_mime(f.mime_type) or f.name.lower().endswith((".txt", ".md")))
                ),
                None,
            )
            if info is None:
                info = next(
                    (f for f in files if _is_google_doc_mime(f.mime_type) or f.name.lower().endswith((".txt", ".md"))),
                    None,
                )
            return (
                True,
                DriveEducationReelItem(
                    category_folder_id=cat.id,
                    category_folder_name=cat.name.strip(),
                    folder_id=sf.id,
                    folder_name=sf.name.strip(),
                    video_file_id=vid.id,
                    video_file_name=vid.name.strip(),
                    info_file_id=info.id if info else "",
                    info_file_name=info.name.strip() if info else "",
                    info_mime_type=info.mime_type if info else "",
                    total_categories=len(categories),
                    categories_covered_in_cycle=covered_in_cycle,
                    cycle_number=cycle_number,
                ),
                stats_summary,
            )

    return True, None, stats_summary


def download_education_reel(
    settings: Settings,
    item: DriveEducationReelItem,
    dest_dir: Path,
) -> tuple[Path, str]:
    """Download an Education Reel MP4 and export/read its `reel_info` text file."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    vid_path = dest_dir / (item.video_file_name or "edu_reel.mp4")
    info_text = ""

    def _run_dl(client: httpx.Client | None, headers: dict[str, str] | None) -> None:
        nonlocal info_text
        _download_drive_file_or_doc(
            settings,
            file_id=item.video_file_id,
            mime_type="video/mp4",
            out_path=vid_path,
            client=client,
            headers=headers,
        )
        if item.info_file_id:
            info_out = dest_dir / "reel_info.txt"
            _download_drive_file_or_doc(
                settings,
                file_id=item.info_file_id,
                mime_type=item.info_mime_type,
                out_path=info_out,
                client=client,
                headers=headers,
                export_txt=True,
            )
            if info_out.exists():
                info_text = info_out.read_text(encoding="utf-8-sig", errors="replace")

    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            _run_dl(client, headers)
    else:
        _run_dl(None, None)

    return vid_path, info_text


# --- Katha Noir Real Stories Biography Queue (`AI Reel Agent Content / Real Stories/`) ---

SEEDED_KATHA_NOIR_BIOGRAPHIES: tuple[dict[str, str], ...] = (
    {"folder_id": "1VMYCagXtvOKHgMxXfgtaOM6wfkTMd9c4", "folder_name": "CarryMinati"},
    {"folder_id": "1ZJmzD_SakVgpabENgRNKV5Soo70Vqt67", "folder_name": "APJ-Abdul-Kalam"},
    {"folder_id": "1OXIWd72Iqz-gITuSZLeZPIuDsg2bR2CN", "folder_name": "Rohit-Sharma"},
    {"folder_id": "1VhGZDAcV04auOH2X3BQhMG63NQQvamTu", "folder_name": "Elon-Musk"},
    {"folder_id": "1ojOY7RP6Xw2ZwJFCfdYFmerlM3cnvLXr", "folder_name": "Diljit-Dosanjh"},
    {"folder_id": "1jXjOKVJKgC3US3sVUvTPCzO-O4rdBMzE", "folder_name": "Elvish-Yadav"},
    {"folder_id": "1BXeGuOV3Ahed3Za-zVjWcWYsvtjVsM05", "folder_name": "MS-Dhoni"},
    {"folder_id": "1D0K4SqzEa8G-w-cYrn7zhaXViwb9WazY", "folder_name": "Sidhu-MooseWala"},
    {"folder_id": "1FR22NoGJaHmSwKF88oNGOhwqKmKxASNW", "folder_name": "Sidhu-MooseWala-TEST"},
    {"folder_id": "100EP8wnP4C7hhiTNwZa5hyvJ2Ilq-wy_", "folder_name": "Samay-Raina"},
    {"folder_id": "1-OVKay3kfBn2XmvK-NZWT5vaMp1VHmx0", "folder_name": "Alakh-Pandey"},
    {"folder_id": "1Zm4K9LD9iE0Zn7dubbcosocvnB6DNkn8", "folder_name": "Mortal"},
    {"folder_id": "1Yz110HFInHUdLi-yfgElunF0jwnZvcJm", "folder_name": "Ratan-Tata"},
    {"folder_id": "10BPATlk3-i1FJ2P2Ch7xeRQKzlPDxsZc", "folder_name": "Virat-Kohli"},
    {"folder_id": "1HBKpfJe4EHiI6WlMLKt39biTUov6xtw-", "folder_name": "Gullu"},
    {"folder_id": "1-wxPO_4eaS5prEBoUEpySX4DC8f2OXiU", "folder_name": "Qazi"},
    {"folder_id": "1FqZngN54ztxQKp1bXGt3SoKxGQtE6ENo", "folder_name": "Jonathan"},
    {"folder_id": "1WDkQzzmZpGvyC06Yh9_yagDlCQjDO8Xq", "folder_name": "Scout-Qazi-Gullu"},
    {"folder_id": "1Tp_JSqcoN1gQhkTtTY3xrrNVfDL3wSyU", "folder_name": "Shaheedi-Diwas"},
    {"folder_id": "1SOF0GIW_vpmN8f5bwGHHUIArgt5fA_ay", "folder_name": "Jonathan-Scout-Friendship"},
    {"folder_id": "1zAj0Ak6-bfsN5-g_9xBZsdYS2UfPg0V1", "folder_name": "ScoutOP"},
)


def ensure_seeded_katha_biographies(db: object) -> int:
    """Idempotently mark already-published Katha Noir biographies + TEST folders in DB."""
    if not (hasattr(db, "get_edited_drive_folder_ids") and hasattr(db, "record_drive_edit")):
        return 0
    existing = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]
    inserted = 0
    for rec in SEEDED_KATHA_NOIR_BIOGRAPHIES:
        fid = rec["folder_id"].strip()
        if fid in existing:
            continue
        db.record_drive_edit(  # type: ignore[attr-defined]
            folder_id=fid,
            folder_name=rec["folder_name"],
            category_name="katha_bio",
            edit_style="katha_noir_biography",
            destination="stories",
            music_title="original_bio_audio",
            video_path="pre_uploaded_on_ig",
        )
        existing.add(fid)
        inserted += 1
    return inserted


@dataclass(frozen=True)
class DriveBiographyItem:
    folder_id: str
    folder_name: str
    video_file_id: str
    video_file_name: str
    caption_file_id: str = ""
    caption_file_name: str = ""
    caption_mime_type: str = ""
    cover_file_id: str = ""
    cover_file_name: str = ""
    content_type: str = "biography"
    bucket_folder_name: str = ""


_KATHA_DOC_BUCKET_KEYWORDS: tuple[str, ...] = ("documentary", "documentaries", "documentry", "documntry", "docu")
_KATHA_BIO_BUCKET_KEYWORDS: tuple[str, ...] = ("biography", "biographies", "biopic", "biopics", "bio")


def _is_test_bio_folder(name: str) -> bool:
    low = (name or "").strip().lower()
    return low.endswith("-test") or low.endswith("_test") or " - test" in low


def choose_next_katha_biography(
    settings: Settings,
    db: object,
    *,
    content_type: Literal["biography", "documentary"] = "biography",
    folder_override: str = "",
    force: bool = False,
) -> tuple[bool, DriveBiographyItem | None]:
    """Select the next unuploaded Katha Noir Biography or Documentary under `Real Stories/`."""
    eff_type: Literal["biography", "documentary"] = (
        "documentary" if str(content_type or "").strip().lower().startswith("doc") else "biography"
    )
    ensure_seeded_katha_biographies(db)
    root_id = settings.drive_root_folder_id.strip() or DRIVE_ROOT_FOLDER_ID
    if not root_id:
        return False, None
    root_children = list_drive_children(settings, root_id)
    stories_root = next(
        (
            c
            for c in root_children
            if c.is_folder
            and any(k in c.name.lower() for k in ("real stories", "real_stories", "real story"))
        ),
        None,
    )
    if stories_root is None:
        return False, None

    rs_children = list_drive_children(settings, stories_root.id)
    doc_bucket = next(
        (c for c in rs_children if c.is_folder and any(k in c.name.lower() for k in _KATHA_DOC_BUCKET_KEYWORDS)),
        None,
    )
    bio_bucket = next(
        (c for c in rs_children if c.is_folder and any(k in c.name.lower() for k in _KATHA_BIO_BUCKET_KEYWORDS)),
        None,
    )

    bucket_folder_name = ""
    if eff_type == "documentary":
        if doc_bucket is None:
            return False, None
        bucket_folder_name = doc_bucket.name.strip()
        raw_subfolders = list_drive_children(settings, doc_bucket.id)
    else:
        if bio_bucket is not None:
            bucket_folder_name = bio_bucket.name.strip()
            raw_subfolders = list_drive_children(settings, bio_bucket.id)
        else:
            # Backwards compatibility with flat `Real Stories/<Person>/` layout
            bucket_folder_name = stories_root.name.strip()
            raw_subfolders = [
                c for c in rs_children if doc_bucket is None or c.id != doc_bucket.id
            ]

    edited_ids: set[str] = set()
    if not force:
        if hasattr(db, "get_edited_drive_folder_ids"):
            edited_ids = set(db.get_edited_drive_folder_ids())  # type: ignore[attr-defined]
        for rec in SEEDED_KATHA_NOIR_BIOGRAPHIES:
            edited_ids.add(rec["folder_id"])

    override_low = (folder_override or "").strip().lower()
    override_compact = re.sub(r"[\s_\-]+", "", override_low)

    subfolders = sorted(
        [
            f
            for f in raw_subfolders
            if f.is_folder
            and not any(k in f.name.lower() for k in ARCHIVE_FOLDER_KEYWORDS)
            and (override_low or not _is_test_bio_folder(f.name))
        ],
        key=lambda x: _natural_sort_key(x.name),
    )

    preferred_vid_token = "documentary" if eff_type == "documentary" else "biography"

    for sf in subfolders:
        if override_low:
            sfl = sf.name.strip().lower()
            sfc = re.sub(r"[\s_\-]+", "", sfl)
            if (
                sfl != override_low
                and override_low not in sfl
                and (not override_compact or override_compact not in sfc)
            ):
                continue
        if not force and sf.id in edited_ids:
            continue
        files = [f for f in list_drive_children(settings, sf.id) if not f.is_folder]
        vid = next(
            (f for f in files if _is_yt_video(f) and preferred_vid_token in f.name.lower()),
            None,
        ) or next((f for f in files if _is_yt_video(f)), None)
        if vid is None:
            continue
        if not force and vid.id in edited_ids:
            continue

        cap_file = next(
            (
                f
                for f in files
                if any(k in f.name.lower() for k in ("caption", "script_and_caption", "reel_info"))
                and (_is_google_doc_mime(f.mime_type) or f.name.lower().endswith((".txt", ".md")))
            ),
            None,
        )
        if cap_file is None:
            cap_file = next(
                (
                    f
                    for f in files
                    if "youtube_info" in f.name.lower()
                    and (_is_google_doc_mime(f.mime_type) or f.name.lower().endswith((".txt", ".md")))
                ),
                None,
            )

        cover_file = next(
            (
                f
                for f in files
                if "cover" in f.name.lower()
                and (
                    f.mime_type.lower().startswith("image/")
                    or Path(f.name).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
                )
            ),
            None,
        )
        return (
            True,
            DriveBiographyItem(
                folder_id=sf.id,
                folder_name=sf.name.strip(),
                video_file_id=vid.id,
                video_file_name=vid.name.strip(),
                caption_file_id=cap_file.id if cap_file else "",
                caption_file_name=cap_file.name.strip() if cap_file else "",
                caption_mime_type=cap_file.mime_type if cap_file else "",
                cover_file_id=cover_file.id if cover_file else "",
                cover_file_name=cover_file.name.strip() if cover_file else "",
                content_type=eff_type,
                bucket_folder_name=bucket_folder_name,
            ),
        )

    return True, None


def download_katha_biography(
    settings: Settings,
    item: DriveBiographyItem,
    dest_dir: Path,
) -> tuple[Path, str, Path | None]:
    """Download a Katha Noir biography MP4, optional caption doc, and optional cover image."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    vid_path = dest_dir / (item.video_file_name or "biography_reel.mp4")
    caption_text = ""
    cover_path: Path | None = None

    def _run_dl(client: httpx.Client | None, headers: dict[str, str] | None) -> None:
        nonlocal caption_text, cover_path
        _download_drive_file_or_doc(
            settings,
            file_id=item.video_file_id,
            mime_type="video/mp4",
            out_path=vid_path,
            client=client,
            headers=headers,
        )
        if item.caption_file_id:
            cap_out = dest_dir / "caption_info.txt"
            _download_drive_file_or_doc(
                settings,
                file_id=item.caption_file_id,
                mime_type=item.caption_mime_type,
                out_path=cap_out,
                client=client,
                headers=headers,
                export_txt=True,
            )
            if cap_out.exists():
                caption_text = cap_out.read_text(encoding="utf-8-sig", errors="replace")
        if item.cover_file_id:
            ext = Path(item.cover_file_name).suffix.lower() or ".jpg"
            c_out = dest_dir / f"drive_cover{ext}"
            _download_drive_file_or_doc(
                settings,
                file_id=item.cover_file_id,
                mime_type="",
                out_path=c_out,
                client=client,
                headers=headers,
            )
            if c_out.exists() and c_out.stat().st_size > 1000:
                cover_path = c_out

    if settings.has_drive_api:
        token = _get_drive_access_token(settings)
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(timeout=180.0, follow_redirects=True) as client:
            _run_dl(client, headers)
    else:
        _run_dl(None, None)

    return vid_path, caption_text, cover_path
