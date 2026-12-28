"""Tests for Standalone Short vs. Lure-for-5-Min-Video funnel automation."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.project_manager import Project
from core.youtube_uploader import (
    _format_youtube_title,
    _is_short_project,
    generate_youtube_metadata,
    get_short_funnel_info,
    parse_youtube_video_id,
)
from generators.antigravity_bridge import build_antigravity_prompt


def _fake_project(settings: dict, outputs: dict | None = None, title: str = "測試標題", pid: str = "fake_short"):
    data = SimpleNamespace(
        id=pid,
        title=title,
        topic=title,
        settings=dict(settings),
        outputs=dict(outputs or {}),
    )
    proj = SimpleNamespace(
        id=pid,
        data=data,
        settings=data.settings,
        active_scenes=lambda: [],
        path=lambda *parts: ROOT / "temp" / "_nonexistent_test_proj" / Path(*parts),
        abs=lambda rel: None,
        rel=lambda p: str(p),
    )
    return proj


def test_is_short_project_detection():
    assert _is_short_project(_fake_project({"project_mode": "shorts_via_antigravity"})) is True
    assert _is_short_project(_fake_project({"aspect_ratio": "9:16"})) is True
    assert _is_short_project(_fake_project({"video": {"width": 1080, "height": 1920}})) is True
    assert _is_short_project(_fake_project({"project_mode": "documentary_via_antigravity", "aspect_ratio": "16:9", "video": {"width": 1920, "height": 1080}})) is False


def test_format_youtube_title_for_short_vs_long():
    short_title = _format_youtube_title("5分鐘瞭解:台灣地底伊庫倫人傳說", is_short=True)
    assert not short_title.startswith("5分鐘瞭解:")
    assert "#Shorts" in short_title
    assert len(short_title) <= 100

    # Don't duplicate #Shorts
    already_tagged = _format_youtube_title("布農族傳說 #Shorts", is_short=True)
    assert already_tagged.lower().count("#shorts") == 1

    # Long videos do not prepend X分鐘瞭解: prefix to save mobile characters
    long_title = _format_youtube_title("中國AI算力黑市", is_short=False)
    assert long_title == "中國AI算力黑市"
    long_stripped = _format_youtube_title("7分鐘瞭解:中國AI算力黑市", is_short=False)
    assert long_stripped == "中國AI算力黑市"


def test_parse_youtube_video_id_variants():
    vid = "wSaDHgOXE7s"
    assert parse_youtube_video_id(vid) == vid
    assert parse_youtube_video_id(f"https://www.youtube.com/watch?v={vid}") == vid
    assert parse_youtube_video_id(f"https://www.youtube.com/watch?feature=share&v={vid}&t=12") == vid
    assert parse_youtube_video_id(f"https://youtu.be/{vid}?si=abc") == vid
    assert parse_youtube_video_id(f"https://www.youtube.com/shorts/{vid}") == vid
    assert parse_youtube_video_id(f"https://studio.youtube.com/video/{vid}/edit") == vid
    assert parse_youtube_video_id("not-a-valid-id") == ""


def test_generate_youtube_metadata_privacy_defaults(monkeypatch):
    from core.config import load_settings

    configured_default = load_settings().get("youtube", {}).get("default_privacy", "unlisted")

    lure_proj = _fake_project(
        {
            "project_mode": "shorts_via_antigravity",
            "aspect_ratio": "9:16",
            "short_purpose": "lure_for_long",
            "linked_long_video_id": "wSaDHgOXE7s",
            "linked_long_video_title": "布農族完整解析",
        },
        title="伊庫倫人傳說",
    )
    meta_lure = generate_youtube_metadata(lure_proj, defer_slow=True)
    assert meta_lure["is_short"] is True
    assert meta_lure["short_purpose"] == "lure_for_long"
    assert meta_lure["privacy_status"] == "unlisted"
    assert "#Shorts" in meta_lure["title"]
    assert "https://www.youtube.com/watch?v=wSaDHgOXE7s" in meta_lure["description"]
    assert "#Shorts" in meta_lure["hashtags"]

    standalone_proj = _fake_project(
        {
            "project_mode": "shorts_via_antigravity",
            "aspect_ratio": "9:16",
            "short_purpose": "standalone",
        },
        title="獨立冷知識短片",
    )
    meta_std = generate_youtube_metadata(standalone_proj, defer_slow=True)
    assert meta_std["is_short"] is True
    assert meta_std["short_purpose"] == "standalone"
    assert meta_std["privacy_status"] == configured_default
    assert "#Shorts" in meta_std["title"]

    # When global default_privacy is public, lure_for_long must still force unlisted while standalone follows public
    monkeypatch.setattr("core.youtube_uploader.load_settings", lambda: {"youtube": {"default_privacy": "public"}})
    assert generate_youtube_metadata(lure_proj, defer_slow=True)["privacy_status"] == "unlisted"
    assert generate_youtube_metadata(standalone_proj, defer_slow=True)["privacy_status"] == "public"


def test_build_antigravity_prompt_purpose_blocks():
    spec_path = Path(r"C:\AI Project\Youtube_video\projects\specs\dummy.json")
    lure_prompt = build_antigravity_prompt(
        mode="shorts_studio_antigravity",
        title="短片標題",
        spec_path=spec_path,
        spec={
            "voice_profile": "voai_明達",
            "short_purpose": "lure_for_long",
            "linked_long_video_title": "布農族完整解析",
            "linked_long_video_url": "https://www.youtube.com/watch?v=wSaDHgOXE7s",
        },
    )
    assert "lure_for_long" in lure_prompt
    assert "unlisted" in lure_prompt
    assert "布農族完整解析" in lure_prompt
    assert "相關影片" in lure_prompt

    standalone_prompt = build_antigravity_prompt(
        mode="shorts_studio_antigravity",
        title="短片標題",
        spec_path=spec_path,
        spec={
            "voice_profile": "voai_明達",
            "short_purpose": "standalone",
        },
    )
    assert "standalone" in standalone_prompt
    assert "public" in standalone_prompt
    assert "按讚追蹤看更多" in standalone_prompt


def test_bunun_ikulun_short1_registered_with_lure_for_long():
    items = Project.list_all()
    item = next((x for x in items if x.get("id") == "bunun_ikulun_short1"), None)
    assert item is not None, "bunun_ikulun_short1 missing from Project.list_all()"
    assert item["aspect_ratio"] == "9:16"
    assert item["short_purpose"] == "lure_for_long"
    proj = Project("bunun_ikulun_short1")
    info = get_short_funnel_info(proj)
    assert info["short_purpose"] == "lure_for_long"


def test_is_short_project_purpose_and_probe_fallback(tmp_path, monkeypatch):
    # short_purpose alone signals a Short
    assert _is_short_project(_fake_project({"short_purpose": "standalone"})) is True
    assert _is_short_project(_fake_project({"short_purpose": "lure_for_long"})) is True

    # Probe fallback detects vertical <=185s MP4 when settings omit aspect_ratio
    fake_mp4 = tmp_path / "vertical.mp4"
    fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    proj = _fake_project({}, outputs={"final": "final/vertical.mp4"})
    proj.abs = lambda rel: fake_mp4
    monkeypatch.setattr(
        "core.ffmpeg.probe",
        lambda path: {
            "format": {"duration": "57.2"},
            "streams": [{"codec_type": "video", "width": 1080, "height": 1920}],
        },
    )
    assert _is_short_project(proj) is True

    # Vertical video >185s is NOT auto-detected as a Short
    monkeypatch.setattr(
        "core.ffmpeg.probe",
        lambda path: {
            "format": {"duration": "240.0"},
            "streams": [{"codec_type": "video", "width": 1080, "height": 1920}],
        },
    )
    assert _is_short_project(proj) is False

    # Explicit 16:9 landscape never triggers probe fallback
    landscape_proj = _fake_project({"aspect_ratio": "16:9", "video": {"width": 1920, "height": 1080}})
    assert _is_short_project(landscape_proj) is False


def test_generate_youtube_metadata_skips_long_options_for_shorts(monkeypatch):
    from core import youtube_uploader as yu

    short_proj = _fake_project(
        {
            "project_mode": "shorts_via_antigravity",
            "aspect_ratio": "9:16",
            "short_purpose": "lure_for_long",
            "end_message": {"enabled": True},
        },
        title="測試自動隱藏長片選項",
    )
    monkeypatch.setattr(yu, "_thumbnail_needs_render", lambda project, final_abs=None: True)
    meta = generate_youtube_metadata(short_proj, defer_slow=True)
    assert meta["is_short"] is True
    assert meta["upload_thumbnail_default"] is False
    assert meta["thumbnail_pending"] is False
    assert meta["end_message_enabled"] is False
    assert meta["chapters_count"] == 0

    long_proj = _fake_project(
        {
            "project_mode": "documentary_via_antigravity",
            "aspect_ratio": "16:9",
            "video": {"width": 1920, "height": 1080},
            "end_message": {"enabled": True},
        },
        title="測試長片保留選項",
    )
    meta_long = generate_youtube_metadata(long_proj, defer_slow=True)
    assert meta_long["is_short"] is False
    assert meta_long["upload_thumbnail_default"] is True
    assert meta_long["thumbnail_pending"] is True
    assert meta_long["end_message_enabled"] is True


def test_upload_video_worker_skips_thumbnail_and_end_message_for_shorts(tmp_path, monkeypatch):
    import threading
    from core import youtube_uploader as yu
    import core.end_message as em_mod

    p = Project.create("test_short_worker_skip")
    try:
        p.data.settings["project_mode"] = "shorts_via_antigravity"
        p.data.settings["aspect_ratio"] = "9:16"
        p.data.settings["end_message"] = {"enabled": True}
        final_file = p.path("final", f"{p.id}.mp4")
        final_file.parent.mkdir(parents=True, exist_ok=True)
        final_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        thumb_file = p.path("output", "thumbnail.png")
        thumb_file.parent.mkdir(parents=True, exist_ok=True)
        thumb_file.write_bytes(b"\x89PNG\r\n\x1a\n")
        p.data.outputs["final"] = f"final/{p.id}.mp4"
        p.save()

        thumb_calls: list[str] = []
        em_calls: list[str] = []

        class _FakeInsert:
            def next_chunk(self, num_retries=4):
                return None, {"id": "SHORT_VID_999"}

        class _FakeVideos:
            def insert(self, part, body, media_body):
                return _FakeInsert()

        class _FakeThumbnails:
            def set(self, videoId, media_body):
                thumb_calls.append(videoId)
                raise AssertionError("Should never upload custom thumbnail for Shorts!")

        class _FakeService:
            def videos(self):
                return _FakeVideos()

            def thumbnails(self):
                return _FakeThumbnails()

        monkeypatch.setattr(yu, "get_youtube_service", lambda timeout=90: _FakeService())
        monkeypatch.setattr(yu, "get_channel_info", lambda force_refresh=False: {"title": "tsao36", "handle": "@tsao36"})
        monkeypatch.setattr(em_mod, "append_end_message_to_final_video", lambda project: em_calls.append(project.id))
        monkeypatch.setattr(yu.shutil, "copy2", lambda src, dst: (_ for _ in ()).throw(OSError("skip archive")))
        monkeypatch.setattr(yu.os, "unlink", lambda path: None)

        yu._upload_video_worker(
            project_id=p.id,
            title="測試 Short 上傳略過縮圖與片尾",
            description="測試說明",
            tags=["Shorts"],
            privacy_status="unlisted",
            category_id="28",
            upload_thumbnail=True,
            thumbnail_path=str(thumb_file),
            allow_comments=True,
            cancel_event=threading.Event(),
            apply_end_message=True,
        )

        assert em_calls == []
        assert thumb_calls == []
        assert yu.active_uploads[p.id]["status"] == "completed"
        assert yu.active_uploads[p.id]["is_short"] is True
    finally:
        yu.active_uploads.pop(p.id, None)
        Project.delete_project(p.id)


def test_youtube_modal_ui_has_short_auto_mode_elements():
    html = Path("ui/index.html").read_text(encoding="utf-8")
    js = Path("ui/app.js").read_text(encoding="utf-8")
    for dom_id in (
        'id="yt-modal-short-badge"',
        'id="yt-modal-short-auto-note"',
        'id="yt-modal-description-label"',
        'id="yt-modal-chapters-hint"',
        'id="yt-modal-thumb-box"',
        'id="yt-modal-end-message-box"',
        'id="yt-modal-endscreen-btn"',
    ):
        assert dom_id in html, f"Missing {dom_id} in ui/index.html"
    assert "function applyYouTubeModalShortMode(" in js
    assert "endScreenBtn.style.display = doneIsShort ? 'none' : 'flex';" in js
    assert "upload_thumbnail_default" in js


def test_lure_for_long_prompts_enforce_funnel_and_9x16_safe_zone():
    spec_path = Path(r"C:\AI Project\Youtube_video\projects\specs\dummy_lure.json")
    for mode, extra in (
        ("short_from_project_antigravity", {"source_project_id": "src_long_01"}),
        ("shorts_studio_antigravity", {"script": "測試腳本"}),
    ):
        prompt = build_antigravity_prompt(
            mode=mode,
            title="導流短片測試",
            spec_path=spec_path,
            spec={
                **extra,
                "aspect_ratio": "9:16",
                "short_purpose": "lure_for_long",
                "linked_long_video_title": "完整版長片標題",
                "max_duration_seconds": 58,
            },
        )
        assert "嚴禁爆雷與自解鉤子" in prompt, f"Missing no-spoiler rule in {mode}"
        assert "頭尾同一個懸念" in prompt, f"Missing same-question open loop rule in {mode}"
        assert "30–40" in prompt, f"Missing 30-40s target in {mode}"
        assert "左下角" in prompt, f"Missing bottom-left CTA direction in {mode}"
        assert "1080×1920" in prompt, f"Missing 9:16 canvas baseline in {mode}"
        assert "420–480px" in prompt, f"Missing Shorts bottom safe zone in {mode}"
        assert "橫式 1920×1080" not in prompt, f"16:9 rule leaked into {mode}"
        assert "X分鐘瞭解:" not in prompt, f"Long-form duration prefix rule leaked into {mode}"

