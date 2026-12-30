"""Video Storage Manager routes for browsing, previewing, deleting, and archiving videos."""
from __future__ import annotations

import base64
import gc
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from api_routes.media import resolve_under
from core.config import PROJECTS_DIR, ROOT, load_settings
from core.end_message import END_MESSAGE_BASE_BACKUP_SUFFIX
from core.logging_setup import log
from core.project_manager import Project

router = APIRouter(prefix="/api/storage", tags=["storage"])

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
DEFAULT_ARCHIVE_DIR = Path(r"D:\youtube channel video")
REMOTION_OUT_DIR = ROOT / "remotion-video" / "out"

VIDEO_MIME_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".m4v": "video/x-m4v",
}

_DISALLOWED_DEST_PREFIXES = (
    r"c:\windows",
    r"c:\program files",
    r"c:\program files (x86)",
    r"c:\programdata",
)

_NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}


class StorageMoveRequest(BaseModel):
    ids: list[str]
    dest_dir: Optional[str] = None


class StorageDeleteRequest(BaseModel):
    ids: list[str]
    dest_dir: Optional[str] = None


class StorageRecommendCleanupRequest(BaseModel):
    dest_dir: Optional[str] = None
    location: Literal["local", "external", "all"] = "local"
    ids: Optional[list[str]] = None
    stale_days: int = 30
    published_days: int = 14


class StorageOpenFolderRequest(BaseModel):
    item_id: Optional[str] = None
    path_kind: Literal["item", "destination", "projects", "remotion_out"] = "destination"
    dest_dir: Optional[str] = None


def get_archive_dir() -> Path:
    """Return configured external archive directory or default D:\\youtube channel video."""
    try:
        configured = (load_settings().get("youtube") or {}).get("external_drive_dir")
        if configured and str(configured).strip():
            return Path(str(configured).strip())
    except Exception:
        pass
    return DEFAULT_ARCHIVE_DIR


def _validate_destination_dir(dest_dir: Optional[str]) -> Path:
    """Validate destination directory is an absolute, non-system subfolder path."""
    if dest_dir is None or not str(dest_dir).strip():
        return get_archive_dir()

    raw = str(dest_dir).strip().strip('"').strip("'")
    candidate = Path(raw)
    if not candidate.is_absolute():
        raise HTTPException(status_code=400, detail="Destination folder must be an absolute path.")

    resolved = candidate.resolve()
    # Reject drive root itself (e.g., C:\ or D:\)
    if len(resolved.parts) <= 1 or resolved == Path(resolved.anchor):
        raise HTTPException(status_code=400, detail="Destination folder cannot be a drive root.")

    norm = str(resolved).rstrip("\\/").lower()
    for prefix in _DISALLOWED_DEST_PREFIXES:
        if norm == prefix or norm.startswith(prefix + "\\"):
            raise HTTPException(status_code=400, detail="Destination folder cannot point inside a system directory.")
    return resolved


