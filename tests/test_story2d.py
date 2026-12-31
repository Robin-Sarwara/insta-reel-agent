"""Unit and offline end-to-end tests for the 2D HTML/CSS/SVG Story Reel Engine."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from insta_agent.config import Settings
from insta_agent.story2d import run_story2d_pipeline
from insta_agent.story2d.director import (
    STORY2D_CATEGORIES,
    _sanitize_plan,
    generate_story2d_script,
    looks_like_topic_prompt,
)
from insta_agent.story2d.schemas import (
    SpeakerVoiceProfile,
    Story2DDialogueTurn,
    Story2DReelPlan,
    Story2DScene,
    sanitize_custom_svg,
)
from insta_agent.story2d.tts_audio import (
    _build_gemini_multispeaker_payload,
    _build_gemini_tts_payload,
    _estimate_speaker_timeline,
    _split_tts_chunks,
    _strip_inline_vocal_tags,
    synthesize_story_bgm,
    synthesize_story_sfx,
)
from insta_agent.studio.media_analysts import probe_media_ffmpeg


def test_sanitize_custom_svg_strips_scripts_and_events() -> None:
    dirty = (
        '<svg viewBox="0 0 100 100" onload="alert(1)">'
        '<script>evil()</script>'
        '<foreignObject>bad</foreignObject>'
        '<a href="javascript:alert(2)"><circle cx="50" cy="50" r="40" onclick="x()" fill="#FFE047"/></a>'
        '</svg>'
    )
    clean = sanitize_custom_svg(dirty)
    assert "<script" not in clean.lower()
    assert "<foreignobject" not in clean.lower()
    assert "onload=" not in clean.lower()
    assert "onclick=" not in clean.lower()
    assert "javascript:" not in clean.lower()
    assert "<circle" in clean


def test_all_procedural_sfx_and_bgm_are_valid_and_audible() -> None:
    all_sfx = [
        "pop", "whatsapp_ding", "dhadaam", "alarm", "ghost_fade", "boing",
        "whoosh", "tick_up", "sad_trombone", "chime", "sparkle", "stamp",
        "sigh", "keyboard", "cash", "record_scratch", "clock_tick",
    ]
    for name in all_sfx:
        wav = synthesize_story_sfx(name)
        assert len(wav) > 1000, name
        assert np.isfinite(wav).all(), name
        assert float(np.max(np.abs(wav))) > 0.05, name

    for mood in ("comedy_quirky", "corporate_upbeat", "nostalgia_warm", "dramatic_reveal"):
        bgm = synthesize_story_bgm(mood, 3.0)  # type: ignore[arg-type]
        assert len(bgm) > 44100, mood
        assert np.isfinite(bgm).all(), mood
        assert float(np.max(np.abs(bgm))) > 0.02, mood


def test_split_tts_chunks_preserves_hindi_and_english_words() -> None:
    sample = (
        "दोस्तों का गोवा प्लान दुनिया का सबसे बड़ा साइंस फिक्शन है! "
        "पहले दिन WhatsApp ग्रुप में 50 मैसेज आते हैं, सब बोलते हैं भाई मैं पक्का चल रहा हूँ। "
        "तीसरे दिन बुकिंग का टाइम आता है तो एक-एक करके सब गायब हो जाते हैं, "
        "किसी का बॉस मना करता है और किसी की मम्मी बोलती है पहले शादी कर ले। "
        "And by Friday night, the entire group is eating momos near the metro station."
    )
    assert len(sample) > 260
    chunks = _split_tts_chunks(sample, max_chars=180)
    assert len(chunks) >= 2
    assert all(0 < len(c) <= 180 for c in chunks)
    assert " ".join(sample.split()) == " ".join(" ".join(chunks).split())


def test_strip_inline_vocal_tags_and_gemini_prompt() -> None:
    line = "अरे भाई! <laugh> टिकट देखी? <short pause> दादी बीमार! <gasp> बस अब मोमोज़ खाओ <sigh>।"
    stripped = _strip_inline_vocal_tags(line)
    assert "<laugh>" not in stripped
    assert "<short pause>" not in stripped
    assert "<gasp>" not in stripped
    assert "<sigh>" not in stripped
    assert "अरे भाई!" in stripped and "दादी बीमार!" in stripped

    payload = _build_gemini_tts_payload(line, "Puck", "Cheeky Indian stand-up comic", "hi")
    part = payload["contents"][0]["parts"][0]
    assert part["text"] == line
    assert "# AUDIO PROFILE" not in part["text"]
    assert "DIRECTOR'S NOTES" not in part["text"]
    assert part["speechMetadata"]["style"] == "Cheeky Indian stand-up comic"
    assert payload["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"


def test_sanitize_custom_svg_preserves_large_bg_and_strips_scripts() -> None:
    rects = "".join(f'<rect x="{i}" y="0" width="10" height="10" fill="#123456"/>' for i in range(250))
    large_svg = f'<svg viewBox="0 0 1080 1920" onload="alert(1)"><script>x()</script>{rects}</svg>'
    assert len(large_svg) > 8000
    cleaned = sanitize_custom_svg(large_svg)
    assert "<script" not in cleaned.lower()
    assert "onload=" not in cleaned.lower()
    assert cleaned.endswith("</svg>")
    assert len(cleaned) > 8000


def test_multispeaker_payload_and_speaker_timeline() -> None:
    turns = [
        Story2DDialogueTurn(speaker="Customer", text="भैया बस थोड़ा सा ट्रिम करना!", voice_direction="Nervous pleading"),
        Story2DDialogueTurn(speaker="Barber", text="टेंशन मत लो, विराट कोहली बना दूँगा! <laugh>", voice_direction="Loud confident laugh"),
    ]
    payload = _build_gemini_multispeaker_payload(turns, {"Customer": "Puck", "Barber": "Charon"}, "hi")
    parts = payload["contents"][0]["parts"]
    assert len(parts) == 2
    assert parts[0]["speechMetadata"] == {"speaker": "Customer", "style": "Nervous pleading"}
    assert parts[1]["speechMetadata"] == {"speaker": "Barber", "style": "Loud confident laugh"}
    cfgs = payload["generationConfig"]["speechConfig"]["multiSpeakerVoiceConfig"]["speakerVoiceConfigs"]
    assert len(cfgs) == 2
    assert cfgs[0]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"
    assert cfgs[1]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Charon"

    tl = _estimate_speaker_timeline(turns)
    assert len(tl) == 2
    assert tl[0][0] == 0.0 and tl[-1][1] == 1.0
    assert tl[0][2] == "Customer" and tl[1][2] == "Barber"


def test_sanitize_plan_enforces_single_narrator_mode() -> None:
    plan = Story2DReelPlan(
        title="Barber Test",
        speaker_voices=[
            SpeakerVoiceProfile(speaker="Customer", voice_name="Puck"),
            SpeakerVoiceProfile(speaker="Barber", voice_name="Charon"),
        ],
        scenes=[
            Story2DScene(
                scene_index=1,
                headline_line1="TEST",
                narration_text="",
                dialogue=[
                    Story2DDialogueTurn(speaker="Customer", text="भैया थोड़ा ट्रिम करना!"),
                    Story2DDialogueTurn(speaker="Barber", text="टेंशन मत लो!"),
                ],
            )
        ],
    )
    cleaned = _sanitize_plan(plan, narration_mode="narrator")
    assert cleaned.speaker_voices == []
    assert cleaned.scenes[0].dialogue == []
    assert "भैया थोड़ा ट्रिम करना!" in cleaned.scenes[0].narration_text
    assert "टेंशन मत लो!" in cleaned.scenes[0].narration_text


def test_looks_like_topic_prompt_and_generate_story2d_script_mock() -> None:
    assert looks_like_topic_prompt("Indian dad when relatives visit home") is True
    assert looks_like_topic_prompt("prompt: gym first day reality") is True
    full_script = (
        "जब रिश्तेदार घर आते हैं तो अचानक पूरा घर साफ हो जाता है।\n\n"
        "पापा दो मिनट पहले तक गुस्से में होते हैं और फिर सबसे बड़ी स्माइल लगा लेते हैं।\n\n"
        "और मेहमान जाते ही फिर से असली माहौल वापस आ जाता है!"
    )
    assert looks_like_topic_prompt(full_script) is False

    settings = Settings(gemini_api_key="")
    for cat in ("relatable_funny", "sarcasm", "emotional", "moral"):
        assert cat in STORY2D_CATEGORIES
        gen = generate_story2d_script(settings, mode="auto", category=cat, target_duration_sec=45, language="hi", mock=True)
        assert gen["title"] and gen["script"] and gen["bgm_mood"]
    gen_p = generate_story2d_script(settings, mode="prompt", topic_prompt="first day at gym", target_duration_sec=30, language="en", mock=True)
    assert "first day at gym" in gen_p["script"].lower()


def test_parse_2d_reel_info_formats_a_and_b_strip_metadata() -> None:
    from insta_agent.realsarcastic_drive import parse_2d_reel_info

    goa_raw = (
        "Goa Plan Reality (Funny / Sarcastic)\n"
        "Caption: Doston ka Goa plan sirf WhatsApp group mein hi complete hota hai… Tag karo us fake friend ko.\n"
        "#GoaPlan #FriendsTrip #HindiReels #DesiMemes #DesiSarcasm\n"
        "Runtime: 31.32s | Resolution: 1080x1920 @ 30fps\n"
        "Best IST Posting Time: 7:30 PM – 9:30 PM IST\n"
        "Cover Text: GOA PLAN = SCI-FI!\n"
        "Pinned Comment Idea: Tumhare group mein kaun hai?\n"
        "Voiceover Script (Hindi)\n"
        "1. दोस्तों का गोवा प्लान!\n"
    )
    p1 = parse_2d_reel_info(goa_raw, fallback_title="Goa_Plan_Reality")
    assert "Doston ka Goa plan" in p1.caption_body
    assert "Runtime" not in p1.caption_body
    assert "Pinned" not in p1.caption_body
    assert "Voiceover" not in p1.caption_body
    assert p1.hashtags == ["GoaPlan", "FriendsTrip", "HindiReels", "DesiMemes", "DesiSarcasm"]

    corp_raw = (
        "Reel Info — Corporate Life (EMI Brand Ambassador)\n"
        "Video File: corporate_life_full_reel.mp4 (63.0s, 1080×1920, 30 fps)\n"
        "________________\n"
        "Copy-Paste Caption & Hashtags\n"
        "Employee nahi, EMI ka unpaid brand ambassador hoon bhai. Sach bolo?\n"
        "#CorporateLifeIndia #OfficeMemesIndia #EMILife #HindiReels #DesiSarcasm\n"
        "________________\n"
        "Publishing Notes\n"
        "* Best Posting Time (IST): 6:30 PM – 9:00 PM\n"
    )
    p2 = parse_2d_reel_info(corp_raw, fallback_title="Corporate_Life")
    assert p2.quote.startswith("Corporate Life")
    assert "EMI ka unpaid brand ambassador" in p2.caption_body
    assert "Publishing Notes" not in p2.caption_body
    assert p2.hashtags == ["CorporateLifeIndia", "OfficeMemesIndia", "EMILife", "HindiReels", "DesiSarcasm"]

    keemat_raw = (
        "Keemat Waqt Ki (Emotional / Moral Story)\n"
        "Caption: Ghadi wahi thi, bas jagah badal gayi thi… jahan qadar na ho, wahan khud ko kam mat samjho.\n"
        "#MoralStory #LifeLessons #HindiReels #InspirationalHindi #DeepThoughts\n"
        "Runtime: 65.35s\n"
    )
    p3 = parse_2d_reel_info(keemat_raw, fallback_title="Keemat_Waqt_Ki")
    assert "Ghadi wahi thi" in p3.caption_body
    assert "Runtime" not in p3.caption_body
    assert p3.hashtags == ["MoralStory", "LifeLessons", "HindiReels", "InspirationalHindi", "DeepThoughts"]


def test_parse_2d_reel_info_strips_scene_beats_and_parses_caption_copy() -> None:
    from insta_agent.realsarcastic_drive import parse_2d_reel_info

    bachpan_raw = (
        "Bachpan Ki Aakhiri Shaam — Nostalgic 2D Animated Reel\n"
        "Publishing Copy\n"
        "Caption (Instagram / YouTube Shorts)\n"
        '"Chal, kal milte hain"… kisi ko nahi pata tha ki woh hamari bachpan ki aakhiri shaam thi. 🥺❤️\n'
        "Apne gully gang aur bachpan ke doston ko tag/share karo agar aaj phir se ek aur over khelne ka mann kar gaya! 🏏✨\n"
        "Hashtags\n"
        "#BachpanKiYaad #GullyCricket #90sKidsIndia #ChildhoodMemories #OldFriends #NostalgiaReels\n"
        "Scene Beats\n"
        '* Beat 1 — Golden 5 PM Gully: Three friends waving with a bat under overhead wires ("Chal, kal 5 baje milte hain!").\n'
        "* Beat 5 — Outro Card: \"EK AUR OVER... EK AUR GAME!\"\n"
    )
    pb = parse_2d_reel_info(bachpan_raw, fallback_title="Bachpan_Ki_Aakhiri_Shaam")
    assert "Chal, kal milte hain" in pb.caption_body
    assert "ek aur over khelne" in pb.caption_body
    for bad in ("Hashtags", "Scene Beats", "Beat 1", "Outro Card"):
        assert bad not in pb.caption_body, f"Leaked {bad!r} into caption: {pb.caption_body!r}"
    assert pb.hashtags == ["BachpanKiYaad", "GullyCricket", "90sKidsIndia", "ChildhoodMemories", "OldFriends"]

    gully_raw = (
        "Gully Cricket: 6 Namoone — Reel Info\n"
        "Publishing Package\n"
        "Video Title\n"
        "Gully Cricket Mein Milne Wale 6 Alag Types Ke Log 😂🏏\n"
        "Caption Copy\n"
        'Gully cricket koi khel nahi, full-on war zone hai! 😂🏏 Tumhare gang mein "Bat Ka Malik" aur "Uncle Ball Chor" kaun hai? Comment mein tag karo aur gully gang ke saath share karo! 🔥\n'
        "Spoken Outro Call to Action\n"
        "Share with your gully cricket gang and comment your group's namoona!\n"
        "Tags & Discovery\n"
        "#GullyCricket #IndianCricketMemes #CricketComedy #DesiHumor #HinglishReels #2DAnimation\n"
    )
    pg = parse_2d_reel_info(gully_raw, fallback_title="Gully_Cricket_6_Types")
    assert "Gully cricket koi khel nahi" in pg.caption_body
    for bad in ("Reel Info", "Spoken Outro", "Tags & Discovery", "Share with your gully cricket gang"):
        assert bad not in pg.caption_body, f"Leaked {bad!r} into caption: {pg.caption_body!r}"
    assert pg.hashtags == ["GullyCricket", "IndianCricketMemes", "CricketComedy", "DesiHumor", "HinglishReels"]


def test_story2d_offline_end_to_end_render(tmp_path: Path) -> None:
    settings = Settings(gemini_api_key="", output_dir=tmp_path / "out")
    out_dir = tmp_path / "demo_2d"
    res = run_story2d_pipeline(
        settings,
        "Doston ka Goa plan duniya ka sabse bada science fiction hai!",
        handle="@realsarcastic3151",
        language="en",  # mock English produces 1 fast scene (~2s)
        fps=15,
        output_dir=out_dir,
        mock=True,
    )
    assert res["status"] == "RENDERED"
    mp4 = Path(str(res["video_path"]))
    assert mp4.exists() and mp4.stat().st_size > 15_000
    assert Path(str(res["html_path"])).exists()
    assert Path(str(res["qc_sheet_path"])).exists()
    assert Path(str(res["reel_info_path"])).exists()
    assert Path(str(res["storyboard_path"])).exists()
    probe = probe_media_ffmpeg(mp4)
    assert probe["has_video"] and probe["has_audio"]
    assert probe["width"] == 1080 and probe["height"] == 1920
    assert float(probe["duration_sec"]) >= 1.5


def test_new_backgrounds_motion_visual_elements_and_svg_limit() -> None:
    from insta_agent.story2d.schemas import Story2DCharacter, Story2DProp

    new_bgs = [
        "barber_shop",
        "bedroom",
        "kitchen",
        "cafe_shop",
        "gym",
        "street_market",
        "hospital_clinic",
        "train_station",
    ]
    motions = ["float", "bounce", "shake", "swing", "slide_right", "slide_left", "pulse", "static"]
    for i, bg in enumerate(new_bgs):
        sc = Story2DScene(
            scene_index=i + 1,
            headline_line1="DETAIL TEST",
            narration_text="Testing detailed room background and prop motion.",
            visual_elements=[bg, "custom object"],
            background=bg,  # type: ignore[arg-type]
            characters=[Story2DCharacter(name="Hero", pose="arms_crossed", has_mustache=True)],
            props=[
                Story2DProp(
                    kind="custom_svg",
                    motion=motions[i % len(motions)],  # type: ignore[arg-type]
                    svg_markup='<svg viewBox="0 0 560 420"><circle cx="280" cy="210" r="80" fill="#FFE047" stroke="#151515" stroke-width="6"/></svg>',
                )
            ],
        )
        assert sc.background == bg
        assert sc.visual_elements == [bg, "custom object"]
        assert sc.props[0].motion == motions[i % len(motions)]

    # Verify sanitize_custom_svg preserves up to 45k chars and caps huge SVGs cleanly
    chunk = '<rect x="1" y="1" width="10" height="10" fill="#123456"/>'
    big_ok = f'<svg viewBox="0 0 1080 1920">{chunk * 550}</svg>'
    assert 25000 < len(big_ok) < 45000
    assert len(sanitize_custom_svg(big_ok)) == len(big_ok)
    huge = f'<svg viewBox="0 0 1080 1920">{chunk * 1000}</svg>'
    assert len(huge) > 45000
    assert len(sanitize_custom_svg(huge)) == 45000


def test_director_prompt_enforces_literal_visual_detail() -> None:
    director_src = (
        Path(__file__).resolve().parent.parent / "src" / "insta_agent" / "story2d" / "director.py"
    ).read_text(encoding="utf-8")
    for token in (
        "visual_elements",
        "barber_shop",
        "home_warm",
        "kitchen",
        "bedroom",
        "cafe_shop",
        "gym",
        "street_market",
        "hospital_clinic",
        "train_station",
        "560",
        "420",
        "max_output_tokens=24576",
        "arms_crossed",
        "facepalm",
        "desk_sit",
        "has_mustache",
        "NEVER LAZY BLANK WALLS",
    ):
        assert token in director_src, f"Missing prompt/director rule token: {token}"


def test_stage_template_renders_all_detailed_bgs_poses_and_motions_no_js_errors(tmp_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    from insta_agent.story2d.renderer import _pick_browser_launch_kwargs, build_stage_html

    bgs = [
        "home_warm",
        "barber_shop",
        "bedroom",
        "kitchen",
        "cafe_shop",
        "gym",
        "street_market",
        "hospital_clinic",
        "train_station",
        "office_navy",
        "classroom",
        "night_city",
        "sunset_street",
        "sky_blue",
    ]
    poses = [
        "wave",
        "both_hands_up",
        "shrug",
        "arms_crossed",
        "point_right",
        "point_left",
        "facepalm",
        "desk_sit",
        "idle",
    ]
    motions = ["float", "bounce", "shake", "swing", "slide_right", "slide_left", "pulse", "static"]

    timed_scenes = []
    for idx, bg in enumerate(bgs):
        timed_scenes.append(
            {
                "scene_index": idx + 1,
                "start_sec": float(idx * 2),
                "end_sec": float((idx + 1) * 2),
                "headline_line1": f"SCENE {idx + 1}",
                "headline_line2": bg.upper().replace("_", " "),
                "highlight_words": [f"{idx + 1}"],
                "background": bg,
                "background_svg": "",
                "audio_envelope": [0.5] * 30,
                "transition_in": "cut",
                "characters": [
                    {
                        "name": "Hero",
                        "x_pct": 50,
                        "y_pct": 75,
                        "scale": 1.0,
                        "hair_style": "spiky",
                        "shirt_color": "#FF7A1A",
                        "pants_color": "#475569",
                        "skin_color": "#F5C6A5",
                        "cap_color": "#EF4444",
                        "has_glasses": idx % 2 == 0,
                        "has_tie": idx % 3 == 0,
                        "has_id_badge": False,
                        "has_mustache": True,
                        "expression": "happy",
                        "pose": poses[idx % len(poses)],
                        "fade_out_at_frac": 0.0,
                        "speak": True,
                    }
                ],
                "props": [
                    {
                        "kind": "custom_svg",
                        "x_pct": 50,
                        "y_pct": 44,
                        "scale": 1.0,
                        "delay_frac": 0.0,
                        "motion": motions[idx % len(motions)],
                        "svg_markup": '<svg viewBox="0 0 560 420"><rect x="180" y="130" width="200" height="160" rx="22" fill="#FFE047" stroke="#151515" stroke-width="6"/></svg>',
                    }
                ],
            }
        )

    html_path = build_stage_html(
        handle="@realsarcastic3151",
        title="Detailed Stage Test",
        fps=15,
        total_duration_sec=float(len(bgs) * 2),
        timed_scenes=timed_scenes,
        out_html_path=tmp_path / "stage_all.html",
    )

    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**_pick_browser_launch_kwargs())
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        for idx, bg in enumerate(bgs):
            page.evaluate("t => window.renderAt(t)", idx * 2.0 + 1.0)
            svg_len = page.evaluate("() => (document.getElementById('bg-layer').innerHTML || '').length")
            assert svg_len > 500, f"Background {bg} rendered unexpectedly short SVG ({svg_len} chars)"
            has_mustache_path = page.evaluate("() => document.getElementById('chars-layer').innerHTML.includes('M 74 126 Q 88 117')")
            assert has_mustache_path, f"Mustache missing in scene {bg}"
            bg_transform = page.evaluate("() => document.getElementById('bg-layer').style.transform")
            assert "scale(" in bg_transform, f"Living camera zoom missing in scene {bg}"
        browser.close()
    assert errors == [], f"Playwright JS errors in stage_template.html: {errors}"


def test_qc_layout_fixes_alarm_phone_clamp_orbit_and_prompt(tmp_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    from insta_agent.story2d.renderer import _pick_browser_launch_kwargs, build_stage_html

    director_src = (
        Path(__file__).resolve().parent.parent / "src" / "insta_agent" / "story2d" / "director.py"
    ).read_text(encoding="utf-8")
    for token in (
        "WIDE CENTERPIECE PROPS",
        "x_pct: 50",
        "font-size <= 24",
        "NEVER repeat the same `background` preset twice",
    ):
        assert token in director_src, f"Missing prompt polish token: {token}"

    timed_scenes = [
        {
            "scene_index": 1,
            "start_sec": 0.0,
            "end_sec": 3.0,
            "headline_line1": "ALARM TEST",
            "background": "bedroom",
            "audio_envelope": [0.4] * 30,
            "characters": [],
            "props": [
                {"kind": "alarm_clock", "x_pct": 50, "y_pct": 42, "scale": 1.0, "delay_frac": 0.0, "title": "05:30 AM", "subtitle": "SNOOZE X 10"},
            ],
        },
        {
            "scene_index": 2,
            "start_sec": 3.0,
            "end_sec": 6.0,
            "headline_line1": "PHONE CLAMP",
            "background": "office_navy",
            "audio_envelope": [0.4] * 30,
            "characters": [],
            "props": [
                {"kind": "whatsapp_phone", "x_pct": 88, "y_pct": 44, "scale": 1.0, "delay_frac": 0.0, "title": "Bhai", "items": ["Hi"]},
            ],
        },
        {
            "scene_index": 3,
            "start_sec": 6.0,
            "end_sec": 9.0,
            "headline_line1": "ORBIT HALO",
            "background": "night_city",
            "audio_envelope": [0.4] * 30,
            "characters": [],
            "props": [
                {"kind": "orbit_cycle", "x_pct": 50, "y_pct": 44, "scale": 1.0, "delay_frac": 0.0, "items": ["A|1|#EF4444", "B|2|#10B981", "C|3|#F59E0B"]},
            ],
        },
    ]
    html_path = build_stage_html(
        handle="@realsarcastic3151",
        title="QC Polish Test",
        fps=15,
        total_duration_sec=9.0,
        timed_scenes=timed_scenes,
        out_html_path=tmp_path / "qc_polish.html",
    )

    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**_pick_browser_launch_kwargs())
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(html_path.resolve().as_uri(), wait_until="load")

        # 1. Alarm clock deduplicates AM and prevents wrapping
        page.evaluate("t => window.renderAt(t)", 1.0)
        alarm_html = page.evaluate("() => document.getElementById('props-layer').innerHTML")
        assert ">05:30<" in alarm_html
        assert ">AM<" in alarm_html
        assert "05:30 AM" not in alarm_html
        assert "white-space:nowrap" in alarm_html

        # 2. WhatsApp phone clamped inside 1080px frame (left <= 711px at scale 1.0)
        page.evaluate("t => window.renderAt(t)", 4.0)
        phone_left = page.evaluate("() => parseFloat(document.querySelector('.prop-wrap').style.left)")
        assert phone_left <= 715.0, f"whatsapp_phone not clamped safely: left={phone_left}"

        # 3. Orbit cycle renders translucent dark backing ellipse
        page.evaluate("t => window.renderAt(t)", 7.0)
        orbit_html = page.evaluate("() => document.getElementById('props-layer').innerHTML")
        assert "rgba(15,23,42,0.52)" in orbit_html
        assert "#93C5FD" in orbit_html

        browser.close()
    assert errors == [], f"Playwright JS errors in qc_polish test: {errors}"
