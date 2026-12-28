"""Tests for Google Drive -> YouTube (Shorts & Long-Form) autonomous uploader."""

from __future__ import annotations

import json
from pathlib import Path

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.drive_queue import DailyYouTubeJob, DriveItem, choose_next_daily_youtube_video, list_daily_youtube_jobs
from insta_agent.youtube import detect_is_youtube_short, sanitize_youtube_tags, upload_youtube_video
from insta_agent.youtube_drive import parse_youtube_metadata, run_youtube_drive_publish
from studio_fixtures import create_test_image, create_test_video


def test_parse_youtube_metadata_json_doc_multi_and_fallback() -> None:
    # 1) JSON object
    js = json.dumps({
        "title": "Insane Porsche Night Run",
        "description": "POV mountain drive.\n#Porsche #Cars",
        "tags": ["porsche", "supercars", "porsche", "night drive"],
        "privacy": "unlisted",
        "category": "Autos & Vehicles",
        "made_for_kids": False,
    })
    m_js = parse_youtube_metadata(js, video_filename="clip1.mp4")
    assert m_js.title == "Insane Porsche Night Run"
    assert m_js.tags == ["porsche", "supercars", "night drive"]
    assert m_js.privacy_status == "unlisted"
    assert m_js.category_id == "2"

    # 2) Multi-video Google Doc
    doc = (
        "Video 1\n"
        "Title: First Short Title\n"
        "Description: Amazing first video\nLine two!\n"
        "Tags: cars, bikes, shorts\n"
        "Category: entertainment\n\n"
        "Video 2\n"
        "Title: Second Long Title\n"
        "Description: Full breakdown #tech #ai\n"
        "Privacy: private\n"
    )
    m1 = parse_youtube_metadata(doc, video_filename="v1.mp4", slot_index=1)
    assert m1.title == "First Short Title"
    assert "Line two!" in m1.description
    assert m1.tags == ["cars", "bikes", "shorts"]
    assert m1.category_id == "24"

    m2 = parse_youtube_metadata(doc, video_filename="v2.mp4", slot_index=2)
    assert m2.title == "Second Long Title"
    assert m2.privacy_status == "private"
    assert m2.tags == ["tech", "ai"]

    # 3) Missing metadata fallback
    m_empty = parse_youtube_metadata("", video_filename="my_cool_road_trip.mp4")
    assert m_empty.title == "My Cool Road Trip"
    assert m_empty.privacy_status == "public"

    # 4) Tag length clamping (~480 chars)
    clamped = sanitize_youtube_tags([f"keyword_{i:02d}_testing" for i in range(60)])
    assert sum(len(t) for t in clamped) + max(0, len(clamped) - 1) <= 480


def test_detect_short_vs_long_form(tmp_path: Path) -> None:
    short_mp4 = create_test_video(tmp_path / "short.mp4", width=480, height=854, fps=24.0, duration_sec=2.0)
    long_mp4 = create_test_video(tmp_path / "long.mp4", width=640, height=360, fps=24.0, duration_sec=2.0)
    is_s, ws, hs, _ = detect_is_youtube_short(short_mp4)
    is_l, wl, hl, _ = detect_is_youtube_short(long_mp4)
    assert is_s is True and hs > ws
    assert is_l is False and wl > hl


