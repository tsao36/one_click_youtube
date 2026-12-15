"""Tests for the customizable End Message Scene (Thanks & Subscribe)."""
from __future__ import annotations

import json
import threading
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from core.base_pipeline import BasePipeline
from core.chapter_framework import build_chapter_timeline
from core.end_message import (
    DEFAULT_END_MESSAGE_EN,
    DEFAULT_END_MESSAGE_ZH,
    END_MESSAGE_FONT_PRESETS,
    END_MESSAGE_SCENE_ID,
    ensure_end_message_audio,
    get_end_message_config,
    normalize_end_message_config,
    resolve_end_message_font_path,
    resolve_project_tts_profile,
    sanitize_hex_color,
    split_end_message_phrases,
    spoken_end_message_text,
)
from core.models import Asset, ProjectData, Scene, Status
from core.project_manager import Project
from generators.motion_callout_generator import extract_motion_callouts
from rendering import ken_burns
from rendering.ffmpeg_renderer import _clip_key, scene_has_real_image
from rendering.transitions import Slot


class _DummyPipeline(BasePipeline):
    def _run_research(self): pass
    def _run_script(self): pass
    def _run_scenes(self): pass
    def _run_prompts(self): pass
    def _run_images(self): pass
    def _run_animation(self): pass


def _write_dummy_wav(path: Path, duration_sec: float = 1.5, sample_rate: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = int(duration_sec * sample_rate)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)


def _make_mock_project(tmp_path: Path, settings: dict | None = None, scenes: list[Scene] | None = None) -> MagicMock:
    (tmp_path / "subtitles").mkdir(parents=True, exist_ok=True)
    p = MagicMock(spec=Project)
    p.id = "test_end_msg_proj"
    p.dir = tmp_path
    p.lock = threading.RLock()
    merged_settings = {
        "video": {"width": 1920, "height": 1080, "fps": 30, "language": "Traditional Chinese"},
        "voice": {"profile": "default_local", "lead_in": 0.25, "pause_after_scene": 0.35, "sample_rate": 48000},
        "rendering": {"transition": "crossfade", "transition_duration": 0.2, "phase_turns_enabled": False},
        "animation": {"min_motion_zoom": 1.04, "max_motion_zoom": 1.08, "oversample": 1},
        "subtitles": {"style": "youtube_standard", "font": "jf-openhuninn-2.1", "motion_graphics_callouts": True},
        **(settings or {}),
    }
    p.settings = merged_settings
    p.data = ProjectData(id="test_end_msg_proj", topic="Test Topic", created_at="2026-12-14T10:00:00", settings=merged_settings)
    p.path = lambda *parts: tmp_path.joinpath(*parts)
    p.abs = lambda rel: (tmp_path / rel) if rel else None
    p.rel = lambda path: Path(path).relative_to(tmp_path).as_posix()
    p.save = MagicMock()
    p.save_scenes = MagicMock()
    p.set_stage = MagicMock()
    p.activity = MagicMock()
    sc_list = scenes or []
    p.scenes = sc_list
    p.active_scenes.return_value = [s for s in sc_list if getattr(s, "enabled", True)]
    return p


def test_config_normalization_and_helpers():
    assert sanitize_hex_color("#abc", "#000000") == "#AABBCC"
    assert sanitize_hex_color("123456", "#000000") == "#123456"
    assert sanitize_hex_color("invalid", "#FFFFFF") == "#FFFFFF"

    cfg_zh = normalize_end_message_config({"enabled": True, "font_size": 200}, language="Traditional Chinese")
    assert cfg_zh["enabled"] is True
    assert cfg_zh["text"] == DEFAULT_END_MESSAGE_ZH
    assert cfg_zh["font"] == "jf-openhuninn-2.1"
    assert cfg_zh["text_color"] == "#111111"
    assert cfg_zh["bg_color"] == "#FFFFFF"
    assert cfg_zh["font_size"] == 120

    cfg_en = normalize_end_message_config({"enabled": True}, language="English")
    assert cfg_en["text"] == DEFAULT_END_MESSAGE_EN

    phrases = split_end_message_phrases("感謝您的收看\n歡迎按讚訂閱頻道")
    assert phrases == ["感謝您的收看", "歡迎按讚訂閱頻道"]
    spoken = spoken_end_message_text("感謝您的收看\n歡迎按讚訂閱頻道")
    assert spoken == "感謝您的收看，歡迎按讚訂閱頻道"


def test_all_preset_fonts_resolve_to_real_files():
    for preset in END_MESSAGE_FONT_PRESETS:
        resolved = resolve_end_message_font_path(preset["id"])
        assert resolved is not None and resolved.is_file(), f"Missing font file for {preset['id']}"


