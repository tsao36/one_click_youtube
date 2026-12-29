"""Tests for Documentary Creator zero-token Antigravity / Codex prompt handoff."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import api_server
from core import project_manager
from core.documentary_pipeline import DocumentaryPipeline
from core.models import Status
from core.prompt_handoff import (
    PROMPT_HANDOFF_PROVIDER,
    is_paid_llm_provider,
    is_prompt_handoff_provider,
)
from core.project_manager import Project


@pytest.fixture
def client_and_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(project_manager, "PROJECTS_DIR", tmp_path)
    monkeypatch.setattr(api_server, "PROJECTS_DIR", tmp_path)
    import api_routes.prompt_handoff as ph_routes
    monkeypatch.setattr(ph_routes, "PROJECTS_DIR", tmp_path)
    return TestClient(api_server.app), tmp_path


def _forbid_llm(*args, **kwargs):
    raise AssertionError("Paid/upstream LLMClient must NOT be called in prompt handoff mode!")


def test_provider_classification():
    assert is_prompt_handoff_provider("antigravity_codex") is True
    assert is_prompt_handoff_provider("Antigravity") is True
    assert is_prompt_handoff_provider("codex") is True
    assert is_prompt_handoff_provider("ollama") is False
    assert is_prompt_handoff_provider("gemini-4-neon") is False

    assert is_paid_llm_provider("gemini-4-neon") is True
    assert is_paid_llm_provider("gemini_search") is True
    assert is_paid_llm_provider("openai_compat") is True
    assert is_paid_llm_provider("gpt-6-luna") is True
    assert is_paid_llm_provider("ollama") is False
    assert is_paid_llm_provider("antigravity_codex") is False


def test_documentary_defaults_to_prompt_handoff(client_and_dir):
    client, _ = client_and_dir
    resp = client.post("/api/projects", json={
        "topic": "為何台灣半導體這麼強？",
        "project_mode": "documentary",
        "start_now": False,
    })
    assert resp.status_code == 200, resp.text
    p = Project(resp.json()["project_id"])
    sm = p.settings["stage_models"]
    for st in ("research", "script", "scenes", "prompts", "fact_check"):
        assert sm[st] == PROMPT_HANDOFF_PROVIDER

    cat = client.get("/api/stage-models").json()["stages"]
    for st in ("research", "script", "scenes", "prompts"):
        assert cat[st][0]["id"] == PROMPT_HANDOFF_PROVIDER


def test_all_12_tasks_build_prompts_without_llm(client_and_dir, monkeypatch):
    client, _ = client_and_dir
    monkeypatch.setattr("providers.llm.LLMClient.__init__", _forbid_llm)

    resp = client.post("/api/projects", json={
        "topic": "潛艦國造關鍵技術",
        "duration_minutes": 5,
        "language": "Traditional Chinese",
        "start_now": False,
    })
    assert resp.status_code == 200
    pid = resp.json()["project_id"]

    tasks = [
        ("stage14", {}),
        ("research", {}),
        ("world_setting", {}),
        ("fact_check", {}),
        ("script", {}),
        ("script_fact_check", {}),
        ("scenes", {}),
        ("prompts", {"visual_style": "plastic_model_kit"}),
        ("visual_plan", {}),
        ("scene_alignment", {"scene_id": 1, "narration": "第一句。", "image_prompt": "Wide shot of a submarine."}),
        ("youtube_metadata", {}),
        ("thumbnail_copy", {}),
    ]
    for task, extra in tasks:
        for target in ("antigravity", "codex"):
            r = client.post(
                f"/api/projects/{pid}/prompt-handoff",
                json={"task": task, "agent_target": target, "extra": extra},
            )
            assert r.status_code == 200, f"{task}/{target}: {r.text}"
            data = r.json()
            assert data["status"] == "prompt_ready"
            assert data["task"] == task
            assert data["agent_target"] == target
            expected_label = "Codex" if target == "codex" else "Antigravity"
            assert expected_label in data["prompt"]
            assert "潛艦國造關鍵技術" in data["prompt"] or task in ("scene_alignment",)
            prompt_file = Project(pid).abs(data["prompt_path"])
            assert prompt_file is not None and prompt_file.is_file()


def test_apply_handoff_results_all_tasks(client_and_dir, monkeypatch):
    client, _ = client_and_dir
    monkeypatch.setattr("providers.llm.LLMClient.__init__", _forbid_llm)

    resp = client.post("/api/projects", json={
        "topic": "光學微影機極限",
        "duration_minutes": 1,
        "language": "Traditional Chinese",
        "start_now": False,
    })
    pid = resp.json()["project_id"]

    # 1. stage14 (wrapped in markdown fence to verify tolerant extraction)
    stage14_pkg = {
        "format": "documentary-stage1-4-v1",
        "title": "極紫外光微影機極限",
        "main_question": "為什麼只有一家公司做得出 EUV？",
        "sources": [{"publisher": "IEEE", "title": "EUV", "url": "https://example.com"}],
        "script": [
            {
                "name": "Hook",
                "text": "一台機器賣兩億美元？它靠雷射打錫滴產生極紫外光。",
                "scenes": [
                    {"narration": "一台機器賣兩億美元？", "image_prompt": "Wide shot of an EUV machine as a plastic model kit diorama, landscape 16:9."},
                    {"narration": "它靠雷射打錫滴產生極紫外光。", "image_prompt": "Macro shot of laser hitting a tin droplet in plastic model kit style, landscape 16:9."},
                ],
            }
        ],
    }
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "stage14",
        "raw_json": f"```json\n{json.dumps(stage14_pkg, ensure_ascii=False)}\n```",
    })
    assert r.status_code == 200, r.text
    p = Project(pid)
    assert p.stage("research").status == Status.COMPLETED
    assert p.stage("script").status == Status.COMPLETED
    assert p.stage("scenes").status == Status.COMPLETED
    assert p.stage("prompts").status == Status.COMPLETED
    assert len(p.scenes) == 2

    # 2. world_setting
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "world_setting",
        "raw_json": json.dumps({
            "temporal_era": "Contemporary 2020s",
            "environment_reality": "ISO class-1 semiconductor cleanroom",
            "key_settings": "High-tech optical assembly bay",
            "ensemble_specs": "Engineers in white bunny suits",
            "negative_anachronisms": ["dust", "wooden tables"],
        }),
    })
    assert r.status_code == 200, r.text
    assert Project(pid).read_json("research/research.json")["world_setting"]["temporal_era"] == "Contemporary 2020s"

    # 3. fact_check & script_fact_check
    for fc_task, path in (("fact_check", "research/fact_check_report.json"), ("script_fact_check", "script/script_fact_check_report.json")):
        r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
            "task": fc_task,
            "raw_json": json.dumps({"overall_status": "pass", "summary": "OK", "claims": []}),
        })
        assert r.status_code == 200, r.text
        assert Project(pid).read_json(path)["overall_status"] == "pass"

    # 4. prompts (style restyle)
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "prompts",
        "raw_json": json.dumps({
            "prompts": [
                {"scene_id": 1, "prompt": "Updated cleanroom EUV wide shot, landscape 16:9.", "negative": "blurry"},
                {"scene_id": 2, "prompt": "Updated laser tin droplet macro shot, landscape 16:9.", "negative": "text"},
            ]
        }),
        "extra": {"visual_style": "tech_schematic"},
    })
    assert r.status_code == 200, r.text
    assert r.json()["prompts_updated"] == 2
    assert Project(pid).scenes[0].prompt.startswith("Updated cleanroom")

    # 5. visual_plan
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "visual_plan",
        "raw_json": json.dumps({
            "scenes": [
                {"scene_id": 1, "recommended": "authentic", "reason": "Show real cleanroom footage"},
                {"scene_id": 2, "recommended": "graphic", "reason": "Diagram laser physics"},
            ]
        }),
    })
    assert r.status_code == 200, r.text
    assert len(r.json()["plans"]) == 2
    assert Project(pid).scenes[0].meta["visual_plan"]["selected"] == "authentic"

    # 6. scene_alignment
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "scene_alignment",
        "raw_json": json.dumps({"scene_id": 1, "score": 92, "explanation": "Direct match.", "suggestion": ""}),
    })
    assert r.status_code == 200, r.text
    assert r.json()["score"] == 92

    # 7. youtube_metadata
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "youtube_metadata",
        "raw_json": json.dumps({
            "best_title": "兩億美元一台的機器，為什麼全球只有它做得出來？",
            "title_candidates": ["候選一", "候選二"],
            "tags": ["EUV", "台積電", "ASML"],
            "description": "我帶你看懂微影機極限。\n\n00:00 開場",
            "growth_brief": {"target_audience": "科技迷", "click_reason": "價格反差", "next_step_video_title": "2奈米製程"},
            "launch_kit": {"pinned_comment": "你看過最貴的機器是什麼？", "reply_question_templates": ["你最想看哪一段？"], "community_post": "新片上線！"},
        }, ensure_ascii=False),
    })
    assert r.status_code == 200, r.text
    assert Project(pid).data.settings["youtube_luring_title_cache"]["best_title"].startswith("兩億美元")
    assert Project(pid).data.settings["growth_brief"]["target_audience"] == "科技迷"

    # 8. thumbnail_copy
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "thumbnail_copy",
        "raw_json": json.dumps({
            "top_kicker": "獨家拆解",
            "main_title": "一台賣兩億",
            "left_line1": "極紫外光",
            "left_line2": "零容錯",
            "right_line1": "全球唯一",
            "right_line2": "護城河",
        }, ensure_ascii=False),
    })
    assert r.status_code == 200, r.text
    assert Project(pid).data.settings["thumbnail_config"]["main_title"] in ("一台賣兩億", "一臺賣兩億")

    # 9. standalone research, script, scenes apply
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "research",
        "raw_json": json.dumps({"main_question": "Why EUV?", "sources": [], "world_setting": {}}),
    })
    assert r.status_code == 200
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "script",
        "raw_json": json.dumps({"title": "Updated", "sections": [{"name": "Hook", "text": "為什麼這麼貴？"}]}),
    })
    assert r.status_code == 200
    r = client.post(f"/api/projects/{pid}/prompt-handoff/apply", json={
        "task": "scenes",
        "raw_json": json.dumps({"scenes": [{"scene_id": 1, "section": "Hook", "narration": "為什麼這麼貴？", "visual_description": "Cleanroom"}]}),
    })
    assert r.status_code == 200
    assert r.json()["scenes_count"] == 1


def test_topic_discover_prompt_and_import_zero_llm(client_and_dir, tmp_path, monkeypatch):
    client, _ = client_and_dir
    monkeypatch.setattr("providers.llm.LLMClient.__init__", _forbid_llm)
    import agents.trend_researcher as tr
    monkeypatch.setattr(tr, "QUEUE_FILE", tmp_path / "topic_queue.json")
    monkeypatch.setattr(tr, "fetch_online_trends", lambda: [
        {"query": "AI Chip", "traffic": "50K+", "headline": "New chip", "url": "https://example.com", "source": "News", "geo": "TW"}
    ])

    for ttype in ("ai", "history", "trend"):
        r = client.post("/api/topics/discover-prompt", json={"type": ttype, "agent_target": "codex"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["status"] == "prompt_ready"
        assert "Codex" in data["prompt"]
        if ttype == "trend":
            assert data["raw_trends_count"] == 1
            assert "AI Chip" in data["prompt"]

    r_imp = client.post("/api/topics/queue/import", json={
        "type": "ai",
        "raw_json": json.dumps({
            "topic": "5分鐘瞭解: 為什麼 HBM4 會決定下一代 AI 晶片勝負？",
            "logline": "解析記憶體頻寬牆。",
            "category": "半導體",
            "recommended_duration": 5.0,
            "recommended_style": "tech_schematic",
            "proof": {"platform": "IEEE", "url": "https://example.com"},
        }, ensure_ascii=False),
    })
    assert r_imp.status_code == 200, r_imp.text
    imported = r_imp.json()["topic"]
    assert not imported["topic"].startswith("5分鐘瞭解:")
    assert r_imp.json()["imported_count"] == 1


def test_documentary_pipeline_pauses_without_calling_llm(client_and_dir, monkeypatch):
    _, _ = client_and_dir
    monkeypatch.setattr("providers.llm.LLMClient.__init__", _forbid_llm)

    p = Project.create("Zero-token pipeline test", overrides={
        "project_mode": "documentary",
        "stage_models": {
            "research": PROMPT_HANDOFF_PROVIDER,
            "script": PROMPT_HANDOFF_PROVIDER,
            "scenes": PROMPT_HANDOFF_PROVIDER,
            "prompts": PROMPT_HANDOFF_PROVIDER,
            "fact_check": PROMPT_HANDOFF_PROVIDER,
        },
    })
    pipe = DocumentaryPipeline(p)

    # Stage 1 pauses before research
    pipe.run_stage("research")
    assert p.data.state == "paused"
    assert p.data.settings["pending_prompt_handoff"]["stage"] == "research"
    assert p.path("prompts", "handoff_research.md").is_file()

    # Stage 2 pauses before script
    p.data.settings.pop("pending_prompt_handoff", None)
    p.write_json("research/research.json", {"main_question": "Why?"})
    pipe.run_stage("script")
    assert p.data.state == "paused"
    assert p.data.settings["pending_prompt_handoff"]["stage"] == "script"
    assert p.path("prompts", "handoff_script.md").is_file()

    # Stage 3 pauses before scenes
    p.data.settings.pop("pending_prompt_handoff", None)
    p.write_json("script/script.json", {"title": "T", "sections": [{"name": "Hook", "text": "Why?"}]})
    pipe.run_stage("scenes")
    assert p.data.state == "paused"
    assert p.data.settings["pending_prompt_handoff"]["stage"] == "scenes"
    assert p.path("prompts", "handoff_scenes.md").is_file()

    # Stage 4 pauses before prompts
    p.data.settings.pop("pending_prompt_handoff", None)
    from core.models import Scene
    p.set_scenes([Scene(scene_id=1, section="Hook", narration="Why?")])
    pipe.run_stage("prompts")
    assert p.data.state == "paused"
    assert p.data.settings["pending_prompt_handoff"]["stage"] == "prompts"
    assert p.path("prompts", "handoff_prompts.md").is_file()


def test_image_settings_skips_llm_in_handoff_mode(client_and_dir, monkeypatch):
    client, _ = client_and_dir
    monkeypatch.setattr("providers.llm.LLMClient.__init__", _forbid_llm)

    resp = client.post("/api/projects", json={
        "topic": "Style switch test",
        "start_now": False,
    })
    pid = resp.json()["project_id"]
    p = Project(pid)
    from core.models import Scene
    p.set_scenes([Scene(scene_id=1, section="Hook", narration="測試場景")])

    r = client.put(f"/api/projects/{pid}/image_settings", json={
        "visual_style": "tech_schematic",
        "apply_to_prompts": True,
    })
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "prompt_handoff_required"
    assert Project(pid).scenes[0].image.meta.get("prompt_stale") is True


def test_ui_html_and_js_contain_prompt_handoff_controls():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
    events_js = (ROOT / "ui" / "events.js").read_text(encoding="utf-8")

    for sel_id in (
        "model-stage-research",
        "model-stage-script",
        "model-stage-scenes",
        "model-stage-prompts",
        "model-stage-fact-check",
    ):
        assert f'id="{sel_id}"' in html
    assert html.count('value="antigravity_codex" selected') >= 5
    assert 'id="creator-prompt-handoff-card"' in html
    assert 'id="llm-prompt-handoff-modal"' in html
    assert 'id="creator-prompt-agent-toggle"' in html
    assert 'id="btn-yt-prompt-handoff"' in html
    assert "preset_prompt_handoff" in events_js
    assert "openLlmPromptHandoffModal" in js
    assert "/api/topics/discover-prompt" in js


def test_prompt_handoff_includes_travel_epilogue_rule_and_respects_opt_out(client_and_dir):
    client, _ = client_and_dir
    resp = client.post("/api/projects", json={
        "topic": "1600年關原之戰",
        "duration_minutes": 10,
        "language": "Traditional Chinese",
        "start_now": False,
    })
    assert resp.status_code == 200
    pid = resp.json()["project_id"]

    for task in ("stage14", "script", "scenes"):
        r = client.post(
            f"/api/projects/{pid}/prompt-handoff",
            json={"task": task, "agent_target": "antigravity"},
        )
        assert r.status_code == 200, r.text
        assert "core/travel_epilogue.py" in r.json()["prompt"], f"Missing in {task}"

    p = Project(pid)
    p.data.settings["travel_guide_epilogue_historical"] = False
    p.save()

    for task in ("stage14", "script", "scenes"):
        r = client.post(
            f"/api/projects/{pid}/prompt-handoff",
            json={"task": task, "agent_target": "antigravity"},
        )
        assert r.status_code == 200, r.text
        assert "core/travel_epilogue.py" not in r.json()["prompt"], f"Should be omitted in {task}"
