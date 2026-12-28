"""Documentary Pipeline: 16:9 documentary production pipeline."""

from __future__ import annotations



import json
import math

import os

import random

import re

import shutil

import time

from datetime import datetime

from pathlib import Path

from typing import Callable, Optional



from agents.animation_selector import select_for_animation

from agents.prompt_generator import generate_prompts, project_style

from agents.researcher import research

from agents.scene_planner import direct_scenes, segment, visual_bible

from agents.script_writer import script_markdown, strip_narration_timing_headers, write_script

from agents.prompts_common import merge_negative_prompts, UNIVERSAL_QUALITY_NEGATIVE
from core.base_pipeline import BasePipeline, PipelineCancelled, apply_presenter_placement, is_avatar_overlapping_scene

from core.config import ROOT, get_secret, load_providers, load_settings

from core.logging_setup import log

from core.models import STAGES, Asset, Scene, Status
from core.narration_text import normalize_spoken_narration, normalize_script_narration

from core.project_manager import Project, now

from core.versioning import record_stage_version

from generators.voice_generator import default_profile_name, load_profile, synthesize, list_profiles

from providers.images import ImageRequest, get_image_provider

from providers.video import get_video_provider

from rendering.ffmpeg_renderer import project_timeline

from rendering.transitions import total_length


def _creator_json_dossier(raw: str, *, preserve_narration: bool = False) -> tuple[dict, dict] | None:
    """Return compatible research and script artifacts from a Creator JSON dossier."""
    if not raw:
        return None
    start = raw.find("{")
    if start < 0:
        return None
    try:
        dossier, _ = json.JSONDecoder().raw_decode(raw[start:])
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(dossier, dict) or not dossier.get("main_question"):
        return None

    raw_script = dossier.get("script")
    sections = []
    if isinstance(raw_script, list):
        sections = [
            {"name": str(item.get("name") or item.get("section") or f"Part {i + 1}"),
             "text": str(item.get("text") or "").strip()}
            for i, item in enumerate(raw_script) if isinstance(item, dict) and item.get("text")
        ]
    elif isinstance(raw_script, dict) and isinstance(raw_script.get("sections"), list):
        sections = [
            {"name": str(item.get("name") or item.get("section") or f"Part {i + 1}"),
             "text": str(item.get("text") or "").strip()}
            for i, item in enumerate(raw_script["sections"]) if isinstance(item, dict) and item.get("text")
        ]
    elif isinstance(raw_script, str) and raw_script.strip():
        script_text = raw_script.strip()
        headings = list(re.finditer(r"(?m)^【([^】\n]+)】\s*\n", script_text))
        if headings:
            for i, heading in enumerate(headings):
                end = headings[i + 1].start() if i + 1 < len(headings) else len(script_text)
                section_text = script_text[heading.end():end].strip()
                if section_text:
                    sections.append({"name": heading.group(1).strip(), "text": section_text})
        else:
            sections = [{"name": "旁白", "text": script_text}]
    if not sections:
        return None

    if not preserve_narration:
        for section in sections:
            section["text"] = normalize_spoken_narration(strip_narration_timing_headers(section["text"]))
    sections = [section for section in sections if section["text"]]
    if not sections:
        return None

    research = {key: dossier.get(key) for key in (
        "main_question", "audience", "narrative_angle", "emotional_arc", "memorable_moments",
        "key_concepts", "misconceptions", "interesting_facts", "narrative_structure", "sources",
    ) if key in dossier}
    research.setdefault("narrative_structure", [])
    research.setdefault("key_concepts", [])
    research.setdefault("misconceptions", [])
    research.setdefault("interesting_facts", [])
    research.setdefault("sources", [])
    research["mode"] = "creator_json_import"
    world_setting = dossier.get("world_setting")
    research["world_setting"] = world_setting if isinstance(world_setting, dict) else {}
    for key in ("temporal_era", "environment_reality", "key_settings", "ensemble_specs"):
        value = research["world_setting"].get(key)
        if isinstance(value, (dict, list)):
            research["world_setting"][key] = json.dumps(value, ensure_ascii=False)
        elif value is not None and not isinstance(value, str):
            research["world_setting"][key] = str(value)
    if not isinstance(research["world_setting"].get("negative_anachronisms"), list):
        research["world_setting"]["negative_anachronisms"] = []

    from agents.script_writer import words
    word_count = sum(words(section["text"]) for section in sections)
    try:
        target_word_count = int(dossier.get("target_words") or word_count)
    except (TypeError, ValueError):
        target_word_count = word_count
    imported_script = {
        "topic": dossier.get("title") or dossier.get("topic") or "",
        "title": dossier.get("title") or dossier.get("topic") or "",
        "sections": sections,
        "word_count": word_count,
        "target_words": target_word_count,
        "creator_supplied": True,
    }
    imported_script["taiwan_mandarin_verified"] = False
    return research, imported_script





