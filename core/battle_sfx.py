"""Permanent Historical Battle Combat Foley SFX Engine & Cached Library.

Generates (via ElevenLabs Sound Effects API, with rich multi-layered NumPy
acoustic fallback if offline/unavailable) and caches 6 reusable 48 kHz stereo
battlefield Foley WAVs in ``data/sfx/battle/`` so every future historical
battle video automatically includes realistic army combat sound design at $0
extra cost once cached.

CLI usage::

    .venv/Scripts/python.exe -m core.battle_sfx --ensure
    .venv/Scripts/python.exe -m core.battle_sfx --ensure --preview-dir projects/<id>/audio/sfx_preview
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import requests

from core.config import ROOT, get_secret
from core.ffmpeg import ffmpeg_bin, ffprobe_bin

SR = 48000
BATTLE_SFX_DIR = ROOT / "data" / "sfx" / "battle"
VSQ_SENGOKU_DIR = BATTLE_SFX_DIR / "vsq_sengoku"
USER_SENGOKU_DIR = BATTLE_SFX_DIR / "user_sengoku"

# 6 permanent studio-grade historical battle combat Foley cues
BATTLE_SFX_CATALOG: dict[str, dict[str, Any]] = {
    "war_drum_horn": {
        "duration": 4.0,
        "default_gain": 0.36,
        "label": "戰鼓與法螺貝（進軍號令）",
        "prompt": (
            "Deep resonant Japanese taiko war drums beating steadily with an authentic "
            "Sengoku conch shell horagai war horn blast signaling an army advance, "
            "outdoor mountain valley acoustics, crisp documentary foley, no music"
        ),
        "keywords": ("佈陣", "鶴翼", "舉兵", "進軍", "集結", "號令", "爆發", "正午前後", "決定日本未來"),
    },
    "cavalry_charge": {
        "duration": 4.0,
        "default_gain": 0.42,
        "label": "騎兵衝鋒（馬蹄雷動＋鎧甲震響）",
        "prompt": (
            "Herd of thirty horses galloping fast across dirt ground, loud clear rhythmic "
            "thundering horse hooves pounding hard earth, horse snorting and whinnying, "
            "heavy cavalry stampede charging past outdoors, realistic field recording, no music"
        ),
        "keywords": ("赤備", "騎兵", "衝鋒", "俯衝", "突圍", "鋒矢陣", "殺出一條血路", "島津退口", "搶先越過"),
    },
    "musket_volley": {
        "duration": 3.8,
        "default_gain": 0.44,
        "label": "火繩槍齊射（鐵砲轟鳴）",
        "prompt": (
            "16th century antique smoothbore black powder muzzle-loading musket volley outdoors, "
            "three slow heavy deep cannon-like black powder blasts spaced deliberately apart "
            "with booming low-end thump and rolling mountain valley echo, antique flintlock "
            "musket shots only, zero automatic gunfire, no machine gun, no rapid bursts, no music"
        ),
        "keywords": ("開火", "第一槍", "鐵砲", "火繩槍", "問鐵砲", "齊射", "彈藥", "中彈"),
    },
    "melee_clash": {
        "duration": 4.5,
        "default_gain": 0.38,
        "label": "刀槍肉搏（鋼刃交鳴＋吶喊）",
        "prompt": (
            "Fierce feudal Japanese samurai battlefield melee clash, sharp steel katana and "
            "spear blades clashing rapidly, heavy armor impacts, intense distant warrior shouts, "
            "cinematic documentary foley, no music"
        ),
        "keywords": ("死戰", "肉搏", "激戰", "混戰", "圍攻", "夾擊", "兵敗自刃", "交戰", "硬頂", "勢如破竹", "攻下"),
    },
    "army_march_rout": {
        "duration": 3.8,
        "default_gain": 0.36,
        "label": "大軍日式鬨之聲（エイ！エイ！オオー！齊聲）",
        "prompt": (
            "Synchronized Japanese samurai army chanting 'EI! EI! OOOOOH!' together in tight "
            "powerful unison, traditional Sengoku toki no koe war cry, hundreds of deep "
            "passionate masculine Japanese voices shouting in exact rhythm as one, crisp clear "
            "unified chant, strong heroic energy, outdoor mountain valley echo, zero chaotic "
            "screaming, no overlapping voices, no Western voices, no music"
        ),
        "keywords": ("潰敗", "崩潰", "潰逃", "倉皇逃", "大勢已去", "全線崩潰", "崩盤", "慘敗"),
    },
    "arrow_barrage": {
        "duration": 3.0,
        "default_gain": 0.38,
        "label": "箭雨齊發（破空聲＋著盾悶響）",
        "prompt": (
            "Dense volley of wooden war arrows whooshing and whistling through the air in rapid "
            "waves then thudding into wooden shields and earth, historical battle sound effect, "
            "no music"
        ),
        "keywords": ("箭雨", "伏兵", "弓箭", "放箭", "偷襲", "伏擊"),
    },
    "army_war_roar_unison": {
        "duration": 3.3,
        "default_gain": 0.36,
        "source": "user_uploaded",
        "label": "齊聲低沉戰吼（オオー！）",
        "prompt": "",
        "keywords": ("士氣大振", "大勝", "勢如破竹", "喊殺", "全軍"),
    },
    "samurai_kiai_torya": {
        "duration": 1.78,
        "default_gain": 0.36,
        "source": "user_uploaded",
        "label": "武士突擊氣合（とりゃあ！）",
        "prompt": "",
        "keywords": ("搶先", "斬殺", "突襲", "單騎", "一舉"),
    },
    "army_crowd_roar_swell": {
        "duration": 9.8,
        "default_gain": 0.28,
        "source": "user_uploaded",
        "label": "萬軍沸騰咆哮（大軍氣勢）",
        "prompt": "",
        "keywords": ("十八萬", "十幾萬", "十萬大軍", "八萬", "對峙"),
    },
    "army_charge_roar_fierce": {
        "duration": 5.76,
        "default_gain": 0.36,
        "source": "user_uploaded",
        "label": "大軍猛衝戰吼（うおおお！）",
        "prompt": "",
        "keywords": ("俯衝而下", "直撲", "衝下山", "反叛", "反戈", "背叛", "殺出一條血路"),
    },
    "toki_no_koe_eieio": {
        "duration": 6.35,
        "default_gain": 0.34,
        "source": "user_uploaded",
        "label": "純齊聲鬨之聲（エイ！エイ！オオー！）",
        "prompt": "",
        "keywords": ("出陣", "開戰", "誓師", "決戰", "吹響號角"),
    },
}

BATTLE_SFX_NAMES: tuple[str, ...] = tuple(BATTLE_SFX_CATALOG.keys())


def _normalize_to_wav(src_path: Path, dst_wav: Path, target_lufs: float = -16.0) -> None:
    """Convert audio clip to 48 kHz stereo PCM WAV with gentle fades and loudness norm."""
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    dur_s = _probe_duration(src_path)
    fade_out_st = max(0.05, dur_s - 0.18)
    af = (
        f"afade=t=in:st=0:d=0.03,"
        f"afade=t=out:st={fade_out_st:.3f}:d=0.18,"
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11"
    )
    subprocess.run(
        [
            ffmpeg_bin(),
            "-y",
            "-i",
            str(src_path),
            "-af",
            af,
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            ffprobe_bin(),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def generate_elevenlabs_sfx(prompt: str, duration_seconds: float, out_wav: Path) -> tuple[bool, str]:
    """Generate a high-realism sound effect via ElevenLabs /v1/sound-generation."""
    api_key = get_secret("ELEVENLABS_API_KEY")
    if not api_key:
        return False, "ELEVENLABS_API_KEY missing"

    url = "https://api.elevenlabs.io/v1/sound-generation"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json"}
    payload = {
        "text": prompt,
        "duration_seconds": round(float(duration_seconds), 2),
        "prompt_influence": 0.65,
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=90)
        if r.status_code != 200:
            return False, f"ElevenLabs HTTP {r.status_code}: {r.text[:240]}"
        if len(r.content) < 2000:
            return False, f"ElevenLabs returned tiny payload ({len(r.content)} bytes)"
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            tmp_mp3 = Path(tf.name)
        try:
            tmp_mp3.write_bytes(r.content)
            _normalize_to_wav(tmp_mp3, out_wav, target_lufs=-16.0)
        finally:
            tmp_mp3.unlink(missing_ok=True)
        return True, "elevenlabs"
    except Exception as exc:
        return False, f"ElevenLabs error: {exc}"


def _synth_procedural_fallback(cue: str, duration: float, seed: int = 42):
    """Rich multi-layered pure-NumPy acoustic fallback (zero SciPy required)."""
    import numpy as np

    rng = np.random.default_rng(seed)
    n = max(1, int(round(duration * SR)))
    t = np.arange(n) / SR
    mono = np.zeros(n, dtype=np.float64)

    def bp_noise(sig, lo_hz: float, hi_hz: float):
        freqs = np.fft.rfftfreq(len(sig), d=1.0 / SR)
        spec = np.fft.rfft(sig)
        mask = ((freqs >= lo_hz) & (freqs <= hi_hz)).astype(np.float64)
        return np.fft.irfft(spec * mask, n=len(sig))

    if cue == "musket_volley":
        for off in (0.05, 0.14, 0.22, 0.31, 0.55, 0.68, 0.79, 1.05, 1.18, 1.35, 1.85, 2.02, 2.25, 2.60):
            s = int(off * SR)
            if s >= n:
                continue
            ln = min(int(0.55 * SR), n - s)
            lt = np.arange(ln) / SR
            crack = bp_noise(rng.standard_normal(ln), 700, 5200) * np.exp(-lt * 28.0) * 0.65
            boom = bp_noise(rng.standard_normal(ln), 55, 420) * np.exp(-lt * 7.5) * 0.85
            mono[s : s + ln] += (crack + boom) * (0.6 + 0.4 * rng.random())
    elif cue == "cavalry_charge":
        for step in np.arange(0.0, duration - 0.15, 0.115):
            for jitter in (0.0, 0.025, 0.055):
                s = int((step + jitter + rng.random() * 0.015) * SR)
                if s >= n:
                    continue
                ln = min(int(0.09 * SR), n - s)
                lt = np.arange(ln) / SR
                thud = np.sin(2 * math.pi * (85 + 65 * np.exp(-lt * 45)) * lt) * np.exp(-lt * 42)
                grit = bp_noise(rng.standard_normal(ln), 400, 2200) * np.exp(-lt * 60) * 0.35
                mono[s : s + ln] += (thud * 0.55 + grit) * (0.45 + 0.55 * math.sin(math.pi * step / duration))
    elif cue == "melee_clash":
        for _ in range(26):
            s = int(rng.uniform(0.0, max(0.1, duration - 0.45)) * SR)
            ln = min(int(0.42 * SR), n - s)
            lt = np.arange(ln) / SR
            f0 = rng.uniform(1450, 3800)
            ring = (
                np.sin(2 * math.pi * f0 * lt) * 0.5
                + np.sin(2 * math.pi * (f0 * 1.47) * lt) * 0.35
                + np.sin(2 * math.pi * (f0 * 2.13) * lt) * 0.25
            ) * np.exp(-lt * rng.uniform(9, 20))
            scrape = bp_noise(rng.standard_normal(ln), 1800, 6800) * np.exp(-lt * 25) * 0.45
            mono[s : s + ln] += (ring + scrape) * rng.uniform(0.28, 0.65)
        mono += bp_noise(rng.standard_normal(n), 220, 880) * 0.16 * np.sin(math.pi * np.linspace(0, 1, n))
    elif cue == "war_drum_horn":
        for hit in (0.08, 0.92, 1.78, 2.55, 3.15):
            s = int(hit * SR)
            if s >= n:
                continue
            ln = min(int(0.75 * SR), n - s)
            lt = np.arange(ln) / SR
            taiko = np.sin(2 * math.pi * (58 + 52 * np.exp(-lt * 18)) * lt) * np.exp(-lt * 4.8)
            skin = bp_noise(rng.standard_normal(ln), 140, 600) * np.exp(-lt * 22) * 0.4
            mono[s : s + ln] += (taiko + skin) * 0.85
        horn_env = np.sin(math.pi * np.clip((t - 0.55) / 2.6, 0, 1)) ** 1.4
        horn = (np.sin(2 * math.pi * 174 * t) * 0.55 + np.sin(2 * math.pi * 348 * t) * 0.25 + np.sin(2 * math.pi * 522 * t) * 0.12) * horn_env * 0.35
        mono += horn
    elif cue == "arrow_barrage":
        for wave_t in (0.08, 0.72, 1.42, 2.05):
            for _ in range(14):
                s = int((wave_t + rng.uniform(0, 0.35)) * SR)
                if s >= n:
                    continue
                ln = min(int(0.32 * SR), n - s)
                lt = np.arange(ln) / SR
                whoosh = bp_noise(rng.standard_normal(ln), 1400, 6500) * np.sin(math.pi * lt / 0.32) ** 1.5 * 0.35
                mono[s : s + ln] += whoosh
                th = s + int(rng.uniform(0.18, 0.28) * SR)
                if th < n:
                    tln = min(int(0.06 * SR), n - th)
                    tt = np.arange(tln) / SR
                    mono[th : th + tln] += np.sin(2 * math.pi * 165 * tt) * np.exp(-tt * 55) * 0.45
    else:  # army_march_rout
        for _ in range(48):
            s = int(rng.uniform(0, max(0.1, duration - 0.15)) * SR)
            ln = min(int(0.11 * SR), n - s)
            lt = np.arange(ln) / SR
            mono[s : s + ln] += bp_noise(rng.standard_normal(ln), 180, 1200) * np.exp(-lt * 32) * 0.35
        mono += bp_noise(rng.standard_normal(n), 280, 1600) * 0.22 * np.sin(math.pi * np.linspace(0, 1, n))

    # Gentle stereo spread
    shift = int(0.011 * SR)
    right = np.roll(mono, shift)
    right[:shift] = mono[:shift] * 0.5
    out = np.stack([mono, right], axis=-1)
    peak = float(np.max(np.abs(out)))
    if peak > 1e-6:
        out = out / peak * 0.72
    return out


def ensure_battle_sfx_library(*, force: bool = False, cues: set[str] | None = None) -> dict[str, dict[str, Any]]:
    """Ensure battle combat SFX WAVs exist and are cached in data/sfx/battle/.

    When ``cues`` is supplied, only those cue keys are checked/regenerated; all
    other existing WAVs and manifest entries are left untouched.
    """
    BATTLE_SFX_DIR.mkdir(parents=True, exist_ok=True)
    meta_path = BATTLE_SFX_DIR / "manifest.json"
    manifest = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    target_cues = [c.lower().strip() for c in cues] if cues else list(BATTLE_SFX_CATALOG.keys())
    unknown = [c for c in target_cues if c not in BATTLE_SFX_CATALOG]
    if unknown:
        raise ValueError(f"Unknown battle SFX cue(s): {', '.join(unknown)}")

    for cue in target_cues:
        spec = BATTLE_SFX_CATALOG[cue]
        wav_path = BATTLE_SFX_DIR / f"{cue}.wav"
        is_user_uploaded = spec.get("source") == "user_uploaded"
        if not force and wav_path.is_file() and wav_path.stat().st_size > 10_000:
            dur = _probe_duration(wav_path)
            manifest.setdefault(cue, {"backend": "user_uploaded" if is_user_uploaded else "cached", "duration": round(dur, 3), "label": spec["label"]})
            continue

        if is_user_uploaded:
            raw_candidates = sorted((USER_SENGOKU_DIR / "raw").glob(f"{cue}.*"))
            cached_user_wav = USER_SENGOKU_DIR / f"{cue}.wav"
            if raw_candidates:
                _normalize_to_wav(raw_candidates[0], cached_user_wav, target_lufs=-16.0)
                shutil.copy2(cached_user_wav, wav_path)
                backend = "user_uploaded"
            elif cached_user_wav.is_file():
                shutil.copy2(cached_user_wav, wav_path)
                backend = "user_uploaded"
            else:
                print(f"[SKIP] {cue}: user_uploaded asset missing and no prompt defined", flush=True)
                continue
            dur = _probe_duration(wav_path)
            manifest[cue] = {
                "backend": backend,
                "source": "user_uploaded",
                "duration": round(dur, 3),
                "default_gain": spec["default_gain"],
                "label": spec["label"],
                "file": wav_path.name,
            }
            print(f"[OK] {cue}.wav ({dur:.2f}s, backend={backend})", flush=True)
            continue

        ok, backend = generate_elevenlabs_sfx(spec["prompt"], spec["duration"], wav_path)
        if not ok:
            print(f"[WARN] {cue}: {backend} — falling back to multi-layer procedural synth", flush=True)
            import numpy as np

            arr = _synth_procedural_fallback(cue, spec["duration"], seed=1600 + list(BATTLE_SFX_CATALOG).index(cue) * 19)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                tmp_wav = Path(tf.name)
            try:
                pcm = (np.clip(arr, -0.99, 0.99) * 32767.0).astype(np.int16)
                with wave.open(str(tmp_wav), "wb") as wf:
                    wf.setnchannels(2)
                    wf.setsampwidth(2)
                    wf.setframerate(SR)
                    wf.writeframes(pcm.tobytes())
                _normalize_to_wav(tmp_wav, wav_path, target_lufs=-16.0)
            finally:
                tmp_wav.unlink(missing_ok=True)
            backend = "procedural_fallback"

        dur = _probe_duration(wav_path)
        manifest[cue] = {
            "backend": backend,
            "duration": round(dur, 3),
            "default_gain": spec["default_gain"],
            "label": spec["label"],
            "file": wav_path.name,
        }
        print(f"[OK] {cue}.wav ({dur:.2f}s, backend={backend})", flush=True)

    meta_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def list_user_sengoku_sfx() -> list[dict[str, Any]]:
    """Return entries from the permanently stored user-uploaded Sengoku SFX catalog."""
    cat_path = USER_SENGOKU_DIR / "catalog.json"
    if not cat_path.is_file():
        return []
    data = json.loads(cat_path.read_text(encoding="utf-8"))
    return list(data.get("files") or [])


def list_vsq_sengoku_sfx(category: str | None = None) -> list[dict[str, Any]]:
    """Return entries from the permanently stored VSQ plus+ Sengoku SFX catalog."""
    cat_path = VSQ_SENGOKU_DIR / "catalog.json"
    if not cat_path.is_file():
        return []
    data = json.loads(cat_path.read_text(encoding="utf-8"))
    files = list(data.get("files") or [])
    if category:
        key = category.strip().lower()
        files = [f for f in files if str(f.get("category", "")).lower() == key]
    return files


def load_battle_sfx(cue: str, sr: int = SR, pan: float = 0.0, seed: int = 42):
    """Load a cached battle combat SFX WAV as float64 (N, 2) stereo with equal-power pan."""
    import numpy as np

    key = cue.lower().strip()
    if key not in BATTLE_SFX_CATALOG:
        raise KeyError(f"Unknown battle SFX cue: {cue}")
    wav_path = BATTLE_SFX_DIR / f"{key}.wav"
    if not wav_path.is_file() or wav_path.stat().st_size < 10_000:
        arr = _synth_procedural_fallback(key, BATTLE_SFX_CATALOG[key]["duration"], seed=seed)
    else:
        with wave.open(str(wav_path), "rb") as wf:
            n_ch = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
        if n_ch == 2:
            arr = data.reshape(-1, 2)
        else:
            arr = np.stack([data, data], axis=-1)

    # Apply subtle equal-power stereo balance when panned
    if abs(pan) > 0.02:
        p = float(np.clip(pan, -1.0, 1.0))
        gl = math.cos((p + 1.0) * math.pi / 4.0) * math.sqrt(2.0)
        gr = math.sin((p + 1.0) * math.pi / 4.0) * math.sqrt(2.0)
        arr = arr * np.array([gl, gr], dtype=np.float64)
    return arr


def detect_battle_sfx_events(
    beats: list[dict[str, Any]],
    *,
    min_gap_seconds: float = 3.2,
    max_per_beat: int = 2,
) -> list[dict[str, Any]]:
    """Deterministically detect combat/charge/volley/clash/rout SFX cues from battle narration beats."""
    events: list[dict[str, Any]] = []
    last_by_cue: dict[str, float] = {}
    pan_cycle = [-0.28, 0.25, -0.15, 0.30, 0.0]
    p_idx = 0

    for bm in beats or []:
        text = str(bm.get("text") or "")
        t0 = float(bm.get("start", 0.0))
        dur = max(1.0, float(bm.get("duration", 4.0)))
        hits: list[tuple[int, str]] = []
        for cue, spec in BATTLE_SFX_CATALOG.items():
            for kw in spec["keywords"]:
                pos = text.find(kw)
                if pos != -1:
                    hits.append((pos, cue))
                    break
        hits.sort(key=lambda x: x[0])
        added = 0
        for pos, cue in hits:
            if added >= max_per_beat:
                break
            frac = pos / max(1, len(text))
            t_ev = round(t0 + min(max(0.18, frac * dur * 0.85), max(0.3, dur - 0.5)), 2)
            if cue in last_by_cue and (t_ev - last_by_cue[cue]) < min_gap_seconds:
                continue
            pan = pan_cycle[p_idx % len(pan_cycle)]
            p_idx += 1
            events.append({
                "t": t_ev,
                "sfx": cue,
                "gain": BATTLE_SFX_CATALOG[cue]["default_gain"],
                "pan": pan,
            })
            last_by_cue[cue] = t_ev
            added += 1

    events.sort(key=lambda e: e["t"])
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Ensure & preview permanent historical battle combat SFX library")
    parser.add_argument("--ensure", action="store_true", help="Generate any missing SFX WAVs into data/sfx/battle/")
    parser.add_argument("--force", action="store_true", help="Regenerate target SFX WAVs (all, or those listed in --cues)")
    parser.add_argument("--cues", default=None, help="Comma-separated subset of cue names to ensure/regenerate")
    parser.add_argument("--preview-dir", default=None, help="Copy individual clips + sequential showcase WAV here")
    args = parser.parse_args()

    cue_set = {c.strip().lower() for c in args.cues.split(",") if c.strip()} if args.cues else None
    manifest = ensure_battle_sfx_library(force=args.force, cues=cue_set) if (args.ensure or args.force) else {}
    if args.preview_dir:
        pdir = Path(args.preview_dir)
        pdir.mkdir(parents=True, exist_ok=True)
        for i, cue in enumerate(BATTLE_SFX_NAMES, 1):
            src = BATTLE_SFX_DIR / f"{cue}.wav"
            if src.is_file():
                shutil.copy2(src, pdir / f"{i:02d}_{cue}.wav")
        # Build all-in-one showcase WAV (0.7s silence gap between cues, pure stdlib!)
        gap_frames = b"\x00\x00\x00\x00" * int(0.7 * SR)
        showcase = pdir / "00_all_6_battle_sfx_showcase.wav"
        with wave.open(str(showcase), "wb") as out_wf:
            out_wf.setnchannels(2)
            out_wf.setsampwidth(2)
            out_wf.setframerate(SR)
            for cue in BATTLE_SFX_NAMES:
                src = BATTLE_SFX_DIR / f"{cue}.wav"
                if src.is_file():
                    with wave.open(str(src), "rb") as in_wf:
                        out_wf.writeframes(in_wf.readframes(in_wf.getnframes()))
                    out_wf.writeframes(gap_frames)
        print(f"[PREVIEW] Wrote 6 individual clips + {showcase.name} -> {pdir}", flush=True)
    if manifest:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
