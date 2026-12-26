"""YouTube Growth & Post-Upload 48h Checklist Engine (1萬點閱 × 1萬訂閱標準作業流程).

Implements all 7 post-upload / pre-publish checks, the 3 pre-upload strategy questions,
and the 1 golden metric (30-second retention >= 70%) from Greyson Zhang's 48h framework:

  0. Pre-Creation 3-Question Growth Brief:
       - Target audience (做給誰看)
       - Click reason / curiosity gap (陌生人為什麼要點)
       - Next step after watching (看完下一步去哪裡)
  1. Check 1 — Mobile Readiness Pre-Publish Audit:
       - Default upload privacy = unlisted (check on phone before going public)
       - Mobile title truncation check (~26-28 CJK visible budget)
       - Mobile thumb-size (168x94) thumbnail readability / contrast check
       - Mobile speaker loudness check (flag mean < -20 dB)
       - Opening 1st sentence hook strength check
  2. Check 2 — Mission-Driven Pinned Comment & First-Hour Engagement:
       - Pinned comment guides viewer to the next video with a 1-sentence explicit benefit hook
       - Rejects weak copy ("記得訂閱" / bare URLs without reason)
       - Generates 3 topic-specific "Reply-With-Question" templates for the golden 1st hour
  3. Check 3 — Precision Distribution Hygiene:
       - Generates opt-in YouTube Community Post & Email Newsletter draft
       - Explicit warning against dumping links into family/friend/FB groups (pity clicks)
  4. Check 4 — 48h Title Discipline & Single-Variable Experiment Log:
       - Enforces changing only 1 variable at a time (Title / Thumbnail / Description)
       - Warns against panic-editing title within 48h or before impressions >= 2,000
         (except typo / mobile truncation fixes)
  5. Check 5 — Never Delete & Re-upload Guardrail:
       - Guides creator to check Audience Retention curve & trim via YouTube Studio Editor
  6. Check 6 — Evergreen Description, Chapters & End Screen:
       - First-person 1-paragraph description opening with exact viewer search query
       - Non-fragmented clickable chapters (min 45s for long-form)
       - Deliberate End Screen target (never blank or "Best for viewer")
  7. Check 7 — The 1 Golden Metric (30-Second Retention >= 70%):
       - Pre-flight 0-30s retention stress test before upload
       - Post-upload 48h tracker focused strictly on 0:30 retention % (>= 70% = let time work)
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.logging_setup import log
from core.taiwan_mandarin import normalize_to_taiwan_mandarin

MOBILE_TITLE_SAFE_UNITS = 28.0       # ~28 full-width CJK chars visible on mobile feed before truncation
MOBILE_TITLE_WARN_UNITS = 32.0
MOBILE_AUDIO_MIN_MEAN_DB = -20.0     # Tighter than -28 dB so mobile phone speakers stay clear
RETENTION_30S_BENCHMARK_PCT = 70.0   # Greyson's 70% benchmark at 0:30
TITLE_EDIT_MIN_IMPRESSIONS = 2000    # Wait for >= 2,000-3,000 impressions before judging CTR
INVESTIGATION_WINDOW_HOURS = 48.0

_WEAK_PINNED_PATTERNS = (
    r"^記得訂閱",
    r"^請訂閱",
    r"^喜歡的話.*訂閱",
    r"^https?://\S+$",
)

_GREETING_OPENERS = (
    r"^(大家(好|早|晚安)|各位(好|朋友)|哈囉|嗨|hello\b|hi\b|welcome\b)",
    r"^(歡迎(大家)?(來到|收看|光臨|訂閱)|歡迎回到)",
    r"^(今天(我們)?(來聊|要介紹|要講|跟大家分享)|這支影片(我們)?要(來)?介紹)",
)

_HIGH_HOOK_SIGNALS = (
    r"[？?]",
    r"\d+",
    r"[一二三四五六七八九兩幾][十百千萬億]+",
    r"[一二三四五六七八九十兩]+(?:塊|元|萬|億|倍|成|年|天|小時|分鐘|秒|個|座|台|支|顆|條|次|種|層)",
    r"(竟然|居然|照樣|瞬間|元兇|真兇|錯怪|失聯|斷線|歸零|真相|致命|代價|崩潰|崩盤|祕密|秘密|陷阱|死穴|其實|為什麼|為何|千萬別|正在毀掉|輸掉|逆轉|騙局|不敢|竟|卻)",
)

_EARLY_SPOILER_PATTERNS = (
    r"(答案|真相|結果|最大贏家|最終贏家|背後黑手|真正兇手).{0,6}(就是|其實是|竟是|竟然是|原來是)",
    r"極大機率(不是|就是|是).{0,18}(而是|就是)",
)

_TITLE_SPOILER_PATTERNS = (
    r"(最大贏家|最終贏家|真正兇手|背後黑手|秘密武器).{0,4}(竟是|竟然是|原來是)(?!(?:他|她|它|誰|這個人|沒人提))[\u4e00-\u9fff]{2,10}[？?！!]?$",
)

_PREAMBLE_SECTION_TOKENS = ("hook", "intro", "introduction", "開場", "引言", "前言", "背景", "導引")

_LOADED_PARTISAN_PATTERNS = (
    r"外部敵對勢力",
    r"向威脅低頭",
    r"賣台",
    r"舔共",
    r"投降派",
    r"叛國賊",
    r"漢奸",
    r"塔綠班",
    r"藍白拖",
    r"洗腦奴才",
    r"愚民",
)


def compute_mobile_display_units(text: str) -> float:
    """Estimate mobile visual character width (CJK/fullwidth = 1.0, ASCII = 0.55)."""
    units = 0.0
    for ch in str(text or ""):
        code = ord(ch)
        if code > 0x2E7F:
            units += 1.0
        elif ch.isspace():
            units += 0.35
        else:
            units += 0.55
    return round(units, 1)


def split_title_at_mobile_cutoff(title: str, cutoff_units: float = MOBILE_TITLE_SAFE_UNITS) -> tuple[str, str]:
    """Split a title into (visible_on_mobile, truncated_tail) at the mobile width boundary."""
    visible: list[str] = []
    tail: list[str] = []
    acc = 0.0
    cut = False
    for ch in str(title or ""):
        w = 1.0 if ord(ch) > 0x2E7F else (0.35 if ch.isspace() else 0.55)
        if not cut and acc + w <= cutoff_units:
            visible.append(ch)
            acc += w
        else:
            cut = True
            tail.append(ch)
    return "".join(visible), "".join(tail)


def audit_mobile_title(title: str, *, is_short: bool = False) -> dict[str, Any]:
    """Check whether a YouTube title fits cleanly on mobile without losing its hook."""
    clean = normalize_to_taiwan_mandarin(str(title or "").strip())
    cutoff = 24.0 if is_short else MOBILE_TITLE_SAFE_UNITS
    warn_cut = 28.0 if is_short else MOBILE_TITLE_WARN_UNITS
    units = compute_mobile_display_units(clean)
    visible, truncated = split_title_at_mobile_cutoff(clean, cutoff_units=cutoff)

    if not clean:
        status = "fail"
        message = "標題為空，請先填寫吸睛標題。"
    elif units <= cutoff:
        status = "pass"
        message = f"手機列表完整顯示（約 {units:.1f} / {cutoff:.0f} 寬度單位），核心關鍵字不會被截斷。"
    elif units <= warn_cut:
        status = "warning"
        message = f"手機列表尾端可能被截斷（約 {units:.1f} 寬度單位），請確認最吸睛的字已放在前段：「{visible}」。"
    else:
        status = "warning"
        message = f"標題偏長（約 {units:.1f} 寬度單位），手機上「{truncated}」會被截掉！建議精簡或將爆點前移。"

    return {
        "status": status,
        "title": clean,
        "display_units": units,
        "safe_limit": cutoff,
        "visible_part": visible,
        "truncated_part": truncated,
        "will_truncate": bool(truncated),
        "message": message,
    }


def audit_mobile_thumbnail_readability(
    thumbnail_path: Optional[str | Path],
    thumbnail_config: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Downscale a 1280x720 thumbnail to mobile feed size (168x94) and evaluate contrast & clarity."""
    if not thumbnail_path:
        return {
            "status": "warning",
            "score": 0.0,
            "message": "尚未產生縮圖，無法進行手機手指大小（168×94）清晰度檢查。",
        }
    p = Path(thumbnail_path)
    if not p.is_file():
        return {
            "status": "warning",
            "score": 0.0,
            "message": f"找不到縮圖檔案（{p.name}），無法進行手機清晰度檢查。",
        }
    try:
        from PIL import Image, ImageFilter, ImageStat

        with Image.open(p) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            # Downscale to mobile YouTube feed thumb size (~168x94)
            mobile = rgb.resize((168, 94), Image.Resampling.LANCZOS)
            gray = mobile.convert("L")
            stat = ImageStat.Stat(gray)
            contrast_std = float(stat.stddev[0]) if stat.stddev else 0.0

            # Edge energy at mobile size indicates crisp text/subject separation vs muddy blur
            edges = gray.filter(ImageFilter.FIND_EDGES)
            edge_stat = ImageStat.Stat(edges)
            edge_mean = float(edge_stat.mean[0]) if edge_stat.mean else 0.0

            # Score out of 10
            score = 10.0
            notes: list[str] = []
            if w < 1280 or h < 720:
                score -= 1.5
                notes.append(f"原始解析度為 {w}×{h}，低於 1280×720 標準。")
            if contrast_std < 38.0:
                score -= 2.5
                notes.append(f"手機縮放對比度偏低（std={contrast_std:.1f}），小圖可能糊成一團，建議拉高文字與背景反差。")
            elif contrast_std < 48.0:
                score -= 1.0
                notes.append(f"手機縮放對比度中等（std={contrast_std:.1f}），可考慮加大字體或加強深色底襯。")

            if edge_mean < 12.0:
                score -= 2.0
                notes.append("手機縮圖主體與文字邊緣較弱，滑動不到 1 秒內可能難以辨識。")
            elif edge_mean > 68.0:
                score -= 1.5
                notes.append("手機縮圖細節過於雜亂（高頻雜訊過高），建議減少文字數量或簡化背景。")

            text_blocks_count: Optional[int] = None
            if isinstance(thumbnail_config, dict) and not thumbnail_config.get("clear_text"):
                slot_keys = ("top_kicker", "main_title", "left_line1", "left_line2", "right_line1", "right_line2")
                filled_texts = [str(thumbnail_config.get(k) or "").strip() for k in slot_keys]
                non_empty = [t for t in filled_texts if t]
                text_blocks_count = len(non_empty)
                total_chars = sum(len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", t)) for t in non_empty)
                if text_blocks_count > 3 or total_chars > 26:
                    score -= 1.2
                    notes.append(
                        f"縮圖文字區塊過多（{text_blocks_count} 區 / {total_chars} 字），"
                        "手機 168×94 列表難以辨識，建議精簡為 1 組大主標（4–7 字）＋最多 1–2 句短副標。"
                    )

            score = round(max(0.0, min(10.0, score)), 1)
            status = "pass" if score >= 7.5 else ("warning" if score >= 5.5 else "fail")
            if not notes:
                notes.append(f"168×94 手機實寸縮放對比清晰（對比 {contrast_std:.1f} / 銳利度 {edge_mean:.1f}），滑動時一眼可讀。")

            out: dict[str, Any] = {
                "status": status,
                "score": score,
                "resolution": f"{w}x{h}",
                "mobile_contrast_std": round(contrast_std, 1),
                "mobile_edge_energy": round(edge_mean, 1),
                "message": " ".join(notes),
            }
            if text_blocks_count is not None:
                out["text_blocks_count"] = text_blocks_count
            return out
    except Exception as exc:
        log.debug("Mobile thumbnail readability audit skipped: %s", exc)
        return {
            "status": "info",
            "score": 7.0,
            "message": f"縮圖檔案存在，但自動清晰度分析略過：{exc}",
        }


def audit_mobile_frame_readability(
    video_path: Optional[str | Path],
    duration: float,
    preview_out_path: Optional[str | Path] = None,
) -> dict[str, Any]:
    """Sample 3 frames from the rendered video, downscale to portrait-phone viewport (390x220),
    and audit overall clarity + bottom subtitle-zone contrast for mobile viewers."""
    if not video_path or not Path(video_path).is_file() or duration <= 0:
        return {
            "status": "info",
            "score": 8.0,
            "message": "無有效影片可執行手機視窗（390×220）逐幀易讀性檢查。",
        }
    try:
        import subprocess
        import tempfile
        from PIL import Image, ImageFilter, ImageStat
        from core.ffmpeg import ffmpeg_bin

        ratios = (0.15, 0.50, 0.80) if duration >= 10 else (0.50,)
        timestamps = [round(max(1.0, min(duration - 0.5, duration * r)), 2) for r in ratios]

        frame_metrics: list[dict[str, float]] = []
        mobile_imgs: list[Any] = []

        with tempfile.TemporaryDirectory(prefix="mobile-frame-qa-") as tmp_dir:
            for idx, ts in enumerate(timestamps):
                out_png = Path(tmp_dir) / f"frame_{idx}.png"
                subprocess.run(
                    [
                        ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y",
                        "-ss", str(ts), "-i", str(video_path),
                        "-frames:v", "1", str(out_png),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if not out_png.is_file():
                    continue
                with Image.open(out_png) as img:
                    rgb = img.convert("RGB")
                    # Portrait phone 16:9 YouTube player viewport (~390x220 px)
                    mobile = rgb.resize((390, 220), Image.Resampling.LANCZOS)
                    mobile_imgs.append(mobile.copy())
                    gray = mobile.convert("L")
                    full_std = float(ImageStat.Stat(gray).stddev[0])
                    full_edge = float(ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).mean[0])

                    # Bottom 22% subtitle zone where captions render
                    sub_crop = gray.crop((0, int(220 * 0.78), 390, 220))
                    sub_std = float(ImageStat.Stat(sub_crop).stddev[0])
                    frame_metrics.append({
                        "ts": ts,
                        "contrast_std": full_std,
                        "edge_energy": full_edge,
                        "subtitle_zone_std": sub_std,
                    })

        if not frame_metrics:
            return {
                "status": "info",
                "score": 8.0,
                "message": "未能擷取影片抽樣影格進行手機視窗易讀性檢查。",
            }

        # Optional contact sheet showing actual 390x220 portrait-phone viewport frames
        saved_preview = ""
        if preview_out_path and mobile_imgs:
            p_out = Path(preview_out_path)
            p_out.parent.mkdir(parents=True, exist_ok=True)
            gap = 12
            sheet = Image.new("RGB", (390 * len(mobile_imgs) + gap * (len(mobile_imgs) - 1), 220), (15, 18, 26))
            for i, m_img in enumerate(mobile_imgs):
                sheet.paste(m_img, (i * (390 + gap), 0))
            sheet.save(p_out, "PNG", optimize=True)
            saved_preview = str(p_out)

        avg_std = sum(m["contrast_std"] for m in frame_metrics) / len(frame_metrics)
        avg_edge = sum(m["edge_energy"] for m in frame_metrics) / len(frame_metrics)
        max_sub_std = max(m["subtitle_zone_std"] for m in frame_metrics)

        score = 10.0
        notes: list[str] = []
        if avg_std < 35.0:
            score -= 2.0
            notes.append(f"手機視窗（390×220）整體對比偏低（std={avg_std:.1f}），建議加強背景與字卡反差。")
        if avg_edge < 8.0:
            score -= 1.5
            notes.append(f"手機縮放後畫面邊緣偏模糊（edge={avg_edge:.1f}），建議加大字級或線條粗度。")
        if max_sub_std < 28.0:
            score -= 1.5
            notes.append(f"底部字幕區對比偏弱（sub_std={max_sub_std:.1f}），建議加強字幕深色底襯或描邊。")

        score = round(max(0.0, min(10.0, score)), 1)
        status = "pass" if score >= 8.0 else ("warning" if score >= 6.0 else "fail")
        if not notes:
            notes.append(
                f"手機直握視窗（390×220）抽樣 {len(frame_metrics)} 幀通過"
                f"（整體對比 {avg_std:.1f} / 銳利度 {avg_edge:.1f} / 字幕區反差 {max_sub_std:.1f}）。"
            )

        return {
            "status": status,
            "score": score,
            "viewport": "390x220",
            "sampled_frames": len(frame_metrics),
            "avg_contrast_std": round(avg_std, 1),
            "avg_edge_energy": round(avg_edge, 1),
            "max_subtitle_zone_std": round(max_sub_std, 1),
            "preview_path": saved_preview,
            "message": " ".join(notes),
        }
    except Exception as exc:
        log.debug("Mobile frame readability audit skipped: %s", exc)
        return {
            "status": "info",
            "score": 8.0,
            "message": f"手機視窗影格檢查略過：{exc}",
        }


def audit_analytical_neutrality(
    scenes: list[Any],
    scene_starts: Optional[dict[int, float]] = None,
) -> dict[str, Any]:
    """Flag abrupt loaded partisan/moralizing phrases that cause mid-video audience drop-offs."""
    matches: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    combined_re = re.compile("|".join(f"({p})" for p in _LOADED_PARTISAN_PATTERNS))

    acc_t = 0.0
    for sc in scenes or []:
        sid = getattr(sc, "scene_id", 0)
        nar = str(getattr(sc, "narration", "") or "")
        dur = float(getattr(sc, "audio_duration", 0) or getattr(sc, "estimated_duration", 0) or getattr(sc, "duration", 0) or 0.0)
        ts = scene_starts.get(sid) if isinstance(scene_starts, dict) and sid in scene_starts else acc_t
        found_terms = list(dict.fromkeys(m.group(0) for m in combined_re.finditer(nar)))
        if found_terms:
            matches.append({
                "scene_id": sid,
                "timestamp_seconds": round(float(ts), 1),
                "terms": found_terms,
            })
        acc_t += max(0.0, dur)

    if matches:
        score = round(max(4.0, 10.0 - min(1.5, 0.5 * len(matches))), 1)
        sample_desc = "；".join(
            f"Scene #{m['scene_id']} ({', '.join(m['terms'][:3])})" for m in matches[:4]
        )
        checks.append({
            "title": "分析客觀性（避免政黨情緒字眼造成跳出）",
            "status": "warning",
            "detail": f"偵測到 {len(matches)} 處強烈情緒／立場標籤（{sample_desc}），可能引發部分觀眾中途棄看。",
        })
        for m in matches[:3]:
            findings.append({
                "title": f"Scene #{m['scene_id']} 出現情緒化／立場標籤字眼（可能引發低點跳出）",
                "severity": "warning",
                "detail": (
                    f"偵測到用語：{', '.join(m['terms'][:4])}。"
                    "建議改用民調、數據或各方立場等中性分析框架，避免情緒標籤導致中途棄看。"
                ),
                "timestamp_seconds": m["timestamp_seconds"],
                "category": "script_quality",
            })
        return {
            "status": "warning",
            "score": score,
            "matches": matches,
            "checks": checks,
            "findings": findings,
        }

    checks.append({
        "title": "分析客觀性（避免政黨情緒字眼造成跳出）",
        "status": "pass",
        "detail": "未偵測到易引發中途跳出的強烈情緒／立場標籤字眼。",
    })
    return {
        "status": "pass",
        "score": 10.0,
        "matches": [],
        "checks": checks,
        "findings": findings,
    }


def audit_first_30s_retention(
    project: Any,
    scenes: Optional[list[Any]] = None,
) -> dict[str, Any]:
    """Pre-flight audit of the critical 0-30s retention window (targeting >= 70% at 0:30).

    Checks:
      1. Opening 1st sentence hook strength (no greeting/filler, immediate tension/question/number).
      2. Visual pacing inside 0-30s (at least 4 scene cuts / visual changes so viewers don't bounce).
      3. Title-to-opening alignment (viewer immediately feels they clicked the right video).
      4. No silent dead air or overly long single static shot (> 8s) in the first 30s.
    """
    if scenes is None:
        try:
            scenes = list(project.active_scenes())
        except Exception:
            scenes = []

    title = str(getattr(project.data, "title", "") or getattr(project.data, "topic", "") or "").strip()
    checks: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    score = 10.0

    # Collect scenes covering 0..30s
    first_30_scenes: list[tuple[Any, float, float]] = []
    t = 0.0
    for sc in scenes:
        dur = float(getattr(sc, "audio_duration", 0) or getattr(sc, "estimated_duration", 0) or getattr(sc, "duration", 0) or 4.0)
        dur = max(0.5, dur)
        if t < 30.0:
            first_30_scenes.append((sc, t, dur))
        t += dur
        if t >= 32.0:
            break

    if not first_30_scenes:
        return {
            "score": 5.0,
            "status": "warning",
            "first_sentence": "",
            "scenes_in_30s": 0,
            "checks": [{"title": "前 30 秒留存結構", "status": "warning", "detail": "尚未偵測到前 30 秒場景資料。"}],
            "findings": [],
        }

    first_nar = str(getattr(first_30_scenes[0][0], "narration", "") or "").strip()
    first_sentence = re.split(r"[。！？!?.\n]", first_nar)[0].strip() if first_nar else ""

    # 1. Ban greetings / filler openers
    has_greeting = any(re.search(pat, first_sentence, re.IGNORECASE) for pat in _GREETING_OPENERS)
    if has_greeting:
        score -= 2.5
        checks.append({
            "title": "開頭第一句抓力（零寒暄）",
            "status": "fail",
            "detail": f"開頭第一句出現寒暄或平淡開場：「{first_sentence[:40]}」，極易在前 5 秒流失觀眾。",
        })
        findings.append({
            "title": "開頭第一句包含寒暄或平淡介紹（影響前 30 秒 70% 續看率）",
            "severity": "warning",
            "detail": f"偵測到開場句：「{first_sentence[:50]}」。建議直接丟出核心衝突、反差數字或未解懸念。",
            "timestamp_seconds": 0.0,
            "category": "script_quality",
        })
    else:
        has_strong_hook = any(re.search(pat, first_sentence) for pat in _HIGH_HOOK_SIGNALS)
        if has_strong_hook:
            checks.append({
                "title": "開頭第一句抓力（零寒暄）",
                "status": "pass",
                "detail": f"開頭第一句直接切入衝突／數字／提問：「{first_sentence[:45]}」。",
            })
        else:
            score -= 0.8
            checks.append({
                "title": "開頭第一句抓力（零寒暄）",
                "status": "warning",
                "detail": f"開頭句「{first_sentence[:40]}」無寒暄，但缺少強烈疑問、數字反差或衝突鉤子，建議強化。",
            })

    # 2. Pacing / visual cut frequency in first 30s
    num_cuts = len(first_30_scenes)
    longest_shot = max(d for _, _, d in first_30_scenes)
    if num_cuts < 4 and t >= 20.0:
        score -= 1.8
        checks.append({
            "title": "前 30 秒畫面節奏（切鏡頻率）",
            "status": "warning",
            "detail": f"前 30 秒僅有 {num_cuts} 個場景（單鏡最長 {longest_shot:.1f} 秒），建議至少 4–6 次畫面切換以守住 70% 續看率。",
        })
        findings.append({
            "title": "前 30 秒切鏡偏慢，可能拉低 30 秒續看率",
            "severity": "warning",
            "detail": f"前 30 秒僅 {num_cuts} 個鏡頭（最長單鏡 {longest_shot:.1f} 秒）。建議切分畫面或加入視覺重點字卡。",
            "timestamp_seconds": 5.0,
            "category": "visual_quality",
        })
    elif longest_shot > 9.0:
        score -= 1.0
        checks.append({
            "title": "前 30 秒畫面節奏（切鏡頻率）",
            "status": "warning",
            "detail": f"前 30 秒內有長達 {longest_shot:.1f} 秒的單一畫面，建議控制在 3–7 秒內保持視覺新鮮感。",
        })
    else:
        checks.append({
            "title": "前 30 秒畫面節奏（切鏡頻率）",
            "status": "pass",
            "detail": f"前 30 秒包含 {num_cuts} 個場景切換（最長單鏡 {longest_shot:.1f} 秒），節奏緊湊利於守住 70% 留存線。",
        })

    # 3. Title-to-first-15s expectation match
    first_15_text = " ".join(
        str(getattr(sc, "narration", "") or "")
        for sc, st, _ in first_30_scenes
        if st < 15.0
    )
    clean_title = re.sub(r"^(?:\d+\s*分鐘瞭解\s*[:：]\s*)+", "", title, flags=re.IGNORECASE)
    title_terms = set(re.findall(r"[\u4e00-\u9fff]{2,3}|[A-Za-z0-9]{3,}", clean_title))
    matched_terms = [tok for tok in title_terms if tok and tok in first_15_text]
    if title_terms and not matched_terms:
        score -= 1.2
        checks.append({
            "title": "標題與前 15 秒期望兌現",
            "status": "warning",
            "detail": "前 15 秒旁白未直接呼應標題核心詞，觀眾可能以為點錯影片而秒退。",
        })
    else:
        checks.append({
            "title": "標題與前 15 秒期望兌現",
            "status": "pass",
            "detail": f"前 15 秒直接呼應標題承諾（吻合詞：{', '.join(matched_terms[:4]) or '主題一致'}）。",
        })

    # 4. Open Loop / Anti-Early-Spoiler Guard (do not spoil final answer in title or 0-25s)
    first_25_text = " ".join(
        str(getattr(sc, "narration", "") or "")
        for sc, st, _ in first_30_scenes
        if st < 25.0
    )
    spoiler_hit = ""
    spoiler_source = ""
    for pat in _EARLY_SPOILER_PATTERNS:
        m = re.search(pat, first_25_text)
        if m:
            spoiler_hit = m.group(0)
            spoiler_source = "前 25 秒旁白"
            break
    if not spoiler_hit:
        for pat in _TITLE_SPOILER_PATTERNS:
            m = re.search(pat, clean_title)
            if m:
                spoiler_hit = m.group(0)
                spoiler_source = "影片標題"
                break
    if spoiler_hit:
        score -= 1.2
        detail_msg = (
            f"{spoiler_source}疑似過早揭露最終答案／贏家（「{spoiler_hit[:30]}」），"
            "容易造成 0:10–0:25 留存率斷崖式下跌；建議改採 Open Loop → Delayed Payoff，將答案留待中後段揭曉。"
        )
        checks.append({
            "title": "開頭防爆雷與懸念保留",
            "status": "warning",
            "detail": detail_msg,
        })
        findings.append({
            "title": f"{spoiler_source}過早爆雷（易導致 0:10–0:25 跳出）",
            "severity": "warning",
            "detail": detail_msg,
            "timestamp_seconds": 12.0 if spoiler_source == "前 25 秒旁白" else 0.0,
            "category": "script_quality",
        })
    else:
        checks.append({
            "title": "開頭防爆雷與懸念保留",
            "status": "pass",
            "detail": "標題與前 25 秒皆保留核心懸念，符合 Open Loop → Delayed Payoff 原則。",
        })

    # 5. Act 1 Entry Speed Guard (preamble Hook + Intro should finish by ~25-30s)
    act1_start_sec: Optional[float] = None
    saw_preamble = False
    elapsed_all = 0.0
    for sc in scenes:
        sec_label = str(getattr(sc, "section", "") or "").strip().lower()
        dur = max(0.5, float(getattr(sc, "audio_duration", 0) or getattr(sc, "estimated_duration", 0) or getattr(sc, "duration", 0) or 4.0))
        if sec_label:
            is_preamble = any(tok in sec_label for tok in _PREAMBLE_SECTION_TOKENS)
            if is_preamble:
                saw_preamble = True
            elif saw_preamble and act1_start_sec is None:
                act1_start_sec = elapsed_all
                break
        elapsed_all += dur

    if act1_start_sec is not None:
        if act1_start_sec > 30.0:
            score -= 1.5
            act_msg = (
                f"前導過長：直到第 {act1_start_sec:.0f} 秒才進入主論點，"
                "建議將開場與背景壓縮至 20–25 秒內，避免觀眾在前 30 秒前流失。"
            )
            checks.append({
                "title": "主論點進入速度（Act 1 ≤ 25 秒）",
                "status": "warning",
                "detail": act_msg,
            })
            findings.append({
                "title": f"前導過長（第 {act1_start_sec:.0f} 秒才進入主論點）",
                "severity": "warning",
                "detail": act_msg,
                "timestamp_seconds": round(act1_start_sec, 1),
                "category": "script_quality",
            })
        else:
            checks.append({
                "title": "主論點進入速度（Act 1 ≤ 25 秒）",
                "status": "pass",
                "detail": f"於第 {act1_start_sec:.0f} 秒快速切入主論點（≤ 30 秒門檻）。",
            })

    score = round(max(0.0, min(10.0, score)), 1)
    status = "pass" if score >= 8.0 else ("warning" if score >= 6.0 else "fail")
    return {
        "score": score,
        "status": status,
        "benchmark_pct": RETENTION_30S_BENCHMARK_PCT,
        "first_sentence": first_sentence,
        "scenes_in_30s": num_cuts,
        "longest_shot_in_30s": round(longest_shot, 1),
        "act1_start_seconds": round(act1_start_sec, 1) if act1_start_sec is not None else None,
        "checks": checks,
        "findings": findings,
    }


def validate_pinned_comment(text: str) -> dict[str, Any]:
    """Validate that a pinned comment has a real next-step mission + explicit benefit reason."""
    clean = normalize_to_taiwan_mandarin(str(text or "").strip())
    issues: list[str] = []
    if not clean:
        issues.append("置頂留言不可空白。")
    for pat in _WEAK_PINNED_PATTERNS:
        if re.search(pat, clean, re.IGNORECASE):
            issues.append("請勿只寫「記得訂閱」或只貼裸連結，觀眾不知道為什麼要點會直接滑過。")
            break
    if len(clean) < 18:
        issues.append("置頂留言過短，請至少用一句話明確說明「點下去能得到什麼」。")
    has_url_or_placeholder = bool(re.search(r"https?://|【填入.*連結】|👉", clean))
    if not has_url_or_placeholder:
        issues.append("建議在置頂留言附上「下一支延伸影片連結」作為觀眾看完後的明確下一步。")
    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "text": clean,
    }


def get_growth_brief(project: Any) -> dict[str, str]:
    """Return the stored 3-question pre-upload strategy brief for a project."""
    raw = (getattr(project.data, "settings", None) or {}).get("growth_brief") or {}
    return {
        "target_audience": str(raw.get("target_audience") or "").strip(),
        "click_reason": str(raw.get("click_reason") or "").strip(),
        "next_step_video_title": str(raw.get("next_step_video_title") or "").strip(),
        "next_step_video_url": str(raw.get("next_step_video_url") or "").strip(),
        "next_step_benefit": str(raw.get("next_step_benefit") or "").strip(),
    }


def save_growth_brief(project: Any, brief: dict[str, Any]) -> dict[str, str]:
    """Persist the 3-question pre-upload strategy brief into project settings."""
    cleaned = {
        "target_audience": normalize_to_taiwan_mandarin(str(brief.get("target_audience") or "").strip()),
        "click_reason": normalize_to_taiwan_mandarin(str(brief.get("click_reason") or "").strip()),
        "next_step_video_title": normalize_to_taiwan_mandarin(str(brief.get("next_step_video_title") or "").strip()),
        "next_step_video_url": str(brief.get("next_step_video_url") or "").strip(),
        "next_step_benefit": normalize_to_taiwan_mandarin(str(brief.get("next_step_benefit") or "").strip()),
    }
    with project.lock:
        project.data.settings["growth_brief"] = cleaned
        project.save()
    return cleaned


def generate_growth_brief_ai(project: Any, *, force_refresh: bool = False) -> dict[str, str]:
    """Auto-draft the 3 pre-upload strategy questions using Gemini, falling back deterministically."""
    existing = get_growth_brief(project)
    if not force_refresh and existing["target_audience"] and existing["click_reason"]:
        return existing

    topic = normalize_to_taiwan_mandarin(str(getattr(project.data, "topic", "") or "").strip())
    title = normalize_to_taiwan_mandarin(str(getattr(project.data, "title", "") or topic).strip())
    next_title = existing["next_step_video_title"]
    next_url = existing["next_step_video_url"]

    # Try to reuse end_message recommended video if no next_step_video set yet
    if not next_title or not next_url:
        try:
            from core.end_message import get_end_message_config, resolve_end_message_assets
            em_assets = resolve_end_message_assets(project, get_end_message_config(project))
            rec = em_assets.get("recommended_video") or {}
            if not next_title and rec.get("title"):
                next_title = str(rec["title"]).strip()
            if not next_url and rec.get("youtube_url"):
                next_url = str(rec["youtube_url"]).strip()
        except Exception:
            pass

    try:
        from providers.llm import LLMClient
        llm = LLMClient("script", provider_override="gemini-4-neon")
        prompt = f"""你是台灣 YouTube 頻道成長顧問。請針對以下影片，幫創作者在上片前想清楚最關鍵的三件事：
【影片主題】{topic}
【影片標題】{title}
【預計延伸觀看影片】{next_title or '頻道相關深度解析影片'}

請只回傳嚴格 JSON（全台灣繁體中文，精準具體，各 1 句話）：
{{
  "target_audience": "這支影片精準做給誰看（具體族群與他們關心的痛點）",
  "click_reason": "陌生人在首頁滑不到 1 秒時，為什麼非點不可的核心懸念或利益",
  "next_step_benefit": "用一句話告訴看完本片的觀眾：點下去看下一支影片能額外得到什麼收穫"
}}"""
        data = llm.json(prompt, system="Output strict JSON in Taiwan Traditional Chinese.", temperature=0.5, max_tokens=512)
        if isinstance(data, dict) and data.get("target_audience"):
            return save_growth_brief(project, {
                "target_audience": data.get("target_audience", ""),
                "click_reason": data.get("click_reason", ""),
                "next_step_video_title": next_title,
                "next_step_video_url": next_url,
                "next_step_benefit": data.get("next_step_benefit", ""),
            })
    except Exception as exc:
        log.debug("AI growth brief generation skipped for %s: %s", getattr(project, "id", "?"), exc)

    return save_growth_brief(project, {
        "target_audience": existing["target_audience"] or f"想在 5 分鐘內搞懂「{topic}」背後真相與關鍵脈絡的台灣知識型觀眾",
        "click_reason": existing["click_reason"] or f"揭開「{title}」多數人忽略的關鍵反差與真實代價",
        "next_step_video_title": next_title,
        "next_step_video_url": next_url,
        "next_step_benefit": existing["next_step_benefit"] or "看完這支再接著看下一支，幫你把整個事件的前因後果一次串起來。",
    })


def generate_launch_kit(
    project: Any,
    *,
    title: str = "",
    video_url: str = "",
    next_video_title: str = "",
    next_video_url: str = "",
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Generate the post-upload 1st-hour & precision-distribution Launch Kit:

      1. pinned_comment: Guides viewers to the next video with an explicit 1-sentence benefit hook
         (never "記得訂閱" or a bare URL).
      2. reply_question_templates: 3 topic-specific follow-up questions to turn 1 comment into a thread.
      3. community_post: Ready-to-post YouTube Community Tab promo for opt-in subscribers.
      4. email_newsletter: Ready-to-send newsletter blurb for opt-in email subscribers.
      5. distribution_warning: Explicit reminder NOT to dump into family/friend/FB groups.
    """
    clean_title = normalize_to_taiwan_mandarin(str(title or getattr(project.data, "title", "") or getattr(project.data, "topic", "")).strip())
    clean_topic = normalize_to_taiwan_mandarin(str(getattr(project.data, "topic", "") or clean_title).strip())
    vid_url = str(video_url or (project.data.outputs or {}).get("youtube_url") or "").strip()

    brief = get_growth_brief(project)
    rec_title = normalize_to_taiwan_mandarin(str(next_video_title or brief.get("next_step_video_title") or "").strip())
    rec_url = str(next_video_url or brief.get("next_step_video_url") or "").strip()

    if not rec_title or not rec_url:
        try:
            from core.end_message import get_end_message_config, resolve_end_message_assets
            em_assets = resolve_end_message_assets(project, get_end_message_config(project))
            rec = em_assets.get("recommended_video") or {}
            if not rec_title and rec.get("title"):
                rec_title = normalize_to_taiwan_mandarin(str(rec["title"]).strip())
            if not rec_url and rec.get("youtube_url"):
                rec_url = str(rec["youtube_url"]).strip()
        except Exception:
            pass

    cache_key = f"{clean_title}||{rec_title}||{rec_url}||{vid_url}"
    cached = (project.data.settings or {}).get("youtube_launch_kit_cache") or {}
    if not force_refresh and isinstance(cached, dict) and cached.get("cache_key") == cache_key and cached.get("pinned_comment"):
        return dict(cached)

    next_link_display = rec_url or "【請貼上指定下一支高留存影片連結】"
    next_title_display = rec_title or "下一支深度解析影片"
    watch_link_display = vid_url or "【影片公開連結】"

    pinned_comment = ""
    reply_questions: list[str] = []
    community_post = ""
    email_subject = ""
    email_body = ""

    try:
        from providers.llm import LLMClient
        llm = LLMClient("script", provider_override="gemini-4-neon")
        prompt = f"""你是台灣百萬訂閱知識型 YouTube 頻道的上片後 48 小時營運專家。
請針對這支影片產出「上片後黃金 1 小時啟動包（Launch Kit）」，嚴格遵守以下鐵則：

【本片主題】{clean_topic}
【本片標題】{clean_title}
【本片連結】{watch_link_display}
【置頂留言引導的下一支影片】{next_title_display}
【下一支影片連結】{next_link_display}

【嚴格規則】
1. pinned_comment（置頂留言，限「引導觀看下一支影片」任務）：
   - 絕對禁止只寫「記得訂閱」或只貼連結。
   - 必須先用 1 句具體的話告訴看完本片的觀眾「點下去看下一支影片能額外得到什麼收穫／解開哪個更深的疑惑」，接著放上箭頭 👉 與下一支影片標題和連結。
   - 最後可附 1 句簡短提問引導觀眾在下方留言互動。
2. reply_question_templates（3 句「反問式」回覆留言範本）：
   - 黃金第一小時回覆觀眾時，絕不只回「謝謝」，而是自然反問一句跟本片主題相關的問題，讓一則留言變成來回多則對話。
3. community_post（YouTube 社群貼文）：
   - 寫給「本來就訂閱頻道、想看這主題」的精準觀眾，用好奇心提問或反差觀點開場，附上本片連結，語氣自然不硬銷。
4. email_subject 與 email_body（精準受眾推薦短文）：
   - 給主動追蹤這主題的讀者，3–4 句精簡推薦，點出最大看點並附上本片連結。

請只回傳嚴格 JSON（全台灣繁體中文）：
{{
  "pinned_comment": "完整置頂留言文案",
  "reply_question_templates": ["反問句1", "反問句2", "反問句3"],
  "community_post": "YouTube 社群貼文文案",
  "email_subject": "Email 主旨",
  "email_body": "Email 精簡內文"
}}"""
        data = llm.json(prompt, system="Output strict JSON in Taiwan Traditional Chinese.", temperature=0.65, max_tokens=1536)
        if isinstance(data, dict):
            pinned_comment = normalize_to_taiwan_mandarin(str(data.get("pinned_comment") or "").strip())
            reply_questions = [
                normalize_to_taiwan_mandarin(str(q).strip())
                for q in (data.get("reply_question_templates") or [])
                if str(q).strip()
            ][:3]
            community_post = normalize_to_taiwan_mandarin(str(data.get("community_post") or "").strip())
            email_subject = normalize_to_taiwan_mandarin(str(data.get("email_subject") or "").strip())
            email_body = normalize_to_taiwan_mandarin(str(data.get("email_body") or "").strip())
    except Exception as exc:
        log.debug("AI Launch Kit generation failed for %s (%s); using deterministic template", getattr(project, "id", "?"), exc)

    if not pinned_comment:
        benefit = brief.get("next_step_benefit") or f"如果你也想知道「{clean_topic}」背後的完整脈絡與後續影響，這支延伸解析直接幫你把關鍵拼圖補齊"
        pinned_comment = (
            f"看完這支還想往下挖？{benefit}👇\n"
            f"👉 {next_title_display}：{next_link_display}\n\n"
            f"也好奇問一下，你看完「{clean_topic}」最意外的是哪一個細節？在下方跟我聊聊！"
        )

    if len(reply_questions) < 3:
        reply_questions = [
            f"感謝你看到這邊！你平常也有在關注「{clean_topic}」相關的議題嗎？最讓你意外的是哪一段？",
            f"你這個觀點超有意思！如果換作是你面對這個局勢，你會怎麼選？",
            f"謝謝留言！下一支我們正在規劃延伸主題，針對「{clean_topic}」你最想看我們拆解哪一塊？",
        ]

    if not community_post:
        community_post = (
            f"剛上了一支新片聊聊「{clean_title}」🔥\n\n"
            f"做這支查資料時，最讓我震撼的其實不是表面數字，而是背後沒人講的代價。\n"
            f"花 5 分鐘一次看懂 👉 {watch_link_display}\n\n"
            f"看完記得在留言區告訴我你的看法，上片第一小時我都會在下面回大家！"
        )

    if not email_subject:
        email_subject = f"新片上線｜{clean_title}"
    if not email_body:
        email_body = (
            f"嗨，新片剛上線了：{clean_title}\n\n"
            f"這支影片我用 5 分鐘拆解「{clean_topic}」最容易被忽略的關鍵真相。\n"
            f"點這裡直接看：{watch_link_display}\n\n"
            f"看完歡迎在影片底下留言告訴我你的想法！"
        )

    validation = validate_pinned_comment(pinned_comment)
    result = {
        "cache_key": cache_key,
        "pinned_comment": pinned_comment,
        "pinned_comment_validation": validation,
        "next_video_title": next_title_display,
        "next_video_url": rec_url,
        "reply_question_templates": reply_questions,
        "community_post": community_post,
        "email_subject": email_subject,
        "email_body": email_body,
        "distribution_warning": "⚠️ 嚴禁把新片連結丟到家族群組、朋友群組或個人臉書！親朋好友給面子點進來 10 秒就關掉，會直接毒害 YouTube 的續看率調查訊號。請只分享給「本來就會看這主題」的 YouTube 社群與訂閱受眾。",
    }
    try:
        with project.lock:
            project.data.settings["youtube_launch_kit_cache"] = result
            project.save()
    except Exception:
        pass
    return result


def get_post_upload_tracker(project: Any) -> dict[str, Any]:
    """Compute live 48h discipline state, 30s retention verdict, and single-variable experiment log."""
    outputs = getattr(project.data, "outputs", None) or {}
    settings = getattr(project.data, "settings", None) or {}
    stored = dict(settings.get("post_upload_tracker") or {})

    video_id = str(outputs.get("youtube_video_id") or "").strip()
    video_url = str(outputs.get("youtube_url") or "").strip()
    uploaded_at_str = str(outputs.get("youtube_uploaded_at") or stored.get("uploaded_at") or "").strip()

    hours_since_upload: Optional[float] = None
    in_48h_window = False
    remaining_48h_hours = 0.0
    if uploaded_at_str:
        try:
            dt = datetime.fromisoformat(uploaded_at_str.replace("Z", "+00:00"))
            now_dt = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
            hours_since_upload = max(0.0, (now_dt - dt).total_seconds() / 3600.0)
            in_48h_window = hours_since_upload < INVESTIGATION_WINDOW_HOURS
            remaining_48h_hours = max(0.0, INVESTIGATION_WINDOW_HOURS - hours_since_upload)
        except Exception:
            pass

    retention_30s = stored.get("retention_30s_pct")
    if retention_30s is not None:
        try:
            retention_30s = round(float(retention_30s), 1)
        except (TypeError, ValueError):
            retention_30s = None

    impressions = stored.get("impressions")
    if impressions is not None:
        try:
            impressions = int(impressions)
        except (TypeError, ValueError):
            impressions = None

    ctr_pct = stored.get("ctr_pct")
    channel_avg_ctr_pct = stored.get("channel_avg_ctr_pct")

    # Golden Metric Verdict (30-second retention >= 70%)
    if retention_30s is None:
        retention_status = "pending"
        retention_verdict = "上片後 48 小時內別盯觀看數！請到 YouTube Studio → 數據分析 → 參與度，填寫「前 30 秒續看率」。"
    elif retention_30s >= RETENTION_30S_BENCHMARK_PCT:
        retention_status = "healthy"
        retention_verdict = f"🟢 前 30 秒續看率 {retention_30s}%（已達 ≥70% 黃金標準）！內容沒問題，千萬別慌張亂改，剩下的交給時間。"
    elif retention_30s >= 55.0:
        retention_status = "watch"
        retention_verdict = f"🟡 前 30 秒續看率 {retention_30s}%（略低於 70% 基準）。請檢查留存曲線前 30 秒掉粉點，必要時用 Studio 內建編輯器微調，絕對不要刪片重傳。"
    else:
        retention_status = "needs_rescue"
        retention_verdict = f"🔴 前 30 秒續看率 {retention_30s}%（明顯偏低）。請立即查看留存曲線找大幅流失段落，使用 YouTube Studio 內建編輯器剪掉拖沓段，切勿刪片重傳！"

    # Title edit discipline guard
    can_edit_title = bool(impressions is not None and impressions >= TITLE_EDIT_MIN_IMPRESSIONS)
    if in_48h_window and not can_edit_title:
        title_guard_msg = (
            f"🔒 目前仍在 48 小時調查期（剩餘 {remaining_48h_hours:.1f} 小時）且曝光尚未累積至 {TITLE_EDIT_MIN_IMPRESSIONS:,} 次。"
            "除了「打錯字」或「手機標題被截斷」外，請先忍住不要改標題（可先用 Studio「測試與比較」測 3 張縮圖）。"
        )
    elif not can_edit_title:
        title_guard_msg = (
            f"⏳ 曝光尚未累積滿 {TITLE_EDIT_MIN_IMPRESSIONS:,} 次，數據樣本仍不足，建議再等等再比對頻道平均 CTR 決定是否換標題。"
        )
    else:
        title_guard_msg = (
            f"✅ 曝光已達 {impressions:,} 次。若曝光點閱率低於你自己的頻道平均值，可進行「單一變因」標題優化（改標題時請勿同時換縮圖或描述欄）。"
        )

    experiments = list(stored.get("experiments") or [])
    studio_base = f"https://studio.youtube.com/video/{video_id}" if video_id else "https://studio.youtube.com/"

    return {
        "video_id": video_id,
        "video_url": video_url,
        "uploaded_at": uploaded_at_str,
        "hours_since_upload": round(hours_since_upload, 1) if hours_since_upload is not None else None,
        "in_48h_window": in_48h_window,
        "remaining_48h_hours": round(remaining_48h_hours, 1),
        "retention_30s_pct": retention_30s,
        "retention_benchmark_pct": RETENTION_30S_BENCHMARK_PCT,
        "retention_status": retention_status,
        "retention_verdict": retention_verdict,
        "impressions": impressions,
        "ctr_pct": ctr_pct,
        "channel_avg_ctr_pct": channel_avg_ctr_pct,
        "can_edit_title": can_edit_title,
        "title_guard_message": title_guard_msg,
        "checklist_done": dict(stored.get("checklist_done") or {
            "mobile_checked": False,
            "pinned_comment_posted": False,
            "first_hour_replied": False,
            "end_screen_set": False,
            "ab_thumbnails_uploaded": False,
            "community_post_shared": False,
        }),
        "experiments": experiments[-20:],
        "never_delete_warning": "🚫 絕對不要刪片重傳！刪片會讓累積曝光、觀看時間與演算法調查資料全部歸零，且重傳幾乎相同影片易被判重複內容拖累後續影片。救片請使用 YouTube Studio 內建編輯器（唯一例外：法律或隱私外洩）。",
        "studio_links": {
            "edit": f"{studio_base}/edit" if video_id else studio_base,
            "editor": f"{studio_base}/editor" if video_id else studio_base,
            "engagement": f"{studio_base}/analytics/tab-engagement/period-default" if video_id else studio_base,
            "comments": f"{studio_base}/comments" if video_id else studio_base,
        },
    }


def update_post_upload_tracker(project: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """Update 48h tracker metrics, checklist items, or append a single-variable experiment entry."""
    with project.lock:
        stored = dict(project.data.settings.get("post_upload_tracker") or {})
        for num_field in ("retention_30s_pct", "ctr_pct", "channel_avg_ctr_pct"):
            if num_field in payload and payload[num_field] not in (None, ""):
                stored[num_field] = round(float(payload[num_field]), 2)
        if "impressions" in payload and payload["impressions"] not in (None, ""):
            stored["impressions"] = max(0, int(payload["impressions"]))
        if isinstance(payload.get("checklist_done"), dict):
            cur_chk = dict(stored.get("checklist_done") or {})
            for k, v in payload["checklist_done"].items():
                cur_chk[str(k)] = bool(v)
            stored["checklist_done"] = cur_chk

        # Single-variable experiment log entry
        new_exp = payload.get("add_experiment")
        if isinstance(new_exp, dict):
            var_type = str(new_exp.get("variable") or "").strip().lower()
            if var_type not in ("title", "thumbnail", "description", "studio_trim"):
                raise ValueError("每次實驗只能選擇單一變因：title / thumbnail / description / studio_trim")
            note = normalize_to_taiwan_mandarin(str(new_exp.get("note") or "").strip())
            reason = normalize_to_taiwan_mandarin(str(new_exp.get("reason") or "").strip())
            exps = list(stored.get("experiments") or [])
            # Warn if another different variable was edited within the last 24h
            now_iso = datetime.now(timezone.utc).isoformat()
            warning = ""
            if exps:
                last = exps[-1]
                if last.get("variable") != var_type:
                    try:
                        last_dt = datetime.fromisoformat(str(last.get("created_at") or "").replace("Z", "+00:00"))
                        delta_h = (datetime.now(timezone.utc) - last_dt).total_seconds() / 3600.0
                        if delta_h < 24.0:
                            warning = f"提醒：你在 {delta_h:.1f} 小時前剛改過「{last.get('variable')}」，建議一次只改一個變因並等待觀察結果。"
                    except Exception:
                        pass
            exps.append({
                "created_at": now_iso,
                "variable": var_type,
                "reason": reason,
                "note": note,
                "impressions_at_change": stored.get("impressions"),
                "ctr_at_change": stored.get("ctr_pct"),
                "warning": warning,
            })
            stored["experiments"] = exps[-30:]

        project.data.settings["post_upload_tracker"] = stored
        project.save()

    return get_post_upload_tracker(project)
