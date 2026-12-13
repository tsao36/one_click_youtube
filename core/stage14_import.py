"""Import a complete external documentary plan into the normal project artifacts."""
from __future__ import annotations

import json
import re

from agents.prompt_generator import project_style
from agents.scene_planner import count_units, split_subtitle_chunks
from agents.script_writer import script_markdown, target_words
from core.base_pipeline import apply_presenter_placement
from core.config import load_settings
from core.models import Scene, Status
from core.project_manager import atomic_write_json


def required_text(row, key, location):
    value = row.get(key) if isinstance(row, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location}.{key} must contain text.")
    return value.strip()


def parse_stage14(raw, language, wpm):
    try:
        package = json.loads(raw.lstrip("\ufeff").strip())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(package, dict) or package.get("format") != "documentary-stage1-4-v1":
        raise ValueError('Expected "format": "documentary-stage1-4-v1".')
    required_text(package, "title", "package")
    required_text(package, "main_question", "package")
    sections = package.get("script")
    if not isinstance(sections, list) or not sections:
        raise ValueError("script must contain at least one section.")

    scenes = []
    rate = target_words(1, wpm, language) / 60
    for i, section in enumerate(sections, 1):
        label = f"Section {i}"
        name = required_text(section, "name", label)
        remaining = re.sub(r"\s+", " ", required_text(section, "text", label))
        shots = section.get("scenes")
        if not isinstance(shots, list) or not shots:
            raise ValueError(f"{label} must contain at least one scene.")
        for j, shot in enumerate(shots, 1):
            location = f"{label}, scene {j}"
            narration = required_text(shot, "narration", location)
            prompt = required_text(shot, "image_prompt", location)
            fragment = re.sub(r"\s+", " ", narration)
            if not remaining.startswith(fragment):
                raise ValueError(f"{location} narration differs from the script. Expected text beginning {remaining[:64]!r}.")
            remaining = remaining[len(fragment):].lstrip()
            scenes.append(Scene(
                scene_id=len(scenes) + 1, section=name, narration=narration,
                estimated_duration=max(0.1, round(count_units(narration) / rate, 2)),
                subtitle_chunks=split_subtitle_chunks(narration),
                visual_description=prompt, visual_prompt=prompt, prompt=prompt,
            ))
        if remaining:
            raise ValueError(f"{label} has script text left after its final scene: {remaining[:64]!r}.")
    return package, scenes


def save_stage14(project, package, scenes, research, script):
    project.data.title = script["title"]
    research["mode"] = "documentary-stage1-4-v1"
    project.write_json("research/stage1-4.json", package)
    project.write_json("research/research.json", research)
    for filename in ("imported_script", "script", "script_original", "script_final"):
        # The generated-script writer rewrites punctuation. Keep validated scene text in sync.
        atomic_write_json(project.path("script", f"{filename}.json"), script)
    project.write_text("script/script.md", script_markdown(script))

    settings = project.settings
    seed = int(settings.get("seed", 12345))
    style = project_style({**settings, "visual_styles": load_settings().get("visual_styles", {})}, seed)
    project.data.style = style
    prompts = []
    for scene in scenes:
        scene.seed = seed + scene.scene_id
        scene.visual_style = style["key"]
        prompts.append({"scene_id": scene.scene_id, "prompt": scene.prompt, "visual_prompt": scene.prompt,
                        "negative": "", "seed": scene.seed, "style_key": style["key"]})
    scenes = apply_presenter_placement(scenes, settings.get("presenter_placement"),
                                       settings.get("default_avatar"), project_voice_profile=settings.get("voice_profile"))
    project.set_scenes(scenes)
    project.write_json("prompts/image_prompts.json", prompts)
    for stage, count in (("research", 1), ("script", script["word_count"]), ("scenes", len(scenes)), ("prompts", len(prompts))):
        project.set_stage(stage, Status.COMPLETED, done=count, total=count, duration_override=0.1)
    project.activity("Imported Stages 1–4. Ready for Stage 5 images.")
