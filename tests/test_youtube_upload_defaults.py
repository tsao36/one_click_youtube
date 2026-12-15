import threading
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

import api_server
from core import youtube_uploader as yu
from core.config import load_settings
from core.models import Scene, Status
from core.project_manager import Project


def test_settings_yaml_youtube_comment_defaults():
    yt = load_settings().get("youtube", {})
    assert yt.get("allow_comments") is True
    assert yt.get("include_comment_cta") is True
    assert isinstance(yt.get("comment_cta_text"), str) and "留言" in yt["comment_cta_text"]


def test_get_youtube_status_exposes_default_allow_comments(monkeypatch):
    monkeypatch.setattr(yu, "get_client_secrets_path", lambda: None)
    monkeypatch.setattr(yu, "get_credentials", lambda: None)

    monkeypatch.setattr(
        yu,
        "load_settings",
        lambda: {"youtube": {"channel_handle": "@tsao36", "allow_comments": True}},
    )
    status_on = yu.get_youtube_status()
    assert status_on["default_allow_comments"] is True
    assert status_on["studio_upload_defaults_url"] == "https://studio.youtube.com/"

    monkeypatch.setattr(
        yu,
        "load_settings",
        lambda: {"youtube": {"channel_handle": "@tsao36", "allow_comments": False}},
    )
    status_off = yu.get_youtube_status()
    assert status_off["default_allow_comments"] is False


def test_generate_youtube_metadata_comment_defaults_and_cta(monkeypatch):
    p = Project.create("test_yt_comment_defaults")
    try:
        p.data.title = "測試留言預設值"
        s1 = Scene(scene_id=1, section="開場", narration="第一段介紹。", audio_duration=5.0)
        s1.audio.status = Status.COMPLETED
        s2 = Scene(scene_id=2, section="核心", narration="第二段重點。", audio_duration=6.0)
        s2.audio.status = Status.COMPLETED
        s3 = Scene(scene_id=3, section="結尾", narration="第三段總結。", audio_duration=4.0)
        s3.audio.status = Status.COMPLETED
        p.set_scenes([s1, s2, s3])

        monkeypatch.setattr(
            yu,
            "load_settings",
            lambda: {
                "youtube": {
                    "channel_handle": "@tsao36",
                    "channel_url": "https://www.youtube.com/@tsao36",
                    "allow_comments": True,
                    "include_comment_cta": True,
                    "comment_cta_text": "💬 你對這支影片有什麼想法？歡迎在下方留言區分享你的看法！",
                }
            },
        )
        meta_on = yu.generate_youtube_metadata(p, defer_slow=True)
        assert meta_on["allow_comments"] is True
        assert meta_on["self_declared_made_for_kids"] is False
        assert "留言" in meta_on["description"]

        monkeypatch.setattr(
            yu,
            "load_settings",
            lambda: {
                "youtube": {
                    "channel_handle": "@tsao36",
                    "channel_url": "https://www.youtube.com/@tsao36",
                    "allow_comments": False,
                    "include_comment_cta": True,
                    "comment_cta_text": "💬 你對這支影片有什麼想法？歡迎在下方留言區分享你的看法！",
                }
            },
        )
        meta_off = yu.generate_youtube_metadata(p, defer_slow=True)
        assert meta_off["allow_comments"] is False
        assert meta_off["self_declared_made_for_kids"] is True
        assert "歡迎在下方留言區分享你的看法" not in meta_off["description"]
    finally:
        Project.delete_project(p.id)


def test_upload_video_worker_sets_self_declared_made_for_kids(tmp_path, monkeypatch):
    p = Project.create("test_yt_worker_comments")
    try:
        final_file = p.path("final", f"{p.id}.mp4")
        final_file.parent.mkdir(parents=True, exist_ok=True)
        final_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        p.data.outputs["final"] = f"final/{p.id}.mp4"
        p.save()

        captured_bodies: list[dict] = []

        class _FakeInsert:
            def next_chunk(self, num_retries=4):
                return None, {"id": "FAKE_VID_123"}

        class _FakeVideos:
            def insert(self, part, body, media_body):
                captured_bodies.append(body)
                return _FakeInsert()

        class _FakeService:
            def videos(self):
                return _FakeVideos()

        def _skip_archive(src, dst):
            raise OSError("skip external archive in test")

        monkeypatch.setattr(yu, "get_youtube_service", lambda timeout=90: _FakeService())
        monkeypatch.setattr(yu, "get_channel_info", lambda force_refresh=False: {"title": "tsao36", "handle": "@tsao36"})
        monkeypatch.setattr(yu.shutil, "copy2", _skip_archive)
        monkeypatch.setattr(yu.os, "unlink", lambda path: None)

        yu._upload_video_worker(
            project_id=p.id,
            title="測試留言開啟",
            description="測試說明",
            tags=["測試"],
            privacy_status="public",
            category_id="28",
            upload_thumbnail=False,
            thumbnail_path=None,
            allow_comments=True,
            cancel_event=threading.Event(),
        )

        assert len(captured_bodies) == 1
        assert captured_bodies[0]["status"]["selfDeclaredMadeForKids"] is False
        reloaded = Project(p.id)
        assert reloaded.data.outputs["youtube_allow_comments"] is True

        yu._upload_video_worker(
            project_id=p.id,
            title="測試留言關閉",
            description="測試說明",
            tags=["測試"],
            privacy_status="public",
            category_id="28",
            upload_thumbnail=False,
            thumbnail_path=None,
            allow_comments=False,
            cancel_event=threading.Event(),
        )

        assert len(captured_bodies) == 2
        assert captured_bodies[1]["status"]["selfDeclaredMadeForKids"] is True
        reloaded2 = Project(p.id)
        assert reloaded2.data.outputs["youtube_allow_comments"] is False
    finally:
        yu.active_uploads.pop(p.id, None)
        Project.delete_project(p.id)


def test_api_youtube_upload_forwards_allow_comments(monkeypatch):
    req_default = api_server.YouTubeUploadRequest(title="標題", description="說明")
    assert req_default.allow_comments is True

    fake_project = MagicMock()
    fake_project.id = "proj_mock_yt"
    captured_calls: list[dict] = []

    monkeypatch.setattr(api_server, "get_project", lambda pid: fake_project)
    monkeypatch.setattr(
        api_server,
        "start_video_upload",
        lambda **kwargs: (captured_calls.append(kwargs) or {"status": "started", "project_id": kwargs["project_id"]}),
    )

    client = TestClient(api_server.app)
    resp_default = client.post(
        "/api/projects/proj_mock_yt/youtube_upload",
        json={"title": "標題", "description": "說明", "tags": ["a"]},
    )
    assert resp_default.status_code == 200
    assert captured_calls[-1]["allow_comments"] is True

    resp_false = client.post(
        "/api/projects/proj_mock_yt/youtube_upload",
        json={"title": "標題", "description": "說明", "tags": ["a"], "allow_comments": False},
    )
    assert resp_false.status_code == 200
    assert captured_calls[-1]["allow_comments"] is False
