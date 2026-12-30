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



def test_default_backdrop_renders_non_empty_end_screen_slots(tmp_path: Path):
    from core.end_message import DEFAULT_BACKDROP_PATH
    from rendering.ken_burns import render_end_message_frame

    assert DEFAULT_BACKDROP_PATH.is_file(), "Missing data/end_message/default_backdrop.jpg"

    rec_thumb = tmp_path / "rec_thumb.png"
    Image.new("RGB", (640, 360), (220, 60, 40)).save(rec_thumb)
    av_img = tmp_path / "avatar.png"
    Image.new("RGB", (256, 256), (40, 120, 220)).save(av_img)

    frame = render_end_message_frame(
        text=DEFAULT_END_MESSAGE_ZH,
        width=960,
        height=540,
        phrase_index=1,
        style="template_backdrop",
        backdrop_image=DEFAULT_BACKDROP_PATH,
        recommended_video={
            "project_id": "demo_rec",
            "title": "精選深度影片測試標題",
            "thumbnail_path": rec_thumb,
        },
        channel_info={
            "title": "曹曹瞭事",
            "handle": "@tsaotsao64",
            "avatar_path": av_img,
        },
    )
    assert frame.size == (960, 540)
    # Bottom-left recommended thumbnail area should match red-orange thumbnail (NOT pale mint placeholder ~216,236,234)
    bl_rgb = frame.getpixel((int(0.18 * 960), int(0.76 * 540)))
    assert bl_rgb[0] > 180 and bl_rgb[2] < 90, f"Expected populated red thumbnail, got {bl_rgb}"
    # Bottom-right subscribe avatar center should match blue avatar (NOT pale mint placeholder)
    br_rgb = frame.getpixel((int(0.8716 * 960), int(0.78 * 540)))
    assert br_rgb[2] > 170 and br_rgb[0] < 90, f"Expected populated blue avatar, got {br_rgb}"


def test_resolve_tts_profile_reads_nested_voice_profile():
    fake_p = MagicMock()
    fake_p.settings = {"video": {"language": "Traditional Chinese"}, "voice": {"profile": "voai_明達"}}
    fake_p.data = ProjectData(id="p_nested", topic="T", created_at="2026-12-20T00:00:00", settings=fake_p.settings)
    fake_p.active_scenes.return_value = []
    fake_p.is_avatar_enabled.return_value = False

    fake_profiles = [
        {"name": "default_local", "provider": "bluemagpie", "is_default": True},
        {"name": "voai_明達", "provider": "voai", "is_default": False},
    ]
    with patch("core.end_message.list_profiles", return_value=fake_profiles), \
         patch("core.end_message.load_profile", side_effect=lambda n: next(x for x in fake_profiles if x["name"] == n)):
        name, _, prov = resolve_project_tts_profile(fake_p)
    assert name == "voai_明達"
    assert prov == "voai"


def test_resolve_end_message_assets_and_youtube_links(tmp_path: Path):
    from core.end_message import resolve_end_message_assets
    import core.youtube_uploader as yu

    other_dir = tmp_path / "rec_proj"
    (other_dir / "output").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 360), (20, 80, 120)).save(other_dir / "output" / "thumbnail.png")
    (other_dir / "project.json").write_text(
        json.dumps({
            "id": "rec_proj",
            "title": "推薦影片ABC",
            "updated_at": "2026-12-20T12:00:00",
            "outputs": {
                "youtube_video_id": "VID_ABC123",
                "youtube_url": "https://www.youtube.com/watch?v=VID_ABC123",
                "youtube_uploaded_at": "2026-12-20T12:00:00",
            },
        }),
        encoding="utf-8",
    )

    cur_dir = tmp_path / "cur_proj"
    cur_dir.mkdir(parents=True, exist_ok=True)
    cur_proj = _make_mock_project(
        cur_dir,
        settings={
            "project_mode": "explainer_video",
            "youtube": {"channel_handle": "@tsaotsao64", "channel_url": "https://www.youtube.com/@tsaotsao64"},
            "end_message": {"enabled": True, "style": "template_backdrop"},
        },
    )
    cur_proj.id = "cur_proj"

    with patch("core.project_manager.PROJECTS_DIR", tmp_path):
        assets = resolve_end_message_assets(cur_proj)
        assert assets["backdrop_path"] is not None
        assert assets["recommended_video"]["project_id"] == "rec_proj"
        assert assets["recommended_video"]["title"] == "推薦影片ABC"
        assert assets["recommended_video"]["youtube_url"] == "https://www.youtube.com/watch?v=VID_ABC123"
        assert "sub_confirmation=1" in assets["channel"]["subscribe_url"]

        meta = yu.generate_youtube_metadata(cur_proj, defer_slow=True)
        assert "sub_confirmation=1" in meta["description"]
        assert "https://www.youtube.com/watch?v=VID_ABC123" in meta["description"]
        assert meta["end_message_recommended_title"] == "推薦影片ABC"


