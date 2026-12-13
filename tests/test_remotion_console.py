"""Systematic regression & contract tests for the Remotion Studio Console."""
from __future__ import annotations

import inspect
import shutil

import pytest

import api_server
from api_routes import remotion_console as rc
from core.config import PROJECTS_DIR
from core.project_manager import Project
from providers.llm import LLMClient


def test_remotion_console_routes_mounted_on_app():
    paths = set(api_server.app.openapi()["paths"].keys())
    expected = {
        "/api/remotion-console/presets",
        "/api/remotion-console/analyze-reference",
        "/api/remotion-console/generate-script",
        "/api/remotion-console/generate-voice",
        "/api/remotion-console/register-sample-project",
        "/api/remotion-console/render",
        "/api/remotion-console/renders",
        "/api/remotion-console/jobs/{job_id}",
    }
    missing = expected - paths
    assert not missing, f"Missing remotion-console routes on api_server.app: {missing}"


def test_llm_client_json_contract_used():
    """Ensure remotion_console uses LLMClient (with .json) rather than raw build_provider."""
    src = inspect.getsource(rc)
    assert "build_provider(" not in src, "Use LLMClient(..., provider_override=...) instead of raw build_provider()"
    assert hasattr(LLMClient, "json"), "LLMClient must expose .json()"


def test_project_lifecycle_and_reload_contract():
    """Verify Project creation, reload via Project(pid), and YouTube output path convention."""
    src = inspect.getsource(rc)
    assert "Project.load(" not in src, "Project has no .load() classmethod; use Project(project_id)"

    proj = rc._create_or_update_workspace_project(
        title="Systematic Test Video",
        topic="Systematic Test Topic",
        voice_profile="voai_于廷",
        scenes=rc.SAMPLE_MILITARY_PROJECT["scenes"][:2],
    )
    try:
        reloaded = Project(proj.id)
        assert reloaded.data.title == "Systematic Test Video"
        assert reloaded.data.settings.get("project_mode") == "remotion"
        script_file = PROJECTS_DIR / proj.id / "script" / "script.txt"
        assert script_file.exists() and len(script_file.read_text(encoding="utf-8").strip()) > 10
    finally:
        shutil.rmtree(PROJECTS_DIR / proj.id, ignore_errors=True)


def test_subtitle_splitter_produces_ordered_nonempty_captions():
    subs = rc._split_subtitles(
        "這是第一句測試旁白。這是第二句測試旁白，包含數據與結論！",
        start_sec=1.0,
        speech_dur=6.0,
        fps=30,
    )
    assert len(subs) >= 1
    for s in subs:
        assert s["text"].strip()
        assert s["endFrame"] > s["startFrame"]


def test_presets_and_renders_endpoints_return_expected_shapes():
    presets = rc.get_console_presets()
    assert len(presets["style_presets"]) >= 4
    assert presets["default_llm"] == "gemini-4-neon"
    assert len(presets["sample_project"]["scenes"]) >= 5

    renders = rc.list_console_renders()
    assert "renders" in renders and isinstance(renders["renders"], list)


def test_frontend_console_preview_and_audio_safeguards():
    """Verify UI controller enforces video reload, auto-TTS before render, and global project sync."""
    from core.config import ROOT
    js = (ROOT / "ui" / "remotion_console.js").read_text(encoding="utf-8")
    assert "vid.load();" in js, "updateVideoPreview must call vid.load() when swapping video src"
    assert "state.voiceDirty" in js, "Console must track voiceDirty and auto-synthesize TTS before render"
    assert "window.loadProjects" in js, "Console must refresh global project list after render completes"
    assert "window.selectProject" in js, "Console must sync currentProjectId with global Preview tab"
    assert "avatarsData?.avatars" in js, "Console must support { avatars: [...] } response shape"


def test_backend_render_enforces_auto_voice_guard():
    """Verify backend /render automatically synthesizes narration+subtitles when omitted."""
    src = inspect.getsource(rc.start_console_render)
    assert "generate_console_voice(" in src, "start_console_render must auto-synthesize voiceover if narrationSrc/subtitles missing"


def test_avatar_resolution_by_slug_and_display_name():
    """Verify _resolve_avatar_dir matches both folder slug and display_name."""
    d_slug = rc._resolve_avatar_dir("colllege_girl")
    d_disp = rc._resolve_avatar_dir("女大生")
    assert d_slug is not None and d_slug.name == "colllege_girl"
    assert d_disp is not None and d_disp.name == "colllege_girl"


def test_lip_sync_and_fullscreen_to_pip_contracts():
    """Systematically verify Documentary lip-sync + fullscreen->PiP morph across backend, Remotion, and UI."""
    from core.config import ROOT

    backend_src = inspect.getsource(rc.start_console_render)
    assert "generate_talking_avatar(" in backend_src, "Backend must invoke Documentary Creator's generate_talking_avatar for lip sync"
    assert "avatar_intro_audio.wav" in backend_src, "Backend must slice exact opening narration audio for lip-synced kickoff"
    assert "fullscreen_to_pip" in backend_src

    remotion_src = (ROOT / "remotion-video" / "src" / "data-journalism" / "DataJournalismVideo.tsx").read_text(encoding="utf-8")
    assert '"fullscreen_to_pip"' in remotion_src
    assert "fullscreenSec" in remotion_src and "pipSec" in remotion_src
    assert "shrinkProgress" in remotion_src
    assert "lipSynced" in remotion_src

    html_src = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    js_src = (ROOT / "ui" / "remotion_console.js").read_text(encoding="utf-8")
    assert 'value="fullscreen_to_pip"' in html_src
    assert 'id="rc-avatar-fullscreen-sec"' in html_src
    assert 'id="rc-avatar-pip-sec"' in html_src
    assert "fullscreenSec" in js_src and "pipSec" in js_src


def test_avatar_voice_profile_auto_sync_contract():
    """Verify selecting an avatar auto-selects its bound TTS voice_profile (e.g. 女大生 -> voai_若帆)."""
    from core.config import ROOT
    from generators.avatar_generator import load_avatar

    av = load_avatar("colllege_girl")
    assert av.get("voice_profile") == "voai_若帆"

    js_src = (ROOT / "ui" / "remotion_console.js").read_text(encoding="utf-8")
    assert "syncAvatarVoiceProfile" in js_src
    assert "avatarObj.voice_profile" in js_src

    backend_src = inspect.getsource(rc.start_console_render)
    assert "effective_voice_profile" in backend_src


def test_thumbnail_scene_extraction_wired_in_render():
    """Verify Remotion Console renders extract scene PNGs for Thumbnail Editor & auto-select."""
    backend_src = inspect.getsource(rc.start_console_render)
    assert "_extract_scene_thumbnail_frames(" in backend_src





