from pathlib import Path
from unittest.mock import MagicMock

from agents.prompt_generator import compose, generate_prompts, project_style
from core.config import load_settings
from core.models import Scene


STYLE_KEY = "squibble_art"


def test_squibble_art_style_is_available_in_settings_and_ui():
    settings = load_settings()
    assert STYLE_KEY in settings.get("visual_styles", {})
    st = settings["visual_styles"][STYLE_KEY]
    assert "squibble" in st["style"].lower()
    assert "colored-pencil" in st["style"].lower()
    assert "fine-liner ink" in st["style"].lower()
    assert "picture frame" in st["negative"].lower()

    root = Path(__file__).parents[1]
    index_html = (root / "ui" / "index.html").read_text(encoding="utf-8")
    app_js = (root / "ui" / "app.js").read_text(encoding="utf-8")

    assert f'<option value="{STYLE_KEY}">' in index_html
    assert f"value: '{STYLE_KEY}'" in app_js
    assert app_js.count(f'<option value="{STYLE_KEY}">') >= 2


def test_squibble_art_compose_preserves_hand_drawn_style_without_cartoon_explainer_override():
    settings = load_settings()
    style = project_style(
        {
            "video": {"visual_style": STYLE_KEY},
            "visual_styles": settings["visual_styles"],
        },
        seed=42,
    )

    prompt = compose(
        {
            "subject": "A bustling commuter train station platform at dusk",
            "environment": "Elevated urban railway tracks with waiting commuters",
            "composition": "Wide hand-drawn perspective shot",
        },
        style,
        [],
        "image",
    )

    assert style["key"] == STYLE_KEY
    assert "squibble" in prompt.lower()
    assert "colored-pencil" in prompt.lower()
    assert "circular-head cartoon figure" not in prompt.lower()
    assert "minimalist 2d vector explainer" not in prompt.lower()


def test_squibble_art_special_directive_in_generate_prompts():
    settings = load_settings()
    style = project_style(
        {
            "video": {"visual_style": STYLE_KEY},
            "visual_styles": settings["visual_styles"],
        },
        seed=42,
    )

    captured_prompts = []

    mock_client = MagicMock()

    def fake_json(prompt, system, temperature=0.5, validate=None):
        captured_prompts.append(prompt)
        raw = {
            "prompts": [
                {
                    "id": 1,
                    "subject": "A crowded neighborhood bakery counter with fresh loaves",
                    "environment": "Cozy sunlit corner street bakery interior",
                    "composition": "Gently flattened overhead sketchbook framing",
                    "lighting": "Bright even natural paper illumination",
                    "mood": "Warm and whimsical",
                }
            ]
        }
        return validate(raw) if validate else raw

    mock_client.json.side_effect = fake_json

    scenes = [
        Scene(
            scene_id=1,
            section="Hook",
            narration="清晨的社區麵包店剛出爐第一批手工麵包。",
            visual_description="Neighborhood bakery counter filled with warm bread",
        )
    ]

    out = generate_prompts(scenes, style, bible={}, client=mock_client)
    assert len(out) == 1
    assert len(captured_prompts) == 1
    prompt_text = captured_prompts[0]
    assert "SPECIAL STYLE DIRECTIVE (SQUIBBLE ART" in prompt_text
    assert "colored-pencil and marker scribble hatching" in prompt_text
    assert "full-bleed artwork" in prompt_text
    assert "squibble" in out[0]["prompt"].lower()
