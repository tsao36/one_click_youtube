import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api_server
from core import project_manager
from core.documentary_pipeline import DocumentaryPipeline
from core.models import Status
from core.project_manager import Project

PROMPT = Path(__file__).resolve().parents[1] / "ui" / "stage1-4-prompt.txt"


def example():
    text = PROMPT.read_text(encoding="utf-8")
    return json.JSONDecoder().raw_decode(text[text.index("{"):])[0]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(project_manager, "PROJECTS_DIR", tmp_path)
    return TestClient(api_server.app)


def create(client, package, **kwargs):
    return client.post("/api/projects", json={
        "topic": "Stage import test", "import_stage14": True,
        "user_research": json.dumps(package, ensure_ascii=False), **kwargs,
    })


def test_import_and_resume_at_images(client, monkeypatch):
    package = example()
    section = package["script"][0]
    section["text"] += "「看到了嗎？」"
    section["scenes"].append({"narration": "「看到了嗎？」", "image_prompt": "Close-up of drain."})
    package["script"].append({"name": "End", "text": "Rain stops. Water flows.", "scenes": [
        {"narration": "Rain stops.", "image_prompt": "After rain."},
        {"narration": "Water flows.", "image_prompt": "Flowing water."},
    ]})
    response = create(client, package, start_now=False, pause_after_research=True, pause_after_scenes=True)
    assert response.status_code == 200, response.text
    p = Project(response.json()["project_id"])
    assert all(p.stage(s).status == Status.COMPLETED for s in ("research", "script", "scenes", "prompts"))
    assert p.stage("images").status == Status.PENDING
    assert p.read_json("script/script.json")["sections"][0]["text"] == section["text"]
    shots = [shot for s in package["script"] for shot in s["scenes"]]
    assert [s.narration for s in p.scenes] == [shot["narration"] for shot in shots]
    assert [s.prompt for s in p.scenes] == [shot["image_prompt"] for shot in shots]
    assert [s.scene_id for s in p.scenes] == list(range(1, len(shots) + 1))
    assert p.read_json("research/research.json")["main_question"] == package["main_question"]
    assert [r["prompt"] for r in p.read_json("prompts/image_prompts.json")] == [s.prompt for s in p.scenes]

    def forbid(*args, **kwargs):
        pytest.fail("Unexpected upstream LLM call")

    monkeypatch.setattr("providers.llm.LLMClient.__init__", forbid)
    monkeypatch.setattr("core.fact_checker.verify_script_facts", forbid)
    from core.character_detector import scan_and_populate_project_characters
    assert scan_and_populate_project_characters(p) == []
    reached = []
    monkeypatch.setattr(DocumentaryPipeline, "_run_images", lambda self: reached.append(self.p.id))
    DocumentaryPipeline(p, stop_at="images").run()
    assert reached == [p.id]
    assert p.data.state == "paused"


@pytest.mark.parametrize("problem", ["different", "reordered", "missing_end", "blank_prompt", "missing_scenes", "format"])
def test_invalid_import_creates_no_project(client, tmp_path, problem):
    package = example()
    shots = package["script"][0]["scenes"]
    if problem == "different":
        shots[0]["narration"] += "！"
    elif problem == "reordered":
        shots.reverse()
    elif problem == "missing_end":
        shots.pop()
    elif problem == "blank_prompt":
        shots[0]["image_prompt"] = " "
    elif problem == "missing_scenes":
        shots.clear()
    else:
        package["format"] = "unknown"
    response = create(client, package)
    assert response.status_code == 422
    assert not list(tmp_path.iterdir())


def test_legacy_dossier_keeps_standard_stages(client):
    response = create(client, {"main_question": "Why?", "script": "Rain falls."}, import_stage14=False, start_now=False)
    assert response.status_code == 200
    assert Project(response.json()["project_id"]).stage("research").status == Status.PENDING


def _create_stage14_project(client, **kwargs):
    package = example()
    response = create(client, package, start_now=False, **kwargs)
    assert response.status_code == 200, response.text
    return Project(response.json()["project_id"])