def test_tts_resolution_and_caching(tmp_path: Path):
    sc1 = Scene(
        scene_id=1,
        section="Hook",
        narration="開場內容",
        audio_duration=2.5,
        voice_profile="mytsaovoice",
        audio=Asset(status=Status.COMPLETED, path="audio/scene_001.wav", meta={"voice": "mytsaovoice", "provider": "bluemagpie"}),
    )
    proj = _make_mock_project(
        tmp_path,
        settings={
            "voice_profile": "mytsaovoice",
            "end_message": {
                "enabled": True,
                "text": "感謝您的收看\n歡迎訂閱頻道",
                "font": "Iansui",
                "text_color": "#111111",
                "bg_color": "#FFFFFF",
                "font_size": 54,
            },
        },
        scenes=[sc1],
    )

    fake_profile = {"name": "mytsaovoice", "provider": "bluemagpie"}
    with patch("core.end_message.list_profiles", return_value=[fake_profile]), \
         patch("core.end_message.load_profile", return_value=fake_profile), \
         patch("core.end_message.synthesize") as mock_synth:
        def _fake_synth(text, prof, out_wav, cfg, provider_override=None):
            _write_dummy_wav(out_wav, 3.2)
            return {"duration": 3.2, "provider": provider_override or "bluemagpie", "is_cloud": False}

        mock_synth.side_effect = _fake_synth

        v_name, _, prov = resolve_project_tts_profile(proj)
        assert v_name == "mytsaovoice"
        assert prov == "bluemagpie"

        meta1 = ensure_end_message_audio(proj)
        assert meta1 is not None
        assert meta1["voice"] == "mytsaovoice"
        assert meta1["provider"] == "bluemagpie"
        assert meta1["duration"] == 3.2
        assert mock_synth.call_count == 1
        assert mock_synth.call_args.kwargs.get("provider_override") == "bluemagpie"

        # Second call with unchanged text & voice hits cache
        meta2 = ensure_end_message_audio(proj)
        assert meta2 == meta1
        assert mock_synth.call_count == 1

        # Changing text triggers re-synthesis with same TTS
        proj.data.settings["end_message"]["text"] = "謝謝收看\n請訂閱支持"
        meta3 = ensure_end_message_audio(proj)
        assert meta3 is not None
        assert mock_synth.call_count == 2


def test_timeline_and_subtitles_and_callouts_integration(tmp_path: Path):
    sc1 = Scene(
        scene_id=1,
        section="正文",
        narration="這支影片探討全球晶片供應鏈的關鍵轉折，預計投入 120 億美元。",
        audio_duration=4.0,
        image=Asset(status=Status.COMPLETED, path="images/scene_001.png"),
        audio=Asset(status=Status.COMPLETED, path="audio/scene_001.wav"),
    )
    _write_dummy_wav(tmp_path / "audio" / "scene_001.wav", 4.0)
    _write_dummy_wav(tmp_path / "audio" / "end_message.wav", 3.5)
    (tmp_path / "audio" / "end_message_meta.json").write_text(
        json.dumps({"duration": 3.5, "voice": "default_local", "provider": "edge"}),
        encoding="utf-8",
    )

    proj_disabled = _make_mock_project(tmp_path, settings={"end_message": {"enabled": False}}, scenes=[sc1])
    exp_dis, slots_dis, _ = build_chapter_timeline(proj_disabled)
    assert len(exp_dis) == 1
    assert len(slots_dis) == 1

    proj_enabled = _make_mock_project(
        tmp_path,
        settings={
            "end_message": {
                "enabled": True,
                "text": "感謝您的收看\n歡迎按讚訂閱",
                "font": "GenYoMin2 TW",
                "text_color": "#222222",
                "bg_color": "#F5F0E6",
                "font_size": 58,
            }
        },
        scenes=[sc1],
    )
    exp_en, slots_en, _ = build_chapter_timeline(proj_enabled)
    assert len(exp_en) == 2
    assert exp_en[-1].scene_id == END_MESSAGE_SCENE_ID
    assert exp_en[-1].visual_type == "end_message"
    assert scene_has_real_image(proj_enabled, exp_en[-1]) is True
    assert slots_en[-1].audio_length == pytest.approx(3.5, abs=0.05)

    # _clip_key changes when styling changes
    k1 = _clip_key(exp_en[-1], slots_en[-1], 640, 360, 30, proj_enabled)
    exp_en[-1].meta["end_message"]["bg_color"] = "#000000"
    k2 = _clip_key(exp_en[-1], slots_en[-1], 640, 360, 30, proj_enabled)
    assert k1 != k2

    # Motion callouts skip end_message
    callouts = extract_motion_callouts(exp_en, slots_en, banner_style="corner_metric")
    assert all(c.get("scene_id") != END_MESSAGE_SCENE_ID for c in callouts)

    # _run_subtitles does NOT emit bottom SRT cues for end_message
    pipe = _DummyPipeline(proj_enabled)
    with patch("core.end_message.ensure_end_message_audio", return_value={"duration": 3.5}):
        pipe._run_subtitles()
    srt_text = (tmp_path / "subtitles" / "subtitles.srt").read_text(encoding="utf-8")
    assert "全球晶片供應鏈" in srt_text
    assert "感謝您的收看" not in srt_text
    assert "歡迎按讚訂閱" not in srt_text


