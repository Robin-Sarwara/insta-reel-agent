"""Tests for the Image Prompt Director subagent that writes text-matched image-generation prompts."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent import visuals
from insta_agent.config import Settings
from insta_agent.models import ImagePromptPlan, ImageScenePrompt
from insta_agent.visuals import plan_image_prompts_with_ai


def test_image_prompt_director_writes_text_matched_prompts(tmp_path: Path) -> None:
    cfg = Settings(data_dir=tmp_path, output_dir=tmp_path, gemini_api_key="fake_gemini_key")
    payload = ImagePromptPlan(
        style_anchor="Cold teal and amber film grade, soft diffused light.",
        scenes=[
            ImageScenePrompt(
                source_line="yeh chod ke na chal pada tu",
                literal_meaning="someone walking away in the rain",
                image_prompt=(
                    "Back view of a lone person walking away down a wet empty street at night, heavy rain, "
                    "street lamps reflecting on asphalt, shallow depth of field, 35mm, melancholic mood"
                ),
            ),
            ImageScenePrompt(
                source_line="tennu meri yaad aayegi",
                literal_meaning="remembering someone alone",
                image_prompt=(
                    "Empty chair beside a rain-streaked cafe window with an untouched cup of tea, warm lamp glow "
                    "against cold blue dusk outside, shallow depth of field, 50mm, nostalgic loneliness"
                ),
            ),
        ],
    ).model_dump_json()
    seen_prompts: list[str] = []

    class _FakeModels:
        def generate_content(self, **kwargs):
            seen_prompts.append(str(kwargs.get("contents")))
            return type("Resp", (), {"text": payload})()

    class _FakeGenaiClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    with patch("insta_agent.visuals.genai.Client", _FakeGenaiClient):
        prompts = plan_image_prompts_with_ai(
            cfg,
            quote_text="yeh chod ke | na chal pada tu | tennu meri yaad | aayegi",
            pillar="heartbreak",
            visual_prompt="generic mountain waterfall",
            audio_mood="Barsaat (heartbreak)",
            count=2,
        )

    assert len(prompts) == 2
    assert "wet empty street" in prompts[0] and "Cold teal and amber" in prompts[0]
    assert "Empty chair" in prompts[1]
    # The director must actually see the lyrics it is illustrating.
    assert "tennu meri yaad" in seen_prompts[0]


def test_image_prompt_director_skips_without_gemini_or_text(tmp_path: Path) -> None:
    no_key = Settings(data_dir=tmp_path, output_dir=tmp_path, gemini_api_key="")
    assert plan_image_prompts_with_ai(no_key, quote_text="rain", pillar="heartbreak", count=1) == []
    with_key = Settings(data_dir=tmp_path, output_dir=tmp_path, gemini_api_key="fake")
    assert plan_image_prompts_with_ai(with_key, quote_text="   ", pillar="heartbreak", count=1) == []


def test_multi_background_images_use_director_prompts_per_scene(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        gemini_api_key="fake_gemini_key",
        cloudflare_account_id="acc",
        cloudflare_api_token="tok",
    )
    director_out = ["scene A rain street", "scene B empty chair", "scene C dusk window"]
    used: list[str] = []

    def _fake_flux(settings, scene_prompt, out_path, *, db=None):
        used.append(scene_prompt)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"png")
        return out_path

    with patch.object(visuals, "plan_image_prompts_with_ai", return_value=director_out) as mock_director, patch.object(
        visuals, "generate_cloudflare_flux_image", side_effect=_fake_flux
    ):
        paths, source = visuals._generate_multi_background_images(
            cfg,
            "generic fallback prompt",
            tmp_path / "imgs",
            count=3,
            pillar="heartbreak",
            style_preset="dark_minimal",
            db=None,
            mock=False,
            quote_text="barsaat mein yaad aayegi",
            audio_mood="Barsaat",
            provider="cloudflare_flux",
        )

    assert used == director_out
    assert len(paths) == 3 and source == "cloudflare_flux"
    assert mock_director.call_args.kwargs["quote_text"] == "barsaat mein yaad aayegi"
    assert mock_director.call_args.kwargs["count"] == 3


def test_multi_background_images_fall_back_when_director_unavailable(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        gemini_api_key="fake_gemini_key",
        cloudflare_account_id="acc",
        cloudflare_api_token="tok",
    )
    used: list[str] = []

    def _fake_flux(settings, scene_prompt, out_path, *, db=None):
        used.append(scene_prompt)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"png")
        return out_path

    with patch.object(visuals, "plan_image_prompts_with_ai", return_value=[]), patch.object(
        visuals, "_plan_visual_queries_with_ai", return_value=[]
    ), patch.object(visuals, "generate_cloudflare_flux_image", side_effect=_fake_flux):
        visuals._generate_multi_background_images(
            cfg,
            "generic fallback prompt",
            tmp_path / "imgs2",
            count=1,
            pillar="peace",
            style_preset="dark_minimal",
            db=None,
            mock=False,
            quote_text="shaant mann",
            audio_mood="calm",
            provider="cloudflare_flux",
        )

    assert used == ["generic fallback prompt"]


def test_image_prompt_director_enforces_emotion_and_subject_lock(tmp_path: Path) -> None:
    cfg = Settings(data_dir=tmp_path, output_dir=tmp_path, gemini_api_key="fake_gemini_key")
    payload = ImagePromptPlan(
        style_anchor="warm golden hour 35mm film light.",
        scenes=[
            ImageScenePrompt(
                source_line="ho tere nal zindegi da haase maye meriya",
                detected_emotion="deep warm love and gratitude for mother",
                literal_meaning="my whole life's happiness is with you, my mother",
                mandatory_subject="Indian mother hugging her young child",
                image_prompt=(
                    "An Indian mother in a warm cotton saree lovingly hugging her young child in a sunlit courtyard, "
                    "both figures clearly visible, gentle golden sunset glow."
                ),
            )
        ],
    ).model_dump_json()
    captured: dict = {}

    class _FakeModels:
        def generate_content(self, **kwargs):
            captured["contents"] = str(kwargs.get("contents"))
            captured["temperature"] = kwargs["config"].temperature
            return type("Resp", (), {"text": payload})()

    class _FakeGenaiClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    with patch("insta_agent.visuals.genai.Client", _FakeGenaiClient):
        prompts = plan_image_prompts_with_ai(
            cfg,
            quote_text="ho tere nal zindegi da haase maye meriya",
            pillar="love",
            count=1,
        )

    assert len(prompts) == 1
    assert "Indian mother" in prompts[0]
    assert ".." not in prompts[0]
    assert captured["temperature"] == 0.3
    assert "MOTHER / PARENTS / FAMILY LYRICS" in captured["contents"]
    assert "SAD / HEARTBREAK / BETRAYAL / LONELY LYRICS" in captured["contents"]
    assert "STRICT ANTI-CLICHÉ" in captured["contents"]


def test_cloudflare_flux2_uses_multipart_portrait_and_qa_fallback(tmp_path: Path) -> None:
    import base64
    from io import BytesIO
    from PIL import Image
    from insta_agent.models import ImageQualityAudit

    buf = BytesIO()
    Image.new("RGB", (768, 1344), color=(180, 140, 100)).save(buf, format="PNG")
    b64_png = base64.b64encode(buf.getvalue()).decode("ascii")

    posted: dict = {}

    class _FakeResp:
        status_code = 200
        headers = {"content-type": "application/json"}
        text = ""

        def json(self):
            return {"success": True, "result": {"image": b64_png}}

    class _FakeHttpxClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url, headers=None, data=None, json=None):
            posted["url"] = url
            posted["data"] = data
            posted["json"] = json
            return _FakeResp()

    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        gemini_api_key="fake_key",
        cloudflare_account_id="acc123",
        cloudflare_api_token="tok123",
        cloudflare_flux_model="@cf/black-forest-labs/flux-2-klein-9b",
    )
    out_png = tmp_path / "flux2_out.png"
    with patch("insta_agent.visuals.httpx.Client", _FakeHttpxClient):
        saved = visuals.generate_cloudflare_flux_image(cfg, "Mother and child walking", out_png)
    assert saved == out_png and out_png.exists()
    assert "flux-2-klein-9b" in posted["url"]
    assert posted["json"] is None
    assert posted["data"]["width"] == "768" and posted["data"]["height"] == "1344"

    # When Vision QA flags hand/anatomy defects, _generate_multi_background_images must fall back to Gemini Image
    bad_audit = ImageQualityAudit(
        has_anatomy_or_hand_defects=True,
        looks_like_real_photo=False,
        quality_score=3.5,
        passed=False,
        issue_summary="Merged arms and distorted hands",
    )
    gemini_called = {"count": 0}

    def _fake_cf(settings, scene_prompt, out_path, *, db=None):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"cf_bad")
        return out_path

    def _fake_gemini_bg(settings, scene_prompt, out_path, **kwargs):
        gemini_called["count"] += 1
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"gemini_clean")
        return out_path

    with patch.object(visuals, "plan_image_prompts_with_ai", return_value=["Mother walking with child"]), patch.object(
        visuals, "generate_cloudflare_flux_image", side_effect=_fake_cf
    ), patch.object(visuals, "_verify_generated_image_quality", return_value=bad_audit), patch.object(
        visuals, "generate_background_image", side_effect=_fake_gemini_bg
    ):
        paths, src = visuals._generate_multi_background_images(
            cfg,
            "fallback",
            tmp_path / "qa_regen",
            count=1,
            pillar="love",
            style_preset="whisper_minimal",
            db=None,
            mock=False,
            quote_text="maaye meriye",
            audio_mood="Maaye Meriye",
            provider="cloudflare_flux",
        )
    assert gemini_called["count"] == 1
    assert src == "gemini_image"
    assert paths[0].read_bytes() == b"gemini_clean"
