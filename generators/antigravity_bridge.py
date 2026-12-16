"""Bridge between the local webapp and Antigravity's ConversationService API.

Saves structured video creation specs to ``projects/specs/ag_*.json`` and
creates a new Antigravity conversation via ``ConversationService/CreateConversation``
using Antigravity runtime environment variables (never external LLM API tokens).
When running outside an Antigravity-managed environment, falls back gracefully
by returning the saved spec path and ready-to-paste prompt.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import ROOT, load_settings
from core.logging_setup import log

SPECS_DIR = ROOT / "projects" / "specs"
DUAL_HOST_SKILL_REL = ".agents/skills/dual-host-mv-video/SKILL.md"


def get_mobile_readability_config(spec: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve mobile-first large-font defaults from settings.yaml with optional spec overrides."""
    rem_defaults = (load_settings().get("remotion") or {}) if callable(load_settings) else {}
    spec_dict = spec if isinstance(spec, dict) else {}
    mr = spec_dict.get("mobile_readability") if isinstance(spec_dict.get("mobile_readability"), dict) else {}

    if "enabled" in mr:
        enabled = bool(mr["enabled"])
    elif "mobile_first_design" in spec_dict and spec_dict["mobile_first_design"] is not None:
        enabled = bool(spec_dict["mobile_first_design"])
    else:
        enabled = bool(rem_defaults.get("mobile_first_design", True))

    return {
        "enabled": enabled,
        "font_scale": float(mr.get("font_scale") or rem_defaults.get("mobile_font_scale", 1.25)),
        "min_headline_font_px": int(mr.get("min_headline_font_px") or rem_defaults.get("min_headline_font_px", 64)),
        "min_body_font_px": int(mr.get("min_body_font_px") or rem_defaults.get("min_body_font_px", 34)),
        "min_subtitle_font_px": int(mr.get("min_subtitle_font_px") or rem_defaults.get("min_subtitle_font_px", 58)),
    }


def _build_mobile_design_block(spec: dict[str, Any] | None = None) -> str:
    """Build mobile-first large-font Remotion & content directives when enabled."""
    cfg = get_mobile_readability_config(spec)
    if not cfg["enabled"]:
        return ""
    hl_px = cfg["min_headline_font_px"]
    body_px = cfg["min_body_font_px"]
    sub_px = cfg["min_subtitle_font_px"]
    scale = cfg["font_scale"]
    return (
        "\n\n### 📱 手機小螢幕大字體與高可讀性設計規範（Mobile-First Large-Font Design，系統預設）\n"
        f"- **全域字級放大倍率（`~{scale:.2f}x`）**：針對多數觀眾以手機小螢幕直握觀看 YouTube 的閱讀體驗設計（1920×1080 畫布基準）。\n"
        f"- **Remotion 與視覺字體最低門檻**：主標題與核心數字請使用 `>= {hl_px}px`（關鍵衝擊指標建議 `84–110px`），卡片內文、標籤與圖表座標文字請使用 `>= {body_px}px`（**嚴禁出現 `< 28px` 的密集小字或細小表格**），底部字幕請使用 `>= {sub_px}px` 粗體加高對比深色底襯並精簡斷行。\n"
        "- **版面減法與手機高對比構圖**：每個 Remotion HUD / 圖卡分鏡只聚焦 **1 個核心重點** 與 **最多 2–3 張大卡片／大色塊**；地圖標記、折線與箭頭線條加粗至 `>= 4–6px`，留足安全邊距，深底搭配高對比亮色文字，縮圖亦須確保在手機列表頁小縮圖尺吋下主標一眼可讀。"
    )


