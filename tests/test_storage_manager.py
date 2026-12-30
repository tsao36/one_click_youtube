"""Tests for the Video Storage Manager backend routes and UI wiring."""
from __future__ import annotations

import base64
import os
import time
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


def test_bulk_delete_multiple_files_dedup_and_partial_failure(storage_env):
    projects_dir = storage_env["projects_dir"]
    remotion_out_dir = storage_env["remotion_out_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    _, p1_vid = _create_dummy_project_video(projects_dir, "proj_del_1", "Bulk Del 1", payload=b"A" * 120)
    _, p2_vid = _create_dummy_project_video(projects_dir, "proj_del_2", "Bulk Del 2", payload=b"B" * 180)
    r1 = remotion_out_dir / "bulk_remotion.mp4"
    r1.write_bytes(b"C" * 200)
    ext1 = archive_dir / "bulk_ext.mp4"
    ext1.write_bytes(b"D" * 250)

    items = client.get("/api/storage/videos", params={"location": "all"}).json()["videos"]
    by_name = {v["filename"]: v for v in items}

    id_p1 = by_name["proj_del_1.mp4"]["id"]
    id_p2 = by_name["proj_del_2.mp4"]["id"]
    id_r1 = by_name["bulk_remotion.mp4"]["id"]
    id_ext1 = by_name["bulk_ext.mp4"]["id"]

    # Empty list rejected
    assert client.post("/api/storage/delete", json={"ids": []}).status_code == 400

    # Bulk delete with duplicate IDs and one invalid/missing ID -> partial success
    missing_id = base64.urlsafe_b64encode(b"remotion_out:does_not_exist.mp4").decode("ascii").rstrip("=")
    resp_partial = client.post(
        "/api/storage/delete",
        json={"ids": [id_p1, id_p1, id_r1, missing_id]},
    )
    assert resp_partial.status_code == 200
    body_partial = resp_partial.json()
    assert body_partial["status"] == "partial"
    assert body_partial["requested_count"] == 3
    assert body_partial["deleted_count"] == 2
    assert body_partial["error_count"] == 1
    assert set(body_partial["deleted_ids"]) == {id_p1, id_r1}
    assert body_partial["failed_ids"] == [missing_id]
    assert body_partial["freed_bytes"] == 120 + 200
    assert not p1_vid.exists()
    assert not r1.exists()
    assert "final" not in (Project("proj_del_1").data.outputs or {})

    # Bulk delete remaining local + external files cleanly
    resp_ok = client.post(
        "/api/storage/delete",
        json={"ids": [id_p2, id_ext1]},
    )
    assert resp_ok.status_code == 200
    body_ok = resp_ok.json()
    assert body_ok["status"] == "ok"
    assert body_ok["requested_count"] == 2
    assert body_ok["deleted_count"] == 2
    assert body_ok["error_count"] == 0
    assert set(body_ok["deleted_ids"]) == {id_p2, id_ext1}
    assert body_ok["failed_ids"] == []
    assert body_ok["freed_bytes"] == 180 + 250
    assert not p2_vid.exists()
    assert not ext1.exists()
    assert "final" not in (Project("proj_del_2").data.outputs or {})


def test_recommend_cleanup_decisions_and_safety(storage_env):
    projects_dir = storage_env["projects_dir"]
    remotion_out_dir = storage_env["remotion_out_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    # 1. Fresh unarchived project final -> MUST NOT be recommended
    fresh_proj, _ = _create_dummy_project_video(projects_dir, "proj_fresh", "Fresh Video", payload=b"FRESH" * 100)

    # 2. Intermediate footage inside proj_fresh (which has a final) -> recommended as intermediate_footage
    src_vid = fresh_proj.dir / "source.mp4"
    src_vid.write_bytes(b"RAW_SOURCE" * 50)
    ref_cut_dir = fresh_proj.dir / "reference_cut"
    ref_cut_dir.mkdir(parents=True, exist_ok=True)
    cut_vid = ref_cut_dir / "cut_01.mp4"
    cut_vid.write_bytes(b"CUT_CLIP" * 40)

    # 3. Already archived local final (same filename & size exists on D:) -> recommended as already_archived
    _, archived_local = _create_dummy_project_video(projects_dir, "proj_arch", "Archived Video", payload=b"ARCH" * 120)
    archived_copy = archive_dir / "proj_arch.mp4"
    archived_copy.write_bytes(b"ARCH" * 120)

    # 4. Duplicate local copy in remotion_out of proj_fresh.mp4 -> remotion copy recommended, project final kept
    dup_remotion = remotion_out_dir / "proj_fresh.mp4"
    dup_remotion.write_bytes(b"FRESH" * 100)

    # 5. Stale unreferenced remotion render (40 days old) -> recommended as stale_render
    stale_render = remotion_out_dir / "old_test_render.mp4"
    stale_render.write_bytes(b"OLD_RENDER" * 80)
    old_ts = time.time() - (40 * 86400)
    os.utime(stale_render, (old_ts, old_ts))

    # 6. Published on YouTube and 20 days old -> recommended as published_old
    pub_proj, pub_vid = _create_dummy_project_video(projects_dir, "proj_pub", "Published Video", payload=b"PUB" * 90)
    pub_proj.data.outputs["youtube_url"] = "https://youtube.com/watch?v=abc123"
    pub_proj.save()
    pub_ts = time.time() - (20 * 86400)
    os.utime(pub_vid, (pub_ts, pub_ts))

    items = client.get("/api/storage/videos", params={"location": "all"}).json()["videos"]
    by_rel = {(v["scope"], v["rel_path"]): v for v in items}

    resp = client.post("/api/storage/recommend-cleanup", json={"location": "all"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    recs = body["recommendations"]
    rec_ids = set(body["recommended_ids"])

    # Protected items MUST NOT be recommended
    fresh_id = by_rel[("project", "proj_fresh/final/proj_fresh.mp4")]["id"]
    ext_id = by_rel[("external", "proj_arch.mp4")]["id"]
    assert fresh_id not in rec_ids
    assert ext_id not in rec_ids

    # Expected recommendations
    src_id = by_rel[("project", "proj_fresh/source.mp4")]["id"]
    cut_id = by_rel[("project", "proj_fresh/reference_cut/cut_01.mp4")]["id"]
    arch_local_id = by_rel[("project", "proj_arch/final/proj_arch.mp4")]["id"]
    dup_rem_id = by_rel[("remotion_out", "proj_fresh.mp4")]["id"]
    stale_id = by_rel[("remotion_out", "old_test_render.mp4")]["id"]
    pub_id = by_rel[("project", "proj_pub/final/proj_pub.mp4")]["id"]

    assert recs[src_id]["rule"] == "intermediate_footage"
    assert recs[cut_id]["rule"] == "intermediate_footage"
    assert recs[arch_local_id]["rule"] == "already_archived"
    assert recs[dup_rem_id]["rule"] == "duplicate_local_copy"
    assert recs[stale_id]["rule"] == "stale_render"
    assert recs[pub_id]["rule"] == "published_old"
    assert body["summary"]["total_recommended"] == 6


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
    assert 'id="sm-btn-bulk-mode"' in index_html
    assert 'id="sm-btn-auto-decide"' in index_html
    assert 'id="sm-quick-select"' in index_html
    assert 'id="sm-btn-invert-selection"' in index_html
    assert 'id="sm-btn-clear-selection"' in index_html
    assert 'value="project_backup"' in index_html
    assert 'value="backups_only"' in index_html
    assert '/storage_manager.js' in index_html

    assert '"open_storage_manager"' in events_js
    assert "switchTab('storage')" in events_js
    assert "initStorageManager" in app_js

    assert "storage_router" in api_server
    assert '"/storage_manager.js"' in api_server

    assert "/api/storage/videos" in storage_js
    assert "/api/storage/move" in storage_js
    assert "/api/storage/delete" in storage_js
    assert "/api/storage/recommend-cleanup" in storage_js
    assert "runAutoDecideCleanup" in storage_js
    assert "releasePreviewPlayerIfAffected" in storage_js
    assert "toggleRowSelection" in storage_js
    assert "applyQuickSelect" in storage_js
    assert "data-sm-remove-pending" in storage_js
    assert "sm-chip-backup" in storage_js

    styles_css = (root / "ui" / "styles.css").read_text(encoding="utf-8")
    assert ".sm-chip-backup" in styles_css


def test_classify_backup_and_temp_artifacts_and_skip_move(storage_env):
    projects_dir = storage_env["projects_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    proj, _ = _create_dummy_project_video(projects_dir, "proj_bak", "Backup Classification")
    base_bak = proj.dir / "final" / "proj_bak.__base_no_end_message.mp4"
    base_bak.write_bytes(b"BASE_BACKUP" * 50)
    temp_join = proj.dir / "final" / ".em_join_proj_bak_12345.mp4"
    temp_join.write_bytes(b"TEMP_JOIN" * 50)

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    by_name = {v["filename"]: v for v in items}

    assert by_name["proj_bak.mp4"]["source_type"] == "project_final"
    assert by_name["proj_bak.mp4"]["source_label"] == "Project Final"

    assert by_name["proj_bak.__base_no_end_message.mp4"]["source_type"] == "project_backup"
    assert by_name["proj_bak.__base_no_end_message.mp4"]["source_label"] == "End-Msg Backup"

    assert by_name[".em_join_proj_bak_12345.mp4"]["source_type"] == "project_backup"
    assert by_name[".em_join_proj_bak_12345.mp4"]["source_label"] == "Temp Artifact"

    resp_move = client.post(
        "/api/storage/move",
        json={"ids": [by_name["proj_bak.__base_no_end_message.mp4"]["id"], by_name[".em_join_proj_bak_12345.mp4"]["id"]]},
    )
    assert resp_move.status_code == 200
    body = resp_move.json()
    assert body["moved_count"] == 0
    assert body["skipped_count"] == 2
    assert all(r["status"] == "skipped" for r in body["results"])
    assert base_bak.exists()
    assert temp_join.exists()
    assert not (archive_dir / base_bak.name).exists()
    assert not (archive_dir / temp_join.name).exists()


def test_move_cleans_companion_backup_and_stale_temp(storage_env):
    projects_dir = storage_env["projects_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    final_payload = b"FINAL_WITH_OUTRO" * 120
    bak_payload = b"BASE_NO_OUTRO" * 80
    stale_payload = b"STALE_JOIN" * 60
    fresh_payload = b"FRESH_JOIN" * 40

    proj, local_vid = _create_dummy_project_video(projects_dir, "proj_clean", "Clean Companions", payload=final_payload)
    base_bak = proj.dir / "final" / "proj_clean.__base_no_end_message.mp4"
    base_bak.write_bytes(bak_payload)
    stale_join = proj.dir / "final" / ".em_join_proj_clean_111.mp4"
    stale_join.write_bytes(stale_payload)
    old_ts = time.time() - 1200
    os.utime(stale_join, (old_ts, old_ts))
    fresh_join = proj.dir / "final" / ".em_join_proj_clean_222.mp4"
    fresh_join.write_bytes(fresh_payload)

    proj.data.outputs["end_message_applied"] = {
        "enabled": True,
        "base_backup_path": str(base_bak.resolve()),
    }
    proj.save()

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    final_item = next(v for v in items if v["filename"] == "proj_clean.mp4")

    resp_move = client.post("/api/storage/move", json={"ids": [final_item["id"]]})
    assert resp_move.status_code == 200
    body = resp_move.json()
    assert body["status"] == "ok"
    assert body["moved_count"] == 1
    assert body["freed_bytes"] == len(final_payload) + len(bak_payload) + len(stale_payload)
    assert not local_vid.exists()
    assert (archive_dir / "proj_clean.mp4").read_bytes() == final_payload
    assert not base_bak.exists()
    assert not stale_join.exists()
    assert fresh_join.exists()  # active/recent temp file left alone

    reloaded = Project("proj_clean")
    assert "base_backup_path" not in (reloaded.data.outputs.get("end_message_applied") or {})


def test_move_deduplicates_identical_existing_archive_file(storage_env):
    projects_dir = storage_env["projects_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    payload = b"EXACT_SAME_CONTENT" * 150
    existing = archive_dir / "proj_same.mp4"
    existing.write_bytes(payload)

    proj, local_vid = _create_dummy_project_video(projects_dir, "proj_same", "Same Content", payload=payload)
    base_bak = proj.dir / "final" / "proj_same.__base_no_end_message.mp4"
    bak_payload = b"BASE_ONLY" * 40
    base_bak.write_bytes(bak_payload)

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    item = next(v for v in items if v["filename"] == "proj_same.mp4")

    resp_move = client.post("/api/storage/move", json={"ids": [item["id"]]})
    assert resp_move.status_code == 200
    body = resp_move.json()
    assert body["status"] == "ok"
    assert body["moved_count"] == 1
    assert body["freed_bytes"] == len(payload) + len(bak_payload)

    res = body["results"][0]
    assert res["status"] == "moved"
    assert res["deduplicated"] is True
    assert Path(res["dest_path"]).resolve() == existing.resolve()
    assert not local_vid.exists()
    assert not base_bak.exists()
    # Ensure NO timestamped duplicate was created on D:
    archive_files = sorted(p.name for p in archive_dir.iterdir())
    assert archive_files == ["proj_same.mp4"]


def test_recommend_cleanup_backups_temp_summary_and_cross_filename_dups(storage_env):
    projects_dir = storage_env["projects_dir"]
    remotion_out_dir = storage_env["remotion_out_dir"]
    archive_dir = storage_env["archive_dir"]
    client = storage_env["client"]

    now = time.time()

    # 1. Fresh unarchived, unpublished project with an active end-message backup -> MUST protect backup
    p_active, _ = _create_dummy_project_video(projects_dir, "proj_active", "Active Project", payload=b"ACT_FINAL" * 100)
    p_active_bak = p_active.dir / "final" / "proj_active.__base_no_end_message.mp4"
    p_active_bak.write_bytes(b"ACT_BASE" * 70)
    p_active.data.outputs["end_message_applied"] = {"enabled": True, "base_backup_path": str(p_active_bak.resolve())}
    p_active.save()

    # 2. Sole surviving backup (no local final, no archive, no YouTube URL) -> MUST protect
    p_sole = Project.create("Sole Backup", project_id="proj_sole")
    p_sole.data.title = "Sole Backup"
    (p_sole.dir / "final").mkdir(parents=True, exist_ok=True)
    p_sole_bak = p_sole.dir / "final" / "proj_sole.__base_no_end_message.mp4"
    p_sole_bak.write_bytes(b"SOLE_BASE" * 90)
    p_sole.save()

    # 3. Archived project with leftover base backup + identical summary.mp4 -> recommend backup + summary as already_archived
    p_arch_bak = Project.create("Archived Backup", project_id="proj_arch_bak")
    p_arch_bak.data.title = "Archived Backup"
    (p_arch_bak.dir / "final").mkdir(parents=True, exist_ok=True)
    arch_ext = archive_dir / "proj_arch_bak.mp4"
    arch_ext.write_bytes(b"ARCH_WITH_OUTRO" * 100)
    p_arch_bak_file = p_arch_bak.dir / "final" / "proj_arch_bak.__base_no_end_message.mp4"
    shared_summary_bytes = b"SHARED_SUMMARY_BASE" * 95
    p_arch_bak_file.write_bytes(shared_summary_bytes)
    p_arch_summary = p_arch_bak.dir / "summary.mp4"
    p_arch_summary.write_bytes(shared_summary_bytes)
    p_arch_bak.data.outputs["final"] = str(arch_ext.resolve())
    p_arch_bak.data.outputs["external_archive_path"] = str(arch_ext.resolve())
    p_arch_bak.save()

    # 4. Published project with local final + active backup -> recommend backup (published)
    p_pub, _ = _create_dummy_project_video(projects_dir, "proj_pub_bak", "Published Backup", payload=b"PUB_FIN" * 110)
    p_pub_bak = p_pub.dir / "final" / "proj_pub_bak.__base_no_end_message.mp4"
    p_pub_bak.write_bytes(b"PUB_BASE" * 80)
    p_pub.data.outputs["youtube_url"] = "https://youtube.com/watch?v=pub123"
    p_pub.data.outputs["end_message_applied"] = {"enabled": True, "base_backup_path": str(p_pub_bak.resolve())}
    p_pub.save()

    # 5. Unarchived, unpublished project with orphaned backup (NOT in base_backup_path) -> recommend unused backup
    p_orphan, _ = _create_dummy_project_video(projects_dir, "proj_orphan", "Orphan Backup", payload=b"ORPH_FIN" * 120)
    p_orphan_bak = p_orphan.dir / "final" / "proj_orphan.__base_no_end_message.mp4"
    p_orphan_bak.write_bytes(b"ORPH_BASE" * 60)
    # Deliberately no end_message_applied.base_backup_path

    # 6. Project with summary.mp4 different from final -> recommend as intermediate_footage
    p_sum, _ = _create_dummy_project_video(projects_dir, "proj_sum", "Summary Project", payload=b"SUM_FINAL" * 130)
    p_sum_vid = p_sum.dir / "summary.mp4"
    p_sum_vid.write_bytes(b"SUM_RAW" * 75)

    # 7. Cross-filename byte-identical local duplicate (remotion_out/other_name.mp4 == proj_dup/final/proj_dup.mp4)
    dup_payload = b"CROSS_DUP_PAYLOAD" * 140
    _create_dummy_project_video(projects_dir, "proj_dup", "Cross Dup", payload=dup_payload)
    cross_rem = remotion_out_dir / "other_name.mp4"
    cross_rem.write_bytes(dup_payload)

    # 8. Stale .em_join_* (>600s) vs fresh .em_join_* (<600s)
    stale_temp = p_active.dir / "final" / ".em_join_proj_active_100.mp4"
    stale_temp.write_bytes(b"OLD_TMP" * 30)
    os.utime(stale_temp, (now - 1200, now - 1200))
    fresh_temp = p_active.dir / "final" / ".em_join_proj_active_200.mp4"
    fresh_temp.write_bytes(b"NEW_TMP" * 30)

    items = client.get("/api/storage/videos", params={"location": "local"}).json()["videos"]
    by_rel = {(v["scope"], v["rel_path"]): v for v in items}

    resp = client.post("/api/storage/recommend-cleanup", json={"location": "local"})
    assert resp.status_code == 200
    recs = resp.json()["recommendations"]

    # Protected items
    assert by_rel[("project", "proj_active/final/proj_active.mp4")]["id"] not in recs
    assert by_rel[("project", "proj_active/final/proj_active.__base_no_end_message.mp4")]["id"] not in recs
    assert by_rel[("project", "proj_active/final/.em_join_proj_active_200.mp4")]["id"] not in recs
    assert by_rel[("project", "proj_sole/final/proj_sole.__base_no_end_message.mp4")]["id"] not in recs
    assert by_rel[("project", "proj_dup/final/proj_dup.mp4")]["id"] not in recs

    # Recommended items
    assert recs[by_rel[("project", "proj_active/final/.em_join_proj_active_100.mp4")]["id"]]["rule"] == "temp_artifact"
    assert recs[by_rel[("project", "proj_arch_bak/final/proj_arch_bak.__base_no_end_message.mp4")]["id"]]["rule"] == "end_message_backup"
    assert recs[by_rel[("project", "proj_arch_bak/summary.mp4")]["id"]]["rule"] == "already_archived"
    assert recs[by_rel[("project", "proj_pub_bak/final/proj_pub_bak.__base_no_end_message.mp4")]["id"]]["rule"] == "end_message_backup"
    assert recs[by_rel[("project", "proj_orphan/final/proj_orphan.__base_no_end_message.mp4")]["id"]]["rule"] == "end_message_backup"
    assert recs[by_rel[("project", "proj_sum/summary.mp4")]["id"]]["rule"] == "intermediate_footage"
    assert recs[by_rel[("remotion_out", "other_name.mp4")]["id"]]["rule"] == "duplicate_local_copy"
