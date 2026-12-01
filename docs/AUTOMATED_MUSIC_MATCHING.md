# Automated background-music matching

Stage 7 classifies the video's overall mood and selects one matching ambient
track for the full video.

## Runtime flow

1. Classify the whole video as `happy`, `chill`, `heavy`, or `mysterious`.
2. Infer one `MusicIntent` for the video mood, energy, cognitive load, and
   narration synopsis.
3. Remove tracks that fail vocal, distraction, voiceover-readiness, file, or
   licence gates.
4. Score the safe library for semantic fit, style, energy, speech clarity,
   cognitive fit, loopability, and recent-use penalty.
5. If TypeSafe is configured, classify an automatic mood and re-rank the top
   five safe candidates for that mood. If it is unavailable, use deterministic
   mood inference and track scores.
6. Select the best safe track for the video's single mood.
7. Persist the backward-compatible `music/music_plan.json`, with extra intent,
   score, confidence, and selection-mode fields.
8. Persist `music/music_plan_qa.json`. The renderer validates an existing plan
   again and regenerates invalid plans before mixing.
9. If no licensed, voiceover-safe track exists, render narration without music.

## Settings

The behavior is automatic with existing projects. Optional music settings are:

```json
{
  "music": {
    "enabled": true,
    "autonomous_matching": true,
    "category": "auto",
    "typesafe_rerank": true,
    "typesafe_timeout": 8,
    "style": "ambient",
    "volume_db": -24,
    "ducking": true
  }
}
```

`category` accepts `auto`, `happy`, `chill`, `heavy`, or `mysterious`. Existing
catalog labels are mapped into these four moods during selection for
backward compatibility.

`typesafe_rerank` is opportunistic: it is used when a key is configured and is
never required to finish a video. An explicit track choice still takes priority.

## Preparing the library

Run the catalog grader after importing tracks:

```powershell
.\.venv\Scripts\python.exe scripts\grade_music_catalog.py --force
```

The grader extracts duration, loudness, dynamic range, one-second energy curve,
energy slope, transient density, zero-crossing rate, and a conservative
speech-band-risk proxy. It uses TypeSafe when configured and otherwise applies
the deterministic offline safety grader. Add `--strict-typesafe` only when a
missing semantic service should fail the command.

The system cannot guarantee a mathematically perfect artistic match. Its
zero-touch guarantee is operational: it always produces a safe plan or an
intentional voice-only fallback, without waiting for a human choice.
