"""Ephemeral cloud storage client (Cloudflare R2 / S3-compatible) for Meta media pulls."""

from __future__ import annotations

from datetime import datetime, timezone
import io
import sqlite3
from pathlib import Path
from typing import Iterable
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from PIL import Image

from insta_agent.config import Settings


class R2StorageError(RuntimeError):
    """Raised when R2/S3 configuration or upload fails."""


class R2Storage:
    """Uploads rendered MP4 + cover assets to Cloudflare R2 / S3 and returns public URLs."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        if not settings.has_r2:
            raise R2StorageError(
                "R2_ENDPOINT_URL, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, and R2_BUCKET_NAME "
                "must be set in .env for cloud upload."
            )
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.r2_endpoint_url,
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key,
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )

    def upload_reel_assets(
        self,
        reel_id: int,
        video_path: Path,
        cover_path: Path | None = None,
    ) -> dict[str, str]:
        """Upload video (and optional cover) and return {'video_url', 'cover_url', 'keys'}."""
        date_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        video_key = f"reels/{date_prefix}/{reel_id}/{video_path.name}"
        self._client.upload_file(
            str(video_path),
            self.settings.r2_bucket_name,
            video_key,
            ExtraArgs={"ContentType": "video/mp4"},
        )
        result: dict[str, str] = {
            "video_key": video_key,
            "video_url": self._public_url(video_key),
        }

        if cover_path and cover_path.exists():
            if cover_path.suffix.lower() in {".jpg", ".jpeg"}:
                cover_key = f"reels/{date_prefix}/{reel_id}/{cover_path.name}"
                self._client.upload_file(
                    str(cover_path),
                    self.settings.r2_bucket_name,
                    cover_key,
                    ExtraArgs={"ContentType": "image/jpeg"},
                )
            else:
                cover_key = f"reels/{date_prefix}/{reel_id}/cover.jpg"
                buf = io.BytesIO()
                with Image.open(cover_path) as img:
                    img.convert("RGB").save(buf, format="JPEG", quality=92)
                self._client.put_object(
                    Bucket=self.settings.r2_bucket_name,
                    Key=cover_key,
                    Body=buf.getvalue(),
                    ContentType="image/jpeg",
                )
            result["cover_key"] = cover_key
            result["cover_url"] = self._public_url(cover_key)
        return result

    def upload_video_file(self, video_path: Path, prefix: str = "telegram-fallback") -> str:
        """Upload an MP4 file directly to R2 and return its public URL."""
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
        key = f"reels/{prefix}/{stamp}_{uuid.uuid4().hex[:6]}_{video_path.name}"
        self._client.upload_file(
            str(video_path),
            self.settings.r2_bucket_name,
            key,
            ExtraArgs={"ContentType": "video/mp4"},
        )
        return self._public_url(key)

    def _public_url(self, key: str) -> str:
        base = self.settings.r2_public_base_url.strip().rstrip("/")
        if base:
            return f"{base}/{key}"
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.settings.r2_bucket_name, "Key": key},
            ExpiresIn=3600,
        )

    def delete_objects(self, keys: Iterable[str]) -> None:
        to_delete = [{"Key": k} for k in keys if k]
        if not to_delete:
            return
        self._client.delete_objects(
            Bucket=self.settings.r2_bucket_name,
            Delete={"Objects": to_delete},
        )

    @staticmethod
    def state_db_key(account: str) -> str:
        """Return R2 object key for persistent SQLite state per account."""
        return "state/agent.db" if account == "en" else f"state/agent_{account}.db"

    def download_state_db(self, account: str, local_db_path: Path) -> bool:
        """Download account SQLite DB from R2 if present; return False on first run."""
        local_db_path.parent.mkdir(parents=True, exist_ok=True)
        key = self.state_db_key(account)
        try:
            self._client.download_file(self.settings.r2_bucket_name, key, str(local_db_path))
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code") or "")
            if code in {"NoSuchKey", "404", "NotFound"}:
                return False
            raise
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{local_db_path}{suffix}")
            if sidecar.exists():
                sidecar.unlink()
        return True

    def upload_state_db(self, account: str, local_db_path: Path) -> str:
        """Checkpoint WAL and upload account SQLite DB to R2 for persistent CI state."""
        key = self.state_db_key(account)
        if not local_db_path.exists():
            return key
        conn = sqlite3.connect(local_db_path, timeout=30.0)
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            conn.commit()
        finally:
            conn.close()
        self._client.upload_file(
            str(local_db_path),
            self.settings.r2_bucket_name,
            key,
            ExtraArgs={"ContentType": "application/x-sqlite3"},
        )
        return key