def _encode_item_id(scope: str, rel_path: str) -> str:
    payload = f"{scope}:{rel_path.replace(chr(92), '/')}".encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_item_id(item_id: str) -> tuple[str, str]:
    try:
        padded = item_id + "=" * (-len(item_id) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        scope, rel_path = decoded.split(":", 1)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid video item ID.") from exc

    if scope not in {"project", "remotion_out", "external"} or not rel_path:
        raise HTTPException(status_code=400, detail="Invalid video item scope.")
    return scope, rel_path


def _scope_root(scope: str, dest_dir: Optional[str] = None) -> Path:
    if scope == "project":
        return PROJECTS_DIR
    if scope == "remotion_out":
        return REMOTION_OUT_DIR
    if scope == "external":
        return _validate_destination_dir(dest_dir)
    raise HTTPException(status_code=400, detail="Invalid video item scope.")


def _resolve_item(item_id: str, dest_dir: Optional[str] = None) -> tuple[str, Path, Path]:
    scope, rel_path = _decode_item_id(item_id)
    root = _scope_root(scope, dest_dir=dest_dir)
    target = resolve_under(root, rel_path)
    if target.suffix.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(status_code=403, detail="Forbidden: not a supported video file.")
    return scope, root, target


def _find_project_thumbnail(project_dir: Path, project_id: str) -> Optional[str]:
    for rel in (
        "final/thumbnail.jpg",
        "final/thumbnail.png",
        "final/thumbnail.webp",
        "thumbnail.jpg",
        "thumbnail.png",
    ):
        cand = project_dir / rel
        if cand.exists() and cand.is_file():
            return f"/media/{project_id}/{rel}"
    return None


def _build_project_index() -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Build lightweight metadata index across PROJECTS_DIR without writing anything."""
    projects: dict[str, dict[str, Any]] = {}
    ext_map: dict[str, str] = {}

    if not PROJECTS_DIR.exists():
        return projects, ext_map

    try:
        with os.scandir(PROJECTS_DIR) as it:
            for entry in it:
                if not entry.is_dir(follow_symlinks=False):
                    continue
                pid = entry.name
                if pid.startswith(".") or pid == "video_summary_studio":
                    continue
                pdir = Path(entry.path)
                pjson = pdir / "project.json"
                meta: dict[str, Any] = {
                    "id": pid,
                    "dir": pdir,
                    "title": pid,
                    "topic": "",
                    "state": "",
                    "outputs": {},
                    "youtube_url": None,
                    "youtube_video_id": None,
                    "thumbnail_url": _find_project_thumbnail(pdir, pid),
                }
                if pjson.is_file():
                    try:
                        data = json.loads(pjson.read_text(encoding="utf-8"))
                        meta["title"] = (data.get("title") or data.get("topic") or pid).strip()
                        meta["topic"] = data.get("topic") or ""
                        meta["state"] = data.get("state") or ""
                        outputs = data.get("outputs") or {}
                        meta["outputs"] = outputs
                        meta["youtube_url"] = outputs.get("youtube_url")
                        meta["youtube_video_id"] = outputs.get("youtube_video_id")
                        for key in ("external_archive_path", "final", "final_source_location"):
                            val = outputs.get(key)
                            if val:
                                p_val = Path(val)
                                if p_val.is_absolute():
                                    try:
                                        ext_map[str(p_val.resolve()).lower()] = pid
                                    except Exception:
                                        ext_map[str(p_val).lower()] = pid
                    except Exception:
                        pass
                projects[pid] = meta
    except Exception as exc:
        log.warning("Failed to scan projects index: %s", exc)

    return projects, ext_map


def _make_video_record(
    *,
    scope: str,
    root: Path,
    file_path: Path,
    source_type: str,
    source_label: str,
    project_meta: Optional[dict[str, Any]] = None,
    thumbnail_url: Optional[str] = None,
    is_external: bool = False,
) -> Optional[dict[str, Any]]:
    try:
        st = file_path.stat()
        resolved = file_path.resolve()
        rel_path = resolved.relative_to(root.resolve()).as_posix()
    except Exception:
        return None

    item_id = _encode_item_id(scope, rel_path)
    title = (project_meta or {}).get("title") or file_path.stem
    project_id = (project_meta or {}).get("id")
    youtube_url = (project_meta or {}).get("youtube_url")
    thumb = thumbnail_url or (project_meta or {}).get("thumbnail_url")

    return {
        "id": item_id,
        "scope": scope,
        "rel_path": rel_path,
        "filename": file_path.name,
        "title": title,
        "abs_path": str(resolved),
        "dir_path": str(resolved.parent),
        "size_bytes": st.st_size,
        "size_mb": round(st.st_size / (1024 * 1024), 2),
        "mtime": st.st_mtime,
        "modified_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "source_type": source_type,
        "source_label": source_label,
        "project_id": project_id,
        "youtube_url": youtube_url,
        "thumbnail_url": thumb,
        "is_external": is_external,
    }


def _classify_final_dir_video(filename: str) -> tuple[str, str]:
    """Classify a video file inside projects/<id>/final/."""
    lower = filename.lower()
    if lower.endswith(END_MESSAGE_BASE_BACKUP_SUFFIX):
        return ("project_backup", "End-Msg Backup")
    if filename.startswith("."):
        return ("project_backup", "Temp Artifact")
    return ("project_final", "Project Final")


def _fast_file_signature(path: Path | str, size_bytes: int) -> Optional[tuple[int, str]]:
    """Compute a fast content fingerprint from file size + first 64KB + last 64KB."""
    if size_bytes <= 0:
        return None
    chunk_size = 65536
    try:
        h = hashlib.sha256()
        h.update(str(size_bytes).encode("ascii"))
        with open(path, "rb") as fh:
            h.update(fh.read(chunk_size))
            if size_bytes > chunk_size:
                fh.seek(size_bytes - chunk_size)
                h.update(fh.read(chunk_size))
        return (size_bytes, h.hexdigest())
    except OSError:
        return None


def _files_have_same_content(a: Path, b: Path) -> bool:
    """Return True if two existing files have identical size and fast content signature."""
    try:
        if not a.is_file() or not b.is_file():
            return False
        st_a = a.stat()
        st_b = b.stat()
        if st_a.st_size <= 0 or st_a.st_size != st_b.st_size:
            return False
        sig_a = _fast_file_signature(a, st_a.st_size)
        if sig_a is None:
            return False
        sig_b = _fast_file_signature(b, st_b.st_size)
        return sig_b is not None and sig_a == sig_b
    except OSError:
        return False


def _cleanup_companion_final_artifacts(
    src: Path,
    matched_projects: list[str],
    now_ts: Optional[float] = None,
) -> tuple[int, list[str]]:
    """Remove end-message base backups and stale .em_join_* temp files after archiving a final video."""
    if src.parent.name.lower() != "final":
        return 0, []
    if _classify_final_dir_video(src.name)[0] != "project_final":
        return 0, []

    now = now_ts if now_ts is not None else time.time()
    projects_root = PROJECTS_DIR.resolve()
    try:
        src_resolved_lower = str(src.resolve()).lower()
    except Exception:
        src_resolved_lower = str(src).lower()

    candidates: list[Path] = [src.with_name(f"{src.stem}{END_MESSAGE_BASE_BACKUP_SUFFIX}")]

    for pid in matched_projects:
        pdir = PROJECTS_DIR / pid
        candidates.append(pdir / "final" / f"{pid}{END_MESSAGE_BASE_BACKUP_SUFFIX}")
        pjson = pdir / "project.json"
        if pjson.is_file():
            try:
                data = json.loads(pjson.read_text(encoding="utf-8"))
                em_applied = ((data.get("outputs") or {}).get("end_message_applied") or {})
                bp = em_applied.get("base_backup_path") if isinstance(em_applied, dict) else None
                if bp:
                    candidates.append(Path(str(bp)))
            except Exception:
                pass
        try:
            for stale_join in src.parent.glob(f".em_join_{pid}_*.mp4"):
                if stale_join.is_file() and (now - stale_join.stat().st_mtime) >= 600.0:
                    candidates.append(stale_join)
        except OSError:
            pass

    seen_cands: set[str] = set()
    extra_freed = 0
    removed_paths: list[str] = []

    for cand in candidates:
        try:
            if not cand.is_file():
                continue
            cand_resolved = cand.resolve()
            cand_key = str(cand_resolved).lower()
            if cand_key == src_resolved_lower or cand_key in seen_cands:
                continue
            cand_resolved.relative_to(projects_root)
            seen_cands.add(cand_key)
            cand_size = cand_resolved.stat().st_size
            _unlink_with_retry(cand_resolved, attempts=2, delay_s=0.1)
            extra_freed += cand_size
            removed_paths.append(str(cand_resolved))
        except Exception as exc:
            log.debug("Could not clean companion artifact %s: %s", cand, exc)

    return extra_freed, removed_paths


def _scan_local_videos(
    projects_idx: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    def _add(rec: Optional[dict[str, Any]]) -> None:
        if not rec:
            return
        key = rec["abs_path"].lower()
        if key in seen_paths:
            return
        seen_paths.add(key)
        items.append(rec)

    # 1. Projects
    if PROJECTS_DIR.exists():
        projects_root = PROJECTS_DIR.resolve()
        for pid, meta in projects_idx.items():
            pdir = meta["dir"]
            # a. <pdir>/final/*
            final_dir = pdir / "final"
            if final_dir.is_dir():
                try:
                    with os.scandir(final_dir) as it:
                        for entry in it:
                            if entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in VIDEO_EXTENSIONS:
                                src_type, src_label = _classify_final_dir_video(entry.name)
                                _add(
                                    _make_video_record(
                                        scope="project",
                                        root=projects_root,
                                        file_path=Path(entry.path),
                                        source_type=src_type,
                                        source_label=src_label,
                                        project_meta=meta,
                                    )
                                )
                except Exception:
                    pass

            # b. <pdir>/* root videos
            try:
                with os.scandir(pdir) as it:
                    for entry in it:
                        if entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in VIDEO_EXTENSIONS:
                            label = "Project Source" if entry.name.lower() == "source.mp4" else "Project Video"
                            _add(
                                _make_video_record(
                                    scope="project",
                                    root=projects_root,
                                    file_path=Path(entry.path),
                                    source_type="project_video",
                                    source_label=label,
                                    project_meta=meta,
                                )
                            )
            except Exception:
                pass

            # c. <pdir>/reference_cut/*
            ref_cut_dir = pdir / "reference_cut"
            if ref_cut_dir.is_dir():
                try:
                    with os.scandir(ref_cut_dir) as it:
                        for entry in it:
                            if entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in VIDEO_EXTENSIONS:
                                _add(
                                    _make_video_record(
                                        scope="project",
                                        root=projects_root,
                                        file_path=Path(entry.path),
                                        source_type="project_video",
                                        source_label="Project Cut",
                                        project_meta=meta,
                                    )
                                )
                except Exception:
                    pass

            # d. Fallback if outputs["final"] points to a local file inside pdir not yet included
            final_val = (meta.get("outputs") or {}).get("final")
            if final_val:
                cand = Path(final_val) if Path(final_val).is_absolute() else (pdir / final_val)
                try:
                    cand_resolved = cand.resolve()
                    if cand_resolved.is_file() and cand_resolved.suffix.lower() in VIDEO_EXTENSIONS:
                        cand_resolved.relative_to(pdir.resolve())
                        _add(
                            _make_video_record(
                                scope="project",
                                root=projects_root,
                                file_path=cand_resolved,
                                source_type="project_final",
                                source_label="Project Final",
                                project_meta=meta,
                            )
                        )
                except Exception:
                    pass

        # e. Video Summary Studio outputs (projects/video_summary_studio/*/summary.mp4)
        vs_dir = PROJECTS_DIR / "video_summary_studio"
        if vs_dir.is_dir():
            try:
                with os.scandir(vs_dir) as it:
                    for entry in it:
                        if not entry.is_dir(follow_symlinks=False):
                            continue
                        summary_mp4 = Path(entry.path) / "summary.mp4"
                        if summary_mp4.is_file():
                            state_json = Path(entry.path) / "state.json"
                            vs_title = entry.name
                            if state_json.is_file():
                                try:
                                    st_data = json.loads(state_json.read_text(encoding="utf-8"))
                                    vs_title = st_data.get("credit") or entry.name
                                except Exception:
                                    pass
                            _add(
                                _make_video_record(
                                    scope="project",
                                    root=projects_root,
                                    file_path=summary_mp4,
                                    source_type="project_final",
                                    source_label="Video Summary",
                                    project_meta={"id": None, "title": f"Summary: {vs_title}", "youtube_url": None, "thumbnail_url": None},
                                )
                            )
            except Exception:
                pass

    # 2. Remotion output renders (remotion-video/out and remotion-video/out/renders)
    if REMOTION_OUT_DIR.exists():
        remotion_root = REMOTION_OUT_DIR.resolve()
        scan_dirs = [remotion_root]
        renders_dir = remotion_root / "renders"
        if renders_dir.is_dir():
            scan_dirs.append(renders_dir)

        for rdir in scan_dirs:
            try:
                with os.scandir(rdir) as it:
                    for entry in it:
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        fpath = Path(entry.path)
                        if fpath.suffix.lower() not in VIDEO_EXTENSIONS:
                            continue
                        meta = projects_idx.get(fpath.stem)
                        thumb_url = None
                        for ext_thumb in (".jpg", ".png", ".webp"):
                            tcand = remotion_root / f"{fpath.stem}_thumb{ext_thumb}"
                            if tcand.is_file():
                                thumb_url = f"/remotion-out/{tcand.name}"
                                break
                        _add(
                            _make_video_record(
                                scope="remotion_out",
                                root=remotion_root,
                                file_path=fpath,
                                source_type="remotion_out",
                                source_label="Remotion Render",
                                project_meta=meta,
                                thumbnail_url=thumb_url,
                            )
                        )
            except Exception:
                pass

    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items


def _scan_external_videos(
    archive_dir: Path,
    projects_idx: dict[str, dict[str, Any]],
    ext_map: dict[str, str],
    include_subfolders: bool = False,
) -> tuple[list[dict[str, Any]], int, int]:
    """Scan external archive directory (shallow by default to keep HDD reads fast)."""
    items: list[dict[str, Any]] = []
    if not archive_dir.exists() or not archive_dir.is_dir():
        return items, 0, 0

    archive_root = archive_dir.resolve()
    total_count = 0
    total_bytes = 0

    def _handle_file(fpath: Path) -> None:
        nonlocal total_count, total_bytes
        if fpath.suffix.lower() not in VIDEO_EXTENSIONS:
            return
        try:
            resolved_lower = str(fpath.resolve()).lower()
        except Exception:
            return
        pid = ext_map.get(resolved_lower)
        meta = projects_idx.get(pid) if pid else projects_idx.get(fpath.stem)
        rec = _make_video_record(
            scope="external",
            root=archive_root,
            file_path=fpath,
            source_type="external_archive",
            source_label="D: Archive",
            project_meta=meta,
            is_external=True,
        )
        if rec:
            total_count += 1
            total_bytes += rec["size_bytes"]
            items.append(rec)

    try:
        with os.scandir(archive_root) as it:
            for entry in it:
                if entry.is_file(follow_symlinks=False):
                    _handle_file(Path(entry.path))
                elif include_subfolders and entry.is_dir(follow_symlinks=False):
                    try:
                        with os.scandir(entry.path) as sub_it:
                            for sub_entry in sub_it:
                                if sub_entry.is_file(follow_symlinks=False):
                                    _handle_file(Path(sub_entry.path))
                    except Exception:
                        pass
    except Exception as exc:
        log.warning("Failed to scan archive folder %s: %s", archive_root, exc)

    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items, total_count, total_bytes


def _fast_external_stats(archive_dir: Path) -> tuple[int, int]:
    """Fast top-level video count and byte size for external archive summary card."""
    if not archive_dir.exists() or not archive_dir.is_dir():
        return 0, 0
    count = 0
    total_bytes = 0
    try:
        with os.scandir(archive_dir) as it:
            for entry in it:
                if entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in VIDEO_EXTENSIONS:
                    try:
                        total_bytes += entry.stat(follow_symlinks=False).st_size
                        count += 1
                    except Exception:
                        pass
    except Exception:
        pass
    return count, total_bytes


def _disk_stats(target_path: Path) -> dict[str, Any]:
    """Return disk usage stats for target_path or its drive anchor."""
    probe = target_path
    if not probe.exists():
        anchor = Path(probe.anchor) if probe.anchor else probe
        probe = anchor if anchor.exists() else probe
    drive_label = probe.drive or probe.anchor or str(target_path)
    try:
        usage = shutil.disk_usage(probe)
        total_gb = round(usage.total / (1024 ** 3), 2)
        used_gb = round(usage.used / (1024 ** 3), 2)
        free_gb = round(usage.free / (1024 ** 3), 2)
        used_pct = round((usage.used / usage.total) * 100, 1) if usage.total else 0.0
        return {
            "drive": drive_label,
            "drive_available": True,
            "exists": target_path.exists(),
            "total_gb": total_gb,
            "used_gb": used_gb,
            "free_gb": free_gb,
            "used_pct": used_pct,
        }
    except Exception:
        return {
            "drive": drive_label,
            "drive_available": False,
            "exists": False,
            "total_gb": 0.0,
            "used_gb": 0.0,
            "free_gb": 0.0,
            "used_pct": 0.0,
        }


def _unlink_with_retry(target: Path, attempts: int = 4, delay_s: float = 0.25) -> None:
    """Attempt to remove a file on Windows with brief retries for transient handle release."""
    last_err: Optional[Exception] = None
    for idx in range(attempts):
        try:
            gc.collect()
            if target.exists():
                try:
                    os.chmod(target, stat.S_IWRITE)
                except Exception:
                    pass
                target.unlink()
            if not target.exists():
                return
        except Exception as exc:
            last_err = exc
            if idx < attempts - 1:
                time.sleep(delay_s)
    if last_err:
        raise last_err


def _build_project_path_map() -> dict[str, list[str]]:
    """Map resolved lowercase output video paths to matching project IDs once per batch."""
    path_map: dict[str, list[str]] = {}
    if not PROJECTS_DIR.exists():
        return path_map

    try:
        with os.scandir(PROJECTS_DIR) as it:
            for entry in it:
                if not entry.is_dir(follow_symlinks=False):
                    continue
                pid = entry.name
                if pid.startswith(".") or pid == "video_summary_studio":
                    continue
                pjson = Path(entry.path) / "project.json"
                if not pjson.is_file():
                    continue
                try:
                    data = json.loads(pjson.read_text(encoding="utf-8"))
                    outputs = data.get("outputs") or {}
                    for key in ("final", "external_archive_path", "final_source_location"):
                        val = outputs.get(key)
                        if not val:
                            continue
                        cand = Path(val) if Path(val).is_absolute() else (Path(entry.path) / val)
                        try:
                            resolved_key = str(cand.resolve()).lower()
                        except Exception:
                            resolved_key = str(cand).lower()
                        bucket = path_map.setdefault(resolved_key, [])
                        if pid not in bucket:
                            bucket.append(pid)
                except Exception:
                    pass
    except Exception:
        pass

    return path_map


def _find_matching_projects(
    src: Path,
    scope: str,
    rel_path: str,
    project_path_map: Optional[dict[str, list[str]]] = None,
) -> list[str]:
    """Identify project IDs whose metadata points to src or whose folder contains src."""
    matched: list[str] = []
    if scope == "project":
        first = rel_path.replace("\\", "/").split("/", 1)[0]
        if first and first != "video_summary_studio" and (PROJECTS_DIR / first / "project.json").is_file():
            matched.append(first)

    if not PROJECTS_DIR.exists():
        return matched

    try:
        src_resolved = str(src.resolve()).lower()
    except Exception:
        src_resolved = str(src).lower()

    path_map = project_path_map if project_path_map is not None else _build_project_path_map()
    for pid in path_map.get(src_resolved, ()):
        if pid not in matched:
            matched.append(pid)

    return matched


def _update_project_on_move(pid: str, src: Path, dest_file: Path, *, cleared_backup: bool = False) -> None:
    try:
        proj = Project(pid)
        outputs = proj.data.outputs or {}
        dest_str = str(dest_file.resolve())
        try:
            src_resolved = str(src.resolve()).lower()
        except Exception:
            src_resolved = str(src).lower()

        final_val = outputs.get("final")
        final_matches_src = False
        if final_val:
            cand = Path(final_val) if Path(final_val).is_absolute() else proj.path(final_val)
            try:
                final_matches_src = str(cand.resolve()).lower() == src_resolved
            except Exception:
                pass

        is_final_dir_video = src.parent.name.lower() == "final"
        outputs["external_archive_path"] = dest_str
        outputs["archived_to_external"] = True
        if final_matches_src or is_final_dir_video or not final_val:
            outputs["final"] = dest_str
            outputs["final_source_location"] = dest_str
        if cleared_backup and isinstance(outputs.get("end_message_applied"), dict):
            outputs["end_message_applied"].pop("base_backup_path", None)

        proj.data.outputs = outputs
        proj.save()
    except Exception as exc:
        log.warning("Could not update project %s metadata after move: %s", pid, exc)


def _update_project_on_delete(pid: str, src: Path) -> None:
    try:
        proj = Project(pid)
        outputs = proj.data.outputs or {}
        try:
            src_resolved = str(src.resolve()).lower()
        except Exception:
            src_resolved = str(src).lower()

        changed = False
        ext_val = outputs.get("external_archive_path")
        if ext_val:
            try:
                if str(Path(ext_val).resolve()).lower() == src_resolved:
                    outputs.pop("external_archive_path", None)
                    outputs["archived_to_external"] = False
                    changed = True
            except Exception:
                pass

        final_val = outputs.get("final")
        if final_val:
            cand = Path(final_val) if Path(final_val).is_absolute() else proj.path(final_val)
            try:
                if str(cand.resolve()).lower() == src_resolved:
                    rem_ext = outputs.get("external_archive_path")
                    if rem_ext and Path(rem_ext).is_file():
                        outputs["final"] = str(Path(rem_ext).resolve())
                        outputs["final_source_location"] = outputs["final"]
                    else:
                        outputs.pop("final", None)
                        outputs.pop("final_source_location", None)
                    changed = True
            except Exception:
                pass

        if changed:
            proj.data.outputs = outputs
            proj.save()
    except Exception as exc:
        log.warning("Could not update project %s metadata after delete: %s", pid, exc)


@router.get("/videos")
def list_storage_videos(
    location: Literal["local", "external", "all"] = Query("local"),
    include_external_subfolders: bool = Query(False),
    dest_dir: Optional[str] = Query(None),
):
    """List created local and/or external archived videos along with disk usage summary."""
    archive_dir = _validate_destination_dir(dest_dir)
    projects_idx, ext_map = _build_project_index()

    local_items = _scan_local_videos(projects_idx)
    local_count = len(local_items)
    local_total_bytes = sum(item["size_bytes"] for item in local_items)

    if location in ("external", "all"):
        external_items, ext_count, ext_bytes = _scan_external_videos(
            archive_dir,
            projects_idx,
            ext_map,
            include_subfolders=include_external_subfolders,
        )
    else:
        external_items = []
        ext_count, ext_bytes = _fast_external_stats(archive_dir)

    if location == "local":
        videos = local_items
    elif location == "external":
        videos = external_items
    else:
        seen = {item["abs_path"].lower() for item in local_items}
        merged = list(local_items)
        for item in external_items:
            if item["abs_path"].lower() not in seen:
                merged.append(item)
        merged.sort(key=lambda item: item["mtime"], reverse=True)
        videos = merged

    local_disk = _disk_stats(PROJECTS_DIR)
    ext_disk = _disk_stats(archive_dir)

    summary = {
        "local_drive": local_disk,
        "external_drive": ext_disk,
        "local_count": local_count,
        "local_total_bytes": local_total_bytes,
        "local_total_mb": round(local_total_bytes / (1024 * 1024), 2),
        "external_count": ext_count,
        "external_total_bytes": ext_bytes,
        "external_total_mb": round(ext_bytes / (1024 * 1024), 2),
    }

    return {
        "videos": videos,
        "summary": summary,
        "destination_dir": str(archive_dir),
    }


@router.get("/stream/{item_id}")
def stream_storage_video(item_id: str, dest_dir: Optional[str] = Query(None)):
    """Stream any managed video item safely by encoded ID."""
    _, _, target = _resolve_item(item_id, dest_dir=dest_dir)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Video file not found")
    media_type = VIDEO_MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
    return FileResponse(target, media_type=media_type, headers=_NO_CACHE_HEADERS)


@router.post("/move")
def move_storage_videos(req: StorageMoveRequest):
    """Move selected videos to D:\\youtube channel video (or validated custom destination)."""
    if not req.ids:
        raise HTTPException(status_code=400, detail="Select at least one video to move.")

    dest_path = _validate_destination_dir(req.dest_dir)
    try:
        dest_path.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Destination folder '{dest_path}' is unavailable or not writable: {exc}",
        ) from exc

    results: list[dict[str, Any]] = []
    moved_count = 0
    skipped_count = 0
    error_count = 0
    freed_bytes = 0

    for item_id in req.ids:
        try:
            scope, _, src = _resolve_item(item_id, dest_dir=req.dest_dir)
        except HTTPException as exc:
            error_count += 1
            results.append({"id": item_id, "status": "error", "message": str(exc.detail)})
            continue

        if not src.exists() or not src.is_file():
            error_count += 1
            results.append({"id": item_id, "filename": src.name, "status": "error", "message": "Source file not found"})
            continue

        if src.parent.resolve() == dest_path.resolve():
            skipped_count += 1
            results.append({
                "id": item_id,
                "filename": src.name,
                "status": "skipped",
                "message": "Already in destination folder",
                "dest_path": str(src.resolve()),
            })
            continue

        if scope == "project" and src.parent.name.lower() == "final" and _classify_final_dir_video(src.name)[0] == "project_backup":
            skipped_count += 1
            results.append({
                "id": item_id,
                "filename": src.name,
                "status": "skipped",
                "message": "Internal backup/temp files should be deleted rather than archived",
            })
            continue

        dest_file = dest_path / src.name
        src_size = src.stat().st_size
        rel_path = _decode_item_id(item_id)[1]
        matched_projects = _find_matching_projects(src, scope, rel_path)

        if dest_file.exists() and _files_have_same_content(src, dest_file):
            extra_freed = 0
            removed_backups: list[str] = []
            try:
                _unlink_with_retry(src)
                extra_freed, removed_backups = _cleanup_companion_final_artifacts(src, matched_projects)
                for pid in matched_projects:
                    _update_project_on_move(pid, src, dest_file, cleared_backup=bool(removed_backups))
                moved_count += 1
                freed_bytes += src_size + extra_freed
                entry_res: dict[str, Any] = {
                    "id": item_id,
                    "filename": src.name,
                    "status": "moved",
                    "deduplicated": True,
                    "dest_path": str(dest_file.resolve()),
                    "freed_bytes": src_size + extra_freed,
                    "message": "Identical copy already existed in destination; removed local copy",
                }
                if removed_backups:
                    entry_res["cleaned_backups"] = removed_backups
                results.append(entry_res)
            except Exception as exc:
                for pid in matched_projects:
                    _update_project_on_move(pid, src, dest_file)
                moved_count += 1
                results.append({
                    "id": item_id,
                    "filename": src.name,
                    "status": "copied_local_locked",
                    "deduplicated": True,
                    "dest_path": str(dest_file.resolve()),
                    "freed_bytes": 0,
                    "message": f"Identical copy already existed in destination, but local file is locked by another process: {exc}",
                })
            continue

        if dest_file.exists():
            ts = int(time.time())
            dest_file = dest_path / f"{src.stem}_{ts}{src.suffix}"
            counter = 1
            while dest_file.exists():
                dest_file = dest_path / f"{src.stem}_{ts}_{counter}{src.suffix}"
                counter += 1

        try:
            shutil.copy2(str(src), str(dest_file))
            if not dest_file.exists() or dest_file.stat().st_size != src_size:
                raise RuntimeError("Copied file size verification failed")
        except Exception as exc:
            error_count += 1
            results.append({"id": item_id, "filename": src.name, "status": "error", "message": f"Copy failed: {exc}"})
            continue

        try:
            _unlink_with_retry(src)
            extra_freed, removed_backups = _cleanup_companion_final_artifacts(src, matched_projects)
            for pid in matched_projects:
                _update_project_on_move(pid, src, dest_file, cleared_backup=bool(removed_backups))
            moved_count += 1
            freed_bytes += src_size + extra_freed
            entry_res = {
                "id": item_id,
                "filename": src.name,
                "status": "moved",
                "dest_path": str(dest_file.resolve()),
                "freed_bytes": src_size + extra_freed,
            }
            if removed_backups:
                entry_res["cleaned_backups"] = removed_backups
            results.append(entry_res)
        except Exception as exc:
            for pid in matched_projects:
                _update_project_on_move(pid, src, dest_file)
            moved_count += 1
            results.append({
                "id": item_id,
                "filename": src.name,
                "status": "copied_local_locked",
                "dest_path": str(dest_file.resolve()),
                "freed_bytes": 0,
                "message": f"Copied to destination, but local file is locked by another process: {exc}",
            })

    overall = "ok" if error_count == 0 else ("partial" if (moved_count + skipped_count) > 0 else "error")
    return {
        "status": overall,
        "moved_count": moved_count,
        "skipped_count": skipped_count,
        "error_count": error_count,
        "freed_bytes": freed_bytes,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
        "destination_dir": str(dest_path),
        "results": results,
    }


def _decide_unneeded_videos(
    local_items: list[dict[str, Any]],
    external_items: list[dict[str, Any]],
    projects_idx: dict[str, dict[str, Any]],
    *,
    allowed_ids: Optional[set[str]] = None,
    stale_days: int = 30,
    published_days: int = 14,
    now_ts: Optional[float] = None,
) -> dict[str, dict[str, str]]:
    """Evaluate local videos and return id -> recommendation metadata for unneeded files."""
    now = now_ts if now_ts is not None else time.time()
    stale_cutoff = max(1, stale_days) * 86400
    published_cutoff = max(1, published_days) * 86400

    # External archive lookup by (lowercase filename, size_bytes) and lazy content signature by size
    ext_by_name_size: set[tuple[str, int]] = {
        (item["filename"].lower(), int(item["size_bytes"]))
        for item in external_items
    }
    ext_paths_lower: set[str] = {item["abs_path"].lower() for item in external_items}
    ext_by_size: dict[int, list[dict[str, Any]]] = {}
    for item in external_items:
        sz = int(item.get("size_bytes") or 0)
        if sz > 0:
            ext_by_size.setdefault(sz, []).append(item)
    ext_sigs_for_size: dict[int, set[tuple[int, str]]] = {}
    local_sig_cache: dict[str, Optional[tuple[int, str]]] = {}

    def _get_local_sig(item: dict[str, Any]) -> Optional[tuple[int, str]]:
        iid = item["id"]
        if iid not in local_sig_cache:
            local_sig_cache[iid] = _fast_file_signature(item["abs_path"], int(item.get("size_bytes") or 0))
        return local_sig_cache[iid]

    def _get_ext_sigs(size_bytes: int) -> set[tuple[int, str]]:
        if size_bytes not in ext_sigs_for_size:
            sigs: set[tuple[int, str]] = set()
            for eitem in ext_by_size.get(size_bytes, ()):
                esig = _fast_file_signature(eitem["abs_path"], size_bytes)
                if esig is not None:
                    sigs.add(esig)
            ext_sigs_for_size[size_bytes] = sigs
        return ext_sigs_for_size[size_bytes]

    # Determine which projects have a valid final, archived final, active backup, or published URL
    project_has_final: set[str] = set()
    project_archived: set[str] = set()
    project_published: set[str] = set()
    project_final_paths: set[str] = set()
    active_backup_paths: set[str] = set()

    for pid, meta in projects_idx.items():
        outputs = meta.get("outputs") or {}
        pdir = meta["dir"]
        final_val = outputs.get("final")
        if final_val:
            cand = Path(final_val) if Path(final_val).is_absolute() else (pdir / final_val)
            try:
                if cand.is_file():
                    project_has_final.add(pid)
                    project_final_paths.add(str(cand.resolve()).lower())
            except Exception:
                pass
        ext_val = outputs.get("external_archive_path")
        if ext_val:
            try:
                ext_p = Path(ext_val)
                if ext_p.is_file() or str(ext_p).lower() in ext_paths_lower:
                    project_archived.add(pid)
                    project_has_final.add(pid)
            except Exception:
                pass
        if outputs.get("youtube_url") or outputs.get("youtube_video_id"):
            project_published.add(pid)
            project_has_final.add(pid)
        em_applied = outputs.get("end_message_applied")
        if isinstance(em_applied, dict) and em_applied.get("base_backup_path"):
            try:
                active_backup_paths.add(str(Path(str(em_applied["base_backup_path"])).resolve()).lower())
            except Exception:
                active_backup_paths.add(str(em_applied["base_backup_path"]).lower())

    for item in local_items:
        if item.get("source_type") == "project_final" and item.get("project_id"):
            project_has_final.add(item["project_id"])

    # Detect exact duplicate local files by content signature (grouped by size first for speed)
    by_size_local: dict[int, list[dict[str, Any]]] = {}
    for item in local_items:
        sz = int(item.get("size_bytes") or 0)
        if sz <= 0:
            continue
        by_size_local.setdefault(sz, []).append(item)

    dup_groups: dict[Any, list[dict[str, Any]]] = {}
    archived_base_sigs: set[tuple[int, str]] = set()
    for sz, bucket in by_size_local.items():
        if len(bucket) < 2:
            continue
        for item in bucket:
            sig = _get_local_sig(item)
            key: Any = ("sig", sig) if sig is not None else ("name_size", item["filename"].lower(), sz)
            dup_groups.setdefault(key, []).append(item)
            if (
                sig is not None
                and item.get("source_type") == "project_backup"
                and item.get("project_id")
                and item["project_id"] in project_archived
            ):
                archived_base_sigs.add(sig)

    def _dup_keep_rank(x: dict[str, Any]) -> tuple[int, float]:
        stype = x.get("source_type") or ""
        if stype == "project_final" and x.get("project_id"):
            tier = 3
        elif stype == "project_final":
            tier = 2
        elif stype in {"remotion_out", "project_video"}:
            tier = 1
        else:
            tier = 0
        return (tier, float(x.get("mtime") or 0))

    duplicate_delete_ids: set[str] = set()
    for group in dup_groups.values():
        if len(group) < 2:
            continue
        ranked = sorted(group, key=_dup_keep_rank, reverse=True)
        for dup in ranked[1:]:
            duplicate_delete_ids.add(dup["id"])

    # Track newest mtime per project_id among remotion_out items to detect superseded renders
    newest_remotion_by_proj: dict[str, float] = {}
    for item in local_items:
        if item.get("source_type") == "remotion_out" and item.get("project_id"):
            pid = item["project_id"]
            mtime = float(item.get("mtime") or 0)
            if mtime > newest_remotion_by_proj.get(pid, -1.0):
                newest_remotion_by_proj[pid] = mtime

    recommendations: dict[str, dict[str, str]] = {}

    for item in local_items:
        item_id = item["id"]
        if allowed_ids is not None and item_id not in allowed_ids:
            continue
        if item.get("is_external"):
            continue

        pid = item.get("project_id")
        source_type = item.get("source_type") or ""
        source_label = item.get("source_label") or ""
        rel_path_lower = str(item.get("rel_path") or "").lower()
        abs_path_lower = str(item.get("abs_path") or "").lower()
        age_sec = max(0.0, now - float(item.get("mtime") or now))
        size_bytes = int(item.get("size_bytes") or 0)
        name_size = (item["filename"].lower(), size_bytes)

        # Rule 0a: Leftover hidden temp artifact inside final/ (protect recent <10m in-progress files)
        if source_type == "project_backup" and source_label == "Temp Artifact":
            if age_sec >= 600:
                recommendations[item_id] = {
                    "rule": "temp_artifact",
                    "confidence": "high",
                    "reason": "Leftover temp file",
                }
            continue

        # Rule 0b: Internal end-message backup inside final/
        if source_type == "project_backup" and source_label == "End-Msg Backup":
            if pid and pid in project_archived:
                recommendations[item_id] = {
                    "rule": "end_message_backup",
                    "confidence": "high",
                    "reason": "End-message backup (archived on D:)",
                }
            elif pid and pid in project_published and pid in project_has_final:
                recommendations[item_id] = {
                    "rule": "end_message_backup",
                    "confidence": "high",
                    "reason": "End-message backup (published)",
                }
            elif item_id in duplicate_delete_ids:
                recommendations[item_id] = {
                    "rule": "end_message_backup",
                    "confidence": "high",
                    "reason": "Duplicate end-message backup",
                }
            elif pid and pid in project_has_final and abs_path_lower not in active_backup_paths:
                recommendations[item_id] = {
                    "rule": "end_message_backup",
                    "confidence": "high",
                    "reason": "Unused end-message backup",
                }
            continue

        # Rule 1: Already archived on external drive (filename+size, project archived, content match, or matches archived base backup)
        sig_matches_external = False
        if size_bytes > 0 and (size_bytes in ext_by_size or archived_base_sigs):
            lsig = _get_local_sig(item)
            if lsig is not None:
                if lsig in archived_base_sigs:
                    sig_matches_external = True
                elif size_bytes in ext_by_size and lsig in _get_ext_sigs(size_bytes):
                    sig_matches_external = True

        if (
            name_size in ext_by_name_size
            or (pid and pid in project_archived and source_type == "project_final")
            or sig_matches_external
        ):
            recommendations[item_id] = {
                "rule": "already_archived",
                "confidence": "high",
                "reason": "Already archived on D:",
            }
            continue

        # Rule 2: Exact duplicate local copy (keep project final / newest)
        if item_id in duplicate_delete_ids:
            recommendations[item_id] = {
                "rule": "duplicate_local_copy",
                "confidence": "high",
                "reason": "Duplicate local copy",
            }
            continue

        # Rule 3: Intermediate source/cut/summary footage when project already has a final/published video
        is_intermediate = (
            source_type == "project_video"
            and (
                source_label in {"Project Cut", "Project Source"}
                or "/reference_cut/" in rel_path_lower
                or item["filename"].lower() in {"source.mp4", "summary.mp4"}
            )
        )
        if is_intermediate and pid and pid in project_has_final:
            recommendations[item_id] = {
                "rule": "intermediate_footage",
                "confidence": "high",
                "reason": "Intermediate footage (final exists)",
            }
            continue

        # Rule 4: Superseded or stale Remotion render
        if source_type == "remotion_out":
            in_renders_sub = rel_path_lower.startswith("renders/")
            has_newer_for_proj = (
                bool(pid)
                and (
                    pid in project_has_final
                    or float(item.get("mtime") or 0) < newest_remotion_by_proj.get(pid, 0.0)
                )
            )
            if in_renders_sub and (has_newer_for_proj or age_sec >= published_cutoff):
                recommendations[item_id] = {
                    "rule": "superseded_render",
                    "confidence": "high",
                    "reason": "Superseded Remotion render",
                }
                continue
            if has_newer_for_proj and abs_path_lower not in project_final_paths:
                recommendations[item_id] = {
                    "rule": "superseded_render",
                    "confidence": "medium",
                    "reason": "Superseded by project final",
                }
                continue
            if age_sec >= stale_cutoff and abs_path_lower not in project_final_paths:
                recommendations[item_id] = {
                    "rule": "stale_render",
                    "confidence": "medium",
                    "reason": f"Old unreferenced render ({stale_days}+ days)",
                }
                continue

        # Rule 5: Already published on YouTube and older than published_days
        if item.get("youtube_url") and age_sec >= published_cutoff:
            recommendations[item_id] = {
                "rule": "published_old",
                "confidence": "medium",
                "reason": f"Published on YouTube ({published_days}+ days old)",
            }
            continue

    return recommendations


@router.post("/recommend-cleanup")
def recommend_storage_cleanup(req: StorageRecommendCleanupRequest):
    """Automatically analyze videos and decide which local files are no longer needed."""
    archive_dir = _validate_destination_dir(req.dest_dir)
    projects_idx, ext_map = _build_project_index()
    local_items = _scan_local_videos(projects_idx)
    external_items, _, _ = _scan_external_videos(
        archive_dir,
        projects_idx,
        ext_map,
        include_subfolders=False,
    )

    allowed_ids = set(req.ids) if req.ids else None
    recommendations = _decide_unneeded_videos(
        local_items,
        external_items,
        projects_idx,
        allowed_ids=allowed_ids,
        stale_days=req.stale_days,
        published_days=req.published_days,
    )

    by_id = {item["id"]: item for item in local_items}
    recommended_ids = [item["id"] for item in local_items if item["id"] in recommendations]
    total_bytes = sum(int(by_id[i].get("size_bytes") or 0) for i in recommended_ids)

    by_rule: dict[str, int] = {}
    for rec in recommendations.values():
        rule = rec["rule"]
        by_rule[rule] = by_rule.get(rule, 0) + 1

    return {
        "status": "ok",
        "recommended_ids": recommended_ids,
        "recommendations": recommendations,
        "summary": {
            "total_recommended": len(recommended_ids),
            "total_bytes": total_bytes,
            "total_mb": round(total_bytes / (1024 * 1024), 2),
            "by_rule": by_rule,
        },
    }


@router.post("/delete")
def delete_storage_videos(req: StorageDeleteRequest):
    """Permanently delete selected created video files and clear stale project pointers."""
    unique_ids: list[str] = []
    seen_ids: set[str] = set()
    for raw_id in req.ids or []:
        if raw_id and raw_id not in seen_ids:
            seen_ids.add(raw_id)
            unique_ids.append(raw_id)

    if not unique_ids:
        raise HTTPException(status_code=400, detail="Select at least one video to delete.")

    project_path_map = _build_project_path_map()
    results: list[dict[str, Any]] = []
    deleted_ids: list[str] = []
    failed_ids: list[str] = []
    deleted_count = 0
    error_count = 0
    freed_bytes = 0

    for item_id in unique_ids:
        try:
            scope, _, src = _resolve_item(item_id, dest_dir=req.dest_dir)
        except HTTPException as exc:
            error_count += 1
            failed_ids.append(item_id)
            results.append({"id": item_id, "status": "error", "message": str(exc.detail)})
            continue

        if not src.exists() or not src.is_file():
            error_count += 1
            failed_ids.append(item_id)
            results.append({"id": item_id, "filename": src.name, "status": "error", "message": "File not found"})
            continue

        src_size = src.stat().st_size
        rel_path = _decode_item_id(item_id)[1]
        matched_projects = _find_matching_projects(
            src,
            scope,
            rel_path,
            project_path_map=project_path_map,
        )

        try:
            _unlink_with_retry(src)
        except Exception as exc:
            error_count += 1
            failed_ids.append(item_id)
            results.append({"id": item_id, "filename": src.name, "status": "error", "message": f"Delete failed: {exc}"})
            continue

        for pid in matched_projects:
            _update_project_on_delete(pid, src)

        deleted_count += 1
        deleted_ids.append(item_id)
        freed_bytes += src_size
        results.append({
            "id": item_id,
            "filename": src.name,
            "status": "deleted",
            "freed_bytes": src_size,
        })

    overall = "ok" if error_count == 0 else ("partial" if deleted_count > 0 else "error")
    return {
        "status": overall,
        "requested_count": len(unique_ids),
        "deleted_count": deleted_count,
        "error_count": error_count,
        "deleted_ids": deleted_ids,
        "failed_ids": failed_ids,
        "freed_bytes": freed_bytes,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
        "results": results,
    }


@router.post("/open-folder")
def open_storage_folder(req: StorageOpenFolderRequest):
    """Open the file's folder (selecting the file on Windows) or destination directory."""
    target_file: Optional[Path] = None
    target_dir: Path

    if req.path_kind == "item" and req.item_id:
        _, _, target = _resolve_item(req.item_id, dest_dir=req.dest_dir)
        if target.exists() and target.is_file():
            target_file = target.resolve()
            target_dir = target_file.parent
        else:
            target_dir = target.parent.resolve()
    elif req.path_kind == "projects":
        target_dir = PROJECTS_DIR.resolve()
    elif req.path_kind == "remotion_out":
        target_dir = REMOTION_OUT_DIR.resolve()
    else:
        target_dir = _validate_destination_dir(req.dest_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

    if not target_dir.exists():
        raise HTTPException(status_code=404, detail=f"Folder not found: {target_dir}")

    try:
        if sys.platform == "win32":
            opened = False
            if target_file and target_file.exists():
                try:
                    subprocess.Popen(f'explorer.exe /select,"{target_file}"')
                    opened = True
                except Exception:
                    opened = False
            if not opened:
                try:
                    if hasattr(os, "startfile"):
                        os.startfile(str(target_dir))
                    else:
                        subprocess.Popen(f'explorer.exe "{target_dir}"')
                except Exception:
                    subprocess.Popen(["explorer.exe", str(target_dir)])
        elif sys.platform == "darwin":
            if target_file and target_file.exists():
                subprocess.Popen(["open", "-R", str(target_file)])
            else:
                subprocess.Popen(["open", str(target_dir)])
        else:
            subprocess.Popen(["xdg-open", str(target_dir)])
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not open folder: {exc}") from exc

    return {"status": "ok", "folder_path": str(target_dir)}