def test_append_end_message_to_final_video_idempotent_and_restore(tmp_path: Path):
    import os
    import time
    from core.end_message import append_end_message_to_final_video, should_use_mp4_append_mode
    from rendering.ffmpeg_utils import duration as ff_dur, run_ffmpeg

    final_mp4 = tmp_path / "final" / "test_append.mp4"
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([
        "-f", "lavfi", "-i", "color=c=0x1e293b:s=640x360:d=1.2:r=24",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", "1.2", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", str(final_mp4),
    ])
    thumb = tmp_path / "output" / "thumbnail.png"
    thumb.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 360), (200, 150, 20)).save(thumb)
    future_t = time.time() + 2
    os.utime(thumb, (future_t, future_t))

    proj = _make_mock_project(
        tmp_path,
        settings={
            "project_mode": "explainer_video",
            "end_message": {"enabled": True, "style": "template_backdrop", "text": "感謝您的收看\n歡迎訂閱"},
        },
    )
    proj.id = "test_append"
    proj.data.outputs["final"] = "final/test_append.mp4"

    assert should_use_mp4_append_mode(proj) is True

    wav_path = tmp_path / "audio" / "end_message.wav"
    _write_dummy_wav(wav_path, duration_sec=1.5, sample_rate=48000)

    with patch("core.end_message.ensure_end_message_audio", return_value={"duration": 1.5, "narration_hash": "h1", "voice": "v1"}):
        res1 = append_end_message_to_final_video(proj)
        assert res1["applied"] is True and res1["cached"] is False
        dur_after = ff_dur(final_mp4)
        assert dur_after > 5.0
        # Custom thumbnail mtime must remain >= MP4 mtime so uploader doesn't overwrite it
        assert thumb.stat().st_mtime >= final_mp4.stat().st_mtime - 0.1

        # Second call with unchanged config is a cached no-op (never double-appends!)
        res2 = append_end_message_to_final_video(proj)
        assert res2["applied"] is True and res2["cached"] is True
        assert ff_dur(final_mp4) == pytest.approx(dur_after, abs=0.2)

    # Disabling restores exact original ~1.2s base video
    proj.data.settings["end_message"]["enabled"] = False
    res3 = append_end_message_to_final_video(proj)
    assert res3["applied"] is False and res3["restored"] is True
    assert ff_dur(final_mp4) == pytest.approx(1.2, abs=0.25)


