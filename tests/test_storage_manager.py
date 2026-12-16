"""Tests for the Video Storage Manager backend routes and UI wiring."""
from __future__ import annotations

import base64
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from api_server import app
from core.project_manager import Project


@pytest.fixture
def storage_env(tmp_path):
    """Create isolated project, remotion_out, and archive directories."""
    projects_dir = tmp_path / "projects"
    remotion_out_dir = tmp_path / "remotion_out"
    archive_dir = tmp_path / "archive_drive" / "youtube channel video"
    projects_dir.mkdir(parents=True, exist_ok=True)
    remotion_out_dir.mkdir(parents=True, exist_ok=True)
    (remotion_out_dir / "renders").mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)

    with patch("core.project_manager.PROJECTS_DIR", projects_dir), \
         patch("api_server.PROJECTS_DIR", projects_dir), \
         patch("api_routes.media.PROJECTS_DIR", projects_dir), \
         patch("api_routes.storage.PROJECTS_DIR", projects_dir), \
         patch("api_routes.storage.REMOTION_OUT_DIR", remotion_out_dir), \
         patch("api_routes.storage.DEFAULT_ARCHIVE_DIR", archive_dir), \
         patch("api_routes.storage.load_settings", return_value={}):
        yield {
            "tmp_path": tmp_path,
            "projects_dir": projects_dir,
            "remotion_out_dir": remotion_out_dir,
            "archive_dir": archive_dir,
            "client": TestClient(app),
        }


def _create_dummy_project_video(projects_dir: Path, pid: str, title: str, payload: bytes = b"MP4DATA" * 200) -> tuple[Project, Path]:
    proj = Project.create(title, project_id=pid)
    proj.data.title = title
    final_dir = proj.dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    vid_file = final_dir / f"{pid}.mp4"
    vid_file.write_bytes(payload)
    proj.data.outputs["final"] = f"final/{pid}.mp4"
    proj.save()
    return proj, vid_file


