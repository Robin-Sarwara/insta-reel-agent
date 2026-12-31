"""Unit and synthetic end-to-end tests for the Long-Form Biopic Documentary Assembler."""

from __future__ import annotations

import subprocess
from pathlib import Path

from insta_agent.biopic_builder import (
    build_biopic_ass_file,
    parse_biopic_upload_details,
    parse_integration_guide,
    parse_timecode_sec,
    render_biopic_video,
)
from insta_agent.config import Settings
from insta_agent.studio.media_analysts import probe_media_ffmpeg
from studio_fixtures import create_test_image


SAMPLE_GUIDE = """Alakh Pandey Biopic — Complete Integration & Audio-Visual Sync Guide
Canvas Dimensions\t1920 × 1080
Timebase / Frame Rate\t24.00 fps
Default Transition\t0.4s Cross Dissolve

Chapter 1: परिचय | संपूर्ण बायोपिक
* Timecode Range: 00:00.0 – 00:03.0
* Top-Left Overlay: परिचय | संपूर्ण बायोपिक
* Key Stat Badge: 18 नवंबर 2025 | ₹3,480 करोड़ IPO

Beat
\tTimecode Range
\tDur.
\tSource Asset Filename
\tMotion Profile
\tNarrative Cue & Visual Content
\t01
\t00:00.0 – 00:01.0
\t1.0s
\t01_W1_Real.jpg
\tZoom In
\tReal Photo: Hook shot (Title Card: अलख पांडे - फिजिक्स वाला)
\t02
\t00:01.0 – 00:02.0
\t1.0s
\t02_A1_Scene.jpg
\tPan Right
\tPrayagraj early life scene
\t03
\t00:02.0 – 00:03.0
\t1.0s
\t03_W2_Final.jpg
\tZoom Out
\tClosing portrait shot
"""

SAMPLE_UPLOAD_DOC = """Alakh Pandey Biopic — YouTube Upload Details
1. Video Titles (Select One)
* Primary (Highest CTR): ₹5,000 से Billionaire तक | Alakh Pandey Complete Biopic in Hindi
* Option 2: College Dropout से IPO तक
2. Video Description
Prayagraj की तंग गलियों से Billionaire बनने तक की कहानी।

Timestamps
00:00 Intro
3. Video Tags
\uec03alakh pandey biography in hindi, physics wallah success story, alakh pandey biopic\uec02
4. Pinned Comment
सबसे अच्छा पल कौन सा था?
5. Upload Settings Checklist
Setting Field
\tTarget Value
\tCategory
\tEducation (Alternative: People & Blogs)
\tMade for Kids
\tNo (Not Made for Kids)
"""


def test_parse_integration_guide_and_upload_details() -> None:
    spec = parse_integration_guide(SAMPLE_GUIDE)
    assert (spec.width, spec.height, spec.fps, spec.transition_sec) == (1920, 1080, 24.0, 0.4)
    assert len(spec.chapters) == 1
    assert spec.chapters[0].top_left_overlay == "परिचय | संपूर्ण बायोपिक"
    assert "3,480" in spec.chapters[0].key_stat_badge
    assert len(spec.beats) == 3
    assert spec.beats[0].title_card == "अलख पांडे - फिजिक्स वाला"
    assert spec.beats[0].motion == "zoom_in"
    assert spec.beats[1].motion == "pan_right"
    assert spec.beats[2].motion == "zoom_out"
    assert parse_timecode_sec("01:02.5") == 62.5
    assert parse_timecode_sec("00:00:04,300") == 4.3

    meta = parse_biopic_upload_details(SAMPLE_UPLOAD_DOC, person_name="Alakh Pandey")
    assert "Alakh Pandey" in meta.title
    assert "00:00 Intro" in meta.description
    assert meta.tags == ["alakh pandey biography in hindi", "physics wallah success story", "alakh pandey biopic"]
    assert "सबसे अच्छा पल" in meta.pinned_comment
    assert meta.category_id == "27"
    assert meta.made_for_kids is False


