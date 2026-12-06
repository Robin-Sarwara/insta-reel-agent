"""Configuration and domain constants for the Instagram Reel Agent."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PillarName = Literal["motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal"]
LanguageName = Literal["en", "hi"]
AccountKey = Literal["en", "hi"]
StylePresetName = Literal["dark_minimal", "cinematic_film", "midnight_glow"]

PILLAR_CONFIG: dict[str, dict[str, str]] = {
    "motivational": {
        "schedule_time": "09:00",
        "description": (
            "Quiet motivation, self-respect, discipline, and comeback energy. "
            "Grounded, mature, never loud hustle-bro clichés."
        ),
        "visual_tone": "moody dawn, solitary silhouette, architectural concrete, warm amber rim light",
        "audio_mood": "cinematic inspiring ambient piano",
    },
    "emotional": {
        "schedule_time": "15:00",
        "description": (
            "Relatable overthinking, quiet human truths, emotional maturity, and late-afternoon "
            "self-reflection that makes people say 'why is this so accurate'."
        ),
        "visual_tone": "rain-streaked window, city bokeh at dusk, quiet empty train seat, soft blue shadows",
        "audio_mood": "melancholic lofi piano soft ambient",
    },
    "heartbreak": {
        "schedule_time": "21:00",
        "description": (
            "Heartbreak, outgrowing someone, unspoken goodbyes, and healing in silence. "
            "Vulnerable and sharp, built for late-night Story reshares."
        ),
        "visual_tone": "midnight rain on dark asphalt, lonely streetlamp glow, ocean waves under moonlight",
        "audio_mood": "sad slow ambient strings nocturnal",
    },
    "nostalgia": {
        "schedule_time": "03:00",
        "description": (
            "Childhood memories, growing up, missing simpler times, old friends, and "
            "bittersweet golden-hour nostalgia built for Saves and DM shares."
        ),
        "visual_tone": "warm golden hour sunset clouds, quiet evening park bench, vintage 35mm dusk street, soft nostalgic glow",
        "audio_mood": "warm nostalgic ambient piano",
    },
    "travel": {
        "schedule_time": "12:00",
        "description": (
            "Soulful travel, wanderlust, quiet escapes, solo journeys, and perspective-shifting "
            "moments on the open road. Cinematic, poetic, grounded — never cheesy bucket-list clichés."
        ),
        "visual_tone": "misty mountain highway at golden hour, coastal cliffs at dusk, train window overlooking valleys, cinematic warm-teal contrast",
        "audio_mood": "uplifting cinematic wanderlust acoustic piano",
    },
    "love": {
        "schedule_time": "20:00",
        "description": (
            "Deep, poetic, soulful love, quiet devotion, longing, and romance that makes people "
            "immediately tag or DM their favorite person. Timeless and heartfelt, never cheesy."
        ),
        "visual_tone": "warm golden hour dusk sky, soft candlelit rain window, silhouette under twilight stars, dreamy 35mm romantic cinema contrast",
        "audio_mood": "soulful romantic acoustic guitar piano",
    },
    "betrayal": {
        "schedule_time": "21:30",
        "description": (
            "Quiet betrayal, realizing fake friends or someone you trusted was never truly yours, "
            "two-faced loyalty, and silent realization. Sharp, raw, immediately saveable & shareable."
        ),
        "visual_tone": "dark rainy city crossing at midnight, cold neon reflections on wet asphalt, solitary moody shadows",
        "audio_mood": "dark betrayal realization lofi vocal",
    },
}

STYLE_PRESETS: dict[str, dict[str, object]] = {
    "dark_minimal": {
        "font_role": "poppins",
        "overlay_tint": (6, 8, 14, 115),
        "hook_color": (248, 250, 252, 255),
        "payoff_color": (212, 220, 232, 255),
        "accent_line": False,
        "grain_strength": 6,
    },
    "cinematic_film": {
        "font_role": "playfair",
        "overlay_tint": (12, 10, 8, 125),
        "hook_color": (250, 245, 236, 255),
        "payoff_color": (235, 218, 185, 255),
        "accent_line": True,
        "grain_strength": 14,
    },
    "midnight_glow": {
        "font_role": "lora",
        "overlay_tint": (8, 10, 22, 130),
        "hook_color": (255, 255, 255, 255),
        "payoff_color": (186, 214, 255, 255),
        "accent_line": True,
        "grain_strength": 8,
    },
}


class Settings(BaseSettings):
    """Application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Gemini & Imagen
    gemini_api_key: str = ""
    gemini_text_model: str = "gemini-3.5-flash-lite"
    gemini_utility_model: str = "gemini-3.5-flash-lite"
    enable_google_search_quotes: bool = False
    imagen_model: str = "imagen-4.0-fast-generate-001"
    gemini_image_fallback_model: str = "gemini-2.5-flash-image"

    # Visual provider: cloudflare_flux | pixabay_video | gemini_image | imagen | pexels_video | mix
    visual_provider: Literal[
        "cloudflare_flux", "pixabay_video", "gemini_image", "imagen", "pexels_video", "mix"
    ] = "mix"

    # Cloudflare Workers AI (FREE 10k Neurons/day; hard daily safety cap keeps usage free)
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_flux_model: str = "@cf/black-forest-labs/flux-1-schnell"
    cloudflare_flux_steps: int = 4
    cloudflare_max_images_per_day: int = 40

    # Optional external B-roll providers
    pexels_api_key: str = ""
    pixabay_api_key: str = ""

    # Meta / Instagram Graph API
    meta_auth_mode: Literal["facebook_login", "instagram_login"] = "facebook_login"
    meta_graph_version: str = "v22.0"
    meta_access_token: str = ""
    meta_app_id: str = ""
    meta_app_secret: str = ""
    ig_user_id: str = ""

    # Publishing flags
    enable_native_ig_audio: bool = True
    enable_trial_reels: bool = True
    trial_graduation_strategy: Literal["SS_PERFORMANCE", "MANUAL"] = "SS_PERFORMANCE"

    # Trend radar inputs (English primary account)
    competitor_watchlist: str = ""
    niche_hashtags: str = "quotes,heartbreak,motivation,deepquotes,mindset,healing,nostalgia"

    # Second Instagram Account (Hindi quotes page)
    hi_ig_user_id: str = ""
    hi_meta_access_token: str = ""
    hi_competitor_watchlist: str = ""
    hi_niche_hashtags: str = "hindiquotes,shayari,bachpan,yaadein,dilkibaat,motivationhindi"
    account_key: AccountKey = "en"

    # Ephemeral Cloud Storage (Cloudflare R2 / S3-compatible)
    r2_endpoint_url: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = ""
    r2_public_base_url: str = ""

    # Telegram alerts
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    require_telegram_approval: bool = False
    telegram_approval_timeout_sec: int = 600
    telegram_approval_max_rounds: int = 3
    telegram_audio_timeout_sec: int = 300
    telegram_audio_max_rounds: int = 3

    # Paths & runtime
    ffmpeg_path: str = ""
    output_dir: Path = Field(default=Path("output"))
    data_dir: Path = Field(default=Path("data"))
    assets_dir: Path = Field(default=Path("assets"))
    timezone: str = "Asia/Kolkata"
    dry_run_default: bool = True

    @property
    def db_path(self) -> Path:
        filename = "agent.db" if self.account_key == "en" else f"agent_{self.account_key}.db"
        return self.data_dir / filename

    def for_account(self, account: AccountKey) -> "Settings":
        """Return a scoped Settings copy for either the English ('en') or Hindi ('hi') IG account."""
        if account == "en":
            return self.model_copy(update={"account_key": "en"})
        return self.model_copy(
            update={
                "account_key": "hi",
                "ig_user_id": self.hi_ig_user_id or self.ig_user_id,
                "meta_access_token": self.hi_meta_access_token or self.meta_access_token,
                "competitor_watchlist": self.hi_competitor_watchlist,
                "niche_hashtags": self.hi_niche_hashtags,
            }
        )

    @property
    def watchlist_usernames(self) -> list[str]:
        return [u.strip().lstrip("@") for u in self.competitor_watchlist.split(",") if u.strip()]

    @property
    def hashtag_list(self) -> list[str]:
        return [h.strip().lstrip("#").lower() for h in self.niche_hashtags.split(",") if h.strip()]

    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def has_meta(self) -> bool:
        return bool(self.meta_access_token.strip() and self.ig_user_id.strip())

    @property
    def has_r2(self) -> bool:
        return bool(
            self.r2_endpoint_url.strip()
            and self.r2_access_key_id.strip()
            and self.r2_secret_access_key.strip()
            and self.r2_bucket_name.strip()
        )

    @property
    def has_telegram(self) -> bool:
        return bool(self.telegram_bot_token.strip() and self.telegram_chat_id.strip())

    @property
    def has_pexels(self) -> bool:
        return bool(self.pexels_api_key.strip())

    @property
    def has_pixabay(self) -> bool:
        return bool(self.pixabay_api_key.strip())

    @property
    def has_cloudflare_ai(self) -> bool:
        return bool(self.cloudflare_account_id.strip() and self.cloudflare_api_token.strip())

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "fonts").mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "music").mkdir(parents=True, exist_ok=True)
        for p in ("motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal"):
            (self.assets_dir / "videos" / p).mkdir(parents=True, exist_ok=True)
            (self.assets_dir / "music" / p).mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance and ensure local folders exist."""
    settings = Settings()
    settings.ensure_directories()
    return settings


def resolve_ffmpeg_exe(settings: Settings | None = None) -> str:
    """Resolve the FFmpeg executable path (env override or imageio-ffmpeg bundle)."""
    cfg = settings or get_settings()
    if cfg.ffmpeg_path.strip():
        return cfg.ffmpeg_path.strip()
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()
