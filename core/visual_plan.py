"""Low-cost, reviewable visual treatment recommendations for storyboard scenes."""
from __future__ import annotations

import re
import json
import logging
from typing import Any

log = logging.getLogger(__name__)


VISUAL_PLAN_TREATMENTS = ("generated", "authentic", "reuse", "graphic", "presenter")
_AUTHENTIC_MEDIA_SOURCES = {"stock_portrait", "celebrity_portrait", "youtube_snippet", "youtube_screenshot", "stock", "stock_photos", "wikimedia", "upload"}

_GRAPHIC_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])\d[\d,.]*\s*(?:%|％|倍|億|萬|年|月|日|秒|分鐘|小時|篇|則|項|次|個|位|名|件|家|人|美元|台幣|元|公里|公尺|GHz|MHz|GB|TB)"
    r"|(?:比較|對比|差距|增加|減少|成長|下降|時間線|年表|地圖|排名))",
    re.IGNORECASE,
)
_KEY_TURN_RE = re.compile(r"(?:轉折|揭露|真相|代價|關鍵|反轉|沒想到|然而|但是|hook|reveal|climax|turn)", re.IGNORECASE)


def _value(scene: Any, key: str, default: Any = None) -> Any:
    return scene.get(key, default) if isinstance(scene, dict) else getattr(scene, key, default)


def _is_key_moment(scene: Any) -> bool:
    section = str(_value(scene, "section", ""))
    beat = str(_value(scene, "dramatic_beat", ""))
    narration = str(_value(scene, "narration", ""))
    return bool(
        beat.casefold() in {"hook", "climax", "reveal", "payoff"}
        or re.search(r"hook|開場|鉤子|轉折|高潮|揭露|反轉", section, re.IGNORECASE)
        or _KEY_TURN_RE.search(narration)
        or _value(scene, "phase_turn_text")
        or float(_value(scene, "narrative_emphasis", 0) or 0) >= 0.78
        or float(_value(scene, "importance", 0) or 0) >= 0.85
    )


def _shared_subject(previous: Any, current: Any) -> bool:
    previous_entities = {str(item).strip().casefold() for item in (_value(previous, "entities", []) or []) if str(item).strip()}
    current_entities = {str(item).strip().casefold() for item in (_value(current, "entities", []) or []) if str(item).strip()}
    if previous_entities.intersection(current_entities):
        return True
    previous_keyword = str(_value(previous, "search_keyword", "") or "").strip().casefold()
    current_keyword = str(_value(current, "search_keyword", "") or "").strip().casefold()
    return bool(previous_keyword and previous_keyword == current_keyword)


