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
            apply_end_message=False,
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
            apply_end_message=False,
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


def test_youtube_upload_modal_has_short_linked_long_dropdown():
    html = Path("ui/index.html").read_text(encoding="utf-8")
    js = Path("ui/app.js").read_text(encoding="utf-8")
    assert 'id="yt-modal-short-link-box"' in html
    assert 'id="yt-modal-linked-long-project"' in html
    assert 'id="btn-yt-modal-auto-match-long"' in html
    assert 'onchange="onYouTubeModalLinkedLongChange()"' in html
    assert "async function onYouTubeModalLinkedLongChange(opts = {})" in js
    assert "async function autoSelectYouTubeModalLinkedLong(" in js
    assert "async function ensureYouTubeModalLongProjectsLoaded(" in js
    assert "/short_funnel" in js


def test_short_funnel_persists_and_updates_youtube_metadata():
    long_p = Project.create("test_long_target_for_short")
    short_p = Project.create("test_short_for_modal_link")
    try:
        long_p.data.title = "測試目標五分鐘長片"
        long_p.data.outputs["youtube_video_id"] = "LONGVID0999"
        long_p.data.outputs["youtube_url"] = "https://www.youtube.com/watch?v=LONGVID0999"
        long_p.save()

        short_p.data.title = "測試短影音標題"
        short_p.data.settings["project_mode"] = "shorts_via_antigravity"
        short_p.data.settings["aspect_ratio"] = "9:16"
        short_p.save()

        client = TestClient(api_server.app)
        resp = client.post(
            f"/api/projects/{short_p.id}/short_funnel",
            json={
                "short_purpose": "lure_for_long",
                "linked_long_project_id": long_p.id,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["short_purpose"] == "lure_for_long"
        assert body["linked_long_project_id"] == long_p.id
        assert body["linked_long_video_id"] == "LONGVID0999"
        assert body["linked_long_video_title"] == "測試目標五分鐘長片"

        reloaded = Project(short_p.id)
        meta = yu.generate_youtube_metadata(reloaded, defer_slow=True)
        assert meta["is_short"] is True
        assert meta["short_purpose"] == "lure_for_long"
        assert meta["linked_long_project_id"] == long_p.id
        assert meta["linked_long_video_title"] == "測試目標五分鐘長片"
        assert meta["privacy_status"] == "unlisted"
    finally:
        Project.delete_project(short_p.id)
        Project.delete_project(long_p.id)


def test_suggest_linked_long_video_for_short_by_title(tmp_path, monkeypatch):
    import json
    from unittest.mock import patch

    long_dir = tmp_path / "bunun_long_demo"
    long_dir.mkdir(parents=True, exist_ok=True)
    (long_dir / "project.json").write_text(
        json.dumps({
            "id": "bunun_long_demo",
            "title": "【上集】失落的黃金時代：布農族大洪水、火種契約與台灣地底文明「伊庫倫人」",
            "settings": {"project_mode": "explainer_video", "aspect_ratio": "16:9"},
            "outputs": {"final": "final/bunun_long_demo.mp4", "youtube_video_id": "ABCD1234567"},
        }, ensure_ascii=False),
        encoding="utf-8",
    )

    unrelated_dir = tmp_path / "unrelated_demo"
    unrelated_dir.mkdir(parents=True, exist_ok=True)
    (unrelated_dir / "project.json").write_text(
        json.dumps({
            "id": "unrelated_demo",
            "title": "為什麼機場 Wi-Fi 明明滿格卻這麼慢？",
            "settings": {"project_mode": "documentary", "aspect_ratio": "16:9"},
            "outputs": {"final": "final/unrelated_demo.mp4"},
        }, ensure_ascii=False),
        encoding="utf-8",
    )

    short_p = Project.create("test_bunun_short_match")
    unrelated_short = Project.create("test_pizza_short_nomatch")
    try:
        short_p.data.title = "台灣地底曾住著「只聞香氣果腹」的長尾神秘種族？布農族與邵族共有的地底人傳說 #Shorts"
        short_p.data.settings["project_mode"] = "shorts_via_antigravity"
        short_p.data.settings["aspect_ratio"] = "9:16"
        short_p.save()

        unrelated_short.data.title = "義大利拿坡里披薩到底為什麼要窯烤90秒？ #Shorts"
        unrelated_short.data.settings["project_mode"] = "shorts_via_antigravity"
        unrelated_short.data.settings["aspect_ratio"] = "9:16"
        unrelated_short.save()

        with patch("core.project_manager.PROJECTS_DIR", tmp_path):
            hit = yu.suggest_linked_long_video_for_short(short_p)
            assert hit is not None
            assert hit["project_id"] == "bunun_long_demo"
            assert hit["score"] >= 6.0
            assert hit["matched_terms"]

            meta = yu.generate_youtube_metadata(short_p, defer_slow=True)
            assert meta["suggested_long_project_id"] == "bunun_long_demo"
            assert "伊庫倫人" in meta["suggested_long_video_title"]

            miss = yu.suggest_linked_long_video_for_short(unrelated_short)
            assert miss is None
    finally:
        Project.delete_project(short_p.id)
        Project.delete_project(unrelated_short.id)


def test_settings_yaml_uses_tsaotsao64_handle():
    yt = load_settings().get("youtube", {})
    assert yt.get("channel_handle") == "@tsaotsao64"
    assert yt.get("channel_url") == "https://www.youtube.com/@tsaotsao64"


def test_sanitize_youtube_description_and_metadata_fallback_opening(monkeypatch):
    dirty = (
        "# 標題不該有井字號\n"
        "*Topic:* 叛國者都在想什麼？\n"
        "*Words:* 937 (target 937)\n"
        "## 開場：標籤的重量\n\n\n\n"
        "訂閱頻道：https://www.youtube.com/@tsao36 (@tsao36)\n"
        "#歷史冷知識 #叛國者"
    )
    cleaned = yu.sanitize_youtube_description(dirty)
    assert "*Topic:*" not in cleaned
    assert "*Words:*" not in cleaned
    assert not any(ln.startswith("# ") or ln.startswith("## ") for ln in cleaned.splitlines())
    assert "標題不該有井字號" in cleaned
    assert "開場：標籤的重量" in cleaned
    assert "@tsao36" not in cleaned
    assert "https://www.youtube.com/@tsaotsao64" in cleaned
    assert "@tsaotsao64" in cleaned
    assert "#歷史冷知識 #叛國者" in cleaned

    p = Project.create("test_yt_fallback_cjk_title")
    try:
        p.data.topic = "The Godfather of AI Geoffrey Hinton on AI Risks | TEDAI Vienna 2026 (Summary)"
        p.data.title = "諾貝爾AI教父回擊黃仁勳！還曝超智慧只須一句鐵律"
        s1 = Scene(scene_id=1, section="開場", narration="辛頓在 TED 演講。", audio_duration=5.0)
        s2 = Scene(scene_id=2, section="核心", narration="超智慧風險警告。", audio_duration=5.0)
        s3 = Scene(scene_id=3, section="結尾", narration="唯一鐵律是什麼。", audio_duration=5.0)
        p.set_scenes([s1, s2, s3])

        meta = yu.generate_youtube_metadata(p, defer_slow=True)
        assert "如果你正在找" not in meta["description"]
        assert "The Godfather" not in meta["description"].splitlines()[0]
        assert "諾貝爾AI教父回擊黃仁勳" in meta["description"].splitlines()[0]
        assert meta["suggested_playlist"] == "科技與 AI 深度解析"
    finally:
        Project.delete_project(p.id)


def test_upload_video_worker_syncs_duration_and_sanitizes_description(monkeypatch):
    p = Project.create("test_yt_worker_sanitize_dur")
    try:
        final_file = p.path("final", f"{p.id}.mp4")
        final_file.parent.mkdir(parents=True, exist_ok=True)
        final_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        p.data.outputs["final"] = f"final/{p.id}.mp4"
        p.data.total_duration_seconds = 538.0  # ~9 minutes
        p.save()

        captured_bodies: list[dict] = []

        class _FakeInsert:
            def next_chunk(self, num_retries=4):
                return None, {"id": "FAKE_VID_999"}

        class _FakeVideos:
            def insert(self, part, body, media_body):
                captured_bodies.append(body)
                return _FakeInsert()

        class _FakeService:
            def videos(self):
                return _FakeVideos()

        monkeypatch.setattr(yu, "get_youtube_service", lambda timeout=90: _FakeService())
        monkeypatch.setattr(yu, "get_channel_info", lambda force_refresh=False: {"title": "曹曹瞭事", "handle": "@tsaotsao64"})
        monkeypatch.setattr(yu, "_resolve_actual_duration_seconds", lambda proj, fallback_seconds=0.0: 538.0)
        monkeypatch.setattr(yu.shutil, "copy2", lambda src, dst: (_ for _ in ()).throw(OSError("skip")))
        monkeypatch.setattr(yu.os, "unlink", lambda path: None)

        yu._upload_video_worker(
            project_id=p.id,
            title="Anthropic AI 挖出全球加密漏洞",
            description="# 標題\n*Topic:* test\n*Words:* 100\n我用5分鐘帶你看懂！\n訂閱 @tsao36\n#資安",
            tags=["Anthropic", "資安"],
            privacy_status="unlisted",
            category_id="28",
            upload_thumbnail=False,
            thumbnail_path=None,
            allow_comments=True,
            cancel_event=threading.Event(),
            apply_end_message=False,
        )

        assert len(captured_bodies) == 1
        sent_desc = captured_bodies[0]["snippet"]["description"]
        assert "我用9分鐘" in sent_desc
        assert "我用5分鐘" not in sent_desc
        assert "*Topic:*" not in sent_desc
        assert "*Words:*" not in sent_desc
        assert "@tsao36" not in sent_desc
        assert "@tsaotsao64" in sent_desc
        assert "#資安" in sent_desc
        assert not sent_desc.startswith("# ")
        assert yu.active_uploads[p.id]["suggested_playlist"] == "科技與 AI 深度解析"
    finally:
        yu.active_uploads.pop(p.id, None)
        Project.delete_project(p.id)


def test_has_playlist_write_scope_and_backward_compat_credentials(tmp_path, monkeypatch):
    import json
    from unittest.mock import patch

    assert "https://www.googleapis.com/auth/youtube" in yu.SCOPES

    tok = tmp_path / "token.json"
    tok.write_text(json.dumps({"scopes": ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]}), encoding="utf-8")
    monkeypatch.setattr(yu, "TOKEN_FILE", tok)

    legacy_creds = MagicMock(valid=True, expired=False, refresh_token="r", scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"])
    assert yu.has_playlist_write_scope(legacy_creds) is False

    full_creds = MagicMock(valid=True, expired=False, refresh_token="r", scopes=list(yu.SCOPES))
    assert yu.has_playlist_write_scope(full_creds) is True

    # Ensure get_credentials() calls from_authorized_user_file WITHOUT forcing expanded SCOPES
    captured_args: list[tuple] = []
    def _fake_from_file(*args, **kwargs):
        captured_args.append(args)
        return legacy_creds

    monkeypatch.setattr(yu, "ensure_youtube_dir", lambda: tmp_path)
    with patch.object(yu.Credentials, "from_authorized_user_file", side_effect=_fake_from_file):
        loaded = yu.get_credentials()
    assert loaded is legacy_creds
    assert captured_args == [(str(tok),)]


def test_add_video_to_playlist_by_title_existing_and_create_missing_and_reauth():
    from googleapiclient.errors import HttpError
    import httplib2

    inserted_items: list[dict] = []
    created_playlists: list[dict] = []

    class _Exec:
        def __init__(self, payload):
            self._payload = payload

        def execute(self):
            return self._payload

    class _PlaylistsExisting:
        def list(self, **kwargs):
            return _Exec({"items": [{"id": "PL_TECH_1", "snippet": {"title": "科技與 AI 深度解析"}}]})

        def insert(self, part, body):
            created_playlists.append(body)
            return _Exec({"id": "PL_NEW_1", "snippet": {"title": body["snippet"]["title"]}})

    class _PlaylistItems:
        def insert(self, part, body):
            inserted_items.append(body)
            return _Exec({"id": "ITEM_1"})

    svc_existing = MagicMock()
    svc_existing.playlists.return_value = _PlaylistsExisting()
    svc_existing.playlistItems.return_value = _PlaylistItems()

    res_existing = yu.add_video_to_playlist_by_title(svc_existing, "VID_111", "科技與 AI 深度解析")
    assert res_existing["status"] == "added"
    assert res_existing["playlist_id"] == "PL_TECH_1"
    assert res_existing["created_playlist"] is False
    assert res_existing["playlist_url"] == "https://www.youtube.com/playlist?list=PL_TECH_1"
    assert created_playlists == []
    assert inserted_items[-1]["snippet"]["resourceId"]["videoId"] == "VID_111"

    class _PlaylistsEmpty:
        def list(self, **kwargs):
            return _Exec({"items": []})

        def insert(self, part, body):
            created_playlists.append(body)
            return _Exec({"id": "PL_CREATED_2", "snippet": {"title": body["snippet"]["title"]}})

    svc_create = MagicMock()
    svc_create.playlists.return_value = _PlaylistsEmpty()
    svc_create.playlistItems.return_value = _PlaylistItems()

    res_created = yu.add_video_to_playlist_by_title(svc_create, "VID_222", "歷史奇聞與冷知識")
    assert res_created["status"] == "added"
    assert res_created["playlist_id"] == "PL_CREATED_2"
    assert res_created["created_playlist"] is True
    assert created_playlists[0]["snippet"]["title"] == "歷史奇聞與冷知識"

    # 403 insufficient scope -> needs_reauth (never raises)
    class _PlaylistsDenied:
        def list(self, **kwargs):
            resp = httplib2.Response({"status": "403"})
            raise HttpError(resp, b'{"error": {"message": "Request had insufficient authentication scopes."}}')

    svc_denied = MagicMock()
    svc_denied.playlists.return_value = _PlaylistsDenied()
    res_denied = yu.add_video_to_playlist_by_title(svc_denied, "VID_333", "科技與 AI 深度解析")
    assert res_denied["status"] == "needs_reauth"
    assert res_denied["playlist_id"] is None


def test_upload_video_worker_auto_adds_playlist_and_skips_shorts(monkeypatch):
    long_p = Project.create("test_yt_worker_auto_playlist_long")
    short_p = Project.create("test_yt_worker_auto_playlist_short")
    try:
        for pr in (long_p, short_p):
            final_file = pr.path("final", f"{pr.id}.mp4")
            final_file.parent.mkdir(parents=True, exist_ok=True)
            final_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")
            pr.data.outputs["final"] = f"final/{pr.id}.mp4"
            pr.save()
        short_p.data.settings["project_mode"] = "shorts_via_antigravity"
        short_p.data.settings["aspect_ratio"] = "9:16"
        short_p.save()

        playlist_calls: list[tuple[str, str]] = []

        class _FakeInsert:
            def next_chunk(self, num_retries=4):
                return None, {"id": "FAKE_VID_PL"}

        class _FakeVideos:
            def insert(self, part, body, media_body):
                return _FakeInsert()

        class _FakeService:
            def videos(self):
                return _FakeVideos()

        def _fake_add(svc, vid, pl_title, **kwargs):
            playlist_calls.append((vid, pl_title))
            return {
                "status": "added",
                "playlist_id": "PL_99",
                "playlist_title": pl_title,
                "playlist_url": "https://www.youtube.com/playlist?list=PL_99",
                "created_playlist": False,
                "error": None,
            }

        monkeypatch.setattr(yu, "get_youtube_service", lambda timeout=90: _FakeService())
        monkeypatch.setattr(yu, "get_channel_info", lambda force_refresh=False: {"title": "曹曹瞭事", "handle": "@tsaotsao64"})
        monkeypatch.setattr(yu, "add_video_to_playlist_by_title", _fake_add)
        monkeypatch.setattr(yu.shutil, "copy2", lambda src, dst: (_ for _ in ()).throw(OSError("skip")))
        monkeypatch.setattr(yu.os, "unlink", lambda path: None)

        yu._upload_video_worker(
            project_id=long_p.id,
            title="川普突襲古巴與 F-35 盤算",
            description="測試政治",
            tags=["川普", "地緣政治"],
            privacy_status="unlisted",
            category_id="28",
            upload_thumbnail=False,
            thumbnail_path=None,
            allow_comments=True,
            cancel_event=threading.Event(),
            apply_end_message=False,
            auto_add_to_playlist=True,
            playlist_name=None,
        )
        assert playlist_calls == [("FAKE_VID_PL", "台灣政治與國際局勢")]
        assert yu.active_uploads[long_p.id]["playlist_status"] == "added"
        assert yu.active_uploads[long_p.id]["playlist_title"] == "台灣政治與國際局勢"
        reloaded = Project(long_p.id)
        assert reloaded.data.outputs["youtube_playlist_id"] == "PL_99"
        assert reloaded.data.outputs["youtube_playlist_status"] == "added"

        # Shorts skip auto-playlist by default
        yu._upload_video_worker(
            project_id=short_p.id,
            title="AI 教父反擊黃仁勳 #Shorts",
            description="測試短影音",
            tags=["AI"],
            privacy_status="unlisted",
            category_id="28",
            upload_thumbnail=False,
            thumbnail_path=None,
            allow_comments=True,
            cancel_event=threading.Event(),
            apply_end_message=False,
        )
        assert len(playlist_calls) == 1
        assert yu.active_uploads[short_p.id]["playlist_status"] == "skipped"
    finally:
        yu.active_uploads.pop(long_p.id, None)
        yu.active_uploads.pop(short_p.id, None)
        Project.delete_project(long_p.id)
        Project.delete_project(short_p.id)


def test_api_youtube_upload_forwards_playlist_fields_and_ui_elements(monkeypatch):
    fake_project = MagicMock()
    fake_project.id = "proj_mock_pl"
    captured_calls: list[dict] = []

    monkeypatch.setattr(api_server, "get_project", lambda pid: fake_project)
    monkeypatch.setattr(
        api_server,
        "start_video_upload",
        lambda **kwargs: (captured_calls.append(kwargs) or {"status": "started", "project_id": kwargs["project_id"]}),
    )

    client = TestClient(api_server.app)
    resp = client.post(
        "/api/projects/proj_mock_pl/youtube_upload",
        json={
            "title": "Wi-Fi 7 測試",
            "description": "測試說明",
            "tags": ["Wi-Fi 7"],
            "auto_add_to_playlist": True,
            "playlist_name": "科技與 AI 深度解析",
        },
    )
    assert resp.status_code == 200
    assert captured_calls[-1]["auto_add_to_playlist"] is True
    assert captured_calls[-1]["playlist_name"] == "科技與 AI 深度解析"

    html = Path("ui/index.html").read_text(encoding="utf-8")
    js = Path("ui/app.js").read_text(encoding="utf-8")
    assert 'id="yt-modal-playlist-box"' in html
    assert 'id="yt-modal-auto-playlist"' in html
    assert 'id="yt-modal-playlist-select"' in html
    assert 'id="yt-modal-playlist-scope-warn"' in html
    assert 'id="yt-complete-playlist-status"' in html
    assert "function syncYouTubeModalPlaylistUI(meta)" in js
    assert "auto_add_to_playlist: autoAddToPlaylist" in js
    assert "playlist_name: playlistName" in js
