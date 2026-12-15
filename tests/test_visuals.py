"""Tests for B-roll stock selection, Coverr API parsing, smart Pixabay tiers, and anti-repeat logic."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.visuals import (
    VideoCandidate,
    _pick_pixabay_tier,
    fetch_coverr_video_candidates,
    fetch_multiple_broll_videos,
)


def test_pixabay_smart_tier_picks_hd_under_30mb_over_heavy_4k() -> None:
    videos_map = {
        "large": {"width": 3840, "height": 2160, "size": 65_000_000, "url": "https://cdn.pb/4k.mp4"},
        "medium": {"width": 2560, "height": 1440, "size": 24_000_000, "url": "https://cdn.pb/1440p.mp4"},
        "small": {"width": 1920, "height": 1080, "size": 12_000_000, "url": "https://cdn.pb/1080p.mp4"},
    }
    picked = _pick_pixabay_tier(videos_map)
    assert picked is not None
    url, is_portrait = picked
    assert url == "https://cdn.pb/1080p.mp4"
    assert is_portrait is False

    portrait_map = {
        "large": {"width": 2160, "height": 3840, "size": 50_000_000, "url": "https://cdn.pb/p4k.mp4"},
        "medium": {"width": 1080, "height": 1920, "size": 15_000_000, "url": "https://cdn.pb/p1080.mp4"},
    }
    picked_p = _pick_pixabay_tier(portrait_map)
    assert picked_p == ("https://cdn.pb/p1080.mp4", True)


def test_coverr_response_parsing_and_exclusion(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        coverr_api_key="test_coverr_key",
    )

    class _FakeResp:
        status_code = 200
        text = ""

        def json(self) -> dict:
            return {
                "hits": [
                    {
                        "id": "cv_short",
                        "duration": 2.0,
                        "is_vertical": True,
                        "urls": {"mp4": "https://storage.coverr.co/short.mp4"},
                    },
                    {
                        "id": "cv_used",
                        "duration": 9.5,
                        "is_vertical": True,
                        "urls": {"mp4": "https://storage.coverr.co/used.mp4"},
                    },
                    {
                        "id": "cv_fresh_port",
                        "duration": 11.2,
                        "is_vertical": True,
                        "urls": {"mp4": "https://storage.coverr.co/fresh_port.mp4"},
                    },
                    {
                        "id": "cv_fresh_land",
                        "duration": 10.0,
                        "is_vertical": False,
                        "max_width": 1920,
                        "max_height": 1080,
                        "urls": {"mp4_download": "https://storage.coverr.co/fresh_land.mp4"},
                    },
                ]
            }

    with patch("insta_agent.visuals.httpx.Client.get", return_value=_FakeResp()):
        cands = fetch_coverr_video_candidates(
            cfg,
            "rain window",
            orientation="portrait",
            limit=3,
            exclude_ids={"coverr:cv_used"},
        )

    assert len(cands) == 3
    # Fresh portrait comes before fresh landscape, and excluded clip is last fallback
    assert cands[0].video_id == "coverr:cv_fresh_port"
    assert cands[0].source == "coverr_video"
    assert cands[1].video_id == "coverr:cv_fresh_land"
    assert cands[2].video_id == "coverr:cv_used"


def test_fetch_multiple_broll_round_robin_across_queries_and_exclude_history(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        pixabay_api_key="test_pb_key",
    )

    fake_by_query = {
        "q1": [
            VideoCandidate("pixabay:101", "pixabay_video", "https://cdn/101.mp4", True),
            VideoCandidate("pixabay:102", "pixabay_video", "https://cdn/102.mp4", True),
        ],
        "q2": [
            VideoCandidate("pixabay:201", "pixabay_video", "https://cdn/201.mp4", True),
            VideoCandidate("pixabay:202", "pixabay_video", "https://cdn/202.mp4", True),
        ],
        "q3": [
            VideoCandidate("pixabay:301", "pixabay_video", "https://cdn/301.mp4", False),
            VideoCandidate("pixabay:302", "pixabay_video", "https://cdn/302.mp4", True),
        ],
    }

    def _fake_pb(settings, query, **kwargs):
        return fake_by_query.get(query, [])

    downloaded_urls: list[str] = []

    def _fake_dl(url: str, output_path: Path) -> Path:
        downloaded_urls.append(url)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake_mp4")
        return output_path

    with (
        patch("insta_agent.visuals.fetch_pixabay_video_candidates", side_effect=_fake_pb),
        patch("insta_agent.visuals._download_video_url", side_effect=_fake_dl),
    ):
        clips, src, clip_ids = fetch_multiple_broll_videos(
            cfg,
            ["q1", "q2", "q3"],
            tmp_path / "out",
            count=3,
            provider="pixabay_video",
            exclude_video_ids={"pixabay:101", "pixabay:201"},
        )

    assert len(clips) == 3
    assert src == "pixabay_video"
    # Round-robin skips excluded 101 & 201 and picks 1 fresh clip from each distinct query: 301, 102, 202
    assert clip_ids == ["pixabay:301", "pixabay:102", "pixabay:202"]
    assert downloaded_urls == ["https://cdn/301.mp4", "https://cdn/102.mp4", "https://cdn/202.mp4"]


def test_ai_visual_curator_reorders_candidates_by_gemini_selection(tmp_path: Path) -> None:
    from insta_agent.models import VisualClipSelection
    from insta_agent.visuals import _curate_video_candidates_with_ai

    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        gemini_api_key="fake_gemini_key",
    )
    candidates = [
        VideoCandidate("coverr:c0", "coverr_video", "https://c/0.mp4", False, title="Office desk laptop"),
        VideoCandidate("pixabay:p1", "pixabay_video", "https://p/1.mp4", True, tags="train window dusk"),
        VideoCandidate("coverr:c2", "coverr_video", "https://c/2.mp4", False, title="Rainy cafe glass"),
        VideoCandidate("coverr:c3", "coverr_video", "https://c/3.mp4", True, title="Warm bonfire night"),
        VideoCandidate("pixabay:p4", "pixabay_video", "https://p/4.mp4", True, tags="clouds sunset"),
    ]
    mock_payload = VisualClipSelection(
        selected_indices=[2, 1, 3, 4],
        reasoning="Matches dusky rainy solitude mood.",
    ).model_dump_json()

    class _FakeModels:
        def generate_content(self, **kwargs):
            return type("Resp", (), {"text": mock_payload})()

    class _FakeGenaiClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    with patch("insta_agent.visuals.genai.Client", _FakeGenaiClient):
        reordered = _curate_video_candidates_with_ai(
            cfg,
            candidates,
            count=3,
            quote_text="Sab theek hone tak dil hi mar gaya toh?",
            pillar="relatable",
            visual_prompt="Moody rain dusk",
            audio_mood="Kabira slowed",
            orientation="portrait",
        )

    assert [c.video_id for c in reordered[:4]] == ["coverr:c2", "pixabay:p1", "coverr:c3", "pixabay:p4"]
    assert reordered[4].video_id == "coverr:c0"


def test_ai_visual_query_planner_returns_distinct_queries(tmp_path: Path) -> None:
    from insta_agent.models import VisualScenePlan
    from insta_agent.visuals import _plan_visual_queries_with_ai

    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        gemini_api_key="fake_gemini_key",
    )
    mock_payload = VisualScenePlan(
        queries=["rainy cafe window", "Rainy Cafe Window", "lonely street lamp", "train window dusk"]
    ).model_dump_json()

    class _FakeModels:
        def generate_content(self, **kwargs):
            return type("Resp", (), {"text": mock_payload})()

    class _FakeGenaiClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    with patch("insta_agent.visuals.genai.Client", _FakeGenaiClient):
        queries = _plan_visual_queries_with_ai(
            cfg,
            quote_text="Kabhi kabhi bas kahin door jaane ka mann karta hai.",
            pillar="relatable",
            visual_prompt="Dusk evening escape",
            audio_mood="Safarnama slowed",
            primary_query="train window",
            count=3,
        )

    assert queries == ["rainy cafe window", "lonely street lamp", "train window dusk"]


def test_download_video_url_rejects_html_response(tmp_path: Path) -> None:
    from insta_agent.visuals import _download_video_url

    class _HtmlResp:
        status_code = 200
        headers = {"content-type": "text/html; charset=utf-8"}
        content = b"<html><body>Not an mp4</body></html>" * 2000

    with patch("insta_agent.visuals.httpx.Client.get", return_value=_HtmlResp()):
        saved = _download_video_url("https://cdn.coverr.co/fake.html", tmp_path / "clip.mp4")

    assert saved is None
    assert not (tmp_path / "clip.mp4").exists()


def test_acquire_visual_asset_image_video_and_mix_modes(tmp_path: Path) -> None:
    from insta_agent.visuals import acquire_visual_asset

    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        pixabay_api_key="px_key",
        cloudflare_account_id="",
        cloudflare_api_token="",
        gemini_api_key="",
    )

    # 1. Single image and multi-image (mock)
    a1 = acquire_visual_asset(
        cfg,
        prompt="quiet lake dawn",
        pillar="peace",
        style_preset="poetic_serif",
        out_dir=tmp_path / "img1",
        mock=True,
        clip_count=1,
        bg_mode="image",
    )
    assert a1.kind == "image"
    assert len(a1.clip_paths) == 1
    assert a1.clip_paths[0].exists()

    a3 = acquire_visual_asset(
        cfg,
        prompt="quiet lake dawn",
        pillar="peace",
        style_preset="poetic_serif",
        out_dir=tmp_path / "img3",
        mock=True,
        clip_count=3,
        bg_mode="image",
    )
    assert a3.kind == "image"
    assert len(a3.clip_paths) == 3
    assert all(p.exists() for p in a3.clip_paths)
    assert len({p.name for p in a3.clip_paths}) == 3

    # 2. Mix mode interleaves video + image when video API is available
    vid0 = tmp_path / "v0.mp4"
    vid1 = tmp_path / "v1.mp4"
    vid0.write_bytes(b"VID0")
    vid1.write_bytes(b"VID1")

    with patch(
        "insta_agent.visuals.fetch_multiple_broll_videos",
        return_value=([vid0, vid1], "pixabay_video", ["px:1", "px:2"]),
    ):
        amix = acquire_visual_asset(
            cfg,
            prompt="quiet lake dawn",
            pillar="peace",
            style_preset="poetic_serif",
            out_dir=tmp_path / "mix3",
            mock=False,
            clip_count=3,
            bg_mode="mix",
        )
    assert amix.kind == "mix"
    assert len(amix.clip_paths) == 3
    assert amix.clip_paths[0] == vid0
    assert amix.clip_paths[1].suffix.lower() == ".png"
    assert amix.clip_paths[2] == vid1

    # 3. Forced video mode requests count=2 clips
    with patch(
        "insta_agent.visuals.fetch_multiple_broll_videos",
        return_value=([vid0, vid1], "pixabay_video", ["px:1", "px:2"]),
    ) as mock_fetch:
        avid = acquire_visual_asset(
            cfg,
            prompt="quiet lake dawn",
            pillar="peace",
            style_preset="poetic_serif",
            out_dir=tmp_path / "vid2",
            mock=False,
            clip_count=2,
            bg_mode="video",
        )
    assert avid.kind == "video"
    assert len(avid.clip_paths) == 2
    assert mock_fetch.call_args.kwargs["count"] == 2


