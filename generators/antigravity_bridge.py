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
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import ROOT
from core.logging_setup import log

SPECS_DIR = ROOT / "projects" / "specs"
DUAL_HOST_SKILL_REL = ".agents/skills/dual-host-mv-video/SKILL.md"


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
    payload = {
        "mode": mode,
        "title": title,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "spec": spec,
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
            f"請嚴格依照 `{DUAL_HOST_SKILL_REL}` 與 `{spec_ref}` 的完整參數執行下載/切片、TTS 配音、選擇性口型合成、單軌 `master_mix.mp3` 混音、1080p Remotion 渲染、靜態圖與轉場驗證，最後產出 `.mp4`、1280×720 縮圖與 `youtube_metadata.md`。"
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
            f"請依照 `{spec_ref}` 內的分鏡與配音設定，利用工作區 `generators/dual_host_remotion.py` / `api_routes/remotion_console.py` 與 `remotion-video/` 完成 TTS 合成、字幕對齊、配樂混音與 1080p 渲染驗證。"
        )

    # documentary_creator / default
    duration_min = spec.get("duration_minutes", 10)
    language = spec.get("language", "Traditional Chinese")
    voice_profile = spec.get("voice_profile", "")
    presenter = spec.get("default_avatar") or "未指定"
    placement = spec.get("presenter_placement", "none")
    remotion_style = spec.get("remotion_style") or (spec.get("stage_models") or {}).get("animation") or "預設"
    return (
        f"請閱讀設定檔 `{spec_ref}`（絕對路徑：`{abs_ref}`），在工作區為我製作並驗證以下影片專案（請優先利用 Antigravity 工作流程與本機現有工具）：\n\n"
        f"- **影片主題**：{title}\n"
        f"- **預估片長 / 語言**：{duration_min} 分鐘 / {language}\n"
        f"- **旁白聲音**：{voice_profile}\n"
        f"- **虛擬講者 / 位置**：{presenter} / {placement}\n"
        f"- **視覺 / 動畫風格**：{remotion_style}\n\n"
        f"請讀取 `{spec_ref}` 中的完整參數（包含 `author_conclusion`、`user_research`、`music_track`、`stage_models` 等），按專案結構與工作流完成研究、分鏡、配音與最終 1080p 輸出驗證。"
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
