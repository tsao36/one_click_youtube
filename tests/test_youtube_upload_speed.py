import time
from unittest.mock import MagicMock, patch

from core.models import Scene, Status
from core.project_manager import Project
from core import youtube_uploader as yu


def test_channel_info_is_cached_and_invalidated(monkeypatch):
    yu.invalidate_channel_info_cache()
    calls = {"count": 0}

    class _FakeExec:
        def execute(self):
            calls["count"] += 1
            return {
                "items": [{
                    "id": "UC_TEST",
                    "snippet": {
                        "title": "tsao36",
                        "customUrl": "@tsao36",
                        "description": "",
                        "thumbnails": {"default": {"url": "https://example.com/a.jpg"}},
                    },
                    "statistics": {"subscriberCount": "10", "videoCount": "5", "viewCount": "100"},
                }]
            }

    class _FakeChannels:
        def list(self, **kwargs):
            return _FakeExec()

    class _FakeService:
        def channels(self):
            return _FakeChannels()

    monkeypatch.setattr(yu, "_get_token_signature", lambda: (12345, 99))
    monkeypatch.setattr(yu, "get_youtube_service", lambda timeout=90: _FakeService())

    first = yu.get_channel_info()
    second = yu.get_channel_info()
    assert first is not None and second is not None
    assert first["handle"] == "@tsao36"
    assert calls["count"] == 1

    # force_refresh bypasses cache
    yu.get_channel_info(force_refresh=True)
    assert calls["count"] == 2

    # invalidation forces next call to refetch
    yu.invalidate_channel_info_cache()
    yu.get_channel_info()
    assert calls["count"] == 3


def test_generate_youtube_metadata_defer_slow_under_1s(monkeypatch):
    p = Project.create("test_yt_fast_mode")
    try:
        p.data.title = "測試高速上傳視窗"
        s1 = Scene(scene_id=1, section="開場", narration="第一段介紹。", audio_duration=5.0)
        s1.audio.status = Status.COMPLETED
        s2 = Scene(scene_id=2, section="核心", narration="第二段重點。", audio_duration=6.0)
        s2.audio.status = Status.COMPLETED
        s3 = Scene(scene_id=3, section="結尾", narration="第三段總結。", audio_duration=4.0)
        s3.audio.status = Status.COMPLETED
        p.set_scenes([s1, s2, s3])

        # Guard: neither slow LLM title nor slow thumbnail render should be called in defer_slow=True mode
        def _boom(*args, **kwargs):
            raise AssertionError("Slow generator should not be called in defer_slow=True mode")

        monkeypatch.setattr(yu, "generate_luring_youtube_title", _boom)

        t0 = time.perf_counter()
        meta = yu.generate_youtube_metadata(p, defer_slow=True)
        elapsed = time.perf_counter() - t0

        assert elapsed < 1.0
        assert meta["title"].startswith(yu.YOUTUBE_TITLE_PREFIX)
        assert meta["title_pending"] is True
        assert meta["thumbnail_pending"] is True
        assert meta["chapters_count"] == 3

        # Once cached title & thumbnail exist, pending flags turn False
        p.data.settings["youtube_luring_title_cache"] = {
            "source_title": "測試高速上傳視窗",
            "best_title": "驚人！1秒載入的秘密",
            "candidates": ["驚人！1秒載入的秘密"],
        }
        thumb_file = p.path("output", "thumbnail.png")
        thumb_file.parent.mkdir(parents=True, exist_ok=True)
        thumb_file.write_bytes(b"\x89PNG\r\n\x1a\nfake")

        meta2 = yu.generate_youtube_metadata(p, defer_slow=True)
        assert meta2["title_pending"] is False
        assert meta2["thumbnail_pending"] is False
        assert "驚人！1秒載入的秘密" in meta2["title"]
    finally:
        Project.delete_project(p.id)
