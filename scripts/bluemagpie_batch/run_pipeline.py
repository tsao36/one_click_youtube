from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from .postprocess import stitch
from .preprocess import load_pronunciation_map, normalize
from .qa_check import check as qa_check
from .segmenter import paragraphs_from_file, sentences
from .synthesizer import synthesize


def _save(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def run(args: argparse.Namespace) -> None:
    config_path = args.config.resolve()
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    base = config_path.parent
    for key in ("reference_wav", "pronunciation_map"):
        if config.get(key):
            candidate = Path(config[key])
            config[key] = str(candidate if candidate.is_absolute() else (base / candidate).resolve())
    reference = Path(config["reference_wav"])
    if not reference.is_file():
        raise FileNotFoundError(f"Reference WAV not found: {reference}")
    src = args.input.resolve()
    root = args.output_dir.resolve()
    manifest_path = root / "manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"source": str(src), "sentences": []}
    rows = existing["sentences"]
    if existing.get("source") != str(src):
        raise ValueError(f"Manifest belongs to a different source file: {existing.get('source')}")
    if not rows:
        mapping = load_pronunciation_map(Path(config.get("pronunciation_map", "")))
        for p_id, paragraph in enumerate(paragraphs_from_file(src), 1):
            for raw in sentences(paragraph):
                sentence_id = f"p{p_id:03d}s{len([r for r in rows if r['paragraph_id'] == p_id]) + 1:03d}"
                rows.append({"sentence_id": sentence_id, "paragraph_id": p_id, "raw_text": raw, "normalized_text": normalize(raw, mapping), "audio_path": str(root / "audio" / f"{sentence_id}.wav"), "status": "pending"})
        existing["sentences"] = rows
        _save(manifest_path, existing)
    selected = [r for r in rows if not args.sentence_id or r["sentence_id"] == args.sentence_id]
    if args.sentence_id and not selected:
        raise ValueError(f"Unknown sentence id: {args.sentence_id}")
    for row in selected:
        audio = Path(row["audio_path"])
        if audio.exists() and not args.force:
            row["status"] = row.get("status", "cached")
        else:
            row["status"] = "synthesizing"
            _save(manifest_path, existing)
            synthesize(row["normalized_text"], audio, config)
            row["status"] = "generated"
        if args.qa:
            for attempt in range(int(config.get("max_retries", 2)) + 1):
                hypothesis, cer, flagged = qa_check(audio, row["normalized_text"], config)
                row.update({"asr_text": hypothesis, "cer": cer, "qa_flagged": flagged, "qa_attempts": attempt + 1})
                if not flagged or attempt >= int(config.get("max_retries", 2)):
                    break
                synthesize(row["normalized_text"], audio, config)
            row["status"] = "failed_qa" if row.get("qa_flagged") else "passed"
        _save(manifest_path, existing)
        print(f"{row['sentence_id']}: {row['status']}")
    if not args.sentence_id:
        failed = [r for r in rows if not Path(r["audio_path"]).is_file() or (args.qa and r.get("qa_flagged"))]
        if failed:
            print(f"Skipping final stitch: {len(failed)} sentence(s) are missing or failed QA.", file=sys.stderr)
        else:
            stitch(rows, args.output.resolve(), config)
            existing["final_audio"] = str(args.output.resolve())
            _save(manifest_path, existing)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sentence-cached BlueMagpie batch voiceover pipeline")
    parser.add_argument("input", type=Path, help="Source .txt or .md script")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.yaml"))
    parser.add_argument("--output-dir", type=Path, default=Path("output/bluemagpie_batch"))
    parser.add_argument("--output", type=Path, default=Path("voiceover.wav"))
    parser.add_argument("--sentence-id", help="Only synthesize or regenerate the selected manifest sentence")
    parser.add_argument("--force", action="store_true", help="Regenerate cached sentence audio")
    parser.add_argument("--qa", action="store_true", help="Run optional faster-whisper CER checks")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
