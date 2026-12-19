"""Unit tests for the autonomous invideo CLI editor backend."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.invideo_engine import (
    _collect_script_diagnostics,
    _extract_credits_new,
    _extract_export_download_url,
    _extract_json_payload,
    _find_bin_items,
    _find_first_str,
    _find_sequence_assets,
    _gemini_model_candidates,
    extract_ts_code,
    run_invideo_editor_pipeline,
)


def test_extract_ts_code_strips_markdown_fences() -> None:
    raw = "Here is the script:\n```typescript\nimport edit from \"@iv/edit\";\nexport default () => ({ ok: true });\n```\n"
    code = extract_ts_code(raw)
    assert code.startswith('import edit from "@iv/edit";')
    assert "```" not in code
    assert "export default" in code


def test_extract_json_payload_tolerates_log_prefix() -> None:
    raw = "Notice: syncing state\n{\"url\": \"https://invideo.io/@u/proj\", \"id\": \"T1\"}"
    parsed = _extract_json_payload(raw)
    assert parsed["url"] == "https://invideo.io/@u/proj"
    assert _find_first_str(parsed, ("id",)) == "T1"


def test_extract_credits_and_diagnostics() -> None:
    assert _extract_credits_new({"plan": {"credits_new": 2.5}}) == 2.5
    assert _extract_credits_new({"credits_new": 0}) == 0.0
    diags = _collect_script_diagnostics({
        "diagnostics": [{"line": 12, "message": "Property foo does not exist"}],
        "lints": ["gap between clips"],
    })
    assert diags == ["line 12: Property foo does not exist", "gap between clips"]


def test_find_bin_items_and_export_url() -> None:
    show = {
        "timeline": {"id": "T1"},
        "assets": [
            {"id": "m1", "name": "clip1.mp4", "kind": "video", "url": "https://invideo.io/a/1"},
            {"id": "m1", "name": "clip1.mp4", "kind": "video", "url": "https://invideo.io/a/1"},
            {"id": "m2", "name": "music.mp3", "kind": "audio", "url": "https://invideo.io/a/2"},
        ],
    }
    items = _find_bin_items(show)
    assert len(items) == 2
    assert items[0]["id"] == "m1"
    assert items[1]["name"] == "music.mp3"

    exp = {"status": "completed", "export": {"files": [{"file": "https://m.invideo.io/exports/abc.mp4"}]}}
    assert _extract_export_download_url(exp) == "https://m.invideo.io/exports/abc.mp4"


def test_gemini_model_candidates_puts_38_flash_first() -> None:
    s = Settings(gemini_api_key="k", gemini_video_editor_model="gemini-3.8-flash")
    cands = _gemini_model_candidates(s)
    assert cands[0] == "gemini-3.8-flash"
    assert "gemini-2.5-pro" not in cands


def test_pipeline_returns_auth_required_when_signed_out(tmp_path: Path) -> None:
    vid = tmp_path / "clip.mp4"
    vid.write_bytes(b"fake")
    s = Settings(gemini_api_key="dummy", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    with (
        patch("insta_agent.invideo_engine.resolve_invideo_exe", return_value="invideo"),
        patch("insta_agent.invideo_engine.InvideoCli.auth_status", return_value=(False, "You aren't signed in.")),
    ):
        res = run_invideo_editor_pipeline(s, media_paths=[vid], notify_telegram=False)
    assert res["status"] == "AUTH_REQUIRED"
    assert res["engine"] == "invideo"


def test_find_sequence_assets_from_asset_show() -> None:
    asset_show = {
        "pages": [
            {
                "threads": [
                    {
                        "sequences": [
                            {"kind": "timeline", "name": "Edit", "url": "https://invideo.io/p/tree/main/seq-1.1"},
                            {"kind": "video", "name": "bike.mp4", "url": "https://invideo.io/p/notebook/seq-1.2"},
                            {"kind": "audio", "name": "dark_trap_ride", "url": "https://invideo.io/p/notebook/seq-1.7"},
                            {"kind": "audio", "name": "dark_trap_ride", "url": "https://invideo.io/p/notebook/seq-1.7"},
                        ]
                    }
                ]
            }
        ]
    }
    seqs = _find_sequence_assets(asset_show)
    assert len(seqs) == 2
    assert seqs[0]["kind"] == "video"
    assert seqs[1]["name"] == "dark_trap_ride"


def test_select_best_music_window_returns_whole_short_track(tmp_path: Path) -> None:
    from insta_agent.invideo_engine import select_best_music_window

    audio = tmp_path / "short.mp3"
    audio.write_bytes(b"fake")
    s = Settings(gemini_api_key="", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    with patch("insta_agent.invideo_engine._probe_audio_duration_sec", return_value=14.0):
        picked = select_best_music_window(s, audio, clip_duration_sec=15.0, work_dir=tmp_path / "work")
    assert picked.clip_path == audio
    assert picked.start_sec == 0.0
    assert picked.duration_sec == 14.0


def test_compute_energy_windows_picks_non_overlapping_peaks(tmp_path: Path) -> None:
    import numpy as np
    from insta_agent.invideo_engine import _compute_energy_windows

    sr = 8000
    t = np.linspace(0, 60.0, int(sr * 60.0), endpoint=False, dtype=np.float32)
    sig = np.zeros_like(t)
    # Loud drop at 18..33s and second peak at 42..57s
    sig[(t >= 18) & (t < 33)] = 0.8 * np.sin(2 * np.pi * 120 * t[(t >= 18) & (t < 33)])
    sig[(t >= 42) & (t < 57)] = 0.6 * np.sin(2 * np.pi * 220 * t[(t >= 42) & (t < 57)])
    pcm = (sig * 32767.0).astype(np.int16).tobytes()

    class _FakeProc:
        returncode = 0
        stdout = pcm

    with patch("insta_agent.invideo_engine.subprocess.run", return_value=_FakeProc()):
        wins = _compute_energy_windows(tmp_path / "song.mp3", "ffmpeg", window_sec=15.0, total_dur=60.0, max_candidates=2)
    assert len(wins) >= 1
    assert 16.0 <= wins[0][0] <= 20.0


def test_cli_edit_uses_invideo_when_ready_and_falls_back_to_ffmpeg_when_unavailable(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import cli
    from insta_agent.db import Database

    vid = tmp_path / "clip.mp4"
    vid.write_bytes(b"MP4")
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        editor_engine="invideo",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )

    invideo_calls: list[dict] = []
    ffmpeg_calls: list[dict] = []
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "Database", lambda db_path: Database(db_path))
    monkeypatch.setattr(
        cli,
        "run_invideo_editor_pipeline",
        lambda cfg, **kw: invideo_calls.append(dict(kw)) or {"status": "EDITED", "engine": "invideo"},
    )
    monkeypatch.setattr(
        cli,
        "run_editor_pipeline",
        lambda cfg, db, **kw: ffmpeg_calls.append(dict(kw)) or {"status": "EDITED", "engine": "ffmpeg"},
    )

    # Case 1: invideo CLI installed & signed in -> uses invideo
    monkeypatch.setattr(cli, "is_invideo_ready", lambda cfg: (True, "signed in"))
    rc1 = cli.main(["edit", "--account", "hi", "--media", str(vid), "--no-telegram"])
    assert rc1 == 0
    assert len(invideo_calls) == 1
    assert len(ffmpeg_calls) == 0

    # Case 2: invideo CLI unavailable / signed out -> automatically falls back to local ffmpeg
    monkeypatch.setattr(cli, "is_invideo_ready", lambda cfg: (False, "not installed"))
    rc2 = cli.main(["edit", "--account", "hi", "--media", str(vid), "--no-telegram"])
    assert rc2 == 0
    assert len(invideo_calls) == 1
    assert len(ffmpeg_calls) == 1


def test_normalize_media_to_9_16_handles_portrait_and_landscape(tmp_path: Path) -> None:
    from PIL import Image
    from insta_agent.invideo_engine import _normalize_media_to_9_16
    from insta_agent.models import EditMediaAsset

    port_vid = tmp_path / "port.mp4"
    port_vid.write_bytes(b"PORT")
    land_img = tmp_path / "land.jpg"
    Image.new("RGB", (1920, 1080), color=(20, 30, 40)).save(land_img, format="JPEG")
    land_vid = tmp_path / "land.mp4"
    land_vid.write_bytes(b"LAND")

    probed = [
        EditMediaAsset(media_id="m1", kind="video", local_path=str(port_vid), filename="port.mp4", duration_sec=5.0, width=1080, height=1920),
        EditMediaAsset(media_id="m2", kind="image", local_path=str(land_img), filename="land.jpg", duration_sec=0.0, width=1920, height=1080),
        EditMediaAsset(media_id="m3", kind="video", local_path=str(land_vid), filename="land.mp4", duration_sec=8.0, width=1920, height=1080),
    ]
    media_items = [("video", port_vid), ("image", land_img), ("video", land_vid)]

    ff_cmds: list[list[str]] = []

    class _FakeProc:
        returncode = 0
        stderr = ""

    def _fake_run(cmd, **kw):
        ff_cmds.append(list(cmd))
        Path(cmd[-1]).write_bytes(b"VERT_MP4")
        return _FakeProc()

    def _fake_probe(ffmpeg_exe, path, *, kind, media_id):
        if kind == "image":
            with Image.open(path) as im:
                return EditMediaAsset(media_id=media_id, kind="image", local_path=str(path), filename=path.name, duration_sec=0.0, width=im.width, height=im.height)
        return EditMediaAsset(media_id=media_id, kind="video", local_path=str(path), filename=path.name, duration_sec=8.0, width=1080, height=1920)

    with (
        patch("insta_agent.invideo_engine.subprocess.run", side_effect=_fake_run),
        patch("insta_agent.invideo_engine.probe_media_asset", side_effect=_fake_probe),
    ):
        out_media, out_probed = _normalize_media_to_9_16("ffmpeg", media_items, probed, tmp_path / "work")

    # Portrait video stays untouched
    assert out_media[0][1] == port_vid
    # Landscape image cropped to exact 1080x1920
    assert out_media[1][1] != land_img
    assert out_probed[1].width == 1080 and out_probed[1].height == 1920
    # Landscape video re-encoded with crop=1080:1920
    assert len(ff_cmds) == 1
    assert "crop=1080:1920" in " ".join(ff_cmds[0])
    assert out_media[2][1].name == "land_9x16.mp4"
    assert out_probed[2].width == 1080 and out_probed[2].height == 1920

