"""Unit tests for Project.list_all() creation-date descending sort order."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from fastapi.testclient import TestClient

import api_server
import core.project_manager as project_manager
from core.project_manager import Project


def _write_project(base: Path, folder_name: str, payload: dict) -> Path:
    pdir = base / folder_name
    pdir.mkdir(parents=True, exist_ok=True)
    pj = pdir / "project.json"
    pj.write_text(json.dumps(payload), encoding="utf-8")
    return pdir


def test_list_all_sorts_by_created_at_descending_ignoring_mtime(tmp_path: Path, monkeypatch) -> None:
    oldest_dir = _write_project(
        tmp_path,
        "oldest",
        {"id": "oldest", "topic": "Oldest", "created_at": "2026-11-01T10:00:00", "state": "completed"},
    )
    middle_dir = _write_project(
        tmp_path,
        "middle",
        {"id": "middle", "topic": "Middle", "created_at": "2026-12-01T10:00:00", "state": "completed"},
    )
    newest_dir = _write_project(
        tmp_path,
        "newest",
        {"id": "newest", "topic": "Newest", "created_at": "2026-12-27T09:00:00", "state": "completed"},
    )

    now_ts = time.time()
    os.utime(newest_dir, (now_ts - 3600, now_ts - 3600))
    os.utime(newest_dir / "project.json", (now_ts - 3600, now_ts - 3600))
    os.utime(middle_dir, (now_ts - 1800, now_ts - 1800))
    os.utime(middle_dir / "project.json", (now_ts - 1800, now_ts - 1800))
    os.utime(oldest_dir, (now_ts, now_ts))
    os.utime(oldest_dir / "project.json", (now_ts, now_ts))

    monkeypatch.setattr(project_manager, "PROJECTS_DIR", tmp_path)

    assert [p["id"] for p in Project.list_all()] == ["newest", "middle", "oldest"]


def test_list_all_excludes_deleted_and_handles_missing_created_at(tmp_path: Path, monkeypatch) -> None:
    _write_project(
        tmp_path,
        ".deleted_1798336048_trash",
        {"id": "trash", "topic": "Deleted", "created_at": "2026-12-28T00:00:00", "state": "completed"},
    )
    _write_project(
        tmp_path,
        "valid_no_created",
        {"id": "valid_no_created", "topic": "No Created At", "created_at": "", "state": "completed"},
    )
    _write_project(
        tmp_path,
        "valid_with_created",
        {"id": "valid_with_created", "topic": "With Created At", "created_at": "2026-12-27T09:00:00", "state": "completed"},
    )

    monkeypatch.setattr(project_manager, "PROJECTS_DIR", tmp_path)

    ids = [p["id"] for p in Project.list_all()]
    assert "trash" not in ids
    assert "valid_no_created" in ids
    assert "valid_with_created" in ids


def test_api_projects_endpoint_returns_created_at_descending(tmp_path: Path, monkeypatch) -> None:
    _write_project(
        tmp_path,
        "proj_old",
        {"id": "proj_old", "topic": "Old", "created_at": "2026-10-10T08:00:00", "state": "completed"},
    )
    _write_project(
        tmp_path,
        "proj_new",
        {"id": "proj_new", "topic": "New", "created_at": "2026-12-20T08:00:00", "state": "completed"},
    )
    _write_project(
        tmp_path,
        "proj_mid",
        {"id": "proj_mid", "topic": "Mid", "created_at": "2026-11-15T08:00:00", "state": "completed"},
    )
    _write_project(
        tmp_path,
        ".deleted_1798336048_gone",
        {"id": "gone", "topic": "Gone", "created_at": "2026-12-30T08:00:00", "state": "completed"},
    )

    monkeypatch.setattr(project_manager, "PROJECTS_DIR", tmp_path)

    client = TestClient(api_server.app)
    resp = client.get("/api/projects")
    assert resp.status_code == 200
    assert [p["id"] for p in resp.json()] == ["proj_new", "proj_mid", "proj_old"]