def test_list_local_and_external_videos(storage_env):
    projects_dir = storage_env["projects_dir"]
    remotion_out_dir = storage_env["remotion_out_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    # 1. Valid project final + root video + excluded temp clip + excluded .deleted project
    proj, _ = _create_dummy_project_video(projects_dir, "proj_alpha", "Alpha Video")
    (proj.dir / "source.mp4").write_bytes(b"SOURCE" * 50)
    temp_dir = proj.dir / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    (temp_dir / "scene_001.mp4").write_bytes(b"TEMPCLIP" * 20)

    deleted_dir = projects_dir / ".deleted_12345_old" / "final"
    deleted_dir.mkdir(parents=True, exist_ok=True)
    (deleted_dir / "old.mp4").write_bytes(b"OLD" * 10)

    # 2. Video Summary Studio output
    vs_proj = projects_dir / "video_summary_studio" / "abc123"
    vs_proj.mkdir(parents=True, exist_ok=True)
    (vs_proj / "summary.mp4").write_bytes(b"SUMMARY" * 50)

    # 3. Remotion out & renders
    (remotion_out_dir / "demo_render.mp4").write_bytes(b"REMOTION" * 40)
    (remotion_out_dir / "renders" / "sub_render.mp4").write_bytes(b"RENDERSUB" * 40)

    # 4. External archive file
    (archive_dir / "archived_hit.mp4").write_bytes(b"ARCHIVE" * 60)

    resp_local = client.get("/api/storage/videos", params={"location": "local"})
    assert resp_local.status_code == 200
    data_local = resp_local.json()
    filenames_local = {v["filename"] for v in data_local["videos"]}

    assert "proj_alpha.mp4" in filenames_local
    assert "source.mp4" in filenames_local
    assert "summary.mp4" in filenames_local
    assert "demo_render.mp4" in filenames_local
    assert "sub_render.mp4" in filenames_local
    assert "scene_001.mp4" not in filenames_local
    assert "old.mp4" not in filenames_local
    assert "archived_hit.mp4" not in filenames_local

    assert data_local["summary"]["local_count"] == 5
    assert data_local["summary"]["external_count"] == 1

    resp_ext = client.get("/api/storage/videos", params={"location": "external"})
    assert resp_ext.status_code == 200
    ext_videos = resp_ext.json()["videos"]
    assert len(ext_videos) == 1
    assert ext_videos[0]["filename"] == "archived_hit.mp4"
    assert ext_videos[0]["is_external"] is True


def test_stream_video_and_reject_invalid_or_traversal(storage_env):
    projects_dir = storage_env["projects_dir"]
    client = storage_env["client"]

    proj, vid_file = _create_dummy_project_video(projects_dir, "proj_stream", "Stream Test", payload=b"STREAMBYTES" * 100)
    (proj.dir / "notes.txt").write_text("not a video", encoding="utf-8")

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    target_item = next(v for v in items if v["filename"] == "proj_stream.mp4")

    resp_ok = client.get(f"/api/storage/stream/{target_item['id']}")
    assert resp_ok.status_code == 200
    assert resp_ok.headers["content-type"] == "video/mp4"
    assert resp_ok.content == b"STREAMBYTES" * 100

    # Malformed token
    assert client.get("/api/storage/stream/not-valid-base64!!!").status_code == 400

    # Path traversal token
    trav_id = base64.urlsafe_b64encode(b"project:../../secret.mp4").decode("ascii").rstrip("=")
    assert client.get(f"/api/storage/stream/{trav_id}").status_code == 403

    # Non-video file token
    txt_id = base64.urlsafe_b64encode(b"project:proj_stream/notes.txt").decode("ascii").rstrip("=")
    assert client.get(f"/api/storage/stream/{txt_id}").status_code == 403


def test_move_project_video_updates_project_metadata_and_playback(storage_env):
    projects_dir = storage_env["projects_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    payload = b"FINAL_MOVIE_CONTENT" * 150
    proj, local_vid = _create_dummy_project_video(projects_dir, "proj_move", "Move Me", payload=payload)

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    item = next(v for v in items if v["filename"] == "proj_move.mp4")

    resp_move = client.post("/api/storage/move", json={"ids": [item["id"]]})
    assert resp_move.status_code == 200
    body = resp_move.json()
    assert body["status"] == "ok"
    assert body["moved_count"] == 1
    assert body["freed_bytes"] == len(payload)

    dest_file = archive_dir / "proj_move.mp4"
    assert not local_vid.exists()
    assert dest_file.exists()
    assert dest_file.read_bytes() == payload

    reloaded = Project("proj_move")
    assert reloaded.data.outputs["archived_to_external"] is True
    assert Path(reloaded.data.outputs["external_archive_path"]).resolve() == dest_file.resolve()
    assert Path(reloaded.data.outputs["final"]).resolve() == dest_file.resolve()

    # Playback via /api/projects/{id}/video still works
    resp_play = client.get("/api/projects/proj_move/video")
    assert resp_play.status_code == 200
    assert resp_play.content == payload


def test_move_filename_collision_preserves_both_files(storage_env):
    projects_dir = storage_env["projects_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    existing = archive_dir / "proj_collide.mp4"
    existing.write_bytes(b"EXISTING_ARCHIVE_BYTES")

    _, local_vid = _create_dummy_project_video(projects_dir, "proj_collide", "Collide", payload=b"NEW_LOCAL_BYTES" * 10)
    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    item = next(v for v in items if v["filename"] == "proj_collide.mp4")

    resp_move = client.post("/api/storage/move", json={"ids": [item["id"]]})
    assert resp_move.status_code == 200
    res = resp_move.json()["results"][0]
    assert res["status"] == "moved"

    moved_dest = Path(res["dest_path"])
    assert moved_dest != existing
    assert moved_dest.exists()
    assert moved_dest.read_bytes() == b"NEW_LOCAL_BYTES" * 10
    assert existing.read_bytes() == b"EXISTING_ARCHIVE_BYTES"
    assert not local_vid.exists()


def test_move_and_delete_remotion_out_and_batch(storage_env):
    projects_dir = storage_env["projects_dir"]
    remotion_out_dir = storage_env["remotion_out_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    _, p1_vid = _create_dummy_project_video(projects_dir, "proj_batch_1", "Batch One", payload=b"P1" * 100)
    r1 = remotion_out_dir / "remotion_clip_1.mp4"
    r1.write_bytes(b"R1" * 100)
    r2 = remotion_out_dir / "remotion_clip_2.mp4"
    r2.write_bytes(b"R2" * 100)

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    by_name = {v["filename"]: v for v in items}

    # Batch move r1 and r2
    resp_move = client.post(
        "/api/storage/move",
        json={"ids": [by_name["remotion_clip_1.mp4"]["id"], by_name["remotion_clip_2.mp4"]["id"]]},
    )
    assert resp_move.status_code == 200
    assert resp_move.json()["moved_count"] == 2
    assert not r1.exists() and not r2.exists()
    assert (archive_dir / "remotion_clip_1.mp4").exists()
    assert (archive_dir / "remotion_clip_2.mp4").exists()

    # Delete proj_batch_1.mp4 and verify project outputs["final"] is cleared
    resp_del = client.post("/api/storage/delete", json={"ids": [by_name["proj_batch_1.mp4"]["id"]]})
    assert resp_del.status_code == 200
    del_body = resp_del.json()
    assert del_body["deleted_count"] == 1
    assert del_body["freed_bytes"] == len(b"P1" * 100)
    assert not p1_vid.exists()

    reloaded = Project("proj_batch_1")
    assert "final" not in (reloaded.data.outputs or {})


def test_storage_manager_ui_wiring():
    root = Path(__file__).parents[1]
    index_html = (root / "ui" / "index.html").read_text(encoding="utf-8")
    events_js = (root / "ui" / "events.js").read_text(encoding="utf-8")
    app_js = (root / "ui" / "app.js").read_text(encoding="utf-8")
    api_server = (root / "api_server.py").read_text(encoding="utf-8")
    storage_js = (root / "ui" / "storage_manager.js").read_text(encoding="utf-8")

    assert 'data-tab="storage"' in index_html
    assert 'data-ui-click="open_storage_manager"' in index_html
    assert 'id="tab-storage"' in index_html
    assert 'id="sm-confirm-modal"' in index_html
    assert '/storage_manager.js' in index_html

    assert '"open_storage_manager"' in events_js
    assert "switchTab('storage')" in events_js
    assert "initStorageManager" in app_js

    assert "storage_router" in api_server
    assert '"/storage_manager.js"' in api_server

    assert "/api/storage/videos" in storage_js
    assert "/api/storage/move" in storage_js
    assert "/api/storage/delete" in storage_js
    assert "releasePreviewPlayerIfAffected" in storage_js