class DocumentaryPipeline(BasePipeline):

    """Dedicated Pipeline for 16:9 Widescreen Documentary Videos."""

    def _pause_for_prompt_handoff(self, stage_name: str) -> None:
        """Pause before a stage configured for Antigravity/Codex prompt handoff ($0 LLM tokens)."""
        from core.prompt_handoff import build_stage_prompt

        res = build_stage_prompt(self.p, stage_name)
        with self.p.lock:
            self.p.data.settings["pending_prompt_handoff"] = {
                "stage": stage_name,
                "task": stage_name,
                "prompt_path": res["prompt_path"],
                "prompt": res["prompt"],
            }
            self.p.set_stage(stage_name, Status.PENDING)
            self.p.data.state = "paused"
            self.p.data.activity = (
                f"Paused before {stage_name}: copy the Antigravity/Codex prompt from the Webapp UI "
                "(zero paid LLM tokens)."
            )
            self.p.save()
        log.info("Paused DocumentaryPipeline[%s] before '%s' for Antigravity/Codex prompt handoff", self.p.id, stage_name)

    # ---------------- Stage 1: Research ----------------

    def _run_research(self) -> None:



        st = self.p.stage("research")



        if st.status == Status.COMPLETED and self.p.path("research", "research.json").exists():



            return



        if self._cancel_flag: raise PipelineCancelled()







        t0 = time.perf_counter()



        self.p.activity("Stage 1/10: Analyzing topic & researching...")



        self.p.set_stage("research", Status.RUNNING)



        cfg = self.p.settings



        res_prov = self.get_stage_model("research")



        user_research = cfg.get("user_research") or self.p.data.settings.get("user_research") or ""



        research_mode = cfg.get("research_mode") or self.p.data.settings.get("research_mode", "auto")

        imported = _creator_json_dossier(user_research)
        if imported:
            research_data, imported_script = imported
            imported_script["topic"] = imported_script["topic"] or self.p.data.topic
            imported_script["title"] = imported_script["title"] or self.p.data.topic
            self.p.activity("Stage 1/10: Using Creator JSON dossier and supplied script...")
            self.p.write_json("research/research.json", research_data)
            self.p.write_json("script/imported_script.json", imported_script)
            self.p.write_text("research/user_research.md", f"# User-Submitted Research JSON\n\n{user_research.strip()}\n")
            self.p.data.title = imported_script["title"] or self.p.data.topic
            self.p.set_stage("research", Status.COMPLETED, done=1, total=1, duration_override=0.1)
            self.p.save()
            log.info("Imported Creator JSON dossier and supplied script; skipped Stage 1 generation")
            return

        from core.prompt_handoff import is_prompt_handoff_provider
        if is_prompt_handoff_provider(res_prov):
            self._pause_for_prompt_handoff("research")
            return







        enabled = bool(cfg.get("script", {}).get("research_enabled", False)) or (res_prov in ("gemini_search", "gemini_4_carbon", "gemini-4-hydrogen", "gemini_4_hydrogen", "gemini-4-neon", "gemini_4_neon"))



        if user_research and research_mode == "user_only":



            enabled = False







        lang = cfg.get("video", {}).get("language", "Traditional Chinese")



        dur_mins = float(cfg.get("video", {}).get("duration_minutes", 5.0))



        # Smart World Setting Preservation: check if user previously customized world_setting
        existing_res = self.p.read_json("research/research.json", {})
        existing_ws = existing_res.get("world_setting") if isinstance(existing_res, dict) else None
        has_custom_ws = bool(
            existing_ws and any([
                existing_ws.get("temporal_era", "").strip() not in ("", "Contemporary"),
                existing_ws.get("environment_reality", "").strip() not in ("", "Realistic authentic environment"),
                existing_ws.get("key_settings", "").strip(),
                existing_ws.get("ensemble_specs", "").strip(),
                existing_ws.get("negative_anachronisms"),
            ])
        )

        try:



            res = research(



                self.p.data.topic,



                lang,



                enabled,



                self._track_llm_request,



                duration_minutes=dur_mins,



                provider_override=res_prov,



                user_research=user_research if user_research.strip() else None,



                research_mode=research_mode,
                world_setting_override=existing_ws if has_custom_ws else None,



            )



            self.p.write_json("research/research.json", res)

            # Double-check fact validity, purge PRC sources, and generate fact verification reports
            try:
                from core.fact_checker import verify_project_facts
                from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff
                fact_check_prov = self.get_stage_model("fact_check", "openai_compat")
                if _is_handoff(fact_check_prov):
                    verify_project_facts(self.p, client=False)
                else:
                    verify_project_facts(self.p, on_request=self._track_llm_request, provider_override=fact_check_prov)
            except Exception as fce:
                log.warning("Stage 1 fact verification report generation failed: %s", fce)

            # Identify key characters and discover authentic online media
            try:
                self.p.activity("Stage 1/10: Identifying key characters & discovering authentic online media...")
                from core.character_detector import scan_and_populate_project_characters
                scan_and_populate_project_characters(self.p)
            except Exception as ce:
                log.warning("Stage 1 character media discovery failed: %s", ce)



            if user_research and user_research.strip() and not (self.p.path("research", "user_research.md")).exists():



                self.p.write_text("research/user_research.md", f"# User-Submitted Research\n\n{user_research.strip()}\n")



            elapsed = round(max(0.1, time.perf_counter() - t0), 1)



            self.p.set_stage("research", Status.COMPLETED, done=1, total=1, duration_override=elapsed)



            log.info("Research complete for %s in %.1fs (provider=%s, user_research=%s)", self.p.id, elapsed, res_prov, bool(user_research))



        except Exception as e:



            self.p.set_stage("research", Status.FAILED, error=str(e))



            raise





    # ---------------- Stage 2: Script ----------------

    def _run_script(self) -> None:



        st = self.p.stage("script")



        if st.status == Status.COMPLETED and self.p.path("script", "script.json").exists():



            return



        if self._cancel_flag: raise PipelineCancelled()







        t0 = time.perf_counter()



        self.p.activity("Stage 2/10: Generating narration script...")



        self.p.set_stage("script", Status.RUNNING)



        cfg = self.p.settings



        scr_prov = self.get_stage_model("script")



        res = self.p.read_json("research/research.json", {})



        partial = self.p.read_json("script/script.json", {})







        def on_sec(cur):



            self.p.write_json("script/script.json", cur)







        try:



            imported_script = self.p.read_json("script/imported_script.json")
            if imported_script and imported_script.get("creator_supplied"):
                scr = normalize_script_narration(imported_script)
                self.p.activity("Stage 2/10: Using Creator-supplied script...")
                self.p.write_json("script/script.json", scr)
                self.p.write_json("script/script_original.json", scr)
                self.p.write_json("script/script_final.json", scr)
                markdown = script_markdown(scr)
                self.p.write_text("script/script.md", markdown)
                self.p.write_text("script/script_original.md", markdown)
                self.p.write_text("script/script_final.md", markdown)
                try:
                    self.p.activity("Stage 2/10: Verifying facts in Creator-supplied script...")
                    from core.fact_checker import verify_script_facts
                    from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff
                    fact_check_prov = self.get_stage_model("fact_check", "openai_compat")
                    if _is_handoff(fact_check_prov):
                        verify_script_facts(self.p, client=False, auto_patch=False)
                    else:
                        verify_script_facts(
                            self.p,
                            on_request=self._track_llm_request,
                            provider_override=fact_check_prov,
                            auto_patch=False,
                        )
                except Exception as fce:
                    log.warning("Creator-supplied script fact verification failed: %s", fce)
                self.p.data.title = scr.get("title", self.p.data.topic)
                self.p.set_stage("script", Status.COMPLETED, done=scr["word_count"], total=scr["target_words"], duration_override=0.1)
                self.p.save()
                log.info("Used Creator-supplied script; completed non-patching factual verification")
                return

            from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff_scr
            if _is_handoff_scr(scr_prov):
                self._pause_for_prompt_handoff("script")
                return

            scr = write_script(self.p.data.topic, res, cfg, self._track_llm_request, partial=partial, on_section=on_sec, provider_override=scr_prov)



            self.p.write_json("script/script.json", scr)



            self.p.path("script", "script.md").write_text(script_markdown(scr), encoding="utf-8")
            self.p.write_json("script/script_original.json", scr)
            self.p.path("script", "script_original.md").write_text(script_markdown(scr), encoding="utf-8")
            self.p.write_json("script/script_final.json", scr)
            self.p.path("script", "script_final.md").write_text(script_markdown(scr), encoding="utf-8")

            # Stage 2: Fact check script against research dossier to catch hallucinations and invalid multipliers
            try:
                self.p.activity("Stage 2/10: Verifying script factual grounding & numbers...")
                from core.fact_checker import verify_script_facts
                from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff
                fact_check_prov = self.get_stage_model("fact_check", "openai_compat")
                if _is_handoff(fact_check_prov):
                    verify_script_facts(self.p, client=False, auto_patch=False)
                else:
                    verify_script_facts(
                        self.p,
                        on_request=self._track_llm_request,
                        provider_override=fact_check_prov,
                        auto_patch=not bool(cfg.get("user_research")),
                    )
            except Exception as fce:
                log.warning("Stage 2 script fact verification failed: %s", fce)

            self.p.data.title = scr.get("title", self.p.data.topic)



            elapsed = round(max(0.1, time.perf_counter() - t0), 1)



            self.p.set_stage("script", Status.COMPLETED, done=scr.get("word_count", 0), total=scr.get("target_words", 0), duration_override=elapsed)



            self.p.save()



            log.info("Script complete: %d words in %.1fs (provider=%s)", scr.get("word_count", 0), elapsed, scr_prov)



        except Exception as e:



            self.p.set_stage("script", Status.FAILED, error=str(e))



            raise







    # ---------------- Stage 3: Scene Planning ----------------





    # ---------------- Stage 3: Scenes ----------------

    def _run_scenes(self) -> None:



        st = self.p.stage("scenes")



        if st.status == Status.COMPLETED and self.p.path("scenes", "scenes.json").exists() and self.p.scenes:



            return



        if self._cancel_flag: raise PipelineCancelled()







        t0 = time.perf_counter()



        self.p.activity("Stage 3/10: Storyboarding & scene segmentation...")



        self.p.set_stage("scenes", Status.RUNNING)



        cfg = self.p.settings



        scr = self.p.read_json("script/script.json")



        if not scr or not scr.get("sections"):



            raise RuntimeError("Cannot plan scenes without script")







        sc_cfg = cfg.get("scenes", {})



        wpm = float(cfg.get("script", {}).get("speech_rate_wpm", 150))



        avg_d = float(sc_cfg.get("average_duration", 8.0))



        min_d = float(sc_cfg.get("minimum_duration", 4.0))



        max_d = float(sc_cfg.get("maximum_duration", 14.0))







        raw = segment(scr["sections"], wpm, avg_d, min_d, max_d, seed=len(self.p.id))



        self.p.progress("scenes", 0, len(raw))







        from providers.llm import LLMClient



        scenes_prov = self.get_stage_model("scenes")

        from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff_sc
        if _is_handoff_sc(scenes_prov):
            self._pause_for_prompt_handoff("scenes")
            return

        client = LLMClient("scene_planning", self._track_llm_request, provider_override=scenes_prov)



        script_full = " ".join(s["text"] for s in scr["sections"])



        bible = visual_bible(self.p.data.topic, script_full, client)



        self.p.write_json("scenes/visual_bible.json", bible)







        def on_prog(done, total):
            self.p.progress("scenes", done, total)

        res_data = self.p.read_json("research/research.json", {})
        world_setting = res_data.get("world_setting") if isinstance(res_data, dict) else None

        try:
            scenes = direct_scenes(self.p.data.topic, raw, bible, cfg, client, progress=on_prog, world_setting=world_setting)

            # Scene planning rebuilds Scene objects. Preserve per-scene voice metadata
            # so rerunning downstream stages can reuse unchanged TTS audio.
            previous_scenes = {s.scene_id: s for s in self.p.scenes}
            for scene in scenes:
                previous = previous_scenes.get(scene.scene_id)
                if previous and previous.narration.strip() == scene.narration.strip():
                    scene.voice_profile = previous.voice_profile
                    scene.audio = previous.audio.model_copy(deep=True)
                    scene.audio_duration = previous.audio_duration



            placement = self.p.data.settings.get("presenter_placement")



            if not placement and self.p.data.settings.get("auto_presenter", False):



                placement = "intro"



            def_avatar = self.p.data.settings.get("default_avatar")
            proj_vp = self.p.data.settings.get("voice_profile") or self.p.settings.get("voice_profile")

            if placement:

                scenes = apply_presenter_placement(scenes, placement, def_avatar, project_voice_profile=proj_vp)



            self.p.set_scenes(scenes)

            # Automatically enforce >= 90% real images/footage for scenes mentioning ALL identified characters
            try:
                auto_stock_mode = self.p.data.settings.get("images", {}).get("auto_stock_mode") or self.p.settings.get("auto_stock_mode", "balanced")
                enforce_character_real_ratio = self.p.data.settings.get("images", {}).get("enforce_character_real_ratio", True)
                if enforce_character_real_ratio and auto_stock_mode not in ("disabled", "off"):
                    from core.character_detector import enforce_all_characters_real_image_ratio
                    character_real_ratio = self.p.data.settings.get("images", {}).get("character_real_ratio", 0.9)
                    enforce_all_characters_real_image_ratio(self.p, ratio=character_real_ratio)
            except Exception as enf_err:
                log.warning("Auto enforcement of 90% real images for characters skipped: %s", enf_err)

            # Configurable Hook Module: select core conflict, budget 12s, avoid repeated narration, 5s claim
            try:
                hook_cfg = self.p.data.settings.get("hook") or self.p.settings.get("hook") or {}
                if hook_cfg.get("enabled", True):
                    from core.hook_module import apply_hook_module_to_project
                    apply_hook_module_to_project(self.p)
            except Exception as hook_err:
                log.warning("Hook module generation skipped: %s", hook_err)



            elapsed = round(max(0.1, time.perf_counter() - t0), 1)



            self.p.set_stage("scenes", Status.COMPLETED, done=len(scenes), total=len(scenes), duration_override=elapsed)



            log.info("Scene planning complete: %d scenes in %.1fs (provider=%s)", len(scenes), elapsed, scenes_prov)



        except Exception as e:



            self.p.set_stage("scenes", Status.FAILED, error=str(e))



            raise







    # ---------------- Stage 4: Visual Prompts ----------------





    # ---------------- Stage 4: Prompts ----------------

    def _run_prompts(self) -> None:
        cfg = self.p.settings
        seed = int(self.p.data.settings.get("seed", 12345))
        style_settings = dict(cfg)
        style_settings["visual_styles"] = load_settings().get("visual_styles", {})
        style = project_style(style_settings, seed)
        old_style = self.p.data.style or {}
        style_fields = ("key", "style", "lighting", "lens", "mood", "negative", "aspect_ratio")
        style_changed = bool(old_style) and any(old_style.get(field) != style.get(field) for field in style_fields)

        st = self.p.stage("prompts")
        scenes = self.p.scenes
        if not scenes:
            raise RuntimeError("No scenes available to prompt")

        existing_raw = self.p.read_json("prompts/image_prompts.json", [])
        existing_by_id = (
            {item["scene_id"]: item for item in existing_raw if isinstance(item, dict) and "scene_id" in item}
            if isinstance(existing_raw, list)
            else {}
        )
        manual_scene_ids = {
            s.scene_id for s in scenes
            if s.is_manual_upload or (s.image.meta or {}).get("is_manual_upload") or (s.image.meta or {}).get("source") == "manual_upload"
        }
        prompt_style_mismatch_ids = {
            s.scene_id for s in scenes
            if s.scene_id not in manual_scene_ids
            and (existing_by_id.get(s.scene_id) or {}).get("style_key") != style.get("key")
        }
        has_stale_prompts = any((s.image.meta or {}).get("prompt_stale") for s in scenes)
        if (
            st.status == Status.COMPLETED
            and self.p.path("prompts", "image_prompts.json").exists()
            and not style_changed
            and not prompt_style_mismatch_ids
            and not has_stale_prompts
        ):
            return
        if self._cancel_flag:
            raise PipelineCancelled()

        t0 = time.perf_counter()
        self.p.activity("Stage 4/10: Creating image generation prompts...")
        self.p.set_stage("prompts", Status.RUNNING)

        from rendering.ffmpeg_renderer import scene_has_real_image

        scenes_needing_prompts = [
            s for s in scenes
            if s.scene_id not in manual_scene_ids
            and (style_changed or s.scene_id in prompt_style_mismatch_ids or not scene_has_real_image(self.p, s))
        ]

        if not scenes_needing_prompts:
            out_prompts = []
            for s in scenes:
                prompt_text = self._ensure_stub_prompt_for_scene(s)
                entry = existing_by_id.get(s.scene_id) or {
                    "scene_id": s.scene_id,
                    "prompt": prompt_text,
                    "visual_prompt": prompt_text,
                    "negative": s.negative_prompt or "",
                    "seed": s.seed,
                    "parts": {"subject": prompt_text},
                }
                entry["prompt"] = entry.get("prompt") or prompt_text
                entry["visual_prompt"] = entry.get("visual_prompt") or entry["prompt"]
                out_prompts.append(entry)

            self.p.write_json("prompts/image_prompts.json", out_prompts)
            self.p.save_scenes()
            self.p.set_stage("prompts", Status.COMPLETED, done=len(scenes), total=len(scenes), duration_override=0.0)
            log.info("Skipped Stage 4 LLM prompts: all %d scenes already have real images.", len(scenes))
            return

        bible = self.p.read_json("scenes/visual_bible.json", {"entities": []})
        from providers.llm import LLMClient
        prompts_prov = self.get_stage_model("prompts")
        from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff_pr
        if _is_handoff_pr(prompts_prov):
            self._pause_for_prompt_handoff("prompts")
            return
        client = LLMClient("prompt_generation", self._track_llm_request, provider_override=prompts_prov)

        def on_prog(done, total):
            self.p.progress("prompts", done, total)

        res_data = self.p.read_json("research/research.json", {})
        world_setting = res_data.get("world_setting") if isinstance(res_data, dict) else None

        try:
            generated = generate_prompts(
                scenes_needing_prompts,
                style,
                bible,
                client,
                batch=int(cfg.get("scenes", {}).get("llm_batch_size", 8)),
                progress=on_prog,
                topic=self.p.data.topic,
                world_setting=world_setting,
            )
            self.p.data.style = style
            generated_by_id = {item["scene_id"]: item for item in generated if isinstance(item, dict) and "scene_id" in item}

            out_prompts = []
            for s in scenes:
                if s.scene_id in generated_by_id:
                    out_prompts.append(generated_by_id[s.scene_id])
                else:
                    prompt_text = self._ensure_stub_prompt_for_scene(s)
                    entry = existing_by_id.get(s.scene_id) or {
                        "scene_id": s.scene_id,
                        "prompt": prompt_text,
                        "visual_prompt": prompt_text,
                        "negative": s.negative_prompt or "",
                        "seed": s.seed,
                        "parts": {"subject": prompt_text},
                    }
                    entry["prompt"] = entry.get("prompt") or prompt_text
                    entry["visual_prompt"] = entry.get("visual_prompt") or entry["prompt"]
                    out_prompts.append(entry)

            self.p.write_json("prompts/image_prompts.json", out_prompts)
            for s in scenes:
                if s.scene_id not in generated_by_id:
                    continue
                s.image.meta = dict(s.image.meta or {})
                prompt_stale = bool(s.image.meta.pop("prompt_stale", False))
                prompt_style_mismatch = s.scene_id in prompt_style_mismatch_ids
                if not (style_changed or prompt_stale or prompt_style_mismatch):
                    continue
                if s.is_manual_upload or (s.image.meta or {}).get("is_manual_upload") or (s.image.meta or {}).get("source") == "manual_upload":
                    continue
                s.image.status = Status.PENDING
                s.image.error = None
                s.image.meta["image_outdated"] = True
            self.p.save_scenes()
            elapsed = round(max(0.1, time.perf_counter() - t0), 1)
            self.p.set_stage("prompts", Status.COMPLETED, done=len(out_prompts), total=len(out_prompts), duration_override=elapsed)
            log.info(
                "Visual prompts complete for %d/%d scenes (%d skipped with existing images) in %.1fs",
                len(scenes_needing_prompts),
                len(scenes),
                len(scenes) - len(scenes_needing_prompts),
                elapsed,
            )
        except Exception as e:
            self.p.set_stage("prompts", Status.FAILED, error=str(e))
            raise







    # ---------------- Stage 5: Image Generation ----------------





    # ---------------- Stage 5: Images ----------------

    def _ensure_stage14_character_real_media(self) -> None:
        """Identify characters and enforce real-photo ratio for Stage 1-4 imports before Stage 5."""
        res_data = self.p.read_json("research/research.json", {})
        if not isinstance(res_data, dict) or res_data.get("mode") != "documentary-stage1-4-v1":
            return

        img_settings = self.p.data.settings.get("images") or {}
        enforce_character_real_ratio = bool(img_settings.get("enforce_character_real_ratio", True))
        auto_stock_mode = img_settings.get("auto_stock_mode") or self.p.settings.get("auto_stock_mode", "balanced")
        character_real_ratio = float(img_settings.get("character_real_ratio", 0.9))
        already_applied = bool(img_settings.get("stage14_character_real_ratio_applied"))

        if (
            already_applied
            or not enforce_character_real_ratio
            or auto_stock_mode in ("disabled", "off")
            or character_real_ratio <= 0
        ):
            return

        try:
            self.p.activity("Stage 5/10: Identifying key characters & sourcing real historical media...")
            from core.character_detector import (
                scan_and_populate_project_characters,
                enforce_all_characters_real_image_ratio,
            )

            scan_and_populate_project_characters(self.p, force=True)
            enforce_all_characters_real_image_ratio(self.p, ratio=character_real_ratio)
            self.p.data.settings.setdefault("images", {})["stage14_character_real_ratio_applied"] = True
            self.p.save()
        except Exception as enf_err:
            log.warning("Stage 1-4 character real-photo enforcement skipped: %s", enf_err)

    def _run_images(self) -> None:

        self._ensure_stage14_character_real_media()

        scenes = self.p.active_scenes()

        if self.p.data.settings.get("images", {}).get("reuse_adjacent_scenes"):
            from core.visual_plan import build_visual_plan

            automatic_plan = build_visual_plan(scenes, topic=self.p.data.topic)
            for index, plan in enumerate(automatic_plan):
                scene = scenes[index]
                scene.meta = dict(scene.meta or {})
                saved = dict(scene.meta.get("visual_plan") or {})
                if saved.get("selected") in ("generated", "authentic", "reuse", "graphic", "presenter"):
                    continue
                if plan["recommended"] != "reuse" or index == 0:
                    continue
                source = scenes[index - 1]
                if is_avatar_overlapping_scene(self.p, scene, index, scenes) or is_avatar_overlapping_scene(self.p, source, index - 1, scenes):
                    continue
                saved.update({
                    "version": 1,
                    **plan,
                    "selected": "reuse",
                    "previous_ai_video": bool(scene.ai_video),
                    "applied": True,
                })
                scene.meta["visual_plan"] = saved
                scene.ai_video = False
            self.p.save_scenes()
            self.p.save()



        total = len(scenes)



        done = self._completed_image_count(scenes)



        if done == total and total > 0:

            st = self.p.stage("images")

            if st.status != Status.COMPLETED:

                self.p.set_stage("images", Status.COMPLETED, done=total, total=total, duration_override=st.duration_seconds or None)

            return

        t0 = time.perf_counter()



        prev_dur = self.p.stage("images").duration_seconds if done > 0 else 0.0



        self.p.set_stage("images", Status.RUNNING, done=done, total=total)



        cfg = self.p.settings



        img_cfg = cfg.get("images", {})



        fallback_name = img_cfg.get("fallback_provider", "placeholder")



        default_model = img_cfg.get("provider", "comfyui")



        current_model_name = self.get_stage_model("images") or default_model







        provider, current_model_name = self._resolve_image_provider(current_model_name, fallback_name)

















        width = int(img_cfg.get("width") or cfg.get("video", {}).get("width") or 1920)
        height = int(img_cfg.get("height") or cfg.get("video", {}).get("height") or 1080)

        steps = int(img_cfg.get("steps", 25))



        cfg_val = float(img_cfg.get("cfg", 6.5))



        retries = int(img_cfg.get("retries", 2))
        from core.media_dedup import (
            get_project_media_registry,
            is_media_in_cooldown,
            pick_best_media_candidate,
            extract_canonical_media_id,
            DEFAULT_MIN_SCENE_DISTANCE,
        )
        media_registry = get_project_media_registry(scenes)
        batch_pending = []
        reuse_pending: list[tuple[Scene, int]] = []

        try:
            for idx, s in enumerate(scenes):
                if self._cancel_flag: raise PipelineCancelled()

                img_path = self.p.path("images", f"{s.tag}.png")

                # If avatar mode is selected, detect where avatar appearances are overlapping scenes:
                # Do not generate images for those scenes to save tokens.
                if is_avatar_overlapping_scene(self.p, s, idx, scenes):
                    log.info("Stage 5 Scene %d: Detected avatar presenter appearance. Skipping AI image generation to save tokens.", s.scene_id)
                    s.is_presenter = True
                    if s.visual_type not in ("talking_head", "talking_actor"):
                        s.visual_type = "talking_head"
                    if not s.avatar_profile:
                        s.avatar_profile = (self.p.data.settings or {}).get("default_avatar") or self.p.settings.get("default_avatar")

                    # Copy avatar portrait as local visual asset if image doesn't exist
                    if not img_path.exists() or img_path.stat().st_size == 0 or (s.image and s.image.meta and s.image.meta.get("provider") == "placeholder"):
                        av_name = s.avatar_profile
                        try:
                            from generators.avatar_generator import AVATARS_DIR, load_avatar
                            av_data = load_avatar(av_name) if av_name else None
                            portrait_src = None
                            if av_data and av_data.get("image_filename"):
                                cand = AVATARS_DIR / av_name / av_data["image_filename"]
                                if cand.exists():
                                    portrait_src = cand
                            if not portrait_src and av_name:
                                cand2 = AVATARS_DIR / av_name / "portrait.png"
                                if cand2.exists():
                                    portrait_src = cand2
                            if portrait_src and portrait_src.exists():
                                shutil.copy2(str(portrait_src), str(img_path))
                        except Exception as cp_err:
                            log.warning("Could not copy avatar portrait for scene %d: %s", s.scene_id, cp_err)

                    s.image.status = Status.COMPLETED
                    s.image.path = self.p.rel(img_path) if img_path.exists() else None
                    s.image.error = None
                    s.image.meta = {
                        "provider": "avatar_presenter",
                        "skipped": True,
                        "avatar_overlap": True,
                        "avatar_profile": s.avatar_profile,
                        "reason": "Avatar presenter scene (AI image generation skipped to save tokens)",
                    }
                    try:
                        from core.versioning import record_scene_image_take
                        if s.image.path:
                            record_scene_image_take(self.p, s.scene_id, s.image.path, "avatar_presenter", s.prompt or "", "avatar_portrait")
                    except Exception:
                        pass

                    self.p.save_scenes()
                    done = sum(1 for sc in scenes if sc.image.status == Status.COMPLETED)
                    self.p.progress("images", done, total)
                    continue

                visual_plan = (s.meta or {}).get("visual_plan") or {}
                if visual_plan.get("selected") == "reuse" and visual_plan.get("reuse_scene_id") is not None:
                    reuse_pending.append((s, int(visual_plan["reuse_scene_id"])))
                    s.image.status = Status.PENDING
                    s.image.error = None
                    continue

                # Skip if already generated (unless it was only a fallback placeholder)
                if s.image.status == Status.COMPLETED and img_path.exists() and img_path.stat().st_size > 1000:
                    is_placeholder = bool(s.image.meta and s.image.meta.get("provider") == "placeholder")
                    if not (is_placeholder and current_model_name != "placeholder"):
                        from core.image_utils import imprint_ai_image_label, is_ai_created_image
                        if is_ai_created_image(s) and not (s.image.meta or {}).get("ai_imprinted"):
                            try:
                                imprint_ai_image_label(img_path, img_path)
                                s.image.meta = dict(s.image.meta or {})
                                s.image.meta["ai_imprinted"] = True
                                s.image.meta["is_ai"] = True
                                self.p.save_scenes()
                            except Exception as ex:
                                log.debug("imprint_ai_image_label note: %s", ex)
                        continue







                # Dynamic check: did the user switch the image engine between scenes?



                latest_model_name = self.get_stage_model("images") or img_cfg.get("provider", "comfyui")



                if latest_model_name != current_model_name:



                    log.info("Dynamic image engine switch between scenes: '%s' -> '%s' (Scene %d/%d)",



                             current_model_name, latest_model_name, s.scene_id, total)



                    self.p.activity(f"Stage 5/10: Switching engine to {latest_model_name} for scene {s.scene_id}...")



                    



                    # If switching away from ComfyUI, free GPU VRAM immediately



                    if current_model_name == "comfyui":



                        try:



                            provider.release()



                        except Exception:



                            pass



                    



                    new_prov = get_image_provider(latest_model_name, self.p.settings)



                    new_avail, new_reason = new_prov.available()



                    if new_avail:



                        provider = new_prov



                        current_model_name = latest_model_name



                        log.info("Successfully switched image provider to '%s' for scene %d", provider.name, s.scene_id)



                    else:



                        log.warning("Requested model '%s' unavailable (%s); continuing with '%s'",



                                    latest_model_name, new_reason, current_model_name)







                self.p.activity(f"Stage 5/10: Generating image {s.scene_id}/{total} ({provider.name})...")



                s.image.status = Status.RUNNING



                self.p.save_scenes()







                def _on_img_step(step_val: int, max_steps: int, st_txt: str = "sampling"):



                    try:



                        from api_server import update_image_progress



                        update_image_progress(self.p.id, s.scene_id, step_val, max_steps, st_txt)



                    except Exception as ex:



                        log.debug("on_img_step note: %s", ex)







                raw_prompt = s.prompt or s.visual_description



                if raw_prompt and re.search(r"[\u4e00-\u9fff]", raw_prompt):



                    try:



                        from agents.prompt_generator import translate_to_english_for_sdxl



                        raw_prompt = translate_to_english_for_sdxl(raw_prompt)



                        s.prompt = raw_prompt



                        self.p.save_scenes()



                    except Exception as ex:



                        log.warning("Failed to translate prompt to English in pipeline: %s", ex)







                curr_neg = merge_negative_prompts((s.negative_prompt or "").strip(), UNIVERSAL_QUALITY_NEGATIVE)







                checkpoint_override = current_model_name if current_model_name not in ("stock", "stock_photos", "placeholder", "comfyui") else img_cfg.get("checkpoint")



                ref_img_path, ref_char_name = None, None
                try:
                    from core.character_detector import resolve_character_reference_image
                    ref_img_path, ref_char_name = resolve_character_reference_image(self.p, s)
                    if ref_img_path:
                        log.info("Stage 5 Scene %d: Grounded authentic stock portrait of '%s' as reference photo for AI image conditioning (%s)",
                                 s.scene_id, ref_char_name, ref_img_path)
                except Exception as ref_err:
                    log.debug("resolve_character_reference_image note: %s", ref_err)

                extra_dict = {
                    "description": s.visual_description,
                    "entities": getattr(s, "entities", []),
                    "checkpoint": checkpoint_override,
                    "progress_callback": _on_img_step,
                    "search_keyword": getattr(s, "search_keyword", None),
                    "media_source": getattr(s, "media_source", None),
                    "used_stock_keys": list(media_registry.keys()),
                    "recent_asset_keys": [cid for cid, sids in media_registry.items() if any(abs(prev_sid - s.scene_id) < DEFAULT_MIN_SCENE_DISTANCE for prev_sid in sids)],
                    "target_scene_id": s.scene_id,
                }
                if ref_img_path:
                    extra_dict["reference_image"] = str(ref_img_path)
                    extra_dict["character_name"] = ref_char_name

                req = ImageRequest(
                    prompt=raw_prompt,
                    negative=curr_neg,
                    seed=s.seed or (s.scene_id * 101),
                    width=width,
                    height=height,
                    steps=steps,
                    cfg=cfg_val,
                    output=img_path,
                    extra=extra_dict
                )







                existing_img_meta = dict(s.image.meta or {})



                prev_img_takes = list(existing_img_meta.get("takes", []))







                generated = False
                queued_for_batch = False







                # Dynamic evaluation of authentic real-life media if auto_stock_mode is active



                auto_stock_mode = img_cfg.get("auto_stock_mode") or self.p.settings.get("auto_stock_mode", "balanced")



                if not getattr(s, "search_keyword", None) and auto_stock_mode not in ("disabled", None):



                    from agents.scene_planner import detect_real_world_footage_target



                    dyn_kw, dyn_src = detect_real_world_footage_target(

                        s.narration,

                        getattr(s, "visual_description", "") or "",

                        mode=auto_stock_mode,

                        topic=self.p.data.topic or ""

                    )



                    if dyn_kw:



                        s.search_keyword = dyn_kw



                        s.media_source = dyn_src



                        log.info("Stage 5 dynamic real-media detection for Scene %d: '%s' -> %s",



                                 s.scene_id, dyn_kw, dyn_src)
                # 0. Sourcing authentic biographical portrait (Wikipedia Infobox -> Wikimedia)
                is_portrait = bool(getattr(s, "search_keyword", None) and getattr(s, "media_source", "ai") in ("stock_portrait", "celebrity_portrait"))
                if is_portrait and not generated:
                    person_name = s.search_keyword
                    self.p.activity(f"Stage 5/10: Resolving authentic portrait for '{person_name}' (scene {s.scene_id})...")
                    try:
                        from providers.stock_client import resolve_wikipedia_portrait, search_wikimedia, download_media_file, format_stock_image
                        w_target = int(self.p.settings.get("images", {}).get("width", 1920))
                        h_target = int(self.p.settings.get("images", {}).get("height", 1080))

                        portrait_info = None
                        wiki_lead = resolve_wikipedia_portrait(person_name)
                        if wiki_lead and wiki_lead.get("media_url"):
                            cid = extract_canonical_media_id(wiki_lead["media_url"])
                            in_cooldown, conf_sid = is_media_in_cooldown(cid, s.scene_id, media_registry, min_distance=DEFAULT_MIN_SCENE_DISTANCE)
                            if not in_cooldown:
                                portrait_info = wiki_lead
                            else:
                                log.info("Wikipedia lead portrait for '%s' is in cooldown (used in scene %s). Searching Wikimedia gallery...", person_name, conf_sid)

                        if not portrait_info:
                            wiki_res = search_wikimedia(person_name, media_type="image", limit=12)
                            alt_name = "沈伯洋" if person_name == "Puma Shen" else ("Puma Shen" if "沈伯洋" in person_name else "")
                            if alt_name and len(wiki_res) < 6:
                                extra_wiki = search_wikimedia(alt_name, media_type="image", limit=12)
                                existing_u = {w.get("media_url") for w in wiki_res}
                                for ew in extra_wiki:
                                    if ew.get("media_url") not in existing_u:
                                        wiki_res.append(ew)
                            if wiki_res:
                                # Strict name relevance validation: reject unrelated figures with the same surname
                                p_words = [pw.lower() for pw in re.split(r"\s+", person_name.strip()) if len(pw) >= 2]
                                valid_wiki_res = []
                                for w in wiki_res:
                                    w_text = f"{w.get('title', '')} {w.get('description', '')}".lower()
                                    if len(p_words) >= 2:
                                        if all(pw in w_text for pw in p_words):
                                            valid_wiki_res.append(w)
                                    else:
                                        if any(pw in w_text for pw in p_words):
                                            valid_wiki_res.append(w)
                                wiki_res = valid_wiki_res

                                chosen_candidate = pick_best_media_candidate(
                                    wiki_res, s.scene_id, media_registry, min_distance=DEFAULT_MIN_SCENE_DISTANCE
                                )
                                if chosen_candidate:
                                    portrait_info = chosen_candidate
                                else:
                                    log.info("All %d Wikimedia photos for '%s' are currently in cooldown. Falling back to diverse AI generation for scene %d.", len(wiki_res), person_name, s.scene_id)

                        if portrait_info and portrait_info.get("media_url"):
                            temp_dl = img_path.with_name(f"{img_path.stem}_portrait_raw.jpg")
                            download_media_file(portrait_info["media_url"], temp_dl)
                            format_stock_image(temp_dl, img_path, target_w=w_target, target_h=h_target)
                            if temp_dl.exists():
                                try:
                                    temp_dl.unlink()
                                except Exception:
                                    pass

                            if img_path.exists() and img_path.stat().st_size > 1000:
                                merged_meta = dict(existing_img_meta)
                                is_portrait_low = bool(portrait_info.get("width") and portrait_info["width"] < 1280)
                                merged_meta.update({
                                    "provider": portrait_info.get("source", "wikipedia"),
                                    "search_keyword": person_name,
                                    "title": portrait_info.get("title"),
                                    "url": portrait_info.get("media_url"),
                                    "author": portrait_info.get("author", "Wikipedia / Wikimedia Commons"),
                                    "license": portrait_info.get("license", "Public Domain / CC"),
                                    "media_source": "stock_portrait",
                                    "is_stock": True,
                                    "enhanced": is_portrait_low,
                                    "upscaled": is_portrait_low,
                                })
                                if is_portrait_low:
                                    if not s.meta:
                                        s.meta = {}
                                    s.meta["enhanced"] = True
                                    s.meta["upscaled"] = True
                                merged_meta["takes"] = prev_img_takes
                                s.image.status = Status.COMPLETED
                                s.image.path = self.p.rel(img_path)
                                s.image.meta = merged_meta
                                s.image.error = None
                                generated = True
                                cid = extract_canonical_media_id(portrait_info.get("media_url"))
                                if cid:
                                    media_registry.setdefault(cid, []).append(s.scene_id)
                                log.info("Scene %d successfully grounded authentic portrait for '%s' from %s: %s",
                                         s.scene_id, person_name, portrait_info.get("source"), portrait_info.get("title"))
                    except Exception as port_err:
                        log.warning("Portrait resolution failed for scene %d ('%s'): %s; falling back",
                                    s.scene_id, person_name, port_err)









                # Sourcing authentic YouTube footage/snippet if flagged



                is_yt = bool(getattr(s, "search_keyword", None) and getattr(s, "media_source", "ai") in ("youtube_snippet", "youtube_screenshot"))



                if is_yt:



                    as_clip = (getattr(s, "media_source", "ai") == "youtube_snippet")



                    clip_path = self.p.path("animation", f"{s.tag}.mp4") if as_clip else None



                    self.p.activity(f"Stage 5/10: Fetching YouTube {'clip' if as_clip else 'screenshot'} for '{s.search_keyword}' (scene {s.scene_id})...")



                    try:



                        from providers.youtube_snippet_client import extract_youtube_snippet



                        clip_dur = min(max(7.0, float(s.audio_duration or s.estimated_duration or 10.0)), 15.0)



                        yt_res = extract_youtube_snippet(

                            s.search_keyword,

                            output_video_path=clip_path,

                            output_image_path=img_path,

                            duration_sec=clip_dur,

                            as_clip=as_clip,

                            target_scene_id=s.scene_id,

                            media_registry=media_registry,

                            min_scene_distance=DEFAULT_MIN_SCENE_DISTANCE,

                        )
                        if yt_res and yt_res.get("source_url") and yt_res.get("source_url") != s.search_keyword:
                            s.search_keyword = yt_res["source_url"]
                        cid = extract_canonical_media_id(yt_res.get("video_id") or s.search_keyword)
                        if cid:
                            media_registry.setdefault(cid, []).append(s.scene_id)



                        if img_path.exists() and img_path.stat().st_size > 1000:



                            merged_meta = dict(existing_img_meta)



                            merged_meta.update({



                                "provider": "youtube",



                                "search_keyword": s.search_keyword,



                                "video_id": yt_res.get("video_id"),



                                "title": yt_res.get("title"),



                                "url": yt_res.get("url"),



                                "media_source": s.media_source



                            })



                            merged_meta["takes"] = prev_img_takes



                            s.image.status = Status.COMPLETED



                            s.image.path = self.p.rel(img_path)



                            s.image.meta = merged_meta



                            s.image.error = None







                            if as_clip and clip_path and clip_path.exists() and clip_path.stat().st_size > 1000:



                                s.animation.status = Status.COMPLETED



                                s.animation.path = self.p.rel(clip_path)



                                s.animation.meta = {



                                    "provider": "youtube",



                                    "source_url": yt_res.get("url"),



                                    "title": yt_res.get("title"),



                                    "duration": clip_dur



                                }



                                s.ai_video = True







                            generated = True



                            log.info("Scene %d successfully sourced YouTube %s for '%s': %s",



                                     s.scene_id, s.media_source, s.search_keyword, yt_res.get("title"))



                    except Exception as yt_err:



                        log.warning("YouTube snippet fetch failed for scene %d ('%s'): %s; falling back to Wikimedia/AI image",



                                    s.scene_id, s.search_keyword, yt_err)







                # Sourcing authentic Wikimedia Commons / Quick Stock photo if flagged or as YouTube fallback



                is_wiki = bool(getattr(s, "search_keyword", None) and getattr(s, "media_source", "ai") in ("wikimedia", "stock", "stock_photos"))



                from core.prompt_handoff import is_prompt_handoff_provider as _is_handoff_img
                if not generated and (is_wiki or (is_yt and not generated)) and _is_handoff_img(self.get_stage_model("research")):
                    log.info(
                        "Scene %d skipping Gemini grounded web photo search & Vision verification (prompt handoff mode).",
                        s.scene_id,
                    )
                elif not generated and (is_wiki or (is_yt and not generated)):



                    original_search_term = getattr(s, "search_keyword", None) or s.narration
                    search_term = original_search_term
                    self.p.activity(f"Preparing a subject-focused photo search for scene {s.scene_id}...")

                    try:
                        from providers.stock_client import download_media_file, format_stock_image
                        from core.media_relevance import (
                            refine_scene_search_keyword, search_scene_photo_pages,
                            resolve_scene_photo_urls, verify_scene_photo_candidates, search_reference_photos,
                        )

                        search_term = refine_scene_search_keyword(
                            s.narration or "",
                            s.visual_description or "",
                            original_search_term,
                            self.p.data.topic or "",
                        ) or original_search_term
                        if search_term != original_search_term:
                            s.search_keyword = search_term
                            self.p.save_scenes()
                            log.info("Scene %d photo query refined from %r to subject-first query %r", s.scene_id, original_search_term, search_term)

                        self.p.activity(f"Stage 5/10: Searching photos for '{search_term}' (scene {s.scene_id})...")
                        w_target = int(self.p.settings.get("images", {}).get("width", 1920))
                        h_target = int(self.p.settings.get("images", {}).get("height", 1080))
                        # Let grounded LLM web search discover sources across the open web;
                        # extract image URLs from those real pages, then verify the pixels with Gemini Vision.
                        scene_args = (search_term, s.narration or "", s.visual_description or "", self.p.data.topic or "")
                        candidates = search_reference_photos(*scene_args)
                        if not candidates:
                            candidates = resolve_scene_photo_urls(search_scene_photo_pages(*scene_args, limit=8))
                        unique_candidates = []
                        seen_candidate_urls = set()
                        for candidate in candidates:
                            media_url = candidate.get("media_url")
                            if media_url and media_url not in seen_candidate_urls:
                                seen_candidate_urls.add(media_url)
                                unique_candidates.append(candidate)
                        candidates = unique_candidates[:8]

                        downloaded_candidates = []
                        candidate_temp_paths = []
                        for candidate_index, candidate in enumerate(candidates):
                            if not pick_best_media_candidate(
                                [candidate], s.scene_id, media_registry,
                                min_distance=DEFAULT_MIN_SCENE_DISTANCE,
                            ):
                                continue
                            candidate_path = img_path.with_name(f"{img_path.stem}_verify_{candidate_index:02d}.jpg")
                            try:
                                download_media_file(candidate.get("thumbnail_url") or candidate["media_url"], candidate_path)
                                if candidate_path.exists() and candidate_path.stat().st_size > 1000:
                                    downloaded_candidates.append({**candidate, "path": str(candidate_path)})
                                    candidate_temp_paths.append(candidate_path)
                                else:
                                    candidate_path.unlink(missing_ok=True)
                            except Exception as candidate_err:
                                log.debug("Could not download scene %d photo candidate %r: %s", s.scene_id, candidate.get("title"), candidate_err)
                                candidate_path.unlink(missing_ok=True)

                        verified_candidates = []
                        if downloaded_candidates:
                            try:
                                checks = verify_scene_photo_candidates(
                                    downloaded_candidates,
                                    s.narration or "",
                                    s.visual_description or "",
                                    self.p.data.topic or "",
                                    minimum_score=8,
                                )
                                verified_candidates = [
                                    {**downloaded_candidates[check["index"]], "verification": check}
                                    for check in checks if check.get("direct_match")
                                ]
                            except Exception as verify_err:
                                log.warning("AI photo relevance check failed for scene %d; rejecting online candidates: %s", s.scene_id, verify_err)

                        chosen_record = max(
                            verified_candidates,
                            key=lambda item: item["verification"]["score"],
                            default=None,
                        )
                        if chosen_record:
                            chosen = chosen_record
                            temp_dl = img_path.with_name(f"{img_path.stem}_wiki_raw.jpg")
                            download_media_file(chosen["media_url"], temp_dl)
                            format_stock_image(temp_dl, img_path, target_w=w_target, target_h=h_target)
                            temp_dl.unlink(missing_ok=True)
                            if img_path.exists() and img_path.stat().st_size > 1000:
                                merged_meta = dict(existing_img_meta)
                                merged_meta.update({
                                    "provider": "stock",
                                    "source": chosen.get("source", "wikimedia"),
                                    "search_keyword": search_term,
                                    "title": chosen.get("title", ""),
                                    "author": chosen.get("author", ""),
                                    "license": chosen.get("license", "Unknown; check source page terms"),
                                    "url": chosen.get("media_url", ""),
                                    "source_page_url": chosen.get("source_url", chosen.get("page_url", "")),
                                    "media_source": "online_photo",
                                    "is_stock": True,
                                    "visual_relevance": {
                                        "verified": True,
                                        "model": "Gemini Vision",
                                        **chosen["verification"],
                                    },
                                })
                                merged_meta["takes"] = prev_img_takes
                                s.image.status = Status.COMPLETED
                                s.image.path = self.p.rel(img_path)
                                s.image.meta = merged_meta
                                s.image.error = None
                                generated = True
                                cid = extract_canonical_media_id(chosen.get("media_url"))
                                if cid:
                                    media_registry.setdefault(cid, []).append(s.scene_id)
                                log.info(
                                    "Scene %d accepted visually verified photo for %r: %s (score %s/10; %s)",
                                    s.scene_id, search_term, chosen.get("title"),
                                    chosen["verification"]["score"], chosen["verification"]["visible_subject"],
                                )
                        else:
                            log.info(
                                "No online photo passed visual relevance verification for scene %d (%r); falling back to AI image generation.",
                                s.scene_id, search_term,
                            )
                        for candidate_path in candidate_temp_paths:
                            candidate_path.unlink(missing_ok=True)
                    except Exception as wiki_err:
                        log.warning("Wikimedia photo sourcing failed for scene %d (%r); falling back to primary AI model: %s", s.scene_id, search_term, wiki_err)

                if not generated and (existing_img_meta.get("is_stock") or existing_img_meta.get("provider") == "stock"):
                    for source_key in ("source", "title", "author", "license", "url", "media_url", "media_source", "is_stock", "visual_relevance"):
                        existing_img_meta.pop(source_key, None)
                    if getattr(s, "media_source", "ai") in ("wikimedia", "stock", "stock_photos", "youtube_snippet", "youtube_screenshot"):
                        s.media_source = "ai"

                gemini_depleted = False
                flux_depleted = False
                for attempt in range(1, retries + 1):
                    if generated:
                        break
                    s.image.attempts = attempt
                    try:
                        if getattr(provider, "supports_batch", False):
                            batch_pending.append((provider, s, req, existing_img_meta, prev_img_takes, current_model_name))
                            s.image.status = Status.PENDING
                            s.image.error = None
                            generated = True
                            queued_for_batch = True
                            break
                        meta = provider.generate(req, cancel=self.is_cancelled)
                        merged_meta = dict(existing_img_meta)
                        merged_meta.update(meta)
                        merged_meta["takes"] = prev_img_takes
                        s.image.status = Status.COMPLETED
                        s.image.path = self.p.rel(img_path)
                        s.image.meta = merged_meta
                        s.image.error = None
                        generated = True
                        break
                    except Exception as e:
                        log.warning("Image gen attempt %d for scene %d failed: %s", attempt, s.scene_id, e)
                        s.image.error = str(e)
                        from providers.images import is_gemini_credit_error, is_flux_credit_error
                        if is_gemini_credit_error(e):
                            log.warning("Gemini API credit depleted detected at scene %d: %s", s.scene_id, e)
                            gemini_depleted = True
                            break
                        if is_flux_credit_error(e):
                            log.warning("Flux API credit depleted detected at scene %d: %s", s.scene_id, e)
                            flux_depleted = True
                            break
                        if attempt == retries:
                            s.image.error = str(e)

                if self._cancel_flag:
                    s.image.status = Status.PENDING
                    self.p.save_scenes()
                    raise PipelineCancelled()

                from providers.images import is_gemini_credit_error, is_flux_credit_error
                if not gemini_depleted:
                    gemini_depleted = is_gemini_credit_error(s.image.error or "")
                if not flux_depleted:
                    flux_depleted = is_flux_credit_error(s.image.error or "")

                # If Flux credit is depleted: STOP video generation immediately and alert the user
                if not generated and flux_depleted:
                    alert_msg = (
                        f"Image generation stopped at scene {s.scene_id}: Flux API credit is depleted ({s.image.error}). "
                        "Please top up your Fal.ai credits at https://fal.ai/dashboard/billing to continue video generation."
                    )
                    log.error(alert_msg)
                    self.p.activity(f"STOPPED: {alert_msg}")
                    with self.p.lock:
                        self.p.data.state = "failed"
                        self.p.data.error = alert_msg
                        if "images" in self.p.data.stages:
                            self.p.data.stages["images"].status = Status.FAILED
                            self.p.data.stages["images"].error = alert_msg
                        s.image.status = Status.FAILED
                        s.image.error = alert_msg
                        self.p.save_scenes()
                        self.p.save()
                    raise RuntimeError(alert_msg)

                # Fallback mechanism: if Gemini credit is depleted, fall back to Flux API
                if not generated and gemini_depleted:
                    log.warning("Scene %d Gemini API credit depleted (%s); automatically falling back to Flux API (fal-ai/flux-1/schnell)...",
                                s.scene_id, s.image.error)
                    self.p.activity(f"Stage 5/10: Scene {s.scene_id} Gemini credit depleted → falling back to Flux API...")
                    flux_prov = get_image_provider("fal-ai/flux-1/schnell", self.p.settings)
                    flux_avail, flux_reason = flux_prov.available()
                    if not flux_avail:
                        alert_msg = (
                            f"Image generation stopped at scene {s.scene_id}: Gemini API credit is depleted, "
                            f"and Flux API is unavailable / has no credit ({flux_reason}). "
                            "Please top up Gemini or Fal.ai (Flux) credits to continue video generation."
                        )
                        log.error(alert_msg)
                        self.p.activity(f"STOPPED: {alert_msg}")
                        with self.p.lock:
                            self.p.data.state = "failed"
                            self.p.data.error = alert_msg
                            if "images" in self.p.data.stages:
                                self.p.data.stages["images"].status = Status.FAILED
                                self.p.data.stages["images"].error = alert_msg
                            s.image.status = Status.FAILED
                            s.image.error = alert_msg
                            self.p.save_scenes()
                            self.p.save()
                        raise RuntimeError(alert_msg)

                    try:
                        meta = flux_prov.generate(req, cancel=self.is_cancelled)
                        merged_meta = dict(existing_img_meta)
                        merged_meta.update(meta)
                        merged_meta["takes"] = prev_img_takes
                        s.image.status = Status.COMPLETED
                        s.image.path = self.p.rel(img_path)
                        s.image.meta = merged_meta
                        s.image.error = None
                        generated = True

                        # Switch image engine for subsequent scenes in this run
                        current_model_name = "fal-ai/flux-1/schnell"
                        provider = flux_prov
                        self.update_stage_models({"images": "fal-ai/flux-1/schnell"})
                        log.info("Scene %d successfully generated with Flux API fallback. Future scenes switched to Flux.", s.scene_id)
                    except Exception as flux_err:
                        log.error("Scene %d Flux API fallback failed: %s", s.scene_id, flux_err)
                        if is_flux_credit_error(flux_err) or "TOP_UP" in str(flux_err) or "credit" in str(flux_err).lower() or "balance" in str(flux_err).lower() or "402" in str(flux_err) or "403" in str(flux_err):
                            alert_msg = (
                                f"Image generation stopped at scene {s.scene_id}: Gemini API credit is depleted, "
                                f"and Flux API credit is also depleted ({flux_err}). "
                                "Please top up your Gemini or Fal.ai credits to continue video generation."
                            )
                            log.error(alert_msg)
                            self.p.activity(f"STOPPED: {alert_msg}")
                            with self.p.lock:
                                self.p.data.state = "failed"
                                self.p.data.error = alert_msg
                                if "images" in self.p.data.stages:
                                    self.p.data.stages["images"].status = Status.FAILED
                                    self.p.data.stages["images"].error = alert_msg
                                s.image.status = Status.FAILED
                                s.image.error = alert_msg
                                self.p.save_scenes()
                                self.p.save()
                            raise RuntimeError(alert_msg)
                        else:
                            s.image.error = f"Gemini credit depleted; Flux fallback failed: {flux_err}"







                # Fallback to local GPU ComfyUI ONLY if primary was a cloud AI model (dalle3/imagen3/flux) that hit quota/credit errors,



                # never if the user chose online stock photos or placeholder



                if not generated and current_model_name not in ("comfyui", "stock", "stock_photos", "placeholder") and provider.name not in ("comfyui", "stock", "placeholder"):



                    try:



                        comfy_prov = get_image_provider("comfyui", self.p.settings)



                        avail, _ = comfy_prov.available()



                        if avail:



                            err_short = (s.image.error or "cloud API error")[:110]



                            log.warning("Scene %d primary image provider '%s' failed (%s); automatically falling back to local GPU ComfyUI...",



                                        s.scene_id, provider.name, s.image.error)



                            self.p.activity(f"Stage 5/10: Scene {s.scene_id} {provider.name} failed ({err_short}) → falling back to ComfyUI (GPU)...")



                            meta = comfy_prov.generate(req, cancel=self.is_cancelled)



                            merged_meta = dict(existing_img_meta)



                            merged_meta.update(meta)



                            merged_meta["takes"] = prev_img_takes



                            s.image.status = Status.COMPLETED



                            s.image.path = self.p.rel(img_path)



                            s.image.meta = merged_meta



                            s.image.error = None



                            generated = True



                    except Exception as comfy_err:



                        log.warning("ComfyUI fallback also failed for scene %d: %s", s.scene_id, comfy_err)







                # If cloud model failed and ComfyUI is unavailable, try Gemini nano-banana-2.1 (if not depleted) or stock before placeholder
                if not generated and current_model_name not in ("stock", "stock_photos", "placeholder"):
                    candidates = (["nano-banana-2.1", "stock"] if not gemini_depleted else ["stock"])
                    for candidate in candidates:



                        if candidate == current_model_name:



                            continue



                        try:



                            alt_prov = get_image_provider(candidate, self.p.settings)



                            avail, _ = alt_prov.available()



                            if avail:



                                log.warning("Scene %d primary '%s' failed (%s); trying fallback engine '%s'...",



                                            s.scene_id, provider.name, s.image.error, candidate)



                                self.p.activity(f"Stage 5/10: Scene {s.scene_id} falling back to {candidate}...")



                                meta = alt_prov.generate(req, cancel=self.is_cancelled)



                                merged_meta = dict(existing_img_meta)



                                merged_meta.update(meta)



                                merged_meta["takes"] = prev_img_takes



                                s.image.status = Status.COMPLETED



                                s.image.path = self.p.rel(img_path)



                                s.image.meta = merged_meta



                                s.image.error = None



                                generated = True



                                break



                        except Exception as alt_err:



                            log.warning("Alternative provider '%s' failed for scene %d: %s", candidate, s.scene_id, alt_err)







                if self._cancel_flag:
                    s.image.status = Status.PENDING
                    self.p.save_scenes()
                    raise PipelineCancelled()

                # Only if all real image generation engines failed, fall back to placeholder
                # CRITICAL: Never fall back to placeholder if image failure was due to depleted credits!
                if not generated and not gemini_depleted and not flux_depleted and fallback_name and fallback_name != provider.name:



                    log.warning("Scene %d falling back to %s image", s.scene_id, fallback_name)



                    fb = get_image_provider(fallback_name, self.p.settings)



                    try:



                        meta = fb.generate(req, cancel=self.is_cancelled)



                        merged_meta = dict(existing_img_meta)



                        merged_meta.update(meta)



                        merged_meta["takes"] = prev_img_takes



                        s.image.status = Status.COMPLETED



                        s.image.path = self.p.rel(img_path)



                        s.image.meta = merged_meta



                        s.image.error = f"Primary failed ({s.image.error}); used fallback"



                        generated = True



                    except Exception as fb_err:



                        s.image.status = Status.FAILED



                        s.image.error = f"Fallback also failed: {fb_err}"







                if generated and not queued_for_batch:
                    if s.image.meta:
                        s.image.meta.pop("image_outdated", None)
                    is_presenter_scene = getattr(s, "is_presenter", False) or s.visual_type in ("talking_head", "talking_actor")
                    if s.ai_video and not is_presenter_scene and s.animation.status == Status.COMPLETED:
                        s.animation.status = Status.PENDING
                        s.animation.error = None
                        s.animation.meta = dict(s.animation.meta or {})
                        s.animation.meta["image_outdated"] = True


                    with self.p.lock:



                        if getattr(provider, "is_cloud", False):



                            self.p.data.usage.images_cloud += 1



                        else:



                            self.p.data.usage.images_local += 1



                    try:



                        from core.versioning import record_scene_image_take



                        record_scene_image_take(self.p, s.scene_id, s.image.path, current_model_name, s.prompt or "", s.visual_style or "")



                    except Exception as tk_err:



                        log.debug("Take record note: %s", tk_err)



                elif not queued_for_batch:



                    s.image.status = Status.FAILED







                self.p.save_scenes()



                done = sum(1 for sc in scenes if sc.image.status == Status.COMPLETED)



                self.p.progress("images", done, total)

            if batch_pending:
                batches = {}
                for item in batch_pending:
                    batches.setdefault(id(item[0]), []).append(item)
                for items in batches.values():
                    batch_provider = items[0][0]
                    batch_reqs = [item[2] for item in items]
                    self.p.activity(f"Stage 5/10: Submitting {len(items)} images through Gemini Batch API (discounted batch pricing)...")
                    try:
                        batch_metas = batch_provider.generate_batch(batch_reqs, cancel=self.is_cancelled)
                        if len(batch_metas) != len(items):
                            raise RuntimeError(f"Gemini Batch API returned {len(batch_metas)} images for {len(items)} requests")
                    except Exception as batch_error:
                        for _, scene, _, _, _, _ in items:
                            scene.image.status = Status.FAILED
                            scene.image.error = str(batch_error)
                        self.p.save_scenes()
                        continue

                    for (_, scene, req, prior_meta, prior_takes, model_name), meta in zip(items, batch_metas):
                        if meta.get("error"):
                            scene.image.status = Status.FAILED
                            scene.image.error = meta["error"]
                            self.p.save_scenes()
                            continue
                        merged_meta = dict(prior_meta)
                        merged_meta.update(meta)
                        merged_meta["takes"] = prior_takes
                        scene.image.status = Status.COMPLETED
                        scene.image.path = self.p.rel(req.output)
                        scene.image.meta = merged_meta
                        scene.image.error = None
                        with self.p.lock:
                            self.p.data.usage.images_cloud += 1
                        try:
                            from core.versioning import record_scene_image_take
                            record_scene_image_take(self.p, scene.scene_id, scene.image.path, model_name, scene.prompt or "", scene.visual_style or "")
                        except Exception as tk_err:
                            log.debug("Take record note: %s", tk_err)
                        self.p.save_scenes()
                        done = sum(1 for sc in scenes if sc.image.status == Status.COMPLETED)
                        self.p.progress("images", done, total)

            # Resolve reused stills only after batch generation has completed,
            # so a source scene queued above is available before linking it.
            scenes_by_id = {scene.scene_id: scene for scene in scenes}
            for scene, source_id in reuse_pending:
                source = scenes_by_id.get(source_id)
                source_path = self.p.abs(source.image.path) if source and source.image.status == Status.COMPLETED else None
                if not source_path or not source_path.is_file() or (source.image.meta or {}).get("provider") == "placeholder":
                    scene.image.status = Status.FAILED
                    scene.image.error = f"Reuse source scene {source_id} has no completed image. Generate or repair that source, then rerun Images."
                    self.p.save_scenes()
                    continue
                previous_meta = dict(scene.image.meta or {})
                scene.image.status = Status.COMPLETED
                scene.image.path = source.image.path
                scene.image.error = None
                scene.image.meta = {
                    "provider": "reused_image",
                    "source_scene_id": source_id,
                    "source_image_path": source.image.path,
                    "cost_usd": 0.0,
                    "visual_plan_reuse": True,
                    "takes": list(previous_meta.get("takes") or []),
                    "active_take": previous_meta.get("active_take"),
                }
                try:
                    from core.versioning import record_scene_image_take
                    record_scene_image_take(self.p, scene.scene_id, scene.image.path, "Reused image", scene.prompt or "", "reuse")
                except Exception as take_err:
                    log.warning("Could not archive reused image take for scene %d: %s", scene.scene_id, take_err)
                self.p.save_scenes()
                done = sum(1 for item in scenes if item.image.status == Status.COMPLETED)
                self.p.progress("images", done, total)







            # VRAM Management: free ComfyUI VRAM after image stage



            if bool(img_cfg.get("free_vram_after_stage", True)):



                try:



                    provider.release()



                except Exception:



                    pass







            try:



                from api_server import reset_image_progress



                reset_image_progress()



            except Exception:



                pass







            elapsed = round(prev_dur + max(0.1, time.perf_counter() - t0), 1)



            failed_count = sum(1 for sc in scenes if sc.image.status == Status.FAILED)



            if failed_count > 0:



                self.p.set_stage("images", Status.FAILED, error=f"{failed_count} images failed to generate", done=done, total=total)



            else:



                self.p.set_stage("images", Status.COMPLETED, done=total, total=total, duration_override=elapsed)



                log.info("Image generation complete: %d images in %.1fs", total, elapsed)







        except Exception as e:



            with self.p.lock:



                self.p.stage("images").duration_seconds = round(prev_dur + max(0.0, time.perf_counter() - t0), 1)



            if not isinstance(e, PipelineCancelled):



                self.p.set_stage("images", Status.FAILED, error=str(e))



            raise



        finally:



            try:



                from api_server import reset_image_progress, set_image_inactive



                reset_image_progress()



                set_image_inactive()



            except Exception:



                pass


    # ---------------- Stage 7: Animation & Video Clips ----------------


    # ---------------- Stage 7: Ambient Music ----------------
    def _run_music(self) -> None:
        t0 = time.perf_counter()
        st = self.p.stage("music")
        if st.status == Status.COMPLETED:
            if self.p.path("music/music_plan.json").exists():
                try:
                    plan_data = json.loads(self.p.path("music/music_plan.json").read_text(encoding="utf-8"))
                    if plan_data and all(Path(s.get("track", "")).exists() for s in plan_data):
                        return
                    log.warning("Existing music_plan.json contains missing track files. Re-planning Stage 7 music...")
                except Exception:
                    pass

        self.p.set_stage("music", Status.RUNNING, done=0, total=1)
        self.p.activity("Stage 7/10: Planning multi-movement ambient soundtrack & matching tracks...")

        try:
            from generators.music import plan_music_timeline, sync_catalog
            from rendering.ffmpeg_renderer import project_timeline
            from rendering.transitions import total_length

            scenes, slots = project_timeline(self.p)
            total = total_length(slots)
            m = dict(self.p.settings.get("music", {}))
            music_dir = m.get("directory", "data/music")
            sync_catalog(music_dir)

            if not m.get("style") or m.get("style") == "auto":
                m["style"] = "ambient"

            pref = (
                self.p.settings.get("music_preference")
                or self.p.settings.get("music_track")
                or m.get("track")
            )
            if pref and str(pref).strip().lower() in ("auto", "default"):
                pref = None

            topic = getattr(self.p, "topic", None) or (self.p.data.topic if hasattr(self.p, "data") and self.p.data else None)

            chapters = None
            chap_file = self.p.path("scenes/chapters.json")
            if chap_file.exists():
                try:
                    chapters = json.loads(chap_file.read_text(encoding="utf-8"))
                except Exception as e:
                    log.warning("Could not load chapters for music stage: %s", e)

            # Extract context text from script or research for semantic grounding
            context_text = ""
            scr_file = self.p.path("script/script.md")
            if scr_file.exists():
                try:
                    context_text = scr_file.read_text(encoding="utf-8")[:1200]
                except Exception:
                    pass
            if not context_text:
                res_file = self.p.path("research/research.json")
                if res_file.exists():
                    try:
                        context_text = str(json.loads(res_file.read_text(encoding="utf-8")))[:1200]
                    except Exception:
                        pass

            # Measure narration loudness if available to calibrate starting BGM level
            nar_mean = None
            for cand in ("voice/narration.wav", "voice/narration.mp3", "narration.wav"):
                np = self.p.path(cand)
                if np.exists():
                    try:
                        from rendering.ffmpeg_renderer import measure_audio_loudness
                        nar_mean = measure_audio_loudness(np).get("mean_volume")
                    except Exception:
                        pass
                    break

            music_plan = plan_music_timeline(
                directory=m.get("directory", "data/music"),
                key=self.p.id,
                preferred=pref,
                topic=topic,
                context_text=context_text,
                total_duration=total,
                scenes=scenes,
                slots=slots,
                chapters=chapters,
                music_settings=m,
                measured_narration_lufs=nar_mean,
            )

            # Persist plan to music/music_plan.json
            plan_dicts = [seg.to_dict() for seg in music_plan]
            self.p.write_json("music/music_plan.json", plan_dicts)
            from core.music_intelligence import validate_music_plan
            plan_qa = validate_music_plan(music_plan, total)
            self.p.write_json("music/music_plan_qa.json", plan_qa)
            log.info("Planned and saved ambient music with %d segments to music/music_plan.json", len(plan_dicts))

            elapsed = round(time.perf_counter() - t0, 2)
            self.p.set_stage("music", Status.COMPLETED, done=1, total=1)
            self.p.stage("music").duration_seconds = elapsed
            self.p.save()
        except Exception as e:
            self.p.stage("music").error = str(e)
            self.p.set_stage("music", Status.FAILED)
            log.error("Failed to plan ambient music: %s", e, exc_info=True)
            raise


    def _run_animation(self) -> None:



        t0 = time.perf_counter()



        scenes = self.p.active_scenes()



        self.p.set_stage("animation", Status.RUNNING, done=0, total=len(scenes))



        cfg = self.p.settings



        pct = float(self.p.data.settings.get("ai_video_percentage", cfg.get("animation", {}).get("ai_video_percentage", 10)))



        cloud_enabled = bool(cfg.get("cloud", {}).get("enabled", False))



        max_clips = int(cfg.get("cloud", {}).get("max_video_clips", 8))













        # 1. Talking Head / Presenter Scenes: render avatar lipsync video



        from generators.avatar_generator import (
            generate_talking_avatar, load_avatar, is_fal_balance_depleted,
        )

        avatar_allowed = self.p.is_avatar_enabled() if hasattr(self.p, "is_avatar_enabled") else (self.p.settings.get("presenter_placement") not in ("none", "off", "disabled", False))
        presenter_scenes = [
            s for s in scenes
            if (getattr(s, "is_presenter", False) or s.visual_type == "talking_head")
            and getattr(s, "media_source", "") != "upload"
            and not getattr(s, "is_manual_upload", False)
            and not (s.image and s.image.meta and (s.image.meta.get("is_manual_upload") or s.image.meta.get("source") == "manual_upload"))
        ] if avatar_allowed else []
        self.p.set_stage("presenter", Status.RUNNING, done=0, total=len(presenter_scenes))

        if presenter_scenes:
            self.p.activity(f"Stage 8/10: Generating talking avatar presenter clips for {len(presenter_scenes)} scene(s)...")
            for ps in presenter_scenes:
                if self._cancel_flag: raise PipelineCancelled()

                audio_file = self.p.abs(ps.audio.path) if (ps.audio and ps.audio.path) else None
                if not audio_file or not os.path.exists(audio_file):
                    cand = self.p.path("audio", f"{ps.tag}.wav")
                    if os.path.exists(cand):
                        audio_file = cand

                if not audio_file or not os.path.exists(audio_file):
                    log.warning("No audio found for presenter scene %d, skipping talking head generation", ps.scene_id)
                    continue

                anim_file = self.p.abs(ps.animation.path) if (ps.animation and ps.animation.path) else None
                anim_meta = ps.animation.meta or {}
                if ps.animation.status == Status.COMPLETED and anim_file and anim_file.exists() and not anim_meta.get("audio_outdated"):
                    try:
                        from rendering.ffmpeg_utils import duration as get_dur
                        from core.base_pipeline import narration_fingerprint
                        a_dur = float(get_dur(audio_file))
                        v_dur = float(get_dur(anim_file))
                        a_mtime = os.path.getmtime(audio_file)
                        v_mtime = anim_file.stat().st_mtime
                        curr_hash = narration_fingerprint(ps.narration)
                        meta_hash = anim_meta.get("narration_hash")
                        if v_dur >= a_dur - 0.25 and v_mtime >= a_mtime and (not meta_hash or meta_hash == curr_hash):
                            continue
                        log.info("Presenter scene %d avatar clip outdated (v_dur=%.2fs vs a_dur=%.2fs, hash_match=%s); re-rendering", ps.scene_id, v_dur, a_dur, meta_hash == curr_hash)
                    except Exception:
                        pass

                av_prof = load_avatar(getattr(ps, "avatar_profile", None) or (self.p.data.settings or {}).get("default_avatar"))
                if not av_prof or (not av_prof.get("has_image") and not av_prof.get("has_base_video")):
                    log.warning("No avatar profile found for presenter scene %d", ps.scene_id)
                    continue

                self.p.activity(f"Stage 8/10: Generating talking avatar clip for Scene {ps.scene_id} ({av_prof.get('name')})...")
                out_clip = self.p.path("animation", f"{ps.tag}.mp4")

                try:
                    t_av0 = time.perf_counter()
                    meta = generate_talking_avatar(Path(audio_file), av_prof, Path(out_clip))
                    av_dur = round(max(0.1, time.perf_counter() - t_av0), 1)

                    from core.base_pipeline import narration_fingerprint
                    if meta is None:
                        meta = {}
                    meta["narration_hash"] = narration_fingerprint(ps.narration)
                    meta.pop("audio_outdated", None)

                    ps.animation.status = Status.COMPLETED
                    ps.animation.path = self.p.rel(out_clip)
                    ps.animation.meta = meta
                    ps.animation.error = None
                    ps.ai_video = True

                    with self.p.lock:
                        if meta.get("is_cloud"):
                            self.p.data.usage.presenter_clips_cloud = getattr(self.p.data.usage, "presenter_clips_cloud", 0) + 1
                        else:
                            self.p.data.usage.presenter_clips_local = getattr(self.p.data.usage, "presenter_clips_local", 0) + 1
                        self.p.data.stage_durations["presenter"] = round(self.p.data.stage_durations.get("presenter", 0.0) + av_dur, 1)
                        self.p.save()

                    log.info("Generated talking avatar clip for scene %d using %s in %.1fs", ps.scene_id, meta.get("provider"), av_dur)

                except Exception as ex:
                    if is_fal_balance_depleted(ex):
                        warning = (
                            f"Avatar presenter lip-sync stopped at scene {ps.scene_id}: Fal.ai credits are depleted ({ex}). "
                            "Top up credits at https://fal.ai/dashboard/billing, then restart video creation."
                        )
                        log.error("%s", warning)
                        ps.animation.status = Status.FAILED
                        ps.animation.error = warning
                        self.p.set_stage("presenter", Status.FAILED, error=warning)
                        self.p.activity(f"⚠️ {warning}")
                        self.p.save_scenes()
                        self.p.save()
                        raise RuntimeError(warning) from ex
                    else:
                        log.error("Failed to generate talking avatar for scene %d: %s", ps.scene_id, ex)
                        ps.animation.error = f"Avatar gen error: {ex}"

            self.p.save_scenes()

        # Determine which scenes get AI video (excluding presenter scenes)

        non_presenter_scenes = [s for s in scenes if not (getattr(s, "is_presenter", False) or s.visual_type == "talking_head")]



        chosen_ids = select_for_animation(non_presenter_scenes, pct, max_clips=max_clips)



        self.p.save_scenes()







        stage_anim = self.get_stage_model("animation")



        anim_prov_name = stage_anim if stage_anim is not None else cfg.get("stage_models", {}).get("animation")

        # Remotion-first projects use the user-approved draft scene list verbatim.
        # Each configured Remotion scene is rendered with its selected composition;
        # explicitly configured non-Remotion scenes remain available to the final
        # renderer as image scenes. Any Remotion failure is fatal rather than a
        # silent Ken Burns/image fallback.
        if (self.p.data.settings or {}).get("project_mode") == "remotion":
            draft = ((self.p.data.settings or {}).get("remotion") or {}).get("draft") or {}
            configured = {int(item.get("scene_id", i + 1)): item for i, item in enumerate(draft.get("scenes") or [])}
            from generators.remotion_cards import extract_card_props, render_scene_card
            fps = int((draft.get("parameters") or {}).get("fps") or 30)
            completed = 0
            for scene in scenes:
                if self._cancel_flag:
                    raise PipelineCancelled()
                item = configured.get(scene.scene_id, {})
                renderer = item.get("renderer", "remotion")
                is_completed_avatar = (
                    avatar_allowed
                    and (getattr(scene, "is_presenter", False) or scene.visual_type == "talking_head")
                    and scene.animation.status == Status.COMPLETED
                    and self.p.abs(scene.animation.path)
                    and self.p.abs(scene.animation.path).exists()
                    and (scene.animation.meta or {}).get("provider") != "remotion"
                )
                if is_completed_avatar:
                    if renderer == "remotion":
                        completed += 1
                    self.p.progress("animation", completed, max(1, len(scenes)))
                    continue
                if renderer != "remotion":
                    scene.ai_video = False
                    continue
                composition = item.get("composition") or "FoxHeaderScene"
                props = {
                    **extract_card_props(scene),
                    **dict((draft.get("parameters") or {}).get("advanced_props") or {}),
                    **dict(item.get("props") or {}),
                }
                try:
                    render_scene_card(self.p, scene, props=props, fps=fps, composition=composition)
                except Exception as exc:
                    scene.animation.status = Status.FAILED
                    scene.animation.error = str(exc)
                    self.p.save_scenes()
                    raise RuntimeError(
                        f"Scene {scene.scene_id} Remotion render failed; unexpected fallback is disabled: {exc}"
                    ) from exc
                completed += 1
                self.p.progress("animation", completed, max(1, len(scenes)))
            self.p.save_scenes()
            expected = sum(1 for item in configured.values() if item.get("renderer", "remotion") == "remotion")
            if completed != expected:
                raise RuntimeError(f"Remotion scene count mismatch: rendered {completed}, expected {expected}")
            elapsed = round(max(0.1, time.perf_counter() - t0), 1)
            self.p.set_stage("animation", Status.COMPLETED, done=completed, total=max(1, expected), duration_override=elapsed)
            self.p.set_stage("presenter", Status.COMPLETED, done=len(presenter_scenes), total=max(1, len(presenter_scenes)))
            return







        if anim_prov_name and (anim_prov_name in ("remotion", "motion_graphics", "ai_motion_graphics") or anim_prov_name.startswith("remotion_")):

            for s in non_presenter_scenes:
                s.ai_video = False

            # Check if AI Motion Graphics Director mode (default for remotion or motion_graphics)
            use_ai_director = anim_prov_name in ("remotion", "motion_graphics", "ai_motion_graphics")
            if use_ai_director:
                self.p.activity("Stage 8/10: AI Motion Graphics Director analyzing narration & selecting scene components...")
                from agents.motion_graphics_director import MotionGraphicsDirector
                from generators.motion_graphics_renderer import render_timeline_motion_graphics

                remotion_cfg = (self.p.settings.get("remotion") or {})
                data_settings = getattr(self.p, "data", None) and getattr(self.p.data, "settings", None) or {}
                data_rem_cfg = (data_settings.get("remotion") or {})
                density = (
                    remotion_cfg.get("density")
                    or data_rem_cfg.get("density")
                    or (self.p.settings.get("animation") or {}).get("motion_graphics_density")
                    or data_settings.get("motion_graphics_density")
                    or "balanced"
                )
                is_modern = (
                    remotion_cfg.get("style") == "modern_tech_explainer"
                    or data_rem_cfg.get("style") == "modern_tech_explainer"
                    or density == "full"
                )
                candidate_scenes = scenes if is_modern else non_presenter_scenes
                director = MotionGraphicsDirector(self.p)
                timeline = director.plan_motion_graphics(candidate_scenes, density=density, cancel_check=self.is_cancelled)

                targets_count = len(timeline.scenes)
                self.p.set_stage("animation", Status.RUNNING, done=0, total=max(1, targets_count))
                self.p.activity(f"Stage 8/10: Rendering {targets_count} AI Motion Graphics scene(s) via Remotion (density={density})...")

                done_ids = render_timeline_motion_graphics(
                    self.p,
                    candidate_scenes,
                    timeline,
                    progress_callback=lambda d, t: self.p.progress("animation", d, max(1, t)),
                    cancel_check=self.is_cancelled,
                )
                if self._cancel_flag: raise PipelineCancelled()
                self.p.save_scenes()
                elapsed = round(max(0.1, time.perf_counter() - t0), 1)
                self.p.set_stage("animation", Status.COMPLETED, done=targets_count, total=max(1, targets_count), duration_override=elapsed)
                self.p.set_stage("presenter", Status.COMPLETED, done=len(presenter_scenes), total=max(1, len(presenter_scenes)))
                log.info("AI Motion Graphics rendered for scenes %s in %.1fs (others use Ken Burns)", done_ids, elapsed)
                return

            # Remotion documentary motion graphic mode
            from generators.remotion_cards import render_critical_scene_cards, select_critical_scenes
            comp = "FoxHeaderScene"
            if anim_prov_name in ("remotion_foxheader", "foxheader", "header"):
                comp = "FoxHeaderScene"
            elif anim_prov_name in ("remotion_foxmetric", "foxmetric", "metric"):
                comp = "FoxMetricScene"
            elif anim_prov_name in ("remotion_foxdatalist", "foxdatalist", "datalist"):
                comp = "FoxDataListScene"
            elif anim_prov_name in ("remotion_foxtimeline", "foxtimeline", "timeline"):
                comp = "FoxTimelineScene"
            elif anim_prov_name in ("remotion_coordinate_scale", "coordinate_scale"):
                comp = "CoordinateZeroScaleScene"
            elif anim_prov_name in ("remotion_coordinate_experiment", "coordinate_experiment"):
                comp = "CoordinateZeroExperimentScene"
            elif anim_prov_name in ("remotion_coordinate_split", "coordinate_split"):
                comp = "CoordinateZeroSplitScene"
            elif anim_prov_name in ("remotion_finance_candlestick", "finance_candlestick"):
                comp = "FinanceCandlestickScene"
            elif anim_prov_name in ("remotion_finance_metrics", "finance_metrics"):
                comp = "FinanceMetricCompareScene"
            elif anim_prov_name in ("remotion_archival_doc", "archival_document"):
                comp = "ArchivalDocumentScene"
            elif anim_prov_name in ("remotion_history_chrono", "history_chronology"):
                comp = "HistoryChronologyScene"
            elif anim_prov_name in ("remotion_vox_split", "vox_splitscreen"):
                comp = "VoxSplitScreenScene"
            elif anim_prov_name in ("remotion_vox_keystat", "vox_keystat"):
                comp = "VoxKeyStatScene"
            elif anim_prov_name in ("remotion_pathway", "pathway", "branch"):
                comp = "BranchPathwayScene"
            elif anim_prov_name in ("remotion_callout", "callout", "leader"):
                comp = "LeaderCalloutScene"
            elif anim_prov_name in ("remotion_scale", "scale", "loupe"):
                comp = "ScaleCompareScene"
            elif anim_prov_name in ("remotion_evidence", "evidence", "highlight"):
                comp = "EvidenceHighlightScene"
            elif anim_prov_name == "remotion":
                rem_settings = (self.p.data.settings or {}).get("remotion") or {}
                style_pref = rem_settings.get("style") or (self.p.data.settings or {}).get("remotion_style", "")
                if style_pref == "coordinate_zero":
                    comp = "CoordinateZeroScaleScene"
                elif style_pref == "finance_market":
                    comp = "FinanceCandlestickScene"
                elif style_pref == "archival_history":
                    comp = "ArchivalDocumentScene"
                elif style_pref == "vox_journalism":
                    comp = "VoxSplitScreenScene"
                elif style_pref == "modern_tech_explainer":
                    comp = "FrameworkMatrixScene"
                elif style_pref == "tactile_blueprint":
                    comp = "BranchPathwayScene"
                else:
                    comp = (self.p.data.settings or {}).get("remotion_style", "FoxHeaderScene")

            targets = [s for s in select_critical_scenes(non_presenter_scenes)
                       if not (s.animation.status == Status.COMPLETED
                               and (s.animation.meta or {}).get("provider") == "remotion"
                               and (s.animation.meta or {}).get("composition") == comp)]

            self.p.set_stage("animation", Status.RUNNING, done=0, total=max(1, len(targets)))
            self.p.activity(f"Stage 8/10: Rendering {len(targets)} Remotion [{comp}] motion-graphic card(s) for critical scenes...")

            done_ids = render_critical_scene_cards(
                self.p, targets,
                progress=lambda d, t: self.p.progress("animation", d, max(1, t)),
                cancel=self.is_cancelled, select=False,
                composition=comp,
            ) if targets else []

            if self._cancel_flag: raise PipelineCancelled()
            self.p.save_scenes()
            elapsed = round(max(0.1, time.perf_counter() - t0), 1)
            self.p.set_stage("animation", Status.COMPLETED, done=len(targets), total=max(1, len(targets)),
                             duration_override=elapsed)
            self.p.set_stage("presenter", Status.COMPLETED, done=len(presenter_scenes), total=max(1, len(presenter_scenes)))
            log.info("Remotion [%s] cards rendered for scenes %s in %.1fs (others use Ken Burns)", comp, done_ids, elapsed)
            return






        if anim_prov_name == "kenburns" or pct == 0:



            v_provider = get_video_provider("none")



        elif anim_prov_name:



            v_provider = get_video_provider(anim_prov_name)



        else:



            v_provider = get_video_provider()







        avail, reason = v_provider.available()



        if not avail or (v_provider.is_cloud and not cloud_enabled and anim_prov_name != v_provider.name):



            # Fall back to Ken Burns for all scenes



            if chosen_ids:



                log.info("Video provider unavailable or cloud disabled (%s); using Ken Burns for non-presenter scenes", reason)



            elapsed = round(max(0.1, time.perf_counter() - t0), 1)



            self.p.set_stage("animation", Status.COMPLETED, done=len(scenes), total=len(scenes), duration_override=elapsed)
            self.p.set_stage("presenter", Status.COMPLETED, done=len(presenter_scenes), total=max(1, len(presenter_scenes)))



            return







        to_gen = [s for s in non_presenter_scenes if s.ai_video and s.animation.status != Status.COMPLETED]



        total_anim = len(to_gen)



        self.p.set_stage("animation", Status.RUNNING, done=0, total=total_anim)







        for i, s in enumerate(to_gen):



            if self._cancel_flag: raise PipelineCancelled()







            # Dynamic check: did the user switch the animation engine between scenes?



            latest_anim = self.get_stage_model("animation")



            if latest_anim and latest_anim != anim_prov_name:



                log.info("Dynamic animation engine switch between scenes: '%s' -> '%s' (Scene %d)",



                         anim_prov_name, latest_anim, s.scene_id)



                anim_prov_name = latest_anim



                v_provider = get_video_provider("none" if anim_prov_name == "kenburns" else anim_prov_name)







            self.p.activity(f"Stage 8/10: Generating AI video clip {i + 1}/{total_anim} (scene {s.scene_id}, {anim_prov_name})...")



            s.animation.status = Status.RUNNING



            self.p.save_scenes()







            img_path = self.p.abs(s.image.path)



            out_clip = self.p.path("animation", f"{s.tag}.mp4")







            try:



                from agents.prompts_common import build_historically_grounded_video_prompt
                _res_ws = (self.p.read_json("research/research.json", {}) or {}).get("world_setting") or {}
                _strict_hist = bool(
                    (self.p.data.settings.get("animation") or {}).get(
                        "strict_historical_accuracy",
                        (self.p.data.settings.get("script") or {}).get("strict_historical_accuracy", True),
                    )
                )
                _video_prompt = build_historically_grounded_video_prompt(
                    s.visual_description,
                    world_setting=_res_ws,
                    strict_historical_accuracy=_strict_hist,
                )
                meta = v_provider.generate(img_path, _video_prompt, float(s.audio_duration or 6.0), out_clip, cancel=self.is_cancelled)



                s.animation.status = Status.COMPLETED



                s.animation.path = self.p.rel(out_clip)



                s.animation.meta = meta



                s.animation.error = None







                with self.p.lock:



                    if v_provider.is_cloud:



                        self.p.data.usage.video_clips_cloud += 1



                        rate = float(load_providers().get("pricing", {}).get("video_clip_usd", 0.5))



                        self.p.data.usage.estimated_cost_usd += rate



                    else:



                        self.p.data.usage.video_clips_local += 1



                    self.p.save()







            except Exception as e:

                log.warning("Video clip generation failed for scene %d (%s); falling back to Ken Burns", s.scene_id, e)

                s.animation.status = Status.SKIPPED

                s.animation.error = f"Video gen failed: {e}; used Ken Burns"

                err_low = str(e).lower()
                if any(k in err_low for k in ("http 404", "not_found", "http 402", "payment required", "credits are depleted")):
                    log.warning("Circuit-breaking %s animation stage after fatal provider error (%s); skipping remaining scenes to Ken Burns", anim_prov_name, str(e)[:120])
                    for rem in to_gen[i + 1:]:
                        rem.animation.status = Status.SKIPPED
                        rem.animation.error = f"Skipped after {anim_prov_name} fatal error; used Ken Burns"
                    self.p.save_scenes()
                    break







            self.p.save_scenes()



            self.p.progress("animation", i + 1, total_anim)







        elapsed = round(max(0.1, time.perf_counter() - t0), 1)



        self.p.set_stage("animation", Status.COMPLETED, done=total_anim, total=total_anim, duration_override=elapsed)
        self.p.set_stage("presenter", Status.COMPLETED, done=len(presenter_scenes), total=max(1, len(presenter_scenes)))



        try:



            from core.pricing import calculate_and_update_project_costs



            calculate_and_update_project_costs(self.p)



        except Exception as cost_err:



            log.warning("Cost update after animation: %s", cost_err)



        log.info("Animation stage complete in %.1fs", elapsed)


    # ---------------- Stage 9: Final Render ----------------


    # ---------------- Stage 9: Render ----------------

    def _run_render(self) -> None:
        if self._cancel_flag:
            raise PipelineCancelled()
        self.p.sync_avatar_disabled_state()
        super()._run_render()
