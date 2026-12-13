"""Tests for OpenMOSS MOSS-TTS voice profile integration and custom voice upload."""
from __future__ import annotations

import io
import math
import struct
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from providers.tts import MossTTS, get_tts_provider


def _make_wav_bytes(duration_s: float = 3.0, sr: int = 24000) -> bytes:
    """Generate a valid PCM16 mono WAV clip (440 Hz tone) for upload tests."""
    n_samples = int(duration_s * sr)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            val = int(8000 * math.sin(2.0 * math.pi * 440.0 * i / sr))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def test_moss_tts_provider_registered():
    prov = get_tts_provider("moss_tts")
    assert isinstance(prov, MossTTS)
    assert prov.name == "moss_tts"
    assert prov.supports_cloning is True

    alias = get_tts_provider("moss")
    assert isinstance(alias, MossTTS)


def test_moss_tts_generate_speech_local_server(tmp_path: Path):
    ref_wav = tmp_path / "my_voice.wav"
    ref_wav.write_bytes(_make_wav_bytes(1.0))
    out_wav = tmp_path / "out.wav"
    fake_output = _make_wav_bytes(1.5)

    prov = MossTTS({
        "endpoint": "http://127.0.0.1:50050/tts",
        "model": "OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5",
        "timeout_seconds": 30,
    })

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = fake_output
    mock_resp.headers = {"X-Infer-Seconds": "1.23"}

    with (
        patch("providers.tts.ensure_moss_tts_server", return_value={"loaded": True, "device": "cuda"}),
        patch("providers.tts.requests.post", return_value=mock_resp) as mock_post,
    ):
        meta = prov.generate_speech(
            "你好，這是 MOSS-TTS 測試語音。",
            {
                "name": "my_moss_voice",
                "display_name": "My MOSS Voice",
                "provider": "moss_tts",
                "moss_model": "OpenMOSS-Team/MOSS-TTS-v1.5",
                "moss_language": "Chinese",
                "reference_wav": str(ref_wav),
                "reference_text": "這是我上傳的聲音範本",
            },
            out_wav,
        )

    assert out_wav.exists()
    assert out_wav.read_bytes() == fake_output
    assert meta["provider"] == "moss_tts"
    assert meta["model"] == "OpenMOSS-Team/MOSS-TTS-v1.5"
    assert meta["language"] == "Chinese"
    assert meta["infer_seconds"] == "1.23"

    _, kwargs = mock_post.call_args
    assert kwargs["data"]["model"] == "OpenMOSS-Team/MOSS-TTS-v1.5"
    assert kwargs["data"]["reference_wav"] == str(ref_wav)
    assert kwargs["data"]["reference_text"] == "這是我上傳的聲音範本"
    assert kwargs["data"]["language"] == "Chinese"


def test_moss_tts_generate_speech_openai_compat(tmp_path: Path):
    ref_wav = tmp_path / "ref.wav"
    ref_wav.write_bytes(_make_wav_bytes(1.0))
    out_wav = tmp_path / "out_oai.wav"
    fake_output = _make_wav_bytes(1.0)

    prov = MossTTS({
        "endpoint": "http://127.0.0.1:8091/v1/audio/speech",
        "model": "OpenMOSS-Team/MOSS-TTS-v1.5",
    })

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = fake_output
    mock_resp.headers = {}

    with patch("providers.tts.requests.post", return_value=mock_resp) as mock_post:
        meta = prov.generate_speech(
            "Hello from MOSS-TTS.",
            {
                "provider": "moss_tts",
                "reference_wav": str(ref_wav),
                "reference_text": "Reference transcript",
                "moss_language": "English",
            },
            out_wav,
        )

    assert out_wav.read_bytes() == fake_output
    assert meta["provider"] == "moss_tts"
    _, kwargs = mock_post.call_args
    assert kwargs["json"]["ref_audio"] == str(ref_wav)
    assert kwargs["json"]["ref_text"] == "Reference transcript"
    assert kwargs["json"]["language"] == "English"


def test_voice_api_create_upload_and_customize_moss_tts(tmp_path: Path, monkeypatch):
    import api_server
    import generators.voice_generator as vg

    voices_dir = tmp_path / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(vg, "VOICES_DIR", voices_dir)
    monkeypatch.setattr(vg, "ROOT", tmp_path)
    monkeypatch.setattr(api_server, "DATA_DIR", tmp_path)

    client = TestClient(api_server.app)
    wav_bytes = _make_wav_bytes(3.5)

    # 1. Create a MOSS-TTS voice profile with an uploaded custom voice clip
    resp = client.post(
        "/api/voices",
        data={
            "name": "custom_moss_user",
            "display_name": "My Custom MOSS Voice",
            "provider": "moss_tts",
            "moss_model": "OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5",
            "moss_language": "Chinese",
            "reference_text": "你好，這是我自己錄製的聲音。",
            "gender": "male",
            "age": "30",
        },
        files={"reference_file": ("my_voice.wav", wav_bytes, "audio/wav")},
    )
    assert resp.status_code == 200, resp.text
    created = resp.json()
    assert created["name"] == "custom_moss_user"
    assert created["provider"] == "moss_tts"
    assert created["moss_model"] == "OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5"
    assert created["moss_language"] == "Chinese"
    assert created["reference_text"] == "你好，這是我自己錄製的聲音。"
    assert created["reference_wav"].endswith("reference.wav")
    assert (voices_dir / "custom_moss_user" / "reference.wav").is_file()

    # 2. Customize MOSS-TTS model & language via PATCH
    patch_resp = client.patch(
        "/api/voices/custom_moss_user",
        json={
            "moss_model": "OpenMOSS-Team/MOSS-TTS-v1.5",
            "moss_language": "English",
            "reference_text": "Updated custom transcript.",
        },
    )
    assert patch_resp.status_code == 200, patch_resp.text
    updated = patch_resp.json()
    assert updated["moss_model"] == "OpenMOSS-Team/MOSS-TTS-v1.5"
    assert updated["moss_language"] == "English"
    assert updated["reference_text"] == "Updated custom transcript."

    # 3. Replace custom voice clip via POST /api/voices/{name}/reference
    new_wav = _make_wav_bytes(4.0)
    rep_resp = client.post(
        "/api/voices/custom_moss_user/reference",
        data={"reference_text": "Second custom recording.", "auto_transcribe": "false"},
        files={"reference_file": ("voice_v2.wav", new_wav, "audio/wav")},
    )
    assert rep_resp.status_code == 200, rep_resp.text
    replaced = rep_resp.json()
    assert replaced["reference_text"] == "Second custom recording."
    assert replaced["reference_seconds"] >= 3.0

    # 4. Verify MOSS-TTS appears in /api/stage-models voice providers
    models_resp = client.get("/api/stage-models")
    assert models_resp.status_code == 200
    voice_ids = [m["id"] for m in models_resp.json()["stages"]["voice"]]
    assert "moss_tts" in voice_ids
