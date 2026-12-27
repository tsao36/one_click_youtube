"""Tests for mobile-first video summary improvements and duration label auto-sync."""
from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

from api_routes.video_summary import BULLET_MAX_CJK_CHARS, compact_bullet_text, count_cjk_units
from core import youtube_uploader as yu
from core.models import Scene, Status
from core.project_manager import Project
from generators import antigravity_bridge as bridge
from generators.subtitle_generator import STYLES


def test_cjk_bullet_cap_helpers():
    short = "密碼學底層驚現數學漏洞"
    assert count_cjk_units(short) == 11.0
    assert compact_bullet_text(short, BULLET_MAX_CJK_CHARS) == short

    long_sentence = "2026 年 9 月發現加密底層數學邏輯漏洞並立刻通報美國國安局"
    trimmed = compact_bullet_text(long_sentence, BULLET_MAX_CJK_CHARS)
    assert count_cjk_units(trimmed) <= BULLET_MAX_CJK_CHARS
    assert not trimmed.endswith(("，", "、", "。", " "))


def test_subtitle_margin_v_raised_for_mobile_safe_zone():
    for style_name in (
        "youtube_standard",
        "minimalist_cinema",
        "opaque_backdrop",
        "coordinate_zero",
        "cinematic_documentary",
        "minimal",
    ):
        margin_v = STYLES[style_name][7]
        assert margin_v == 96, f"{style_name} margin_v={margin_v}, expected 96 (~8.9% of 1080p)"


def test_antigravity_mobile_config_and_directives():
    cfg = bridge.get_mobile_readability_config()
    assert cfg["enabled"] is True
    assert cfg["min_bullet_font_px"] == 44
    assert cfg["max_bullet_chars"] == 14
    assert cfg["subtitle_bottom_margin_px"] == 96
    assert cfg["quote_frame_width_pct"] == 86

    prompt = bridge.build_antigravity_prompt(
        "video_summary_studio",
        "Anthropic 專訪摘要",
        Path("projects/specs/test.json"),
        {"source_url": "https://youtu.be/drOg1MMECHI", "framework": "editorial_split"},
    )
    assert "44px" in prompt
    assert "85%–90%" in prompt
    assert "86%" in prompt
    assert "96px" in prompt
    assert "40%" in prompt
    assert "原片子母畫面播" in prompt
    assert "X分鐘瞭解:" in prompt


def test_duration_label_auto_sync_helpers():
    # Around 5 minutes: no title prefix, not drifted
    assert yu.resolve_duration_minutes_prefix(300.0) == ("", 5, False)
    assert yu.resolve_duration_minutes_prefix(340.0) == ("", 6, False)
    # Short fixture / missing duration: backwards-compatible fallback, no title prefix
    assert yu.resolve_duration_minutes_prefix(15.0) == ("", 5, False)
    assert yu.resolve_duration_minutes_prefix(None) == ("", 5, False)

    # 8.96 min (537.62s) -> empty title prefix, description sync target 9 min
    prefix9, mins9, drifted9 = yu.resolve_duration_minutes_prefix(537.62)
    assert (prefix9, mins9, drifted9) == ("", 9, True)

    # 3.0 min (180s) -> empty title prefix, description sync target 3 min
    prefix3, mins3, drifted3 = yu.resolve_duration_minutes_prefix(180.0)
    assert (prefix3, mins3, drifted3) == ("", 3, True)

    # Description sync updates template phrases without corrupting unrelated source durations
    desc = "這支影片我用 5 分鐘幫你拆解這場長達 81 分鐘《60 Minutes》專訪的精華，濃縮成 5 分鐘重點整理。"
    synced_desc = yu.sync_duration_mentions_in_description(desc, 9)
    assert "用 9 分鐘" in synced_desc
    assert "濃縮成 9 分鐘" in synced_desc
    assert "81 分鐘《60 Minutes》" in synced_desc

    # Ensure title formatter always strips X分鐘瞭解: / X分鐘了解: prefixes to save mobile characters
    assert yu._format_youtube_title("5分鐘瞭解:測試標題", is_short=False, duration_seconds=537.62) == "測試標題"
    assert yu._format_youtube_title("9分鐘瞭解:測試標題", is_short=False, duration_seconds=537.62, preserve_explicit_minutes=True) == "測試標題"
    assert yu._format_youtube_title("7分鐘了解：測試標題", is_short=False, duration_seconds=420.0) == "測試標題"
    assert (
        yu._format_youtube_title(
            "7分鐘瞭解:藍芽耳機斷線真兇？錯怪耳機十年，問題竟在電腦跟手機！",
            is_short=False,
            duration_seconds=393.84,
        )
        == "藍芽耳機斷線真兇？錯怪耳機十年，問題竟在電腦跟手機！"
    )
    assert yu._format_youtube_title("9分鐘瞭解:測試標題", is_short=True) == "測試標題 #Shorts"

    legacy_sync_info = yu.compute_duration_label_sync(537.62, title="5分鐘瞭解:舊標題", description=desc)
    assert legacy_sync_info["auto_synced"] is True
    assert legacy_sync_info["title_has_legacy_prefix"] is True
    assert legacy_sync_info["title_drifted"] is True
    assert legacy_sync_info["description_drifted"] is True
    assert legacy_sync_info["prefix"] == ""
    assert legacy_sync_info["actual_minutes"] == 9
    assert legacy_sync_info["duration_formatted"] == "8:58"

    clean_sync_info = yu.compute_duration_label_sync(537.62, title="乾淨標題", description=synced_desc)
    assert clean_sync_info["title_has_legacy_prefix"] is False
    assert clean_sync_info["title_drifted"] is False
    assert clean_sync_info["description_drifted"] is False
    assert clean_sync_info["prefix"] == ""


