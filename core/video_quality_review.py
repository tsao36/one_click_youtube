"""Post-render technical, visual, and AI-assisted quality rating for project videos.

Produces a fair 0-10 multi-dimensional quality score, upload-readiness verdict
(ready / edit_recommended / needs_rework), and prioritized actionable fixes so
the creator can decide whether to edit before uploading to YouTube.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.ffmpeg import ffmpeg_bin, probe
from core.logging_setup import log
from core.narration_text import strip_narration_timing_headers
from core.taiwan_mandarin import audit_taiwan_mandarin, is_taiwan_mandarin, normalize_to_taiwan_mandarin
from providers.llm import LLMClient


_DIMENSION_WEIGHTS = {
    "script_quality": 0.25,
    "audio_quality": 0.25,
    "visual_quality": 0.25,
    "subtitle_quality": 0.15,
    "packaging_quality": 0.10,
}

_DIMENSION_LABELS = {
    "script_quality": "腳本與結構 (Script)",
    "audio_quality": "配音與音訊 (Audio)",
    "visual_quality": "畫面與視覺 (Visual)",
    "subtitle_quality": "字幕與易讀性 (Subtitles)",
    "packaging_quality": "包裝與上傳準備 (Packaging)",
}

_EDITORIAL_LEAK_RE = re.compile(
    r"(?i)\b(?:act|milestone|scene|chapter|beat)\s+\d+(?:\s+milestone)?\b|\[\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*\]"
)


def _clamp_score(val: float) -> float:
    return round(max(0.0, min(10.0, float(val))), 1)


def _score_to_grade(score: float) -> str:
    if score >= 8.8:
        return "A"
    if score >= 8.2:
        return "A-"
    if score >= 7.6:
        return "B+"
    if score >= 7.0:
        return "B"
    if score >= 6.4:
        return "C+"
    if score >= 5.5:
        return "C"
    return "D"


def _compute_verdict(overall_score: float, checks: list[dict[str, Any]], findings: list[dict[str, Any]]) -> tuple[str, str]:
    has_fail = any(c.get("status") == "fail" for c in checks)
    has_critical = any(str(f.get("severity") or "").lower() == "critical" for f in findings)
    has_warning = any(c.get("status") == "warning" for c in checks) or any(
        str(f.get("severity") or "").lower() == "warning" for f in findings
    )

    if has_fail or has_critical or overall_score < 6.0:
        return "needs_rework", "🔴 暫緩上傳：建議先修復重大問題 (Fix Critical Issues First)"
    if overall_score >= 8.0 and not has_warning:
        return "ready", "🟢 可直接上傳 (Ready to Upload)"
    if overall_score >= 8.0:
        return "ready", "🟢 可上傳（有少量可選微調）(Ready — Minor Polish Optional)"
    return "edit_recommended", "🟡 建議先微調再上傳 (Edit Recommended Before Upload)"


def _validate_review(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ValueError("Review must include a findings list")
    for item in data["findings"]:
        if not isinstance(item, dict) or not isinstance(item.get("title"), str):
            raise ValueError("Each finding must include a title")
        item.setdefault("severity", "info")
        item.setdefault("detail", "")
        item.setdefault("timestamp_seconds", None)
    return data


def _scene_start_seconds(scenes: list[Any]) -> dict[int, float]:
    """Estimate approximate start timestamp in seconds for each scene."""
    starts: dict[int, float] = {}
    t = 0.0
    for sc in scenes:
        starts[int(getattr(sc, "scene_id", 0))] = round(t, 1)
        dur = float(getattr(sc, "audio_duration", 0) or getattr(sc, "duration", 0) or 4.0)
        t += max(0.5, dur)
    return starts


def _audit_script_and_narration(project, scenes: list[Any], scene_starts: dict[int, float]) -> tuple[float, list[dict], list[dict]]:
    score = 10.0
    checks: list[dict] = []
    findings: list[dict] = []

    lang = (project.settings.get("video") or {}).get("language") or ""
    topic = getattr(project.data, "topic", "") or ""
    tw_mode = is_taiwan_mandarin(lang, topic)

    editorial_leaks: list[tuple[int, str]] = []
    mainland_terms: list[tuple[int, str]] = []
    empty_scenes: list[int] = []
    pipe_chapters: list[str] = []

    for sc in scenes:
        sid = int(getattr(sc, "scene_id", 0))
        nar = str(getattr(sc, "narration", "") or "").strip()
        if not nar:
            empty_scenes.append(sid)
            continue
        cleaned = strip_narration_timing_headers(nar)
        if cleaned != nar or _EDITORIAL_LEAK_RE.search(nar):
            editorial_leaks.append((sid, nar[:60]))
        if tw_mode:
            violations = audit_taiwan_mandarin(nar)
            if violations:
                terms = ", ".join(sorted({v["term"] for v in violations})[:3])
                mainland_terms.append((sid, terms))
        sec = str(getattr(sc, "section", "") or "")
        if "|" in sec or "｜" in sec:
            pipe_chapters.append(sec)

    if editorial_leaks:
        score -= min(4.0, 2.5 + 0.5 * (len(editorial_leaks) - 1))
        for sid, sample in editorial_leaks[:3]:
            findings.append({
                "title": f"Scene #{sid} 疑似外洩腳本結構標記",
                "severity": "critical",
                "detail": f"旁白內含有時間碼或 Act/Milestone 標籤：「{sample}」，可能會被配音直接唸出。",
                "timestamp_seconds": scene_starts.get(sid),
                "category": "script_quality",
            })
        checks.append({
            "title": "Editorial header leaks",
            "status": "fail",
            "detail": f"Detected {len(editorial_leaks)} scene(s) with timing or Act/Milestone tags in narration.",
        })
    else:
        checks.append({
            "title": "Editorial header leaks",
            "status": "pass",
            "detail": "No Act/Milestone or timing headers detected in narration.",
        })

    if mainland_terms:
        score -= min(2.0, 0.5 * len(mainland_terms))
        sample_str = "; ".join(f"Scene #{sid} ({terms})" for sid, terms in mainland_terms[:4])
        findings.append({
            "title": "旁白殘留非台灣用語（可能與字幕不一致）",
            "severity": "warning",
            "detail": f"偵測到 {len(mainland_terms)} 個場景含有需轉換用語：{sample_str}。",
            "timestamp_seconds": scene_starts.get(mainland_terms[0][0]),
            "category": "script_quality",
        })
        checks.append({
            "title": "Taiwan Mandarin consistency",
            "status": "warning",
            "detail": f"{len(mainland_terms)} scene(s) contain unconverted terms ({sample_str}).",
        })
    elif tw_mode:
        checks.append({
            "title": "Taiwan Mandarin consistency",
            "status": "pass",
            "detail": "Narration passes Taiwan Mandarin vocabulary audit.",
        })

    if empty_scenes:
        score -= min(2.0, 0.7 * len(empty_scenes))
        checks.append({
            "title": "Empty scene narrations",
            "status": "warning",
            "detail": f"Scenes {empty_scenes[:5]} have empty narration text.",
        })

    if pipe_chapters:
        score -= 0.5
        checks.append({
            "title": "Chapter title formatting",
            "status": "info",
            "detail": f"{len(pipe_chapters)} section title(s) contain '|' separators (will wrap into multiple lines).",
        })

    from core.growth_checklist import audit_analytical_neutrality
    neutrality = audit_analytical_neutrality(scenes, scene_starts=scene_starts)
    if neutrality["status"] == "warning":
        score -= min(1.5, 0.5 * len(neutrality["matches"]))
    checks.extend(neutrality["checks"])
    findings.extend(neutrality["findings"])

    from core.script_consistency import audit_project_script_consistency
    consistency = audit_project_script_consistency(project)
    if not consistency["passed"]:
        score -= 3.5
    checks.extend(consistency["checks"])
    findings.extend(consistency["findings"])

    return _clamp_score(score), checks, findings


def _audit_subtitles(project) -> tuple[float, list[dict], list[dict]]:
    score = 10.0
    checks: list[dict] = []
    findings: list[dict] = []

    sub_dir = project.path("subtitles")
    srt_files = sorted(sub_dir.glob("*.srt")) if sub_dir.exists() else []
    if not srt_files:
        checks.append({
            "title": "Subtitles file",
            "status": "info",
            "detail": "No .srt subtitle file found in project subtitles/ directory.",
        })
        return 8.0, checks, findings

    raw_srt = srt_files[0].read_text(encoding="utf-8", errors="replace")
    blocks = [b.strip() for b in re.split(r"\r?\n\r?\n+", raw_srt) if b.strip()]

    leaked_cues: list[tuple[float | None, str]] = []
    split_num_cues: list[tuple[float | None, str]] = []
    long_line_count = 0

    ts_re = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        m = ts_re.search(lines[1])
        ts_sec = (int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000.0) if m else None
        text_lines = lines[2:]
        joined = "\n".join(text_lines)
        if _EDITORIAL_LEAK_RE.search(joined):
            leaked_cues.append((ts_sec, joined[:60]))
        if re.search(r"\d\s*\n\s*\d", joined):
            split_num_cues.append((ts_sec, joined.replace("\n", " / ")))
        for ln in text_lines:
            if re.search(r"[\u4e00-\u9fff]", ln) and len(ln.strip()) > 26:
                long_line_count += 1

    if leaked_cues:
        score -= 3.0
        ts0, sample = leaked_cues[0]
        findings.append({
            "title": "字幕含有未清除的編輯／結構標籤",
            "severity": "critical",
            "detail": f"共 {len(leaked_cues)} 處字幕出現 Act/Milestone 或時間碼標記，例如：「{sample}」。",
            "timestamp_seconds": round(ts0, 1) if ts0 is not None else None,
            "category": "subtitle_quality",
        })
        checks.append({"title": "Subtitle tag hygiene", "status": "fail", "detail": f"{len(leaked_cues)} cue(s) contain leaked tags."})
    else:
        checks.append({"title": "Subtitle tag hygiene", "status": "pass", "detail": f"Scanned {len(blocks)} subtitle cue(s); no leaked tags."})

    if split_num_cues:
        score -= min(2.0, 0.8 * len(split_num_cues))
        ts0, sample = split_num_cues[0]
        findings.append({
            "title": "字幕換行切斷了阿拉伯數字",
            "severity": "warning",
            "detail": f"共 {len(split_num_cues)} 處數字被跨行切斷（如「{sample}」）。",
            "timestamp_seconds": round(ts0, 1) if ts0 is not None else None,
            "category": "subtitle_quality",
        })
        checks.append({"title": "Subtitle number wrapping", "status": "warning", "detail": f"{len(split_num_cues)} cue(s) split digits across lines."})
    else:
        checks.append({"title": "Subtitle number wrapping", "status": "pass", "detail": "No numbers split across subtitle lines."})

    if long_line_count > 3:
        score -= min(1.5, 0.2 * long_line_count)
        checks.append({"title": "Subtitle line length", "status": "warning", "detail": f"{long_line_count} CJK line(s) exceed 26 characters."})

    return _clamp_score(score), checks, findings


def _audit_audio_loudness(video_path: Path, duration: float) -> tuple[float | None, float | None]:
    """Run FFmpeg volumedetect to check mean loudness and peak clipping."""
    try:
        cmd = [ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(video_path), "-af", "volumedetect", "-f", "null", "-"]
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(90, int(duration * 2) if duration else 90),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        stderr = proc.stderr or ""
        m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
        m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr)
        return (float(m_mean.group(1)) if m_mean else None, float(m_max.group(1)) if m_max else None)
    except Exception:
        return None, None


def _review_sampled_frames_with_vision(video_path: Path, duration: float) -> list[dict[str, Any]]:
    """Sample 4 key frames from the rendered video and run a fast Gemini Vision check for garbled AI text / visual glitches.

    Returns a list of findings (empty if Gemini API key is unavailable or no visual defects are found).
    """
    api_key = os.environ.get("GEMINI_API_KEY") or ""
    if not api_key:
        try:
            from core.config import get_secret
            api_key = get_secret("gemini") or get_secret("GEMINI_API_KEY") or ""
        except Exception:
            api_key = ""
    if not api_key or duration < 5:
        return []

    ratios = (0.08, 0.20, 0.34, 0.48, 0.62, 0.76, 0.90) if duration >= 60 else (0.18, 0.40, 0.62, 0.84)
    sample_times = [round(duration * r, 1) for r in ratios]
    parts: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="vq-frames-") as td:
        for ts in sample_times:
            out_jpg = Path(td) / f"f_{ts}.jpg"
            try:
                subprocess.run(
                    [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-ss", str(ts),
                     "-i", str(video_path), "-frames:v", "1", "-q:v", "4", "-vf", "scale=960:-2", str(out_jpg)],
                    check=True, capture_output=True, timeout=30,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if out_jpg.is_file() and out_jpg.stat().st_size > 1000:
                    b64 = base64.b64encode(out_jpg.read_bytes()).decode("ascii")
                    parts.append({"text": f"[Frame at {ts}s]"})
                    parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
            except Exception:
                continue

    if len(parts) < 2:
        return []

    prompt = (
        "Inspect these sampled frames from a rendered YouTube video. "
        "Report ONLY concrete, clearly visible defects:\n"
        "1. Garbled/gibberish AI-generated text (malformed Chinese characters, misspelled English headings, or leaked image-generation prompt text on slides/charts).\n"
        "2. Subtitle collisions (e.g., burned-in captions overlapping a news lower-third ticker or UI element).\n"
        "3. Severe visual glitches (corrupted frames, blank black screens during narration, obvious broken anatomy).\n"
        "4. Overlay/pill/card text overflow or clipping (any badge, pill, callout box, or HUD label whose characters poke outside or cross its rounded border, or get clipped at frame edges).\n"
        "Do NOT complain about clean intentional subtitles or normal cartoon aesthetics. "
        "Return strict JSON: {\"findings\": [{\"title\": \"...\", \"severity\": \"critical|warning|info\", "
        "\"detail\": \"...\", \"timestamp_seconds\": 12.3}]}. Return empty list if clean."
    )
    parts.append({"text": prompt})

    try:
        import requests
        model = "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        resp = requests.post(
            url,
            json={
                "contents": [{"parts": parts}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
            },
            timeout=45,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = _validate_review(json.loads(raw_text))
        out = []
        for item in parsed.get("findings", []):
            item["category"] = "visual_quality"
            out.append(item)
        return out
    except Exception as exc:
        log.debug("Sampled-frame vision check skipped: %s", exc)
        return []


def _audit_visuals_and_prompts(project, scenes: list[Any], video_streams: list[dict],
                               scene_starts: dict[int, float], vision_findings: list[dict]) -> tuple[float, list[dict], list[dict]]:
    score = 10.0
    checks: list[dict] = []
    findings: list[dict] = list(vision_findings)

    if not video_streams:
        return 0.0, [{"title": "Video resolution", "status": "fail", "detail": "No video stream found."}], findings

    vs0 = video_streams[0]
    w = int(vs0.get("width") or 0)
    h = int(vs0.get("height") or 0)
    if min(w, h) < 720:
        score -= 2.0
        checks.append({"title": "Video resolution", "status": "warning", "detail": f"Low resolution detected: {w}x{h}."})
    else:
        checks.append({"title": "Video resolution", "status": "pass", "detail": f"Rendered at {w}x{h}."})

    # Check prompts for missing anti-text guard or CJK text that can trigger gibberish
    risky_prompts: list[int] = []
    for sc in scenes:
        prompt = str(getattr(sc, "prompt", "") or getattr(sc, "visual_prompt", "") or "")
        if prompt and re.search(r"[\u4e00-\u9fff]", prompt):
            risky_prompts.append(int(getattr(sc, "scene_id", 0)))
    if risky_prompts:
        score -= min(1.5, 0.4 * len(risky_prompts))
        checks.append({
            "title": "Image prompt text hygiene",
            "status": "warning",
            "detail": f"{len(risky_prompts)} scene prompt(s) contain CJK characters which may cause garbled text (Scenes {risky_prompts[:5]}).",
        })

    for vf in vision_findings:
        sev = str(vf.get("severity") or "info").lower()
        if sev == "critical":
            score -= 2.5
        elif sev == "warning":
            score -= 1.0
        else:
            score -= 0.2

    if vision_findings:
        checks.append({
            "title": "Visual frame inspection",
            "status": "fail" if any(f.get("severity") == "critical" for f in vision_findings) else "warning",
            "detail": f"Sampled frame inspection flagged {len(vision_findings)} visual issue(s).",
        })
    else:
        checks.append({
            "title": "Visual frame inspection",
            "status": "pass",
            "detail": "No obvious garbled text or visual corruption detected in sampled frames.",
        })

    return _clamp_score(score), checks, findings


def _audit_packaging(project) -> tuple[float, list[dict], list[dict]]:
    from core.growth_checklist import audit_mobile_thumbnail_readability, audit_mobile_title

    score = 10.0
    checks: list[dict] = []
    findings: list[dict] = []

    title = str(getattr(project.data, "title", "") or getattr(project.data, "topic", "") or "").strip()
    is_short = str((getattr(project.data, "settings", None) or {}).get("aspect_ratio") or "") == "9:16"
    if not title:
        score -= 2.0
        checks.append({"title": "Video title", "status": "warning", "detail": "Project title is empty."})
    elif len(title) > 100:
        score -= 1.0
        checks.append({"title": "Video title", "status": "warning", "detail": f"Title is {len(title)} chars (YouTube max is 100)."})
    else:
        mobile_t = audit_mobile_title(title, is_short=is_short)
        if mobile_t["will_truncate"]:
            score -= 0.8
            findings.append({
                "title": "手機端標題後半段會被截斷",
                "severity": "warning",
                "detail": mobile_t["message"],
                "timestamp_seconds": None,
                "category": "packaging_quality",
            })
        checks.append({
            "title": "Mobile title truncation check",
            "status": mobile_t["status"],
            "detail": mobile_t["message"],
        })

    thumb_rel = (project.data.outputs or {}).get("thumbnail")
    thumb_path: Path | None = None
    if thumb_rel and project.path(thumb_rel).is_file():
        thumb_path = project.path(thumb_rel)
    else:
        for candidate in ("output/thumbnail.png", "thumbnail.png", "thumbnail.jpg"):
            if project.path(candidate).is_file():
                thumb_path = project.path(candidate)
                break
        if thumb_path is None:
            thumb_dir = project.path("thumbnail")
            if thumb_dir.exists():
                found = sorted(list(thumb_dir.glob("*.png")) + list(thumb_dir.glob("*.jpg")))
                if found:
                    thumb_path = found[0]

    if thumb_path is None:
        score -= 2.5
        findings.append({
            "title": "尚未產生縮圖（Thumbnail）",
            "severity": "warning",
            "detail": "上傳前建議先生成並確認縮圖視覺與主標字體，並產出 A/B/C 三組測試縮圖。",
            "timestamp_seconds": None,
            "category": "packaging_quality",
        })
        checks.append({"title": "Thumbnail readiness", "status": "warning", "detail": "No rendered thumbnail image found."})
    else:
        checks.append({"title": "Thumbnail readiness", "status": "pass", "detail": f"Thumbnail file is present ({thumb_path.name})."})
        mob_thumb = audit_mobile_thumbnail_readability(
            thumb_path,
            thumbnail_config=project.data.settings.get("thumbnail_config"),
        )
        if mob_thumb["status"] in ("warning", "fail"):
            score -= 1.2 if mob_thumb["status"] == "warning" else 2.2
            findings.append({
                "title": "縮圖在手機手指大小（168×94）清晰度偏弱",
                "severity": "warning",
                "detail": mob_thumb["message"],
                "timestamp_seconds": None,
                "category": "packaging_quality",
            })
        checks.append({
            "title": "Mobile thumbnail readability (168×94)",
            "status": mob_thumb["status"],
            "detail": mob_thumb["message"],
        })

    from core.travel_epilogue import has_travel_epilogue_artifact, is_historical_battle_topic

    settings_obj = getattr(project.data, "settings", None) or {}
    raw_travel_cfg = settings_obj.get("travel_guide_epilogue_historical")
    if raw_travel_cfg is None:
        raw_travel_cfg = (settings_obj.get("animation") or {}).get("travel_guide_epilogue_historical", True)
    style_id = str(settings_obj.get("explainer_style") or (settings_obj.get("video") or {}).get("visual_style") or "")
    if (
        not is_short
        and bool(raw_travel_cfg)
        and is_historical_battle_topic(
            str(getattr(project.data, "topic", "") or ""),
            title=title,
            style_id=style_id,
            spec=settings_obj,
        )
    ):
        proj_dir = getattr(project, "dir", None) or getattr(project, "root", None)
        if proj_dir is not None:
            present, detail = has_travel_epilogue_artifact(proj_dir)
            if present:
                checks.append({
                    "title": "Historical battle travel guide epilogue",
                    "status": "pass",
                    "detail": detail,
                })
            else:
                score -= 1.0
                checks.append({
                    "title": "Historical battle travel guide epilogue",
                    "status": "warning",
                    "detail": detail,
                })
                findings.append({
                    "title": "歷史戰役片尾缺少「古戰場現代巡禮與交通指南」旅遊資訊尾聲",
                    "severity": "warning",
                    "detail": (
                        f"{detail} 請建立 travel_epilogue.json 並執行 "
                        "`python -m core.travel_epilogue --step all`（或設定 travel_guide_epilogue_historical: false 關閉）。"
                    ),
                    "timestamp_seconds": None,
                    "category": "packaging_quality",
                })

    return _clamp_score(score), checks, findings


def _build_top_fixes(checks: list[dict[str, Any]], findings: list[dict[str, Any]]) -> list[str]:
    severity_rank = {"critical": 0, "fail": 0, "warning": 1, "info": 2}
    items: list[tuple[int, str]] = []
    for f in findings:
        sev = str(f.get("severity") or "info").lower()
        if sev not in ("critical", "warning"):
            continue
        ts = f.get("timestamp_seconds")
        ts_prefix = f"[{float(ts):.1f}s] " if isinstance(ts, (int, float)) else ""
        items.append((severity_rank.get(sev, 2), f"{ts_prefix}{f.get('title')}: {f.get('detail', '')}".strip()))
    for c in checks:
        st = str(c.get("status") or "").lower()
        if st in ("fail", "warning"):
            items.append((severity_rank.get(st, 2), f"{c.get('title')}: {c.get('detail', '')}".strip()))
    items.sort(key=lambda x: x[0])
    seen: set[str] = set()
    out: list[str] = []
    for _, text in items:
        if text not in seen:
            seen.add(text)
            out.append(text)
        if len(out) >= 5:
            break
    return out


def review_rendered_video(
    project,
    *,
    run_asr: bool = True,
    run_llm: bool = True,
    run_vision: bool = True,
) -> dict[str, Any]:
    final_rel = (project.data.outputs or {}).get("final") or f"final/{project.id}.mp4"
    video_path = project.path(final_rel)
    if not video_path.is_file() and (project.data.outputs or {}).get("external_archive_path"):
        video_path = Path(project.data.outputs["external_archive_path"])
    if not video_path.is_file():
        raise FileNotFoundError("Rendered video file was not found")

    media = probe(video_path)
    streams = media.get("streams", [])
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    duration = float((media.get("format") or {}).get("duration") or 0)
    checks = [
        {"title": "Video stream", "status": "pass" if video_streams else "fail",
         "detail": f"{len(video_streams)} video stream(s) found."},
        {"title": "Audio stream", "status": "pass" if audio_streams else "fail",
         "detail": f"{len(audio_streams)} audio stream(s) found."},
    ]

    audio_score = 10.0 if audio_streams else 0.0
    silence_count = None
    mean_db, max_db = None, None
    if audio_streams and video_streams:
        cmd = [ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(video_path),
               "-af", "silencedetect=noise=-45dB:d=3", "-f", "null", "-"]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=max(120, int(duration * 2) if duration else 120),
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        log_text = proc.stderr or ""
        silence_count = len(re.findall(r"silence_start:", log_text))
        if silence_count:
            audio_score -= min(2.0, 0.6 * silence_count)
        checks.append({"title": "Prolonged silence", "status": "warning" if silence_count else "pass",
                       "detail": f"Detected {silence_count} silence interval(s) of at least 3 seconds; music-only sections may be intentional."})

        mean_db, max_db = _audit_audio_loudness(video_path, duration)
        if mean_db is not None:
            if max_db is not None and max_db >= -0.1:
                audio_score -= 1.0
                checks.append({"title": "Audio loudness", "status": "warning",
                               "detail": f"Mean {mean_db:.1f} dB, peak {max_db:.1f} dB (near clipping)."})
            elif mean_db < -20.0:
                audio_score -= 1.5
                checks.append({"title": "Audio loudness (mobile speaker check)", "status": "warning",
                               "detail": f"Mean {mean_db:.1f} dB（低於 -20 dB，手機外放可能太小聲，建議對齊 -14 LUFS）。"})
            else:
                checks.append({"title": "Audio loudness (mobile speaker check)", "status": "pass",
                               "detail": f"Mean {mean_db:.1f} dB, peak {max_db:.1f} dB（手機音量充足）." if max_db is not None else f"Mean {mean_db:.1f} dB."})

    scenes = [s for s in project.active_scenes()]
    scene_starts = _scene_start_seconds(scenes)
    expected_narration = "\n".join(f"Scene {s.scene_id}: {s.narration}" for s in scenes)
    transcript = ""
    transcript_note = "Speech transcription skipped."
    if run_asr and audio_streams:
        transcript_note = "Speech transcription unavailable; install/start the configured local CosyVoice Whisper service to check spoken words."
        try:
            with tempfile.TemporaryDirectory(prefix="video-quality-") as temp_dir:
                wav_path = Path(temp_dir) / "rendered_audio.wav"
                subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_path),
                                "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)],
                               check=True, capture_output=True, timeout=max(120, int(duration * 2) if duration else 120),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                from providers.tts import CosyVoiceTTS
                transcript = CosyVoiceTTS.transcribe(str(wav_path))
                transcript_note = "Rendered audio transcribed with the local CosyVoice Whisper service."
        except Exception as exc:
            transcript_note = f"Speech transcription unavailable: {str(exc)[:240]}"

    ai_findings: list[dict[str, Any]] = []
    model_used = ""
    if run_llm:
        try:
            provider = (project.settings.get("stage_models") or {}).get("script_review")
            client = LLMClient("script_review", provider_override=provider, project_id=project.id)
            model_used = getattr(client.provider, "model", "")
            ai = client.json(
                json.dumps({"topic": project.data.topic, "duration_seconds": duration,
                            "intended_narration": expected_narration[:18000],
                            "transcribed_rendered_audio": transcript[:18000],
                            "audio_transcription_status": transcript_note,
                            "audio_stream_count": len(audio_streams),
                            "narration_speaker_labels": sorted({str(getattr(s, "speaker", "") or "Narrator") for s in scenes}),
                            "audio_channels": [s.get("channels") for s in audio_streams]}, ensure_ascii=False),
                system=("You are reviewing a rendered video's speech using the intended narration and an ASR transcript. "
                        "The transcript is only a recognizer hypothesis, not ground truth for what was spoken. Compare the "
                        "pronunciation implied by each transcript phrase with the intended narration, not the Chinese "
                        "characters or spelling. Do not report a mismatch when the phrases are homophones or close enough "
                        "in pronunciation that the ASR could reasonably have chosen the other characters (for example, "
                        "韌性/任性, 新詩/新師, 財源/裁員, 期程/其成, or 健檢/漸減). Those are transcript spelling "
                        "differences, not evidence of an audio problem. Emit a warning only for a meaning-changing phrase "
                        "whose spoken sounds materially differ, such as 八年 versus 二年, or for a clear omission, addition, "
                        "repetition, or unintelligible section that the transcript supports. When uncertain whether a mismatch "
                        "is phonetic or ASR-only, omit it rather than warn. An empty findings array is appropriate when all "
                        "differences are homophones or otherwise unsupported. Give approximate timestamp_seconds for each "
                        "actionable finding. Do not invent visual or speaker-diarization observations; no video frames are "
                        "provided and the transcript is not speaker-labeled. Return JSON with findings: an array of {title, "
                        "severity (critical|warning|info), detail, timestamp_seconds (number or null)}. Also check whether "
                        "the narration speaker labels imply an unexpected speaker change, while clearly separating that "
                        "metadata check from identifying actual voices."),
                temperature=0.1, max_tokens=2500, validate=_validate_review,
            )
            for item in ai.get("findings", []):
                item.setdefault("category", "audio_quality")
                ai_findings.append(item)
        except Exception as exc:
            log.warning("LLM speech comparison skipped in quality review: %s", exc)

    for af in ai_findings:
        sev = str(af.get("severity") or "info").lower()
        if sev == "critical":
            audio_score -= 2.5
        elif sev == "warning":
            audio_score -= 0.8
    audio_score = _clamp_score(audio_score)

    speaker_labels = {str(getattr(s, "speaker", "") or "Narrator") for s in scenes}
    checks.append({"title": "Speaker labels", "status": "warning" if len(speaker_labels) > 1 else "info",
                   "detail": (f"Project metadata contains {len(speaker_labels)} speaker labels; actual voice count cannot be confirmed by this review." if len(speaker_labels) > 1 else
                              "Single narrator speaker label across active scenes.")})

    # Run deterministic & vision multi-dimensional audits
    script_score, script_checks, script_findings = _audit_script_and_narration(project, scenes, scene_starts)
    from core.growth_checklist import audit_first_30s_retention
    retention_30s_audit = audit_first_30s_retention(project, scenes=scenes)
    script_score = _clamp_score(script_score * 0.7 + float(retention_30s_audit.get("score", 10.0)) * 0.3)
    script_checks.extend(retention_30s_audit.get("checks") or [])
    script_findings.extend(retention_30s_audit.get("findings") or [])
    sub_score, sub_checks, sub_findings = _audit_subtitles(project)
    vision_findings = _review_sampled_frames_with_vision(video_path, duration) if run_vision else []
    visual_score, visual_checks, visual_findings = _audit_visuals_and_prompts(project, scenes, video_streams, scene_starts, vision_findings)

    # Automated portrait-phone viewport (390x220) frame legibility & subtitle-zone contrast check
    from core.growth_checklist import audit_mobile_frame_readability
    mobile_frame_audit = audit_mobile_frame_readability(
        video_path,
        duration,
        preview_out_path=project.path("final/mobile_preview_390w.png"),
    )
    visual_checks.append({
        "title": "Mobile viewport frame readability (390×220)",
        "status": mobile_frame_audit["status"],
        "detail": mobile_frame_audit["message"],
    })
    if mobile_frame_audit["status"] in ("warning", "fail"):
        visual_score = _clamp_score(visual_score - (1.0 if mobile_frame_audit["status"] == "warning" else 2.0))
        visual_findings.append({
            "title": "手機直握視窗（390×220）畫面或字幕清晰度偏弱",
            "severity": "warning",
            "detail": mobile_frame_audit["message"],
            "timestamp_seconds": None,
            "category": "visual_quality",
        })

    pack_score, pack_checks, pack_findings = _audit_packaging(project)

    checks.extend(script_checks)
    checks.extend(visual_checks)
    checks.extend(sub_checks)
    checks.extend(pack_checks)

    all_findings = [*script_findings, *ai_findings, *visual_findings, *sub_findings, *pack_findings]

    dimension_scores = {
        "script_quality": {"score": script_score, "label": _DIMENSION_LABELS["script_quality"]},
        "audio_quality": {"score": audio_score, "label": _DIMENSION_LABELS["audio_quality"]},
        "visual_quality": {"score": visual_score, "label": _DIMENSION_LABELS["visual_quality"]},
        "subtitle_quality": {"score": sub_score, "label": _DIMENSION_LABELS["subtitle_quality"]},
        "packaging_quality": {"score": pack_score, "label": _DIMENSION_LABELS["packaging_quality"]},
    }

    overall_score = _clamp_score(
        sum(dimension_scores[k]["score"] * w for k, w in _DIMENSION_WEIGHTS.items())
    )
    grade = _score_to_grade(overall_score)
    verdict, verdict_label = _compute_verdict(overall_score, checks, all_findings)
    top_fixes = _build_top_fixes(checks, all_findings)

    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "video_filename": video_path.name,
        "duration_seconds": round(duration, 2),
        "overall_score": overall_score,
        "grade": grade,
        "verdict": verdict,
        "verdict_label": verdict_label,
        "dimension_scores": dimension_scores,
        "top_fixes": top_fixes,
        "checks": checks,
        "findings": all_findings,
        "transcript": transcript,
        "transcript_status": transcript_note,
        "first_30s_retention_audit": retention_30s_audit,
        "suggested_manual_checks": [
            "【Check 1 手機實測】先設「不公開」上傳，用手機確認縮圖文字清晰、標題沒被截斷、音量夠大、開頭第一句抓得住自己。",
            "【Check 2 黃金第一小時】公開後立刻發「引導觀看下一支影片」的置頂留言，並守在留言區反問互動 1 小時。",
            "【Check 3 擴散衛生】嚴禁把連結丟進親友群組／個人臉書，只推給 YouTube 社群精準受眾。",
            "【Check 4–7 48h 紀律】前 48 小時別慌張改標題也絕不刪片重傳，唯一盯緊「前 30 秒續看率 ≥ 70%」。",
        ],
        "metadata": {
            "model": model_used,
            "duration_seconds": duration,
            "audio_stream_count": len(audio_streams),
            "video_stream_count": len(video_streams),
            "silence_intervals": silence_count,
            "mean_volume_db": mean_db,
            "max_volume_db": max_db,
        },
    }
    project.write_json("final/quality_review.json", report)
    if getattr(project.data, "outputs", None) is not None and isinstance(project.data.outputs, dict):
        project.data.outputs["quality_review"] = {
            "overall_score": report["overall_score"],
            "grade": report["grade"],
            "verdict": report["verdict"],
            "verdict_label": report["verdict_label"],
            "checked_at": report["checked_at"],
            "path": "final/quality_review.json",
        }
        save_fn = getattr(project, "save", None)
        if callable(save_fn):
            save_fn()
    return report
