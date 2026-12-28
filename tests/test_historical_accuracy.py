"""Regression tests for the pipeline-wide 100% Historical Fact Accuracy rule."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import yaml

from agents.prompt_generator import SYSTEM as PROMPT_GEN_SYSTEM
from agents.prompts_common import (
    HISTORICAL_VISUAL_PILLARS_RULE,
    NARRATION_RULES,
    UNIVERSAL_ANACHRONISM_NEGATIVE,
    UNIVERSAL_HISTORICAL_ACCURACY_RULE,
    build_historically_grounded_video_prompt,
    build_image_system_prompt,
)
from agents.researcher import SYSTEM as RESEARCHER_SYSTEM
from agents.scene_planner import SYSTEM as SCENE_PLANNER_SYSTEM
from core.fact_checker import SCRIPT_FACT_CHECK_SYSTEM_PROMPT, extract_script_claims
from core.prompt_handoff import build_stage_prompt
from core.script_reviewer import _is_ancient_story, review_script
from generators.antigravity_bridge import (
    _build_dynamic_animation_craft_block,
    _build_explainer_cinematic_craft_block,
    get_cinematic_craft_config,
)

ROOT = Path(__file__).resolve().parent.parent


def test_settings_default_strict_historical_accuracy():
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert cfg["script"]["strict_historical_accuracy"] is True
    assert cfg["animation"]["strict_historical_accuracy"] is True
    assert get_cinematic_craft_config({})["strict_historical_accuracy"] is True


def test_extract_script_claims_handles_historical_battle_scripts():
    script_data = {
        "sections": [
            {
                "name": "Act 1",
                "text": (
                    "1584年羽柴秀吉集結約10萬大軍壓境尾張。"
                    "德川家康親率不到3萬兵力搶佔小牧山。"
                    "4月9日岩崎城239名守軍死守拖住6000先鋒。"
                    "此役長久手決戰羽柴軍折損約2500至3000人。"
                    "1584年11月織田信雄私下與秀吉單獨議和。"
                ),
            }
        ]
    }
    claims = extract_script_claims(script_data)
    assert len(claims) >= 4
    joined = "\n".join(claims)
    assert "1584年" in joined
    assert "239名守軍" in joined
    assert "2500至3000人" in joined
    assert "議和" in joined


def test_build_historically_grounded_video_prompt_injects_era_and_anachronisms():
    ws = {
        "temporal_era": "1584 Sengoku Japan",
        "environment_reality": "Muddy cedar valley with bamboo shields and matchlock smoke",
        "negative_anachronisms": ["modern bolt-action rifle", "asphalt road"],
    }
    out = build_historically_grounded_video_prompt("Samurai firing arquebuses from behind bamboo shields.", ws, True)
    assert "100% historical accuracy" in out
    assert "character costume" in out
    assert "weapon/banner construction" in out
    assert "background view" in out
    assert "1584 Sengoku Japan" in out
    assert "modern bolt-action rifle" in out
    assert "asphalt road" in out

    disabled = build_historically_grounded_video_prompt("Base prompt", ws, False)
    assert disabled == "Base prompt"


def test_prompt_rules_and_docs_mandate_100_percent_historical_accuracy():
    assert "100% HISTORICAL FACT ACCURACY" in UNIVERSAL_HISTORICAL_ACCURACY_RULE
    assert "100% HISTORICAL FACT ACCURACY" in NARRATION_RULES
    img_sys = build_image_system_prompt()
    assert "STRICT HISTORICAL & PERIOD ACCURACY" in img_sys
    assert "3-PILLAR HISTORICAL VISUAL FIDELITY" in HISTORICAL_VISUAL_PILLARS_RULE
    assert "Character Costume" in img_sys
    assert "Weapon & Prop Mechanics" in img_sys
    assert "Background View in Scene Context" in img_sys
    assert "box magazine" in UNIVERSAL_ANACHRONISM_NEGATIVE
    assert "flaming fantasy spear" in UNIVERSAL_ANACHRONISM_NEGATIVE
    assert "European triangular swallowtail pennant" in UNIVERSAL_ANACHRONISM_NEGATIVE
    assert "WWI dirt trench" in UNIVERSAL_ANACHRONISM_NEGATIVE
    assert "modern glass-window cabin" in UNIVERSAL_ANACHRONISM_NEGATIVE
    assert "CHARACTER COSTUME & RANK VARIETY" in RESEARCHER_SYSTEM or "100% STRICT HISTORICAL ACCURACY" in RESEARCHER_SYSTEM
    assert "CHARACTER COSTUME & RANK VARIETY" in SCENE_PLANNER_SYSTEM
    assert "3-PILLAR VISUAL FIDELITY" in PROMPT_GEN_SYSTEM
    assert "100% 歷史事實" in SCRIPT_FACT_CHECK_SYSTEM_PROMPT

    expl_block = _build_explainer_cinematic_craft_block()
    dyn_long = _build_dynamic_animation_craft_block(is_short=False)
    dyn_short = _build_dynamic_animation_craft_block(is_short=True)
    for blk in (expl_block, dyn_long, dyn_short):
        assert "100% 歷史事實嚴格考證鐵律" in blk
        assert "人物服裝" in blk
        assert "兵器與旗幟物理構造" in blk
        assert "背景視野" in blk
        assert "flux/schnell" in blk

    for rel in (
        "explainer-video/skills/explainer-video/SKILL.md",
        "explainer-video/skills/explainer-video/references/director-playbook.md",
        "explainer-video/styles/battle-map-tactics/STYLE.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "3-Pillar AI Visual Audit" in text, rel
        assert "flux/schnell" in text, rel


def test_generate_prompts_merges_anachronism_negatives_only_for_historical_eras():
    from agents.prompt_generator import generate_prompts
    from core.models import Scene

    scenes = [Scene(scene_id=1, narration="1584年鐵砲齊射", visual_description="Tokugawa gunners")]
    style = {"key": "cinematic_documentary", "style": "35mm", "lighting": "natural", "mood": "tense", "lens": "35mm", "negative": "blurry", "consistency_seed": 1}
    fake_client = MagicMock()
    fake_client.json.return_value = {
        1: {
            "subject": "Tokugawa ashigaru gunners in plain indigo jingasa and cuirass firing matchlock tanegashima",
            "environment": "Behind bundled bamboo take-taba shields on earthwork rampart overlooking Owari plains",
            "composition": "medium wide shot",
            "lighting": "afternoon sunlight",
            "mood": "tense",
        }
    }

    hist_out = generate_prompts(scenes, style, {"entities": []}, fake_client, world_setting={"temporal_era": "1584 Sengoku Japan"})
    assert "box magazine" in hist_out[0]["negative"]
    assert "flaming fantasy spear" in hist_out[0]["negative"]
    assert "modern glass-window cabin" in hist_out[0]["negative"]

    mod_scenes = [Scene(scene_id=1, narration="現代工程師", visual_description="Engineer at desk")]
    mod_out = generate_prompts(mod_scenes, style, {"entities": []}, fake_client, world_setting={"temporal_era": "Contemporary"})
    assert "box magazine" not in mod_out[0]["negative"]
    assert "WWI dirt trench" not in mod_out[0]["negative"]


def test_prompt_handoff_includes_historical_accuracy_in_all_relevant_tasks(tmp_path):
    s = {"video": {"language": "Traditional Chinese", "duration_minutes": 5, "visual_style": "epic_chronicle_mural"}, "script": {"speech_rate_wpm": 250}}
    fake_proj = SimpleNamespace(
        id="hist_test_001",
        settings=s,
        data=SimpleNamespace(title="Test", topic="1584 Battle", settings=s),
        scenes=[
            SimpleNamespace(
                scene_id=1,
                section="Hook",
                narration="1584年小牧長久手之戰",
                visual_description="Sengoku army",
                entities=[],
                media_source="generated",
                is_presenter=False,
            )
        ],
        read_json=lambda rel, default=None: {} if default is None else default,
        write_json=lambda rel, data: None,
        path=lambda *parts: tmp_path.joinpath(*parts),
        rel=lambda p: str(p),
    )
    for task in ("script", "script_fact_check", "scenes", "prompts"):
        out = build_stage_prompt(fake_proj, task)
        prompt = out["prompt"] if isinstance(out, dict) else out
        assert "100% Historical Fact Accuracy" in prompt, task


def test_script_reviewer_keeps_high_risk_for_historical_scripts_by_default():
    research = {"type": "ancient_history", "world_setting": {"temporal_era": "1584 Sengoku Japan"}}
    assert _is_ancient_story(research) is True
    script = {"title": "Battle", "topic": "1584 Battle", "sections": [{"name": "Hook", "text": "1584年小牧長久手之戰。"}]}
    fake_proj = SimpleNamespace(
        id="hist_rev_001",
        data=SimpleNamespace(settings={"script": {"strict_historical_accuracy": True}, "video": {"language": "Traditional Chinese"}}),
    )
    fake_client = MagicMock()
    fake_client.provider = SimpleNamespace(last_usage={}, model="mock")
    fake_client.json.return_value = {
        "scores": {"overall": 4},
        "items": [],
        "sources": [],
        "high_risk": True,
        "risk_reasons": ["Unverified troop count"],
        "final_script": script,
    }
    with patch("core.script_reviewer.LLMClient", return_value=fake_client), patch(
        "agents.script_writer.fit_opening_sections", side_effect=lambda s, *a, **k: s
    ):
        res = review_script(fake_proj, script, research)
    assert res["high_risk"] is True
    assert not res.get("fact_check_confirmation_skipped")
