"""Regression tests for quality review fixes across TTS, subtitles, chapter cards, prompts, and attributions."""
from types import SimpleNamespace

from agents.prompt_generator import compose
from core.models import Scene
from core.narration_text import normalize_spoken_narration, strip_narration_timing_headers
from core.taiwan_mandarin import normalize_to_taiwan_mandarin
from core.youtube_uploader import collect_project_asset_attributions
from generators.subtitle_generator import build_cues
from generators.voice_generator import prepare_text
from rendering.ken_burns import _wrap_phase_card_text
from rendering.transitions import Slot


def test_strip_act_milestone_headers_from_narration_and_tts():
    raw = "Act 1 Milestone 根據東京審判第381號證據，日本外務省記載此事。"
    assert strip_narration_timing_headers(raw) == "根據東京審判第381號證據，日本外務省記載此事。"
    assert "Act 1" not in normalize_spoken_narration(raw)
    assert "Milestone" not in prepare_text(raw)
    assert strip_narration_timing_headers("[00:00 - 00:35] Hook: Act 2 - 開場內容") == "開場內容"


def test_tts_and_subtitles_use_same_taiwan_mandarin_wording():
    raw = "這套以戰養戰的金融閉環，再交給里見甫負責分銷。"
    tts_text = prepare_text(raw)
    assert "金融完整體系" in tts_text
    assert "金融閉環" not in tts_text
    assert "里見甫" in tts_text
    assert "裡見甫" not in tts_text
    assert "里見甫" in normalize_to_taiwan_mandarin(raw)


def test_subtitles_split_on_clauses_without_splitting_numbers_or_leaking_act_tags():
    slot = Slot(scene_id=1, start=0.0, length=6.0, audio_start=0.0, audio_length=6.0, transition="cut", trans_dur=0.0)
    narration = "Act 1 Milestone 原本立院54席，1千箱伊朗生鴉片價值11萬3,900英鎊，這究竟是怎麼回事？"
    cues = build_cues([(narration, slot)], max_chars_per_line=14, max_lines=2, style="youtube_standard")
    full_text = " ".join(c.text for c in cues)
    assert "Act 1" not in full_text
    assert "Milestone" not in full_text
    assert "54" in full_text
    assert "3,900" in full_text
    assert "？" in full_text
    for cue in cues:
        for line in cue.text.splitlines():
            assert not line.endswith("5") or "54" in line


def test_phase_card_wrap_removes_trailing_pipe_separators():
    wrapped = _wrap_phase_card_text("紡織傾銷配額 | 170,000 英鎊 | 繫結日本國產棉布出口", width=1920, font_size=64)
    assert "|" not in wrapped
    assert wrapped.splitlines() == ["紡織傾銷配額", "170,000 英鎊", "繫結日本國產棉布出口"]


def test_cartoon_and_political_explainer_prompts_include_anti_text_constraint():
    parts = {"subject": "politicians discussing seats", "environment": "briefing room with map", "composition": "wide shot"}
    cartoon_style = {"key": "minimalist_explainer_cartoon", "style": "flat 2D cartoon", "lighting": "soft", "mood": "clear"}
    political_style = {"key": "taiwan_political_explainer", "style": "editorial caricature", "lighting": "stage", "mood": "dramatic"}
    for st in (cartoon_style, political_style):
        prompt = compose(parts, st, [], visual_type="image")
        assert "strictly no text" in prompt.lower()
        assert "no chinese characters" in prompt.lower()


def test_manual_or_gemini_generated_image_not_attributed_to_wikipedia(tmp_path):
    scene = Scene(
        scene_id=1,
        narration="Test",
        media_source="manual",
        image={
            "meta": {
                "provider": "manual",
                "title": "Gemini_Generated_Image_iuofv2iuofv2iuof.jpg",
                "author": "Wikipedia Contributors",
                "url": "https://upload.wikimedia.org/wikipedia/commons/f/fe/Eric_Chu.jpg",
            }
        },
    )
    mock_project = SimpleNamespace(
        active_scenes=lambda: [scene],
        path=lambda *parts: tmp_path.joinpath(*parts),
    )
    assert collect_project_asset_attributions(mock_project) == []