def build_visual_plan(scenes: list[Any], topic: str = "", client: Any = None) -> list[dict[str, Any]]:
    """Recommend scene treatments, optionally using an LLM to judge adjacent continuity."""
    from agents.scene_planner import detect_real_world_footage_target

    plans: list[dict[str, Any]] = []
    for index, scene in enumerate(scenes):
        scene_id = int(_value(scene, "scene_id", index + 1))
        narration = str(_value(scene, "narration", "") or "")
        media_source = str(_value(scene, "media_source", "ai") or "ai")
        search_keyword = str(_value(scene, "search_keyword", "") or "").strip()
        is_presenter = bool(_value(scene, "is_presenter", False)) or str(_value(scene, "visual_type", "")) in ("talking_head", "talking_actor")
        is_manual_upload = bool(_value(scene, "is_manual_upload", False))

        if is_presenter:
            recommended = "presenter"
            reason = "This scene is already assigned to the presenter."
            reuse_scene_id = None
        elif is_manual_upload or media_source in _AUTHENTIC_MEDIA_SOURCES:
            recommended = "authentic"
            reason = "This scene already uses or requests real-world media; keep an authentic source."
            reuse_scene_id = None
        else:
            target, _source = detect_real_world_footage_target(
                narration,
                str(_value(scene, "visual_description", "") or ""),
                mode="balanced",
                topic=topic,
            )
            previous = scenes[index - 1] if index > 0 else None
            reuse_scene_id = int(_value(previous, "scene_id", index)) if previous and _shared_subject(previous, scene) else None
            metric_callout = _value(scene, "metric_callout")
            has_graphic_content = bool(
                metric_callout
                or str(_value(scene, "callout_text", "") or "").strip()
                or str(_value(scene, "overlay_tag", "") or "").strip()
                or str(_value(scene, "callout_type", "") or "") in ("metric", "keyword", "chapter")
                or str(_value(scene, "visual_type", "") or "") == "diagram"
                or _GRAPHIC_RE.search(narration)
            )

            if target or search_keyword:
                recommended = "authentic"
                reason = "This scene names a recognizable real-world subject; prefer an authentic photo or clip."
                reuse_scene_id = None
            elif _is_key_moment(scene):
                recommended = "generated"
                reason = "Hook or key-turn signals make this a good moment for a custom generated image."
                reuse_scene_id = None
            elif reuse_scene_id is not None:
                recommended = "reuse"
                reason = f"This continues the same named subject as Scene #{reuse_scene_id}; hold the image and vary its crop or motion."
            elif has_graphic_content:
                recommended = "graphic"
                reason = "A date, metric, or comparison is present; a graphic can make the information easier to scan."
            else:
                recommended = "generated"
                reason = "Use an illustrative generated image for this scene."

        plans.append({
            "scene_id": scene_id,
            "recommended": recommended,
            "selected": recommended,
            "reason": reason,
            "reuse_scene_id": reuse_scene_id,
        })

    ai_used = False
    if client and len(scenes) > 1:
        # Only ask about immediate neighbors. Deterministic guardrails below
        # keep key beats, authentic media, presenters and graphics distinct.
        pair_scenes = []
        pair_ids = []
        for index in range(1, len(scenes)):
            prev, cur = scenes[index - 1], scenes[index]
            prev_plan, cur_plan = plans[index - 1], plans[index]
            if prev_plan["recommended"] in ("presenter", "authentic", "graphic") or cur_plan["recommended"] in ("presenter", "authentic", "graphic"):
                continue
            if _is_key_moment(cur):
                continue
            pair_ids.append(int(_value(cur, "scene_id", index + 1)))
            pair_scenes.append({
                "previous_scene": {
                    "scene_id": int(_value(prev, "scene_id", index)),
                    "section": str(_value(prev, "section", "")),
                    "narration": str(_value(prev, "narration", ""))[:900],
                    "visual_description": str(_value(prev, "visual_description", ""))[:400],
                },
                "current_scene": {
                    "scene_id": int(_value(cur, "scene_id", index + 1)),
                    "section": str(_value(cur, "section", "")),
                    "narration": str(_value(cur, "narration", ""))[:900],
                    "visual_description": str(_value(cur, "visual_description", ""))[:400],
                },
            })

        if pair_scenes:
            prompt = (
                f"Video topic: {topic}\nJudge whether each current scene can use the same underlying still image as its immediately previous scene. "
                "Recommend reuse only when the same visual subject, moment, and setting can honestly illustrate both narration beats; "
                "different wording about the same broad topic is not enough. Say no for a new action, location, time, reveal, contrast, "
                "or any change that deserves a distinct visual. Return JSON exactly as {\"pairs\":[{\"scene_id\":2,\"reuse_previous\":true,\"reason\":\"short reason\"}]}. "
                "Include every requested current scene id exactly once.\nPairs:\n" + json.dumps(pair_scenes, ensure_ascii=False)
            )

            def validate(result: Any) -> dict[int, dict[str, Any]]:
                items = result.get("pairs") if isinstance(result, dict) else None
                if not isinstance(items, list):
                    raise ValueError("Expected pairs list")
                resolved = {}
                for item in items:
                    sid = int(item["scene_id"])
                    if sid in resolved or sid not in pair_ids or not isinstance(item.get("reuse_previous"), bool):
                        raise ValueError("Invalid or duplicate scene id / reuse decision")
                    resolved[sid] = item
                if set(resolved) != set(pair_ids):
                    raise ValueError("Pair decisions do not cover requested scenes")
                return resolved

            try:
                decisions = client.json(prompt, system="You are a conservative documentary continuity editor. Protect visual variety and factual clarity.", temperature=0.1, max_tokens=1800, validate=validate)
                ai_used = True
                for index in range(1, len(scenes)):
                    cur = scenes[index]
                    sid = int(_value(cur, "scene_id", index + 1))
                    decision = decisions.get(sid)
                    if not decision:
                        continue
                    if decision["reuse_previous"] and plans[index]["recommended"] not in ("presenter", "authentic") and not _is_key_moment(cur):
                        plans[index].update({
                            "recommended": "reuse",
                            "reuse_scene_id": int(_value(scenes[index - 1], "scene_id", index)),
                            "reason": str(decision.get("reason") or "Adjacent narration continues the same visual moment.")[:240],
                        })
                    elif plans[index]["recommended"] == "reuse":
                        plans[index].update({"recommended": "generated", "reuse_scene_id": None,
                                             "reason": str(decision.get("reason") or "The narration introduces a distinct visual beat.")[:240]})
                    plans[index]["selected"] = plans[index]["recommended"]
            except Exception as exc:
                # Keep deterministic recommendations if the optional planning
                # call is unavailable; image generation must remain usable.
                log.warning("AI adjacent-scene reuse review failed; keeping deterministic visual plan: %s", exc)
    for plan in plans:
        plan["ai_reviewed"] = ai_used
    return plans