def test_stage14_enforces_character_real_media_before_images(client, monkeypatch):
    p = _create_stage14_project(client, enforce_character_real_ratio=True, character_real_ratio=1.0)
    calls = []

    monkeypatch.setattr(
        "core.character_detector.scan_and_populate_project_characters",
        lambda proj, force=False: calls.append(("scan", proj.id, force)) or [{"name": "Test"}],
    )
    monkeypatch.setattr(
        "core.character_detector.enforce_all_characters_real_image_ratio",
        lambda proj, ratio=0.9, **kw: calls.append(("enforce", proj.id, ratio)) or {"status": "success"},
    )

    pipeline = DocumentaryPipeline(p)
    pipeline._ensure_stage14_character_real_media()
    assert calls == [("scan", p.id, True), ("enforce", p.id, 1.0)]
    assert p.data.settings["images"]["stage14_character_real_ratio_applied"] is True

    # Calling a second time is a no-op once applied
    pipeline._ensure_stage14_character_real_media()
    assert calls == [("scan", p.id, True), ("enforce", p.id, 1.0)]


@pytest.mark.parametrize("overrides", [
    {"enforce_character_real_ratio": False, "character_real_ratio": 1.0},
    {"enforce_character_real_ratio": True, "auto_stock_mode": "disabled", "character_real_ratio": 1.0},
    {"enforce_character_real_ratio": True, "character_real_ratio": 0.0},
])
def test_stage14_skips_character_real_media_when_disabled(client, monkeypatch, overrides):
    p = _create_stage14_project(client, **overrides)
    calls = []

    monkeypatch.setattr(
        "core.character_detector.scan_and_populate_project_characters",
        lambda *a, **kw: calls.append("scan"),
    )
    monkeypatch.setattr(
        "core.character_detector.enforce_all_characters_real_image_ratio",
        lambda *a, **kw: calls.append("enforce"),
    )

    DocumentaryPipeline(p)._ensure_stage14_character_real_media()
    assert calls == []


def test_enforce_all_characters_skips_presenter_and_completes_image(tmp_path, monkeypatch):
    monkeypatch.setattr(project_manager, "PROJECTS_DIR", tmp_path)
    from core.models import Scene
    from core.character_detector import enforce_all_characters_real_image_ratio

    p = Project.create(topic="貝當與法國維希政權")
    scenes = [
        Scene(
            scene_id=1,
            section="開場",
            narration="貝當在開場介紹中出現。",
            is_presenter=True,
            visual_type="talking_head",
        ),
        Scene(
            scene_id=2,
            section="歷史",
            narration="貝當在一九四〇年成立維希政權。",
            visual_description="Marshal Pétain in 1940",
            prompt="Pétain portrait",
        ),
    ]
    p.set_scenes(scenes)
    p.write_json("research/characters.json", [{
        "id": "char_1",
        "name": "貝當",
        "original_name": "Philippe Pétain",
        "status": "pending",
        "images": [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/petain_1940.jpg",
            "title": "Philippe Pétain 1940",
            "source": "wikimedia",
        }],
        "clips": [{"url": "https://www.youtube.com/watch?v=petain12345", "title": "Pétain archive"}],
    }])
    p.save()

    def fake_download(url, out_path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"x" * 2048)

    monkeypatch.setattr("core.character_detector.download_media_file", fake_download)
    monkeypatch.setattr("core.character_detector.format_stock_image", lambda src, dst, **kw: dst.write_bytes(src.read_bytes()))

    res = enforce_all_characters_real_image_ratio(p, ratio=1.0, clip_ratio=0.0)
    assert res["updated_scenes"] == [2]

    reloaded = Project(p.id)
    s1, s2 = reloaded.scenes
    assert s1.media_source == "ai"
    assert s1.image.status == Status.PENDING
    assert s2.media_source == "stock_portrait"
    assert s2.image.status == Status.COMPLETED
    assert s2.image.path == "images/scene_002.png"
    assert s2.image.meta["is_stock"] is True
    assert s2.image.meta["media_source"] == "stock_portrait"