def test_api_end_message_preview_and_backdrop_endpoints(tmp_path: Path):
    from fastapi.testclient import TestClient
    import api_server

    client = TestClient(api_server.app)

    bd_resp = client.get("/api/end_message/backdrop")
    assert bd_resp.status_code == 200
    assert bd_resp.headers["content-type"].startswith("image/")
    assert len(bd_resp.content) > 10000

    with patch("api_server.PROJECTS_DIR", tmp_path), \
         patch("core.project_manager.PROJECTS_DIR", tmp_path):
        create_resp = client.post(
            "/api/projects",
            json={
                "topic": "End Message Preview API Test",
                "duration_minutes": 0.5,
                "start_now": False,
                "end_message": {"enabled": True, "style": "template_backdrop"},
            },
        )
        assert create_resp.status_code == 200
        pid = create_resp.json()["project_id"]

        prev_resp = client.post(
            f"/api/projects/{pid}/end_message/preview",
            json={"enabled": True, "style": "template_backdrop", "phrase_index": 1},
        )
        assert prev_resp.status_code == 200
        assert prev_resp.headers["content-type"] == "image/png"
        assert prev_resp.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_resolve_end_message_assets_prefers_same_topic_non_short_over_recent_unrelated_short(tmp_path: Path):
    from core.end_message import resolve_end_message_assets

    # Newer unrelated vertical Short (mirrors bunun_dunaz_short2)
    short_dir = tmp_path / "bunun_dunaz_short2"
    (short_dir / "output").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (360, 640), (180, 50, 50)).save(short_dir / "output" / "thumbnail.png")
    (short_dir / "project.json").write_text(
        json.dumps({
            "id": "bunun_dunaz_short2",
            "title": "箭矢直接穿過骨縫！布農族傳說裡最神秘的夜戰怪物「骷髏人多納茲」 #Shorts",
            "topic": "布農族傳說骷髏人多納茲",
            "settings": {"aspect_ratio": "9:16", "project_mode": "shorts_via_antigravity"},
            "outputs": {
                "youtube_video_id": "SHORT_VID_1",
                "youtube_url": "https://www.youtube.com/watch?v=SHORT_VID_1",
                "youtube_uploaded_at": "2026-12-22T12:00:00",
            },
        }),
        encoding="utf-8",
    )

    # Older topically related landscape video (mirrors a Wi-Fi video)
    wifi_dir = tmp_path / "wifi8_ldpc"
    (wifi_dir / "output").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 360), (20, 120, 180)).save(wifi_dir / "output" / "thumbnail.png")
    (wifi_dir / "project.json").write_text(
        json.dumps({
            "id": "wifi8_ldpc",
            "title": "為何 Wi-Fi 8 不再盲目飆速？解析 2xLDPC 黑科技",
            "topic": "Wi-Fi 8 2xLDPC 穿牆穩定度解析",
            "settings": {
                "aspect_ratio": "16:9",
                "project_mode": "explainer_video",
                "youtube_seo_tags_cache": {"tags": ["Wi-Fi 8", "路由器", "無線網路"]},
            },
            "outputs": {
                "youtube_video_id": "WIFI8_VID_1",
                "youtube_url": "https://www.youtube.com/watch?v=WIFI8_VID_1",
                "youtube_uploaded_at": "2026-12-01T12:00:00",
            },
        }),
        encoding="utf-8",
    )

    cur_dir = tmp_path / "wifi7_mlo_test"
    cur_dir.mkdir(parents=True, exist_ok=True)
    cur_proj = _make_mock_project(
        cur_dir,
        settings={
            "aspect_ratio": "16:9",
            "project_mode": "explainer_video",
            "youtube_seo_tags_cache": {"tags": ["Wi-Fi 7", "MLO 多重連線", "路由器"]},
            "end_message": {"enabled": True, "style": "template_backdrop"},
        },
    )
    cur_proj.id = "wifi7_mlo_test"
    cur_proj.data.title = "別被極速規格騙了！Wi-Fi 7真正王牌是MLO，但廠商絕口不提這硬傷"
    cur_proj.data.topic = "買了 Wi-Fi 7 卻覺得沒變快？揭開「MLO 多重連線」的底層真相與工程妥協"

    with patch("core.project_manager.PROJECTS_DIR", tmp_path):
        assets = resolve_end_message_assets(cur_proj)
        assert assets["recommended_video"]["project_id"] == "wifi8_ldpc"
        assert assets["recommended_video"]["youtube_video_id"] == "WIFI8_VID_1"


def test_resolve_end_message_assets_prefers_same_cluster_history_over_newer_mascot(tmp_path: Path):
    from core.end_message import resolve_end_message_assets

    mascot_dir = tmp_path / "suica_penguin"
    (mascot_dir / "output").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 360), (120, 80, 180)).save(mascot_dir / "output" / "thumbnail.png")
    (mascot_dir / "project.json").write_text(
        json.dumps({
            "id": "suica_penguin",
            "title": "AI 晶片戰爭與輝達 B300 算力黑市",
            "topic": "輝達 B300 伺服器黑市價格飆漲",
            "settings": {"aspect_ratio": "16:9", "project_mode": "explainer_video"},
            "outputs": {
                "youtube_video_id": "TECH_VID_NEW",
                "youtube_url": "https://www.youtube.com/watch?v=TECH_VID_NEW",
                "youtube_uploaded_at": "2026-12-27T12:00:00",
            },
        }),
        encoding="utf-8",
    )

    hist_dir = tmp_path / "joseon_history"
    (hist_dir / "output").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 360), (180, 120, 40)).save(hist_dir / "output" / "thumbnail.png")
    (hist_dir / "project.json").write_text(
        json.dumps({
            "id": "joseon_history",
            "title": "《百日謊言》真實血淚：朝鮮如何用26年滅國？",
            "topic": "朝鮮 1884 至 1910 年滅國歷史",
            "settings": {"aspect_ratio": "16:9", "project_mode": "explainer_video"},
            "outputs": {
                "youtube_video_id": "HIST_VID_OLD",
                "youtube_url": "https://www.youtube.com/watch?v=HIST_VID_OLD",
                "youtube_uploaded_at": "2026-12-02T12:00:00",
            },
        }),
        encoding="utf-8",
    )

    cur_dir = tmp_path / "sengoku_battle"
    cur_dir.mkdir(parents=True, exist_ok=True)
    cur_proj = _make_mock_project(
        cur_dir,
        settings={
            "aspect_ratio": "16:9",
            "project_mode": "explainer_video",
            "end_message": {"enabled": True, "style": "template_backdrop"},
        },
    )
    cur_proj.id = "sengoku_battle"
    cur_proj.data.title = "德川家康怎麼打贏豐臣秀吉？小牧長久手之戰"
    cur_proj.data.topic = "日本戰國時代 小牧・長久手之戰"

    with patch("core.project_manager.PROJECTS_DIR", tmp_path):
        assets = resolve_end_message_assets(cur_proj)
        assert assets["recommended_video"]["project_id"] == "joseon_history"
        assert assets["recommended_video"]["youtube_video_id"] == "HIST_VID_OLD"


