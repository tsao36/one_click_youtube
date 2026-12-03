# BlueMagpie batch voiceover

This standalone tool uses the web app's existing local BlueMagpie HTTP server. It segments a Traditional Chinese `.txt` or `.md` script, normalizes each sentence, caches one WAV per sentence, records results in a JSON manifest, optionally runs ASR/CER checks, then stitches passing audio with paragraph-aware pauses and FFmpeg EBU R128 loudness normalization.

## What carries over from the web app

The app already runs BlueMagpie in non-streaming mode and exposes its CFG, step count, reference audio, chunking, and native badcase retry settings. It also already has technical-name pronunciation normalization and per-scene audio regeneration. Use the UI for ordinary video-project voiceovers; use this batch tool when you need a portable, auditable script-to-track workflow with sentence-level caching and a manifest.

This config starts with the app's reference-audio defaults (CFG 2.8, 18 inference steps, retry threshold 6). The proposed 9-step setting is not the app's current reference-audio default. The server's own chunking and peak normalization are disabled for these individual sentence requests; the batch pipeline handles pauses and final integrated loudness. Seed 42 is sent for each sentence. Reference transcripts are passed as the server's optional prosody prompt; reference audio itself performs the voice conditioning.

## Setup

1. Copy `reference.wav` into this directory or change `reference_wav` in `config.yaml`. Use a clean, quiet sample; the app recommends at least 3 seconds and prepares a usable window from longer clips.
2. Fill in `reference_text` with the exact transcript of that reference clip.
3. Start the existing service from the repository root in PowerShell:

   ```powershell
   .\run_bluemagpie.ps1
   ```

4. Ensure `ffmpeg` is on `PATH`. The app's `.venv` already includes PyYAML and requests. Run the CLI with that interpreter:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.bluemagpie_batch.run_pipeline .\my_script.md --config .\scripts\bluemagpie_batch\config.yaml --output-dir .\output\my_video --output .\output\my_video\voiceover.wav
   ```

The manifest and sentence WAVs are written under `--output-dir`. Existing sentence WAVs are reused. The final WAV is written to `--output` and normalized to the configured integrated LUFS target (default -16 LUFS, true peak ceiling -1 dBTP).

## QA and targeted regeneration

ASR is optional because `faster-whisper` is not part of the app's current Python environment. Install it into `.venv` if desired, then pass `--qa`:

```powershell
.\.venv\Scripts\python.exe -m pip install faster-whisper
.\.venv\Scripts\python.exe -m scripts.bluemagpie_batch.run_pipeline .\my_script.md --config .\scripts\bluemagpie_batch\config.yaml --output-dir .\output\my_video --output .\output\my_video\voiceover.wav --qa
```

QA writes the ASR transcript, CER, attempt count, and flag to `manifest.json`. Clips above `cer_threshold` are regenerated up to `max_retries`; the final stitch is skipped while any clip is still flagged. ASR CER is a screening signal, not a pronunciation verdict, so listen to flagged clips.

To regenerate one sentence, read its `sentence_id` from `manifest.json` and use:

```powershell
.\.venv\Scripts\python.exe -m scripts.bluemagpie_batch.run_pipeline .\my_script.md --config .\scripts\bluemagpie_batch\config.yaml --output-dir .\output\my_video --sentence-id p001s002 --force
```

Then run the full command again to rebuild the stitched track. Without `--force`, a sentence WAV already on disk is treated as cached. The CLI accepts a single paragraph-only batch for targeted work and does not stitch in that mode.
