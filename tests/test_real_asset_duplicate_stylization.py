import shutil
from types import SimpleNamespace

import pytest

from core.models import Scene
import core.real_asset_pipeline as real_assets


def _fake_project(tmp_path, asset_ids):
    (tmp_path / "research").mkdir(parents=True)
    (tmp_path / "assets" / "real").mkdir(parents=True)
    (tmp_path / "images").mkdir()
    (tmp_path / "animation").mkdir()

    assets = []
    for asset_id, filename in asset_ids:
        source = tmp_path / "assets" / "real" / filename
        source.write_bytes(b"identical source photo")
        assets.append({
            "id": asset_id,
            "file": filename,
            "kind": "image",
            "source": "wikimedia",
            "source_title": "Example photo",
            "source_url": f"https://example.test/{filename}",
            "license": "CC BY",
            "author": "Example author",
            "caption": "A documentary source photo",
            "width": 1600,
            "height": 900,
        })

    (tmp_path / "research" / "real_assets.json").write_text(
        __import__("json").dumps({"assets": assets}), encoding="utf-8"
    )
    scenes = [Scene(scene_id=i, narration=f"Scene {i}") for i in range(1, len(asset_ids) + 1)]
    project = SimpleNamespace(
        id="test_project",
        dir=tmp_path,
        scenes=scenes,
        settings={
            "video": {"visual_style": "anime_1980"},
            "images": {"provider": "nano-banana-2.1"},
        },
        data=SimpleNamespace(
            settings={"seed": 42},
            usage=SimpleNamespace(images_cloud=0, images_local=0),
        ),
        path=lambda *parts: tmp_path.joinpath(*parts),
        rel=lambda path: path.relative_to(tmp_path).as_posix(),
        abs=lambda path: tmp_path / path if path else None,
        save_scenes=lambda: None,
        clear_clips_cache=lambda: None,
        invalidate=lambda *_: None,
        save=lambda: None,
    )
    return project, assets


@pytest.mark.parametrize("asset_ids", [
    [("same-id", "first.jpg"), ("same-id", "first.jpg")],
    [("asset-one", "first.jpg"), ("asset-two", "second.jpg")],
])
def test_reused_real_asset_keeps_first_photo_and_stylizes_later_use(monkeypatch, tmp_path, asset_ids):
    project, assets = _fake_project(tmp_path, asset_ids)
    stylize_calls = []

    def fake_fit(source, destination, **_kwargs):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

    def fake_stylize(_project, scene, source, destination):
        stylize_calls.append((scene.scene_id, source))
        destination.write_bytes(b"style-rendered derivative")
        return {
            "provider": "nano-banana-2.1",
            "model": "gemini-3.1-flash-lite-image",
            "is_cloud": True,
            "width": 1376,
            "height": 768,
        }, "anime_1980"

    monkeypatch.setattr(real_assets, "_fit_16x9", fake_fit)
    monkeypatch.setattr(real_assets, "_stylize_reused_asset", fake_stylize)
    monkeypatch.setattr("core.image_upscaler.is_image_low_resolution", lambda _path: (False, 1600, 900))

    real_assets.apply_assignments(project, {
        1: {"asset": assets[0]["id"], "score": 9},
        2: {"asset": assets[1]["id"], "score": 8},
    })

    assert (tmp_path / "images" / "scene_001.png").read_bytes() == b"identical source photo"
    assert (tmp_path / "images" / "scene_002.png").read_bytes() == b"style-rendered derivative"
    assert stylize_calls == [(2, tmp_path / "assets" / "real" / assets[1]["file"])]
    assert project.scenes[0].image.meta["provider"] == "real_asset"
    assert project.scenes[1].image.meta["provider"] == "nano-banana-2.1"
    assert project.scenes[1].image.meta["stylized_from_real_asset"] is True
    assert project.scenes[1].image.meta["source_asset_id"] == assets[1]["id"]
    assert project.scenes[1].image.meta["duplicate_style_status"] == "completed"
    assert project.data.usage.images_cloud == 1


def test_failed_duplicate_stylization_keeps_source_photo_and_records_status(monkeypatch, tmp_path):
    project, assets = _fake_project(tmp_path, [("shared", "first.jpg"), ("shared", "first.jpg")])

    def fake_fit(source, destination, **_kwargs):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

    def fail_stylize(*_args):
        raise RuntimeError("mock image provider failure")

    monkeypatch.setattr(real_assets, "_fit_16x9", fake_fit)
    monkeypatch.setattr(real_assets, "_stylize_reused_asset", fail_stylize)
    monkeypatch.setattr("core.image_upscaler.is_image_low_resolution", lambda _path: (False, 1600, 900))

    real_assets.apply_assignments(project, {
        1: {"asset": assets[0]["id"], "score": 9},
        2: {"asset": assets[1]["id"], "score": 8},
    })

    assert (tmp_path / "images" / "scene_002.png").read_bytes() == b"identical source photo"
    assert project.scenes[1].image.meta["duplicate_style_status"] == "skipped"
    assert project.scenes[1].image.meta["duplicate_style_error"] == "mock image provider failure"