def test_upload_worker_strips_minutes_prefix_for_mobile(monkeypatch):
    p = Project.create("test_yt_preserve_9min")
    try:
        final_file = p.path("final", f"{p.id}.mp4")
        final_file.parent.mkdir(parents=True, exist_ok=True)
        final_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        p.data.outputs["final"] = f"final/{p.id}.mp4"
        p.data.total_duration_seconds = 537.62
        p.save()

        captured = []

        class _FakeInsert:
            def next_chunk(self, num_retries=4):
                return None, {"id": "VID_9MIN_OK"}

        class _FakeVideos:
            def insert(self, part, body, media_body):
                captured.append(body)
                return _FakeInsert()

        class _FakeService:
            def videos(self):
                return _FakeVideos()

        monkeypatch.setattr(yu, "get_youtube_service", lambda timeout=90: _FakeService())
        monkeypatch.setattr(yu, "get_channel_info", lambda force_refresh=False: {"title": "tsao36", "handle": "@tsao36"})
        monkeypatch.setattr(yu.shutil, "copy2", lambda src, dst: (_ for _ in ()).throw(OSError("skip")))
        monkeypatch.setattr(yu.os, "unlink", lambda path: None)

        yu._upload_video_worker(
            project_id=p.id,
            title="9分鐘瞭解:AI挖出全球加密漏洞",
            description="測試說明",
            tags=["AI安全"],
            privacy_status="unlisted",
            category_id="28",
            upload_thumbnail=False,
            thumbnail_path=None,
            allow_comments=True,
            cancel_event=threading.Event(),
            apply_end_message=False,
        )
        assert len(captured) == 1
        assert captured[0]["snippet"]["title"] == "AI挖出全球加密漏洞"
    finally:
        yu.active_uploads.pop(p.id, None)
        Project.delete_project(p.id)


def test_generate_youtube_metadata_returns_duration_sync():
    p = Project.create("test_yt_duration_sync_meta")
    try:
        p.data.title = "AI挖出全球加密漏洞"
        p.data.total_duration_seconds = 537.62
        s1 = Scene(scene_id=1, section="Hook", narration="開場測試。", audio_duration=180.0)
        s1.audio.status = Status.COMPLETED
        s2 = Scene(scene_id=2, section="Act 1", narration="中段測試。", audio_duration=180.0)
        s2.audio.status = Status.COMPLETED
        s3 = Scene(scene_id=3, section="Outro", narration="結尾測試。", audio_duration=177.62)
        s3.audio.status = Status.COMPLETED
        p.set_scenes([s1, s2, s3])

        meta = yu.generate_youtube_metadata(p, defer_slow=True)
        assert meta["title"] == "AI挖出全球加密漏洞"
        assert meta["duration_label_sync"]["auto_synced"] is True
        assert meta["duration_label_sync"]["title_drifted"] is False
        assert meta["duration_label_sync"]["actual_minutes"] == 9
        assert "9 分鐘" in meta["description"]
    finally:
        Project.delete_project(p.id)


