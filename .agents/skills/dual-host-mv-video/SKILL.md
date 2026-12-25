---
name: dual-host-mv-video
description: Produce a 1080p Dual-Host YouTube Footage Commentary Remotion video with Kling AI lip-sync, ambient music, razor-hard MV cuts, and a 1280x720 YouTube thumbnail + metadata from a saved webapp JSON spec.
---

# Dual-Host YouTube Footage Commentary Remotion Pipeline (`dual-host-mv-video`)

Use this skill whenever the user (or the Remotion Stage Studio webapp via Antigravity Conversations API) asks you to produce a Dual-Host YouTube Footage Commentary video from a saved JSON spec (`projects/specs/ag_*.json`).

## Inputs
1. Read the JSON spec file path given in the prompt (under `projects/specs/ag_*.json`).
2. Extract key parameters from `spec`:
   - `source_url`: Target YouTube video URL to introduce/comment on.
   - `title`, `subtitle`, `cta_headline`, `cta_subline`.
   - `host_a` & `host_b`: `{ name, subtitle, accent, avatar_name, still_sec, voice_profile, speech_rate }`.
   - `lipsync`: `{ scope ("intro_outro" | "all" | "none"), engine ("kling_pro" | ...), idle_mode ("still_photo") }`.
   - `cuts`: `{ mode ("razor_hard"), mv_head_trim_frames, mv_tail_trim_frames, commentary_lead_frames, inter_turn_gap_frames, mv_volume, include_whoosh }`.
   - `soundtrack`: `{ bgm_mode ("ambient_library" | "mv_instrumental" | "none"), bgm_track, bgm_volume, bgm_lowpass_hz, duck_ramp_frames, mv_bgm_start_sec, mv_bgm_dur_sec }`.
   - `sections`: Ordered list of commentary sections (Intro, Artist beats with `clip_start_sec`, `clip_dur_sec`, `photo_sec`, `artist`, and `turns`, plus Outro).

## Verified Production SOP

1. **Download & Inspect Source Footage (`yt-dlp` + FFmpeg)**
   - Download the source video (`bestvideo[height<=1080]+bestaudio/best`) into the project's work directory.
   - Slice/verify clips for each `mv_and_commentary` section (`clip_start_sec`, `clip_dur_sec`). Respect `mv_head_trim_frames` and `mv_tail_trim_frames` at 30fps.

2. **Host Portraits & Eyes-Open Verification**
   - Load host avatars from `data/avatars/<avatar_name>/`.
   - If `still_sec` is specified (e.g., `3.5s` from `base_video.mp4`), extract the exact frame with `ffmpeg` as the host's still photo (`*_still.jpg`).
   - Always inspect extracted still images via a contact sheet or `read_file` to ensure the host's eyes are open and framing is clean.

3. **Per-Turn TTS Synthesis & Timing**
   - Synthesize each dialogue turn using `generators.voice_generator.synthesize` with the assigned `voice_profile` and `speech_rate` (`tsao` -> `host_a`, `girl` -> `host_b`).
   - Measure exact audio durations (`ffprobe`) and compute frame-accurate timelines at `30 fps`, applying `commentary_lead_frames` and `inter_turn_gap_frames`.

4. **Selective Lip-Sync & Still Photo Idle**
   - Generate lip-sync videos using `lipsync.engine` ONLY for turns matching `lipsync.scope` (`intro_outro` covers `intro` and `outro`; `all` covers all turns; `none` skips lip-sync).
   - For turns outside lip-sync scope — and whenever a host is idle/listening while the co-host speaks — render the host's **verified still photo** (`idle_mode: "still_photo"`). Never freeze a muted talking video while another character is speaking.

5. **Single-Track Python Audio Mastering (CRITICAL on Windows)**
   - Remotion on Windows can crash (`preprocessAudioTrackUnlimited` / `remotion-audio-mixing/*.wav`) if dozens of `<Audio>` or unmuted `<OffthreadVideo>` tracks are mounted simultaneously.
   - Pre-mix ALL audio tracks in Python using stdlib `array('f')` + `ffmpeg` (do NOT assume `numpy` is installed) into ONE stereo 48kHz `master_mix.mp3`:
     - Original MV clip audio at `cuts.mv_volume`.
     - Host TTS dialogue at full clarity (1.0x), including synced audio for lip-synced segments.
     - Soundtrack (`soundtrack.bgm_mode`):
       - `"ambient_library"`: loop selected track from `music/<bgm_track>` (or run `tools/generate_ambient_music.py` if missing), apply low-pass filter (`soundtrack.bgm_lowpass_hz`) and gain (`soundtrack.bgm_volume`), and duck cleanly during dialogue/MV playback (`duck_ramp_frames`).
       - `"mv_instrumental"`: loop instrumental bed from `source_url` (`mv_bgm_start_sec` .. `+mv_bgm_dur_sec`), low-passed and ducked under dialogue.
   - Pass only the single pre-mixed `master_mix.mp3` to Remotion (`<Audio src={...} />`) and keep **all `<OffthreadVideo>` elements `muted`**.

6. **Razor-Hard MV Cuts & Remotion Render (`1920x1080`, `30 fps`)**
   - When `cuts.mode === "razor_hard"`, keep `transition_frames = 0` so the footage switches instantaneously between the MV and the talking hosts the exact frame the music segment ends.
   - Reuse `generators/dual_host_remotion.py` (`render_dual_host_project`) or the `K21CypherVideo` Remotion composition in `remotion-video/` to build and render the final 1080p `.mp4`.

7. **Verification & YouTube Packaging**
   - Verify final `.mp4` with `ffprobe` (video stream `1920x1080` `30fps`, stereo `48kHz` audio stream) and inspect key frames + transition boundaries via contact sheets.
   - Render a `1280x720` hip-hop YouTube thumbnail (`K21CypherThumbnail`) and generate `youtube_metadata.md` with a **Max Bait & Retention Focus** YouTube title (front-loaded curiosity gap in the first 10–14 chars, zero spoilers, aligned with the opening hook and climax payoff), chapter timestamps, and full attribution linking the original `source_url`.
