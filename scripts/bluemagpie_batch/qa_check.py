from __future__ import annotations

import re
from pathlib import Path


def _cer(reference: str, hypothesis: str) -> float:
    ref = re.sub(r"[\s，。！？、；：,.!?;:]", "", reference)
    hyp = re.sub(r"[\s，。！？、；：,.!?;:]", "", hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, char in enumerate(ref, 1):
        cur = [i]
        for j, other in enumerate(hyp, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (char != other)))
        prev = cur
    return prev[-1] / len(ref)


def transcribe(path: Path, config: dict) -> str:
    backend = config.get("asr_backend", "faster-whisper")
    if backend != "faster-whisper":
        raise ValueError(f"Unsupported ASR backend: {backend}. Install faster-whisper to enable automatic QA.")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("ASR requested but faster-whisper is not installed in this Python environment") from exc
    if not hasattr(transcribe, "_model"):
        transcribe._model = WhisperModel(config.get("asr_model", "small"), device=config.get("asr_device", "cpu"), compute_type=config.get("asr_compute_type", "int8"))
    segments, _ = transcribe._model.transcribe(str(path), language="zh", beam_size=5)
    return "".join(segment.text for segment in segments).strip()


def check(path: Path, reference: str, config: dict) -> tuple[str, float, bool]:
    hypothesis = transcribe(path, config)
    cer = _cer(reference, hypothesis)
    return hypothesis, cer, cer > float(config.get("cer_threshold", 0.15))
