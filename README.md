# Autonomous Trend-Driven Instagram Quote-Reel Publisher

An end-to-end Python agent that discovers daily Instagram & cultural trends, picks mood-matched trending audio, writes & critiques two-part ("hook + payoff") quotes across **4 connected emotional pillars** (`motivational`, `emotional`, `heartbreak`, `nostalgia`) for **English (`en`) & Hindi (`hi`) accounts**, renders `1080x1920` H.264/AAC Reels with smooth camera motion + crisp Pillow/WPF typography, and publishes autonomously via Meta's Instagram Graph API (with Trial Reels & a weekly Insights optimization loop).

---

## Features

- **Trend-First Pipeline:** Combines Meta `/ig_audio` trending sounds, `Business Discovery` competitor outlier detection (`3x+` engagement spikes), niche hashtag `top_media` (enforcing Meta's 30-hashtag / 7-day rolling cap), and Reddit cultural pulse into a structured daily `TrendBrief`.
- **4 Connected Pillars (6-Hour Gap, 4×/Day Per Account):**
  - `motivational` (09:00) — quiet discipline, comeback, self-respect
  - `emotional` (15:00) — relatable overthinking, late-afternoon truths
  - `heartbreak` (21:00) — letting go, silent healing, Story reshares
  - `nostalgia` (03:00) — childhood memories, golden-hour simpler times
  - *(Hindi account staggers +15 minutes so both run smoothly on one machine.)*
- **Anti-Repetition & Ruthless Critic Gate:** Enforces `<=75` char hooks, `<=85` char payoffs, `3-5` hashtags, cliché bans, similarity filtering against the last 50 Reels, and an LLM Critic score `>= 8.0/10`.
- **Realistic Voice Providers (50/50 Split):** Pluggable `VOICE_PROVIDER` supporting **`gemini_tts`** (`gemini-2.5-flash-preview-tts` on `v1beta`), **`elevenlabs`**, **`fish_audio`**, **`kokoro`** (local open-weight), and offline `windows_sapi`. Automatically ducks background music (`25%`) and syncs Part 2 text fade-in to the exact pause after Part 1 speech.
- **Pluggable Visuals (Free AI Art + Free 4K Video B-Roll):** Supports `VISUAL_PROVIDER=mix` (50/50 free B-roll + AI art), `pixabay_video` (free 9:16 vertical B-roll via Pixabay Videos API), `cloudflare_flux` (`@cf/black-forest-labs/flux-1-schnell`, free within 10,000 Neurons/day with a `CLOUDFLARE_MAX_IMAGES_PER_DAY=40` safety cap), `gemini_image`, `imagen`, and `pexels_video` (or local `assets/videos/`).
- **Clean Typography & Smooth Motion:** Pillow renders crisp, safe-zone-aware transparent PNGs + `1080x1920` Grid Covers; `2x` upscaling prevents FFmpeg `zoompan` jitter and exports strict Instagram-compliant MP4s (`H.264`, `AAC`, `30 fps`, `+faststart`).
- **Ephemeral R2 Hosting + Trial Reels:** Uploads MP4/cover to Cloudflare R2, publishes with `trial_params={"graduation_strategy": "AUTO"}` and native `audio_configuration`, then deletes remote temporary objects.
- **Weekly Insights Loop:** Uses Meta Graph API v22+ `views` (not deprecated `plays`), `reach`, `shares`, `saved`, and watch time to feed top winners (`reach >= 500`) back into prompts and rebalance pillar weights (with a `20%` minimum floor per pillar).

---

## 1. Installation

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
```

> **Note:** `ffmpeg` is bundled automatically via `imageio-ffmpeg`, so no separate FFmpeg installation is required. You can override it with `FFMPEG_PATH` in `.env`.

---

## 2. Quickstart (Offline Dry-Run — No API Keys Needed)

Run a complete local render right away:

```powershell
.\.venv\Scripts\python.exe -m insta_agent dry-run --pillar heartbreak --mock
.\.venv\Scripts\python.exe -m insta_agent status
```

Outputs are saved in `output/reel_<id>_<pillar>_<timestamp>/`:
- `reel_<id>.mp4` (`1080x1920`, `30 fps`, `8.0s`, `H.264` + `AAC`)
- `cover.png` (`1080x1920` grid thumbnail)
- `metadata.json` (quote, caption, critic scores, MP4 inspection)

---

## 3. Going Live Setup

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. **Google Gemini API (`GEMINI_API_KEY`):** Get an API key from Google AI Studio for Gemini 2.5 Flash + Imagen 4 Fast (`gemini-2.5-flash-image` fallback built in).
3. **Instagram Creator Account + Facebook Page:**
   - Switch your Instagram profile to **Creator** (recommended over Business so trending `/ig_audio` tracks aren't overly restricted) and link it to a Facebook Page.
   - Create a Meta Developer App with `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`, and `pages_read_engagement`.
   - Set `META_AUTH_MODE=facebook_login`, `META_ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`, and `IG_USER_ID` in `.env`.
   - Add 10–15 target usernames to `COMPETITOR_WATCHLIST`.
4. **Cloudflare R2 (Ephemeral Hosting):**
   - Create an R2 bucket with a **24-hour object lifecycle delete rule** and enable public access (custom domain or `r2.dev` URL).
   - Fill `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, and `R2_PUBLIC_BASE_URL`.
5. **Optional Custom Assets & Alerts:**
   - Drop custom `.ttf/.otf` fonts into `assets/fonts/` and fallback `.mp3/.wav` tracks into `assets/music/{motivational,emotional,heartbreak}/`.
   - Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` for failure alerts, token expiry warnings, and preview videos.

---

## 4. CLI Commands

```powershell
# Local dry-run (add --account hi for Hindi Devanagari, --pillar nostalgia, --mock for offline)
.\.venv\Scripts\python.exe -m insta_agent dry-run --account en --pillar nostalgia --voice
.\.venv\Scripts\python.exe -m insta_agent dry-run --account hi --pillar nostalgia --voice
.\.venv\Scripts\python.exe -m insta_agent dry-run --account en --pillar heartbreak --mock --voice

# Run Daily Trend Radar
.\.venv\Scripts\python.exe -m insta_agent trends --account en

# Publish one Reel live (uses Trial Reels by default; pass --no-trial to skip)
.\.venv\Scripts\python.exe -m insta_agent publish --account en --pillar motivational
.\.venv\Scripts\python.exe -m insta_agent publish --account hi --pillar heartbreak

# Sync Insights & rebalance pillar weights
.\.venv\Scripts\python.exe -m insta_agent insights --account en

# Check status for either account
.\.venv\Scripts\python.exe -m insta_agent status --account en
.\.venv\Scripts\python.exe -m insta_agent status --account hi

# Start 24/7 autonomous scheduler (4x/day every 6h on both EN + HI accounts)
.\.venv\Scripts\python.exe -m insta_agent daemon --account both
```
