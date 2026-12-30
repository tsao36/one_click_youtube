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

from core.config import PROJECTS_DIR, ROOT, load_settings
from core.logging_setup import log

SPECS_DIR = ROOT / "projects" / "specs"
DUAL_HOST_SKILL_REL = ".agents/skills/dual-host-mv-video/SKILL.md"
EXPLAINER_VIDEO_SKILL_REL = ".agents/skills/explainer-video/SKILL.md"
LONG_THUMBNAIL_STYLE_REF = "data/thumbnails/long_video_reference_style.jpg"
LONG_THUMBNAIL_ALT_STYLE_REF = "data/thumbnails/long_video_reference_style_cream_emerald.jpg"
BATTLE_TERRAIN_STYLE_REF = "data/terrain/battle_terrain_reference_google_satellite.jpg"
EXPLAINER_VISUAL_QA = (
    "在 index.html 旁建立或保留 visual-checks.json，依 explainer-video/core/render/visual-checks.md "
    "逐項驗證數值變化、切換及操作步驟。用字幕時間驅動一次性變化並保持結果，禁止用循環代替。"
    "以 window.readVisualState() 讀取實際圖形，設定示範須畫出控制項與選取前後狀態（control、selected）。"
    "確認雙比例 readcheck 的 visualSamples 涵蓋以上動作且全數通過，再渲染。\n"
)

_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{1,63}$")
_MODE_ID_PREFIX: dict[str, str] = {
    "explainer_video": "explainer",
    "explainer_video_restyle": "explainer",
    "video_summary_studio": "summary",
    "shorts_studio_antigravity": "shorts",
    "short_from_project_antigravity": "short",
    "remotion_dual_host": "dualhost",
    "remotion_data_journalism": "data",
    "documentary_creator": "doc",
    "documentary_creator_antigravity": "doc",
}


def _is_valid_player_project_id(candidate: str) -> bool:
    c = (candidate or "").strip()
    if not _PROJECT_ID_RE.fullmatch(c):
        return False
    low = c.lower()
    return not low.startswith("test_") and "cleanup" not in low


def _extract_spec_stamp(spec_path: Path | None) -> tuple[str, str]:
    if spec_path is not None:
        m = re.match(r"^ag_(\d{8})_\d{6}_([0-9a-fA-F]{8})$", spec_path.stem)
        if m:
            return m.group(1), m.group(2).lower()
    return datetime.now(timezone.utc).strftime("%Y%m%d"), uuid.uuid4().hex[:8]


def _resolve_project_mode_for_json(mode: str, spec: dict[str, Any] | None = None) -> str:
    s = spec if isinstance(spec, dict) else {}
    explicit = str(s.get("project_mode") or "").strip()
    if explicit:
        return explicit
    mapping = {
        "explainer_video": "explainer_video",
        "explainer_video_restyle": "explainer_video",
        "video_summary_studio": "video_summary_studio",
        "shorts_studio_antigravity": "shorts_via_antigravity",
        "short_from_project_antigravity": "shorts_via_antigravity",
        "remotion_dual_host": "remotion_dual_host",
        "remotion_data_journalism": "remotion_data_journalism",
        "documentary_creator_antigravity": "documentary_creator_antigravity",
        "documentary_creator": "documentary_creator",
    }
    return mapping.get(mode, mode or "documentary")


def resolve_project_id(
    mode: str,
    title: str,
    spec: dict[str, Any] | None = None,
    spec_path: Path | None = None,
) -> str:
    """Resolve a deterministic, Player-tab-compatible ASCII project_id."""
    s = spec if isinstance(spec, dict) else {}
    source_pid = str(s.get("source_project_id") or "").strip()
    existing = str(s.get("project_id") or "").strip()
    if _is_valid_player_project_id(existing):
        if mode != "short_from_project_antigravity" or existing != source_pid:
            return existing

    date_str, suffix = _extract_spec_stamp(spec_path)
    if mode == "short_from_project_antigravity" and source_pid:
        safe_src = re.sub(r"[^A-Za-z0-9_\-]+", "_", source_pid).strip("_")[:36] or "proj"
        if safe_src.lower().startswith("test_"):
            safe_src = "src_" + safe_src[5:]
        safe_src = re.sub(r"cleanup", "clean", safe_src, flags=re.IGNORECASE)
        candidate = f"{safe_src}_short_{suffix}"
    else:
        tokens = [
            tok.lower()
            for tok in re.findall(r"[A-Za-z0-9]+", title or "")
            if len(tok) >= 2 and "cleanup" not in tok.lower()
        ]
        if tokens and tokens[0] == "test":
            tokens = tokens[1:]
        prefix = _MODE_ID_PREFIX.get(mode, "video")
        base = "_".join(tokens[:4])[:32].strip("_") if tokens else prefix
        if not base or base.lower().startswith("test_") or "cleanup" in base.lower():
            base = prefix
        candidate = f"{base}_{date_str}_{suffix}"

    candidate = candidate[:64].strip("_-")
    if not _is_valid_player_project_id(candidate):
        candidate = f"{_MODE_ID_PREFIX.get(mode, 'video')}_{date_str}_{suffix}"

    if mode != "explainer_video_restyle":
        root_dir = PROJECTS_DIR
        final_pid = candidate
        n = 2
        while (root_dir / final_pid).exists():
            trim = max(1, 64 - len(f"_{n}"))
            final_pid = f"{candidate[:trim]}_{n}"
            n += 1
        return final_pid
    return candidate


def _build_webapp_player_registration_block(
    project_id: str,
    mode: str,
    spec: dict[str, Any] | None = None,
) -> str:
    """Explicit checklist ensuring the finished video appears and plays in the Webapp Player & YouTube tab."""
    s = spec if isinstance(spec, dict) else {}
    resolved_mode = _resolve_project_mode_for_json(mode, s)
    aspect = str(s.get("aspect_ratio") or ("9:16" if mode in ("shorts_studio_antigravity", "short_from_project_antigravity") else "16:9")).strip()
    return (
        "\n\n### 📺 Webapp Player & YouTube 分頁強制註冊與播放驗證（必填專案 ID）\n"
        f"- **鎖定專案 ID（Project ID）**：`{project_id}`（資料夾名稱、`project.json` 的 `\"id\"` 與 MP4 檔名必須完全一致；**嚴禁使用中文、空白、`test_` 開頭或含 `cleanup` 字樣**，否則 Webapp 清單會自動過濾隱藏）。\n"
        f"- **標準輸出路徑**：\n"
        f"  - 成片影片：`projects/{project_id}/final/{project_id}.mp4`\n"
        f"  - 高點擊縮圖：`projects/{project_id}/output/thumbnail.png`（`mtime` 晚於 `final/{project_id}.mp4`）\n"
        f"  - 字幕檔（若有）：`projects/{project_id}/subtitles/subtitles.srt`\n"
        f"- **必寫 `projects/{project_id}/project.json` 關鍵欄位**（符合 `core/models.py` `ProjectData`）：\n"
        f"  - `\"id\": \"{project_id}\"`\n"
        f"  - `\"title\"` 與 `\"topic\"`（非空字串）\n"
        f"  - `\"state\": \"completed\"`\n"
        f"  - `\"total_duration_seconds\"`（以 `ffprobe` 取得實際秒數）\n"
        f"  - `\"settings\": {{ \"project_mode\": \"{resolved_mode}\", \"aspect_ratio\": \"{aspect}\", ... }}`\n"
        f"  - `\"outputs\": {{ \"final\": \"final/{project_id}.mp4\", \"thumbnail\": \"output/thumbnail.png\", ... }}`\n"
        f"- **純英文 `scenes.json` 畫面提示詞（零 CJK）**：寫入 `projects/{project_id}/scenes/scenes.json` 的 `prompt` 與 `visual_prompt` 欄位一律使用**純英文描述（嚴禁含任何中文字元）**，以符合 `Image prompt text hygiene` 審查零警告。\n"
        f"- **交付前播放端點自檢**：\n"
        f"  1. 確認 `Project.list_all()`（`GET /api/projects`）清單中包含 `id == \"{project_id}\"` 且 `outputs[\"final\"]` 指向存在的 MP4。\n"
        f"  2. 確認 `GET /api/projects/{project_id}` 回傳 `final_file.exists == true`，且 `GET /api/projects/{project_id}/video` 回傳 HTTP `200`（`video/mp4`）。\n"
        f"  3. 完成後請直接於 Webapp 的 **Player & YouTube** 分頁下拉選單（`▶ [1080p 可播放] [{project_id}]`）確認可正常串流播放與一鍵上傳 YouTube。"
    )


