"""Configuration and domain constants for the Instagram Reel Agent."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PillarName = Literal["motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace", "lyrics"]
LanguageName = Literal["en", "hi"]
AccountKey = Literal["en", "hi"]
StylePresetName = Literal[
    "dark_minimal",
    "cinematic_film",
    "midnight_glow",
    "whisper_minimal",
    "poetic_serif",
    "golden_editorial",
    "typewriter_indie",
    "diary_handwritten",
]
ReelTemplateName = Literal["minimal_single", "scenic_montage", "black_drop", "cinema_letterbox", "rapid_list", "lyric_sync"]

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
            "Warm childhood memories, joyful simpler times, pure friendship moments, and feel-good "
            "golden-hour nostalgia built for Saves and DM shares with old friends."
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
            "Warm, poetic, uplifting love, comforting companionship, genuine affection, and romance that makes people "
            "happily tag or DM their favorite person. Heartfelt and glowing, never sad heartbreak."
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
    "relatable": {
        "schedule_time": "15:15",
        "description": (
            "Effortless everyday relatable truths, chill peaceful escapes, dry adulting humor, silent maturity, "
            "and punchy 2-part '?' scroll-stoppers (short relatable question -> witty, peaceful, or chill scenic payoff). "
            "Keep it calm, grounded, and real — NOT sad, crying, or heartbreak depression."
        ),
        "visual_tone": "rain-streaked train window at dusk, warm rooftop sunset clouds, lonely night highway bokeh, solitary bonfire embers, misty forest trail, calm twilight ocean waves",
        "audio_mood": "soulful indie acoustic or slowed hindi lofi vocal",
    },
    "sarcasm": {
        "schedule_time": "16:30",
        "description": (
            "Sharp dry sarcasm, witty dark-humor punchlines, deadpan irony about life/luck/people/effort, "
            "short savage one-liners, and 2-part '?' scroll-stoppers that drop rapid deadpan lists (`|` separated) "
            "or blunt reality slaps — funny, clever, and confident, NEVER sad or crying."
        ),
        "visual_tone": "moody city night neon street, solitary late-night train window, cool twilight clouds, calm ocean waves, dark minimalist night lights, aesthetic moody skyline",
        "audio_mood": "cool sarcastic chill hip-hop lo-fi or cheeky indie acoustic",
    },
    "peace": {
        "schedule_time": "11:00",
        "description": (
            "Inner mind peace, calm mornings, quiet happiness, slow living, letting go of chaos, "
            "gentle gratitude, and serene sunset/mountain escapes. Strictly uplifting, joyful, and peaceful — ZERO sadness or gloom."
        ),
        "visual_tone": "sunlit green valley mist, golden sunset ocean horizon, calm forest waterfall, gentle lake ripples, sunlit clouds, peaceful window view",
        "audio_mood": "serene uplifting indie acoustic warm lo-fi",
    },
    "lyrics": {
        "schedule_time": "18:00",
        "description": (
            "Aesthetic synced song lyrics Reel pairing timeless soulful Hindi or English vocals with "
            "lush scenic nature & mountain waterfall B-roll, rendering each sung line in smooth rhythm."
        ),
        "visual_tone": "lush green mountain waterfall, golden sunset clouds over valley, rain on green leaves, sunlit forest trail, serene ocean horizon",
        "audio_mood": "iconic soulful vocal chorus Hindi or English",
    },
}

STYLE_PRESETS: dict[str, dict[str, object]] = {
    "dark_minimal": {
        "font_role": "poppins",
        "font_size": 40,
        "text_y_ratio": 0.48,
        "italic": False,
        "overlay_tint": (4, 6, 12, 42),
        "hook_color": (248, 250, 252, 255),
        "payoff_color": (212, 220, 232, 255),
        "accent_line": False,
        "grain_strength": 6,
    },
    "cinematic_film": {
        "font_role": "playfair",
        "font_size": 44,
        "text_y_ratio": 0.46,
        "italic": False,
        "overlay_tint": (10, 8, 6, 48),
        "hook_color": (250, 245, 236, 255),
        "payoff_color": (235, 218, 185, 255),
        "accent_line": True,
        "grain_strength": 14,
    },
    "midnight_glow": {
        "font_role": "lora",
        "font_size": 42,
        "text_y_ratio": 0.47,
        "italic": False,
        "overlay_tint": (6, 8, 18, 48),
        "hook_color": (255, 255, 255, 255),
        "payoff_color": (186, 214, 255, 255),
        "accent_line": True,
        "grain_strength": 8,
    },
    "whisper_minimal": {
        "font_role": "dmsans",
        "font_size": 40,
        "text_y_ratio": 0.43,
        "italic": False,
        "overlay_tint": (0, 0, 0, 28),
        "hook_color": (250, 250, 252, 255),
        "payoff_color": (235, 240, 245, 255),
        "accent_line": False,
        "grain_strength": 4,
    },
    "poetic_serif": {
        "font_role": "garamond",
        "font_size": 48,
        "text_y_ratio": 0.42,
        "italic": True,
        "overlay_tint": (0, 0, 0, 32),
        "hook_color": (255, 253, 247, 255),
        "payoff_color": (245, 232, 200, 255),
        "accent_line": False,
        "grain_strength": 8,
    },
    "golden_editorial": {
        "font_role": "oswald",
        "font_size": 50,
        "text_y_ratio": 0.48,
        "italic": False,
        "overlay_tint": (0, 0, 0, 25),
        "hook_color": (245, 215, 110, 255),
        "payoff_color": (255, 248, 220, 255),
        "accent_line": False,
        "grain_strength": 6,
    },
    "typewriter_indie": {
        "font_role": "courier",
        "font_size": 40,
        "text_y_ratio": 0.49,
        "italic": False,
        "overlay_tint": (0, 0, 0, 35),
        "hook_color": (244, 241, 234, 255),
        "payoff_color": (220, 216, 206, 255),
        "accent_line": False,
        "grain_strength": 10,
    },
    "diary_handwritten": {
        "font_role": "caveat",
        "font_size": 54,
        "text_y_ratio": 0.45,
        "italic": False,
        "overlay_tint": (0, 0, 0, 30),
        "hook_color": (255, 250, 240, 255),
        "payoff_color": (242, 224, 188, 255),
        "accent_line": False,
        "grain_strength": 6,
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
    gemini_video_editor_model: str = "gemini-3.8-flash"
    enable_google_search_quotes: bool = False
    imagen_model: str = "imagen-4.0-fast-generate-001"
    gemini_image_fallback_model: str = "gemini-3.1-flash-image"
    google_cloud_tts_api_key: str = ""

    # Visual provider: cloudflare_flux | pixabay_video | coverr_video | gemini_image | imagen | pexels_video | mix
    visual_provider: Literal[
        "cloudflare_flux", "pixabay_video", "coverr_video", "gemini_image", "imagen", "pexels_video", "mix"
    ] = "mix"

    # Cloudflare Workers AI (FREE 10k Neurons/day; hard daily safety cap keeps usage free)
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_flux_model: str = "@cf/black-forest-labs/flux-2-klein-9b"
    cloudflare_flux_steps: int = 4
    cloudflare_max_images_per_day: int = 40

    # Optional external B-roll providers
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    coverr_api_key: str = ""
    video_repeat_window_reels: int = 20

    # Video editor engine: invideo (with auto ffmpeg fallback if unavailable) | auto | ffmpeg
    editor_engine: Literal["auto", "ffmpeg", "invideo"] = "invideo"
    invideo_cli_path: str = ""
    invideo_agent_name: str = "insta-reel-agent"
    invideo_allow_paid_credits: bool = False
    invideo_export_quality: Literal["480", "720", "1080"] = "1080"

    # Meta / Instagram Graph API
    meta_auth_mode: Literal["facebook_login", "instagram_login"] = "facebook_login"
    meta_graph_version: str = "v22.0"
    meta_access_token: str = ""
    meta_app_id: str = ""
    meta_app_secret: str = ""
    ig_user_id: str = ""

    # Publishing flags
    enable_native_ig_audio: bool = True
    enable_catalog_music: bool = True
    itunes_country: str = "IN"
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

    # Optional dedicated Edit & Story accounts (Superheroes, Vehicles/Machines, Comic Stories)
    heroes_ig_user_id: str = ""
    heroes_meta_access_token: str = ""
    machines_ig_user_id: str = ""
    machines_meta_access_token: str = ""
    stories_ig_user_id: str = ""
    stories_meta_access_token: str = ""

    # YouTube Data API v3 (Autonomous Drive -> YouTube Shorts & Long-Form)
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_refresh_token: str = ""
    youtube_drive_folder_name: str = "Real Stories"
    youtube_default_privacy: Literal["public", "unlisted", "private"] = "public"
    youtube_default_category_id: str = "22"
    youtube_made_for_kids: bool = False

    # Google Drive Queue (configure via DRIVE_ROOT_FOLDER_ID env / GitHub Secret)
    drive_root_folder_id: str = ""
    google_drive_service_account_json: str = ""
    google_drive_refresh_token: str = ""
    google_drive_client_id: str = ""
    google_drive_client_secret: str = ""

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
    telegram_category_timeout_sec: int = 180
    telegram_audio_timeout_sec: int = 300
    telegram_audio_max_rounds: int = 3
    audio_picker_url: str = ""
    audio_picker_secret: str = ""
    telegram_webhook_url: str = ""
    telegram_webhook_secret: str = ""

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

    def for_edit_destination(self, dest: Literal["heroes", "machines", "stories"]) -> "Settings":
        """Return a Settings copy scoped to the Heroes, Machines, or Comic Stories IG account credentials."""
        if dest == "heroes":
            return self.model_copy(
                update={
                    "ig_user_id": self.heroes_ig_user_id,
                    "meta_access_token": self.heroes_meta_access_token,
                }
            )
        if dest == "stories":
            return self.model_copy(
                update={
                    "ig_user_id": self.stories_ig_user_id,
                    "meta_access_token": self.stories_meta_access_token,
                }
            )
        return self.model_copy(
            update={
                "ig_user_id": self.machines_ig_user_id,
                "meta_access_token": self.machines_meta_access_token,
            }
        )

    @property
    def has_heroes_meta(self) -> bool:
        return bool(self.heroes_meta_access_token.strip() and self.heroes_ig_user_id.strip())

    @property
    def has_machines_meta(self) -> bool:
        return bool(self.machines_meta_access_token.strip() and self.machines_ig_user_id.strip())

    @property
    def has_stories_meta(self) -> bool:
        return bool(self.stories_meta_access_token.strip() and self.stories_ig_user_id.strip())

    def destination_db_path(self, dest: Literal["heroes", "machines", "stories", "youtube"]) -> Path:
        """Return isolated SQLite state DB path for dedicated edit/story/YouTube accounts."""
        return self.data_dir / f"agent_{dest}.db"

    @property
    def has_youtube(self) -> bool:
        return bool(
            self.youtube_client_id.strip()
            and self.youtube_client_secret.strip()
            and self.youtube_refresh_token.strip()
        )

    @property
    def has_drive_api(self) -> bool:
        has_sa = bool(self.google_drive_service_account_json.strip())
        has_oauth = bool(
            self.google_drive_refresh_token.strip()
            and self.google_drive_client_id.strip()
            and self.google_drive_client_secret.strip()
        )
        return has_sa or has_oauth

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
    def has_audio_picker_webapp(self) -> bool:
        return bool(self.audio_picker_url.strip() and self.audio_picker_secret.strip())

    @property
    def has_pexels(self) -> bool:
        return bool(self.pexels_api_key.strip())

    @property
    def has_pixabay(self) -> bool:
        return bool(self.pixabay_api_key.strip())

    @property
    def has_coverr(self) -> bool:
        return bool(self.coverr_api_key.strip())

    @property
    def has_cloudflare_ai(self) -> bool:
        return bool(self.cloudflare_account_id.strip() and self.cloudflare_api_token.strip())

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "fonts").mkdir(parents=True, exist_ok=True)
        (self.assets_dir / "music").mkdir(parents=True, exist_ok=True)
        for p in ("motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace", "lyrics"):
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