def test_append_end_message_cleans_temp_and_fresh_backup_on_ffmpeg_failure(tmp_path: Path):
    import os
    import time
    from core.end_message import END_MESSAGE_BASE_BACKUP_SUFFIX, append_end_message_to_final_video
    from rendering.ffmpeg_utils import run_ffmpeg

    final_mp4 = tmp_path / "final" / "test_fail_clean.mp4"
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([
        "-f", "lavfi", "-i", "color=c=0x1e293b:s=640x360:d=1.0:r=24",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", "1.0", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", str(final_mp4),
    ])
    orig_bytes = final_mp4.read_bytes()

    stale_join = final_mp4.parent / ".em_join_test_fail_clean_111.mp4"
    stale_join.write_bytes(b"STALE")
    os.utime(stale_join, (time.time() - 1200, time.time() - 1200))

    proj = _make_mock_project(
        tmp_path,
        settings={
            "project_mode": "explainer_video",
            "end_message": {"enabled": True, "style": "template_backdrop", "text": "感謝您的收看"},
        },
    )
    proj.id = "test_fail_clean"
    proj.data.outputs["final"] = "final/test_fail_clean.mp4"

    base_backup = final_mp4.parent / f"test_fail_clean{END_MESSAGE_BASE_BACKUP_SUFFIX}"

    def _fail_concat(args, *a, **kw):
        # Create the temp joined file to simulate partial output before failing
        if args and str(args[-1]).endswith(".mp4") and ".em_join_" in str(args[-1]):
            Path(args[-1]).write_bytes(b"PARTIAL_JOIN")
        raise RuntimeError("simulated ffmpeg failure")

    with patch("core.end_message.ensure_end_message_audio", return_value={"duration": 1.5, "narration_hash": "h1", "voice": "v1"}), \
         patch("rendering.ken_burns.render_end_message_card"), \
         patch("core.end_message.run_ffmpeg", side_effect=_fail_concat):
        with pytest.raises(RuntimeError, match="simulated ffmpeg failure"):
            append_end_message_to_final_video(proj)

    assert not stale_join.exists()
    assert not list(final_mp4.parent.glob(".em_join_test_fail_clean_*.mp4"))
    assert not base_backup.exists()
    assert final_mp4.read_bytes() == orig_bytes

    # If the video was already modified with an existing base_backup, keep that existing backup on failure
    base_backup.write_bytes(b"EXISTING_CLEAN_BASE")
    st = final_mp4.stat()
    proj.data.outputs["end_message_applied"] = {
        "enabled": True,
        "config_hash": "old_hash",
        "base_backup_path": str(base_backup),
        "final_size": st.st_size,
        "final_mtime": st.st_mtime,
    }
    with patch("core.end_message.ensure_end_message_audio", return_value={"duration": 1.5, "narration_hash": "h2", "voice": "v1"}), \
         patch("core.end_message._probe_video_specs", return_value={"width": 640, "height": 360, "fps": 24, "duration": 1.0, "has_audio": True}), \
         patch("rendering.ken_burns.render_end_message_card"), \
         patch("core.end_message.run_ffmpeg", side_effect=_fail_concat):
        with pytest.raises(RuntimeError, match="simulated ffmpeg failure"):
            append_end_message_to_final_video(proj, force=True)

    assert base_backup.exists()
    assert base_backup.read_bytes() == b"EXISTING_CLEAN_BASE"
    assert not list(final_mp4.parent.glob(".em_join_test_fail_clean_*.mp4"))