def get_mobile_readability_config(spec: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve mobile-first large-font defaults from settings.yaml with optional spec overrides."""
    rem_defaults = (load_settings().get("remotion") or {}) if callable(load_settings) else {}
    spec_dict = spec if isinstance(spec, dict) else {}
    mr = spec_dict.get("mobile_readability") if isinstance(spec_dict.get("mobile_readability"), dict) else {}
    typo = spec_dict.get("typography") if isinstance(spec_dict.get("typography"), dict) else {}

    if "enabled" in mr:
        enabled = bool(mr["enabled"])
    elif "mobile_first_design" in spec_dict and spec_dict["mobile_first_design"] is not None:
        enabled = bool(spec_dict["mobile_first_design"])
    else:
        enabled = bool(rem_defaults.get("mobile_first_design", True))

    return {
        "enabled": enabled,
        "font_scale": float(
            mr.get("font_scale")
            or typo.get("font_scale")
            or rem_defaults.get("mobile_font_scale", 1.25)
        ),
        "min_headline_font_px": int(
            mr.get("min_headline_font_px")
            or typo.get("headline_font_px")
            or rem_defaults.get("min_headline_font_px", 64)
        ),
        "min_body_font_px": int(
            mr.get("min_body_font_px")
            or typo.get("body_font_px")
            or rem_defaults.get("min_body_font_px", 34)
        ),
        "min_bullet_font_px": int(
            mr.get("min_bullet_font_px")
            or typo.get("bullet_font_px")
            or rem_defaults.get("min_bullet_font_px", 44)
        ),
        "max_bullet_chars": int(
            mr.get("max_bullet_chars")
            or rem_defaults.get("max_bullet_chars", 14)
        ),
        "min_subtitle_font_px": int(
            mr.get("min_subtitle_font_px")
            or typo.get("subtitle_font_px")
            or rem_defaults.get("min_subtitle_font_px", 58)
        ),
        "subtitle_bottom_margin_px": int(
            mr.get("subtitle_bottom_margin_px")
            or rem_defaults.get("subtitle_bottom_margin_px", 96)
        ),
        "quote_frame_width_pct": int(
            mr.get("quote_frame_width_pct")
            or rem_defaults.get("quote_frame_width_pct", 86)
        ),
    }


def _build_mobile_design_block(spec: dict[str, Any] | None = None, *, is_short: bool = False) -> str:
    """Build mobile-first large-font Remotion & content directives when enabled."""
    cfg = get_mobile_readability_config(spec)
    if not cfg["enabled"]:
        return ""
    hl_px = cfg["min_headline_font_px"]
    body_px = cfg["min_body_font_px"]
    bullet_px = cfg["min_bullet_font_px"]
    max_chars = cfg["max_bullet_chars"]
    sub_px = cfg["min_subtitle_font_px"]
    sub_bottom = cfg["subtitle_bottom_margin_px"]
    quote_pct = cfg["quote_frame_width_pct"]
    scale = cfg["font_scale"]
    if is_short:
        return (
            "\n\n### 📱 手機小螢幕大字體與高可讀性設計規範（Mobile-First Large-Font Design · 9:16 Shorts 專屬，系統預設）\n"
            f"- **全域字級放大倍率（`~{scale:.2f}x`）**：針對手機直握觀看 YouTube Shorts 的體驗設計（`1080×1920` 9:16 直式畫布基準）。\n"
            f"- **Remotion 與視覺字體最低門檻**：主標題與核心數字請使用 `>= {hl_px}px`（關鍵衝擊指標建議 `84–110px`），卡片內文、標籤與徽章文字請使用 `>= {body_px}px`（**摘要重點卡片請使用 `>= {bullet_px}px`**，嚴禁出現 `< 28px` 的密集小字或細小表格），底部字幕請使用 `>= {sub_px}px` 粗體加高對比深色底襯並精簡斷行。\n"
            f"- **重點字卡字數上限與漸進式聚焦（Progressive Highlighting）**：每張摘要重點卡片嚴格限制 **{max_chars - 4}–{max_chars} 個繁體中文字**（只留關鍵詞，禁止寫成完整長句）；同時顯示最多 3 張卡片時，**隨旁白進度高亮當前條目（100% 對比＋柔光邊框），其餘未講到或已講完的條目壓暗至 ~40% 透明度**，引導手機觀眾視線聚焦。\n"
            "- **9:16 Shorts 介面安全區（YouTube Overlay Safe Zone）**：底部字幕與動態 CTA 按鈕必須避開**底部 `420–480px`（約 22%–25%）**的 YouTube Shorts 資訊覆蓋區（頻道名稱、標題與「相關影片」按鈕），右側須預留 **`>= 140–160px`** 安全邊距避開按讚／留言／分享圖示。\n"
            "- **移除無法閱讀的微型標籤**：嚴禁在畫面放置微型時間戳或無意義小字標籤；若非必要直接移除，必須保留時字體需放大至 `>= 32px`。\n"
            "- **禁止固定寬度 SVG 文字框（Auto-Sizing HTML Pills Only）**：嚴禁將中文 `<text>` 放進固定寬度 `<svg><rect>` 內，一律改用自動撐寬的 HTML `<div>`（`display: inline-flex; width: fit-content; padding`）。算圖前 QA 必須覆蓋每個多階段分鏡的**所有子階段**，並執行 `python -m core.remotion_layout_audit <remotion_src_dir>` 確認零 `fail` 後才可算圖。\n"
        "- **版面減法與手機高對比構圖**：每個直式分鏡只聚焦 **1 個核心重點** 與 **最多 2–3 張大卡片／大色塊**；圖表折線與箭頭線條加粗至 `>= 4–6px`，深底搭配高對比亮色文字，縮圖亦須確保在手機列表頁小縮圖尺寸下主標一眼可讀。"
        )
    return (
        "\n\n### 📱 手機小螢幕大字體與高可讀性設計規範（Mobile-First Large-Font Design，系統預設）\n"
        f"- **全域字級放大倍率（`~{scale:.2f}x`）**：針對多數觀眾以手機小螢幕直握觀看 YouTube 的閱讀體驗設計（1920×1080 畫布基準）。\n"
        f"- **Remotion 與視覺字體最低門檻**：主標題與核心數字請使用 `>= {hl_px}px`（關鍵衝擊指標建議 `84–110px`），卡片內文、標籤與圖表座標文字請使用 `>= {body_px}px`（**摘要重點卡片請使用 `>= {bullet_px}px`**，嚴禁出現 `< 28px` 的密集小字或細小表格），底部字幕請使用 `>= {sub_px}px` 粗體加高對比深色底襯並精簡斷行。\n"
        f"- **重點字卡字數上限與漸進式聚焦（Progressive Highlighting）**：每張摘要重點卡片嚴格限制 **{max_chars - 4}–{max_chars} 個繁體中文字**（只留關鍵詞，禁止寫成完整長句）；同時顯示最多 3 張卡片時，**隨旁白進度高亮當前條目（100% 對比＋柔光邊框），其餘未講到或已講完的條目壓暗至 ~40% 透明度**，引導手機觀眾視線聚焦。\n"
        f"- **深色原音引用框縮減留白**：`kind=\"interview\"` 深底引用畫面將嵌入式訪談視窗寬度拉大至 **`85%–90%`（預設 `{quote_pct}%`）**，僅保留精簡頂部章節列與底部字幕安全區。\n"
        f"- **移除無法閱讀的微型標籤**：嚴禁在畫面放置「原片子母畫面播」「原片子母框續播」或細小時間戳（如 `CBS 60 Minutes · 32:04–33:05`）；若非必要直接移除，必須保留時字體需放大至 `>= 32px`。\n"
        f"- **拉高底部字幕安全距離**：橫式 1920×1080 底部字幕膠囊須距離底邊 **8%–10%（預設 `{sub_bottom}px`）**，確保完整避開手機版 YouTube 進度條與右下角全螢幕按鈕。\n"
        "- **禁止固定寬度 SVG 文字框（Auto-Sizing HTML Pills Only）**：嚴禁將中文 `<text>` 放進固定寬度 `<svg><rect>` 內，一律改用自動撐寬的 HTML `<div>`（`display: inline-flex; width: fit-content; padding`）。算圖前 QA 必須覆蓋每個多階段分鏡的**所有子階段**，並執行 `python -m core.remotion_layout_audit <remotion_src_dir>` 確認零 `fail` 後才可算圖。\n"
        "- **版面減法與手機高對比構圖**：每個 Remotion HUD / 圖卡分鏡只聚焦 **1 個核心重點** 與 **最多 2–3 張大卡片／大色塊**；地圖標記、折線與箭頭線條加粗至 `>= 4–6px`，留足安全邊距，深底搭配高對比亮色文字，縮圖亦須確保在手機列表頁小縮圖尺吋下主標一眼可讀。"
    )


def get_youtube_title_strategy_config(spec: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve YouTube max-bait & retention title defaults from settings.yaml with optional spec overrides."""
    yt_defaults = (load_settings().get("youtube") or {}) if callable(load_settings) else {}
    spec_dict = spec if isinstance(spec, dict) else {}
    ts_cfg = spec_dict.get("youtube_title_strategy") if isinstance(spec_dict.get("youtube_title_strategy"), dict) else {}

    if "enabled" in ts_cfg:
        enabled = bool(ts_cfg["enabled"])
    elif "title_max_bait_retention" in spec_dict and spec_dict["title_max_bait_retention"] is not None:
        enabled = bool(spec_dict["title_max_bait_retention"])
    else:
        enabled = bool(yt_defaults.get("title_max_bait_retention", True))

    strategy = str(
        ts_cfg.get("strategy")
        or spec_dict.get("title_strategy")
        or yt_defaults.get("title_strategy")
        or "max_bait_and_retention"
    ).strip()

    return {
        "enabled": enabled,
        "strategy": strategy,
    }


def _build_title_bait_retention_block(
    spec: dict[str, Any] | None = None,
    *,
    is_short: bool = False,
    short_purpose: str = "",
) -> str:
    """Build Max Bait & Retention Focus YouTube title directives when enabled."""
    cfg = get_youtube_title_strategy_config(spec)
    if not cfg["enabled"]:
        return ""
    length_guide = (
        "`15–20` 個中文字（加 ` #Shorts` 總寬度嚴格 `<= 25` 手機寬度單位，避免手機列表截斷），且核心鉤子詞必於前 0–5 秒旁白直接呼應"
        if is_short
        else "`20–28` 個全形中文字（核心鉤子務必放在前 26 字內，上限不超過 30 字；嚴禁加上任何 `5分鐘瞭解:` 或 `X分鐘瞭解:` 前綴，節省手機版標題字數），手機版列表頁完全不截斷"
    )
    if is_short and short_purpose == "lure_for_long":
        retention_line = (
            "- **Retention Focus（長片導流短片｜頭尾同一個懸念 Same-Question Open Loop，嚴禁自解鉤子）**：標題與開場 **0–4 秒冷開場**拋出的**核心疑問必須維持到結尾且絕對不可在短片內揭曉答案**；**嚴禁以編年教科書句式開場（如「1584年，某某帶著大軍…」）**，第一句必直接呼應標題核心關鍵字（確保通過 `標題與前 15 秒期望兌現`）；中段僅允許 1 句摘要級可信度鋪陳或 1 段原音張力，**嚴禁中段把標題鉤子講完、最後 5 秒才臨時硬塞另一組新話題當導流（Topic Pivot）**，把唯一核心揭曉留給導流長片。\n"
        )
    else:
        retention_line = (
            "- **Retention Focus（留存率與完播率綁定，拒絕空殼假標題黨）**：標題的強烈誘餌必須 100% 錨定影片內**真實存在的衝突、數據或反轉**——於**開場前 5–15 秒立刻呼應標題懸念**防止秒退，並將最終解答留待中後段高潮才揭曉（Open Loop → Delayed Payoff），最大化 30 秒留存率與平均觀看時長（AVD）。\n"
        )
    duration_sync_line = (
        ""
        if is_short
        else "\n- **標題禁用片長前綴（節省手機版字數）＋簡介片長自動同步**：上傳與撰寫標題時**嚴禁**加上 `5分鐘瞭解:` 或 `X分鐘瞭解:` 前綴，把寶貴的手機版字數留給核心鉤子；若實際渲染片長與模板預設的「5分鐘」相差 `>= 1.5` 分鐘（例如實際 9 分鐘卻標示 5 分鐘），務必自動同步更新**簡介**中的「X分鐘」文案為實際四捨五入分鐘數。"
    )
    return (
        "\n\n### 🔥 YouTube 影片標題策略：極致點擊誘餌 × 高留存率導向（Max Bait & Retention Focus，系統預設）\n"
        "- **Max Bait（前 10–14 字瞬間引爆好奇心缺口）**：開頭必須直接拋出極端反差數字、顛覆常識衝突、隱藏真相／致命漏洞或高利害疑問；**嚴禁在標題爆雷最終答案**，並全面封殺「深度解析」「全面了解」「帶你認識」「介紹」「探討」「整理」「懶人包」等平淡教科書字眼。\n"
        f"{retention_line}"
        f"- **產出與落實規範**：撰寫 `youtube_metadata.md`、更新 `project.json` 標題或呼叫 `core/youtube_uploader.py`（`generate_luring_youtube_title`）時，請產出 3 組不同高誘餌切角候選標題（數字反差／反直覺顛覆／高張力危機）並採用最強 1 組，長度控制於 {length_guide}，且與縮圖主標形成「互補不重複」的雙重點擊鉤子。"
        f"{duration_sync_line}"
    )


def _build_retention_guardrails_block(spec: dict[str, Any] | None = None) -> str:
    """Build the 4 data-backed retention & CTR guardrails derived from YouTube Studio retention audits."""
    s = spec if isinstance(spec, dict) else {}
    enabled = bool(s.get("retention_guardrails", True))
    if not enabled:
        return ""
    return (
        "\n\n### 🛡️ 留存率與點擊率四大硬性防線（Retention Guardrails，系統預設）\n"
        "1. **Open Loop → Delayed Payoff（零早期爆雷）**：嚴禁在標題或前 25 秒直接說出最終答案／最大贏家／反轉結果，也不要逐字重複標題；將核心揭曉留待影片中後段高潮。\n"
        "2. **Act 1 ≤ 20–25 秒（禁止長達 60–90 秒前導）**：`Hook + Intro` 總長必須壓縮於 `20–25 秒` 內，第 25 秒前必須拋出第一個具體證據／衝突數據。\n"
        "3. **開頭第一句強鉤子（零寒暄）**：第一句（0–5 秒）必須包含強烈疑問（`？`）、具體數字反差（建議優先搭配阿拉伯數字或明確量級）或高張力衝突詞，避免平敘開場。\n"
        "4. **前 30 秒高頻切鏡（每鏡 3–7 秒）**：凡起始時間落在前 30 秒內（`start < 30s`）的所有分鏡／beat（含 Act 1 開頭段落），單鏡長度一律控制在 **3–7 秒（嚴禁超過 8 秒）**，長句必須拆為多段分鏡。\n"
        "5. **中性數據分析語氣（避免立場標籤引發低點跳出）**：涉及政治或爭議題材時，一律改用民調、數據與各方論點框架，禁用「外部敵對勢力」「向威脅低頭」等易引發中途棄看的情緒化標籤。\n"
        "6. **手機 168×94 極簡縮圖**：每張縮圖最多 **1 組大主標（4–7 字）＋ 1 句短副標**（總文字區塊 `<= 3` 區 / `<= 26` 字），優先使用具辨識度的真實人物或衝突對比主體。"
    )


def _build_long_thumbnail_style_block() -> str:
    """Reference art-style directives for 16:9 long-form YouTube thumbnails (dual mobile-optimized styles)."""
    return (
        "\n\n### 🎨 長片縮圖雙風格統一參考畫風（Dual Long-Video Thumbnail Styles — Mobile 168×94 優化版）\n"
        f"- **預設主風格 2（亮黃黑墨網點風）參考圖**：`{LONG_THUMBNAIL_STYLE_REF}`\n"
        f"- **第二選項風格 3（奶油紙紋森林綠）參考圖**：`{LONG_THUMBNAIL_ALT_STYLE_REF}`\n"
        "- **產出雙風格檔案規定（必做）**：\n"
        "  1. 先用 `read_file` 檢視以上兩張參考圖，使用相同核心文案與 3D／主體素材，同步產出 **兩張 1280×720 縮圖**：\n"
        "     - **預設主風格 `yellow_ink_graphic`（亮黃黑墨網點風）**：輸出至 **`output/thumbnail.png`**（同時備份為 **`output/thumbnails/style_yellow_ink_graphic.png`**）。\n"
        "     - **第二選項 `cream_emerald_editorial`（奶油紙紋森林綠）**：輸出至 **`output/thumbnails/style_cream_emerald_editorial.png`**。\n"
        "  2. 兩張風格皆會自動同時顯示於 Webapp「**YouTube 縮圖設計工作坊（Thumbnail Creator）**」中，供使用者一鍵檢視與切換。\n"
        "- **預設主風格 2（亮黃黑墨網點風）視覺規範**：\n"
        "  - 飽滿亮黃底色（`#FDB800` → `#FFC61A`），四周加上 `#141210` 黑墨圓角粗框與右上白色折角。\n"
        "  - 左側放大主體置於 `#141210` 放射短線＋網點圓章內；右側保留 `<= 3` 區塊：`#141210` 對話框小標（黃字）＋ 黑墨第 1 行主標 ＋ 白字粗黑框第 2 行主標（`jf-openhuninn-2.1`）。\n"
        "- **第二選項風格 3（奶油紙紋森林綠）視覺規範**：\n"
        "  - 暖奶油紙紋底（`#FAF5E4`），搭配赭金屋頂幾何線框與頂端小旗（`#E2A829`）；右側放大主體置於赭金虛線＋森林綠圓環內。\n"
        "  - 左側保留 `<= 3` 區塊：森林綠主標（`#008B45`／`#0D3B26` + 赭金立體陰影 `#E6B63A`）＋ 折疊綠緞帶短副標（`#00994C` 白字）。\n"
        "- **手機安全區**：兩張皆須保持右下角 `>= 22%` 寬 × `>= 20%` 高無文字遮擋，避開 YouTube 手機版片長標籤，並通過 `audit_mobile_thumbnail_readability >= 9.0/10`。"
    )


def _build_growth_conversion_block(project_id: str, spec: dict[str, Any] | None = None) -> str:
    """Build subscription-conversion, final loudness, Taiwan Mandarin hygiene, and 48h Launch Kit rules."""
    s = spec if isinstance(spec, dict) else {}
    if not bool(s.get("retention_guardrails", True)):
        return ""
    return (
        "\n\n### 📈 訂閱轉換、音訊響度與 48h 成長營運包（Max Subscription & Retention Launch Kit，系統預設）\n"
        "- **最終母帶響度（`-14 LUFS`）與手機 390×220 實測**：成片最終混音母帶必須對齊 **`-14 LUFS`（`TP=-1.5 dB`、平均音量 `>= -18 dB`）**，確保手機外放清晰響亮（避免低於 `-20 dB` 被品質審查扣分）；渲染後務必檢視 `final/mobile_preview_390w.png`，確認手機直握視窗（`390×220`）整體清晰且底部字幕區反差達標（`sub_std >= 28.0`）。\n"
        "- **台灣正體中文與旁白／字幕衛生**：全文與字幕嚴格使用**台灣繁體中文與台灣慣用語**（嚴禁「視頻／軟件／芯片／特朗普」等非台灣用語，以及「其實呢／值得一提的是／也就是說」等贅詞）；旁白數字禁止加千分位逗號（寫 `1000` 非 `1,000`），嚴禁外洩 `[00:00-00:30]`／`Act 1` 等結構標記；字幕斷行**嚴禁將阿拉伯數字跨行切斷**，單行中文字幕嚴格 `<= 24–26` 字；畫面章節膠囊與標題**嚴禁出現 `HOOK`、`INTRO`、`Act 1`、`Ch1`、`冷開場：`、`講者定錨：` 等內部腳本標籤**。\n"
        "- **TTS 破音字與發音覆寫稽核（Pronunciation QA）**：專有名詞、生僻雙字詞與破音字（如 `社會性理毛`）請維護於 `config/tts_pronunciation.json` 的 `cjk_pronunciation` 區段（僅覆寫送往 TTS 的讀音，絕不改動可見字幕），並在全片算圖前以 `core.tts_pronunciation.audit_audio_pronunciation_with_gemini()` 驗證實際語音聲調正確。\n"
        "- **片尾訂閱轉換與連看動能（End Screen + 無縫口播過渡 + 導流短片切點）**：結尾**嚴禁**出現「總結來說／以上就是…」等觸發秒關的收尾訊號；須以 **1 句具體收穫口播**無縫過渡至頻道最相關的**指定下一支延伸推薦影片**（絕不留白或用「最符合觀眾需求」），並確認啟用 `end_message` 訂閱＋推薦片尾卡（含 `?sub_confirmation=1`，或由上傳管線自動附加）；於 `youtube_metadata.md` 額外標註 **1 段 35–45 秒 `lure_for_long` 導流短片候選切點**（留懸念、不爆雷最終解法）以利持續拉新訂閱。\n"
        "- **成長營運包寫入 `youtube_metadata.md` 與 `project.json`（Check 1–7 × 5 層 SEO）**：\n"
        f"  1. **3 題成長策略簡報（寫入 `projects/{project_id}/project.json` 的 `settings.growth_brief`）**：明確填入目標受眾（做給誰看）、<1 秒點擊理由，以及看完下一步推薦影片與具體收穫。\n"
        "  2. **常青搜尋簡介與章節（Check 6）**：第一段使用**第一人稱（80–150 字）**且**第一句自然包含台灣觀眾真實搜尋詞**（嚴禁第三人稱「本影片將為您介紹…」）；附 `00:00` 起跳、每章 **`>= 45 秒`** 的可點擊章節、`?sub_confirmation=1` 訂閱連結與延伸推薦影片連結。\n"
        "  3. **5 層台灣 SEO 標籤與 Hashtag**：產出 `<= 480` 字元台灣搜尋標籤（核心詞／長尾問句／中英實體／領域群組／頻道品牌，禁用 `AI影片`/`YouTube` 等泛用垃圾詞）與嚴格 **3–5 個 Hashtag**。\n"
        "  4. **黃金第一小時啟動包（Check 2–3）**：產出「引導看下一支影片」的**任務型置頂留言**（1 句具體收穫＋下一支片連結＋1 句提問，嚴禁只寫「記得訂閱」或裸連結）、**3 句「反問式」留言回覆範本**，以及 **YouTube 社群貼文草稿**（僅針對精準受眾擴散，嚴禁丟親友群組／個人臉書）。\n"
        "  5. **Check 1 & 48h 紀律（Check 4–7）**：上傳預設先設 **`unlisted`（不公開）**，用手機實測縮圖、標題、音量與前 5 秒後再公開；公開後 48 小時內（或曝光未滿 2,000 次前）不慌張改標題、絕不刪片重傳，盯緊 **0:30 續看率 ≥ 70%**。"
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


def get_cinematic_craft_config(spec: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return normalized Museum-Grade 3D & Animation Craft config (default ON)."""
    anim_defaults = (load_settings().get("animation") or {}) if callable(load_settings) else {}
    s = spec if isinstance(spec, dict) else {}
    raw_flag = s.get("cinematic_craft")
    raw_quality = str(s.get("animation_quality") or "").strip().lower()
    default_enabled = bool(anim_defaults.get("cinematic_craft", True))
    default_tier = str(anim_defaults.get("animation_quality") or "museum_grade").strip() or "museum_grade"
    if raw_flag is False or raw_quality == "standard":
        return {
            "enabled": False,
            "tier": "standard",
            "procedural_pbr_textures": False,
            "sculpted_characters": False,
            "secondary_motion": False,
            "atmospheric_fx": False,
            "multi_phase_choreography": False,
            "motion_progression_qa": False,
            "macro_context_map_intro": False,
            "figure_portrait_namecards": False,
            "travel_guide_epilogue_historical": False,
        }
    enabled = bool(raw_flag) if raw_flag is not None else default_enabled
    if not enabled:
        return {
            "enabled": False,
            "tier": "standard",
            "procedural_pbr_textures": False,
            "sculpted_characters": False,
            "secondary_motion": False,
            "atmospheric_fx": False,
            "multi_phase_choreography": False,
            "motion_progression_qa": False,
            "macro_context_map_intro": False,
            "figure_portrait_namecards": False,
            "travel_guide_epilogue_historical": False,
        }
    raw_travel = s.get("travel_guide_epilogue_historical")
    travel_default = bool(anim_defaults.get("travel_guide_epilogue_historical", True))
    travel_enabled = bool(raw_travel) if raw_travel is not None else travel_default
    raw_strong_sat = s.get("strong_historical_sat_grading")
    strong_sat_default = bool(anim_defaults.get("strong_historical_sat_grading", False))
    strong_sat_enabled = bool(raw_strong_sat) if raw_strong_sat is not None else strong_sat_default
    battle_terrain_style = str(
        s.get("battle_terrain_style")
        or anim_defaults.get("battle_terrain_style")
        or "google_satellite_clean"
    ).strip()
    battle_terrain_reference_image = str(
        s.get("battle_terrain_reference_image")
        or anim_defaults.get("battle_terrain_reference_image")
        or BATTLE_TERRAIN_STYLE_REF
    ).strip()
    return {
        "enabled": True,
        "tier": default_tier if default_tier != "standard" else "museum_grade",
        "procedural_pbr_textures": True,
        "sculpted_characters": True,
        "secondary_motion": True,
        "atmospheric_fx": True,
        "multi_phase_choreography": bool(anim_defaults.get("multi_phase_choreography", True)),
        "motion_progression_qa": bool(anim_defaults.get("require_motion_progression_qa", True)),
        "macro_context_map_intro": bool(anim_defaults.get("macro_context_map_intro", True)),
        "figure_portrait_namecards": bool(anim_defaults.get("figure_portrait_namecards", True)),
        "tier1_real_dem_terrain": bool(anim_defaults.get("tier1_real_dem_terrain", True)),
        "tray_free_instanced_armies": bool(anim_defaults.get("tray_free_instanced_armies", True)),
        "strong_historical_sat_grading": strong_sat_enabled,
        "battle_terrain_style": battle_terrain_style,
        "battle_terrain_reference_image": battle_terrain_reference_image,
        "travel_guide_epilogue_historical": travel_enabled,
        "battle_combat_sfx": bool(anim_defaults.get("battle_combat_sfx", True)),
        "strict_historical_accuracy": bool(anim_defaults.get("strict_historical_accuracy", True)),
    }


def _build_explainer_cinematic_craft_block(
    spec: dict[str, Any] | None = None,
    *,
    project_id: str = "",
) -> str:
    """Return the default-ON first-pass museum-grade 3D & animation craft directive."""
    cfg = get_cinematic_craft_config(spec)
    if not cfg["enabled"]:
        return ""
    pid = str(project_id or (spec or {}).get("project_id") or "PROJECT_ID").strip()
    travel_clause = ""
    if cfg.get("travel_guide_epilogue_historical", True):
        travel_clause = (
            " **著名歷史戰役片尾「現代古戰場巡禮與交通指南（旅遊資訊）」預設必加，不得省略**："
            "凡長片主題為著名歷史戰役／會戰／圍城／軍事行動，必須於 `end_message` 之前銜接 **35–55 秒** "
            f"1:1 比例現代 Google Maps 古戰場巡禮尾聲——建立 `projects/{pid}/travel_epilogue.json`"
            "（列出 3–6 個真實現代景點：最近車站／巴士站、步行時間、自主要都會樞紐出發車程、現場遺址／館舍看點，"
            "非 100% 漢字地名以括號 `()` 標註原名），並透過 `core/travel_epilogue.py` 執行 "
            f"`.venv/Scripts/python.exe -m core.travel_epilogue --spec projects/{pid}/travel_epilogue.json "
            f"--project-dir projects/{pid} --step all`"
            "（嚴格 1:1 圖磚比例鎖定 via `core/map_tiles.py`、沿用同聲線旁白＋`-14 LUFS` 配樂混音），"
            "同時在 `youtube_metadata.md` 加入 `MM:SS 古戰場現代巡禮與交通指南` 章節。"
        )
    return (
        "\n\n### ✨ 博物館級寫實精緻 3D 與動畫工藝標準（Museum-Grade Realistic 3D & Animation Craft — 系統預設，首輪即達標）\n"
        "1. **嚴禁粗糙幾何積木與素色球體（Zero Primitive Placeholders）**：人物／兵團／建築／載具／硬體／植栽必須以多部件雕塑幾何建構（例如人物具服飾或鎧甲層次、頭盔前立、武器與背旗；騎兵／載具具解剖結構與可動部件；建築具底座、多層結構、窗格／屋簷／裝飾尖頂；樹木具多層次樹冠，嚴禁單一圓球、素色方塊或圓柱充數）。\n"
        "2. **程序化 PBR 材質與凹凸細節（Procedural PBR & Bump Textures）**：啟動時預先生成並共用高解析程序化 `CanvasTexture`＋`bumpMap`／`roughness`／`metalness`／`clearcoat`（如石垣砌塊、白漆喰＋木格子窗、瓦屋根、鎧甲威し、地層斷面、金屬拉絲、木紋與手繪地圖紋理），搭配 `RoomEnvironment` IBL、`PCFSoftShadowMap` 真實陰影，以及多幕光影交替（日景／晨光／月夜／黃昏／剖面棚燈）。\n"
        "3. **博物館級地形、全視野連續戰場與多層剖面構造（Engraved Terrain, Full-Horizon Scale & Grounded Cutaways）**：地圖採用高解析平滑底紋（`>= 1536px` 繪製板）、雙粗細等高線、下坡陰影短線（hachures）、水波反光與完整高程貼合（**嚴禁任何部隊、建築、道路或物件陷入地形以下或懸空**）；近景剖面／拆解場景呈現真實多層內部結構（草皮＋多層土石岩層、支撐木樁、馬防柵、繩結竹束、射擊台與操作人員，或硬體內部多葉風扇／散熱鰭片／導熱管／IC）。**嚴禁孤立微型桌面切片方塊（No Miniature Floating Cutaway Slabs）**：壕溝、防線與陣地剖面僅切開**前景橫斷面邊緣**，後方戰場、土壘、空堀、遠山與兩軍須**連續延伸至地平線並搭配大氣霧化淡出**（防衛工事視覺高度須明顯高於部隊底座）；所有構築動畫（土壘、木柵、竹束、支砦）須從**接地基座由下往上生長**，嚴禁懸空降落。\n"
        "4. **鮮活二次動態與多階段戰役／物理編排（Rich Multi-Phase Choreography, Army Scale & Atmospheric FX）**：嚴禁物件僵硬平推滑行，更**嚴禁 60 秒內僅 3–6 個方塊做單一緩慢線性移動**！戰役／戰術題材須以 `mergeGeometries`／`InstancedMesh` 建構**具規模的多編隊軍團（每幕 12–22+ 單位）**，依旁白節奏編排**多階段真實戰術演進**（集結推進 → 迂迴包抄 → 波浪衝鋒／擊退 → 伏擊反轉 → 潰敗逃竄），搭配**多關鍵幀動態運鏡與接戰微震、行進律動、奔跑腿部循環、隨風飄揚的家紋背旗／絲質指揮旗、流動虛線指令箭頭、飛行彈道齊射、接戰煙霧／火花與騎兵揚塵**，所有動態皆為時間 `t` 的純確定性函數（禁用 `Math.random()`）。\n"
        "5. **高辨識度視覺編碼與首輪精修交付**：陣營、角色與關鍵實體以造型＋紋章＋底座色塊雙重區分（特殊兵種保留己方底座色塊＋專屬標籤避免誤認）；所有 3D 標註與旗幟在 `16:9` 與 `9:16` 雙比例皆避開標題框與字幕膠囊；擷取 `storyboard/` 1920×1080 關鍵影格並檢查 `readcheck.mjs` 的 `intraSceneMotion` 動態遙測（確認無停滯呆板場景，必要時附 `--motion-strip` 檢視），**逐張目視檢查確認零穿模、零沉陷、零粗糙方塊**，**首輪即直接達到精修寫實品質，無須等使用者二次要求才精緻化**。\n"
        "6. **效能與共享資產紀律**：所有程序化紋理、材質與基礎幾何體於啟動時建立並跨場景共用（`sceneGroups` 切換可見性、零逐幀配置記憶體），維持流暢 30fps 算圖與快速 Readcheck。\n"
        f"7. **巨觀戰略地圖開場 → 局部戰場切入（Macro Strategic Context Map → Local Tactical Cut）**：歷史戰役、地緣政治或區域衝突題材於開場介紹背景脈絡時，須**先呈現全國／全區域級 3D 戰略立體地圖**（完整海岸線、代表性地標、隨旁白動態演進的陣營領土色塊與戰區聚焦環），建立宏觀戰略格局後，再於戰火引爆點俯衝切入高細節局部戰術地圖。**著名戰役開場地形一律採用乾淨無標註的真實 Google Maps 衛星實景底圖**（先以 `read_file` 檢視參考圖 `{BATTLE_TERRAIN_STYLE_REF}`，透過 `core/satellite_terrain.py` 以 `--grading raw --aspect 16:9` 擷取 `<name>_sat_raw.jpg`，禁止使用扁平低多邊形色塊假島嶼）。**嚴格 1:1 地圖比例鎖定**：所有 2D／現代圖磚地圖一律透過 `core/map_tiles.py` 的 `compute_aspect_locked_tile_grid()` 先依目標版面比例擴展經緯度範圍再決定圖磚列數與行數（嚴禁裁切夾邊拉寬／拉扁，須滿足 `|crop_ar - target_ar| < 0.005`）；所有 3D 地理／戰略地圖經度軸須依中心緯度乘上 `cos(lat)` 等比縮放。\n"
        "8. **歷史人物／武將登場名牌卡（Historical Figure Portrait Name Cards with Battle Allegiance）**：凡旁白提及關鍵歷史人物或武將時，於不遮擋標題、地圖焦點與底部字幕的安全區彈出**精緻歷史人物肖像名牌卡**（含該人物具辨識度的寫實／浮世繪歷史肖像插畫、姓名、戰役職務／稱號，以及**高對比陣營徽章明確標示「該戰役當下效力於哪一方陣營」**，例如 `效力：羽柴秀吉軍` vs `效力：德川家康軍`，避免陣營轉換或特殊鎧甲造成觀眾混淆，且須通過雙比例 `readcheck.mjs` 零重疊驗證）。\n"
        "9. **非 100% 漢字地名括號標註原名（Non-100%-Kanji Place-Name Rule）**：凡地名若無 100% 對應漢字直譯（如含 `ヶ`／`が`／`ノ` 等假名），須以括號 `()` 標註日文／原文原名（例如 `佛根（仏ヶ根）`、`藤之丘（藤が丘）`、`星丘（星ヶ丘）`），避免觀眾誤以為錯字。\n"
        "10. **跨幕兵力／傷亡數據一致性檢查（Cross-Scene Casualty Consistency）**：嚴禁前文誇稱「全殲／幾乎全數覆沒」卻與後文實際折損傷亡數字自相矛盾（區分總兵力與實際陣亡人數，潰敗請用「慘敗擊潰／徹底崩潰瓦解」），渲染前須通過 `core/script_consistency.py` 與 `readcheck.mjs` 自動檢核。\n"
        f"11. **Tier-1 乾淨原色 Google 衛星實景 × 真實高程地形 × 無底座軍團 × 體積硝煙 × 現代交通巡禮尾聲（Default Battle Quality）**：歷史戰役優先透過 `core/satellite_terrain.py` 擷取 **乾淨、無地名道路標註、自然原色 Google Maps 衛星圖層**（`lyrs=s`、`--grading raw`、`<name>_sat_raw.jpg`，參考圖 `{BATTLE_TERRAIN_STYLE_REF}`）與真實 DEM 高程；**嚴禁套用黃褐色羊皮紙復古濾鏡（`strong_historical_sat_grading: false`）、厚重色偏遮罩或假方格農田覆蓋衛星底圖**。**優先採用無矩形底座的密集多材質雕塑兵團**搭配 3D 體積硝煙與 `EffectComposer` 細膩泛光調色。{travel_clause}\n"
        "12. **100% 歷史事實嚴格考證鐵律（100% Historical Fact Fidelity — Script, Maps & AI Video）**：所有歷史旁白、年份日期、戰役先後順序、兵力與傷亡估計、武將當時效力陣營、條約與地理關係**必須 100% 符合權威史實**（嚴禁杜撰事件、虛構對白或誇大「全殲」；史料分歧須明標估計區間）；地圖領土、城池歸屬、家紋旗幟須對應確切史實日期且跨幕保留錨點地標。**AI 圖像／B-roll 三柱寫實考證 Gate（禁低步數 `flux/schnell` 產出歷史關鍵幀）**：歷史主視覺關鍵幀須改用高精模型（如 `nano-banana-2.1`、`fal-ai/flux-pro/v1.1`、`fal-ai/flux/dev`），算圖前必依場景描述逐格審查三大支柱：(a) **人物服裝與階級多樣性**（符合確切世紀鎧甲服飾與足輕／武將差異，嚴禁複製人鹿角頭盔軍團或歐美／蒙古混搭甲）；(b) **兵器與旗幟物理構造**（以實物結構描述，如戰國種子島火繩槍＝八角鐵管＋銅箍＋細長無槍托木柄＋火繩，**嚴禁現代步槍／彈匣／瞄具、燃燒奇幻長矛、歐洲三角燕尾旗或燈籠／旗幟亂碼漢字**）；(c) **背景視野緊扣場景描述**（地形、工事、植栽、天色與行軍方向必須對應旁白，如竹束立於土壘前俯瞰平原而非一戰木箱戰壕、陣幕炊煙而非現代玻璃窗起火木屋），凡任一柱不符史實一律立即重算替換。\n"
        "13. **軍團衝鋒交戰寫實打鬥音效（Battle Combat Foley SFX — 系統預設開啟）**：凡歷史戰役／軍事衝突題材，須透過 `core/battle_sfx.py`（`detect_battle_sfx_events()`）與 permanently cached `data/sfx/battle/*.wav` 自動掛載 6 種 48kHz 立體聲戰場寫實音效：`war_drum_horn`（戰鼓與法螺貝進軍）、`cavalry_charge`（騎兵衝鋒馬蹄與鎧甲震響）、`musket_volley`（火繩槍齊射轟鳴）、`melee_clash`（刀槍交鳴與遠處吶喊）、`arrow_barrage`（箭雨破空）、`army_march_rout`（大軍潰逃與喧囂），亦已整合至 `explainer-video/core/audio/synth_audio.py`；須對齊軍團衝鋒、齊射、伏擊、肉搏與潰敗時間點並以立體聲左右擺位與側鏈混音平衡於旁白之下（母帶 `-14 LUFS`）。\n"
        "14. **3D 地圖／圖解標籤防閃爍與方向鎖定（Zero-Flicker Callout Lock — 系統預設強制）**：所有 3D 城池、部隊與地標導線標籤一律優先呼叫 `/core/runtime/three-helpers.js` 的 `drawStableLeaderCallouts()`（或同等具備嚴格方向偏好權重 `candIdx * (prefVec ? 1000 : 12)` 的放置器），並為相鄰城池／部隊指定不互搶的 `pref` 方向（`N/S/E/W/NE/NW/SE/SW`）；**嚴禁僅用對稱 `hypot` 距離挑選方向**（會因浮點誤差或水平／垂直乘數不對稱導致標籤在運鏡中反覆上下翻轉閃爍），算圖前須通過 `readcheck.mjs` 的 `calloutStability` 時序防閃爍檢查。\n"
        "15. **參考圖鎖定歷史武將肖像與足輕陣笠 B-roll（Zero Positive-Prompt Leakage）**：單欄位生圖模型（如 `fal-ai/flux-pro/v1.1`）**嚴禁寫入含禁用詞的否定句**（如 `NO Qing hat`／`NO feather plumes`／`NO knob` 會觸發反向概念洩漏）；日本戰國足輕一律改用 **Nano Banana 參考圖 `data/references/sengoku_ashigaru_jingasa_ref.jpg`**（低寬圓滑淺弧黑鐵陣笠＋御貸胴＋腰帶），武將肖像須核對戰役當年真實年齡與有無鬍鬚（例：19 歲小早川秀秋須無鬚少年），所有 `assets/portraits/*.png` 皆須綁定漢字姓名（禁殘留英文檔名），且 keyframe 與 I2V 中段幀皆須目視確認旗幟零亂碼文字。\n"
        "16. **開場 0–30 秒高留存實戰 AI B-roll 快切（High-Retention Battle Hook）**：長片歷史戰役**嚴禁前 30 秒只停在靜態宏觀地圖**；須於前 30 秒穿插 3–5 秒高張力戰場 AI 實戰短片（`assets/broll/clip_*.mp4`）與 3D 盆地交戰快切，並透過 `?brollMatte=1` ＋ `composite_broll.py` 疊加透明高清字幕與標題。\n"
        "17. **地理／建築史實鎖定與 `InstancedMesh` 防裁切（Non-Castle Pass & Frustum Safety）**：**嚴禁在無城堡之野戰場放置城郭**（如 `關原` 須改用 `buildBattlePassMarker()` 十字路口路標）；著名名城（`大坂城`、`姬路城`、`安土城`、`江戶城`）須建構具代表性的多層天守／護城河／黑漆金箔特色結構；所有動態或批次 3D 軍團 `InstancedMesh` **一律設定 `frustumCulled = false`**，避免近景與 Asset Review 3D 棚拍出現「只剩單支旗幟、兵團消失」缺陷。\n"
        "18. **Canvas 資訊卡安全間距鎖定（Explicit Baseline Lock）**：所有 `roundRect` 數據條與狀態資訊卡內文字**一律明確傳入 `baseline: \"top\"` / `\"middle\"`** 或直接呼叫 `/core/runtime/three-helpers.js` 的 `drawMetricCard()`／`drawInfoCard()`，並自動由 `readcheck.mjs` 的 `staticHygiene` Gate 檢查。"
    )


def _build_dynamic_animation_craft_block(
    spec: dict[str, Any] | None = None,
    *,
    is_short: bool = False,
    project_id: str = "",
) -> str:
    """Return default-ON dynamic multi-phase choreography directive for regular video modes."""
    cfg = get_cinematic_craft_config(spec)
    if not cfg["enabled"]:
        return ""
    if is_short:
        return (
            "\n\n### 🎬 動態多階段視覺編排與寫實工藝標準（Dynamic Multi-Phase Choreography & Visual Craft — 系統預設，首輪即達標）\n"
            "1. **第 0 秒高能視覺衝擊＋拒絕單調靜止（Frame-0 Peak-Action Shock & Multi-Phase Choreography）**：直式短片第 `0:00` 格**必須直接切入全片最具張力的動態衝突／高潮畫面**（如騎兵衝鋒、伏兵近景、危機爆點或強烈反差數據），**嚴禁以靜態標題卡、緩慢拉遠大地圖或平淡背景開場**；之後每 **2–4 秒** 切換明確視覺階段（衝擊鉤子 → 衝突推進 → 關鍵反轉 → 懸念定格）。\n"
            "2. **具規模的實體細節與寫實質感（Scale & Sculpted Realism）**：戰役／歷史／工程／硬體畫面呈現具說服力的單位規模、多部件造型細節與前後景深；陣地與壕溝剖面須延伸至地平線（僅切開前景斷面），嚴禁微型浮空方塊切片或懸空降落構築。\n"
            "3. **多關鍵幀動態運鏡與次級物理特效（Multi-Keyframe Camera & Secondary FX）**：依轉折安排多關鍵幀推拉與衝擊微震，搭配純確定性次級動態（動態軌跡、揚塵／光束、煙霧火花與高對比數據跳動）。\n"
            "4. **算圖前動態演進自檢（Pre-Render Motion Progression Check）**：渲染前抽檢多時間點畫面，確認實體位移、鏡頭調度與特效皆有實質推進，首輪即達高張力成片水準。\n"
            "5. **Shorts 禁第 0 秒放巨觀大地圖（Move Macro Context Map to Mid-Turn / CTA Only）＋關鍵人物陣營名牌卡**：**第 0–4 秒必須保留給高能動態鉤子畫面**，任何全國／全區域戰略地圖僅能移至中段轉折或片尾 CTA（`>= 4s`）交代脈絡；每逢關鍵武將／人物登場時仍顯示含歷史肖像、姓名職務與「當下所屬／效力陣營」的名牌卡。\n"
            "6. **非 100% 漢字地名括號標註原名**：地名若無 100% 對應漢字直譯（如含 `ヶ`／`が`／`ノ` 等假名），須以括號 `()` 標註日文／原文原名（例如 `佛根（仏ヶ根）`、`藤之丘（藤が丘）`、`星丘（星ヶ丘）`）。\n"
            "7. **嚴格 1:1 地圖比例鎖定**：所有 2D／現代圖磚地圖須使用 `core/map_tiles.py` 的 `compute_aspect_locked_tile_grid()` 先擴展目標長寬比再抓取完整圖磚網格（`|crop_ar - target_ar| < 0.005`，嚴禁拉伸變形）；3D 地理地圖須以 `cos(lat)` 校正經度比例。\n"
            "8. **跨幕兵力／傷亡數據一致性**：嚴禁前文誇稱「全殲／幾乎全數覆沒」卻與後文實際折損傷亡數字自相矛盾；渲染前須通過 `core/script_consistency.py` 自動檢核。\n"
            f"9. **Tier-1 乾淨原色 Google 衛星實景與無底座兵團**：歷史戰役優先使用 `core/satellite_terrain.py`（`--grading raw`、`<name>_sat_raw.jpg`，參考圖 `{BATTLE_TERRAIN_STYLE_REF}`）乾淨無標註原色 Google Maps 衛星圖層＋真實 DEM 高程（禁黃褐色羊皮紙濾鏡與扁平假島嶼色塊）、無矩形底座密集兵團與 3D 體積硝煙。\n"
            "10. **100% 歷史事實嚴格考證鐵律（100% Historical Fact Fidelity — Script, Maps & AI Video）**：旁白、日期、戰役時序、兵力傷亡、武將效力陣營與地圖城池歸屬必須 100% 符合權威史實（零杜撰、零年代錯亂）；**AI 圖像／B-roll 禁低步數 `flux/schnell`**，須逐格審查三柱：(a) 人物服裝與階級差異（無複製人將領／異文化混甲）、(b) 兵器與旗幟物理構造（無現代步槍／彈匣、奇幻火焰矛、歐洲三角旗或亂碼文字）、(c) 背景視野與建築緊扣旁白（無一戰戰壕／現代玻璃窗木屋），不符即重算。"
        )
    pid = str(project_id or (spec or {}).get("project_id") or "PROJECT_ID").strip()
    travel_line = ""
    if cfg.get("travel_guide_epilogue_historical", True):
        travel_line = (
            "\n11. **著名歷史戰役片尾「現代古戰場巡禮與交通指南（旅遊資訊）」預設必加，不得省略**："
            "凡長片主題為著名歷史戰役／會戰／圍城／軍事行動，必須於 `end_message` 之前銜接 **35–55 秒** "
            f"1:1 比例現代 Google Maps 古戰場巡禮尾聲——建立 `projects/{pid}/travel_epilogue.json`"
            "（列出 3–6 個真實現代景點：最近車站／巴士站、步行時間、自主要都會樞紐出發車程、現場遺址／館舍看點，"
            "非 100% 漢字地名以括號 `()` 標註原名），並透過 `core/travel_epilogue.py` 執行 "
            f"`.venv/Scripts/python.exe -m core.travel_epilogue --spec projects/{pid}/travel_epilogue.json "
            f"--project-dir projects/{pid} --step all`"
            "（嚴格 1:1 圖磚比例鎖定 via `core/map_tiles.py`、沿用同聲線旁白＋`-14 LUFS` 配樂混音），"
            "同時在 `youtube_metadata.md` 加入 `MM:SS 古戰場現代巡禮與交通指南` 章節。"
        )
    return (
        "\n\n### 🎬 動態多階段視覺編排與寫實工藝標準（Dynamic Multi-Phase Choreography & Visual Craft — 系統預設，首輪即達標）\n"
        "1. **拒絕單調靜止與單一緩慢平移（Multi-Phase Motion Choreography）**：每段 15–60 秒核心段落（戰役、事件、技術機制或數據演化）須依旁白節奏推進 **3–5 個明確視覺階段**（佈局 → 推進／衝突 → 關鍵反轉 → 結果驗證），嚴禁以單張靜圖緩慢縮放或少數方塊單一線性滑行撐場。\n"
        "2. **具規模的實體細節與寫實質感（Scale & Sculpted Realism）**：戰役／歷史／工程／硬體畫面須呈現具說服力的單位規模、多部件造型細節與前後景深（Three.js/Canvas 以 `mergeGeometries`/`InstancedMesh` 批次呈現多編隊；壕溝／防線剖面僅切開前景斷面並連續延伸至地平線淡出，防衛工事須高於部隊底座且由接地基座向上生長，嚴禁微型浮空切片或懸空降落；Remotion HUD 結合動態地圖軌跡、即時數據收斂、階層標註與景深光影；AI 圖像分鏡強調動作張力與環境層次）。\n"
        "3. **多關鍵幀動態運鏡與次級物理特效（Multi-Keyframe Camera & Secondary FX）**：依劇情轉折安排多關鍵幀推拉／俯仰／環繞運鏡與接戰微震，搭配純確定性次級動態（行進律動、旗幟飄揚、騎兵揚塵、彈道／訊號光束、流動虛線指令箭頭、煙霧火花與漸進數字跳動）。\n"
        "4. **算圖前動態演進自檢（Pre-Render Motion Progression Check）**：啟動全片 1080p MP4 算圖前，須檢查關鍵衝突／高潮段落的多時間點連續演進畫面，確認實體位移、鏡頭調度與特效皆有實質推進，首輪即達高張力成片水準。\n"
        f"5. **巨觀地理背景開場與關鍵人物陣營名牌卡**：歷史／地緣題材先以全國或全區域戰略地圖定錨格局再切入局部現場（著名戰役開場地形一律採用乾淨無標註原色 Google Maps 衛星實景，參考圖 `{BATTLE_TERRAIN_STYLE_REF}`，透過 `core/satellite_terrain.py --grading raw --aspect 16:9` 取得 `sat_raw.jpg`，禁扁平色塊假島嶼）；每逢關鍵武將／人物登場時顯示含歷史肖像、姓名職務與「當下所屬／效力陣營」的名牌卡。\n"
        "6. **非 100% 漢字地名括號標註原名**：地名若無 100% 對應漢字直譯（如含 `ヶ`／`が`／`ノ` 等假名），須以括號 `()` 標註日文／原文原名（例如 `佛根（仏ヶ根）`、`藤之丘（藤が丘）`、`星丘（星ヶ丘）`）。\n"
        "7. **嚴格 1:1 地圖比例鎖定**：所有 2D／現代圖磚地圖須使用 `core/map_tiles.py` 的 `compute_aspect_locked_tile_grid()` 先擴展目標長寬比再抓取完整圖磚網格（`|crop_ar - target_ar| < 0.005`，嚴禁拉伸變形）；3D 地理地圖須以 `cos(lat)` 校正經度比例。\n"
        "8. **跨幕兵力／傷亡數據一致性**：嚴禁前文誇稱「全殲／幾乎全數覆沒」卻與後文實際折損傷亡數字自相矛盾；渲染前須通過 `core/script_consistency.py` 自動檢核。\n"
        f"9. **Tier-1 乾淨原色 Google 衛星實景與無底座兵團**：歷史戰役優先使用 `core/satellite_terrain.py`（`--grading raw`、`<name>_sat_raw.jpg`，參考圖 `{BATTLE_TERRAIN_STYLE_REF}`）乾淨無標註原色 Google Maps 衛星圖層＋真實 DEM 高程（禁黃褐色羊皮紙濾鏡、厚重色偏遮罩或扁平假島嶼色塊）、無矩形底座密集兵團與 3D 體積硝煙。\n"
        "10. **100% 歷史事實嚴格考證鐵律（100% Historical Fact Fidelity — Script, Maps & AI Video）**：旁白、日期、戰役時序、兵力傷亡、武將效力陣營與地圖城池歸屬必須 100% 符合權威史實（零杜撰、零年代錯亂）；**AI 圖像／B-roll 禁低步數 `flux/schnell`**，須逐格審查三柱：(a) 人物服裝與階級差異（無複製人將領／異文化混甲）、(b) 兵器與旗幟物理構造（無現代步槍／彈匣、奇幻火焰矛、歐洲三角旗或亂碼文字）、(c) 背景視野與建築緊扣旁白（無一戰戰壕／現代玻璃窗木屋），不符即重算。"
        "\n11. **軍團衝鋒交戰寫實打鬥音效（Battle Combat Foley SFX — 系統預設開啟）**：歷史戰役須自動掛載 `data/sfx/battle/*.wav` 寫實戰場音效（`war_drum_horn`、`cavalry_charge`、`musket_volley`、`melee_clash`、`arrow_barrage`、`army_march_rout`，經 `core/battle_sfx.py` 偵測並對齊衝鋒／齊射／肉搏／潰敗時間點，混音 `-14 LUFS`）。"
        "\n12. **3D 地圖／圖解標籤防閃爍與方向鎖定（Zero-Flicker Callout Lock）**：3D 城池、部隊與地標導線標籤一律使用 `/core/runtime/three-helpers.js` 的 `drawStableLeaderCallouts()` 並明確指定 `pref` 方向（`N/S/E/W/NE/NW/SE/SW`）與嚴格方向鎖定權重（`candIdx * (prefVec ? 1000 : 12)`），禁對稱 `hypot`-only 放置；算圖前必過 `readcheck.mjs` 的 `calloutStability` 時序防閃爍檢查。"
        "\n13. **系統性防錯（肖像／陣笠／非城戰場／`frustumCulled`／資訊卡間距）**：單欄生圖模型禁寫含禁用名詞的否定句（`NO Qing hat`／`NO plume`），日本戰國足輕改以參考圖 `data/references/sengoku_ashigaru_jingasa_ref.jpg` 製作；武將核對戰役當年真實年齡並綁定漢字姓名；無城堡野戰場（如 `關原`）禁放城郭且名城（如 `大坂城`）須具代表造型；動態 `InstancedMesh` 必設 `frustumCulled = false`；資訊卡使用 `drawMetricCard()`／`drawInfoCard()` 或明確 `baseline: \"top\"`（自動由 `readcheck.mjs` `staticHygiene` 檢核）；長片戰役開場 0–30s 穿插 AI 實戰短片與 3D 交戰快切。"
        f"{travel_line}"
    )


def save_video_spec(mode: str, title: str, spec: dict[str, Any]) -> Path:
    """Persist the complete structured video specification to projects/specs/."""
    SPECS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    short_id = uuid.uuid4().hex[:8]
    out_path = SPECS_DIR / f"ag_{ts}_{short_id}.json"
    normalized_spec = dict(spec or {})
    project_id = resolve_project_id(mode, title, normalized_spec, out_path)
    normalized_spec["project_id"] = project_id
    if isinstance(spec, dict) and not _is_valid_player_project_id(str(spec.get("project_id") or "")):
        spec["project_id"] = project_id
    elif isinstance(spec, dict) and mode == "short_from_project_antigravity" and spec.get("project_id") == spec.get("source_project_id"):
        spec["project_id"] = project_id
    mobile_cfg = get_mobile_readability_config(normalized_spec)
    normalized_spec.setdefault("mobile_first_design", mobile_cfg["enabled"])
    normalized_spec.setdefault("mobile_readability", mobile_cfg)
    title_cfg = get_youtube_title_strategy_config(normalized_spec)
    normalized_spec.setdefault("title_max_bait_retention", title_cfg["enabled"])
    normalized_spec.setdefault("youtube_title_strategy", title_cfg)
    normalized_spec.setdefault("retention_guardrails", True)
    craft_cfg = get_cinematic_craft_config(normalized_spec)
    is_short_mode = mode in ("shorts_studio_antigravity", "short_from_project_antigravity")
    if is_short_mode:
        travel_flag = bool((spec or {}).get("travel_guide_epilogue_historical", False))
    else:
        travel_flag = bool(craft_cfg.get("travel_guide_epilogue_historical", True))
    craft_cfg["travel_guide_epilogue_historical"] = travel_flag
    normalized_spec["cinematic_craft"] = craft_cfg["enabled"]
    normalized_spec["animation_quality"] = craft_cfg["tier"]
    normalized_spec["multi_phase_choreography"] = craft_cfg["multi_phase_choreography"]
    normalized_spec["macro_context_map_intro"] = craft_cfg["macro_context_map_intro"]
    normalized_spec["figure_portrait_namecards"] = craft_cfg["figure_portrait_namecards"]
    normalized_spec["travel_guide_epilogue_historical"] = travel_flag
    normalized_spec.setdefault("cinematic_craft_config", craft_cfg)
    payload = {
        "mode": mode,
        "project_id": project_id,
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


def _resolve_ai_image_art_style(spec: dict[str, Any], project_id: str) -> tuple[str, str]:
    """Resolve AI image art style summary line and locked prompt block from spec / settings.yaml."""
    visual_style_key = str(spec.get("visual_style") or spec.get("art_style") or "").strip()
    if not visual_style_key or visual_style_key.lower() == "auto":
        return "自動依腳本主題搭配（Auto）", ""

    if visual_style_key.lower() == "custom":
        custom_prompt = str(
            spec.get("art_style_prompt")
            or spec.get("art_style_label")
            or spec.get("custom_art_style")
            or ""
        ).strip()
        if not custom_prompt:
            return "自動依腳本主題搭配（Auto）", ""
        summary = f"自訂畫風（Custom）：{custom_prompt}"
        block = (
            "\n### 🎨 AI 圖像畫風指定（AI Image Art Style — 嚴格鎖定）\n"
            "- **畫風模式**：`custom`（自訂畫風）\n"
            f"- **自訂畫風描述**：{custom_prompt}\n"
            "- **套用規定**：所有 AI 生成分鏡圖片／B-roll 關鍵幀與封面主視覺**必須嚴格遵循上述自訂畫風**；"
            "`scenes.json` 的 `prompt` / `visual_prompt` 一律轉譯為純英文描述，並於 "
            f"`projects/{project_id}/project.json` 的 `settings` 與 `settings.video` 寫入 "
            "`\"visual_style\": \"custom\"` 及 `\"art_style_prompt\"`。\n"
        )
        return summary, block

    all_styles = (load_settings().get("visual_styles") or {}) if callable(load_settings) else {}
    preset = all_styles.get(visual_style_key) if isinstance(all_styles, dict) else None
    preset = preset if isinstance(preset, dict) else {}
    style_label = str(spec.get("art_style_label") or preset.get("label") or visual_style_key).strip()
    style_prompt = str(spec.get("art_style_prompt") or preset.get("style") or "").strip()
    style_lighting = str(spec.get("art_style_lighting") or preset.get("lighting") or "").strip()
    style_lens = str(spec.get("art_style_lens") or preset.get("lens") or "").strip()
    style_mood = str(spec.get("art_style_mood") or preset.get("mood") or "").strip()
    style_negative = str(spec.get("art_style_negative") or preset.get("negative") or "").strip()
    style_model = str(spec.get("art_style_recommended_model") or preset.get("recommended_model") or "").strip()

    summary = f"`{visual_style_key}`（{style_label}）"
    style_lines = [
        "\n### 🎨 AI 圖像畫風指定（AI Image Art Style — 嚴格鎖定）",
        f"- **指定畫風**：`{visual_style_key}`（{style_label}）",
    ]
    if style_prompt:
        style_lines.append(f"- **Style**：{style_prompt}")
    if style_lighting:
        style_lines.append(f"- **Lighting**：{style_lighting}")
    if style_lens:
        style_lines.append(f"- **Lens**：{style_lens}")
    if style_mood:
        style_lines.append(f"- **Mood**：{style_mood}")
    if style_negative:
        style_lines.append(f"- **Negative**：{style_negative}")
    if style_model:
        style_lines.append(f"- **Recommended Model**：`{style_model}`")
    style_lines.append(
        "- **套用規定**：所有 AI 生成分鏡圖片／B-roll 關鍵幀與封面主視覺**必須嚴格統一套用此畫風**（`scenes.json` 維持純英文提示詞）；"
        f"並於 `projects/{project_id}/project.json` 的 `settings.visual_style` 與 `settings.video.visual_style` 寫入 `\"{visual_style_key}\"`。"
    )
    return summary, "\n".join(style_lines) + "\n"


def _format_narration_speed_directive(spec: dict[str, Any], project_id: str) -> tuple[str, str]:
    """Return (inline_tag, directive_line) for an explicit narration speech_rate override."""
    raw = spec.get("speech_rate") if spec.get("speech_rate") not in (None, "") else spec.get("voice_speed")
    if raw is None or raw == "" or (isinstance(raw, str) and raw.strip().lower() == "auto"):
        return "", ""
    try:
        rate = float(raw)
    except (TypeError, ValueError):
        return "", ""
    if not (0.0 < rate):
        return "", ""
    rate = max(0.5, min(2.0, rate))
    inline_tag = f"（目標語速：`{rate:.2f}x`）"
    directive = (
        f"- **旁白語速覆寫（Narration Speed Override）**：請將最終 TTS 目標語速鎖定為 **`{rate:.2f}x`**"
        f"（寫入 `projects/{project_id}/project.json` 的 `settings.voice.speech_rate = {rate:.2f}`；"
        "**嚴禁**在已加速的音色設定檔上重複疊加倍率，並依實際合成音訊長度自動驅動分鏡與字幕時間軸）。\n"
    )
    return inline_tag, directive


def build_antigravity_prompt(mode: str, title: str, spec_path: Path, spec: dict[str, Any]) -> str:
    """Build an explicit Traditional Chinese instruction referencing the spec JSON."""
    project_id = resolve_project_id(mode, title, spec, spec_path)
    spec_ref = _relative_or_abs(spec_path)
    abs_ref = str(spec_path)
    is_short_mode = mode in ("short_from_project_antigravity", "shorts_studio_antigravity") or (
        str(spec.get("aspect_ratio") or "").strip() == "9:16"
    )
    resolved_short_purpose = (
        str(spec.get("short_purpose") or ("lure_for_long" if mode == "short_from_project_antigravity" else "standalone"))
        .strip()
        .lower()
    )
    if resolved_short_purpose not in ("standalone", "lure_for_long"):
        resolved_short_purpose = "lure_for_long" if mode == "short_from_project_antigravity" else "standalone"
    mobile_block = _build_mobile_design_block(spec, is_short=is_short_mode)
    cinematic_craft_block = (
        _build_explainer_cinematic_craft_block(spec, project_id=project_id)
        if mode in ("explainer_video", "explainer_video_restyle")
        else ""
    )
    dynamic_craft_block = _build_dynamic_animation_craft_block(spec, is_short=is_short_mode, project_id=project_id)
    title_strategy_block = _build_title_bait_retention_block(
        spec,
        is_short=is_short_mode,
        short_purpose=(resolved_short_purpose if is_short_mode else ""),
    )
    retention_block = "" if is_short_mode else _build_retention_guardrails_block(spec)
    long_thumb_block = "" if is_short_mode else _build_long_thumbnail_style_block()
    growth_conversion_block = "" if is_short_mode else _build_growth_conversion_block(project_id, spec)
    player_reg_block = _build_webapp_player_registration_block(project_id, mode, spec)

    if mode == "video_summary_studio":
        source_url = str(spec.get("source_url") or "").strip()
        source_file = str(spec.get("source_file") or "").strip()
        language = str(spec.get("language") or "zh").strip()
        minutes = spec.get("minutes", 10)
        presenter = spec.get("presenter") or {}
        voice_cfg = spec.get("voice") or {}
        music_cfg = spec.get("music") or {}
        framework = str(spec.get("framework") or "editorial_split").strip()
        framework_label = str(spec.get("framework_label") or framework).strip()
        presenter_line = (
            f"啟用 — Avatar `{presenter.get('avatar') or '（未指定）'}`，開場前 **`{presenter.get('seconds', 10)} 秒`** 出鏡導讀，之後平滑切換至原片框架版面"
            if presenter.get("enabled")
            else "停用（全程使用原片框架與重點字卡版面）"
        )
        music_mode = str(music_cfg.get("mode") or "auto").strip()
        music_cat = str(music_cfg.get("category") or "auto").strip().lower()
        if music_mode == "auto":
            if music_cat == "battle":
                cat_clause = "優先從 `data/music/battle/`（`battle` 戰役配樂分類）挑選環境配樂"
            elif music_cat in ("happy", "chill", "heavy", "mysterious"):
                cat_clause = f"優先從 `data/music/{music_cat}/`（`{music_cat}` 分類）挑選環境配樂"
            else:
                cat_clause = "自動從 `data/music/` 依主題氛圍挑選環境配樂（戰役／歷史會戰摘要優先使用 `battle` 分類）"
            music_line = (
                f"{cat_clause}（低通濾波 `{music_cfg.get('lowpass_hz', 2200)} Hz`、音量 `{music_cfg.get('db', -21)} dB`；"
                f"僅於旁白段落播放，原音精華片段完全不加配樂；保留 `>= 20 dB` 人聲餘裕並衰減人聲頻段，確保旁白清晰不受干擾）"
            )
        elif music_mode == "manual":
            music_line = (
                f"指定曲目 `{music_cfg.get('track') or '（未指定）'}`（低通濾波 `{music_cfg.get('lowpass_hz', 2200)} Hz`、音量 `{music_cfg.get('db', -21)} dB`；"
                f"僅於旁白段落播放，原音精華片段完全不加配樂；保留 `>= 20 dB` 人聲餘裕並衰減人聲頻段，確保旁白清晰不受干擾）"
            )
        else:
            music_line = "無背景配樂"
        source_line = source_url or source_file or "（未指定）"
        return (
            f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區使用 **Video Summary Studio + Remotion 1080p** 流程製作這支原片摘要影片：\n\n"
            f"- **專案 ID（Project ID）**：`{project_id}`\n"
            f"- **來源影片**：`{source_line}`\n"
            f"- **語言與目標片長**：`{language}`（zh 請用繁體中文），目標約 **`{minutes}` 分鐘**\n"
            f"- **虛擬講者（Virtual Presenter）**：{presenter_line}\n"
            f"- **旁白聲音與語速**：voice=`{voice_cfg.get('profile') or '依 Avatar 綁定或系統預設'}`、speed=`{voice_cfg.get('speed', 1.0)}x`\n"
            f"- **背景環境配樂**：{music_line}\n"
            f"- **視覺框架（避免 720p 原片全螢幕模糊，兼顧手機滿版清晰度）**：`{framework}`（{framework_label}）— 請以 **1920×1080** 渲染。摘要段落將 720p 參考原片置於 **46%–54% 精緻子母畫面小框**內，並於框外呈現**漸進式高亮（當前焦點 100%＋發光框、其餘 ~40% 透明度）的 10–14 字精簡重點卡（>= 44px）**；`kind=\"interview\"` 深色原音引用畫面則將影片框放大至畫布寬度 **85%–90%**，移除多餘微型標籤與細小時間戳，字幕拉高至底邊 **8%–10%（96px）**。\n\n"
            f"### 🎬 動態敘事節奏（極短原音冷開場 × 12–15 秒講者定錨 × 國語重點摘要交替，拒絕平鋪直敘）\n"
            f"1. **極短冷開場鉤子（Cold Open Hook，5–7 秒）**：影片最開頭**先播放原片最具張力的原音精華片段**（`kind=\"interview\"`，保留原片人聲＋精準中譯大字幕，嚴格控制在 **5–7 秒**內）直接拋出衝突／爆點並於前 5 秒呼應標題懸念，零寒暄且不爆雷最終答案。\n"
            f"2. **12–15 秒快節奏講者定錨（拆為 2–3 鏡，每鏡 4–6 秒）**：緊接冷開場之後，安排 **12–15 秒**的精煉中文定錨旁白（`kind=\"clip\"`，原片於子母框續播並拆分為 **2–3 段短分鏡**，每鏡 4–6 秒搭配漸進高亮字卡），快速交代講者的**權威身分、代表背景與觀點分量**後立刻切入本集懸念，確保 **`Hook + 講者介紹 <= 22 秒`**、**第 25 秒前拋出第一章第一個具體衝突／證據**，且前 30 秒內具備 **4–6 次視覺切換**（守住 0:30 ≥ 70% 續看線）。\n"
            f"3. **每章節「先播原音精華，再國語總結」交替節奏**：進入每一個核心章節時，**務必先播放該章節的原片原音精華片段**（`kind=\"interview\"`，約 8–15 秒，保留原講者原音＋同步中譯字幕，讓觀眾親耳聽到原片語氣與金句），緊接著切換至**旁白以繁體中文進行深度摘要與拆解**（`kind=\"clip\"`）。\n"
            f"4. **摘要期間原片持續於子母畫面（PiP）續播**：旁白進行國語摘要時，原片須**接續前段原音片段的時間軸**於精緻小框（Picture-in-Picture）內持續靜音播放（避免靜止定格或無關畫面），框外同步顯示該章節核心重點字卡（Key Messages）與高對比中文大字幕。\n\n"
            f"### 🚦 執行步驟（務必先展示腳本再產片）\n"
            f"1. **取得原片與逐字稿**：若是 YouTube 連結，下載 720p H.264/AAC（可用 `-c copy` 快速封裝，避免重編碼），並優先透過 `yt-dlp` 擷取 YouTube 字幕／自動字幕作為逐字稿（若無字幕再以獨立 Whisper 轉錄，避免啟動大型 CosyVoice TTS 伺服器造成卡死）。\n"
            f"2. **先產出完整摘要腳本給我審閱（暫停等待確認）**：在開始 TTS 配音、虛擬講者生成與 Remotion 渲染**之前**，請先列出完整分鏡腳本（明確區分每段為 `interview` 原音精華片段或 `clip` 國語摘要段落，含標題、原片起訖時間、原音中譯字幕／完整旁白文字、框外 Key Messages），等我確認或微調後再繼續產片。\n"
            f"3. **確認後依 Webapp 完整流程產出成片**：合成國語旁白 TTS、對 `interview` 原音片段進行響度正規化（`-16 LUFS`）與雙語／中譯字幕對齊、生成前 `{presenter.get('seconds', 10)}` 秒虛擬講者開場（若啟用）、自動挑選／混音背景環境配樂、以 `remotion-video/src/summary-entry.tsx`（`framework=\"{framework}\"`）渲染 `1920×1080` MP4；全片最終混音母帶對齊 **`-14 LUFS`（`TP=-1.5 dB`）** 確保手機外放清晰，結尾無縫過渡銜接頻道推薦影片與 `end_message` 訂閱片尾卡。\n"
            f"4. **YouTube 上傳就緒收尾**：建立標準專案結構 `projects/{project_id}/project.json`，檢視 `final/mobile_preview_390w.png` 確認手機視窗字幕反差，產出高點擊率 `1280×720` 雙風格縮圖（`output/thumbnail.png` 與 `output/thumbnails/style_cream_emerald_editorial.png`）、執行 `core/video_quality_review.py` 品質評分，並產出完整成長營運版 `youtube_metadata.md`（預設 `unlisted` 上傳手機實測）與設為 `completed`，使 Webapp 可一鍵上傳至 YouTube。"
            f"{mobile_block}"
            f"{title_strategy_block}"
            f"{retention_block}"
            f"{long_thumb_block}"
            f"{growth_conversion_block}"
            f"{player_reg_block}"
        )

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
            f"- **專案 ID（Project ID）**：`{project_id}`\n"
            f"- **影片標題**：{title}\n"
            f"- **原片連結**：{source_url}\n"
            f"- **主持人 A**：{ha.get('name', '嘻哈小曹')}（聲音 `{ha.get('voice_profile', '')}`、Avatar `{ha.get('avatar_name', '')}`）\n"
            f"- **主持人 B**：{hb.get('name', 'Kelly')}（聲音 `{hb.get('voice_profile', '')}`、Avatar `{hb.get('avatar_name', '')}`、靜態定格時間 `{hb.get('still_sec', '')}s`）\n"
            f"- **口型對嘴設定**：scope=`{lipsync.get('scope', 'intro_outro')}`、engine=`{lipsync.get('engine', 'kling_pro')}`、idle=`{lipsync.get('idle_mode', 'still_photo')}`\n"
            f"- **轉場與剪輯**：mode=`{cuts.get('mode', 'razor_hard')}`（零過度瞬間切換）、原片音量 `{cuts.get('mv_volume', 0.95)}`\n"
            f"- **環境配樂**：mode=`{soundtrack.get('bgm_mode', 'ambient_library')}`、track=`{soundtrack.get('bgm_track') or '系統預設'}`、volume=`{soundtrack.get('bgm_volume', 0.14)}`\n"
            f"- **分鏡段落數**：共 {sections_count} 個段落\n\n"
            f"請嚴格依照 `{DUAL_HOST_SKILL_REL}` 與 `{spec_ref}` 的完整參數執行下載/切片、TTS 配音、選擇性口型合成、單軌 `master_mix.mp3` 混音、1080p Remotion 渲染、靜態圖與轉場驗證；完成影片後必須：\n"
            f"1. **設計高點擊率（High-CTR）1280×720 YouTube 縮圖**：結合強對比大字鉤子與關鍵視覺元素，儲存於專案 `projects/{project_id}/output/thumbnail.png`（且更新時間須晚於 `final/{project_id}.mp4`）並註冊 `project.json` 的 `outputs[\"thumbnail\"] = \"output/thumbnail.png\"`。\n"
            f"2. **執行影片品質評分機制**：呼叫 `core/video_quality_review.py`（或 `POST /api/projects/{project_id}/quality-review`）寫入 `final/quality_review.json` 與 `outputs[\"quality_review\"]`，確認所有品質指標通過。\n"
            f"3. **準備 YouTube 上傳**：產出 `youtube_metadata.md` 並將專案狀態設為 `completed`，使 Webapp 顯示「Video is now ready for upload to YouTube」以便一鍵上傳。"
            f"{mobile_block}"
            f"{title_strategy_block}"
            f"{retention_block}"
            f"{long_thumb_block}"
            f"{growth_conversion_block}"
            f"{player_reg_block}"
        )

    if mode == "remotion_data_journalism":
        topic = (spec.get("topic") or title or "").strip()
        style_label = (spec.get("style") or {}).get("referenceLabel") or "Data Journalism"
        audio = spec.get("audio") or {}
        scenes_count = len(spec.get("scenes") or [])
        return (
            f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區使用 Remotion Stage Studio 的高密度數據戰情室流程製作並驗證 **1080p Remotion 數據解說影片**：\n\n"
            f"- **專案 ID（Project ID）**：`{project_id}`\n"
            f"- **專題主題 / 標題**：{topic}\n"
            f"- **參考風格藍圖**：{style_label}\n"
            f"- **旁白聲音**：{spec.get('voice_profile') or '預設'}\n"
            f"- **環境配樂**：track=`{audio.get('bgmTrack') or '預設'}`、volume=`{audio.get('bgmVolume', 0.14)}`\n"
            f"- **分鏡數**：{scenes_count} 個分鏡\n\n"
            f"請依照 `{spec_ref}` 內的分鏡與配音設定，利用工作區 `generators/dual_host_remotion.py` / `api_routes/remotion_console.py` 與 `remotion-video/` 完成 TTS 合成、字幕對齊、配樂混音與 1080p 渲染驗證；完成影片後請產出高點擊率（High-CTR）`1280×720` 縮圖至 `projects/{project_id}/output/thumbnail.png`（註冊 `outputs[\"thumbnail\"]`），執行品質評分 `final/quality_review.json`（`POST /api/projects/{project_id}/quality-review`），並將專案標記為 `completed`（ready for YouTube upload）。"
            f"{dynamic_craft_block}"
            f"{mobile_block}"
            f"{title_strategy_block}"
            f"{retention_block}"
            f"{long_thumb_block}"
            f"{growth_conversion_block}"
            f"{player_reg_block}"
        )

    if mode == "short_from_project_antigravity":
        source_project_id = str(spec.get("source_project_id") or "").strip()
        source_title = str(spec.get("source_title") or title).strip()
        source_video_path = str(spec.get("source_video_path") or "").strip()
        source_project_mode = str(spec.get("source_project_mode") or "").strip()
        voice_profile = str(spec.get("voice_profile") or "").strip() or "沿用原專案旁白音色或系統預設"
        language = str(spec.get("language") or "Traditional Chinese").strip()
        aspect_ratio = str(spec.get("aspect_ratio") or "9:16").strip()
        resolution = str(spec.get("resolution") or "1080x1920").strip()
        max_duration_sec = int(spec.get("max_duration_seconds") or 58)
        short_purpose = str(spec.get("short_purpose") or "lure_for_long").strip().lower()
        if short_purpose not in ("standalone", "lure_for_long"):
            short_purpose = "lure_for_long"
        auto_upload = bool(spec.get("auto_upload_youtube", True))
        privacy_status = str(spec.get("privacy_status") or ("unlisted" if short_purpose == "lure_for_long" else "public")).strip().lower()
        if privacy_status not in ("public", "unlisted", "private"):
            privacy_status = "unlisted" if short_purpose == "lure_for_long" else "public"
        custom_instructions = str(spec.get("custom_instructions") or "").strip()

        linked_long_project_id = str(spec.get("linked_long_project_id") or source_project_id).strip()
        linked_long_video_id = str(spec.get("linked_long_video_id") or "").strip()
        linked_long_video_title = str(spec.get("linked_long_video_title") or source_title).strip()
        linked_long_video_url = str(spec.get("linked_long_video_url") or "").strip()

        if short_purpose == "lure_for_long":
            target_lines = []
            if linked_long_video_title:
                target_lines.append(f"  - 目標長片標題：{linked_long_video_title}")
            if linked_long_project_id:
                target_lines.append(f"  - 目標長片專案 ID：`{linked_long_project_id}`")
            if linked_long_video_url:
                target_lines.append(f"  - 目標長片網址：{linked_long_video_url}")
            target_desc = ("\n" + "\n".join(target_lines)) if target_lines else "\n  - 目標長片：沿用來源專案"
            purpose_block = (
                f"\n### 🪝 短影音定位：長片導流短片（`lure_for_long` — Same-Question Open Loop）\n"
                f"- **導流目標長片**：{target_desc}\n"
                f"- **嚴禁爆雷與自解鉤子（3 大反劇透導流鐵律）**：\n"
                f"  1. **頭尾同一個懸念（Same-Question Open Loop，嚴禁自解鉤子）**：短片標題與前 0–3 秒拋出的核心疑問，必須一路維持到結尾且**絕對不可在短片內揭曉答案**；嚴禁中段把標題鉤子講完、最後 5 秒才臨時硬塞另外 1–2 個新話題當導流（Topic Pivot）。\n"
                f"  2. **證據降噪原則（Credibility Cue Only，禁爆長片金句細節）**：中段最多只用 1 句「摘要級」背景或 1 段原音張力建立講者可信度，**嚴禁提前把長片最精彩的具體數字、故事細節或核心機制講光**（否則觀眾滿足感已閉環就會滑走）。\n"
                f"  3. **單一未解懸念（Withhold 1 Core Payoff Only）**：只押注 **1 個** 最讓人坐立難安的核心揭曉導流至長片，不要列清單式硬塞 2–3 個章節。\n"
                f"- **0–4 秒冷開場鐵律（Zero Textbook Date Intro & Title-Keyword Mirror）**：**嚴禁以編年教科書句式開場（如「1584年，某某帶著大軍…」）**；第一句（`0–4` 秒內）必須直接拋出衝突反差／核心疑問，並**在最初 `0–5` 秒口播中直接呼應標題核心關鍵字**（確保通過 `標題與前 15 秒期望兌現` 審查，杜絕前 2 秒滑走）。\n"
                f"- **黃金導流片長（28–38 秒｜硬上限 `<= 40` 秒）**：將腳本精煉於 **`28–38` 秒**（黃金 `30–40` 秒導流區間，**硬上限 `<= 40` 秒**；嚴禁拖長成 `45–58` 秒的編年流水帳摘要，即使規格欄寫 `{max_duration_sec}` 秒亦須優先壓在 `<= 40` 秒），前 30 秒每鏡 `3–7` 秒快節奏推進，追求高完播率與懸念張力。\n"
                f"- **無縫口播導流（Zero-Pause Spoken Bridge CTA）**：最後 5–7 秒**嚴禁**出現「總結來說」「以上就是…」等收尾語氣；須在懸念最高點直接用口播點出長片獨有的具體收穫（例如「哪一句鐵律／哪幾個開關怎麼改」），並同步顯示指向**左下角相關影片（Related video）**的高對比動態按鈕（`↙ ...｜點左下角看完整版`，置於底部 `420–480px` 安全區之上）。\n"
                f"- **專案設定寫入**：請於新短片專案 `project.json` 的 `settings` 寫入 `\"short_purpose\": \"lure_for_long\"` 及對應的 `linked_long_project_id` / `linked_long_video_id` / `linked_long_video_title` / `linked_long_video_url`（同時保留 `source_project_id: \"{source_project_id}\"`）。\n"
            )
            step1_line = (
                f"1. **提煉單一未解懸念（Same-Question Open Loop）**：讀取 `projects/{source_project_id}/project.json`、腳本／旁白／字幕（如 `script.json`、`timeline.json`、`subtitles/`）與成片素材，改寫為 **`28–38` 秒**（黃金 `30–40` 秒，**硬上限 `<= 40` 秒**）的繁體中文導流腳本；**第 0 秒直接進高能動態畫面、0–4 秒冷開場直呼標題關鍵字（嚴禁「1584年…」編年句式）**；**頭尾鎖定同一個未解疑問，嚴禁中段把標題鉤子講完再硬塞新話題（Topic Pivot）**，中段最多保留 1 句摘要級可信度鋪陳與 1 段原音張力，前 30 秒每鏡 `3–7` 秒切鏡，結尾無縫口播導流至左下角相關影片。"
            )
        else:
            purpose_block = (
                f"\n### 🎯 短影音定位：獨立短片（`standalone`）\n"
                f"- **片尾 CTA**：請以獨立互動結尾（例如 `👍 按讚追蹤看更多` / `💬 留言分享你的看法`），**不要**出現「點擊下方連結觀看完整長片」等導流文案。\n"
                f"- **專案設定寫入**：請於新短片專案 `project.json` 的 `settings` 寫入 `\"short_purpose\": \"standalone\"`（同時保留 `source_project_id: \"{source_project_id}\"`）。\n"
            )
            step1_line = (
                f"1. **萃取來源專案精華**：讀取 `projects/{source_project_id}/project.json`、腳本／旁白／字幕（如 `script.json`、`timeline.json`、`subtitles/`）與成片素材，提煉最具衝擊力的核心觀點與數據，改寫為 ≤ `{max_duration_sec}` 秒的緊湊繁體中文短片腳本（前 2 秒強鉤子破題，每 2–4 秒切換視覺重點）。"
            )

        if auto_upload:
            upload_block = (
                f"\n\n### 🚀 自動透過現有 YouTube 上傳管線發佈（Auto-Upload via Existing YouTube Pipeline）\n"
                f"完成渲染、縮圖、品質評分與 `project.json` 標記 `completed` 後，**請立即使用工作區現有的 YouTube 上傳管線自動上傳此短片**（不要只停在等待手動點擊）：\n"
                f"1. **檢查 YouTube OAuth 連線狀態**：先呼叫 `core.youtube_uploader.get_youtube_status()`（或 `GET http://127.0.0.1:8000/api/youtube/status`）確認已登入頻道；若尚未授權，請明確回報並保留專案為 `completed` 以便手動上傳。\n"
                f"2. **產生短片 YouTube Metadata**：呼叫 `core.youtube_uploader.generate_youtube_metadata(Project(\"{project_id}\"))`（或 `GET http://127.0.0.1:8000/api/projects/{project_id}/youtube_metadata`），確認標題包含 `#Shorts` 且說明／標籤完整。\n"
                f"3. **呼叫現有上傳管線自動發佈**：\n"
                f"   - 透過本機 API `POST http://127.0.0.1:8000/api/projects/{project_id}/youtube_upload`（或直接以 Python 呼叫 `core.youtube_uploader.start_video_upload(project_id=\"{project_id}\", title=..., description=..., tags=..., privacy_status=\"{privacy_status}\", category_id=..., upload_thumbnail=True)`）。\n"
                f"   - 持續輪詢 `GET http://127.0.0.1:8000/api/projects/{project_id}/youtube_upload_status`（或 `core.youtube_uploader.get_upload_status(\"{project_id}\")`）直到狀態變為 `completed` 或回報錯誤。\n"
                f"4. **回報最終發佈結果**：確認 `project.json` 的 `outputs[\"youtube_url\"]` 與 `outputs[\"youtube_video_id\"]` 已寫入，並向使用者回報最終 YouTube Shorts 連結與隱私狀態（`{privacy_status}`）"
                + (
                    f"；若為 `lure_for_long`，一併附上 YouTube Studio 編輯連結以綁定目標長片為「相關影片」。"
                    if short_purpose == "lure_for_long"
                    else "。"
                )
            )
        else:
            upload_block = (
                "\n\n### ✅ YouTube 上傳就緒（手動上傳模式）\n"
                "- 本次未勾選自動上傳；完成後請將專案 `state` 設為 `completed` 並產出 `youtube_metadata.md`，讓使用者可在 Webapp 播放器頁面一鍵上傳至 YouTube。"
            )

        extra_source_lines = []
        if source_video_path:
            extra_source_lines.append(f"- **來源成片路徑**：`{source_video_path}`")
        if source_project_mode:
            extra_source_lines.append(f"- **來源專案類型**：`{source_project_mode}`")
        if custom_instructions:
            extra_source_lines.append(f"- **額外剪輯／重點指示**：{custom_instructions}")
        extra_source_block = ("\n" + "\n".join(extra_source_lines)) if extra_source_lines else ""

        return (
            f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），並讀取既有來源專案 **`projects/{source_project_id}/`** 的腳本、字幕、音訊與成片素材，"
            f"在工作區將該影片精華改編為一支高留存率 **YouTube Shorts 直式短影片**，並"
            f"{'自動透過現有 YouTube 上傳管線發佈' if auto_upload else '完成 YouTube 上傳就緒準備'}：\n\n"
            f"- **新短片專案 ID（Project ID）**：`{project_id}`\n"
            f"- **來源專案 ID**：`{source_project_id}`\n"
            f"- **來源影片標題**：{source_title}\n"
            f"- **短片目標規格**：`{aspect_ratio}`、`{resolution}`、30fps、目標片長 ≤ `{max_duration_sec}` 秒（語言：`{language}`）\n"
            f"- **旁白聲音設定**：`{voice_profile}`\n"
            f"- **上傳隱私權預設**：`{privacy_status}`（自動上傳：`{'開啟' if auto_upload else '關閉'}`）"
            f"{extra_source_block}\n"
            f"{purpose_block}\n"
            f"### 🎬 從來源長片製作 Shorts 的標準流程\n"
            f"{step1_line}\n"
            f"2. **建立獨立 Shorts 新專案**：於 `projects/{project_id}/` 建立新的標準專案結構（切勿覆蓋來源長片專案），寫入 `project.json`（含 `project_mode: \"shorts_via_antigravity\"`、`aspect_ratio: \"9:16\"`、`source_project_id: \"{source_project_id}\"`、`short_purpose: \"{short_purpose}\"`）。\n"
            f"3. **配音、混音與 1080×1920 直式渲染**：沿用來源音色（`{voice_profile}`）合成旁白，搭配 `data/music/` 環境配樂（低通 `2200 Hz`、原音訪談片段配樂完全靜音（`0%`）、旁白段落維持 `>= 20 dB` 人聲餘裕並以 `1600 Hz` EQ 讓位、預先混音為單軌立體聲 `master_mix.mp3`），使用 Remotion (`remotion-video/`) 或工作區現有渲染工具產出 `final/{project_id}.mp4`（含安全區大字體高對比直式字幕）。\n"
            f"4. **縮圖、品質評分與 Metadata 收尾**：產出高點擊率封面／縮圖至 `output/thumbnail.png`（mtime 晚於 `final/{project_id}.mp4`，並註冊 `outputs[\"thumbnail\"]`），執行 `core/video_quality_review.py` 寫入 `final/quality_review.json`，產出含 `#Shorts` 的 `youtube_metadata.md`，並將專案 `state` 設為 `completed`。"
            f"{dynamic_craft_block}"
            f"{mobile_block}"
            f"{title_strategy_block}"
            f"{upload_block}"
            f"{player_reg_block}"
        )

    if mode == "shorts_studio_antigravity":
        voice_profile = (spec.get("voice_profile") or "").strip() or "系統預設"
        aspect_ratio = (spec.get("aspect_ratio") or "9:16").strip()
        resolution = (spec.get("resolution") or "1080x1920").strip()
        max_duration_sec = int(spec.get("max_duration_seconds") or 60)
        short_purpose = (spec.get("short_purpose") or "standalone").strip().lower()
        if short_purpose not in ("standalone", "lure_for_long"):
            short_purpose = "standalone"
        linked_long_project_id = (spec.get("linked_long_project_id") or "").strip()
        linked_long_video_id = (spec.get("linked_long_video_id") or "").strip()
        linked_long_video_title = (spec.get("linked_long_video_title") or "").strip()
        linked_long_video_url = (spec.get("linked_long_video_url") or "").strip()

        if short_purpose == "lure_for_long":
            target_lines = []
            if linked_long_video_title:
                target_lines.append(f"  - 目標長片標題：{linked_long_video_title}")
            if linked_long_project_id:
                target_lines.append(f"  - 目標長片專案 ID：`{linked_long_project_id}`")
            if linked_long_video_url:
                target_lines.append(f"  - 目標長片網址：{linked_long_video_url}")
            target_desc = ("\n" + "\n".join(target_lines)) if target_lines else "\n  - 目標長片：尚未指定（請於 Webapp 上傳前或完成後選擇）"
            purpose_block = (
                f"\n### 🪝 短影音定位：5 分鐘長片導流短片（`lure_for_long` — Same-Question Open Loop）\n"
                f"- **導流目標長片**：{target_desc}\n"
                f"- **嚴禁爆雷與自解鉤子（3 大反劇透導流鐵律）**：\n"
                f"  1. **頭尾同一個懸念（Same-Question Open Loop，嚴禁自解鉤子）**：短片標題與前 0–3 秒拋出的核心疑問，必須一路維持到結尾且**絕對不可在短片內揭曉答案**；嚴禁中段把標題鉤子講完、最後 5 秒才臨時硬塞另外 1–2 個新話題當導流（Topic Pivot）。\n"
                f"  2. **證據降噪原則（Credibility Cue Only，禁爆長片金句細節）**：中段最多只用 1 句「摘要級」背景或 1 段原音張力建立講者可信度，**嚴禁提前把長片最精彩的具體數字、故事細節或核心機制講光**（否則觀眾滿足感已閉環就會滑走）。\n"
                f"  3. **單一未解懸念（Withhold 1 Core Payoff Only）**：只押注 **1 個** 最讓人坐立難安的核心揭曉導流至長片，不要列清單式硬塞 2–3 個章節。\n"
                f"- **0–4 秒冷開場鐵律（Zero Textbook Date Intro & Title-Keyword Mirror）**：**嚴禁以編年教科書句式開場（如「1584年，某某帶著大軍…」）**；第一句（`0–4` 秒內）必須直接拋出衝突反差／核心疑問，並**在最初 `0–5` 秒口播中直接呼應標題核心關鍵字**（確保通過 `標題與前 15 秒期望兌現` 審查，杜絕前 2 秒滑走）。\n"
                f"- **黃金導流片長（28–38 秒｜硬上限 `<= 40` 秒）**：將腳本精煉於 **`28–38` 秒**（黃金 `30–40` 秒導流區間，**硬上限 `<= 40` 秒**；嚴禁拖長成 `45–58` 秒的編年流水帳摘要，即使規格欄寫 `{max_duration_sec}` 秒亦須優先壓在 `<= 40` 秒），前 30 秒每鏡 `3–7` 秒快節奏推進，追求高完播率與懸念張力。\n"
                f"- **無縫口播導流（Zero-Pause Spoken Bridge CTA）**：最後 5–7 秒**嚴禁**出現「總結來說」「以上就是…」等收尾語氣；須在懸念最高點直接用口播點出長片獨有的具體收穫，並同步顯示指向**左下角相關影片（Related video）**的高對比動態按鈕（`↙ ...｜點左下角看完整版`，置於底部 `420–480px` 安全區之上）。\n"
                f"- **專案設定寫入**：請於 `project.json` 的 `settings` 寫入 `\"short_purpose\": \"lure_for_long\"` 及對應的 `linked_long_project_id` / `linked_long_video_id` / `linked_long_video_title` / `linked_long_video_url`。\n"
                f"- **上傳策略**：Webapp 會自動將隱私權預設為 **`unlisted`（不公開）**，上傳完成後一鍵複製目標長片標題並開啟 YouTube Studio 編輯頁，方便綁定「相關影片」後再公開。\n"
            )
        else:
            purpose_block = (
                f"\n### 🎯 短影音定位：獨立短片（`standalone`）\n"
                f"- **片尾 CTA**：請以獨立互動結尾（例如 `👍 按讚追蹤看更多` / `💬 留言分享你的看法`），**不要**出現「點擊下方連結觀看完整長片」等導流文案。\n"
                f"- **專案設定寫入**：請於 `project.json` 的 `settings` 寫入 `\"short_purpose\": \"standalone\"`。\n"
                f"- **上傳策略**：完成後可直接以 **`public`（公開）** 一鍵發佈至 YouTube Shorts。\n"
            )

        art_style_summary, art_style_block = _resolve_ai_image_art_style(spec, project_id)
        speed_inline, speed_directive = _format_narration_speed_directive(spec, project_id)

        return (
            f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區為我製作並驗證以下 **YouTube Shorts 直式短影片**（優先使用 Antigravity 工作流程與本機現有工具）：\n\n"
            f"- **專案 ID（Project ID）**：`{project_id}`\n"
            f"- **專案模式**：YouTube Shorts 直式短影片（`{aspect_ratio}`、`{resolution}`、30fps、目標片長 ≤ `{max_duration_sec}` 秒）\n"
            f"- **影片標題**：{title}\n"
            f"- **TTS 旁白聲音**：`{voice_profile}`{speed_inline}\n"
            f"- **AI 圖像畫風（Art Style）**：{art_style_summary}\n"
            f"- **逐字稿鎖定**：`spec[\"script\"]` 內已提供定稿短片旁白腳本。**嚴禁改寫、刪減或更動任何旁白句子**；請直接依逐字稿分段呼叫指定 TTS 音色（`{voice_profile}`）合成旁白。\n"
            f"{purpose_block}"
            f"{art_style_block}\n"
            f"### 🎬 視覺與音訊規範\n"
            f"{speed_directive}"
            f"- 使用工作區 Remotion (`remotion-video/`) 與現有工具渲染 `1080×1920`（{aspect_ratio}）30fps 直式影片。\n"
            f"- **短影音節奏**：前 2 秒強鉤子破題，每 2–4 秒切換視覺重點／數據卡／動態標題或精選 B-roll。\n"
            f"- **安全區字幕**：使用大字體、高對比直式字幕，並避開 YouTube Shorts 右側互動按鈕與底部資訊列安全區。\n"
            f"- **背景配樂**：從工作區 `data/music/` 自動挑選合適環境配樂（低通濾波 `2200 Hz`、原音訪談片段配樂完全靜音（`0%`）、旁白段落維持 `>= 20 dB` 人聲餘裕並以 `1600 Hz` EQ 讓位，對白出現時自動閃避，並預先混音為單軌立體聲 `master_mix.mp3`，避免在 Windows Remotion 同時掛載多條 `<Audio>`）。\n"
            f"{dynamic_craft_block}"
            f"{mobile_block}\n\n"
            f"### ✅ 與 5 分鐘紀錄片一致的 YouTube 上傳就緒收尾流程\n"
            f"1. **建立標準專案結構**：在 `projects/{project_id}/` 建立 `project.json`（含 `project_mode: \"shorts_via_antigravity\"`、`aspect_ratio: \"9:16\"`、`short_purpose: \"{short_purpose}\"`、`outputs[\"final\"]`）。\n"
            f"2. **設計並產出高點擊率（High-CTR）縮圖／封面**：結合強對比大字鉤子與主視覺，輸出並覆寫至 `output/thumbnail.png`（務必確認修改時間 mtime 晚於 `final/{project_id}.mp4`），同步存為 `thumbnail.png` 並註冊 `project.json` 的 `outputs[\"thumbnail\"] = \"output/thumbnail.png\"`。\n"
            f"3. **執行 Webapp 同款影片品質評分機制**：呼叫 `core/video_quality_review.py`（或 `POST /api/projects/{project_id}/quality-review`）寫入 `final/quality_review.json` 與 `outputs[\"quality_review\"]`。\n"
            f"4. **完成 YouTube 上傳就緒註冊**：產出 `youtube_metadata.md`（含 `#Shorts` 標題、精簡說明與標籤），並將專案 `state` 設為 `completed`，使 Webapp 顯示「Video is now ready for upload to YouTube」以便一鍵上傳。"
            f"{title_strategy_block}"
            f"{player_reg_block}"
        )

    if mode == "explainer_video_restyle":
        project_id = str(spec.get("project_id") or "").strip()
        prev_style = str(spec.get("previous_style_id") or "").strip() or "（未指定）"
        style_id = str(spec.get("style_id") or "").strip()
        style_title = str(spec.get("style_title") or style_id).strip()
        station = str(spec.get("station") or "").strip()
        benchmark = str(spec.get("benchmark_channel") or "").strip()
        aspect = str(spec.get("aspect_ratio") or "16:9").strip()
        resolution = "1080×1920" if aspect == "9:16" else "1920×1080"
        fps = int(spec.get("fps") or 30)
        typo = spec.get("typography") or {}
        mobile_cfg = get_mobile_readability_config(spec)
        hl_px = int(typo.get("headline_font_px") or mobile_cfg["min_headline_font_px"])
        body_px = int(typo.get("body_font_px") or mobile_cfg["min_body_font_px"])
        sub_px = int(typo.get("subtitle_font_px") or mobile_cfg["min_subtitle_font_px"])

        style_meta_parts = [f"`{style_id}`（{style_title}）"]
        if station:
            style_meta_parts.append(f"分類 `{station}`")
        if benchmark:
            style_meta_parts.append(f"參考頻道 {benchmark}")

        return (
            f"請閱讀 Skill `{EXPLAINER_VIDEO_SKILL_REL}`、新視覺風格規格 `explainer-video/styles/{style_id}/STYLE.md`"
            f"（並參考 `explainer-video/styles/{style_id}/demo/index.html` 的視覺品質基準）"
            f"以及設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），針對既有 Explainer Video 專案 **`projects/{project_id}/`** "
            f"執行「**僅切換視覺風格並重新算繪（Restyle & Re-render Only）**」：\n\n"
            f"- **專案 ID**：`{project_id}`\n"
            f"- **影片標題**：{title}\n"
            f"- **視覺風格變更**：`{prev_style}` → {' · '.join(style_meta_parts)}\n"
            f"- **畫面比例與解析度**：`{aspect}`（`{resolution}`、{fps} fps）\n"
            f"- **字體大小門檻**：主標題 `>= {hl_px}px` · 內文/標籤 `>= {body_px}px` · 字幕 `>= {sub_px}px`\n\n"
            f"### 🔒 嚴格鎖定既有音訊與腳本（僅更換視覺風格）\n"
            f"{EXPLAINER_VISUAL_QA}"
            f"1. **禁止重新配音或修改逐字稿**：請直接沿用專案既有的 `projects/{project_id}/timeline.json`、`audio/voice.wav`、`audio/master_mix.wav` 與 `subtitles/subtitles.srt`（嚴禁呼叫 TTS 或改動任何旁白與時間軸）。\n"
            f"2. **撰寫 `index.html` 前先完成強制視覺隱喻評選與獨立導演審查（Mandatory Visual Metaphor Selection & Independent Visual Director Review）**：先回答 5 個核心問題，依 5 層優先序（真實情境示範 → 真實機制動畫 → 工程剖面 → 日常類比 → 抽象物理隱喻）提出 **3 組競爭方案**，以加權量表（技術正確 25%／直覺理解 20%／根因解釋 20%／因果可見 15%／實務關聯 10%／視覺吸引 10%）評分並淘汰遺漏關鍵機制的選項；執行一次獨立視覺導演批判審查後寫入 `projects/{project_id}/storyboard.json` 的 `metaphorSelection`，並通過 `node explainer-video/core/render/metaphor-check.mjs projects/{project_id}/storyboard.json --strict`，完成後再依照新風格 `explainer-video/styles/{style_id}/STYLE.md` 與 `demo/index.html` 重寫 `projects/{project_id}/index.html`。\n"
            f"3. **通過逐句雙比例 Readcheck 與兩階段先審後算 Gate（Hard Pause Before Full MP4）**：將 `beats` 傳入 `new ExplainerStage(...)`、呼叫 `stage.registerThreeScene(scene, camera)` 並為所有 3D 標籤精靈設定 `userData.readcheckText`，再執行 `node explainer-video/core/render/readcheck.mjs projects/{project_id}/index.html --aspect both --contact-sheet projects/{project_id}/storyboard/contact_sheet.png`。確認：①靜音一秒看懂、②嚴禁無端點或無標示的懸空線條／弧線／條狀物／方塊、③**波源對齊實體天線且隱藏重複天線部件**、④**近景硬體內部具真實拆機結構**、⑤2D/3D 標籤零重疊。**先輸出 `contact_sheet.png` 並暫停等待使用者確認後，再啟動全片 1080p MP4 算圖。**\n"
            f"4. **重新渲染成片與縮圖**：使用 `node explainer-video/core/render/render-video.mjs` 搭配既有的 `audio/master_mix.wav` 覆寫 `final/{project_id}.mp4` 與 `output/poster.webp`；再依新風格更新並重新渲染 `output/thumbnail.png`（確保 `mtime` 晚於 `final/{project_id}.mp4`）。\n"
            f"5. **抽幀檢視與品質評分收尾**：用 `ffmpeg` 抽幀確認新風格視覺品質，更新 `project.json`（`explainer_style: \"{style_id}\"`、`state: \"completed\"`），並執行 `core/video_quality_review.py` 完成品質驗證。"
            f"{cinematic_craft_block}"
            f"{mobile_block}"
            f"{title_strategy_block}"
            f"{retention_block}"
            f"{long_thumb_block}"
            f"{growth_conversion_block}"
            f"{player_reg_block}"
        )

    if mode == "explainer_video":
        style_id = (spec.get("style_id") or "wealth-scale-skyscraper").strip()
        style_title = (spec.get("style_title") or style_id).strip()
        station = (spec.get("station") or "").strip()
        benchmark = (spec.get("benchmark_channel") or "").strip()
        aspect = (spec.get("aspect_ratio") or "16:9").strip()
        resolution = "1080×1920" if aspect == "9:16" else "1920×1080"
        duration_sec = spec.get("duration_seconds", 30)
        fps = spec.get("fps", 30)
        language = (spec.get("language") or "Traditional Chinese").strip()

        tts_engine = (spec.get("tts_engine") or "webapp_voice_profile").strip()
        voice_profile = (spec.get("voice_profile") or "").strip()
        edge_voice = (spec.get("edge_voice") or "zh-TW-HsiaoChenNeural").strip()
        speech_rate = (spec.get("speech_rate") or "+0%").strip()
        if tts_engine == "none":
            tts_line = "無旁白（僅音樂 / Foley 音效）"
        elif tts_engine == "edge_tts":
            tts_line = f"`edge-tts` (`{edge_voice}`, 語速 `{speech_rate}` — 請使用 `explainer-video/core/audio/tts_align.py --voice {edge_voice} --rate {speech_rate}`)"
        else:
            profile_txt = voice_profile or "系統預設音色"
            tts_line = f"Webapp Voice Profile `{profile_txt}`（語速 `{speech_rate}` — 請呼叫工作區 `generators/voice_generator.py` 的 `synthesize()` 產生 `voice.wav` 並對齊字幕）"

        typo = spec.get("typography") or {}
        font_scale = float(typo.get("font_scale") or 1.25)
        hl_px = int(typo.get("headline_font_px") or 72)
        body_px = int(typo.get("body_font_px") or 36)
        sub_px = int(typo.get("subtitle_font_px") or 58)

        caption_style = (spec.get("caption_style") or "auto").strip()
        cut_transition = (spec.get("cut_transition") or "auto").strip()
        audio = spec.get("audio") or {}
        soundtrack = spec.get("soundtrack") or {}
        bgm_mode = (audio.get("bgm_mode") or soundtrack.get("bgm_mode") or audio.get("bgm_style") or "ambient_library").strip()
        bgm_track = (audio.get("bgm_track") or soundtrack.get("bgm_track") or "").strip()
        bgm_gain = audio.get("bgm_gain", soundtrack.get("bgm_volume", 0.14))
        bgm_lowpass = audio.get("bgm_lowpass_hz", soundtrack.get("bgm_lowpass_hz", 2200))
        foley_enabled = audio.get("foley_enabled", True)
        vol_pct = f"{round(float(bgm_gain) * 100)}%"
        lp_txt = f"、低通濾波 `{bgm_lowpass} Hz`" if bgm_lowpass else ""
        if bgm_mode == "none":
            bgm_desc = "無背景配樂 (`none`)"
        elif bgm_mode == "auto":
            bgm_desc = (
                f"由 Antigravity 從工作區環境配樂庫 (`data/music/`) 自動挑選合適曲目"
                f"（音量 `{vol_pct}`{lp_txt}，對白出現時自動閃避並與旁白混音至 `-14 LUFS`）"
            )
        elif bgm_mode in ("ambient_library", "webapp_ambient") or bgm_track:
            track_desc = f"`data/music/{bgm_track}`" if bgm_track else "工作區環境配樂庫預設曲目 (`data/music/`)"
            bgm_desc = f"工作區環境配樂庫 {track_desc}（音量 `{vol_pct}`{lp_txt}，與旁白預先混音至 `-14 LUFS`）"
        else:
            bgm_desc = f"程序化配樂 `{bgm_mode}`（音量 `{vol_pct}`，自動 sidechain ducking 至 `-14 LUFS`）"

        qa_mode = (spec.get("readcheck_qa") or "both").strip()
        craft_cfg = get_cinematic_craft_config(spec)
        craft_line = (
            f"\n- **3D 與動畫工藝等級**：`{craft_cfg['tier']}`（博物館級寫實雕塑模型＋程序化 PBR 凹凸紋理＋二次動態與煙硝特效）"
            if craft_cfg["enabled"]
            else f"\n- **3D 與動畫工藝等級**：`{craft_cfg['tier']}`"
        )
        accent_override = (spec.get("accent_color") or "").strip()
        outputs = spec.get("outputs") or {}
        out_items = ["1080p H.264 MP4"]
        if outputs.get("poster", True):
            out_items.append("靜態 Poster WebP")
        if outputs.get("srt", True):
            out_items.append("字幕檔 .srt")
        if outputs.get("webp", False):
            out_items.append("動態預覽 WebP")

        script_text = str(spec.get("script") or "").strip()
        lock_script = bool(spec.get("lock_script", False)) and bool(script_text)
        director_notes = str(spec.get("director_notes") or "").strip()

        style_meta_parts = [f"`{style_id}`（{style_title}）"]
        if station:
            style_meta_parts.append(f"分類 `{station}`")
        if benchmark:
            style_meta_parts.append(f"參考頻道 {benchmark}")

        extra_lines: list[str] = []
        if accent_override:
            extra_lines.append(f"- **強調色覆寫（Accent Color）**：`{accent_override}`")
        if director_notes:
            extra_lines.append(f"- **導演備註 / 視覺指示**：{director_notes}")
        if lock_script:
            extra_lines.append(
                "- **逐字稿鎖定（已定稿）**：`spec[\"script\"]` 已提供定稿旁白腳本。**嚴禁改寫、刪減或更動任何旁白句子**，請直接依腳本分段合成語音並設計對應畫面節奏。"
            )
        elif script_text:
            extra_lines.append(
                "- **主題 / 腳本草稿**：請參考 `spec[\"script\"]` 撰寫前 3.5 秒強鉤子、每 3.5–5 秒切換視覺焦點的 Explainer 旁白與分鏡。"
            )
        extra_block = ("\n" + "\n".join(extra_lines)) if extra_lines else ""

        return (
            f"請閱讀 Skill `{EXPLAINER_VIDEO_SKILL_REL}`、風格規格 `explainer-video/styles/{style_id}/STYLE.md`"
            f"（並參考 `explainer-video/styles/{style_id}/demo/index.html` 的視覺品質基準）"
            f"以及設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區使用 `explainer-video` 純程式碼 3D/Canvas 引擎製作並驗證以下影片：\n\n"
            f"- **專案 ID（Project ID）**：`{project_id}`\n"
            f"- **影片標題**：{title}\n"
            f"- **視覺風格模板**：{' · '.join(style_meta_parts)}\n"
            f"- **畫面比例與解析度**：`{aspect}`（`{resolution}`、{fps} fps）\n"
            f"- **目標片長**：`{duration_sec}` 秒\n"
            f"- **旁白語言**：{language}\n"
            f"- **TTS 配音引擎與音色**：{tts_line}\n"
            f"- **字體大小與排版設定**：縮放倍率 `{font_scale:.2f}x` · 主標題 `{hl_px}px` · 內文/標籤 `{body_px}px` · 字幕 `{sub_px}px`\n"
            f"- **字幕樣式（Caption Preset）**：`{caption_style}`\n"
            f"- **轉場特效（Cut Transition）**：`{cut_transition}`\n"
            f"- **背景音樂（BGM）**：{bgm_desc}\n"
            f"- **程序化 Foley 音效**：`{'開啟（14 種基礎 Foley ＋ 6 種寫實戰場交戰音效：war_drum_horn/cavalry_charge/musket_volley/melee_clash/arrow_barrage/army_march_rout）' if foley_enabled else '關閉'}`\n"
            f"- **Readcheck 視覺 QA Gate**：`{qa_mode}`（執行 `node core/render/readcheck.mjs` 確保文字無裁切或重疊）\n"
            f"- **輸出檔案**：{'、'.join(out_items)}"
            f"{craft_line}"
            f"{extra_block}\n\n"
            f"### 🎬 電影級多場景 3D 分鏡先審流程（Explainer Stage Studio Storyboard Gate）\n"
            f"{EXPLAINER_VISUAL_QA}"
            f"1. **強制視覺隱喻評選與獨立導演審查（寫程式前必過，參考 `explainer-video/skills/explainer-video/references/visual-metaphor-selection.md`）**：每一幕技術解說必須先回答 5 個問題（觀眾學到什麼、成因、改變什麼、能否直接展示真實機制、靜音 3 秒能否看懂），依 5 層優先序（**真實情境示範 ＞ 真實機制動畫 ＞ 工程剖面 ＞ 日常類比 ＞ 抽象物理隱喻**）提出 **3 組競爭方案**並依加權量表（技術正確 25%／直覺理解 20%／根因解釋 20%／因果可見 15%／實務關聯 10%／視覺吸引 10%）評分，淘汰遺漏關鍵機制的方案；接著進行 **獨立視覺導演批判審查（Independent Visual Director Critique）**，將結果寫入 `projects/{project_id}/storyboard.json` 各幕的 `metaphorSelection` 並通過 `node explainer-video/core/render/metaphor-check.mjs projects/{project_id}/storyboard.json --strict` 後，才開始撰寫 `index.html`。\n"
            f"2. **拒絕單一背景 + 2D 卡片**：請為每個主要章節打造**獨立的 3D 物理世界與具象硬體/原理模型**（至少 6–8 幕獨立 3D 場景，使用 `RoomEnvironment` PBR 反射、`RoundedBoxGeometry`、`MeshPhysicalMaterial` 與 3D 空間標註），避免用大片不透明 2D 文字框遮擋 3D 主體。\n"
            f"3. **3D 標籤防撞註冊、波源物理對齊與拆機質感門檻**：請將 `beats` 傳入 `new ExplainerStage(...)`、呼叫 `stage.registerThreeScene(scene, camera)`，並對所有 3D 標籤精靈設定 `userData.readcheckText`；所有抽象示意物件（封包、時槽、閘門、天線波束）都必須直接印上文字或具象因果關係，**嚴禁無端點或無標示的懸空線條／弧線／條狀物／方塊**。**所有電磁波／波束必須緊貼可見實體天線發射，並隱藏共用 GLB 模型中衝突的多餘天線部件**；畫面中超過 25% 寬度的近景硬體模型內部須具備真實拆機結構（如多葉風扇、散熱鰭片、導熱管、電池與 IC，嚴禁實心圓盤／積木）。\n"
            f"4. **兩階段先審後算（Hard Pause Before Full MP4）**：在開始耗時的全片 1080p MP4 算圖前，先輸出 `projects/{project_id}/storyboard.json`（含每幕 `sceneIndex`、`title`、`previewTime`、`camera`、`visualMetaphor`、`metaphorSelection`、`previewImage`、`status: \"draft_for_review\"`），快速擷取各幕 1920×1080 PNG 分鏡圖至 `projects/{project_id}/storyboard/`，並執行 `node explainer-video/core/render/readcheck.mjs projects/{project_id}/index.html --aspect both --contact-sheet projects/{project_id}/storyboard/contact_sheet.png --require-metaphors`。逐格完成上述 5 點視覺物理檢查後，**先呈現 `contact_sheet.png` 與關鍵預覽圖給使用者確認，經確認後才啟動全片 1080p MP4 算圖**。"
            f"{cinematic_craft_block}\n\n"
            f"### ✅ 與 Webapp 一致的完成收尾流程\n"
            f"1. **建立標準專案結構**：在 `projects/{project_id}/` 建立 `project.json`（含 `project_mode: \"explainer_video\"`、`aspect_ratio: \"{aspect}\"`、`outputs[\"final\"]`）。\n"
            f"2. **執行 Readcheck QA 與 `-14 LUFS` 混音輸出**：使用 `explainer-video/core/build-film.mjs`（若當前 Python 缺 `scipy` 可用 `core/render/render-video.mjs` + `ffmpeg` 混音並 `loudnorm=I=-14:TP=-1.5:LRA=11`）。\n"
            f"3. **抽幀檢視**：用 `ffmpeg` 截取 2–3 張關鍵 PNG 幀確認視覺品質、字體大小與字幕排版正確。\n"
            f"4. **高點擊率（High-CTR）1280×720 縮圖**：輸出至 `output/thumbnail.png`（mtime 晚於 `final/{project_id}.mp4`）並註冊 `outputs[\"thumbnail\"] = \"output/thumbnail.png\"`。\n"
            f"5. **執行品質評分並準備 YouTube 上傳**：呼叫 `core/video_quality_review.py`（或 `POST /api/projects/{project_id}/quality-review`），產出 `youtube_metadata.md`，並將專案狀態設為 `completed`（ready for YouTube upload）。"
            f"{mobile_block}"
            f"{title_strategy_block}"
            f"{retention_block}"
            f"{long_thumb_block}"
            f"{growth_conversion_block}"
            f"{player_reg_block}"
        )

    # documentary_creator / documentary_creator_antigravity / default
    duration_min = spec.get("duration_minutes", 10)
    language = spec.get("language", "Traditional Chinese")
    voice_profile = spec.get("voice_profile", "")
    presenter = spec.get("default_avatar") or "未指定"
    placement = spec.get("presenter_placement", "none")
    remotion_style = spec.get("remotion_style") or (spec.get("stage_models") or {}).get("animation") or "預設"
    art_style_summary, art_style_block = _resolve_ai_image_art_style(spec, project_id)
    speed_inline, speed_directive = _format_narration_speed_directive(spec, project_id)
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
        f"1. **設計並產出最吸睛、最高點擊率（High-CTR）的 1280×720 YouTube 縮圖**：結合高反差懸疑主標、關鍵數據與震撼主視覺，輸出並覆寫至專案 `projects/{project_id}/output/thumbnail.png`（務必確認其修改時間 mtime 晚於 `final/{project_id}.mp4`，避免 Webapp 自動重繪覆蓋），並同時存為 `thumbnail.png` 與註冊 `project.json` 的 `outputs[\"thumbnail\"] = \"output/thumbnail.png\"`。\n"
        f"2. **執行 Webapp 同款影片品質評分機制**：透過 `core/video_quality_review.py`（或 `POST /api/projects/{project_id}/quality-review`）寫入 `final/quality_review.json` 與 `outputs[\"quality_review\"]`。\n"
        "3. **完成 YouTube 上傳就緒註冊**：產出 `youtube_metadata.md`、確認新聞／研究來源 URL 已入庫，並將專案 `state` 設為 `completed`，使 Webapp 直接顯示「Video is now ready for upload to YouTube」並可透過現有 YouTube 上傳機制一鍵發佈。"
    )
    return (
        f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區為我製作並驗證以下影片專案（請優先利用 Antigravity 工作流程與本機現有工具）：\n\n"
        f"- **專案 ID（Project ID）**：`{project_id}`\n"
        f"- **影片主題**：{title}\n"
        f"- **預估片長 / 語言**：{duration_min} 分鐘 / {language}\n"
        f"- **旁白聲音**：{voice_profile}{speed_inline}\n"
        f"- **虛擬講者 / 位置**：{presenter} / {placement}\n"
        f"- **視覺 / 動畫風格**：{remotion_style}\n"
        f"- **AI 圖像畫風（Art Style）**：{art_style_summary}"
        f"{music_note}"
        f"{visual_route_block}"
        f"{script_lock_note}\n"
        f"{art_style_block}"
        f"{speed_directive}\n"
        f"{tail_note}"
        f"{dynamic_craft_block}"
        f"{mobile_block}"
        f"{title_strategy_block}"
        f"{retention_block}"
        f"{long_thumb_block}"
        f"{growth_conversion_block}"
        f"{post_render_actions}"
        f"{player_reg_block}"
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