def test_webapp_mobile_preview_and_duration_banner_elements():
    vs_html = Path("ui/video-summary.html").read_text(encoding="utf-8")
    assert 'id="pv-mobile-toggle"' in vs_html
    assert 'id="pv-tab-quote"' in vs_html
    assert 'id="pv-step-controls"' in vs_html
    assert 'id="script-duration-sync"' in vs_html
    assert 'id="output-duration-sync"' in vs_html

    idx_html = Path("ui/index.html").read_text(encoding="utf-8")
    assert 'id="yt-duration-sync-banner"' in idx_html


def test_voice_speed_preview_controls_present():
    vs_html = Path("ui/video-summary.html").read_text(encoding="utf-8")
    assert 'id="preview-voice"' in vs_html
    assert 'id="voice-preview-audio"' in vs_html
    assert 'id="voice-preview-status"' in vs_html

    vs_js = Path("ui/video-summary.js").read_text(encoding="utf-8")
    assert "/api/voices/" in vs_js
    assert "test_sample" in vs_js
    assert "playbackRate" in vs_js
    assert "defaultPlaybackRate" in vs_js
    assert "preservesPitch" in vs_js


def test_video_summary_frameworks_registered_across_stack():
    from api_routes.video_summary import Draft

    all_frameworks = (
        "editorial_split",
        "broadcast_studio",
        "cinema_lower_deck",
        "paper_editorial",
        "mint_pop",
        "sky_social",
        "gallery_red",
        "poster_yellow",
    )
    new_frameworks = ("mint_pop", "sky_social", "gallery_red", "poster_yellow")

    for fw_id in all_frameworks:
        draft = Draft(scenes=[{"title": "測試", "start": 0, "end": 5}], framework=fw_id)
        assert draft.framework == fw_id

    vs_html = Path("ui/video-summary.html").read_text(encoding="utf-8")
    vs_js = Path("ui/video-summary.js").read_text(encoding="utf-8")
    remotion_tsx = Path("remotion-video/src/summary-entry.tsx").read_text(encoding="utf-8")

    for fw_id in new_frameworks:
        assert fw_id in vs_html, f"{fw_id} missing from ui/video-summary.html"
        assert fw_id in vs_js, f"{fw_id} missing from ui/video-summary.js"
        assert fw_id in remotion_tsx, f"{fw_id} missing from remotion-video/src/summary-entry.tsx"

        label = f"{fw_id} custom label"
        prompt = bridge.build_antigravity_prompt(
            "video_summary_studio",
            "新框架測試",
            Path("projects/specs/test_fw.json"),
            {
                "source_url": "https://youtu.be/drOg1MMECHI",
                "framework": fw_id,
                "framework_label": label,
            },
        )
        assert fw_id in prompt
        assert label in prompt


def test_video_summary_prerender_caption_gate_and_prompt_rule():
    vs_py = Path("api_routes/video_summary.py").read_text(encoding="utf-8")
    assert "validate_subtitle_captions" in vs_py
    assert "_split_long_cjk_clause" in vs_py

    remotion_tsx = Path("remotion-video/src/summary-entry.tsx").read_text(encoding="utf-8")
    for fn_name in ("sanitizeChapterPill", "sanitizeViewerBadge", "sanitizeViewerTitle"):
        assert fn_name in remotion_tsx, f"Missing {fn_name} in summary-entry.tsx"

    prompt = bridge.build_antigravity_prompt(
        "video_summary_studio",
        "字幕長度規範測試",
        Path("projects/specs/test_sub.json"),
        {"source_url": "https://youtu.be/L8HdlknRkA4", "framework": "poster_yellow"},
    )
    assert "<= 24–26" in prompt
    assert "HOOK" in prompt
    assert "INTRO" in prompt


def test_ambient_music_narrator_only_and_voice_clarity_guard():
    remotion_tsx = Path("remotion-video/src/summary-entry.tsx").read_text(encoding="utf-8")
    assert "narratorMusicVolume" in remotion_tsx
    assert "!isInterview && Boolean(scene.audio)" in remotion_tsx
    assert "scene.audio || isInterview ? 0.55" not in remotion_tsx

    vs_py = Path("api_routes/video_summary.py").read_text(encoding="utf-8")
    assert "default=-21" in vs_py
    assert "equalizer=f=1600:t=q:w=1.2:g=-4" in vs_py
    assert "-18.0 / 20" in vs_py

    prompt = bridge.build_antigravity_prompt(
        "video_summary_studio",
        "背景配樂僅限旁白測試",
        Path("projects/specs/test_music.json"),
        {"source_url": "https://youtu.be/L8HdlknRkA4", "framework": "poster_yellow"},
    )
    assert "僅於旁白段落播放" in prompt
    assert ">= 20 dB" in prompt
    assert "-21 dB" in prompt
