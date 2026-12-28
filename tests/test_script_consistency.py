"""Tests for deterministic cross-scene numerical & casualty consistency checks."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api_server import app
from core.project_manager import Project
from core.script_consistency import (
    audit_project_script_consistency,
    audit_script_consistency,
    parse_cn_or_arabic_number,
)


def test_parse_cn_or_arabic_number():
    assert parse_cn_or_arabic_number("2萬") == 20000
    assert parse_cn_or_arabic_number("兩萬") == 20000
    assert parse_cn_or_arabic_number("1萬5000") == 15000
    assert parse_cn_or_arabic_number("3千") == 3000
    assert parse_cn_or_arabic_number("2,500") == 2500
    assert parse_cn_or_arabic_number("20k") == 20000
    assert parse_cn_or_arabic_number("2.5m") == 2500000


def test_catches_nagakute_wipeout_vs_casualty_contradiction():
    segs = [
        {"id": "b03", "label": "b03", "text": "更離奇的是，他派出2萬精銳夜襲偷家，卻在清晨反遭全殲。"},
        {"id": "b37", "label": "b37", "text": "半天之內，2萬中入奇襲軍幾乎全數覆沒。"},
        {"id": "b44", "label": "b44", "text": "傷亡數字震撼全日本：羽柴軍折損約2500至3000人，德川軍僅損約600人。"},
    ]
    res = audit_script_consistency(segs)
    assert res["passed"] is False
    assert res["status"] == "fail"
    codes = [c["code"] for c in res["contradictions"]]
    assert codes == ["annihilation_vs_casualties", "annihilation_vs_casualties"]
    assert {c["segment_id"] for c in res["contradictions"]} == {"b03", "b37"}


def test_fixed_nagakute_wording_passes():
    segs = [
        {"id": "b03", "label": "b03", "text": "更離奇的是，他派出2萬精銳夜襲偷家，卻在清晨慘遭擊潰。"},
        {"id": "b37", "label": "b37", "text": "半天之內，2萬中入奇襲軍徹底崩潰瓦解。"},
        {"id": "b44", "label": "b44", "text": "傷亡數字震撼全日本：羽柴軍折損約2500至3000人，德川軍僅損約600人。"},
    ]
    res = audit_script_consistency(segs)
    assert res["passed"] is True
    assert res["contradictions"] == []


def test_real_total_wipeout_does_not_false_positive():
    segs = [
        {"id": "s1", "label": "s1", "text": "2000人先鋒遭到包圍並全殲。"},
        {"id": "s2", "label": "s2", "text": "戰後清點先鋒折損1900人。"},
    ]
    res = audit_script_consistency(segs)
    assert res["passed"] is True


def test_catches_conflicting_casualty_figures_same_entity():
    segs = [
        {"id": "s1", "label": "s1", "text": "這一戰羽柴軍折損20000人，元氣大傷。"},
        {"id": "s2", "label": "s2", "text": "史料統計羽柴軍折損2500人，兩名大將陣亡。"},
    ]
    res = audit_script_consistency(segs)
    assert res["passed"] is False
    assert any(c["code"] == "conflicting_casualty_figure" for c in res["contradictions"])


def test_webapp_assemble_blocks_contradictions_with_409(monkeypatch, tmp_path):
    import api_server

    proj_dir = tmp_path / "contradict_proj"
    (proj_dir / "audio").mkdir(parents=True)
    (proj_dir / "project.json").write_text(
        json.dumps({
            "id": "contradict_proj",
            "title": "Contradiction Test",
            "topic": "Test Battle",
            "state": "idle",
            "settings": {},
            "outputs": {},
        }),
        encoding="utf-8",
    )
    (proj_dir / "audio" / "timeline.json").write_text(
        json.dumps({
            "beats": [
                {"id": "b03", "text": "他派出2萬精銳夜襲偷家，卻在清晨反遭全殲。", "start": 10.0},
                {"id": "b44", "text": "羽柴軍折損約2500至3000人。", "start": 400.0},
            ]
        }, ensure_ascii=False),
        encoding="utf-8",
    )

    class _FakeProject:
        def __init__(self, root: Path):
            self.root = root
            self.id = "contradict_proj"
            self.scenes = []
            self.data = type("Data", (), {"settings": {}})()

        def path(self, *parts: str) -> Path:
            return self.root.joinpath(*parts)

    fake_project = _FakeProject(proj_dir)
    monkeypatch.setattr(api_server, "get_project", lambda pid: fake_project)

    client = TestClient(app)
    r_check = client.get("/api/projects/contradict_proj/script-consistency")
    assert r_check.status_code == 200
    assert r_check.json()["passed"] is False

    r_asm = client.post("/api/projects/contradict_proj/assemble")
    assert r_asm.status_code == 409
    assert r_asm.json()["detail"]["contradictions"][0]["code"] == "annihilation_vs_casualties"


def test_fixed_komaki_project_passes_consistency_check():
    proj_path = Path("projects/explainer_20261227_3f8457de/audio/timeline.json")
    if not proj_path.exists():
        return
    p = Project("explainer_20261227_3f8457de")
    res = audit_project_script_consistency(p)
    assert res["passed"] is True, res["contradictions"]