def test_drive_youtube_queue_flat_and_subfolder_idempotent(tmp_path: Path, monkeypatch) -> None:
    import insta_agent.drive_queue as dq

    tree = {
        "ROOT": [DriveItem(id="YT_DIR", name="YouTube", is_folder=True)],
        "YT_DIR": [DriveItem(id="D_TODAY", name="2026-12-27", is_folder=True)],
        "D_TODAY": [
            DriveItem(id="V1", name="video-1.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="M1", name="video-1.txt", is_folder=False, mime_type="text/plain"),
            DriveItem(id="SF2", name="Video 2 Folder", is_folder=True),
        ],
        "SF2": [
            DriveItem(id="V2", name="main.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="M2", name="metadata.json", is_folder=False, mime_type="application/json"),
            DriveItem(id="T2", name="thumb.jpg", is_folder=False, mime_type="image/jpeg"),
        ],
    }
    monkeypatch.setattr(dq, "list_drive_children", lambda settings, fid: tree.get(fid, []))

    settings = Settings(drive_root_folder_id="ROOT", youtube_drive_folder_name="YouTube")
    db = Database(tmp_path / "yt.db")

    folder, jobs = list_daily_youtube_jobs(settings, date_str="2026-12-27")
    assert folder is not None and len(jobs) == 2
    assert jobs[0].video_file_id == "V1" and jobs[0].metadata_file_id == "M1"
    assert jobs[1].video_file_id == "V2" and jobs[1].thumbnail_file_id == "T2"

    # First pick returns V1
    _, ok, pick1 = choose_next_daily_youtube_video(settings, db, date_str="2026-12-27")
    assert ok is True and pick1 is not None and pick1.video_file_id == "V1"

    # Mark V1 uploaded -> next pick returns V2
    db.record_drive_edit(folder_id="V1", folder_name="2026-12-27/video-1.mp4", category_name="youtube_short", edit_style="youtube:public")
    _, ok, pick2 = choose_next_daily_youtube_video(settings, db, date_str="2026-12-27")
    assert ok is True and pick2 is not None and pick2.video_file_id == "V2"

    # Mark V2 uploaded -> returns None (idempotent)
    db.record_drive_edit(folder_id="V2", folder_name="2026-12-27/main.mp4", category_name="youtube_long", edit_style="youtube:public")
    _, ok, pick3 = choose_next_daily_youtube_video(settings, db, date_str="2026-12-27")
    assert ok is True and pick3 is None


def test_resumable_upload_and_autonomous_publish_flow(tmp_path: Path, monkeypatch) -> None:
    import insta_agent.youtube as yt
    import insta_agent.youtube_drive as ytd

    vid = create_test_video(tmp_path / "short_up.mp4", width=480, height=854, fps=24.0, duration_sec=2.0)
    thumb = create_test_image(tmp_path / "thumb.jpg", width=1280, height=720)
    settings = Settings(
        output_dir=tmp_path / "out",
        db_path=tmp_path / "yt.db",
        youtube_client_id="cid",
        youtube_client_secret="csec",
        youtube_refresh_token="rtok",
        telegram_bot_token="tg",
        telegram_chat_id="123",
    )
    db = Database(settings.db_path)

    # Fake HTTP calls for OAuth refresh, resumable init, chunk PUT, and thumbnail POST
    monkeypatch.setattr(yt, "refresh_youtube_access_token", lambda s: "fake-access-token")

    class _FakeResp:
        def __init__(self, status_code: int, json_data: dict | None = None, headers: dict | None = None, text: str = ""):
            self.status_code = status_code
            self._json = json_data or {}
            self.headers = headers or {}
            self.text = text

        def json(self):
            return self._json

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, **kw):
            assert "uploadType" in kw.get("params", {})
            return _FakeResp(200, headers={"Location": "https://upload.example/session123"})

        def put(self, url, **kw):
            return _FakeResp(200, json_data={"id": "YT_VID_999"})

    monkeypatch.setattr(yt.httpx, "Client", _FakeClient)
    monkeypatch.setattr(yt.httpx, "post", lambda *a, **kw: _FakeResp(200, json_data={"ok": True}))

    up = upload_youtube_video(
        settings,
        video_path=vid,
        title="Midnight Mountain Run",
        description="Epic ride",
        tags=["bikes", "ride"],
        privacy_status="public",
        thumbnail_path=thumb,
    )
    assert up.video_id == "YT_VID_999"
    assert up.is_short is True
    assert up.url == "https://youtube.com/shorts/YT_VID_999"
    assert "#Shorts" in up.title
    assert up.thumbnail_uploaded is True

    # End-to-end run_youtube_drive_publish (mocking Drive + Telegram)
    fake_job = DailyYouTubeJob(
        date_folder_id="DF1",
        date_folder_name="2026-12-27",
        video_file_id="DRIVE_VID_77",
        video_file_name="short_up.mp4",
        metadata_file_id="M1",
        metadata_file_name="meta.txt",
    )
    tg_msgs: list[str] = []
    monkeypatch.setattr(ytd, "is_drive_available", lambda s: (True, ""))
    monkeypatch.setattr(ytd, "choose_next_daily_youtube_video", lambda *a, **kw: ("2026-12-27", True, fake_job))
    monkeypatch.setattr(
        ytd,
        "download_youtube_job_assets",
        lambda s, j, d: (vid, "Title: Test Drive Short\nTags: cars, demo\nCategory: autos", thumb),
    )
    monkeypatch.setattr(ytd, "send_telegram_message", lambda s, m: tg_msgs.append(m) or True)

    dry = run_youtube_drive_publish(settings, db, dry_run=True, enable_seo_optimization=False)
    assert dry["status"] == "DRY_RUN" and dry["is_short"] is True and dry["category_id"] == "2"

    pub = run_youtube_drive_publish(settings, db, notify_telegram=True, enable_seo_optimization=False)
    assert pub["status"] == "PUBLISHED"
    assert pub["youtube_video_id"] == "YT_VID_999"
    assert "DRIVE_VID_77" in db.get_edited_drive_folder_ids()
    assert len(tg_msgs) == 1 and "https://youtube.com/shorts/YT_VID_999" in tg_msgs[0]


def test_real_stories_markdown_and_version_idempotency(tmp_path: Path, monkeypatch) -> None:
    import insta_agent.drive_queue as dq

    md = (
        "# YouTube Info — Jonathan x Scout Friendship\n\n"
        "## Title\n"
        "Saalo Tak Baat Nahi Hui, Phir Bhai Aaya!\n\n"
        "## Description\n"
        "Real story of friendship.\n\n"
        "#RealStories #Biography\n\n"
        "## Hashtags\n"
        "#RealStories #Biography #JonathanxScoutFriendship\n\n"
        "## Tags (comma list)\n"
        "jonathan scout friendship, jonathan gaming, scoutop\n\n"
        "## Category\n"
        "People & Blogs (Entertainment agar gaming topic ho)\n\n"
        "## Audience\n"
        "Not made for kids. Language: Hindi.\n"
    )
    parsed = parse_youtube_metadata(md, video_filename="biography_reel_v3.mp4")
    assert parsed.title == "Saalo Tak Baat Nahi Hui, Phir Bhai Aaya!"
    assert "Real story of friendship." in parsed.description
    assert "#JonathanxScoutFriendship" in parsed.description
    assert parsed.tags == ["jonathan scout friendship", "jonathan gaming", "scoutop"]
    assert parsed.category_id == "22"
    assert parsed.made_for_kids is False

    tree = {
        "ROOT": [DriveItem(id="RS_DIR", name="Real Stories", is_folder=True)],
        "RS_DIR": [
            DriveItem(id="SF_JS", name="2026-12-26_Jonathan-Scout-Friendship", is_folder=True),
            DriveItem(id="SF_VK", name="2026-12-27_Virat-Kohli", is_folder=True),
        ],
        "SF_JS": [
            DriveItem(id="V1", name="biography_reel.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="V2", name="biography_reel_v2.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="V3", name="biography_reel_v3.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="QC", name="qc.jpg", is_folder=False, mime_type="image/jpeg"),
            DriveItem(id="COV", name="cover_v3.jpg", is_folder=False, mime_type="image/jpeg"),
            DriveItem(id="TH", name="youtube_thumbnail.jpg", is_folder=False, mime_type="image/jpeg"),
            DriveItem(id="SC", name="script_and_caption.md", is_folder=False, mime_type="text/markdown"),
            DriveItem(id="YI", name="youtube_info.md", is_folder=False, mime_type="text/markdown"),
        ],
        "SF_VK": [
            DriveItem(id="VK1", name="biography_reel.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="VK_QC", name="qc.jpg", is_folder=False, mime_type="image/jpeg"),
            DriveItem(id="VK_YI", name="youtube_info.md", is_folder=False, mime_type="text/markdown"),
        ],
    }
    monkeypatch.setattr(dq, "list_drive_children", lambda settings, fid: tree.get(fid, []))

    settings = Settings(drive_root_folder_id="ROOT", youtube_drive_folder_name="Real Stories")
    db = Database(tmp_path / "yt_rs.db")

    ref, jobs = list_daily_youtube_jobs(settings, date_str="")
    assert ref is not None and len(jobs) == 2
    assert jobs[0].date_folder_name == "2026-12-26_Jonathan-Scout-Friendship"
    assert jobs[0].video_file_id == "V3" and jobs[0].video_file_name == "biography_reel_v3.mp4"
    assert jobs[0].metadata_file_id == "YI"
    assert jobs[0].thumbnail_file_id == "TH"
    assert jobs[0].story_folder_id == "SF_JS"
    # Second folder has only qc.jpg -> thumbnail must be empty (never qc.jpg)
    assert jobs[1].thumbnail_file_id == ""

    # Substring override picks Jonathan-Scout-Friendship
    _, ok, pick = choose_next_daily_youtube_video(settings, db, file_name_override="Jonathan-Scout-Friendship")
    assert ok is True and pick is not None and pick.video_file_id == "V3"

    # Mark SF_JS uploaded -> even if a new v4 file appears later, SF_JS is skipped!
    db.record_drive_edit(folder_id="SF_JS", folder_name="2026-12-26_Jonathan-Scout-Friendship", category_name="youtube_short", edit_style="youtube:public")
    tree["SF_JS"].append(DriveItem(id="V4", name="biography_reel_v4.mp4", is_folder=False, mime_type="video/mp4"))
    _, ok2, pick_again = choose_next_daily_youtube_video(settings, db, file_name_override="Jonathan-Scout-Friendship")
    assert ok2 is True and pick_again is None
    _, ok3, next_story = choose_next_daily_youtube_video(settings, db)
    assert ok3 is True and next_story is not None and next_story.date_folder_name == "2026-12-27_Virat-Kohli"


def test_youtube_seo_related_tag_mining_and_spam_filtering(monkeypatch) -> None:
    import insta_agent.youtube_seo as yseo

    settings = Settings(
        youtube_client_id="cid",
        youtube_client_secret="csec",
        youtube_refresh_token="rtok",
        gemini_api_key="",
    )

    def _fake_related(s, query, max_results=10, region_code="IN"):
        assert "jonathan" in query.lower() and "scout" in query.lower()
        return {
            "query": query,
            "sample_count": 10,
            "top_tags": [
                ("scout", 6),
                ("jonathan gaming", 5),
                ("bgmi", 5),
                ("gaming", 4),
                ("clutchgod", 3),
                ("kaashvi", 2),
                ("scoutop", 2),
            ],
            "top_hashtags": [
                ("jonathan", 9),
                ("scout", 7),
                ("bgmi", 7),
                ("viral", 6),
                ("mizo", 4),
                ("gaming", 3),
            ],
            "top_titles": ["Jonathan & Scout BGMI"],
        }

    monkeypatch.setattr(yseo, "fetch_related_youtube_video_tags", _fake_related)

    out = yseo.optimize_youtube_seo_metadata(
        settings,
        title="Saalo Tak Baat Nahi Hui, Phir Bhai Aaya! #Shorts",
        description="Real story of Jonathan and Scout.\n\n#RealStories",
        tags=["jonathan scout friendship", "gaming real story", "bgmi"],
        folder_name="2026-12-26_Jonathan-Scout-Friendship",
        is_short=True,
        use_gemini=False,
    )
    assert len(out["title"]) <= 100
    low_title = out["title"].lower()
    assert "#jonathan" in low_title and "#scout" in low_title and "#bgmi" in low_title and "#shorts" in low_title
    # Spam / unrelated creators MUST be filtered out of both title & tags
    joined_tags = " | ".join(out["tags"]).lower()
    assert "clutchgod" not in joined_tags
    assert "kaashvi" not in joined_tags
    assert "mizo" not in joined_tags
    assert "jonathan" in out["tags"] and "scout" in out["tags"] and "bgmi" in out["tags"] and "gaming" in out["tags"]
    assert out["related_videos_analyzed"] == 10
    assert "#jonathan" in out["description"].lower() and "#shorts" in out["description"].lower()

    # Graceful fallback when YouTube search returns empty
    monkeypatch.setattr(
        yseo,
        "fetch_related_youtube_video_tags",
        lambda *a, **kw: {"query": "", "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []},
    )
    fb = yseo.optimize_youtube_seo_metadata(
        settings,
        title="King Kohli Story",
        description="Virat Kohli cricket biography.",
        tags=["virat kohli", "cricket"],
        folder_name="2026-12-27_Virat-Kohli",
        is_short=True,
        use_gemini=False,
    )
    assert "#virat" in fb["title"].lower() and "#kohli" in fb["title"].lower() and "#shorts" in fb["title"].lower()
    assert "cricket" in fb["tags"]


def test_sanitize_youtube_tags_strict_quote_budget_and_chars() -> None:
    dirty = [
        '<script>bad</script>',
        'alakh #physicswallah #ashortaday 🔥',
        'multi word "quoted" tag, with; punct',
        'a',
    ] + [f"multi word keyword {i:02d}" for i in range(40)]
    out = sanitize_youtube_tags(dirty)
    assert out
    assert len(out) <= 30
    yt_cost = sum(len(t) + (2 if " " in t else 0) for t in out) + max(0, len(out) - 1)
    assert yt_cost <= 450
    for t in out:
        assert not any(ch in t for ch in '<>"#,;\n\r\t')
        assert all(ord(ch) <= 0xFFFF for ch in t)
        assert 2 <= len(t) <= 60