def test_quality_rating_clean_video_is_ready(tmp_path, monkeypatch):
    from core.video_quality_review import review_rendered_video

    (tmp_path / "final").mkdir()
    (tmp_path / "thumbnail").mkdir()
    (tmp_path / "subtitles").mkdir()
    mp4 = tmp_path / "final" / "proj1.mp4"
    mp4.write_bytes(b"fake-mp4")
    (tmp_path / "thumbnail" / "thumb.jpg").write_bytes(b"fake-jpg")
    (tmp_path / "subtitles" / "subtitles.srt").write_text(
        "1\n00:00:00,000 --> 00:00:04,000\n台灣選舉防弊機制設計非常嚴密\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "core.video_quality_review.probe",
        lambda _p: {
            "format": {"duration": "240.0"},
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080},
                {"codec_type": "audio", "channels": 2},
            ],
        },
    )
    monkeypatch.setattr(
        "core.video_quality_review.subprocess.run",
        lambda *a, **kw: SimpleNamespace(stderr="", stdout="", returncode=0),
    )
    monkeypatch.setattr("core.video_quality_review._audit_audio_loudness", lambda _p, _d: (-16.2, -1.5))

    saved = {}
    scenes = [Scene(scene_id=1, narration="台灣選舉防弊機制設計非常嚴密。", prompt="clean courtroom scene, strictly no text")]
    project = SimpleNamespace(
        id="proj1",
        data=SimpleNamespace(topic="台灣選舉防弊機制", title="5分鐘瞭解:台灣選舉防弊機制", outputs={"final": "final/proj1.mp4"}),
        settings={"video": {"language": "Traditional Chinese"}},
        active_scenes=lambda: scenes,
        path=lambda *parts: tmp_path.joinpath(*parts),
        write_json=lambda rel, data: saved.__setitem__(rel, data),
    )

    report = review_rendered_video(project, run_asr=False, run_llm=False, run_vision=False)
    assert report["overall_score"] >= 9.0
    assert report["verdict"] == "ready"
    assert report["grade"] == "A"
    assert "final/quality_review.json" in saved
    assert set(report["dimension_scores"].keys()) == {
        "script_quality", "audio_quality", "visual_quality", "subtitle_quality", "packaging_quality"
    }


def test_quality_rating_flags_editorial_leak_and_split_numbers_as_needs_rework(tmp_path, monkeypatch):
    from core.video_quality_review import review_rendered_video

    (tmp_path / "final").mkdir()
    (tmp_path / "subtitles").mkdir()
    (tmp_path / "final" / "proj2.mp4").write_bytes(b"fake-mp4")
    (tmp_path / "subtitles" / "subtitles.srt").write_text(
        "1\n00:00:01,000 --> 00:00:05,000\nAct 1 Milestone 原本立院5\n4席\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "core.video_quality_review.probe",
        lambda _p: {
            "format": {"duration": "240.0"},
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080},
                {"codec_type": "audio", "channels": 2},
            ],
        },
    )
    monkeypatch.setattr(
        "core.video_quality_review.subprocess.run",
        lambda *a, **kw: SimpleNamespace(stderr="", stdout="", returncode=0),
    )
    monkeypatch.setattr("core.video_quality_review._audit_audio_loudness", lambda _p, _d: (-16.0, -1.5))

    scenes = [Scene(scene_id=1, narration="Act 1 Milestone 這套金融閉環很驚人。", prompt="courtroom 台灣")]
    project = SimpleNamespace(
        id="proj2",
        data=SimpleNamespace(topic="歷史檔案", title="歷史檔案", outputs={"final": "final/proj2.mp4"}),
        settings={"video": {"language": "Traditional Chinese"}},
        active_scenes=lambda: scenes,
        path=lambda *parts: tmp_path.joinpath(*parts),
        write_json=lambda rel, data: None,
    )

    report = review_rendered_video(project, run_asr=False, run_llm=False, run_vision=False)
    assert report["verdict"] == "needs_rework"
    assert report["overall_score"] < 8.5
    assert any("Act/Milestone" in f["detail"] or "編輯／結構標籤" in f["title"] for f in report["findings"])
    assert len(report["top_fixes"]) >= 2


def test_audit_packaging_detects_output_thumbnail_and_persists_summary(tmp_path, monkeypatch):
    from core.video_quality_review import review_rendered_video

    (tmp_path / "final").mkdir()
    (tmp_path / "output").mkdir()
    (tmp_path / "subtitles").mkdir()
    (tmp_path / "final" / "proj3.mp4").write_bytes(b"fake-mp4")
    (tmp_path / "output" / "thumbnail.png").write_bytes(b"fake-png")
    (tmp_path / "subtitles" / "subtitles.srt").write_text(
        "1\n00:00:00,000 --> 00:00:04,000\n台灣沿海設施安全檢查報告。\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "core.video_quality_review.probe",
        lambda _p: {
            "format": {"duration": "240.0"},
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080},
                {"codec_type": "audio", "channels": 2},
            ],
        },
    )
    monkeypatch.setattr(
        "core.video_quality_review.subprocess.run",
        lambda *a, **kw: SimpleNamespace(stderr="", stdout="", returncode=0),
    )
    monkeypatch.setattr("core.video_quality_review._audit_audio_loudness", lambda _p, _d: (-16.5, -1.5))

    save_calls = []
    project = SimpleNamespace(
        id="proj3",
        data=SimpleNamespace(topic="海纜與通訊設施安全", title="海纜與通訊設施安全", outputs={"final": "final/proj3.mp4"}),
        settings={"video": {"language": "Traditional Chinese"}},
        active_scenes=lambda: [Scene(scene_id=1, narration="台灣沿海設施安全檢查報告。", prompt="coastal tower")],
        path=lambda *parts: tmp_path.joinpath(*parts),
        write_json=lambda rel, data: None,
        save=lambda: save_calls.append(True),
    )

    report = review_rendered_video(project, run_asr=False, run_llm=False, run_vision=False)
    assert report["dimension_scores"]["packaging_quality"]["score"] == 10.0
    assert "quality_review" in project.data.outputs
    assert project.data.outputs["quality_review"]["path"] == "final/quality_review.json"
    assert len(save_calls) == 1