def get_antigravity_connection_info() -> dict[str, Any]:
    """Read Antigravity Language Server connection info from process environment."""
    address = (os.environ.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()
    csrf_token = (os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip()
    project_id = (os.environ.get("ANTIGRAVITY_PROJECT_ID") or "").strip()
    return {
        "connected": bool(address and csrf_token),
        "address": address,
        "csrf_token": csrf_token,
        "project_id": project_id,
    }


def save_video_spec(mode: str, title: str, spec: dict[str, Any]) -> Path:
    """Persist the complete structured video specification to projects/specs/."""
    SPECS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    short_id = uuid.uuid4().hex[:8]
    out_path = SPECS_DIR / f"ag_{ts}_{short_id}.json"
    normalized_spec = dict(spec or {})
    mobile_cfg = get_mobile_readability_config(normalized_spec)
    normalized_spec.setdefault("mobile_first_design", mobile_cfg["enabled"])
    normalized_spec.setdefault("mobile_readability", mobile_cfg)
    payload = {
        "mode": mode,
        "title": title,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "spec": normalized_spec,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def _relative_or_abs(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def build_antigravity_prompt(mode: str, title: str, spec_path: Path, spec: dict[str, Any]) -> str:
    """Build an explicit Traditional Chinese instruction referencing the spec JSON."""
    spec_ref = _relative_or_abs(spec_path)
    abs_ref = str(spec_path)
    mobile_block = _build_mobile_design_block(spec)

    if mode == "remotion_dual_host":
        source_url = (spec.get("source_url") or "").strip() or "（未指定）"
        ha = spec.get("host_a") or {}
        hb = spec.get("host_b") or {}
        soundtrack = spec.get("soundtrack") or {}
        lipsync = spec.get("lipsync") or {}
        cuts = spec.get("cuts") or {}
        sections_count = len(spec.get("sections") or [])
        return (
            f"請閱讀 Skill `{DUAL_HOST_SKILL_REL}` 以及設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），"
            f"使用 Antigravity 流程在工作區完成以下 **雙人原片導覽 Remotion 1080p 影片 + YouTube 縮圖與文案**：\n\n"
            f"- **影片標題**：{title}\n"
            f"- **原片連結**：{source_url}\n"
            f"- **主持人 A**：{ha.get('name', '嘻哈小曹')}（聲音 `{ha.get('voice_profile', '')}`、Avatar `{ha.get('avatar_name', '')}`）\n"
            f"- **主持人 B**：{hb.get('name', 'Kelly')}（聲音 `{hb.get('voice_profile', '')}`、Avatar `{hb.get('avatar_name', '')}`、靜態定格時間 `{hb.get('still_sec', '')}s`）\n"
            f"- **口型對嘴設定**：scope=`{lipsync.get('scope', 'intro_outro')}`、engine=`{lipsync.get('engine', 'kling_pro')}`、idle=`{lipsync.get('idle_mode', 'still_photo')}`\n"
            f"- **轉場與剪輯**：mode=`{cuts.get('mode', 'razor_hard')}`（零過度瞬間切換）、原片音量 `{cuts.get('mv_volume', 0.95)}`\n"
            f"- **環境配樂**：mode=`{soundtrack.get('bgm_mode', 'ambient_library')}`、track=`{soundtrack.get('bgm_track') or '系統預設'}`、volume=`{soundtrack.get('bgm_volume', 0.14)}`\n"
            f"- **分鏡段落數**：共 {sections_count} 個段落\n\n"
            f"請嚴格依照 `{DUAL_HOST_SKILL_REL}` 與 `{spec_ref}` 的完整參數執行下載/切片、TTS 配音、選擇性口型合成、單軌 `master_mix.mp3` 混音、1080p Remotion 渲染、靜態圖與轉場驗證；完成影片後必須：\n"
            f"1. **設計高點擊率（High-CTR）1280×720 YouTube 縮圖**：結合強對比大字鉤子與關鍵視覺元素，儲存於專案 `output/thumbnail.png`（且更新時間須晚於 `final/*.mp4`）並註冊 `project.json` 的 `outputs[\"thumbnail\"] = \"output/thumbnail.png\"`。\n"
            f"2. **執行影片品質評分機制**：呼叫 `core/video_quality_review.py`（或 `POST /api/projects/{{id}}/quality-review`）寫入 `final/quality_review.json` 與 `outputs[\"quality_review\"]`，確認所有品質指標通過。\n"
            f"3. **準備 YouTube 上傳**：產出 `youtube_metadata.md` 並將專案狀態設為 `completed`，使 Webapp 顯示「Video is now ready for upload to YouTube」以便一鍵上傳。"
            f"{mobile_block}"
        )

    if mode == "remotion_data_journalism":
        topic = (spec.get("topic") or title or "").strip()
        style_label = (spec.get("style") or {}).get("referenceLabel") or "Data Journalism"
        audio = spec.get("audio") or {}
        scenes_count = len(spec.get("scenes") or [])
        return (
            f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區使用 Remotion Stage Studio 的高密度數據戰情室流程製作並驗證 **1080p Remotion 數據解說影片**：\n\n"
            f"- **專題主題 / 標題**：{topic}\n"
            f"- **參考風格藍圖**：{style_label}\n"
            f"- **旁白聲音**：{spec.get('voice_profile') or '預設'}\n"
            f"- **環境配樂**：track=`{audio.get('bgmTrack') or '預設'}`、volume=`{audio.get('bgmVolume', 0.14)}`\n"
            f"- **分鏡數**：{scenes_count} 個分鏡\n\n"
            f"請依照 `{spec_ref}` 內的分鏡與配音設定，利用工作區 `generators/dual_host_remotion.py` / `api_routes/remotion_console.py` 與 `remotion-video/` 完成 TTS 合成、字幕對齊、配樂混音與 1080p 渲染驗證；完成影片後請產出高點擊率（High-CTR）`1280×720` 縮圖至 `output/thumbnail.png`（註冊 `outputs[\"thumbnail\"]`），執行品質評分 `final/quality_review.json`（`POST /api/projects/{{id}}/quality-review`），並將專案標記為 `completed`（ready for YouTube upload）。"
            f"{mobile_block}"
        )

    # documentary_creator / documentary_creator_antigravity / default
    duration_min = spec.get("duration_minutes", 10)
    language = spec.get("language", "Traditional Chinese")
    voice_profile = spec.get("voice_profile", "")
    presenter = spec.get("default_avatar") or "未指定"
    placement = spec.get("presenter_placement", "none")
    remotion_style = spec.get("remotion_style") or (spec.get("stage_models") or {}).get("animation") or "預設"
    user_research_text = str(spec.get("user_research") or "")
    verbatim_markers = ("## 逐字旁白腳本", "逐字旁白", "## Script", "### Hook", "已定稿")
    has_final_script = any(marker in user_research_text for marker in verbatim_markers)

    soundtrack = spec.get("soundtrack") or {}
    bgm_mode = (soundtrack.get("bgm_mode") or "").strip()
    bgm_track = (soundtrack.get("bgm_track") or spec.get("music_track") or "").strip()
    bgm_volume = soundtrack.get("bgm_volume")
    bgm_lowpass = soundtrack.get("bgm_lowpass_hz")
    if bgm_mode == "none" or bgm_track == "none":
        music_note = "\n- **背景環境配樂**：無背景配樂 (`none`)"
    elif bgm_mode == "auto":
        vol_pct = f"{round(float(bgm_volume) * 100)}%" if bgm_volume is not None else "14%"
        lp_txt = f"、低通濾波 `{bgm_lowpass} Hz`" if bgm_lowpass else ""
        music_note = (
            f"\n- **背景環境配樂**：由 Antigravity 從工作區環境配樂庫 (`data/music/`) 自動挑選合適曲目"
            f"（音量 `{vol_pct}`{lp_txt}，對白出現時自動閃避並預先混音為單軌 `master_mix.mp3`）。"
        )
    elif bgm_track or bgm_mode == "ambient_library":
        vol_pct = f"{round(float(bgm_volume) * 100)}%" if bgm_volume is not None else "14%"
        lp_txt = f"、低通 `{bgm_lowpass} Hz`" if bgm_lowpass else ""
        track_desc = f"`data/music/{bgm_track}`" if bgm_track else "工作區環境配樂庫預設曲目"
        music_note = (
            f"\n- **背景環境配樂**：{track_desc}（音量 `{vol_pct}`{lp_txt}；"
            "請與旁白／原片預先混音為單軌立體聲 `master_mix.mp3`，避免在 Windows Remotion 同時掛載多條 `<Audio>`）。"
        )
    else:
        music_note = ""

    visual_route = (spec.get("visual_route") or "").strip()
    visual_route_label = (spec.get("visual_route_label") or "").strip() or visual_route
    footage_url = (spec.get("footage_url") or "").strip()
    footage_range = (spec.get("footage_range") or "").strip()
    visual_directives = (spec.get("visual_directives") or "").strip()

    needs_news_footage = visual_route in ("remotion_hud_plus_news_footage", "hybrid_all")
    detected_urls = list(dict.fromkeys(re.findall(r"https?://(?:www\.)?(?:youtu\.be/[^\s\)\]]+|youtube\.com/watch\?v=[^\s&\)\]]+)", user_research_text)))

    route_notes: list[str] = []
    if visual_route and visual_route != "default":
        route_notes.append(f"- **視覺路線**：{visual_route_label} (`{visual_route}`)")
        if visual_route in ("remotion_hud_only", "remotion_hud_plus_news_footage", "remotion_hud_plus_ai_cinema", "hybrid_all"):
            route_notes.append(
                "  - 請在 Remotion 中實作高密度數據／戰情 HUD 視覺元件（動態地圖、誤差收斂／拓撲動畫、法條／數據卡），並配合環境配樂與逐字字幕。"
            )
    if footage_url:
        range_txt = f"（時間區間：`{footage_range}`）" if footage_range else "（請由 LLM 自動判斷最適合穿插的時間區間）"
        route_notes.append(
            f"- **穿插真實新聞／YouTube 原片**：`{footage_url}`{range_txt}（請用 `yt-dlp` 截取對應畫面片段穿插，並標示清楚資料來源）。"
        )
    elif needs_news_footage:
        hint_urls = f"（從腳本偵測到的候選連結：`{', '.join(detected_urls)}`）" if detected_urls else ""
        route_notes.append(
            f"- **穿插真實新聞／YouTube 原片**：留空 — 請由 LLM 自動從 `user_research` 的「資料來源／研究筆記」萃取最適合的原片連結與時間區間{hint_urls}，使用 `yt-dlp` 截取片段穿插並標示資料來源。"
        )
    if visual_directives:
        route_notes.append(f"- **關鍵視覺亮點**：{visual_directives}")
    elif visual_route and visual_route != "default":
        route_notes.append(
            "- **關鍵視覺亮點**：留空 — 請由 LLM 自動從 `user_research` 腳本、世界觀與硬事實中萃取並設計最具衝擊力的 Remotion HUD／視覺元件。"
        )
    visual_route_block = ("\n" + "\n".join(route_notes)) if route_notes else ""

    script_lock_note = (
        "\n- **逐字稿鎖定（已定稿）**：`user_research` 內已包含**完整定稿逐字旁白腳本**。"
        "嚴禁重寫、刪減或改寫任何旁白句子；請直接依逐字稿分段合成 TTS 配音，"
        "並嚴格遵守其中指定的 `世界觀與視覺設定` 與 `禁止出現的時代錯置` 規範。"
        if has_final_script
        else ""
    )
    tail_note = (
        f"請讀取 `{spec_ref}` 中的完整參數（包含 `user_research` 內之定稿逐字稿與視覺規範、`author_conclusion`、`music_track`、`stage_models` 等），"
        "跳過重新撰稿，直接按逐字稿分鏡、配音、視覺生成／Remotion 與最終 1080p 輸出驗證。"
        if has_final_script
        else f"請讀取 `{spec_ref}` 中的完整參數（包含 `author_conclusion`、`user_research`、`music_track`、`stage_models` 等），按專案結構與工作流完成研究、分鏡、配音與最終 1080p 輸出驗證。"
    )
    post_render_actions = (
        "\n\n### 完成影片後的必做收尾與發佈準備\n"
        "1. **設計並產出最吸睛、最高點擊率（High-CTR）的 1280×720 YouTube 縮圖**：結合高反差懸疑主標、關鍵數據與震撼主視覺，輸出並覆寫至專案 `output/thumbnail.png`（務必確認其修改時間 mtime 晚於 `final/<id>.mp4`，避免 Webapp 自動重繪覆蓋），並同時存為 `thumbnail.png` 與註冊 `project.json` 的 `outputs[\"thumbnail\"] = \"output/thumbnail.png\"`。\n"
        "2. **執行 Webapp 同款影片品質評分機制**：透過 `core/video_quality_review.py`（或 `POST /api/projects/<project_id>/quality-review`）寫入 `final/quality_review.json` 與 `outputs[\"quality_review\"]`。\n"
        "3. **完成 YouTube 上傳就緒註冊**：產出 `youtube_metadata.md`、確認新聞／研究來源 URL 已入庫，並將專案 `state` 設為 `completed`，使 Webapp 直接顯示「Video is now ready for upload to YouTube」並可透過現有 YouTube 上傳機制一鍵發佈。"
    )
    return (
        f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區為我製作並驗證以下影片專案（請優先利用 Antigravity 工作流程與本機現有工具）：\n\n"
        f"- **影片主題**：{title}\n"
        f"- **預估片長 / 語言**：{duration_min} 分鐘 / {language}\n"
        f"- **旁白聲音**：{voice_profile}\n"
        f"- **虛擬講者 / 位置**：{presenter} / {placement}\n"
        f"- **視覺 / 動畫風格**：{remotion_style}"
        f"{music_note}"
        f"{visual_route_block}"
        f"{script_lock_note}\n\n"
        f"{tail_note}"
        f"{mobile_block}"
        f"{post_render_actions}"
    )


def _extract_conversation_id(resp_json: dict[str, Any]) -> str | None:
    if not isinstance(resp_json, dict):
        return None
    for key in ("conversationId", "conversation_id", "id"):
        val = resp_json.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    conv = resp_json.get("conversation")
    if isinstance(conv, dict):
        for key in ("conversationId", "conversation_id", "id"):
            val = conv.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return None


def create_antigravity_conversation(
    title: str,
    prompt: str,
    tags: list[str] | None = None,
    model: str = "pro",
) -> dict[str, Any]:
    """Call Antigravity ConversationService/CreateConversation, or return fallback_prompt."""
    info = get_antigravity_connection_info()
    if not info["connected"]:
        return {
            "status": "fallback_prompt",
            "connected": False,
            "conversation_id": None,
            "title": title,
            "prompt": prompt,
            "reason": (
                "Webapp 並非在 Antigravity 內建環境啟動（未偵測到 ANTIGRAVITY_LS_ADDRESS / ANTIGRAVITY_CSRF_TOKEN），"
                "已儲存設定檔並產生 Prompt 供直接貼入 Antigravity。"
            ),
        }

    address = info["address"]
    if address.startswith("http://") or address.startswith("https://"):
        base_url = address.rstrip("/")
    else:
        base_url = f"http://{address}"
    endpoint = f"{base_url}/product.v1.ConversationService/CreateConversation"

    body_dict: dict[str, Any] = {
        "title": title,
        "model": model or "pro",
        "tags": tags or ["remotion-studio"],
        "prompt": [{"text": prompt}],
    }
    if info["project_id"]:
        body_dict["projectId"] = info["project_id"]

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body_dict, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": info["csrf_token"],
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else {}
            conv_id = _extract_conversation_id(parsed)
            log.info(f"[antigravity_bridge] Created Antigravity conversation: {conv_id or '(ok)'}")
            return {
                "status": "created",
                "connected": True,
                "conversation_id": conv_id,
                "title": title,
                "prompt": prompt,
                "reason": "",
            }
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        reason = f"呼叫 Antigravity ConversationService 失敗 (HTTP {exc.code}): {err_body or exc.reason}"
        log.warning(f"[antigravity_bridge] {reason}")
        return {
            "status": "fallback_prompt",
            "connected": True,
            "conversation_id": None,
            "title": title,
            "prompt": prompt,
            "reason": reason,
        }
    except Exception as exc:
        reason = f"無法連線至 Antigravity ConversationService ({exc})"
        log.warning(f"[antigravity_bridge] {reason}")
        return {
            "status": "fallback_prompt",
            "connected": True,
            "conversation_id": None,
            "title": title,
            "prompt": prompt,
            "reason": reason,
        }