def test_build_biopic_ass_and_synthetic_render(tmp_path: Path) -> None:
    import imageio_ffmpeg

    spec = parse_integration_guide(SAMPLE_GUIDE)
    # Downscale for ultra-fast unit test render
    fast_spec = spec.__class__(
        width=640,
        height=360,
        fps=12.0,
        transition_sec=0.4,
        chapters=spec.chapters,
        beats=spec.beats,
    )
    srt_text = (
        "1\n00:00:00,200 --> 00:00:01,500\n"
        '<font face="Noto Sans Devanagari" size="46"><b>अठारह नवंबर, दो हज़ार पच्चीस।</b></font>\n\n'
        "2\n00:00:01,600 --> 00:00:02,800\n"
        "<b>यह एक असली कहानी है।</b>\n"
    )
    ass_path = build_biopic_ass_file(fast_spec, srt_text, tmp_path / "test.ass")
    ass_content = ass_path.read_text(encoding="utf-8")
    assert "<font" not in ass_content and "<b>" not in ass_content
    assert "अठारह नवंबर, दो हज़ार पच्चीस।" in ass_content
    assert "अलख पांडे - फिजिक्स वाला" in ass_content
    assert "परिचय | संपूर्ण बायोपिक" in ass_content

    imgs_dir = tmp_path / "images"
    imgs_dir.mkdir()
    create_test_image(imgs_dir / "01_W1_Real.jpg", width=640, height=360)
    create_test_image(imgs_dir / "02_A1_Scene.jpg", width=640, height=360)
    create_test_image(imgs_dir / "03_W2_Final.jpg", width=640, height=360)

    srt_path = tmp_path / "subs.srt"
    srt_path.write_text(srt_text, encoding="utf-8")
    audio_path = tmp_path / "master.mp3"
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [ff, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=3.0", "-q:a", "4", str(audio_path)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    out_mp4 = tmp_path / "out" / "synthetic_biopic.mp4"
    res = render_biopic_video(
        Settings(assets_dir=Path("assets")),
        fast_spec,
        images_dir=imgs_dir,
        audio_path=audio_path,
        srt_path=srt_path,
        out_mp4_path=out_mp4,
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 10_000
    assert Path(res["qc_sheet_path"]).exists()
    pr = probe_media_ffmpeg(out_mp4)
    assert pr["has_video"] and pr["has_audio"]
    assert pr["width"] == 640 and pr["height"] == 360
    assert 2.5 <= pr["duration_sec"] <= 3.5


def test_parse_documentary_3digit_window_and_inline_upload_details() -> None:
    doc_guide = """The Mystery of Roopkund — Complete Integration & Sync Guide
Master Export Settings: 1920×1080 (16:9), 30.0 fps, H.264 MP4
Apply a standardized 0.4s (12 frame) centered cross-dissolve transition

Chapter 01: The Mystery Awakens (16,500 ft Skeleton Lake)
Window: 00:01.5 – 02:08.4 | Metrics: 13 beats

Beat
\tTimestamp
\tDuration
\tMedia Asset Filename
\tMotion Cue
\tStoryline & Context Note
\t001
\t00:01.5 - 00:11.3
\t9.8s
\t09_A01_Aerial_Glacial_Bowl_Twilight.jpg
\tzoom_in
\tOpening aerial view
\t109
\t17:26.7 - 17:35.1
\t8.4s
\t100_A92_Final_Wide_Roopkund_Twilight.jpg
\tzoom_out
\tFinal twilight fade
"""
    spec = parse_integration_guide(doc_guide)
    assert (spec.width, spec.height, spec.fps, spec.transition_sec) == (1920, 1080, 30.0, 0.4)
    assert len(spec.chapters) == 1
    assert spec.chapters[0].start_sec == 1.5 and spec.chapters[0].end_sec == 128.4
    assert len(spec.beats) == 2
    assert spec.beats[0].number == 1 and spec.beats[0].motion == "zoom_in"
    assert spec.beats[1].number == 109 and spec.beats[1].motion == "zoom_out"

    doc_upload = """Roopkund Documentary — YouTube Upload Details (Hindi, 17:38)
1. Recommended Video Titles (High-CTR Options)
* Primary (Recommended): Roopkund Lake Mystery | Full Hindi Documentary
2. YouTube Description
Himalayan mystery documentary.
3. YouTube Tags (Comma-Separated, Copy-Paste Ready)
Roopkund mystery, skeleton lake india, Uttarakhand mysteries
4. Pinned Comment (Engagement Hook)
कौन सा सच ज़्यादा चौंकाने वाला लगा?
5. Thumbnail & Production Specs
Upload Metadata
\tCategory: Education / Documentary | Language: Hindi (India) | Made for Kids: No
"""
    meta = parse_biopic_upload_details(doc_upload, person_name="The Mystery of Roopkund")
    assert meta.title == "Roopkund Lake Mystery | Full Hindi Documentary"
    assert "Himalayan mystery" in meta.description
    assert meta.tags == ["Roopkund mystery", "skeleton lake india", "Uttarakhand mysteries"]
    assert "चौंकाने वाला" in meta.pinned_comment
    assert meta.category_id == "27" and meta.made_for_kids is False


def test_run_biopic_pipeline_category_isolation(tmp_path: Path, monkeypatch) -> None:
    import insta_agent.biopic_builder as bb
    from insta_agent.db import Database
    from insta_agent.drive_queue import BiopicProjectJob

    fake_projects = [
        BiopicProjectJob(person_name="ScoutOP", folder_id="BP1", category_folder="biopics"),
        BiopicProjectJob(person_name="The Mystery of Roopkund", folder_id="DOC1", category_folder="documentry"),
    ]
    monkeypatch.setattr(bb, "is_drive_available", lambda s: (True, ""))
    monkeypatch.setattr(bb, "list_youtube_biopic_projects", lambda s: fake_projects)

    db = Database(tmp_path / "yt.db")
    settings = Settings(output_dir=tmp_path / "out")

    # Requesting a documentary by name while filtered to biopics -> not found
    r1 = bb.run_biopic_pipeline(settings, db, person_name="Roopkund", category="biopics")
    assert r1["status"] == "BIOPIC_NOT_FOUND"
    # Requesting a biopic by name while filtered to documentary -> not found
    r2 = bb.run_biopic_pipeline(settings, db, person_name="ScoutOP", category="documentary")
    assert r2["status"] == "BIOPIC_NOT_FOUND"
    # Mark only DOC1 done -> documentary queue reports ALREADY_PUBLISHED while biopics still has ScoutOP
    db.record_drive_edit(folder_id="DOC1", folder_name="documentry/Roopkund", category_name="youtube_documentary", edit_style="youtube_long:public")
    r3 = bb.run_biopic_pipeline(settings, db, category="documentary")
    assert r3["status"] == "ALREADY_PUBLISHED"


def test_parse_scoutop_8col_guide_and_unnumbered_upload_details() -> None:
    scout_guide = """ScoutOP (Tanmay Singh) Hindi Biopic — Complete Integration & Sync Guide
* Total Runtime: 14:50.1 (890.07 seconds) | 10 Chapters | 104 Storyline-Synced Visual Beats
|---|(Full HD 16:9), 30 fps (or 25 fps), H.264 MP4
   * Apply subtle Ken Burns motion and a 0.4s–0.6s Cross Dissolve transition between beats.
3. Chapter Breakdown (10 Chapters — YouTube Timestamps)
   * Chapter 01 (00:00.0 – 01:31.4): Hook — Bigg Boss 20, ₹30 Lakh/Month Reveal
   * Chapter 02 (01:31.4 – 03:03.9): Valsad Childhood & Football Dreams
4. Complete 104-Beat Master Sync Table

Beat
\tChapter
\tTimestamp
\tDuration
\tImage Filename
\tType
\tVisual / Narration Cue
\tKen Burns Motion
\t001
\tCH 01
\t00:00.0–00:10.2
\t10.2s
\t01_W1_ScoutOP_BiggBoss20_Real.jpg
\tReal
\tIntro hook: ScoutOP on Bigg Boss 20
\tZoom In (100%→108%)
\t002
\tCH 01
\t00:10.2–00:20.3
\t10.2s
\t26_A20_BiggBoss_Spotlight_Entrance.jpg
\tAI
\tGrand spotlight entrance onto reality stage
\tZoom Out / Pan (108%→100%)
"""
    spec = parse_integration_guide(scout_guide)
    assert spec.transition_sec == 0.4
    assert spec.fps == 30.0
    assert len(spec.chapters) == 2
    assert spec.chapters[0].start_sec == 0.0 and spec.chapters[0].end_sec == 91.4
    assert "Bigg Boss 20" in spec.chapters[0].title
    assert len(spec.beats) == 2
    assert spec.beats[0].filename == "01_W1_ScoutOP_BiggBoss20_Real.jpg"
    assert spec.beats[0].motion == "zoom_in"
    assert "Intro hook" in spec.beats[0].cue
    assert spec.beats[1].filename == "26_A20_BiggBoss_Spotlight_Entrance.jpg"
    assert spec.beats[1].motion == "zoom_out"

    scout_upload = """ScoutOP (Tanmay Singh) Biopic — YouTube Upload Details
Recommended Video Titles (Select One)
* Primary (Highest CTR): Football Injury से ₹30 Lakh/Month तक | ScoutOP (Tanmay Singh) Complete Biopic in Hindi
Ready-to-Paste YouTube Description
Valsad की गलियों से Gaming Icon बनने की दास्तान!
Video Chapters
00:00 Intro
#ScoutOP #TanmaySingh
YouTube Tags (Comma-Separated)
scoutop biography in hindi, scoutop biopic, tanmay singh life story
Pinned Comment Idea
"सबसे ज़्यादा किस मोमेंट ने inspire किया?"
Upload Settings Checklist
Setting Parameter
\tConfiguration Value
\tStatus / Notes
\tCategory
\tGaming (or Entertainment / Education)
\tPrimary: Gaming
\tAudience Designation
\tNo, it's not made for kids
\tStandard COPPA setting
"""
    meta = parse_biopic_upload_details(scout_upload, person_name="ScoutOP")
    assert "ScoutOP" in meta.title
    assert "Video Chapters" in meta.description and "#ScoutOP" in meta.description
    assert meta.tags == ["scoutop biography in hindi", "scoutop biopic", "tanmay singh life story"]
    assert meta.pinned_comment == "सबसे ज़्यादा किस मोमेंट ने inspire किया?"
    assert meta.category_id == "20"
    assert meta.made_for_kids is False


def test_run_biopic_pipeline_skips_incomplete_kits(tmp_path: Path, monkeypatch) -> None:
    import insta_agent.biopic_builder as bb
    from insta_agent.db import Database
    from insta_agent.drive_queue import BiopicProjectJob, DriveItem

    fake_projects = [
        BiopicProjectJob(person_name="Pokhran-II Operation Shakti 1998", folder_id="WIP", category_folder="documentry", guide_file_id="g1"),
        BiopicProjectJob(
            person_name="The Mystery of Roopkund",
            folder_id="READY",
            category_folder="documentry",
            guide_file_id="g2",
            audio_file_id="a2",
            images=(DriveItem(id="i1", name="01.jpg", is_folder=False),),
        ),
    ]
    picked: list[str] = []

    def _fake_download(s, job, dest):
        picked.append(job.person_name)
        return {"guide_text": "", "upload_text": "", "images_dir": tmp_path, "audio_path": None, "srt_path": None, "thumbnail_path": None}

    monkeypatch.setattr(bb, "is_drive_available", lambda s: (True, ""))
    monkeypatch.setattr(bb, "list_youtube_biopic_projects", lambda s: fake_projects)
    monkeypatch.setattr(bb, "download_biopic_project_assets", _fake_download)

    db = Database(tmp_path / "yt.db")
    settings = Settings(output_dir=tmp_path / "out")
    res = bb.run_biopic_pipeline(settings, db, category="documentary")
    assert picked == ["The Mystery of Roopkund"]
    assert res["status"] == "PARSE_FAILED"  # stopped after picking READY kit, not WIP


def test_parse_scoutop_9col_srt_synced_guide_and_short_ch_lines() -> None:
    synced_guide = """ScoutOP (Tanmay Singh) Hindi Biopic — Complete Integration & Sync Guide
* Master Export Settings: 1920×1080 (16:9), 30 fps, H.264 MP4
* Apply a 0.4s–0.6s Cross Dissolve transition between beats.
3. Chapter Breakdown (10 Chapters — YouTube Timestamps)
   * CH 01: 00:00.0–01:32.0 (Beats 001–009)
   * CH 02: 01:32.0–03:04.5 (Beats 010–019)
4. Complete 101-Beat SRT-Synced Master Sync Table

Beat
\tChapter
\tTimestamp
\tDuration
\tImage Filename
\tType
\tExact Spoken Hindi Cue (SRT)
\tVisual / Narration Cue
\tKen Burns Motion
\t001
\tCH 01
\t00:00.0–00:10.9
\t10.9s
\t01_W1_ScoutOP_BiggBoss20_Real.jpg
\tReal
\tछह सितंबर दो हजार छब्बीस।
\t6 Sept 2026: Bigg Boss 20 grand premiere stage
\tZoom In (100%→108%)
\t002
\tCH 01
\t00:10.9–00:23.1
\t12.2s
\t26_A20_BiggBoss_Spotlight_Entrance.jpg
\tAI
\tसामने खड़े थे बॉलीवुड के सुपरस्टार सलमान खान
\tFacing Salman Khan — 30-year-old non-TV outsider
\tZoom Out / Pan (108%→100%)
"""
    spec = parse_integration_guide(synced_guide)
    assert spec.fps == 30.0 and spec.transition_sec == 0.4
    assert len(spec.chapters) == 2
    assert spec.chapters[0].start_sec == 0.0 and spec.chapters[0].end_sec == 92.0
    assert spec.chapters[0].title == "Chapter 01"
    assert spec.chapters[0].top_left_overlay == ""  # Never burn "(Beats 001–009)" onto video!
    assert len(spec.beats) == 2
    assert spec.beats[0].duration_sec == 10.9
    assert spec.beats[0].cue == "6 Sept 2026: Bigg Boss 20 grand premiere stage"
    assert spec.beats[0].motion == "zoom_in"
    assert spec.beats[1].duration_sec == 12.2
    assert spec.beats[1].cue == "Facing Salman Khan — 30-year-old non-TV outsider"
    assert spec.beats[1].motion == "zoom_out"


def test_parse_neeraj_no_motion_table_and_upload_details() -> None:
    neeraj_guide = """Neeraj Chopra Biopic — Complete Integration & Sync Guide
Section 1: Chapter Overview (Exact SRT Boundaries)
Chapter
\tExact Timestamp
\tBeats
\tChapter Title & Storyline Arc
\tCH 01
\t00:00.0–00:51.4
\t001–008
\tCold Open: Doha 2025 (90.23m Historic Throw) & Intro
\tCH 02
\t00:51.4–02:08.7
\t009–018
\tKhandra Roots, Childhood (~80 kg) & First Javelin
Section 3: Complete 94-Beat SRT-Synced Timeline Table
Beat #
\tTimestamp
\tDuration
\tImage Filename
\tSource Type
\tHindi Narration Anchor
\t001
\t00:01.5-00:08.8
\t7.3s
\t001_R01_Neeraj_Tokyo2020_Gold_Podium_Real.jpg
\tReal Photo
\tसोलह मई, दो हजार पच्चीस।
\t002
\t00:08.8-00:15.1
\t6.3s
\t002_R02_Neeraj_Tokyo2020_Javelin_Throw_Real.jpg
\tReal Photo
\tदोहा स्टेडियम।
"""
    spec = parse_integration_guide(neeraj_guide)
    assert len(spec.chapters) == 2
    assert spec.chapters[0].start_sec == 0.0 and spec.chapters[0].end_sec == 51.4
    assert "Doha 2025" in spec.chapters[0].title
    assert len(spec.beats) == 2
    assert spec.beats[0].filename == "001_R01_Neeraj_Tokyo2020_Gold_Podium_Real.jpg"
    assert spec.beats[0].motion == "zoom_in"
    assert spec.beats[1].motion == "zoom_out"  # cycles smoothly when Motion column is omitted

    neeraj_upload = """Neeraj Chopra Biopic — YouTube Upload Details
1. Three High-CTR Title Options (Hindi / Hinglish)
* Option 1 (Primary Recommended): Neeraj Chopra: 80 Kg से 90.23m तक | Full Biopic
* Option 2: Alternate Title
2. Full SEO Description (Copy-Paste Ready)
कहानी हरियाणा के खंडरा गाँव के लड़के की।
#NeerajChopra #JavelinThrow
3. Comma-Separated SEO Tags
Neeraj Chopra, Neeraj Chopra biopic, Javelin Throw India
4. Focused Hashtags (Max 5)
#NeerajChopra #JavelinThrow #OlympicGold
5. Pinned Comment (Copy-Paste Ready)
नीरज चोपड़ा का कौन सा पल सबसे यादगार था?
6. Recommended YouTube Studio Upload Settings
Setting
\tRecommended Value
\tCategory
\tSports (or Education)
\tAudience
\tNo, it's not made for kids
"""
    meta = parse_biopic_upload_details(neeraj_upload, person_name="Neeraj Chopra")
    assert meta.title == "Neeraj Chopra: 80 Kg से 90.23m तक | Full Biopic"
    assert "खंडरा" in meta.description
    assert meta.tags == ["Neeraj Chopra", "Neeraj Chopra biopic", "Javelin Throw India"]
    assert "कौन सा पल" in meta.pinned_comment
    assert meta.category_id == "17"
    assert meta.made_for_kids is False


def test_parse_ratan_tata_type_before_filename_and_prose_motions() -> None:
    ratan_guide = """Ratan Tata Biopic — Complete Integration & Sync Guide
2. Chapter Structure (Exact SRT-Verified Timestamps)
* 00:00 — Chapter 1: 26/11 की वो रात — जलते ताज के बाहर एक निडर इंसान
* 01:00 — Chapter 2: बंबई का टाटा पैलेस और बचपन का अकेलापन
3. Complete 100-Beat SRT-Synced Editing Timeline
Beat
\tIn–Out
\tDur
\tType
\tExact Filename
\tSpoken Hindi SRT Cue (Entry Trigger)
\tMotion / Edit Note
\t001
\t00:00–00:08
\t8.6s
\tREAL
\t001_R01_Taj_Hotel_Mumbai.jpg
\tछब्बीस नवंबर दो हजार आठ की रात।
\tSlow push-in, fade from black
\t002
\t00:08–00:13
\t4.9s
\tAI
\t002_A01_2611_Silhouette_Outside_Taj.jpg
\tचारों तरफ गोलियों की आवाजें।
\tSlow pan across facade
\t003
\t00:13–00:27
\t13.8s
\tREAL
\t003_R02_Taj_Hotel_Mumbai.jpg
\tउस भयानक रात में।
\tZoom out slowly
"""
    spec = parse_integration_guide(ratan_guide)
    assert len(spec.chapters) == 2
    assert spec.chapters[0].start_sec == 0.0 and spec.chapters[0].end_sec == 60.0
    assert spec.chapters[1].start_sec == 60.0 and spec.chapters[1].end_sec >= 70.0
    assert len(spec.beats) == 3
    assert spec.beats[0].filename == "001_R01_Taj_Hotel_Mumbai.jpg" and spec.beats[0].motion == "zoom_in"
    assert spec.beats[1].filename == "002_A01_2611_Silhouette_Outside_Taj.jpg" and spec.beats[1].motion == "pan_right"
    assert spec.beats[2].filename == "003_R02_Taj_Hotel_Mumbai.jpg" and spec.beats[2].motion == "zoom_out"


def test_parse_integration_guide_split_in_out_columns_chernobyl() -> None:
    chernobyl_guide = """Chernobyl Nuclear Disaster 1986 Documentary — Complete Integration & Sync Guide
* Total Runtime: 16:15.07 (975.07 seconds)
3. Master 100-Beat SRT-Synced Timeline Table
#
\tIn
\tOut
\tDur
\tSRT Cue
\tType
\tExact Filename
\tNarration & Visual Sync Beat
\t001
\t00:00.00
\t00:06.17
\t6.17s
\tCue 1
\tReal (R01)
\t001_Chernobyl_NPP_Overview_R01.jpg
\t26 April 1986, 01:23 AM — Chernobyl plant setting
\t002
\t00:06.17
\t00:17.16
\t10.98s
\tCue 2
\tAI (A01)
\t002_Blue_Ionized_Radiation_Beam_A01.jpg
\tBlue beam of light piercing night sky over Pripyat
\t100
\t15:56.16
\t16:15.07
\t18.91s
\tCue 97
\tAI (A30)
\t100_Golden_Dawn_Over_Chernobyl_Arch_A30.jpg
\tFinal legacy: when secrecy outweighs truth, humanity pays
"""
    spec = parse_integration_guide(chernobyl_guide)
    assert len(spec.beats) == 3
    assert spec.beats[0].number == 1
    assert spec.beats[0].start_sec == 0.0 and spec.beats[0].end_sec == 6.17
    assert spec.beats[0].filename == "001_Chernobyl_NPP_Overview_R01.jpg"
    assert spec.beats[0].cue == "26 April 1986, 01:23 AM — Chernobyl plant setting"
    assert spec.beats[1].filename == "002_Blue_Ionized_Radiation_Beam_A01.jpg"
    assert spec.beats[2].number == 100
    assert spec.beats[2].end_sec == 975.07
    assert spec.beats[2].filename == "100_Golden_Dawn_Over_Chernobyl_Arch_A30.jpg"
    assert spec.total_duration_sec == 975.07


def test_render_biopic_resolves_replaced_beat_number_prefix(tmp_path: Path) -> None:
    import numpy as np
    from PIL import Image
    from insta_agent.biopic_builder import BiopicBeat, BiopicTimelineSpec, render_biopic_video
    from insta_agent.config import Settings, resolve_ffmpeg_exe
    import subprocess

    imgs = tmp_path / "images"
    imgs.mkdir()
    # Provide replaced filename sharing beat prefix `057_` instead of `057_Old_Name.jpg`
    Image.new("RGB", (640, 360), (20, 60, 120)).save(imgs / "057_New_Replacement_AI.jpg")
    wav_path = tmp_path / "audio.wav"
    ff = resolve_ffmpeg_exe(Settings())
    subprocess.run(
        [ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "1.0", str(wav_path)],
        check=True,
    )
    spec_ok = BiopicTimelineSpec(
        width=640,
        height=360,
        fps=12.0,
        transition_sec=0.0,
        beats=[BiopicBeat(number=57, start_sec=0.0, end_sec=1.0, duration_sec=1.0, filename="057_Old_Name.jpg", motion="static")],
    )
    out_mp4 = tmp_path / "ok.mp4"
    info = render_biopic_video(Settings(), spec_ok, images_dir=imgs, audio_path=wav_path, srt_path=None, out_mp4_path=out_mp4)
    assert out_mp4.exists() and info["duration_sec"] >= 0.9

    spec_miss = BiopicTimelineSpec(
        width=640,
        height=360,
        fps=12.0,
        transition_sec=0.0,
        beats=[BiopicBeat(number=99, start_sec=0.0, end_sec=1.0, duration_sec=1.0, filename="099_Missing.jpg", motion="static")],
    )
    import pytest
    with pytest.raises(FileNotFoundError, match="099_Missing.jpg"):
        render_biopic_video(Settings(), spec_miss, images_dir=imgs, audio_path=wav_path, srt_path=None, out_mp4_path=tmp_path / "miss.mp4")


def test_parse_upload_details_multiline_primary_title_and_bullet_settings() -> None:
    from insta_agent.biopic_builder import parse_biopic_upload_details

    chandrayaan_doc = """Chandrayaan-3 Mission 2023 - YouTube Upload Details
Primary Title:
How India Went From Rocket on a Bicycle to the Moon's South Pole | Chandrayaan-3 Hindi Documentary
Ready-to-Paste YouTube Description
23 अगस्त 2023 की शाम, ठीक 5:45 बजे।

#Chandrayaan3 #ISRO #HindiDocumentary
YouTube Tags (Comma-Separated)
Chandrayaan 3, ISRO documentary Hindi, Vikram Lander, Pragyan Rover
Pinned Comment
Aap kahan the jab Vikram Lander utra?
Upload Settings
* Category: Education
* Audience: No, it's not made for kids
"""
    meta = parse_biopic_upload_details(chandrayaan_doc, person_name="Chandrayaan-3 Mission 2023")
    assert meta.title == "How India Went From Rocket on a Bicycle to the Moon's South Pole | Chandrayaan-3 Hindi Documentary"
    assert meta.category_id == "27"
    assert meta.made_for_kids is False
    assert "Chandrayaan 3" in meta.tags and "Vikram Lander" in meta.tags
    assert "Aap kahan the" in meta.pinned_comment


def test_stitch_video_parts_lossless_copy_and_pipeline_preview(tmp_path: Path) -> None:
    import subprocess
    from unittest.mock import patch

    from insta_agent.biopic_builder import run_biopic_pipeline, stitch_video_parts
    from insta_agent.config import Settings, resolve_ffmpeg_exe
    from insta_agent.db import Database
    from insta_agent.drive_queue import BiopicProjectJob, DriveItem

    ff = resolve_ffmpeg_exe(Settings())
    parts_dir = tmp_path / "parts_src"
    parts_dir.mkdir()
    part_paths: list[Path] = []
    for idx, color in enumerate(("red", "green", "blue"), start=1):
        p = parts_dir / f"{idx:03d}_Part.mp4"
        subprocess.run(
            [
                ff, "-y", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24:duration=1",
                "-f", "lavfi", "-i", f"sine=frequency={440 + idx * 110}:sample_rate=48000:duration=1",
                "-shortest",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-ac", "2",
                str(p),
            ],
            check=True,
        )
        part_paths.append(p)

    out_mp4 = tmp_path / "stitched.mp4"
    info = stitch_video_parts(Settings(), part_paths, out_mp4)
    assert out_mp4.exists()
    assert info["stitch_mode"] == "lossless_copy"
    assert info["parts_stitched"] == 3
    assert info["has_audio"] is True
    assert info["width"] == 640 and info["height"] == 360
    assert 2.8 <= info["duration_sec"] <= 3.3

    # Also verify run_biopic_pipeline accepts a parts-only kit (no audio_file_id / images)
    settings = Settings(data_dir=tmp_path, output_dir=tmp_path / "out")
    db = Database(tmp_path / "yt.db")
    job = BiopicProjectJob(
        person_name="Chandrayaan-3 Test",
        folder_id="ch3_test",
        category_folder="documentry",
        parts=tuple(DriveItem(id=f"id_{i}", name=p.name, is_folder=False, mime_type="video/mp4") for i, p in enumerate(part_paths, 1)),
    )
    fake_assets = {
        "guide_text": "",
        "upload_text": "Primary Title:\nTest Doc Title\nUpload Settings\n* Category: Education\n",
        "thumbnail_path": None,
        "audio_path": None,
        "srt_path": None,
        "images_dir": tmp_path / "empty_imgs",
        "images_count": 0,
        "parts_dir": parts_dir,
        "part_paths": part_paths,
    }
    with (
        patch("insta_agent.biopic_builder.is_drive_available", return_value=(True, "")),
        patch("insta_agent.biopic_builder.list_youtube_biopic_projects", return_value=[job]),
        patch("insta_agent.biopic_builder.download_biopic_project_assets", return_value=fake_assets),
    ):
        res = run_biopic_pipeline(settings, db, category="documentary", publish=False)
    assert res["status"] == "RENDERED_PREVIEW"
    assert res["title"] == "Test Doc Title"
    assert res["parts_stitched"] == 3
    assert res["stitch_mode"] == "lossless_copy"
