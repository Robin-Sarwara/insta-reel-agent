"""Instagram Graph API client covering Audio, Discovery, Publishing, Insights & Tokens."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import httpx

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.models import AudioTrack, ReelInsights

logger = logging.getLogger(__name__)


class InstagramAPIError(RuntimeError):
    """Raised when the Meta / Instagram Graph API returns an error."""


class InstagramClient:
    """Thin, explicit HTTP wrapper around Meta Graph API for Instagram Reels."""

    def __init__(self, settings: Settings, db: Database | None = None) -> None:
        self.settings = settings
        self.db = db
        self.base_url = f"https://graph.facebook.com/{settings.meta_graph_version}"
        self.ig_base_url = "https://graph.instagram.com"
        self._http = httpx.Client(timeout=30.0)

    def close(self) -> None:
        self._http.close()

    def _require_credentials(self) -> None:
        if not self.settings.has_meta:
            raise InstagramAPIError(
                "META_ACCESS_TOKEN and IG_USER_ID must be configured in .env."
            )

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        resp = self._http.request(method, url, params=params, data=data)
        try:
            payload = resp.json()
        except Exception:
            payload = {"raw": resp.text}
        if resp.status_code >= 400 or "error" in payload:
            err = payload.get("error", payload)
            raise InstagramAPIError(f"Meta API error ({resp.status_code}): {err}")
        return payload

    # --- Phase 4: Native Instagram Audio API (/ig_audio) ---

    def fetch_trending_audio(
        self,
        audio_type: str = "music",
        search_query: str | None = None,
    ) -> list[AudioTrack]:
        """Query Meta's /ig_audio endpoint (requires Facebook Login + linked FB Page)."""
        self._require_credentials()
        if self.settings.meta_auth_mode != "facebook_login":
            return []

        params: dict[str, Any] = {
            "audio_type": audio_type,
            "user_id": self.settings.ig_user_id,
            "access_token": self.settings.meta_access_token,
        }
        if search_query:
            params["search_query"] = search_query

        data = self._request("GET", f"{self.base_url}/ig_audio", params=params)
        tracks: list[AudioTrack] = []
        for item in data.get("audio", []):
            audio_id = str(item.get("audio_id", "")).strip()
            if not audio_id:
                continue
            tracks.append(
                AudioTrack(
                    audio_id=audio_id,
                    source="ig_audio",
                    title=str(item.get("title") or "Untitled Track"),
                    artist=str(item.get("display_artist") or "Unknown"),
                    duration_ms=int(item.get("duration_in_ms") or 0),
                    mood_tags=[search_query] if search_query else ["trending"],
                    download_url=item.get("download_url"),
                    preview_link=(
                        str(item.get("on_platform_audio_preview_link") or "").strip()
                        or f"https://www.instagram.com/reels/audio/{audio_id}/"
                    ),
                )
            )
        return tracks

    def fetch_audio_by_id(self, audio_id: str) -> AudioTrack | None:
        """Fetch metadata and fresh stream URL for a specific Instagram audio_id."""
        self._require_credentials()
        if self.settings.meta_auth_mode != "facebook_login":
            return None
        clean_id = re.sub(r"\D", "", str(audio_id or "").strip())
        if len(clean_id) < 8:
            return None
        try:
            data = self._request(
                "GET",
                f"{self.base_url}/{clean_id}",
                params={
                    "user_id": self.settings.ig_user_id,
                    "access_token": self.settings.meta_access_token,
                },
            )
            resolved_id = str(data.get("audio_id") or data.get("id") or clean_id).strip()
            return AudioTrack(
                audio_id=resolved_id,
                source="ig_audio",
                title=str(data.get("title") or f"IG Audio {resolved_id}"),
                artist=str(data.get("display_artist") or "Unknown"),
                duration_ms=int(data.get("duration_in_ms") or 0),
                mood_tags=["custom_pick"],
                download_url=data.get("download_url"),
                preview_link=(
                    str(data.get("on_platform_audio_preview_link") or "").strip()
                    or f"https://www.instagram.com/reels/audio/{resolved_id}/"
                ),
            )
        except Exception as exc:
            logger.warning("Direct Meta audio lookup failed for %s: %s", clean_id, exc)
            return None

    # --- Trend Radar: Business Discovery & Hashtag Top Media ---

    def fetch_competitor_media(self, username: str, limit: int = 20) -> dict[str, Any]:
        """Fetch public profile + recent media metrics for a creator/business account."""
        self._require_credentials()
        clean_user = username.strip().lstrip("@")
        fields = (
            f"business_discovery.username({clean_user})"
            f"{{followers_count,media_count,media.limit({limit})"
            f"{{id,caption,like_count,comments_count,media_type,timestamp,permalink}}}}"
        )
        data = self._request(
            "GET",
            f"{self.base_url}/{self.settings.ig_user_id}",
            params={
                "fields": fields,
                "access_token": self.settings.meta_access_token,
            },
        )
        return data.get("business_discovery", {})

    def search_hashtag_top_media(self, hashtag: str, limit: int = 15) -> list[dict[str, Any]]:
        """Query top media for a hashtag while enforcing Meta's 30-hashtag / 7-day cap."""
        self._require_credentials()
        tag = hashtag.strip().lstrip("#").lower()
        if not tag:
            return []

        if self.db is not None and not self.db.can_query_hashtag(tag):
            return []

        hashtag_id = self.db.get_cached_hashtag_id(tag) if self.db else None
        if not hashtag_id:
            res = self._request(
                "GET",
                f"{self.base_url}/ig_hashtag_search",
                params={
                    "user_id": self.settings.ig_user_id,
                    "q": tag,
                    "access_token": self.settings.meta_access_token,
                },
            )
            items = res.get("data", [])
            if not items:
                return []
            hashtag_id = str(items[0]["id"])

        if self.db is not None:
            self.db.record_hashtag_query(tag, hashtag_id)

        top_res = self._request(
            "GET",
            f"{self.base_url}/{hashtag_id}/top_media",
            params={
                "user_id": self.settings.ig_user_id,
                "fields": "id,caption,media_type,like_count,comments_count,permalink,timestamp",
                "limit": limit,
                "access_token": self.settings.meta_access_token,
            },
        )
        return top_res.get("data", [])

    # --- Phase 6: Reel Container Creation, Poll & Publish ---

    def create_reel_container(
        self,
        *,
        video_url: str,
        caption: str,
        cover_url: str | None = None,
        audio_id: str | None = None,
        audio_volume: int = 100,
        video_volume: int = 0,
        is_trial: bool = False,
        graduation_strategy: str = "SS_PERFORMANCE",
    ) -> str:
        """Create an Instagram Reel container and return its creation/container ID."""
        self._require_credentials()
        data: dict[str, Any] = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true",
            "access_token": self.settings.meta_access_token,
        }
        if cover_url:
            data["cover_url"] = cover_url
        if audio_id:
            data["audio_configuration"] = json.dumps(
                {
                    "audio_id": audio_id,
                    "audio_volume": int(audio_volume),
                    "video_volume": int(video_volume),
                    "should_loop_audio": True,
                }
            )
        if is_trial:
            data["trial_params"] = json.dumps({"graduation_strategy": graduation_strategy})

        endpoint = (
            f"{self.ig_base_url}/{self.settings.meta_graph_version}/{self.settings.ig_user_id}/media"
            if self.settings.meta_auth_mode == "instagram_login"
            else f"{self.base_url}/{self.settings.ig_user_id}/media"
        )
        res = self._request("POST", endpoint, data=data)
        container_id = res.get("id")
        if not container_id:
            raise InstagramAPIError(f"Missing container id in response: {res}")
        return str(container_id)

    def poll_container_status(
        self,
        container_id: str,
        interval_sec: int = 10,
        timeout_sec: int = 300,
    ) -> str:
        """Poll container status every `interval_sec` until FINISHED or error."""
        self._require_credentials()
        endpoint = (
            f"{self.ig_base_url}/{self.settings.meta_graph_version}/{container_id}"
            if self.settings.meta_auth_mode == "instagram_login"
            else f"{self.base_url}/{container_id}"
        )
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            res = self._request(
                "GET",
                endpoint,
                params={
                    "fields": "status_code,status",
                    "access_token": self.settings.meta_access_token,
                },
            )
            status_code = str(res.get("status_code") or "").upper()
            if status_code == "FINISHED":
                return status_code
            if status_code in {"ERROR", "EXPIRED"}:
                raise InstagramAPIError(f"Container {container_id} failed: {res}")
            time.sleep(interval_sec)
        raise InstagramAPIError(f"Timed out waiting for container {container_id} to finish.")

    def publish_container(self, container_id: str) -> str:
        """Publish a FINISHED Reel container and return the live IG media ID."""
        self._require_credentials()
        endpoint = (
            f"{self.ig_base_url}/{self.settings.meta_graph_version}/{self.settings.ig_user_id}/media_publish"
            if self.settings.meta_auth_mode == "instagram_login"
            else f"{self.base_url}/{self.settings.ig_user_id}/media_publish"
        )
        res = self._request(
            "POST",
            endpoint,
            data={
                "creation_id": container_id,
                "access_token": self.settings.meta_access_token,
            },
        )
        media_id = res.get("id")
        if not media_id:
            raise InstagramAPIError(f"Missing media id after publish: {res}")
        return str(media_id)

    def get_media_permalink(self, media_id: str) -> str | None:
        """Fetch permalink URL for a published IG media object, returning None on failure."""
        self._require_credentials()
        endpoint = (
            f"{self.ig_base_url}/{self.settings.meta_graph_version}/{media_id}"
            if self.settings.meta_auth_mode == "instagram_login"
            else f"{self.base_url}/{media_id}"
        )
        try:
            res = self._request(
                "GET",
                endpoint,
                params={
                    "fields": "id,permalink,shortcode",
                    "access_token": self.settings.meta_access_token,
                },
            )
            permalink = res.get("permalink")
            return str(permalink) if permalink else None
        except Exception:
            return None

    # --- Phase 7: Insights (v22+ unified `views` metric) & Token Renewal ---

    def get_media_insights(self, media_id: str) -> ReelInsights:
        """Fetch Reels insights using v22+ `views` (not deprecated `plays`)."""
        self._require_credentials()
        metrics = (
            "views,reach,likes,shares,saved,"
            "ig_reels_avg_watch_time,ig_reels_video_view_total_time"
        )
        endpoint = (
            f"{self.ig_base_url}/{self.settings.meta_graph_version}/{media_id}/insights"
            if self.settings.meta_auth_mode == "instagram_login"
            else f"{self.base_url}/{media_id}/insights"
        )
        res = self._request(
            "GET",
            endpoint,
            params={
                "metric": metrics,
                "access_token": self.settings.meta_access_token,
            },
        )
        parsed: dict[str, int] = {}
        for item in res.get("data", []):
            name = str(item.get("name", ""))
            values = item.get("values") or []
            val = values[0].get("value", 0) if values else 0
            parsed[name] = int(val or 0)

        views = parsed.get("views", 0)
        reach = parsed.get("reach", 0)
        likes = parsed.get("likes", 0)
        shares = parsed.get("shares", 0)
        saved = parsed.get("saved", 0)
        replay_ratio = round(views / reach, 3) if reach > 0 else 0.0
        engagement_score = (
            ((shares * 3 + saved * 2 + likes) / max(reach, 1))
            + 0.15 * max(replay_ratio - 1.0, 0.0)
        )
        return ReelInsights(
            media_id=media_id,
            views=views,
            reach=reach,
            likes=likes,
            shares=shares,
            saved=saved,
            avg_watch_time_ms=parsed.get("ig_reels_avg_watch_time", 0),
            total_view_time_ms=parsed.get("ig_reels_video_view_total_time", 0),
            replay_ratio=replay_ratio,
            engagement_score=round(engagement_score, 5),
        )

    def check_or_refresh_token(self) -> dict[str, Any]:
        """Refresh token (Instagram Login) or inspect token expiry (Facebook Login)."""
        self._require_credentials()
        if self.settings.meta_auth_mode == "instagram_login":
            res = self._request(
                "GET",
                f"{self.ig_base_url}/refresh_access_token",
                params={
                    "grant_type": "ig_refresh_token",
                    "access_token": self.settings.meta_access_token,
                },
            )
            return {
                "mode": "instagram_login",
                "refreshed": True,
                "access_token": res.get("access_token"),
                "expires_in_seconds": res.get("expires_in"),
            }

        # Facebook Login: inspect token metadata via /debug_token if app credentials exist
        if self.settings.meta_app_id and self.settings.meta_app_secret:
            app_token = f"{self.settings.meta_app_id}|{self.settings.meta_app_secret}"
            res = self._request(
                "GET",
                f"{self.base_url}/debug_token",
                params={
                    "input_token": self.settings.meta_access_token,
                    "access_token": app_token,
                },
            )
            data = res.get("data", {})
            expires_at = int(data.get("expires_at") or 0)
            days_left = (
                round((expires_at - time.time()) / 86400.0, 1) if expires_at > 0 else None
            )
            return {
                "mode": "facebook_login",
                "refreshed": False,
                "is_valid": bool(data.get("is_valid", False)),
                "type": data.get("type"),
                "expires_at": expires_at,
                "days_left": days_left,
            }

        return {
            "mode": "facebook_login",
            "refreshed": False,
            "note": "Set META_APP_ID and META_APP_SECRET to inspect Page/User token expiry.",
        }
