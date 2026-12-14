"""Integration tests for Remotion Stage Studio Dual-Host & Ambient Music endpoints and audio mixer."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from api_server import app
from core.config import ROOT
from generators.dual_host_remotion import (
    mix_dual_host_master_audio,
    prepare_bgm_track,
    probe_duration,
)


def test_remotion_console_music_tracks_endpoint():
    client = TestClient(app)
    resp = client.get("/api/remotion-console/music-tracks")
    assert resp.status_code == 200
    data = resp.json()
    assert "tracks" in data and len(data["tracks"]) > 0
    first = data["tracks"][0]
    assert "filename" in first and "url" in first
    assert first["url"].startswith("/api/music/audio/")


def test_remotion_console_dual_host_k21_sample_endpoint():
    client = TestClient(app)
    resp = client.get("/api/remotion-console/dual-host/sample-k21")
    assert resp.status_code == 200
    data = resp.json()
    assert data["source_url"] == "https://www.youtube.com/watch?v=jFrJtmakn-M"
    assert data["host_a"]["name"] == "嘻哈小曹"
    assert data["host_b"]["name"] == "Kelly"
    assert data["host_b"]["still_sec"] == 3.5
    assert data["cuts"]["mode"] == "razor_hard"
    assert data["soundtrack"]["bgm_mode"] == "ambient_library"
    assert len(data["sections"]) == 15  # 1 intro_chat + 14 mv_and_commentary


def test_prepare_ambient_bgm_and_mix_audio(tmp_path: Path):
    music_dir = ROOT / "data" / "music"
    tracks = list((music_dir / "chill").glob("*.wav"))
    assert tracks, "Expected at least one chill track in data/music/chill"
    rel = tracks[0].relative_to(music_dir).as_posix()

    bgm_out = tmp_path / "bgm.mp3"
    res_path = prepare_bgm_track("ambient_library", rel, bgm_out, lowpass_hz=2200)
    assert res_path is not None and res_path.exists()

    # Probe 48kHz stereo MP3
    ffprobe = str(ROOT / "tools" / "ffmpeg" / "bin" / "ffprobe.exe")
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "stream=sample_rate,channels", "-of", "json", str(bgm_out)],
        text=True,
    )
    info = json.loads(out)
    assert info["streams"][0]["sample_rate"] == "48000"
    assert info["streams"][0]["channels"] == 2

    # Test mix_dual_host_master_audio on a 4-second synthetic timeline using real K21 TTS + ambient BGM
    k21_pub = ROOT / "remotion-video" / "public"
    tts_sample = k21_pub / "k21" / "tts" / "line_001_tsao.mp3"
    assert tts_sample.exists()
    # Stage bgm inside tmp_path as relative path under public_dir
    bgm_rel = "bgm.mp3"
    tts_copy = tmp_path / "tts.mp3"
    tts_copy.write_bytes(tts_sample.read_bytes())

    props = {
        "totalFrames": 180,  # 6.0s at 30fps
        "bgmSrc": bgm_rel,
        "whooshSrc": None,
        "segments": [
            {
                "id": "intro_chat",
                "kind": "intro_chat",
                "startFrame": 0,
                "durationInFrames": 180,
                "turns": [
                    {
                        "lineId": "001",
                        "speaker": "tsao",
                        "audioSrc": "tts.mp3",
                        "startOffsetFrames": 2,
                        "durationFrames": 150,
                    }
                ],
            }
        ],
    }
    master_out = tmp_path / "master_mix.mp3"
    stats = mix_dual_host_master_audio(props, tmp_path, master_out, bgm_volume=0.14)
    assert master_out.exists()
    assert abs(probe_duration(master_out) - 6.0) < 0.15
    assert stats["mean_volume"] is not None and stats["max_volume"] is not None