def test_render_end_message_card_ffmpeg_and_pillow(tmp_path: Path):
    out_mp4 = tmp_path / "end_message_test.mp4"
    ken_burns.render_end_message_card(
        text="感謝您的收看\n歡迎按讚訂閱頻道",
        output=out_mp4,
        seconds=2.5,
        width=640,
        height=360,
        fps=24,
        font_name="GenYoMin2 TW",
        text_color="#112233",
        bg_color="#F5F0E6",
        font_size=54,
        audio_lead_in=0.2,
        audio_duration=1.8,
    )
    assert out_mp4.is_file() and out_mp4.stat().st_size > 2000

    # Extract a mid-clip frame and verify background color matches #F5F0E6 (245, 240, 230)
    from rendering.ffmpeg_utils import duration as ff_dur, run_ffmpeg
    assert ff_dur(out_mp4) == pytest.approx(2.5, abs=0.2)
    frame_png = tmp_path / "frame.png"
    run_ffmpeg(["-ss", "1.0", "-i", str(out_mp4), "-frames:v", "1", str(frame_png)])
    assert frame_png.is_file()
    with Image.open(frame_png) as im:
        r, g, b = im.convert("RGB").getpixel((20, 20))
        assert abs(r - 245) <= 12
        assert abs(g - 240) <= 12
        assert abs(b - 230) <= 12


def test_api_end_message_endpoints_and_fonts_mount(tmp_path: Path):
    from fastapi.testclient import TestClient
    import api_server

    client = TestClient(api_server.app)

    # Static font mount should serve fonts for live webapp preview
    font_resp = client.get("/fonts/jf-openhuninn-2.1.ttf")
    assert font_resp.status_code == 200
    assert len(font_resp.content) > 10000

    with patch("api_server.PROJECTS_DIR", tmp_path), \
         patch("core.project_manager.PROJECTS_DIR", tmp_path), \
         patch("api_server.queue_pipeline_run"):
        create_resp = client.post(
            "/api/projects",
            json={
                "topic": "End Message Integration Test",
                "duration_minutes": 0.5,
                "start_now": False,
                "end_message": {
                    "enabled": True,
                    "text": "謝謝觀看\n記得訂閱",
                    "font": "Iansui",
                    "text_color": "#FFFFFF",
                    "bg_color": "#0F172A",
                    "font_size": 60,
                },
            },
        )
        assert create_resp.status_code == 200
        pid = create_resp.json()["project_id"]

        get_resp = client.get(f"/api/projects/{pid}/end_message")
        assert get_resp.status_code == 200
        body = get_resp.json()
        assert body["end_message"]["enabled"] is True
        assert body["end_message"]["font"] == "Iansui"
        assert body["end_message"]["text_color"] == "#FFFFFF"
        assert body["end_message"]["bg_color"] == "#0F172A"
        assert body["end_message"]["font_size"] == 60
        assert "voice_profile" in body
        assert "tts_provider" in body

        save_resp = client.post(
            f"/api/projects/{pid}/save_end_message_config",
            json={
                "enabled": True,
                "text": "感謝您的收看\n請訂閱頻道",
                "font": "GenYoMin2 TW",
                "text_color": "#111111",
                "bg_color": "#FFFFFF",
                "font_size": 54,
            },
        )
        assert save_resp.status_code == 200
        assert save_resp.json()["end_message"]["font"] == "GenYoMin2 TW"

        with patch("api_server.queue_pipeline_job", return_value=True) as mock_q:
            rerender_resp = client.post(
                f"/api/projects/{pid}/rerender_end_message_and_video",
                json={
                    "enabled": True,
                    "text": "感謝您的收看\n請訂閱頻道",
                    "font": "GenYoMin2 TW",
                    "text_color": "#111111",
                    "bg_color": "#FFFFFF",
                    "font_size": 54,
                },
            )
            assert rerender_resp.status_code == 200
            assert rerender_resp.json()["status"] == "started"
            mock_q.assert_called_once()
