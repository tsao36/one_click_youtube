from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path


def _silence(path: Path, ms: int, sample_rate: int = 24000) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(b"\0\0" * int(sample_rate * ms / 1000))


def stitch(rows: list[dict], output: Path, config: dict) -> None:
    ffmpeg = config.get("ffmpeg", "ffmpeg")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bluemagpie-stitch-") as temp:
        temp_path = Path(temp)
        ordered = []
        current_paragraph = None
        for index, row in enumerate(rows):
            if current_paragraph is not None:
                pause = int(config.get("paragraph_pause_ms", 900) if row["paragraph_id"] != current_paragraph else config.get("sentence_pause_ms", 350))
                silence = temp_path / f"pause_{index:05}.wav"
                _silence(silence, pause, int(config.get("sample_rate", 24000)))
                ordered.append(silence)
            ordered.append(Path(row["audio_path"]).resolve())
            current_paragraph = row["paragraph_id"]
        concat_file = temp_path / "concat.txt"
        concat_file.write_text("\n".join("file '" + str(path).replace("'", "'\\''") + "'" for path in ordered), encoding="utf-8")
        command = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-af", f"loudnorm=I={config.get('target_lufs', -16)}:TP=-1.0:LRA=11", "-ar", str(config.get("sample_rate", 24000)), "-c:a", "pcm_s16le", str(output)]
        subprocess.run(command, check=True, capture_output=True, text=True)
