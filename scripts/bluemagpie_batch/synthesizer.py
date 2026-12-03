from __future__ import annotations

from pathlib import Path

import requests


def synthesize(text: str, output: Path, config: dict) -> None:
    endpoint = config.get("endpoint", "http://127.0.0.1:8008/tts")
    data = {
        "text": text,
        "reference_wav": str(Path(config["reference_wav"]).resolve()),
        "prompt_text": config.get("reference_text", ""),
        "prompt_wav": str(Path(config["reference_wav"]).resolve()),
        "use_prosody_prompt": "true" if config.get("reference_text") else "false",
        "cfg_value": config.get("cfg_value", 2.8),
        "inference_timesteps": config.get("inference_timesteps", 18),
        "seed": config.get("seed", 42),
        "chunk_sentences": "false",
        "retry_badcase": "true",
        "retry_badcase_ratio_threshold": config.get("retry_badcase_ratio_threshold", 6.0),
        "retry_badcase_max_times": config.get("retry_badcase_max_times", 3),
        "normalize_loudness": "false",
    }
    response = requests.post(endpoint, data=data, timeout=config.get("timeout_seconds", 600))
    response.raise_for_status()
    if not response.content.startswith(b"RIFF"):
        raise ValueError("BlueMagpie returned data that is not a WAV file")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(response.content)
