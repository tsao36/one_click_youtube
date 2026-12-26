"""YouTube Thumbnail (縮圖) Generator with Traditional Mandarin Chinese (繁體中文) Magazine Templates.

Includes the 'editorial_chill' (潮流雜誌大字風 — Tokyo Chill Lab inspired) template:
- Top-center small kicker (頂部小標)
- Edge-to-edge ultra-heavy giant Traditional Chinese display title (主視覺超大標題)
- Mid-left 2-line callout (左側雙行副標)
- Mid-right 2-line callout (右側雙行副標)
- Analog film grain, atmospheric contrast shading, and optional foreground subject depth overlap
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import time
from pathlib import Path
from typing import Any, Optional

import random
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from core.config import ROOT

log = logging.getLogger("aivc.thumbnail")

THUMB_W = 1280
THUMB_H = 720

COLOR_PRESETS = {
    "golden_ink": {
        "label": "🌟 亮黃黑墨網點 (#FDB800 / #141210 預設)",
        "primary": "#FDB800",
        "secondary": "#FFFFFF",
        "kicker": "#141210",
    },
    "cream_emerald": {
        "label": "🌿 奶油森林綠 (#008B45 / #FAF5E4)",
        "primary": "#008B45",
        "secondary": "#0D3B26",
        "kicker": "#E2A829",
    },
    "random": {
        "label": "🎲 隨機高對比配色 (Random High-Contrast)",
        "primary": "random",
        "secondary": "random",
        "kicker": "random",
    },
    "custom": {
        "label": "🎨 自訂配色 (Custom Color)",
        "primary": "#FFE600",
        "secondary": "#FFFFFF",
        "kicker": "#FFE600",
    },
    "indie_vintage_yellow": {
        "label": "🎞️ 復古電影銘黃 (#FED631 美秀集團同款)",
        "primary": "#FED631",
        "secondary": "#FFFFFF",
        "kicker": "#FED631",
    },
    "cinema_vermilion": {
        "label": "🎬 復古電影朱紅 (#FF4215 卡司預告同款)",
        "primary": "#FF4215",
        "secondary": "#FFFFFF",
        "kicker": "#FF4215",
    },
    "dr_beauty_gold": {
        "label": "🏆 嘻哈MV黑金 (Dr. Beauty 3D Gold)",
        "primary": "#FFD000",
        "secondary": "#EA580C",
        "kicker": "#FFD000",
    },
    "neon_green": {
        "label": "潮流螢光綠 (Editorial Neon Green)",
        "primary": "#00E626",
        "secondary": "#00E626",
        "kicker": "#00E626",
    },
    "cyber_yellow": {
        "label": "百萬YTR亮黃 (High-CTR Cyber Yellow)",
        "primary": "#FFE600",
        "secondary": "#FFFFFF",
        "kicker": "#FFE600",
    },
    "electric_cyan": {
        "label": "科技電光青 (Tech Electric Cyan)",
        "primary": "#00F0FF",
        "secondary": "#00F0FF",
        "kicker": "#FFFFFF",
    },
    "crimson_pop": {
        "label": "潮流衝擊紅 (Editorial Crimson)",
        "primary": "#FF2A54",
        "secondary": "#FFE600",
        "kicker": "#FFFFFF",
    },
    "magazine_white": {
        "label": "極簡雜誌白 (Minimalist White)",
        "primary": "#FFFFFF",
        "secondary": "#00E626",
        "kicker": "#00E626",
    },
}

JAPANESE_BANNER_TEMPLATES = {
    "japanese_lifestyle": {
        "id": "japanese_lifestyle", "name": "日系留白生活誌",
        "description": "Warm white editorial frame, wide landscape photo, large headline in a white masthead.",
    },
    "japanese_portrait": {
        "id": "japanese_portrait", "name": "日系清透人像",
        "description": "Powder-blue copy panel on the left, full-height portrait on the right, airy spacing.",
    },
    "japanese_product": {
        "id": "japanese_product", "name": "日系極簡商品",
        "description": "Centered product photo in a rounded landscape card, cream background and a short centered headline.",
    },
    "japanese_retro": {
        "id": "japanese_retro", "name": "日系昭和復古直排",
        "description": "Warm parchment, vertical Traditional Chinese display title on the left, framed photo on the right.",
    },
    "japanese_promo": {
        "id": "japanese_promo", "name": "日系撞色促銷",
        "description": "Bold red diagonal panel, oversized high-contrast headline, big photo on the left and a small round badge.",
    },
}

DUAL_DEFAULT_THUMBNAIL_STYLES: tuple[str, ...] = (
    "yellow_ink_graphic",
    "cream_emerald_editorial",
)

TEMPLATES = {
    "yellow_ink_graphic": {
        "id": "yellow_ink_graphic",
        "name": "亮黃黑墨網點風 (Golden Yellow & Jet Ink — 預設)",
        "description": "亮黃底色、黑墨粗框與右上折角、左側網點圓章主視覺、對話框小標與黑白高對比大字（手機 168×94 極致清晰）",
    },
    "cream_emerald_editorial": {
        "id": "cream_emerald_editorial",
        "name": "奶油紙紋森林綠 (Cream Parchment & Emerald)",
        "description": "暖奶油紙紋底、赭金屋頂邊框與小旗、森林綠大字配赭金立體陰影、折疊綠緞帶副標與右側圓形主視覺",
    },
    "editorial_chill": {
        "id": "editorial_chill",
        "name": "潮流雜誌大字風 (Editorial Chill Lab)",
        "description": "頂部實驗室小標 ＋ 滿版超粗主標題 ＋ 左右對稱雙行副標（參考 TOKYO CHILL LAB 風格，全繁體中文化）",
    },
    "cinematic_cast": {
        "id": "cinematic_cast",
        "name": "電影雙側全明星卡司風 (Cinematic Ensemble Cast — 台灣電影同款)",
        "description": "左右對稱滿版電影全明星主演名單 ＋ 復古朱紅特粗宋體 ＋ 兩端等寬對齊（參考許光漢、舒華、桂綸鎂電影預告同款視覺）",
    },
    "indie_mv_film": {
        "id": "indie_mv_film",
        "name": "獨立樂團電影字卡風 (Indie MV Film — 美秀集團同款)",
        "description": "滿版復古長身宋體 ＋ 寬字距襯線英文副標 (DREAMERS) ＋ 底部對稱三欄電影MV主創名單",
    },
    "hiphop_mv_3d": {
        "id": "hiphop_mv_3d",
        "name": "嘻哈MV 3D立體字卡風 (Dr. Beauty 3D 範例同款)",
        "description": "斜切 3D 浮雕大字 ＋ 頂部英文小標 ＋ 左右次標／Feat 陣容 ＋ 底部電影演職員名單 (Billing Block) ＋ 右下角圓形人像焦點徽章",
    },
    "cinema_impact": {
        "id": "cinema_impact",
        "name": "台灣知識型大字風 (Cinema Impact Hook)",
        "description": "左上主題標籤 ＋ 底部雙層超粗撞色大標題 ＋ 重點副標橫條",
    },
    "minimal_poster": {
        "id": "minimal_poster",
        "name": "電影海報極簡風 (Poster Center Hook)",
        "description": "置中巨型視覺主標 ＋ 上下對稱副標與電影暗角質感",
    },
    "youtube_editorial": {
        "id": "youtube_editorial",
        "name": "YouTube 編輯白紅標題風 (YouTube Editorial)",
        "description": "左下角白紅高對比人物／觀點大標 ＋ 細英文字眉標 ＋ 右下角片長角標",
    },
    "documentary_split": {
        "id": "documentary_split",
        "name": "紀錄片雙側衝擊風 (Documentary Split)",
        "description": "紅色刷痕主標、白色大標與黃色副標，適合人物分列兩側的背景",
    },
    "premium_product": {
        "id": "premium_product",
        "name": "深色精品產品風 (Premium Product)",
        "description": "暗色漸層底、白色品牌眉標、金色產品標題與紅色副標帶",
    },
    "japanese_editorial": {
        "id": "japanese_editorial",
        "name": "日本風格",
        "description": "亮黃放射線、網點、圓形主視覺與白邊特粗標題，搭配桃紅字幕帶",
    },
    **JAPANESE_BANNER_TEMPLATES,
    "bottom_bar": {
        "id": "bottom_bar",
        "name": "全幅底部色塊標題風 (Bottom Bar)",
        "description": "保留滿版主視覺，底部黑紅雙色塊呈現粗體標題",
    },
}


FONTS_DIR = ROOT / "data" / "fonts"

FONT_FILES = {
    "open_huninn": FONTS_DIR / "jf-openhuninn-2.1.ttf",
    "jf-openhuninn-2.1": FONTS_DIR / "jf-openhuninn-2.1.ttf",
    "iansui": FONTS_DIR / "Iansui-Regular.ttf",
    "lxgw_wenkai_tc": FONTS_DIR / "LXGWWenKaiTC-Medium.ttf",
    "kose_font": FONTS_DIR / "Xiaolai-Regular.ttf",
    "xiaolai": FONTS_DIR / "Xiaolai-Regular.ttf",
    "genyo_min": FONTS_DIR / "GenYoMin2TW-B.otf",
    "noto_serif_tc": FONTS_DIR / "NotoSerifTC-Regular.ttf",
    "jhenghei": Path(r"C:\Windows\Fonts\msjhbd.ttc"),
}

FONT_REGULAR_FILES = {
    "lxgw_wenkai_tc": FONTS_DIR / "LXGWWenKaiTC-Regular.ttf",
    "genyo_min": FONTS_DIR / "GenYoMin2TW-R.otf",
    "jhenghei": Path(r"C:\Windows\Fonts\msjh.ttc"),
}

FONT_PRESETS = [
    {"id": "jf-openhuninn-2.1", "name": "jf open 粉圓 (Open Huninn)", "desc": "YouTube 必備爆款圓體 · 圓潤粗壯吸睛"},
    {"id": "iansui", "name": "芫荽 (Iansui)", "desc": "日系硬筆文青楷體 · 清選典雅質感"},
    {"id": "lxgw_wenkai_tc", "name": "霞鶩文楷 TC (LXGW WenKai TC)", "desc": "文藝教科書楷體 · 清秀舒適自然"},
    {"id": "kose_font", "name": "小瀨字體 (Xiaolai / 瀨戶字體)", "desc": "可愛手繪馬克筆風 · 活潑趣味生動"},
    {"id": "genyo_min", "name": "源樣明體 (GenYoMin TW)", "desc": "復古印刷傳統明體 · 歷史深度沉穩"},
    {"id": "noto_serif_tc", "name": "思源宋體 (Noto Serif TC)", "desc": "高端襯線經典宋體 · 大氣權威厚重"},
    {"id": "jhenghei", "name": "微軟正黑體 (Microsoft JhengHei UI)", "desc": "經典現代無襯線黑體 · 俐落乾淨標準"},
]

DEFAULT_THUMBNAIL_CONFIG: dict[str, Any] = {
    "template": "yellow_ink_graphic",
    "color_preset": "golden_ink",
    "primary_color": "#FDB800",
    "secondary_color": "#FFFFFF",
    "title_backdrop_opacity": 50,
    "subtext_backdrop_opacity": 60,
    "kicker_color": "#141210",
    "font_family": "jf-openhuninn-2.1",
    "font_weight": "bold",
    "bg_source": "auto",
    "subject_overlap": False,
    "overlap_strength": 0.78,
    "title_scale": 1.0,
    "darken": 0.18,
    "grain": 0.020,
    "show_avatar_badge": True,
    "use_llm_copy": True,
    "default_top_kicker": "",
}

def generate_ai_thumbnail_candidates(project, provider_name: str, count: int = 3, *, template: str | None = None) -> list[dict[str, Any]]:
    """Generate independent 16:9 thumbnail candidates from the video's own content."""
    from providers.images import ImageRequest, get_image_provider

    topic = (getattr(project.data, "title", None) or getattr(project.data, "topic", None) or project.id).strip()
    scenes = project.active_scenes()
    content = "\n".join(f"Scene {s.scene_id}: {(s.narration or s.visual_description or '')[:260]}" for s in scenes[:12])
    if not content:
        script_file = project.path("script", "script.txt")
        if script_file.exists():
            content = script_file.read_text(encoding="utf-8", errors="ignore").strip()[:1600]
    if not content and topic:
        content = f"Topic: {topic}"
    if not content:
        raise ValueError("影片目前沒有可用的場景旁白內容，無法製作內容相關縮圖")
    if template == "japanese_editorial":
        composition = (
            "Create a finished Japanese variety-show thumbnail, landscape 16:9. Use a sunny yellow "
            "field with orange manga rays, clusters of black halftone dots and a large central photo "
            "of the video subject inside a heavy ink circle. Break a short Traditional Chinese hook "
            "into two oversized, slightly tilted black captions outlined in white, overlapping opposite "
            "edges of the circle. Set a concise supporting phrase on a hot-pink bottom strap."
        )
    elif template in JAPANESE_BANNER_TEMPLATES:
        composition = JAPANESE_BANNER_TEMPLATES[template]["description"]
    else:
        composition = (
            "Create a compelling cinematic documentary composition, landscape 16:9, clear focal "
            "subject, strong contrast, and clean space for overlay text."
        )
    prompt = (
        f"YouTube thumbnail for the video titled「{topic}」. Use ONLY the people, subjects, places, events and ideas "
        f"described in the video content below; do not invent unrelated characters. {composition} "
        "All visible text must be Traditional Chinese used in Taiwan (繁體中文), based on the video content. "
        "Do not use Simplified Chinese, English filler text, gibberish, watermarks, or logos.\nVideo content:\n" + content
    )
    provider = get_image_provider(provider_name, project.settings)
    available, reason = provider.available()
    if not available:
        raise RuntimeError(f"{provider_name} 不可用：{reason}")
    out_dir = project.path("output", "thumbnails")
    out_dir.mkdir(parents=True, exist_ok=True)
    candidates = []
    variation = "vary the crop and caption angles, keeping the yellow and pink palette" if template == "japanese_editorial" else "use a distinct composition and color mood"
    for idx in range(1, max(1, min(count, 3)) + 1):
        output = out_dir / f"ai_thumbnail_{idx}.png"
        req = ImageRequest(
            prompt=f"{prompt}\nThis is candidate {idx}; {variation}.",
            negative="simplified Chinese, unrelated people, unrelated subjects, illegible text, English words, watermark, logo, duplicate faces",
            seed=int(time.time() * 1000) + idx, width=1280, height=720, output=output,
            extra={"description": topic},
        )
        metadata = provider.generate(req)
        candidates.append({"index": idx, "path": project.rel(output), "url": f"/media/{project.id}/{project.rel(output)}?t={int(time.time() * 1000)}", "provider": metadata.get("provider", provider_name), "prompt": req.prompt})
    return candidates


def get_default_thumbnail_config() -> dict[str, Any]:
    """Return global default thumbnail configuration from settings.yaml merged with built-in defaults."""
    from core.config import load_settings
    cfg = dict(DEFAULT_THUMBNAIL_CONFIG)
    saved = load_settings().get("thumbnail") or {}
    if isinstance(saved, dict):
        for k, v in saved.items():
            if v is not None:
                cfg[k] = v
    return cfg



def _resolve_font_file(font_family: str | None = None, weight: str = "bold") -> Path | None:
    fam = (font_family or "").lower().strip()
    target_path = None
    if fam:
        for k, p in FONT_FILES.items():
            if k == fam or k in fam:
                if (weight == "regular" or weight == "light") and k in FONT_REGULAR_FILES:
                    target_path = FONT_REGULAR_FILES[k]
                else:
                    target_path = p
                break
    if target_path and target_path.exists():
        return target_path

    # Default to open_huninn if available
    huninn = FONTS_DIR / "jf-openhuninn-2.1.ttf"
    if huninn.exists():
        return huninn
    return None


def _find_zh_font(size: int, weight: str = "bold", font_family: str | None = None) -> ImageFont.FreeTypeFont:
    """Load Traditional Chinese font matching requested family and weight."""
    fpath = _resolve_font_file(font_family, weight=weight)
    if fpath and fpath.exists():
        try:
            return ImageFont.truetype(str(fpath), size=size)
        except Exception:
            pass

    # Windows fallback
    w = (weight or "bold").lower()
    if w == "light":
        candidates = [
            r"C:\Windows\Fonts\msjhl.ttc",
            r"C:\Windows\Fonts\msjh.ttc",
        ]
    elif w == "regular":
        candidates = [
            r"C:\Windows\Fonts\msjh.ttc",
            r"C:\Windows\Fonts\msjhbd.ttc",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\msjhbd.ttc",
            r"C:\Windows\Fonts\msjh.ttc",
        ]
    candidates.extend([
        r"C:\Windows\Fonts\mingliub.ttc",
        r"C:\Windows\Fonts\kaiu.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ])
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size, index=0)
            except Exception:
                try:
                    return ImageFont.truetype(path, size=size)
                except Exception:
                    continue
    return ImageFont.load_default()


def _find_zh_bold_font(size: int, font_family: str | None = None) -> ImageFont.FreeTypeFont:
    """Load the boldest Traditional Chinese font available matching requested family."""
    return _find_zh_font(size, weight="bold", font_family=font_family)


def _hex_to_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = (hex_str or "#00E626").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (0, 230, 38, alpha)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


HIGH_CTR_PALETTES = [
    {
        "name": "潮流螢光綠 (Neon Green)",
        "primary": "#00E626",
        "secondary": "#00E626",
        "kicker": "#00E626",
    },
    {
        "name": "百萬YTR亮黃 (Cyber Yellow)",
        "primary": "#FFE600",
        "secondary": "#FFFFFF",
        "kicker": "#FFE600",
    },
    {
        "name": "科技電光青 (Electric Cyan)",
        "primary": "#00F0FF",
        "secondary": "#00F0FF",
        "kicker": "#FFFFFF",
    },
    {
        "name": "雷射檸檬黃 (Laser Lemon)",
        "primary": "#FFF01F",
        "secondary": "#00F0FF",
        "kicker": "#FFF01F",
    },
    {
        "name": "極簡鑽石白 (Diamond White)",
        "primary": "#FFFFFF",
        "secondary": "#00E626",
        "kicker": "#00E626",
    },
    {
        "name": "潮流衝擊紅 (Editorial Crimson)",
        "primary": "#FF2A54",
        "secondary": "#FFE600",
        "kicker": "#FFFFFF",
    },
    {
        "name": "烈焰高燃橘 (Blaze Tangerine)",
        "primary": "#FF6D00",
        "secondary": "#FFFFFF",
        "kicker": "#FFE600",
    },
    {
        "name": "電光水藍 (Bright Aqua Flare)",
        "primary": "#00FFCC",
        "secondary": "#FF4D6D",
        "kicker": "#FFFFFF",
    },
    {
        "name": "衝擊超紫 (Electric Violet)",
        "primary": "#B026FF",
        "secondary": "#00F0FF",
        "kicker": "#FFFFFF",
    },
    {
        "name": "落日暖金 (Sunset Gold)",
        "primary": "#FFB800",
        "secondary": "#FFFFFF",
        "kicker": "#FFB800",
    },
    {
        "name": "螢光亮粉 (Hyper Pink)",
        "primary": "#FF1493",
        "secondary": "#00FF66",
        "kicker": "#FFFFFF",
    },
    {
        "name": "活力珊瑚紅 (Vivid Coral)",
        "primary": "#FF5252",
        "secondary": "#FFE600",
        "kicker": "#FFFFFF",
    },
    {
        "name": "春日翠綠 (Spring Emerald Mint)",
        "primary": "#10F07A",
        "secondary": "#FFD700",
        "kicker": "#FFFFFF",
    },
    {
        "name": "帝王熾金 (Radiant Royal Gold)",
        "primary": "#FFD700",
        "secondary": "#FFFFFF",
        "kicker": "#FFD700",
    },
    {
        "name": "純粹琥珀 (Pure Amber Glow)",
        "primary": "#FF9100",
        "secondary": "#00E626",
        "kicker": "#FFFFFF",
    },
    # Deep / Dark tones for bright / light backgrounds
    {
        "name": "極夜曜石黑 (Midnight Obsidian)",
        "primary": "#0B0F19",
        "secondary": "#1E293B",
        "kicker": "#0F172A",
    },
    {
        "name": "深海海軍藍 (Deep Navy Slate)",
        "primary": "#0A192F",
        "secondary": "#1E3A8A",
        "kicker": "#0F172A",
    },
    {
        "name": "絲絨深緋紅 (Deep Velvet Crimson)",
        "primary": "#6B071A",
        "secondary": "#991B1B",
        "kicker": "#450A0A",
    },
    {
        "name": "冷冽深墨綠 (Deep Forest Emerald)",
        "primary": "#064E3B",
        "secondary": "#065F46",
        "kicker": "#022C22",
    },
    {
        "name": "典雅深皇紫 (Deep Royal Purple)",
        "primary": "#3B0764",
        "secondary": "#581C87",
        "kicker": "#2E1065",
    },
]


def _srgb_channel_to_linear(c_byte: float) -> float:
    c = max(0.0, min(255.0, float(c_byte))) / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _calc_relative_luminance(color: tuple[int, int, int] | str) -> float:
    """Calculate WCAG 2.1 relative luminance for an RGB tuple or hex string."""
    if isinstance(color, str):
        rgba = _hex_to_rgba(color)
        rgb = rgba[:3]
    else:
        rgb = color[:3]
    r = _srgb_channel_to_linear(rgb[0])
    g = _srgb_channel_to_linear(rgb[1])
    b = _srgb_channel_to_linear(rgb[2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _calc_contrast_ratio(c1: tuple[int, int, int] | str, c2: tuple[int, int, int] | str) -> float:
    """Calculate WCAG contrast ratio (1.0:1 to 21.0:1) between two colors."""
    l1 = _calc_relative_luminance(c1)
    l2 = _calc_relative_luminance(c2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def sample_background_text_region(
    bg_image: Image.Image,
    template_id: str = "editorial_chill",
) -> tuple[tuple[int, int, int], float]:
    """Sample the region of the background image where text will be drawn to get average color and luminance."""
    w, h = bg_image.size
    if template_id == "cinema_impact":
        box = (int(w * 0.03), int(h * 0.55), int(w * 0.97), int(h * 0.95))
    elif template_id == "minimal_poster":
        box = (int(w * 0.05), int(h * 0.25), int(w * 0.95), int(h * 0.75))
    elif template_id in ("hiphop_mv_3d", "indie_mv_film"):
        box = (int(w * 0.03), int(h * 0.05), int(w * 0.97), int(h * 0.65))
    elif template_id == "cinematic_cast":
        box = (int(w * 0.02), int(h * 0.06), int(w * 0.32), int(h * 0.94))
    else:
        # editorial_chill: headline is in upper half
        box = (int(w * 0.02), int(h * 0.05), int(w * 0.98), int(h * 0.50))

    try:
        cropped = bg_image.crop(box).convert("RGB")
        sample = cropped.resize((48, 27), Image.Resampling.BILINEAR)
        if hasattr(sample, "get_flattened_data"):
            pixels = [tuple(p[:3]) for p in sample.get_flattened_data()]
        else:
            pixels = list(sample.getdata())
        n = max(1, len(pixels))
        avg_r = int(sum(p[0] for p in pixels) / n)
        avg_g = int(sum(p[1] for p in pixels) / n)
        avg_b = int(sum(p[2] for p in pixels) / n)
        avg_rgb = (avg_r, avg_g, avg_b)
        avg_lum = _calc_relative_luminance(avg_rgb)
        return avg_rgb, avg_lum
    except Exception as ex:
        log.warning("Background region sampling error, fallback: %s", ex)
        return (28, 34, 42), 0.02


def check_text_contrast(
    text_color: str | tuple[int, int, int],
    bg_image: Image.Image,
    template_id: str = "editorial_chill",
    min_contrast: float = 4.5,
) -> dict[str, Any]:
    """Evaluate contrast ratio between text color and background image region."""
    avg_bg_rgb, bg_lum = sample_background_text_region(bg_image, template_id)
    cr = _calc_contrast_ratio(text_color, avg_bg_rgb)
    text_lum = _calc_relative_luminance(text_color)
    is_enough = cr >= min_contrast
    rating = "AAA" if cr >= 7.0 else ("AA" if cr >= 4.5 else ("Large-AA" if cr >= 3.0 else "Fail"))
    return {
        "contrast_ratio": round(cr, 2),
        "is_enough": is_enough,
        "rating": rating,
        "min_contrast": min_contrast,
        "bg_luminance": round(bg_lum, 3),
        "text_luminance": round(text_lum, 3),
        "avg_bg_rgb": avg_bg_rgb,
    }


def select_random_high_contrast_colors(
    bg_image: Image.Image,
    template_id: str = "editorial_chill",
    min_contrast: float = 4.5,
) -> dict[str, Any]:
    """Randomly select text colors guaranteed to have sufficient contrast (>= min_contrast) with the background image."""
    avg_bg_rgb, bg_lum = sample_background_text_region(bg_image, template_id)

    # Shuffle palette pool
    pool = list(HIGH_CTR_PALETTES)
    random.shuffle(pool)

    # Filter palettes that pass contrast test against background
    qualifying = []
    for pal in pool:
        cr = _calc_contrast_ratio(pal["primary"], avg_bg_rgb)
        if cr >= min_contrast:
            qualifying.append((pal, cr))

    if qualifying:
        chosen_pal, chosen_cr = random.choice(qualifying)
        sec = chosen_pal["secondary"]
        # Verify secondary color contrast as well
        if _calc_contrast_ratio(sec, avg_bg_rgb) < 3.2:
            sec = chosen_pal["primary"]
        kicker = chosen_pal["kicker"]
        if _calc_contrast_ratio(kicker, avg_bg_rgb) < 3.2:
            kicker = chosen_pal["primary"]
        return {
            "name": chosen_pal["name"],
            "primary_color": chosen_pal["primary"],
            "secondary_color": sec,
            "kicker_color": kicker,
            "contrast_ratio": round(chosen_cr, 2),
            "is_enough": True,
            "rating": "AAA" if chosen_cr >= 7.0 else "AA",
            "bg_luminance": round(bg_lum, 3),
        }

    # If no curated palette reached min_contrast (e.g. medium gray background):
    # Fallback to maximum contrast option
    if bg_lum <= 0.45:
        max_color = "#FFFFFF"
        name = "極簡鑽石白 (Diamond White — 強化對比)"
        sec = "#FFE600"
    else:
        max_color = "#0B0F19"
        name = "極夜曜石黑 (Midnight Obsidian — 強化對比)"
        sec = "#1E293B"

    cr = _calc_contrast_ratio(max_color, avg_bg_rgb)
    return {
        "name": name,
        "primary_color": max_color,
        "secondary_color": sec,
        "kicker_color": max_color,
        "contrast_ratio": round(cr, 2),
        "is_enough": cr >= 3.0,
        "rating": "AAA" if cr >= 7.0 else ("AA" if cr >= 4.5 else "Large-AA"),
        "bg_luminance": round(bg_lum, 3),
    }


def _cover_resize(img: Image.Image, target_w: int = THUMB_W, target_h: int = THUMB_H) -> Image.Image:
    """Resize and center-crop an image to fill (target_w, target_h) without distortion."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    src_w, src_h = img.size
    if src_w == 0 or src_h == 0:
        return Image.new("RGB", (target_w, target_h), (24, 28, 32))
    scale = max(target_w / src_w, target_h / src_h)
    new_w = max(target_w, int(round(src_w * scale)))
    new_h = max(target_h, int(round(src_h * scale)))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = max(0, (new_w - target_w) // 2)
    top = max(0, (new_h - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def _apply_editorial_film_look(
    img: Image.Image,
    darken: float = 0.18,
    grain_amount: float = 0.030,
) -> Image.Image:
    """Apply subtle film contrast, smooth vignette for neon text legibility, and analog film grain using pure PIL."""
    base = img.convert("RGB")
    w, h = base.size
    base = ImageEnhance.Contrast(base).enhance(1.08)
    base = ImageEnhance.Color(base).enhance(0.96)
    if darken > 0:
        base = ImageEnhance.Brightness(base).enhance(max(0.50, 1.0 - darken * 0.45))

    # Smooth top-to-bottom atmospheric gradient (no hard horizontal seams)
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shade)
    top_limit = int(h * 0.55)
    max_top_alpha = int(min(150, (0.18 + darken * 0.40) * 255))
    for y in range(top_limit):
        t = 1.0 - (y / max(1, top_limit))
        a = int(max_top_alpha * (t ** 1.6))
        s_draw.line([(0, y), (w, y)], fill=(6, 10, 14, a))

    rgba = base.convert("RGBA")
    rgba.alpha_composite(shade)
    out = rgba.convert("RGB")

    # Fine analog film grain (fast downsampled noise upscaled with bilinear)
    if grain_amount > 0.005:
        gw, gh = w // 2, h // 2
        rng = random.Random(42)
        amp = int(grain_amount * 180)
        noise_bytes = bytes(max(0, min(255, 128 + rng.randint(-amp, amp))) for _ in range(gw * gh))
        noise_l = Image.frombytes("L", (gw, gh), noise_bytes).resize((w, h), Image.Resampling.BILINEAR)
        noise_rgb = Image.merge("RGB", (noise_l, noise_l, noise_l))
        out = ImageChops.overlay(out, noise_rgb)
        out = Image.blend(rgba.convert("RGB"), out, 0.24)

    return out


def _draw_text_backplate(
    canvas: Image.Image,
    bounds: tuple[int, int, int, int],
    opacity: int,
    padding: tuple[int, int] = (16, 10),
    radius: int = 12,
    fill_rgb: tuple[int, int, int] = (8, 12, 18),
) -> None:
    opacity = max(0, min(100, int(opacity)))
    if opacity <= 0:
        return
    pad_x, pad_y = padding
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        (bounds[0] - pad_x, bounds[1] - pad_y, bounds[2] + pad_x, bounds[3] + pad_y),
        radius=radius,
        fill=(fill_rgb[0], fill_rgb[1], fill_rgb[2], int(255 * opacity / 100)),
    )
    canvas.alpha_composite(layer)


def _draw_tracked_text(
    canvas: Image.Image,
    text: str,
    y: int,
    font: ImageFont.FreeTypeFont,
    fill_rgba: tuple[int, int, int, int],
    align: str = "center",
    x_left: int = 36,
    x_right: int = THUMB_W - 36,
    tracking: int = 0,
    stroke_width: int = 0,
    shadow_alpha: int = 160,
    shadow_offset: tuple[int, int] = (0, 4),
    fit_full_width: bool = False,
    backdrop_opacity: int = 0,
    outline_width: int = 0,
    outline_rgba: tuple[int, int, int, int] = (8, 12, 20, 255),
) -> None:
    """Draw Traditional Chinese / mixed text with custom tracking, crisp stroke/outline, and soft shadow."""
    text = (text or "").strip()
    if not text:
        return

    chars = list(text)
    dummy_draw = ImageDraw.Draw(canvas)
    effective_sw = max(stroke_width, outline_width)

    char_widths: list[int] = []
    for ch in chars:
        bbox = dummy_draw.textbbox((0, 0), ch, font=font, stroke_width=effective_sw)
        char_widths.append(max(1, bbox[2] - bbox[0]))

    avail_w = max(100, x_right - x_left)
    if fit_full_width and len(chars) > 1:
        total_char_w = sum(char_widths)
        tracking = int((avail_w - total_char_w) / (len(chars) - 1))
        tracking = max(-18, min(90, tracking))
    elif not fit_full_width and len(chars) > 1 and tracking > -8:
        total_char_w = sum(char_widths)
        if total_char_w + tracking * (len(chars) - 1) > avail_w:
            tracking = max(-8, int((avail_w - total_char_w) / (len(chars) - 1)))

    total_w = sum(char_widths) + tracking * max(0, len(chars) - 1)
    if align == "center":
        start_x = x_left + (avail_w - total_w) // 2
    elif align == "right":
        start_x = x_right - total_w
    else:
        start_x = x_left

    if backdrop_opacity > 0:
        probe = dummy_draw.textbbox((0, 0), "測試Ay", font=font, stroke_width=effective_sw)
        backplate_rgb = (8, 12, 18) if _calc_relative_luminance(fill_rgba[:3]) >= 0.35 else (245, 248, 252)
        _draw_text_backplate(
            canvas,
            (start_x, y + probe[1], start_x + total_w, y + probe[3]),
            backdrop_opacity,
            padding=(16, 10),
            radius=12,
            fill_rgb=backplate_rgb,
        )

    # Render soft ambient drop shadow + crisp dark outline for readability over any photo
    if shadow_alpha > 0:
        shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(shadow_layer)
        cx = start_x
        sx, sy = shadow_offset
        for ch, cw in zip(chars, char_widths):
            s_draw.text(
                (cx + sx, y + sy),
                ch,
                font=font,
                fill=(0, 0, 0, shadow_alpha),
                stroke_width=effective_sw,
                stroke_fill=(0, 0, 0, shadow_alpha),
            )
            cx += cw + tracking
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=5))
        canvas.alpha_composite(shadow_layer)

    # Render crisp foreground glyph layer
    txt_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(txt_layer)
    cx = start_x
    if outline_width > 0:
        fg_stroke_w = outline_width
        fg_stroke_fill = outline_rgba
    else:
        fg_stroke_w = stroke_width
        fg_stroke_fill = fill_rgba
    for ch, cw in zip(chars, char_widths):
        t_draw.text(
            (cx, y),
            ch,
            font=font,
            fill=fill_rgba,
            stroke_width=fg_stroke_w,
            stroke_fill=fg_stroke_fill,
        )
        cx += cw + tracking
    canvas.alpha_composite(txt_layer)


def _apply_subject_depth_overlap(
    canvas: Image.Image,
    bg_clean: Image.Image,
    strength: float = 0.85,
) -> None:
    """Create the signature magazine-cover depth effect where a central portrait subject's head
    partially overlaps the lower edge of the giant headline (like the TOKYO CHILL LAB reference).
    """
    if strength <= 0.01:
        return
    try:
        w, h = bg_clean.size
        gray = bg_clean.convert("L")
        edges = gray.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(radius=8))
        edges = ImageEnhance.Contrast(edges).enhance(2.8)

        dome = Image.new("L", (w, h), 0)
        d_draw = ImageDraw.Draw(dome)
        cx, cy = w // 2, int(h * 0.34)
        rx, ry = int(w * 0.14), int(h * 0.09)
        d_draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=int(210 * min(1.0, strength)))
        dome = dome.filter(ImageFilter.GaussianBlur(radius=22))

        mask = ImageChops.multiply(dome, ImageEnhance.Brightness(edges).enhance(1.8))
        mask = mask.filter(ImageFilter.GaussianBlur(radius=6))

        fg_rgba = bg_clean.convert("RGBA")
        fg_rgba.putalpha(mask)
        canvas.alpha_composite(fg_rgba)
    except Exception as ex:
        log.debug("Subject depth overlap skipped: %s", ex)


def _fit_single_line_font(
    text: str,
    max_width: int,
    max_size: int,
    min_size: int = 24,
    *,
    font_family: str | None = "jf-openhuninn-2.1",
    weight: str = "bold",
    stroke_width: int = 0,
) -> ImageFont.FreeTypeFont:
    """Return the largest font size <= max_size that fits text within max_width."""
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    sz = max(min_size, max_size)
    while sz > min_size:
        f = _find_zh_font(sz, weight=weight, font_family=font_family)
        bb = probe.textbbox((0, 0), text, font=f, stroke_width=stroke_width)
        if (bb[2] - bb[0]) <= max_width:
            return f
        sz -= 2
    return _find_zh_font(min_size, weight=weight, font_family=font_family)


def _crop_circular_badge_photo(img: Image.Image, diameter: int) -> Image.Image:
    """Create a vibrant circular crop of the source image for graphic thumbnail badges."""
    src = ImageOps.fit(img.convert("RGB"), (diameter, diameter), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
    src = ImageEnhance.Contrast(src).enhance(1.06)
    src = ImageEnhance.Color(src).enhance(1.12)
    mask_2x = Image.new("L", (diameter * 2, diameter * 2), 0)
    ImageDraw.Draw(mask_2x).ellipse((0, 0, diameter * 2 - 1, diameter * 2 - 1), fill=255)
    mask = mask_2x.resize((diameter, diameter), Image.Resampling.LANCZOS)
    rgba = src.convert("RGBA")
    rgba.putalpha(mask)
    return rgba


def _render_yellow_ink_graphic(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
) -> None:
    """Render Default Style 2: 'yellow_ink_graphic' (亮黃黑墨網點風 — mobile 168x94 high-contrast default)."""
    bg_yellow = "#FDB800"
    bg_center = "#FFC61A"
    ink = "#141210"
    white = "#FFFFFF"
    font_family = config.get("font_family") or "jf-openhuninn-2.1"
    font_weight = config.get("font_weight") or "bold"
    title_scale = max(0.75, min(1.25, float(config.get("title_scale", 1.0))))

    # 1. Golden-amber background + smooth 2x supersampled editorial frame & halftone badge
    ss = 2
    W2, H2 = THUMB_W * ss, THUMB_H * ss
    base = Image.new("RGBA", (W2, H2), bg_yellow)
    bd = ImageDraw.Draw(base)
    cx_bg, cy_bg = W2 // 2, int(H2 * 0.48)
    for step in range(28, 0, -1):
        t = step / 28.0
        rx, ry = int(W2 * 0.62 * t), int(H2 * 0.68 * t)
        c_r = int(253 + (255 - 253) * (1.0 - t))
        c_g = int(184 + (206 - 184) * (1.0 - t))
        c_b = int(0 + (34 - 0) * (1.0 - t))
        bd.ellipse([cx_bg - rx, cy_bg - ry, cx_bg + rx, cy_bg + ry], fill=(c_r, c_g, c_b, 255))

    # Left halftone sunburst badge with smooth rounded ink ticks
    bx, by = 298 * ss, 378 * ss
    badge_r = 196 * ss
    tick_w = 14 * ss
    cap_r = tick_w // 2
    for i in range(8):
        angle = (i / 8.0) * math.pi * 2.0 + math.pi / 8.0
        x1 = bx + math.cos(angle) * (222 * ss)
        y1 = by + math.sin(angle) * (222 * ss)
        x2 = bx + math.cos(angle) * (242 * ss)
        y2 = by + math.sin(angle) * (242 * ss)
        bd.line([(x1, y1), (x2, y2)], fill=ink, width=tick_w)
        bd.ellipse([x1 - cap_r, y1 - cap_r, x1 + cap_r, y1 + cap_r], fill=ink)
        bd.ellipse([x2 - cap_r, y2 - cap_r, x2 + cap_r, y2 + cap_r], fill=ink)

    # Outer ink ring & dotted halftone field
    bd.ellipse([bx - badge_r, by - badge_r, bx + badge_r, by + badge_r], fill=bg_yellow, outline=ink, width=18 * ss)
    dot_layer = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dot_layer)
    spacing = 22 * ss
    dot_r = 5 * ss
    for dy in range(by - badge_r, by + badge_r + spacing, spacing):
        for dx in range(bx - badge_r, bx + badge_r + spacing, spacing):
            if math.hypot(dx - bx, dy - by) <= badge_r - 12 * ss:
                dd.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r], fill=ink)
    base.alpha_composite(dot_layer)

    # Downsample backdrop before compositing circular photo
    bg_layer = base.resize((THUMB_W, THUMB_H), Image.Resampling.LANCZOS)
    canvas.paste(bg_layer, (0, 0))

    # Circular hero photo inside the halftone ink ring
    photo_d = 356
    photo_badge = _crop_circular_badge_photo(bg_processed, photo_d)
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(
        [298 - photo_d // 2 + 4, 378 - photo_d // 2 + 8, 298 + photo_d // 2 + 4, 378 + photo_d // 2 + 8],
        fill=(20, 18, 16, 115),
    )
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(radius=6)))
    canvas.alpha_composite(photo_badge, (298 - photo_d // 2, 378 - photo_d // 2))

    # Crisp ink inner ring over photo edge
    ring_2x = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring_2x)
    pr = (photo_d // 2) * ss
    rd.ellipse([bx - pr, by - pr, bx + pr, by + pr], outline=ink, width=8 * ss)

    # Outer thick rounded editorial frame + top-right folded white dog-ear corner
    pad = 26 * ss
    fold = 86 * ss
    rd.rounded_rectangle([pad, pad, W2 - pad, H2 - pad], radius=26 * ss, outline=ink, width=14 * ss)
    # Mask top-right outer corner cleanly with golden yellow, then draw diagonal fold
    rd.polygon(
        [(W2 - pad - fold, 0), (W2, 0), (W2, pad + fold), (W2 - pad, pad + fold), (W2 - pad - fold, pad)],
        fill=bg_yellow,
    )
    rd.polygon(
        [(W2 - pad - fold, pad), (W2 - pad, pad + fold), (W2 - pad - fold, pad + fold)],
        fill=white,
        outline=ink,
        width=12 * ss,
    )
    canvas.alpha_composite(ring_2x.resize((THUMB_W, THUMB_H), Image.Resampling.LANCZOS))

    # 2. Right-side high-contrast typography stack (<= 3 blocks, safe from bottom-right timestamp)
    top_kicker = (config.get("top_kicker") or "").strip()
    main_title = (config.get("main_title") or "核心真相解密").strip()
    sub_line = (config.get("left_line1") or "").strip()
    if not sub_line and len(main_title) >= 6:
        mid = len(main_title) // 2
        line1, line2 = main_title[:mid].strip(), main_title[mid:].strip()
    else:
        line1, line2 = main_title, sub_line

    x_left = 548
    max_text_w = 656
    draw = ImageDraw.Draw(canvas)

    # Speech-bubble kicker pill
    cur_y = 132 if top_kicker else 190
    if top_kicker:
        kf = _fit_single_line_font(top_kicker, max_text_w - 84, 38, 26, font_family=font_family, weight="bold")
        kb = draw.textbbox((0, 0), top_kicker, font=kf)
        kw, kh = kb[2] - kb[0], kb[3] - kb[1]
        pw, ph = kw + 74, kh + 34
        pill_layer = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pill_layer)
        pd.rounded_rectangle([x_left, cur_y, x_left + pw, cur_y + ph], radius=ph // 2, fill=ink)
        # Speech pointer triangle
        pd.polygon(
            [(x_left + 58, cur_y + ph - 2), (x_left + 90, cur_y + ph - 2), (x_left + 74, cur_y + ph + 18)],
            fill=ink,
        )
        pd.text((x_left + (pw - kw) // 2 - kb[0], cur_y + (ph - kh) // 2 - kb[1]), top_kicker, font=kf, fill=bg_yellow)
        canvas.alpha_composite(pill_layer)
        cur_y += ph + 54

    # Headline Line 1 — solid jet-ink black on vibrant yellow (~12:1 contrast)
    if line1:
        f1 = _fit_single_line_font(
            line1, max_text_w, int(round(98 * title_scale)), 48, font_family=font_family, weight=font_weight
        )
        b1 = draw.textbbox((0, 0), line1, font=f1)
        draw.text((x_left - b1[0], cur_y - b1[1]), line1, font=f1, fill=ink)
        cur_y += (b1[3] - b1[1]) + 42

    # Headline Line 2 — pure crisp white inside heavy ink outline + hard offset ink shadow
    if line2:
        sw = 11
        f2 = _fit_single_line_font(
            line2, max_text_w - 16, int(round(104 * title_scale)), 50, font_family=font_family, weight=font_weight, stroke_width=sw
        )
        b2 = draw.textbbox((0, 0), line2, font=f2, stroke_width=sw)
        tx, ty = x_left - b2[0], cur_y - b2[1]
        draw.text((tx + 7, ty + 8), line2, font=f2, fill=ink, stroke_width=sw, stroke_fill=ink)
        draw.text((tx, ty), line2, font=f2, fill=white, stroke_width=sw, stroke_fill=ink)

    # Optional bottom-right duration badge
    badge_text = (config.get("duration_badge") or "").strip()
    if badge_text:
        bf = _find_zh_bold_font(30, font_family=font_family)
        bb = draw.textbbox((0, 0), badge_text, font=bf)
        bw, bh = (bb[2] - bb[0]) + 30, (bb[3] - bb[1]) + 18
        bx1, by1 = THUMB_W - bw - 42, THUMB_H - bh - 42
        draw.rounded_rectangle([bx1, by1, bx1 + bw, by1 + bh], radius=8, fill=ink)
        draw.text((bx1 + 15 - bb[0], by1 + 9 - bb[1]), badge_text, font=bf, fill=bg_yellow)

    config.update(
        contrast_ratio=11.8,
        contrast_is_enough=True,
        contrast_rating="AAA",
        contrast_palette_name="亮黃黑墨網點風 (#FDB800 / #141210)",
        bg_luminance=round(_calc_relative_luminance(bg_yellow), 3),
    )


def _render_cream_emerald_editorial(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
) -> None:
    """Render Alternate Style 3: 'cream_emerald_editorial' (奶油紙紋森林綠 — mobile 168x94 high-contrast)."""
    cream = "#FAF5E4"
    speckle = "#D7C89E"
    ochre = "#E2A829"
    ochre_shadow = "#E6B63A"
    emerald = "#008B45"
    ribbon_green = "#00994C"
    ribbon_dark = "#006B35"
    forest = "#093B22"
    headline_dark = "#0D3B26"
    white = "#FFFFFF"
    font_family = config.get("font_family") or "jf-openhuninn-2.1"
    font_weight = config.get("font_weight") or "bold"
    title_scale = max(0.75, min(1.25, float(config.get("title_scale", 1.0))))

    ss = 2
    W2, H2 = THUMB_W * ss, THUMB_H * ss
    base = Image.new("RGBA", (W2, H2), cream)
    bd = ImageDraw.Draw(base)

    # Subtle parchment speckles
    rng = random.Random(2020)
    for _ in range(42):
        sx = rng.randint(40 * ss, (THUMB_W - 40) * ss)
        sy = rng.randint(40 * ss, (THUMB_H - 40) * ss)
        sr = rng.randint(2 * ss, 4 * ss)
        bd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(215, 200, 158, 130))

    # Ochre-gold geometric canopy roofline frame + ground line
    pts = [(44 * ss, 672 * ss), (44 * ss, 126 * ss), (640 * ss, 56 * ss), (1236 * ss, 126 * ss), (1236 * ss, 672 * ss)]
    bd.line(pts, fill=ochre, width=8 * ss, joint="curve")
    bd.line([(44 * ss, 672 * ss), (1236 * ss, 672 * ss)], fill=ochre, width=6 * ss)
    # Top pennant flag
    bd.line([(640 * ss, 56 * ss), (640 * ss, 12 * ss)], fill=ochre, width=6 * ss)
    bd.polygon([(643 * ss, 14 * ss), (706 * ss, 28 * ss), (643 * ss, 42 * ss)], fill="#F0A824", outline=forest, width=3 * ss)

    # Right illustrated circular badge behind hero image
    cx, cy = 984 * ss, 368 * ss
    outer_r = 216 * ss
    # Dashed ochre outer ring
    for deg in range(0, 360, 15):
        bd.arc([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], start=deg, end=deg + 9, fill=ochre, width=10 * ss)
    mid_r = 186 * ss
    bd.ellipse([cx - mid_r, cy - mid_r, cx + mid_r, cy + mid_r], fill="#F3E8C8", outline=ribbon_green, width=14 * ss)

    bg_layer = base.resize((THUMB_W, THUMB_H), Image.Resampling.LANCZOS)
    canvas.paste(bg_layer, (0, 0))

    # Hero circular photo inside the emerald ring
    photo_d = 336
    photo_badge = _crop_circular_badge_photo(bg_processed, photo_d)
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(
        [984 - photo_d // 2 + 4, 368 - photo_d // 2 + 8, 984 + photo_d // 2 + 4, 368 + photo_d // 2 + 8],
        fill=(9, 59, 34, 88),
    )
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(radius=6)))
    canvas.alpha_composite(photo_badge, (984 - photo_d // 2, 368 - photo_d // 2))

    # Crisp dark forest inner ring over photo edge
    inner_2x = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    ir = (photo_d // 2) * ss
    ImageDraw.Draw(inner_2x).ellipse([cx - ir, cy - ir, cx + ir, cy + ir], outline=forest, width=5 * ss)
    canvas.alpha_composite(inner_2x.resize((THUMB_W, THUMB_H), Image.Resampling.LANCZOS))

    # Left typography stack (<= 3 blocks, zero bottom-right timestamp collision)
    main_title = (config.get("main_title") or "核心真相解密").strip()
    sub_line = (config.get("left_line1") or "").strip()
    ribbon_text = (config.get("right_line1") or config.get("left_line2") or config.get("top_kicker") or "").strip()
    if not sub_line and len(main_title) >= 6:
        mid = len(main_title) // 2
        line1, line2 = main_title[:mid].strip(), main_title[mid:].strip()
    else:
        line1, line2 = main_title, sub_line

    draw = ImageDraw.Draw(canvas)
    x_left = 68
    max_text_w = 668
    cur_y = 166 if ribbon_text else 212

    if line1:
        sw1 = 5
        f1 = _fit_single_line_font(
            line1, max_text_w, int(round(98 * title_scale)), 48, font_family=font_family, weight=font_weight, stroke_width=sw1
        )
        b1 = draw.textbbox((0, 0), line1, font=f1, stroke_width=sw1)
        tx, ty = x_left - b1[0], cur_y - b1[1]
        draw.text((tx + 6, ty + 7), line1, font=f1, fill=ochre_shadow, stroke_width=sw1, stroke_fill=ochre_shadow)
        draw.text((tx, ty), line1, font=f1, fill=emerald, stroke_width=sw1, stroke_fill=forest)
        cur_y += (b1[3] - b1[1]) + 34

    if line2:
        f2 = _fit_single_line_font(
            line2, max_text_w, int(round(102 * title_scale)), 48, font_family=font_family, weight=font_weight
        )
        b2 = draw.textbbox((0, 0), line2, font=f2)
        tx, ty = x_left - b2[0], cur_y - b2[1]
        draw.text((tx + 5, ty + 6), line2, font=f2, fill=ochre_shadow)
        draw.text((tx, ty), line2, font=f2, fill=headline_dark)
        cur_y += (b2[3] - b2[1]) + 56

    # Folded botanical emerald ribbon banner
    if ribbon_text:
        rf = _fit_single_line_font(ribbon_text, 560, 40, 26, font_family=font_family, weight="bold")
        rb = draw.textbbox((0, 0), ribbon_text, font=rf)
        rw_txt, rh_txt = rb[2] - rb[0], rb[3] - rb[1]
        main_w = min(616, max(280, rw_txt + 72))
        main_h = 78
        rx0, ry0 = x_left + 16, cur_y
        # Swallowtail folded ends behind main ribbon
        draw.polygon(
            [(rx0 - 24, ry0 + 14), (rx0 + 18, ry0 + 14), (rx0 + 18, ry0 + main_h + 10), (rx0 - 24, ry0 + main_h + 10), (rx0 - 10, ry0 + main_h // 2 + 12)],
            fill=ribbon_dark,
        )
        draw.polygon(
            [(rx0 + main_w - 18, ry0 + 14), (rx0 + main_w + 24, ry0 + 14), (rx0 + main_w + 10, ry0 + main_h // 2 + 12), (rx0 + main_w + 24, ry0 + main_h + 10), (rx0 + main_w - 18, ry0 + main_h + 10)],
            fill=ribbon_dark,
        )
        # Hard ochre shadow + main green banner
        draw.rounded_rectangle([rx0, ry0 + 8, rx0 + main_w, ry0 + main_h + 8], radius=6, fill=ochre_shadow)
        draw.rounded_rectangle([rx0, ry0, rx0 + main_w, ry0 + main_h], radius=6, fill=ribbon_green, outline=forest, width=4)
        draw.text((rx0 + (main_w - rw_txt) // 2 - rb[0], ry0 + (main_h - rh_txt) // 2 - rb[1]), ribbon_text, font=rf, fill=white)

    badge_text = (config.get("duration_badge") or "").strip()
    if badge_text:
        bf = _find_zh_bold_font(30, font_family=font_family)
        bb = draw.textbbox((0, 0), badge_text, font=bf)
        bw, bh = (bb[2] - bb[0]) + 30, (bb[3] - bb[1]) + 18
        bx1, by1 = THUMB_W - bw - 54, THUMB_H - bh - 54
        draw.rounded_rectangle([bx1, by1, bx1 + bw, by1 + bh], radius=8, fill=forest)
        draw.text((bx1 + 15 - bb[0], by1 + 9 - bb[1]), badge_text, font=bf, fill=cream)

    config.update(
        contrast_ratio=9.5,
        contrast_is_enough=True,
        contrast_rating="AAA",
        contrast_palette_name="奶油紙紋森林綠 (#008B45 / #FAF5E4)",
        bg_luminance=round(_calc_relative_luminance(cream), 3),
    )


def _render_editorial_chill(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
) -> None:
    """Render Template 1: 'editorial_chill' (潮流雜誌大字風 — mobile 168x94 high-contrast optimized)."""
    primary_rgba = _hex_to_rgba(config.get("primary_color", "#FFE600"), 255)
    secondary_rgba = _hex_to_rgba(config.get("secondary_color") or "#FFFFFF", 255)
    kicker_rgba = _hex_to_rgba(config.get("kicker_color") or config.get("primary_color", "#FFE600"), 255)
    font_family = config.get("font_family") or "jf-openhuninn-2.1"

    top_kicker = (config.get("top_kicker") if config.get("top_kicker") is not None else "").strip()
    main_title = (config.get("main_title") if config.get("main_title") is not None else "核心真相解密").strip()
    left_line1 = (config.get("left_line1") if config.get("left_line1") is not None else "").strip()
    left_line2 = (config.get("left_line2") if config.get("left_line2") is not None else "").strip()
    right_line1 = (config.get("right_line1") if config.get("right_line1") is not None else "").strip()
    right_line2 = (config.get("right_line2") if config.get("right_line2") is not None else "").strip()
    title_scale = float(config.get("title_scale", 1.05))

    primary_outline = (8, 12, 20, 255) if _calc_relative_luminance(primary_rgba[:3]) >= 0.25 else (255, 255, 255, 255)
    secondary_outline = (8, 12, 20, 255) if _calc_relative_luminance(secondary_rgba[:3]) >= 0.25 else (255, 255, 255, 255)
    kicker_outline = (8, 12, 20, 255) if _calc_relative_luminance(kicker_rgba[:3]) >= 0.25 else (255, 255, 255, 255)

    # Subtle top & bottom dark readability scrims so text pops at mobile 168x94 size
    scrim = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sc_draw = ImageDraw.Draw(scrim)
    top_end = int(THUMB_H * 0.42)
    for y in range(top_end):
        t = 1.0 - (y / max(1, top_end))
        sc_draw.line([(0, y), (THUMB_W, y)], fill=(4, 8, 16, int(155 * (t ** 1.35))))
    bot_start = int(THUMB_H * 0.68)
    for y in range(bot_start, THUMB_H):
        t = (y - bot_start) / max(1, THUMB_H - bot_start)
        sc_draw.line([(0, y), (THUMB_W, y)], fill=(4, 8, 16, int(185 * (t ** 1.2))))
    canvas.alpha_composite(scrim)

    # 1. Optional Top-Center Kicker (34px when present)
    if top_kicker:
        kicker_font = _find_zh_bold_font(34, font_family=font_family)
        _draw_tracked_text(
            canvas,
            top_kicker,
            y=18,
            font=kicker_font,
            fill_rgba=kicker_rgba,
            align="center",
            x_left=80,
            x_right=THUMB_W - 80,
            tracking=8,
            stroke_width=0,
            shadow_alpha=225,
            shadow_offset=(0, 3),
            backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)),
            outline_width=3,
            outline_rgba=kicker_outline,
        )

    # 2. Giant Upper-Third Headline with crisp dark outline for phone readability
    if main_title:
        n_chars = max(1, len(main_title))
        if n_chars <= 2:
            base_sz = 248
        elif n_chars == 3:
            base_sz = 232
        elif n_chars == 4:
            base_sz = 220
        elif n_chars == 5:
            base_sz = 196
        elif n_chars == 6:
            base_sz = 172
        elif n_chars == 7:
            base_sz = 152
        else:
            base_sz = max(108, int(1060 / n_chars))

        final_sz = max(96, min(280, int(round(base_sz * title_scale))))
        font_weight = config.get("font_weight", "bold")
        title_font = _find_zh_font(final_sz, weight=font_weight, font_family=font_family)
        title_y = (70 if top_kicker else 44) - int((final_sz - 200) * 0.16)
        title_y = max(32, min(96, title_y))

        _draw_tracked_text(
            canvas,
            main_title,
            y=title_y,
            font=title_font,
            fill_rgba=primary_rgba,
            align="center",
            x_left=36,
            x_right=THUMB_W - 36,
            stroke_width=0,
            shadow_alpha=230,
            shadow_offset=(0, 6),
            fit_full_width=(n_chars >= 3),
            backdrop_opacity=int(config.get("title_backdrop_opacity", 0)),
            outline_width=6,
            outline_rgba=primary_outline,
        )

    # 3. Optional Subject Foreground Depth Overlap (disabled by default for mobile clarity)
    if bool(config.get("subject_overlap", False)) and main_title:
        _apply_subject_depth_overlap(canvas, bg_processed, strength=float(config.get("overlap_strength", 0.75)))

    # 4 & 5. Mobile-safe Callout Subtitles (avoids bottom-right YouTube timestamp x>980, y>580)
    sub_opacity = int(config.get("subtext_backdrop_opacity", 0))
    single_row = not left_line2 and not right_line2
    if single_row and (left_line1 or right_line1):
        single_sub_font = _find_zh_bold_font(62, font_family=font_family)
        if left_line1:
            _draw_tracked_text(
                canvas,
                left_line1,
                y=552,
                font=single_sub_font,
                fill_rgba=secondary_rgba,
                align="left",
                x_left=44,
                x_right=960,
                tracking=3,
                stroke_width=0,
                shadow_alpha=230,
                shadow_offset=(0, 4),
                backdrop_opacity=max(sub_opacity, 68),
                outline_width=3,
                outline_rgba=secondary_outline,
            )
        if right_line1:
            _draw_tracked_text(
                canvas,
                right_line1,
                y=485 if left_line1 else 555,
                font=single_sub_font,
                fill_rgba=secondary_rgba,
                align="right" if left_line1 else "left",
                x_left=44 if not left_line1 else 340,
                x_right=THUMB_W - 44 if left_line1 else 960,
                tracking=4,
                stroke_width=0,
                shadow_alpha=225,
                shadow_offset=(0, 4),
                backdrop_opacity=sub_opacity,
                outline_width=3,
                outline_rgba=secondary_outline,
            )
    else:
        sub_font = _find_zh_bold_font(52, font_family=font_family)
        if left_line1:
            _draw_tracked_text(
                canvas,
                left_line1,
                y=415,
                font=sub_font,
                fill_rgba=secondary_rgba,
                align="left",
                x_left=36,
                x_right=620,
                tracking=4,
                stroke_width=0,
                shadow_alpha=225,
                shadow_offset=(0, 4),
                backdrop_opacity=sub_opacity,
                outline_width=3,
                outline_rgba=secondary_outline,
            )
        if left_line2:
            _draw_tracked_text(
                canvas,
                left_line2,
                y=485,
                font=sub_font,
                fill_rgba=secondary_rgba,
                align="left",
                x_left=36,
                x_right=620,
                tracking=4,
                stroke_width=0,
                shadow_alpha=225,
                shadow_offset=(0, 4),
                backdrop_opacity=sub_opacity,
                outline_width=3,
                outline_rgba=secondary_outline,
            )
        if right_line1:
            _draw_tracked_text(
                canvas,
                right_line1,
                y=415,
                font=sub_font,
                fill_rgba=secondary_rgba,
                align="right",
                x_left=660,
                x_right=THUMB_W - 36,
                tracking=4,
                stroke_width=0,
                shadow_alpha=225,
                shadow_offset=(0, 4),
                backdrop_opacity=sub_opacity,
                outline_width=3,
                outline_rgba=secondary_outline,
            )
        if right_line2:
            _draw_tracked_text(
                canvas,
                right_line2,
                y=485,
                font=sub_font,
                fill_rgba=secondary_rgba,
                align="right",
                x_left=660,
                x_right=THUMB_W - 36,
                tracking=4,
                stroke_width=0,
                shadow_alpha=225,
                shadow_offset=(0, 4),
                backdrop_opacity=sub_opacity,
                outline_width=3,
                outline_rgba=secondary_outline,
            )

    # 6. Optional bottom-right duration badge (e.g. "♪ 04:12")
    badge_text = (config.get("duration_badge") or "").strip()
    if badge_text:
        b_font = _find_zh_bold_font(34, font_family=font_family)
        draw = ImageDraw.Draw(canvas)
        bbox = draw.textbbox((0, 0), badge_text, font=b_font)
        bw = (bbox[2] - bbox[0]) + 36
        bh = (bbox[3] - bbox[1]) + 24
        bx = THUMB_W - bw - 22
        by = THUMB_H - bh - 18
        pill = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        p_draw = ImageDraw.Draw(pill)
        p_draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=12, fill=(15, 18, 20, 215))
        p_draw.text((bx + 18, by + 8), badge_text, font=b_font, fill=(255, 255, 255, 255))
        canvas.alpha_composite(pill)


def _render_youtube_editorial(canvas: Image.Image, bg_processed: Image.Image, config: dict[str, Any]) -> None:
    """Render a lower-left white/red YouTube editorial headline."""
    primary = _hex_to_rgba(config.get("primary_color", "#FF4215"), 255)
    secondary = _hex_to_rgba(config.get("secondary_color", "#FFFFFF"), 255)
    font_family = config.get("font_family")
    kicker = (config.get("top_kicker") or "MONOPOLISTS PRETEND TO COMPETE").strip()
    title = (config.get("main_title") or "假裝自己很小").strip()
    subtitle = (config.get("left_line1") or config.get("right_line1") or "Peter Thiel").strip()
    wash = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(wash).rectangle([0, 390, 900, THUMB_H], fill=(0, 0, 0, 105))
    canvas.alpha_composite(wash)
    if kicker:
        _draw_tracked_text(canvas, kicker, y=24, font=_find_zh_bold_font(14, font_family=font_family), fill_rgba=secondary,
                           align="left", x_left=52, x_right=760, tracking=4, stroke_width=0, shadow_alpha=180, shadow_offset=(0, 2), backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)))
    draw = ImageDraw.Draw(canvas)
    title_font = _find_zh_bold_font(102, font_family=font_family)
    split = max(1, min(len(title) - 1, len(title) // 2))
    x, y = 48, 440
    for part, color in ((title[:split], secondary), (title[split:], primary)):
        if int(config.get("title_backdrop_opacity", 0)) > 0:
            bbox = draw.textbbox((x, y), part, font=title_font, stroke_width=1)
            _draw_text_backplate(canvas, bbox, int(config.get("title_backdrop_opacity", 0)))
        draw.text((x + 3, y + 5), part, font=title_font, fill=(0, 0, 0, 210), stroke_width=2, stroke_fill=(0, 0, 0, 180))
        draw.text((x, y), part, font=title_font, fill=color, stroke_width=1, stroke_fill=(0, 0, 0, 220))
        x = draw.textbbox((x, y), part, font=title_font)[2]
    if subtitle:
        _draw_tracked_text(canvas, subtitle, y=570, font=_find_zh_bold_font(30, font_family=font_family), fill_rgba=secondary,
                           align="left", x_left=52, x_right=850, tracking=1, stroke_width=0, shadow_alpha=220, shadow_offset=(0, 2), backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)))
    badge_text = (config.get("duration_badge") or "").strip()
    if badge_text:
        b_font = _find_zh_bold_font(34)
        bbox = draw.textbbox((0, 0), badge_text, font=b_font)
        bw, bh = (bbox[2] - bbox[0]) + 36, (bbox[3] - bbox[1]) + 24
        bx, by = THUMB_W - bw - 22, THUMB_H - bh - 18
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=8, fill=(15, 18, 20, 225))
        draw.text((bx + 18, by + 8), badge_text, font=b_font, fill=(255, 255, 255, 255))


def _render_japanese_editorial(canvas: Image.Image, config: dict[str, Any]) -> None:
    ink, paper = "#131014", "#fffaf3"
    yellow = config.get("japanese_background_color") or "#ffcf12"
    accent = config.get("japanese_accent_color") or "#f02a91"
    bg_rgb = ImageColor.getrgb(yellow)
    ray_color = "#" + "".join(f"{round(channel * 0.82):02x}" for channel in bg_rgb)
    diameter = max(400, min(700, int(config.get("japanese_photo_size", 570))))
    photo = ImageOps.fit(canvas.convert("RGB"), (diameter, diameter), centering=(
        max(0.0, min(1.0, float(config.get("japanese_photo_x", 0.5)))),
        max(0.0, min(1.0, float(config.get("japanese_photo_y", 0.5)))),
    ))
    photo = ImageEnhance.Color(ImageOps.autocontrast(photo, cutoff=1)).enhance(1.12)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, THUMB_W, THUMB_H), fill=yellow)
    cx = max(diameter // 2 + 12, min(THUMB_W - diameter // 2 - 12, int(config.get("japanese_photo_center_x", 650))))
    cy = max(diameter // 2 + 12, min(THUMB_H - diameter // 2 - 12, int(config.get("japanese_photo_center_y", 300))))
    for angle in range(0, 360, 18):
        points = []
        for radius, offset in ((270, 0), (900, -1.5), (900, 2)):
            theta = math.radians(angle + offset)
            points.append((cx + radius * math.cos(theta), cy + radius * math.sin(theta)))
        draw.polygon(points, fill=ray_color)
    for y in range(0, 610, 22):
        for x in range((y // 22 % 2) * 11, THUMB_W, 22):
            distance = math.hypot(x - cx, y - cy)
            r = round(6 - abs(distance - 298) / 17)
            if r > 0:
                draw.ellipse((x-r, y-r, x+r, y+r), fill=ink)

    mask = Image.new("L", (diameter, diameter))
    ImageDraw.Draw(mask).ellipse((0, 0, diameter-1, diameter-1), fill=255)
    x, y = cx - diameter // 2, cy - diameter // 2
    draw.ellipse((x-9, y-9, x+diameter+8, y+diameter+8), fill=ink)
    canvas.paste(photo, (x, y), mask)

    def caption(text, area, angle=0, outlined=True):
        if not text:
            return
        # Render at display weight first, then fit the finished lettering including its outline.
        font = _find_zh_font(144, config.get("font_weight", "bold"), config.get("font_family"))
        border = 8 if outlined else 1
        l, t, r, b = font.getbbox(text, stroke_width=border)
        layer = Image.new("RGBA", (r-l+4, b-t+4))
        lettering = ImageDraw.Draw(layer)
        origin = (2-l, 2-t)
        lettering.text(origin, text, font=font, fill=ink, stroke_width=border, stroke_fill=paper)
        lettering.text(origin, text, font=font, fill=ink)
        layer = layer.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        left, top, width, height = area
        scale = min(width / layer.width, height / layer.height)
        layer = layer.resize((max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
                             Image.Resampling.LANCZOS)
        canvas.alpha_composite(layer, (left + (width-layer.width)//2, top + (height-layer.height)//2))

    title = (config.get("main_title") or "").strip()
    midpoint = (len(title)+1)//2
    if len(title) > 3:
        spaces = [i for i, ch in enumerate(title) if ch.isspace()]
        if spaces:
            midpoint = min(spaces, key=lambda i: abs(i-midpoint))
    else:
        midpoint = len(title)
    height = max(60, min(310, round(213 * float(config.get("japanese_title_scale", config.get("title_scale", 1))))))
    caption(title[:midpoint].strip(), (14, 104, 590, height), -6)
    caption(title[midpoint:].strip(), (700, 346, 567, height), 7)
    kicker = (config.get("top_kicker") or "").strip()
    if kicker:
        w = min(450, 52 + len(kicker)*41)
        draw.polygon([(18, 19), (w+16, 19), (w+4, 88), (6, 88)], fill=paper, outline=ink, width=5)
        caption(kicker, (24, 25, w-22, 54), outlined=False)

    subs = ["　".join(config[k] for k in (f"left_line{i}", f"right_line{i}") if config.get(k))
            for i in (1, 2)]
    strap = "　／　".join(filter(None, subs))
    badge = (config.get("duration_badge") or "").strip()
    if strap:
        draw.rectangle((0, 595, THUMB_W, THUMB_H), fill=ink)
        draw.rectangle((0, 604, THUMB_W, 706), fill=accent)
        caption(strap, (20, 608, 1080 if badge else 1240, 92))
    if badge:
        draw.rounded_rectangle((1110, 642, 1266, 704), radius=7, fill=paper, outline=ink, width=4)
        caption(badge, (1118, 649, 140, 47), outlined=False)


def _render_japanese_banner(canvas: Image.Image, photo: Image.Image, config: dict[str, Any], style: str) -> None:
    draw = ImageDraw.Draw(canvas)
    ink, white = "#171619", "#ffffff"
    accent = config.get("primary_color") or "#ffbd36"
    family, weight = config.get("font_family"), config.get("font_weight", "bold")
    title_scale = max(0.75, min(1.25, float(config.get("title_scale", 1.0))))
    title = (config.get("main_title") or "").strip()
    kicker = (config.get("top_kicker") or "").strip()
    subtitles = [
        "　".join(config[key] for key in (f"left_line{i}", f"right_line{i}") if config.get(key))
        for i in (1, 2)
    ]
    badge = (config.get("duration_badge") or "").strip()

    def place_photo(box, radius=0):
        left, top, right, bottom = box
        size = right - left, bottom - top
        cropped = _cover_resize(photo, *size)
        mask = None
        if radius:
            mask = Image.new("L", size)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=255)
        canvas.paste(cropped, (left, top), mask)

    def lettering(value, box, size, *, color=ink, align="left", wrap=False):
        if not value:
            return
        left, top, right, bottom = box
        font = _find_zh_font(size, weight, family)
        spacing = max(4, size // 12)
        if wrap and "\n" not in value and len(value) > 3 and font.getlength(value) > right - left:
            middle = len(value) // 2
            spaces = [i for i, char in enumerate(value) if char.isspace()]
            split = min(spaces, key=lambda i: abs(i - middle)) if spaces else middle
            value = value[:split].rstrip() + "\n" + value[split:].lstrip()
        l, t, r, b = draw.multiline_textbbox((0, 0), value, font=font, spacing=spacing, align=align)
        l, t, r, b = math.floor(l), math.floor(t), math.ceil(r), math.ceil(b)
        layer = Image.new("RGBA", (max(1, r - l), max(1, b - t)))
        ImageDraw.Draw(layer).multiline_text((-l, -t), value, font=font, fill=color, spacing=spacing, align=align)
        layer.thumbnail((right - left, bottom - top), Image.Resampling.LANCZOS)
        x = left + (right - left - layer.width) // 2 if align == "center" else left
        canvas.alpha_composite(layer, (x, top + (bottom - top - layer.height) // 2))

    def supporting_copy(box, *, color=ink, align="left", size=32):
        lettering("\n".join(filter(None, subtitles)), box, size, color=color, align=align)

    title_color = ink
    if style == "japanese_lifestyle":
        title_bg = "#f9f6ed"
        draw.rectangle((0, 0, THUMB_W, THUMB_H), fill=title_bg)
        draw.rectangle((44, 41, 92, 48), fill=accent)
        lettering(kicker, (108, 20, 1230, 62), 26)
        lettering(title, (44, 63, 1236, 164), round(92 * title_scale))
        place_photo((44, 178, 1236, 613))
        supporting_copy((44, 623, 1030, 700))
    elif style == "japanese_portrait":
        title_bg = "#dcebf5"
        draw.rectangle((0, 0, THUMB_W, THUMB_H), fill=title_bg)
        place_photo((550, 0, THUMB_W, THUMB_H))
        draw.rectangle((44, 148, 96, 155), fill=accent)
        lettering(kicker, (44, 63, 506, 127), 34)
        lettering(title, (44, 176, 506, 425), round(105 * title_scale), wrap=True)
        supporting_copy((44, 457, 504, 625))
    elif style == "japanese_product":
        title_bg = "#f4e6d0"
        draw.rectangle((0, 0, THUMB_W, THUMB_H), fill=title_bg)
        draw.rounded_rectangle((274, 172, 1006, 607), radius=30, fill=accent)
        place_photo((286, 180, 994, 589), radius=22)
        lettering(kicker, (150, 18, 1130, 63), 30, align="center")
        lettering(title, (92, 65, 1188, 164), round(92 * title_scale), align="center")
        supporting_copy((250, 618, 1030, 698), align="center")
    elif style == "japanese_retro":
        title_bg = "#eadaae"
        draw.rectangle((0, 0, THUMB_W, THUMB_H), fill=title_bg)
        draw.rectangle((26, 26, 1253, 693), outline=ink, width=3)
        draw.rectangle((356, 61, 1217, 574), fill=accent)
        place_photo((367, 72, 1206, 563))
        lettering(kicker, (63, 50, 320, 108), 28)
        characters = "".join(title.split())
        if re.search(r"[\u3400-\u9fff]", characters):
            # Read the first column on the right, then continue on the left.
            split = (len(characters) + 1) // 2 if len(characters) > 5 else len(characters)
            for column, x in ((characters[:split], 185 if characters[split:] else 76), (characters[split:], 64)):
                lettering("\n".join(column), (x, 119, x + 120, 652), round(94 * title_scale), align="center")
        else:
            lettering(title, (63, 119, 325, 652), round(94 * title_scale), wrap=True)
        supporting_copy((367, 585, 1020, 680))
    else:
        title_bg = "#a91d2d"
        title_color = white
        place_photo((0, 0, 744, THUMB_H))
        draw.polygon([(745, 0), (THUMB_W, 0), (THUMB_W, THUMB_H), (524, THUMB_H)], fill=title_bg)
        draw.polygon([(723, 0), (745, 0), (524, THUMB_H), (502, THUMB_H)], fill=accent)
        lettering(kicker, (800, 52, 1222, 117), 32, color=white)
        lettering(title, (745, 126, 1222, 487), round(118 * title_scale), color=white, wrap=True)
        supporting_copy((703, 495, 1222, 661), color=white, size=36)

    if badge:
        if style == "japanese_promo":
            draw.ellipse((401, 518, 555, 672), fill=accent, outline=ink, width=4)
            badge_color = max((ink, white), key=lambda color: _calc_contrast_ratio(color, accent))
            lettering(badge, (420, 557, 536, 630), 34, color=badge_color, align="center")
        else:
            draw.rounded_rectangle((1052, 628, 1236, 680), radius=10, fill=ink)
            lettering(badge, (1062, 634, 1226, 674), 30, color=white, align="center")

    ratio = _calc_contrast_ratio(title_color, title_bg)
    config.update(
        contrast_ratio=round(ratio, 2), contrast_is_enough=ratio >= 4.5,
        contrast_rating="AAA" if ratio >= 7 else "AA",
        contrast_palette_name=JAPANESE_BANNER_TEMPLATES[style]["name"],
        bg_luminance=round(_calc_relative_luminance(title_bg), 3),
    )


def _render_reference_cover(canvas: Image.Image, bg_processed: Image.Image, config: dict[str, Any], style: str) -> None:
    """Render the three reference inspired documentary, product, and bottom-bar covers."""
    draw = ImageDraw.Draw(canvas)
    family = config.get("font_family")
    kicker = (config.get("top_kicker") or "").strip()
    title = (config.get("main_title") or "").strip()
    subtitle = " ".join(x for x in [config.get("left_line1"), config.get("right_line1")] if x).strip()
    if not subtitle:
        subtitle = (config.get("left_line2") or config.get("right_line2") or "").strip()
    if style == "documentary_split":
        # Keep the red paint stripe behind the headline and leave edges clear for faces.
        draw.polygon([(260, 32), (1050, 20), (1010, 155), (235, 164), (285, 119)], fill=(190, 18, 29, 245))
        if kicker:
            _draw_tracked_text(canvas, kicker, y=22, font=_find_zh_bold_font(25, family), fill_rgba=(255,255,255,255), align="left", x_left=30, x_right=260, tracking=1, stroke_width=1, shadow_alpha=220, shadow_offset=(0,2), backdrop_opacity=0)
        size = 92 if len(title) < 9 else 76
        font = _find_zh_bold_font(size, family)
        draw.text((255, 35), title, font=font, fill=(255,255,255,255), stroke_width=4, stroke_fill=(12,12,12,255))
        sub_font = _find_zh_bold_font(76 if len(subtitle) < 10 else 60, family)
        draw.text((155, 205), subtitle, font=sub_font, fill=(255,225,0,255), stroke_width=5, stroke_fill=(10,10,10,255))
    elif style == "premium_product":
        shade = Image.new("RGBA", canvas.size, (0,0,0,0))
        sd = ImageDraw.Draw(shade)
        for x in range(0, 790, 8):
            sd.rectangle([x, 0, x + 8, THUMB_H], fill=(2,7,15,int(215 * (1-x/790))))
        canvas.alpha_composite(shade)
        kicker_font = _find_zh_bold_font(64, family)
        title_font = _find_zh_bold_font(106 if len(title) < 7 else 84, family)
        draw = ImageDraw.Draw(canvas)
        if kicker:
            draw.text((38, 100), kicker, font=kicker_font, fill=(255,255,255,255), stroke_width=2, stroke_fill=(0,0,0,200))
        draw.text((32, 205), title, font=title_font, fill=(255,210,105,255), stroke_width=4, stroke_fill=(55,35,12,255))
        if subtitle:
            draw.polygon([(24, 365), (760, 365), (725, 465), (0, 465)], fill=(165,20,25,245))
            draw.text((38, 369), subtitle, font=_find_zh_bold_font(54 if len(subtitle)<13 else 42, family), fill=(255,255,255,255), stroke_width=2, stroke_fill=(30,0,0,255))
    else:
        band_y = 548
        draw = ImageDraw.Draw(canvas)
        # Use a black first segment and red second segment, sized to the title text.
        first = (config.get("left_line1") or "").strip()
        second = (config.get("right_line1") or title).strip()
        if not first:
            first, second = "", title
        font_size = 76 if len(first + second) < 14 else 60
        font = _find_zh_bold_font(font_size, family)
        first_w = draw.textbbox((0,0), first, font=font)[2] if first else 0
        split_x = min(THUMB_W-260, max(0, first_w+52))
        draw.rectangle([0, band_y, split_x, THUMB_H], fill=(7,8,10,248))
        draw.rectangle([split_x, band_y, THUMB_W, THUMB_H], fill=(199,42,45,248))
        if first:
            draw.text((24, band_y+36), first, font=font, fill=(255,255,255,255), stroke_width=2, stroke_fill=(0,0,0,255))
        if second:
            draw.text((split_x+16, band_y+36), second, font=font, fill=(255,255,255,255), stroke_width=2, stroke_fill=(0,0,0,255))
    badge = (config.get("duration_badge") or "").strip()
    if badge:
        draw = ImageDraw.Draw(canvas)
        font = _find_zh_bold_font(30, family)
        box = draw.textbbox((0,0), badge, font=font)
        x, y = THUMB_W-(box[2]-box[0])-28, THUMB_H-(box[3]-box[1])-24
        draw.rounded_rectangle([x-12,y-8,THUMB_W-12,THUMB_H-8], radius=8, fill=(8,10,14,230))
        draw.text((x,y), badge, font=font, fill=(255,255,255,255))


def _render_cinema_impact(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
) -> None:
    """Render Template 2: 'cinema_impact' (台灣知識型百萬YTR大字風)."""
    primary_rgba = _hex_to_rgba(config.get("primary_color", "#FFE600"), 255)
    secondary_rgba = _hex_to_rgba(config.get("secondary_color", "#FFFFFF"), 255)
    font_family = config.get("font_family")
    font_weight = config.get("font_weight", "bold")
    title_scale = float(config.get("title_scale", 1.0))

    top_kicker = (config.get("top_kicker") if config.get("top_kicker") is not None else "深度調查報告").strip()
    main_title = (config.get("main_title") if config.get("main_title") is not None else "真相大公開").strip()
    left_line1 = (config.get("left_line1") or "").strip()
    right_line1 = (config.get("right_line1") or "").strip()
    left_line2 = (config.get("left_line2") or "").strip()
    right_line2 = (config.get("right_line2") or "").strip()

    # Layout bounds: 1280 x 720 HD screen
    margin_x = 44
    avail_w = THUMB_W - margin_x * 2  # 1192px safe width
    safe_bottom = THUMB_H - 42        # 678px safe bottom (above YouTube timestamp badge)

    # Resolve subtitle lines
    sub_lines: list[str] = []
    if left_line1 and right_line1 and not left_line2 and not right_line2 and (len(left_line1) + len(right_line1) > 16):
        # Long single pair: split into 2 lines for much better readability
        sub_lines = [left_line1, right_line1]
    else:
        l1 = " ｜ ".join(x for x in [left_line1, right_line1] if x)
        l2 = " ｜ ".join(x for x in [left_line2, right_line2] if x)
        if l1:
            sub_lines.append(l1)
        if l2:
            sub_lines.append(l2)

    has_any_text = bool(top_kicker or main_title or sub_lines)

    # 1. Main Title sizing & wrapping
    dummy = Image.new("RGBA", (10, 10))
    d_draw = ImageDraw.Draw(dummy)

    title_lines = [l.strip() for l in main_title.splitlines() if l.strip()] if main_title else []
    if not title_lines and main_title:
        title_lines = [main_title]

    if title_lines:
        max_chars = max(len(l) for l in title_lines)
        if len(title_lines) == 1:
            if max_chars <= 4:
                base_sz = 160
            elif max_chars <= 6:
                base_sz = 142
            elif max_chars <= 8:
                base_sz = 125
            elif max_chars <= 10:
                base_sz = 110
            else:
                base_sz = max(65, int(1120 / max_chars))
        else:
            base_sz = max(60, min(120, int(980 / max_chars)))

        sz = int(round(base_sz * title_scale))
        tracking = 6 if sz >= 120 else (4 if sz >= 90 else 2)

        # Horizontally fit every line with auto-shrink
        while sz > 45:
            t_font = _find_zh_font(sz, weight=font_weight, font_family=font_family)
            fits = True
            for tl in title_lines:
                chars = list(tl)
                lw = sum(d_draw.textbbox((0, 0), ch, font=t_font)[2] - d_draw.textbbox((0, 0), ch, font=t_font)[0] for ch in chars) + tracking * max(0, len(chars) - 1)
                if lw > avail_w:
                    fits = False
                    break
            if fits:
                break
            sz -= 3

        title_font = _find_zh_font(sz, weight=font_weight, font_family=font_family)
        line_heights = []
        for tl in title_lines:
            bb = d_draw.textbbox((0, 0), tl, font=title_font)
            line_heights.append(bb[3] - bb[1])
        line_spacing = int(sz * 0.18)
        total_title_h = sum(line_heights) + line_spacing * (len(title_lines) - 1)

        # Vertical anchor for main title
        if not sub_lines:
            title_start_y = min(500, safe_bottom - total_title_h - 25)
        else:
            title_start_y = safe_bottom - total_title_h - 12
    else:
        title_font = None
        sz = 0
        tracking = 0
        total_title_h = 0
        line_heights = []
        line_spacing = 0
        title_start_y = safe_bottom

    # 2. Subtitle sizing & positioning
    sub_font = None
    sub_line_height = 0
    if sub_lines:
        sub_sz = 34 if len(sub_lines) >= 2 else 38
        while sub_sz > 22:
            s_font = _find_zh_bold_font(sub_sz, font_family=font_family)
            fits = True
            for sl in sub_lines:
                s_chars = list(sl)
                sw = sum(d_draw.textbbox((0, 0), ch, font=s_font)[2] - d_draw.textbbox((0, 0), ch, font=s_font)[0] for ch in s_chars) + 4 * max(0, len(s_chars) - 1)
                if sw > avail_w:
                    fits = False
                    break
            if fits:
                sub_font = s_font
                break
            sub_sz -= 2
        if sub_font is None:
            sub_font = _find_zh_bold_font(22, font_family=font_family)
        s_bb = d_draw.textbbox((0, 0), "測試Ay", font=sub_font)
        sub_line_height = s_bb[3] - s_bb[1]

    # Calculate subtitle Y positions above main title
    sub_y_positions = []
    if sub_lines:
        gap_to_title = 24
        cur_y = title_start_y - gap_to_title - sub_line_height
        if len(sub_lines) == 1:
            sub_y_positions = [cur_y]
        elif len(sub_lines) == 2:
            gap_between = 14
            sub_y_positions = [cur_y - gap_between - sub_line_height, cur_y]

    # 3. Dynamic atmospheric gradient bar for heavy readability
    if has_any_text:
        top_text_y = sub_y_positions[0] if sub_y_positions else (title_start_y if title_lines else THUMB_H // 2)
        grad_start = max(180, min(THUMB_H // 2, top_text_y - 65))
        grad = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        g_draw = ImageDraw.Draw(grad)
        for y in range(grad_start, THUMB_H):
            ratio = (y - grad_start) / (THUMB_H - grad_start)
            alpha = int(220 * (ratio ** 1.25))
            g_draw.line([(0, y), (THUMB_W, y)], fill=(8, 10, 15, alpha))
        canvas.alpha_composite(grad)

    # 4. Top-left Pill Badge (centered & auto-fitted)
    if top_kicker:
        k_sz = 26
        k_font = _find_zh_bold_font(k_sz, font_family=font_family)
        while k_sz > 18:
            k_font = _find_zh_bold_font(k_sz, font_family=font_family)
            k_bb = d_draw.textbbox((0, 0), top_kicker, font=k_font, stroke_width=1)
            kw = k_bb[2] - k_bb[0]
            if kw + 44 <= avail_w:
                break
            k_sz -= 2

        k_bb = d_draw.textbbox((0, 0), top_kicker, font=k_font, stroke_width=1)
        kw = k_bb[2] - k_bb[0]
        kh = k_bb[3] - k_bb[1]
        pw = kw + 36
        ph = kh + 20
        px = margin_x
        py = 36

        pill = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        p_draw = ImageDraw.Draw(pill)
        p_draw.rounded_rectangle([px, py, px + pw, py + ph], radius=8, fill=primary_rgba)
        tx = px + (pw - kw) // 2 - k_bb[0]
        ty = py + (ph - kh) // 2 - k_bb[1]
        p_draw.text((tx, ty), top_kicker, font=k_font, fill=(12, 14, 18, 255), stroke_width=1, stroke_fill=(12, 14, 18, 255))
        canvas.alpha_composite(pill)

    # 5. Draw Subtitles
    for i, s_line in enumerate(sub_lines):
        sy = sub_y_positions[i]
        alpha = 255 if i == 0 else 235
        _draw_tracked_text(
            canvas,
            s_line,
            y=sy,
            font=sub_font,
            fill_rgba=(*secondary_rgba[:3], alpha),
            align="left",
            x_left=margin_x,
            x_right=margin_x + avail_w,
            tracking=4,
            stroke_width=0,
            shadow_alpha=220,
            shadow_offset=(0, 3),
            backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)),
        )

    # 6. Draw Giant Bottom Headline
    if title_lines:
        stroke_w = 1 if font_weight == "heavy" else 0
        cur_ty = title_start_y
        for i, tl in enumerate(title_lines):
            _draw_tracked_text(
                canvas,
                tl,
                y=cur_ty,
                font=title_font,
                fill_rgba=primary_rgba,
                align="left",
                x_left=margin_x,
                x_right=margin_x + avail_w,
                tracking=tracking,
                stroke_width=stroke_w,
                shadow_alpha=230,
                shadow_offset=(0, 6),
                backdrop_opacity=int(config.get("title_backdrop_opacity", 0)),
            )
            cur_ty += line_heights[i] + line_spacing

    # 7. Optional Corner Badge
    badge_text = (config.get("duration_badge") or "").strip()
    if badge_text:
        b_font = _find_zh_bold_font(30, font_family=font_family)
        b_bb = d_draw.textbbox((0, 0), badge_text, font=b_font)
        bw = (b_bb[2] - b_bb[0]) + 32
        bh = (b_bb[3] - b_bb[1]) + 20
        bx = THUMB_W - bw - margin_x
        by = safe_bottom - bh
        b_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        bl_draw = ImageDraw.Draw(b_layer)
        bl_draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=8, fill=(15, 18, 20, 220))
        bl_draw.text((bx + 16, by + 10), badge_text, font=b_font, fill=(255, 255, 255, 255))
        canvas.alpha_composite(b_layer)

    # 8. Optional Subject Depth Overlap
    if config.get("subject_overlap", False) and main_title:
        _apply_subject_depth_overlap(canvas, bg_processed, strength=float(config.get("overlap_strength", 0.75)))


def _render_minimal_poster(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
) -> None:
    """Render Template 3: 'minimal_poster' (電影海報極簡置中風)."""
    primary_rgba = _hex_to_rgba(config.get("primary_color", "#00E626"), 255)
    secondary_rgba = _hex_to_rgba(config.get("secondary_color", "#FFFFFF"), 255)
    top_kicker = (config.get("top_kicker") if config.get("top_kicker") is not None else "特別企劃").strip()
    main_title = (config.get("main_title") if config.get("main_title") is not None else "核心解密").strip()
    left_line1 = (config.get("left_line1") or "").strip()
    right_line1 = (config.get("right_line1") or "").strip()
    left_line2 = (config.get("left_line2") or "").strip()
    right_line2 = (config.get("right_line2") or "").strip()

    if top_kicker:
        font_family = config.get("font_family")
        k_font = _find_zh_font(30, weight="regular", font_family=font_family)
        _draw_tracked_text(
            canvas,
            top_kicker,
            y=165,
            font=k_font,
            fill_rgba=(255, 255, 255, 235),
            align="center",
            x_left=80,
            x_right=THUMB_W - 80,
            tracking=12,
            stroke_width=0,
            shadow_alpha=200,
            backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)),
        )

    if main_title:
        n_chars = max(1, len(main_title))
        title_scale = float(config.get("title_scale", 1.0))
        sz = min(240, max(110, int(round((1050 / max(4, n_chars)) * title_scale))))
        font_weight = config.get("font_weight", "bold")
        t_font = _find_zh_font(sz, weight=font_weight, font_family=font_family)
        stroke_w = 1 if font_weight == "heavy" else 0
        _draw_tracked_text(
            canvas,
            main_title,
            y=235,
            font=t_font,
            fill_rgba=primary_rgba,
            align="center",
            x_left=40,
            x_right=THUMB_W - 40,
            tracking=14,
            stroke_width=stroke_w,
            shadow_alpha=210,
            shadow_offset=(0, 6),
            backdrop_opacity=int(config.get("title_backdrop_opacity", 0)),
        )

    # Bottom subtitle lines (Supports 3A/4A Line 1 and 3B/4B Line 2)
    b_line1 = "   •   ".join(x for x in [left_line1, right_line1] if x)
    b_line2 = "   •   ".join(x for x in [left_line2, right_line2] if x)
    if b_line1 and b_line2:
        b_font = _find_zh_font(38, weight="regular", font_family=font_family)
        _draw_tracked_text(
            canvas,
            b_line1,
            y=480,
            font=b_font,
            fill_rgba=(*secondary_rgba[:3], 245),
            align="center",
            x_left=60,
            x_right=THUMB_W - 60,
            tracking=6,
            stroke_width=0,
            shadow_alpha=200,
            backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)),
        )
        _draw_tracked_text(
            canvas,
            b_line2,
            y=538,
            font=b_font,
            fill_rgba=(*secondary_rgba[:3], 230),
            align="center",
            x_left=60,
            x_right=THUMB_W - 60,
            tracking=6,
            stroke_width=0,
            shadow_alpha=200,
            backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)),
        )
    elif b_line1 or b_line2:
        b_font = _find_zh_font(42, weight="regular")
        _draw_tracked_text(
            canvas,
            b_line1 or b_line2,
            y=505,
            font=b_font,
            fill_rgba=(*secondary_rgba[:3], 245),
            align="center",
            x_left=60,
            x_right=THUMB_W - 60,
            tracking=6,
            stroke_width=0,
            shadow_alpha=200,
            backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)),
        )


def _render_indie_mv_film(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
    project: Any = None,
) -> None:
    """Render Template 5: 'indie_mv_film' (獨立樂團電影字卡風 — 美秀集團《做夢的人》同款)."""
    primary_rgba = _hex_to_rgba(config.get("primary_color", "#FED631"), 255)
    secondary_rgba = _hex_to_rgba(config.get("secondary_color", "#FFFFFF"), 255)
    font_family = config.get("font_family") or "genyo_min"

    main_title = (config.get("main_title") if config.get("main_title") is not None else "做夢的人").strip()
    en_title = (config.get("top_kicker") if config.get("top_kicker") is not None else (config.get("en_title") if config.get("en_title") is not None else "DREAMERS")).strip()
    title_scale = float(config.get("title_scale", 1.0))

    if main_title:
        # Bottom vignette for text contrast
        vignette = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
        v_draw = ImageDraw.Draw(vignette)
        for y in range(int(THUMB_H * 0.70), THUMB_H):
            ratio = max(0.0, min(1.0, (y - THUMB_H * 0.70) / (THUMB_H * 0.30)))
            alpha = int(140 * (ratio ** 1.3))
            v_draw.line([(0, y), (THUMB_W, y)], fill=(6, 8, 10, alpha))
        canvas.alpha_composite(vignette)

        # 1. Giant Songti Main Title (e.g. 做夢的人)
        n_chars = max(1, len(main_title))
        if n_chars <= 4:
            title_sz = 265
            scale_y = 1.18
        elif n_chars == 5:
            title_sz = 220
            scale_y = 1.15
        elif n_chars == 6:
            title_sz = 185
            scale_y = 1.12
        else:
            title_sz = max(110, int(1000 / n_chars))
            scale_y = 1.08

        title_sz = int(round(title_sz * title_scale))
        title_font = _find_zh_font(title_sz, weight="bold", font_family=font_family)

        dummy = Image.new("RGBA", (10, 10))
        d_draw = ImageDraw.Draw(dummy)
        char_boxes = []
        for c in main_title:
            bb = d_draw.textbbox((0, 0), c, font=title_font)
            char_boxes.append((bb[2] - bb[0], bb[3] - bb[1], bb[0], bb[1]))

        margin_x = 42
        avail_w = THUMB_W - margin_x * 2
        total_raw_w = sum(b[0] for b in char_boxes)
        gap = (avail_w - total_raw_w) / max(1, (n_chars - 1)) if n_chars > 1 else 0

        title_y = 28
        cur_x = margin_x
        _draw_text_backplate(canvas, (margin_x, title_y, THUMB_W - margin_x, title_y + int(title_sz * scale_y)), int(config.get("title_backdrop_opacity", 0)), padding=(12, 8))

        for i, c in enumerate(main_title):
            cw, ch, ox, oy = char_boxes[i]
            char_img = Image.new("RGBA", (cw + 24, ch + 24), (0, 0, 0, 0))
            ci_draw = ImageDraw.Draw(char_img)
            ci_draw.text((12 - ox, 12 - oy + 3), c, font=title_font, fill=(0, 0, 0, 175))
            ci_draw.text((12 - ox, 12 - oy), c, font=title_font, fill=primary_rgba)

            stretched_h = int(round(char_img.height * scale_y))
            char_stretched = char_img.resize((char_img.width, stretched_h), Image.Resampling.BICUBIC)

            canvas.alpha_composite(char_stretched, (int(round(cur_x - 12)), title_y))
            cur_x += cw + gap

    # 2. English Title (DREAMERS)
    if en_title:
        en_sz = int(round(50 * title_scale))
        en_font = _find_zh_font(en_sz, weight="regular", font_family=font_family)
        en_y = int(round(title_y + (title_sz * scale_y) + 16))
        _draw_tracked_text(canvas, en_title.upper(), en_y, en_font, primary_rgba, align="center", tracking=12, shadow_alpha=180, backdrop_opacity=int(config.get("subtext_backdrop_opacity", 0)))

    # 3. Symmetrical 3-Column Film / MV Credits
    c_role_font = _find_zh_font(21, weight="regular", font_family=font_family)
    c_name_font = _find_zh_font(25, weight="bold", font_family=font_family)

    col1_role = config.get("col1_role") or "詞曲"
    col1_name = config.get("left_line1") or config.get("col1_name") or "李威"
    col2_role = config.get("col2_role") or "編曲"
    col2_name = config.get("right_line1") or config.get("col2_name") or "美秀集團"
    col3_role = config.get("col3_role") or "導演"
    col3_name = config.get("left_line2") or config.get("col3_name") or "劉立"

    # If project context exists, adapt role defaults intelligently if not provided
    if project and not config.get("left_line1") and not config.get("col1_name"):
        col1_role = "核心企劃"
        col1_name = getattr(project.data, "id", "AI STUDIO")[:12]
        col2_role = "技術陣容"
        col2_name = "IEEE 802.11bt"
        col3_role = "視覺導演"
        col3_name = "AIVC STUDIO"

    cols = [
        (int(THUMB_W * 0.22), col1_role, col1_name),
        (int(THUMB_W * 0.50), col2_role, col2_name),
        (int(THUMB_W * 0.78), col3_role, col3_name),
    ]

    c_draw = ImageDraw.Draw(canvas)
    base_cy = 626

    for cx, role, name in cols:
        if role:
            bb = c_draw.textbbox((0, 0), role, font=c_role_font)
            rw = bb[2] - bb[0]
            rx = cx - rw // 2
            _draw_text_backplate(canvas, (rx, base_cy + 2, rx + rw, base_cy + 2 + (bb[3] - bb[1])), int(config.get("subtext_backdrop_opacity", 0)), padding=(5, 3), radius=5)
            c_draw.text((rx, base_cy + 2), role, font=c_role_font, fill=(0, 0, 0, 190))
            c_draw.text((rx, base_cy), role, font=c_role_font, fill=secondary_rgba)
        if name:
            bb = c_draw.textbbox((0, 0), name, font=c_name_font)
            nw = bb[2] - bb[0]
            nx = cx - nw // 2
            _draw_text_backplate(canvas, (nx, base_cy + 27, nx + nw, base_cy + 27 + (bb[3] - bb[1])), int(config.get("subtext_backdrop_opacity", 0)), padding=(5, 3), radius=5)
            c_draw.text((nx, base_cy + 29), name, font=c_name_font, fill=(0, 0, 0, 190))
            c_draw.text((nx, base_cy + 27), name, font=c_name_font, fill=secondary_rgba)

    # Optional subject depth overlap
    if config.get("subject_overlap", True):
        overlap_str = float(config.get("overlap_strength", 0.78))
        _apply_subject_depth_overlap(canvas, bg_processed, strength=overlap_str)


def _render_hiphop_mv_3d(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
    project: Any = None,
) -> None:
    """Render Template 4: 'hiphop_mv_3d' (嘻哈MV 3D立體字卡風 — Dr. Beauty 同款)."""
    primary_color = _hex_to_rgba(config.get("primary_color", "#FFD000"), 255)
    secondary_color = _hex_to_rgba(config.get("secondary_color", "#EA580C"), 255)
    kicker_color = _hex_to_rgba(config.get("kicker_color", "#FFD000"), 255)
    font_family = config.get("font_family")
    font_weight = config.get("font_weight", "bold")

    top_kicker = (config.get("top_kicker") if config.get("top_kicker") is not None else "").strip()
    main_title = (config.get("main_title") if config.get("main_title") is not None else "核心解密").strip()
    left_1 = (config.get("left_line1") or "").strip()
    right_1 = (config.get("right_line1") or "").strip()
    left_2 = (config.get("left_line2") or "").strip()
    right_2 = (config.get("right_line2") or "").strip()

    if not main_title:
        return

    # 1. Warm amber ambient spotlight glow behind title
    radial = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    r_draw = ImageDraw.Draw(radial)
    cx, cy = int(THUMB_W * 0.44), int(THUMB_H * 0.38)
    max_r = int(THUMB_W * 0.65)
    for r in range(max_r, 0, -20):
        alpha = int(48 * (1.0 - r / max_r) ** 1.6)
        r_draw.ellipse([cx - r, cy - int(r * 0.8), cx + r, cy + int(r * 0.8)], fill=(255, 145, 0, alpha))
    canvas.alpha_composite(radial)

    # 2. Text scratch layer for slanted 3D title block
    SLANT_ANGLE = -5.8
    SW, SH = 1500, 800
    t_layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(t_layer)

    n_chars = max(1, len(main_title))
    if n_chars <= 4:
        title_sz = 195
    elif n_chars == 5:
        title_sz = 175
    elif n_chars == 6:
        title_sz = 155
    else:
        title_sz = max(115, int(880 / n_chars))

    title_scale = float(config.get("title_scale", 1.0))
    title_sz = int(round(title_sz * title_scale))

    # Auto-fit title_sz if main_title is long to avoid rotating off-screen
    while title_sz > 55:
        test_font = _find_zh_font(title_sz, weight="heavy" if font_weight in ("heavy", "bold") else font_weight, font_family=font_family)
        tb = t_draw.textbbox((0, 0), main_title, font=test_font, stroke_width=4)
        if (tb[2] - tb[0]) <= 1120:
            break
        title_sz -= 4

    title_font = _find_zh_font(title_sz, weight="heavy" if font_weight in ("heavy", "bold") else font_weight, font_family=font_family)
    kicker_font = _find_zh_font(int(round(title_sz * 0.26)), weight="bold", font_family=font_family)
    sub_lg_font = _find_zh_font(int(round(title_sz * 0.36)), weight="bold", font_family=font_family)
    sub_sm_font = _find_zh_font(int(round(title_sz * 0.20)), weight="bold", font_family=font_family)

    start_x = 180
    title_y = 190

    t_bbox = t_draw.textbbox((0, 0), main_title, font=title_font, stroke_width=4)
    tw = t_bbox[2] - t_bbox[0]
    th = t_bbox[3] - t_bbox[1]

    # Top Kicker
    if top_kicker:
        k_bbox = t_draw.textbbox((0, 0), top_kicker, font=kicker_font, stroke_width=2)
        kw = k_bbox[2] - k_bbox[0]
        kx = start_x + max(40, int((tw - kw) * 0.55))
        ky = title_y - int(title_sz * 0.30)
        _draw_text_backplate(t_layer, (kx + k_bbox[0], ky + k_bbox[1], kx + k_bbox[2], ky + k_bbox[3]), int(config.get("subtext_backdrop_opacity", 0)))
        for kd in range(10, 0, -1):
            ox = kx - int(kd * 0.8)
            oy = ky + int(kd * 0.8)
            t_draw.text((ox, oy), top_kicker, font=kicker_font, fill=(75, 40, 0, 230), stroke_width=2, stroke_fill=(30, 15, 0, 230))
        t_draw.text((kx, ky), top_kicker, font=kicker_font, fill=kicker_color, stroke_width=2, stroke_fill=(35, 18, 0, 255))

    # Soft warm neon aura behind main title
    glow = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.text((start_x, title_y), main_title, font=title_font, fill=(255, 160, 0, 210), stroke_width=14, stroke_fill=(255, 140, 0, 190))
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    t_layer.alpha_composite(glow)

    # 3D Block Extrusion: Solid, smooth stepping (0.5px step, down-left dx=-0.85, dy=1.10)
    EXTRUDE_DEPTH = 24
    steps = int(EXTRUDE_DEPTH * 2)
    for s in range(steps, 0, -1):
        prog = s / steps
        r = int(45 + (185 - 45) * (1.0 - prog))
        g = int(24 + (115 - 24) * (1.0 - prog))
        b = int(0 + (10 - 0) * (1.0 - prog))
        ox = start_x - int(round(s * 0.5 * 0.85))
        oy = title_y + int(round(s * 0.5 * 1.10))
        t_draw.text((ox, oy), main_title, font=title_font, fill=(r, g, b, 255), stroke_width=3, stroke_fill=(25, 12, 0, 255))

    # Deep shadow under 3D block
    shadow = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(shadow)
    sh_ox = start_x - int(round(EXTRUDE_DEPTH * 0.85)) - 4
    sh_oy = title_y + int(round(EXTRUDE_DEPTH * 1.10)) + 6
    sh_draw.text((sh_ox, sh_oy), main_title, font=title_font, fill=(0, 0, 0, 180), stroke_width=4, stroke_fill=(0, 0, 0, 180))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    t_layer = Image.alpha_composite(shadow, t_layer)
    t_draw = ImageDraw.Draw(t_layer)

    # Front Face of Main Title
    _draw_text_backplate(t_layer, t_draw.textbbox((start_x, title_y), main_title, font=title_font, stroke_width=3), int(config.get("title_backdrop_opacity", 0)), padding=(12, 8))
    t_draw.text((start_x, title_y), main_title, font=title_font, fill=primary_color, stroke_width=3, stroke_fill=(30, 15, 0, 255))

    # Subtitle cluster underneath
    sub_y = title_y + th + 32

    # Left hook / artist
    if left_1:
        _draw_text_backplate(t_layer, t_draw.textbbox((start_x + 60, sub_y + 8), left_1, font=sub_lg_font, stroke_width=2), int(config.get("subtext_backdrop_opacity", 0)))
        lg_glow = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        lg_draw = ImageDraw.Draw(lg_glow)
        lg_draw.text((start_x + 60, sub_y + 8), left_1, font=sub_lg_font, fill=(255, 150, 0, 200), stroke_width=8, stroke_fill=(255, 130, 0, 180))
        lg_glow = lg_glow.filter(ImageFilter.GaussianBlur(8))
        t_layer.alpha_composite(lg_glow)

        for d in range(12, 0, -1):
            prog = d / 12
            r = int(45 + 110 * (1.0 - prog))
            g = int(24 + 65 * (1.0 - prog))
            ox = start_x + 60 - int(round(d * 0.8))
            oy = sub_y + 8 + int(round(d * 1.0))
            t_draw.text((ox, oy), left_1, font=sub_lg_font, fill=(r, g, 0, 250), stroke_width=2, stroke_fill=(20, 10, 0, 250))
        t_draw.text((start_x + 60, sub_y + 8), left_1, font=sub_lg_font, fill=secondary_color, stroke_width=2, stroke_fill=(30, 15, 0, 255))

    # Right feat/credit stack
    l1_bbox = t_draw.textbbox((0, 0), left_1, font=sub_lg_font, stroke_width=2) if left_1 else (0, 0, 0, 0)
    l1_w = l1_bbox[2] - l1_bbox[0]
    stack_x = start_x + 60 + l1_w + 30

    stack_lines = [right_1, left_2, right_2]
    sy = sub_y - 12
    line_spacing = int(round(title_sz * 0.22))
    for line in stack_lines:
        if line:
            _draw_text_backplate(t_layer, t_draw.textbbox((stack_x, sy), line, font=sub_sm_font, stroke_width=1), int(config.get("subtext_backdrop_opacity", 0)))
            t_draw.text((stack_x + 2, sy + 2), line, font=sub_sm_font, fill=(15, 8, 0, 240), stroke_width=1)
            t_draw.text((stack_x, sy), line, font=sub_sm_font, fill=secondary_color, stroke_width=1, stroke_fill=(32, 16, 0, 255))
            sy += line_spacing

    rotated_text = t_layer.rotate(SLANT_ANGLE, resample=Image.Resampling.BICUBIC, expand=True)
    rx = (THUMB_W - rotated_text.width) // 2 - 25
    ry = (THUMB_H - rotated_text.height) // 2 - 45
    canvas.alpha_composite(rotated_text, (rx, ry))

    # 3. Cinematic Movie Billing Block (底部電影卡司演職員表)
    # Dark vignette gradient at bottom so billing credits always have AAA contrast
    grad = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(grad)
    for y in range(480, THUMB_H):
        alpha = int(225 * ((y - 480) / (THUMB_H - 480)) ** 1.2)
        g_draw.line([(0, y), (THUMB_W, y)], fill=(8, 6, 4, alpha))
    canvas.alpha_composite(grad)

    billing_font = _find_zh_font(12, weight="regular", font_family=font_family)
    custom_credits = config.get("billing_credits")
    if custom_credits and isinstance(custom_credits, list):
        credit_lines = custom_credits
    elif custom_credits and isinstance(custom_credits, str):
        credit_lines = [l.strip() for l in custom_credits.split("\n") if l.strip()]
    else:
        topic_hint = (getattr(project.data, "topic", "") if project and hasattr(project, "data") else "")[:20]
        credit_lines = [
            "DIRECTOR AI VIDEO STUDIO    PRODUCER YOUTUBE MASTERCLASS",
            f"TOPIC RESEARCH GEMINI FLASH    SYSTEM PIPELINE AIVC {topic_hint}".strip(),
            "VOICE ACTOR BLUE MAGPIE ROCM TTS    HARDWARE ACCELERATION AMD AMF",
            "VISUAL ART FLUX SCHNELL DML    AUDIO SOUND MIX 48KHZ STEREO",
            "SUBTITLE LIBASS ENGINE    SPECIAL PRESENTATION",
        ]

    by = 546
    c_draw = ImageDraw.Draw(canvas)
    for line in credit_lines:
        bbox = c_draw.textbbox((0, 0), line, font=billing_font)
        lw = bbox[2] - bbox[0]
        lx = (THUMB_W - lw) // 2 - 25
        _draw_text_backplate(canvas, (lx, by + bbox[1], lx + lw, by + bbox[3]), int(config.get("subtext_backdrop_opacity", 0)), padding=(5, 2), radius=4)
        c_draw.text((lx + 1, by + 1), line, font=billing_font, fill=(0, 0, 0, 200))
        c_draw.text((lx, by), line, font=billing_font, fill=secondary_color, stroke_width=0)
        by += 15

    # Square credit stamp box
    stamp_y = by + 6
    stamp_sz = 32
    stamp_x = (THUMB_W - stamp_sz) // 2 - 25
    c_draw.rectangle([stamp_x, stamp_y, stamp_x + stamp_sz, stamp_y + stamp_sz], outline=primary_color, width=1)
    stamp_font = _find_zh_font(11, weight="bold", font_family=font_family)
    stamp_text = config.get("stamp_text", "特別企劃")
    t1 = stamp_text[:2] if len(stamp_text) >= 2 else stamp_text
    t2 = stamp_text[2:4] if len(stamp_text) >= 4 else ""
    c_draw.text((stamp_x + 5, stamp_y + 2), t1, font=stamp_font, fill=primary_color)
    if t2:
        c_draw.text((stamp_x + 5, stamp_y + 15), t2, font=stamp_font, fill=primary_color)

    # 4. Circular Avatar Badge in Bottom-Right Corner
    if config.get("show_avatar_badge", True):
        avatar_path = None
        if config.get("avatar_path") and Path(config["avatar_path"]).exists():
            avatar_path = Path(config["avatar_path"])
        elif project and hasattr(project, "settings"):
            def_av = project.settings.get("default_avatar") or "Mini_V3"
            candidate = ROOT / "data" / "avatars" / def_av / "portrait.png"
            if candidate.exists():
                avatar_path = candidate
        if not avatar_path or not avatar_path.exists():
            for av_name in ("Mini_V3", "tsaotsao", "twinkle"):
                candidate = ROOT / "data" / "avatars" / av_name / "portrait.png"
                if candidate.exists():
                    avatar_path = candidate
                    break

        if avatar_path and avatar_path.exists():
            BADGE_RADIUS = 135
            BADGE_CX = THUMB_W - 135
            BADGE_CY = THUMB_H - 115

            badge_circle = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
            b_draw = ImageDraw.Draw(badge_circle)
            badge_bg_rgba = secondary_color if secondary_color else (235, 95, 20, 255)
            b_draw.ellipse(
                [BADGE_CX - BADGE_RADIUS, BADGE_CY - BADGE_RADIUS, BADGE_CX + BADGE_RADIUS, BADGE_CY + BADGE_RADIUS],
                fill=badge_bg_rgba,
            )
            canvas.alpha_composite(badge_circle)

            with Image.open(avatar_path) as im:
                av_img = ImageOps.exif_transpose(im).convert("RGBA")
            av_sz = BADGE_RADIUS * 2
            av_img = av_img.resize((av_sz, av_sz), Image.Resampling.LANCZOS)

            mask = Image.new("L", (av_sz, av_sz), 0)
            m_draw = ImageDraw.Draw(mask)
            m_draw.ellipse([0, 0, av_sz, av_sz], fill=255)

            av_box = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
            av_box.paste(av_img, (BADGE_CX - BADGE_RADIUS, BADGE_CY - BADGE_RADIUS), mask)
            canvas.alpha_composite(av_box)

            rim = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
            r_draw = ImageDraw.Draw(rim)
            r_draw.ellipse(
                [BADGE_CX - BADGE_RADIUS, BADGE_CY - BADGE_RADIUS, BADGE_CX + BADGE_RADIUS, BADGE_CY + BADGE_RADIUS],
                outline=primary_color,
                width=5,
            )
            canvas.alpha_composite(rim)


def _render_cinematic_cast(
    canvas: Image.Image,
    bg_processed: Image.Image,
    config: dict[str, Any],
    project: Any = None,
) -> None:
    """Render Template: 'cinematic_cast' (電影雙側全明星卡司風 — 台灣電影同款).
    
    Features:
    - Symmetrical dual-column cast billing flanking left and right edges
    - Classic heavy Traditional Chinese Songti / Mingti (源樣明體 / 思源宋體)
    - Full width justification for 2-character names to match 3-character width
    - Cinematic Vermilion / Orange-red palette (#FF4215)
    - Subtle bilateral darkening gradient on sides to guarantee contrast over any background
    - Optional subject depth overlap
    - Optional duration badge (e.g. "1:37" in bottom right corner)
    """
    primary_rgba = _hex_to_rgba(config.get("primary_color", "#FF4215"), 255)
    secondary_rgba = _hex_to_rgba(config.get("secondary_color", "#FFFFFF"), 255)
    shadow_color = (0, 0, 0, 205)
    font_family = config.get("font_family") or "genyo_min"
    font_weight = config.get("font_weight", "bold")
    title_scale = float(config.get("title_scale", 1.0))

    # 1. Parse Left & Right lines
    def _parse_lines(raw: Any) -> list[str]:
        if isinstance(raw, list):
            return [str(x).strip() for x in raw if str(x).strip()]
        if isinstance(raw, str) and raw.strip():
            lines = [line.strip() for line in raw.strip().splitlines() if line.strip()]
            if len(lines) == 1 and any(sep in lines[0] for sep in (" ", "、", ",", "/", "|")):
                lines = [p.strip() for p in re.split(r"[,、/| ]+", lines[0]) if p.strip()]
            return lines
        return []

    left_lines = _parse_lines(config.get("left_lines"))
    right_lines = _parse_lines(config.get("right_lines"))

    is_clear = bool(config.get("clear_text")) or (config.get("left_lines") == "" and config.get("right_lines") == "")
    if is_clear:
        return

    # Fallbacks from standard inputs if left_lines/right_lines are empty
    if not left_lines and config.get("left_lines") is None:
        candidates = []
        for k in ("left_line1", "left_line2", "top_kicker"):
            v = config.get(k)
            if v and str(v).strip():
                parts = [p.strip() for p in re.split(r"[,、/| \n]+", str(v).strip()) if p.strip()]
                candidates.extend(parts)
        left_lines = candidates

    if not right_lines and config.get("right_lines") is None:
        candidates = []
        for k in ("right_line1", "right_line2", "main_title"):
            v = config.get(k)
            if v and str(v).strip():
                parts = [p.strip() for p in re.split(r"[,、/| \n]+", str(v).strip()) if p.strip()]
                candidates.extend(parts)
        right_lines = candidates

    # Default iconic cast if still empty (matching user reference image)
    if not left_lines and config.get("left_lines") is None:
        left_lines = ["宋芸樺", "許光漢", "高捷", "李康生", "曾敬驊", "王淨"]
    if not right_lines and config.get("right_lines") is None:
        right_lines = ["邱澤", "桂綸鎂", "舒華", "葉芷妤", "張震", "林嘉欣"]

    if not left_lines and not right_lines:
        return

    # Limit to at most 8 lines per column to keep typography bold & legible
    left_lines = left_lines[:8]
    right_lines = right_lines[:8]

    # 2. Dynamic sizing & typography
    max_rows = max(len(left_lines), len(right_lines), 4)
    if max_rows <= 4:
        base_font_sz = 104
    elif max_rows == 5:
        base_font_sz = 94
    elif max_rows == 6:
        base_font_sz = 86
    elif max_rows == 7:
        base_font_sz = 76
    else:
        base_font_sz = 68

    font_sz = int(round(base_font_sz * title_scale))
    font = _find_zh_font(font_sz, weight=font_weight, font_family=font_family)

    target_col_w = int(font_sz * 3 + 12)
    left_margin = max(28, int(42 * title_scale))
    right_margin = max(28, int(42 * title_scale))
    left_x = left_margin
    right_x = THUMB_W - right_margin - target_col_w

    # 3. Subtle bilateral darkening on left and right borders for contrast
    vignette = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    v_draw = ImageDraw.Draw(vignette)
    side_w = int(target_col_w + left_margin + 50)
    for x in range(side_w):
        r = 1.0 - (x / float(side_w))
        alpha = int(95 * (r ** 1.4))
        v_draw.line([(x, 0), (x, THUMB_H)], fill=(0, 0, 0, alpha))
    for x in range(THUMB_W - side_w, THUMB_W):
        r = (x - (THUMB_W - side_w)) / float(side_w)
        alpha = int(95 * (r ** 1.4))
        v_draw.line([(x, 0), (x, THUMB_H)], fill=(0, 0, 0, alpha))
    canvas.alpha_composite(vignette)

    # 4. Vertical layout calculation
    top_y = 44
    bottom_y = THUMB_H - 44
    avail_h = bottom_y - top_y
    l_slot_h = avail_h / max(1, len(left_lines))
    r_slot_h = avail_h / max(1, len(right_lines))

    draw = ImageDraw.Draw(canvas)

    def _draw_cast_line(chars: list[str], base_x: int, y: int, target_w: int) -> None:
        n = len(chars)
        if n == 0:
            return
        font_bbox = draw.textbbox((base_x, y), "測", font=font)
        _draw_text_backplate(canvas, (base_x, font_bbox[1], base_x + target_w, font_bbox[3]), int(config.get("subtext_backdrop_opacity", 0)), padding=(6, 4), radius=6)
        if n == 1:
            bb = draw.textbbox((0, 0), chars[0], font=font)
            cw = bb[2] - bb[0]
            cx = base_x + (target_w - cw) // 2
            draw.text((cx, y + 2), chars[0], font=font, fill=shadow_color)
            draw.text((cx, y), chars[0], font=font, fill=secondary_rgba)
        elif n == 2:
            bb0 = draw.textbbox((0, 0), chars[0], font=font)
            cw0 = bb0[2] - bb0[0]
            bb1 = draw.textbbox((0, 0), chars[1], font=font)
            cw1 = bb1[2] - bb1[0]
            draw.text((base_x, y + 2), chars[0], font=font, fill=shadow_color)
            draw.text((base_x, y), chars[0], font=font, fill=secondary_rgba)
            x1 = base_x + target_w - cw1
            draw.text((x1, y + 2), chars[1], font=font, fill=shadow_color)
            draw.text((x1, y), chars[1], font=font, fill=secondary_rgba)
        elif n == 3:
            boxes = [draw.textbbox((0, 0), c, font=font) for c in chars]
            widths = [b[2] - b[0] for b in boxes]
            tot_w = sum(widths)
            gap = (target_w - tot_w) / 2
            cur_x = float(base_x)
            for i, c in enumerate(chars):
                draw.text((int(round(cur_x)), y + 2), c, font=font, fill=shadow_color)
                draw.text((int(round(cur_x)), y), c, font=font, fill=secondary_rgba)
                cur_x += widths[i] + gap
        else:
            # Scale down font for 4+ chars to fit column nicely
            scale = target_w / max(1.0, (n * font_sz * 0.95))
            sub_sz = max(38, int(font_sz * scale))
            sub_font = _find_zh_font(sub_sz, weight=font_weight, font_family=font_family)
            boxes = [draw.textbbox((0, 0), c, font=sub_font) for c in chars]
            widths = [b[2] - b[0] for b in boxes]
            tot_w = sum(widths)
            gap = (target_w - tot_w) / max(1, (n - 1)) if n > 1 else 0
            cur_x = float(base_x)
            sy = y + (font_sz - sub_sz) // 2
            for i, c in enumerate(chars):
                draw.text((int(round(cur_x)), sy + 2), c, font=sub_font, fill=shadow_color)
                draw.text((int(round(cur_x)), sy), c, font=sub_font, fill=secondary_rgba)
                cur_x += widths[i] + gap

    # Render left column
    for i, line_text in enumerate(left_lines):
        y = int(round(top_y + i * l_slot_h + (l_slot_h - font_sz) / 2))
        _draw_cast_line(list(line_text), left_x, y, target_col_w)

    # Render right column
    for i, line_text in enumerate(right_lines):
        y = int(round(top_y + i * r_slot_h + (r_slot_h - font_sz) / 2))
        _draw_cast_line(list(line_text), right_x, y, target_col_w)

    # 5. Optional corner duration badge (e.g. 1:37)
    duration_badge = config.get("duration_badge")
    if duration_badge and str(duration_badge).strip():
        badge_text = str(duration_badge).strip()
        badge_font = _find_zh_bold_font(22, font_family=font_family)
        bb = draw.textbbox((0, 0), badge_text, font=badge_font)
        bw = bb[2] - bb[0] + 16
        bh = bb[3] - bb[1] + 10
        bx = THUMB_W - bw - 20
        by = THUMB_H - bh - 20
        b_layer = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
        bl_draw = ImageDraw.Draw(b_layer)
        bl_draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=4, fill=(0, 0, 0, 215))
        bl_draw.text((bx + 8, by + 4), badge_text, font=badge_font, fill=(255, 255, 255, 245))
        canvas.alpha_composite(b_layer)

    # 6. Optional subject depth overlap
    if config.get("subject_overlap", True):
        overlap_str = float(config.get("overlap_strength", 0.78))
        _apply_subject_depth_overlap(canvas, bg_processed, strength=overlap_str)


def generate_thumbnail_copy_zh_tw(project, use_llm: bool = True) -> dict[str, str]:
    """Generate Traditional Mandarin Chinese (繁體中文) thumbnail copy from the project's topic and script."""
    topic = (
        getattr(project.data, "topic", None)
        or getattr(project.data, "title", None)
        or getattr(project.data, "id", None)
        or "AI 深度解析"
    ).strip()
    scenes = project.active_scenes()
    narration_sample = "\n".join(
        f"- Scene {s.scene_id}: {(s.narration or '')[:100]}" for s in scenes[:6]
    )

    if use_llm:
        try:
            from providers.llm import LLMClient
            llm_name = (
                project.data.settings.get("stage_models", {}).get("script")
                or project.settings.get("llm", {}).get("provider")
            )
            client = LLMClient("script", provider_override=llm_name, json_retries=2)
            prompt = f"""你是一位台灣百萬訂閱 YouTube 頻道的視覺總監，專門設計「手機 168×94 一秒可讀」的高點擊率 YouTube 縮圖（Thumbnail）。
請根據以下影片主題與旁白摘要，產出 **繁體中文（台灣習慣用語）** 的縮圖文案：

影片主題：{topic}
旁白摘要：
{narration_sample}

副標必須從旁白中提取具體人物、技術、事件、因果或反差，讓觀眾一眼知道這支影片獨有的看點；禁止「底層邏輯全拆解」、「完整脈絡公開」、「顛覆傳統認知」等空泛通用套話，也不要重複主標題。
【手機 168×94 極簡與防爆雷硬性規範】：
- 全圖最多 **3 個極簡文字區塊**，確保手機列表縮圖 1 秒內一眼可讀，切勿把影片標題整句照抄到縮圖上。
- 絕不在縮圖爆雷最終答案／黑馬人選；若為新聞或政治人物題材，構圖優先採用具辨識度的真實人物或衝突對比主體，而非與主題無關的泛用頭像。
1. "top_kicker": 簡短話題標籤（4～6個繁體中文字，例如：「藍牙斷線真相」「晶片霸權內幕」）
2. "main_title": 主標第 1 行鉤子（4～7個繁體中文字，例如：「花8千照樣斷？」「換機沒變快？」）
3. "left_line1": 主標第 2 行張力重點（4～6個繁體中文字，例如：「主機3大內鬼」「關鍵竟在這裡」）
4. "right_line1": 緞帶短標語（6～11個繁體中文字，供奶油森林綠緞帶版型使用，例如：「不是耳機壞 · 真兇在主機」）
5. "left_line2": ""（留空）
6. "right_line2": ""（留空）

請只回傳 JSON 格式，不要有任何其他文字：
{{
  "top_kicker": "...",
  "main_title": "...",
  "left_line1": "...",
  "left_line2": "",
  "right_line1": "...",
  "right_line2": ""
}}"""
            parsed = client.json(prompt, system="請只回傳合法 JSON 物件，所有文字必須使用台灣繁體中文。", temperature=0.6)
            if isinstance(parsed, dict) and parsed.get("main_title"):
                return {
                    "top_kicker": str(parsed.get("top_kicker") or "")[:8],
                    "main_title": str(parsed.get("main_title") or "核心大解密")[:8],
                    "left_line1": str(parsed.get("left_line1") or "")[:8],
                    "left_line2": "",
                    "right_line1": str(parsed.get("right_line1") or "")[:14],
                    "right_line2": "",
                }
        except Exception as ex:
            log.warning("LLM thumbnail copy generation fallback: %s", ex)

    # Smart deterministic Traditional Mandarin fallback (mobile-minimal <= 3 text blocks)
    clean_topic = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", topic)
    has_zh = bool(re.search(r"[\u4e00-\u9fff]", clean_topic))
    low = topic.lower()
    if "bluetooth" in low or "藍牙" in topic:
        kicker = "藍牙斷線真相"
        main_t = "花8千照樣斷？"
        l1 = "主機3大內鬼"
        r1 = "不是耳機壞 · 真兇在主機"
    elif has_zh:
        zh_only = "".join(re.findall(r"[\u4e00-\u9fff]", topic))
        kicker = "深度真相揭密"
        main_t = (zh_only[:4] + "真相？") if len(zh_only) >= 2 else "真相大解密？"
        l1 = "關鍵反差曝光"
        r1 = "重點一次看懂"
    else:
        kicker = "深度解析"
        main_t = "核心真相解密"
        l1 = "關鍵數據曝光"
        r1 = "重點一次看懂"

    return {
        "top_kicker": kicker,
        "main_title": main_t,
        "left_line1": l1,
        "left_line2": "",
        "right_line1": r1,
        "right_line2": "",
    }


def get_scene_visual_path(project, scene) -> Optional[Path]:
    """Return the absolute path to the actual visual representation of the scene.

    Priority:
    1. If scene has an animation clip / video clip (e.g. Remotion, AI video, avatar clip)
       or an MP4 exists in animation/{scene.tag}.mp4, extract/cache a high-quality 1080p frame
       from that clip so the thumbnail reflects the real video footage that is on screen.
    2. If scene has an image path and it exists, use that.
    3. If scene image file exists on disk (images/{scene.tag}.png), use that.
    """
    # 1. Animation clip / Video clip
    anim_clip = None
    if getattr(scene, "animation", None) and scene.animation.path:
        cand = project.abs(scene.animation.path)
        if cand and cand.exists():
            anim_clip = cand
    if not anim_clip:
        default_anim = project.path("animation", f"{scene.tag}.mp4")
        if default_anim.exists():
            anim_clip = default_anim

    if anim_clip and anim_clip.exists() and anim_clip.stat().st_size > 0:
        frames_dir = project.path("output", "scene_frames")
        frames_dir.mkdir(parents=True, exist_ok=True)
        frame_file = frames_dir / f"{scene.tag}.png"

        # Check if frame_file is already extracted and up-to-date
        if (
            frame_file.exists()
            and frame_file.stat().st_size > 0
            and frame_file.stat().st_mtime >= anim_clip.stat().st_mtime
        ):
            return frame_file

        # Extract frame using ffmpeg
        try:
            from rendering.ffmpeg_utils import ffmpeg_bin
            ff = ffmpeg_bin()
            if ff:
                import subprocess
                # Seek to 1.5s to ensure motion graphic cards / typography are fully visible
                cmd = [
                    ff, "-y",
                    "-ss", "00:00:01.500",
                    "-i", str(anim_clip),
                    "-vframes", "1",
                    "-update", "1",
                    str(frame_file),
                ]
                subprocess.run(cmd, capture_output=True, timeout=10)
                if frame_file.exists() and frame_file.stat().st_size > 0:
                    return frame_file
        except Exception as ex:
            log.warning("Could not extract frame from animation clip %s: %s", anim_clip, ex)

    # 2. Scene image
    if getattr(scene, "image", None) and scene.image.path:
        p_img = project.abs(scene.image.path)
        if p_img and p_img.exists() and p_img.stat().st_size > 0:
            return p_img

    # 3. Disk image fallback
    cand_img = project.path("images", f"{scene.tag}.png")
    if cand_img.exists() and cand_img.stat().st_size > 0:
        return cand_img

    return None


def resolve_background_image(project, bg_source: str = "auto") -> Image.Image:
    """Resolve the background image for the thumbnail from project scenes or custom upload."""
    def _open_upright(path: Path) -> Image.Image:
        with Image.open(path) as im:
            return ImageOps.exif_transpose(im).convert("RGB")

    # 1. Explicit custom image path inside project
    if bg_source in ("black", "dark", "matte_black", "studio_dark"):
        return Image.new("RGB", (THUMB_W, THUMB_H), (12, 10, 8))

    if bg_source and bg_source not in ("auto", "default"):
        if bg_source.startswith("scene_"):
            try:
                sid = int(bg_source.replace("scene_", ""))
                for s in project.scenes:
                    if s.scene_id == sid:
                        p = get_scene_visual_path(project, s)
                        if p and p.exists():
                            return _open_upright(p)
            except Exception:
                pass
        cand = project.path("output", bg_source)
        if cand.exists():
            return _open_upright(cand)
        abs_cand = Path(bg_source)
        if abs_cand.exists():
            return _open_upright(abs_cand)

    # 2. Custom uploaded background if saved
    custom_bg = project.path("output", "thumbnail_bg_custom.png")
    if bg_source == "custom" and custom_bg.exists():
        return _open_upright(custom_bg)

    # 3. First available completed scene visual from active scenes
    for s in project.active_scenes():
        p = get_scene_visual_path(project, s)
        if p and p.exists():
            return _open_upright(p)

    # 4. Any scene frame or scene image on disk
    frames_dir = project.path("output", "scene_frames")
    if frames_dir.exists():
        pngs = sorted(frames_dir.glob("scene_*.png"))
        if pngs:
            return _open_upright(pngs[0])

    img_dir = project.path("images")
    if img_dir.exists():
        pngs = sorted(img_dir.glob("scene_*.png"))
        if pngs:
            return _open_upright(pngs[0])

    # 4b. Custom uploaded background even when bg_source is "auto"
    if custom_bg.exists():
        return _open_upright(custom_bg)

    # 4c. Video Summary Studio / Remotion fallback: extract & cache a real frame from video clips
    video_candidates = []
    ra_dir = project.path("render_assets")
    if ra_dir.exists():
        video_candidates.extend(sorted(ra_dir.glob("scene-*.mp4")))
    for rel_vid in (
        ("source", "source.mp4"),
        ("output", "final.mp4"),
        ("final", f"{project.id}.mp4"),
        ("summary.mp4",),
    ):
        cand_v = project.path(*rel_vid)
        if cand_v.is_file():
            video_candidates.append(cand_v)
    for vid in video_candidates:
        try:
            import subprocess
            from core.ffmpeg import ffmpeg_bin

            frames_dir.mkdir(parents=True, exist_ok=True)
            cached = frames_dir / "scene_001.png"
            subprocess.run(
                [
                    ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", "3", "-i", str(vid), "-frames:v", "1", str(cached),
                ],
                check=False,
                capture_output=True,
                timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if cached.is_file():
                return _open_upright(cached)
        except Exception:
            continue

    # 5. Stylish fallback studio backdrop
    fallback = Image.new("RGB", (THUMB_W, THUMB_H), (28, 34, 42))
    return fallback


def render_project_thumbnail(
    project,
    options: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Render a 1280x720 YouTube thumbnail (縮圖) for the project and save metadata."""
    opts = dict(get_default_thumbnail_config())
    proj_cfg = project.data.settings.get("thumbnail_config") or {}
    if isinstance(proj_cfg, dict):
        opts.update({k: v for k, v in proj_cfg.items() if v is not None})
    if options:
        opts.update({k: v for k, v in options.items() if v is not None})

    # Populate Traditional Mandarin Chinese text if missing or requested
    is_clear_text = bool(opts.get("clear_text"))
    if is_clear_text:
        opts["clear_text"] = True
        opts["main_title"] = ""
        opts["top_kicker"] = ""
        opts["left_line1"] = ""
        opts["left_line2"] = ""
        opts["right_line1"] = ""
        opts["right_line2"] = ""
        opts["duration_badge"] = ""
        opts["left_lines"] = ""
        opts["right_lines"] = ""
        opts["stamp_text"] = ""
        opts.pop("auto_copy", None)
    elif opts.get("main_title") is None or opts.get("auto_copy"):
        copy_zh = generate_thumbnail_copy_zh_tw(project, use_llm=bool(opts.get("use_llm_copy", True)))
        for k, v in copy_zh.items():
            if not opts.get(k) or opts.get("auto_copy"):
                opts[k] = v
        if opts.get("default_top_kicker") and not (options or {}).get("top_kicker"):
            opts["top_kicker"] = str(opts["default_top_kicker"]).strip()
        opts.pop("auto_copy", None)
    elif opts.get("default_top_kicker") and not opts.get("top_kicker"):
        opts["top_kicker"] = str(opts["default_top_kicker"]).strip()

    template_id = opts.get("template", "editorial_chill")
    if template_id not in TEMPLATES:
        template_id = "editorial_chill"
    opts["template"] = template_id

    bg_source = opts.get("bg_source", "auto")
    raw_bg = resolve_background_image(project, bg_source=bg_source)
    cropped_bg = _cover_resize(raw_bg, THUMB_W, THUMB_H)

    darken = float(opts.get("darken", 0.20))
    grain = float(opts.get("grain", 0.032))
    if is_clear_text and (darken <= 0.02 or bg_source == "custom"):
        if darken <= 0.02:
            processed_bg = cropped_bg
        else:
            processed_bg = _apply_editorial_film_look(cropped_bg, darken=darken, grain_amount=grain)
    else:
        processed_bg = _apply_editorial_film_look(cropped_bg, darken=darken, grain_amount=grain)

    preset_key = opts.get("color_preset") or "random"
    random_flag = opts.get("random_color")
    # Only pick random if explicitly requested or if preset is "random" without an explicit False
    need_random_color = (
        bool(random_flag)
        or (preset_key == "random" and random_flag is not False)
        or not opts.get("primary_color")
        or opts.get("primary_color") == "random"
    )

    if need_random_color:
        rnd = select_random_high_contrast_colors(processed_bg, template_id=template_id, min_contrast=4.5)
        opts["primary_color"] = rnd["primary_color"]
        if not opts.get("secondary_color"):
            opts["secondary_color"] = rnd["secondary_color"]
        opts["kicker_color"] = rnd["kicker_color"]
        opts["color_preset"] = "random"
        opts["random_color"] = True
        opts["contrast_ratio"] = rnd["contrast_ratio"]
        opts["contrast_is_enough"] = rnd["is_enough"]
        opts["contrast_rating"] = rnd["rating"]
        opts["contrast_palette_name"] = rnd["name"]
        opts["bg_luminance"] = rnd["bg_luminance"]
        log.info(
            "Thumbnail auto-selected high contrast text color %s (%s, contrast ratio %.2f:1)",
            rnd["primary_color"],
            rnd["name"],
            rnd["contrast_ratio"],
        )
    else:
        opts["random_color"] = False
        if preset_key in COLOR_PRESETS and preset_key != "custom":
            preset = COLOR_PRESETS[preset_key]
            opts["primary_color"] = preset["primary"]
            if not opts.get("secondary_color"):
                opts["secondary_color"] = preset["secondary"]
            opts["kicker_color"] = preset["kicker"]
            palette_name = preset.get("label", preset_key)
        else:
            opts["color_preset"] = "custom"
            if not opts.get("secondary_color"):
                opts["secondary_color"] = opts.get("primary_color", "#FFFFFF")
            if not opts.get("kicker_color"):
                opts["kicker_color"] = opts.get("primary_color", "#FFFFFF")
            palette_name = f"自訂配色 ({opts.get('primary_color', '')})"

        c_info = check_text_contrast(opts["primary_color"], processed_bg, template_id=template_id)
        opts["contrast_ratio"] = c_info["contrast_ratio"]
        opts["contrast_is_enough"] = c_info["is_enough"]
        opts["contrast_rating"] = c_info["rating"]
        opts["contrast_palette_name"] = palette_name
        opts["bg_luminance"] = c_info["bg_luminance"]
        if not c_info["is_enough"]:
            log.warning(
                "Thumbnail primary text color %s has low contrast ratio %.2f:1 against background!",
                opts["primary_color"],
                c_info["contrast_ratio"],
            )

    canvas = processed_bg.convert("RGBA")

    if not is_clear_text:
        if template_id == "yellow_ink_graphic":
            _render_yellow_ink_graphic(canvas, cropped_bg, opts)
        elif template_id == "cream_emerald_editorial":
            _render_cream_emerald_editorial(canvas, cropped_bg, opts)
        elif template_id == "japanese_editorial":
            _render_japanese_editorial(canvas, opts)
        elif template_id in JAPANESE_BANNER_TEMPLATES:
            _render_japanese_banner(canvas, processed_bg, opts, template_id)
        elif template_id in ("documentary_split", "premium_product", "bottom_bar"):
            _render_reference_cover(canvas, processed_bg, opts, template_id)
        elif template_id == "youtube_editorial":
            _render_youtube_editorial(canvas, processed_bg, opts)
        elif template_id == "cinema_impact":
            _render_cinema_impact(canvas, processed_bg, opts)
        elif template_id == "minimal_poster":
            _render_minimal_poster(canvas, processed_bg, opts)
        elif template_id == "hiphop_mv_3d":
            _render_hiphop_mv_3d(canvas, processed_bg, opts, project=project)
        elif template_id == "indie_mv_film":
            _render_indie_mv_film(canvas, processed_bg, opts, project=project)
        elif template_id == "cinematic_cast":
            _render_cinematic_cast(canvas, processed_bg, opts, project=project)
        else:
            _render_editorial_chill(canvas, processed_bg, opts)

    out_dir = project.path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    thumb_path = out_dir / "thumbnail.png"
    final_rgb = canvas.convert("RGB")
    final_rgb.save(thumb_path, format="PNG", optimize=True)

    # Also save timestamped take in output/thumbnails/
    takes_dir = out_dir / "thumbnails"
    takes_dir.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    take_file = takes_dir / f"thumbnail_{ts}.png"
    final_rgb.save(take_file, format="PNG")

    # Sync dual-default style card file so Thumbnail Creator side-by-side preview stays current
    if template_id in DUAL_DEFAULT_THUMBNAIL_STYLES:
        style_file = takes_dir / f"style_{template_id}.png"
        final_rgb.save(style_file, format="PNG", optimize=True)

    # Persist config on project
    with project.lock:
        project.data.settings["thumbnail_config"] = opts
        project.data.outputs["thumbnail"] = project.rel(thumb_path)
        project.save()

    return {
        "status": "ok",
        "thumbnail_path": project.rel(thumb_path),
        "take_path": project.rel(take_file),
        "config": opts,
        "timestamp": ts,
    }


def render_sample_thumbnail(
    options: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Render a 1280x720 sample preview of the default thumbnail configuration for the Settings page."""
    from core.config import DATA_DIR, PROJECTS_DIR
    opts = dict(get_default_thumbnail_config())
    if options:
        opts.update({k: v for k, v in options.items() if v is not None})

    sample_defaults = {
        "top_kicker": (opts.get("default_top_kicker") or "藍牙斷線真相").strip(),
        "main_title": "花8千照樣斷？",
        "left_line1": "主機3大內鬼",
        "left_line2": "",
        "right_line1": "不是耳機壞 · 真兇在主機",
        "right_line2": "",
    }
    for k, v in sample_defaults.items():
        if k not in opts or opts.get(k) is None:
            opts[k] = v

    template_id = opts.get("template", "editorial_chill")
    if template_id not in TEMPLATES:
        template_id = "editorial_chill"
    opts["template"] = template_id

    bg_source = opts.get("bg_source", "auto")
    raw_bg = None
    if opts.get("bg_image_path"):
        bg_cand = Path(opts["bg_image_path"])
        if bg_cand.exists():
            with Image.open(bg_cand) as im:
                raw_bg = ImageOps.exif_transpose(im).convert("RGB")
    if raw_bg is None and bg_source in ("black", "dark", "matte_black", "studio_dark"):
        raw_bg = Image.new("RGB", (THUMB_W, THUMB_H), (12, 10, 8))
    if raw_bg is None:
        # Clean high-contrast cobalt tech studio graphic (avoids gray washout inside circular badges)
        raw_bg = Image.new("RGB", (THUMB_W, THUMB_H), (12, 34, 68))
        bg_draw = ImageDraw.Draw(raw_bg)
        cx, cy = int(THUMB_W * 0.50), int(THUMB_H * 0.48)
        max_r = int(THUMB_W * 0.62)
        for step in range(72, 0, -1):
            t = step / 72.0
            r = int(max_r * t)
            cr = int(12 + (46 - 12) * (1.0 - t) ** 1.3)
            cg = int(34 + (148 - 34) * (1.0 - t) ** 1.3)
            cb = int(68 + (214 - 68) * (1.0 - t) ** 1.3)
            bg_draw.ellipse([cx - r, cy - int(r * 0.9), cx + r, cy + int(r * 0.9)], fill=(cr, cg, cb))
        for rr, col in ((220, "#FDB800"), (160, "#48BD7B"), (100, "#7DD3FC")):
            bg_draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=8)
        bg_draw.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill="#FFFFFF", outline="#141210", width=6)

    cropped_bg = _cover_resize(raw_bg, THUMB_W, THUMB_H)
    darken = float(opts.get("darken", 0.20))
    grain = float(opts.get("grain", 0.032))
    processed_bg = _apply_editorial_film_look(cropped_bg, darken=darken, grain_amount=grain)

    preset_key = opts.get("color_preset") or "random"
    random_flag = opts.get("random_color")
    need_random_color = (
        bool(random_flag)
        or (preset_key == "random" and random_flag is not False)
        or not opts.get("primary_color")
        or opts.get("primary_color") == "random"
    )

    if need_random_color:
        rnd = select_random_high_contrast_colors(processed_bg, template_id=template_id, min_contrast=4.5)
        opts["primary_color"] = rnd["primary_color"]
        opts["secondary_color"] = rnd["secondary_color"]
        opts["kicker_color"] = rnd["kicker_color"]
        opts["color_preset"] = "random"
        opts["random_color"] = True
        opts["contrast_ratio"] = rnd["contrast_ratio"]
        opts["contrast_is_enough"] = rnd["is_enough"]
        opts["contrast_rating"] = rnd["rating"]
        opts["contrast_palette_name"] = rnd["name"]
    else:
        opts["random_color"] = False
        if preset_key in COLOR_PRESETS and preset_key != "custom":
            preset = COLOR_PRESETS[preset_key]
            opts["primary_color"] = preset["primary"]
            if not opts.get("secondary_color"):
                opts["secondary_color"] = preset["secondary"]
            opts["kicker_color"] = preset["kicker"]
            palette_name = preset.get("label", preset_key)
        else:
            opts["color_preset"] = "custom"
            if not opts.get("secondary_color"):
                opts["secondary_color"] = opts.get("primary_color", "#FFFFFF")
            if not opts.get("kicker_color"):
                opts["kicker_color"] = opts.get("primary_color", "#FFFFFF")
            palette_name = f"自訂配色 ({opts.get('primary_color', '')})"

        c_info = check_text_contrast(opts["primary_color"], processed_bg, template_id=template_id)
        opts["contrast_ratio"] = c_info["contrast_ratio"]
        opts["contrast_is_enough"] = c_info["is_enough"]
        opts["contrast_rating"] = c_info["rating"]
        opts["contrast_palette_name"] = palette_name

    canvas = processed_bg.convert("RGBA")
    if template_id == "yellow_ink_graphic":
        _render_yellow_ink_graphic(canvas, cropped_bg, opts)
    elif template_id == "cream_emerald_editorial":
        _render_cream_emerald_editorial(canvas, cropped_bg, opts)
    elif template_id == "japanese_editorial":
        _render_japanese_editorial(canvas, opts)
    elif template_id in JAPANESE_BANNER_TEMPLATES:
        _render_japanese_banner(canvas, processed_bg, opts, template_id)
    elif template_id in ("documentary_split", "premium_product", "bottom_bar"):
        _render_reference_cover(canvas, processed_bg, opts, template_id)
    elif template_id == "youtube_editorial":
        _render_youtube_editorial(canvas, processed_bg, opts)
    elif template_id == "cinema_impact":
        _render_cinema_impact(canvas, processed_bg, opts)
    elif template_id == "minimal_poster":
        _render_minimal_poster(canvas, processed_bg, opts)
    elif template_id == "hiphop_mv_3d":
        _render_hiphop_mv_3d(canvas, processed_bg, opts, project=None)
    elif template_id == "indie_mv_film":
        _render_indie_mv_film(canvas, processed_bg, opts, project=None)
    elif template_id == "cinematic_cast":
        _render_cinematic_cast(canvas, processed_bg, opts, project=None)
    else:
        _render_editorial_chill(canvas, processed_bg, opts)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    preview_path = DATA_DIR / "default_thumbnail_preview.png"
    canvas.convert("RGB").save(preview_path, format="PNG", optimize=True)
    ts = int(time.time() * 1000)
    return {
        "status": "ok",
        "thumbnail_url": f"/api/settings/thumbnail-preview-image?t={ts}",
        "thumbnail_path": str(preview_path),
        "config": opts,
    }


def render_ab_thumbnail_pack(project) -> dict[str, Any]:
    """Generate 3 distinct 1280x720 thumbnail variants (A / B / C) for YouTube Studio 'Test & Compare'.

    Preserves the project's primary output/thumbnail.png and thumbnail_config while exporting
    output/thumbnail_A.png, output/thumbnail_B.png, and output/thumbnail_C.png with mobile
    readability scores (168x94) so the creator can immediately run A/B/C testing in YouTube Studio.
    """
    import copy
    import shutil
    from core.growth_checklist import audit_mobile_thumbnail_readability

    primary_path = project.path("output", "thumbnail.png")
    backup_bytes = primary_path.read_bytes() if primary_path.is_file() else None
    orig_cfg = copy.deepcopy(project.data.settings.get("thumbnail_config"))

    variant_specs = [
        {
            "variant": "A",
            "label": "A｜高對比亮黃大字（潮流雜誌風）",
            "options": {"template": "editorial_chill", "color_preset": "cyber_yellow", "random_color": False},
        },
        {
            "variant": "B",
            "label": "B｜紅黃撞色衝擊（知識大字風）",
            "options": {"template": "cinema_impact", "color_preset": "crimson_pop", "random_color": False},
        },
        {
            "variant": "C",
            "label": "C｜白紅編輯高清晰（手機易讀風）",
            "options": {"template": "youtube_editorial", "color_preset": "electric_cyan", "random_color": False},
        },
    ]

    results: list[dict[str, Any]] = []
    ts = int(time.time() * 1000)
    try:
        for spec in variant_specs:
            v_key = spec["variant"]
            dest = project.path("output", f"thumbnail_{v_key}.png")
            render_project_thumbnail(project, options=dict(spec["options"]))
            if primary_path.is_file():
                shutil.copy2(str(primary_path), str(dest))
            mob_audit = audit_mobile_thumbnail_readability(dest)
            results.append({
                "variant": v_key,
                "label": spec["label"],
                "template": spec["options"]["template"],
                "color_preset": spec["options"]["color_preset"],
                "rel": project.rel(dest),
                "url": f"/media/{project.id}/{project.rel(dest)}?t={ts}",
                "mobile_readability": mob_audit,
            })
    finally:
        # Restore primary thumbnail & config so A/B pack generation is non-destructive
        if backup_bytes is not None:
            primary_path.write_bytes(backup_bytes)
        with project.lock:
            if orig_cfg is not None:
                project.data.settings["thumbnail_config"] = orig_cfg
            project.save()

    return {
        "status": "ok",
        "project_id": project.id,
        "variants": results,
    }


def _style_preset_for_template(template_id: str) -> str:
    if template_id == "yellow_ink_graphic":
        return "golden_ink"
    if template_id == "cream_emerald_editorial":
        return "cream_emerald"
    return "cyber_yellow"


def list_project_style_variants(project) -> list[dict[str, Any]]:
    """Return metadata & mobile readability audits for the dual default thumbnail styles."""
    from core.growth_checklist import audit_mobile_thumbnail_readability

    default_cfg = get_default_thumbnail_config()
    default_style = default_cfg.get("template") if default_cfg.get("template") in DUAL_DEFAULT_THUMBNAIL_STYLES else "yellow_ink_graphic"
    proj_cfg = project.data.settings.get("thumbnail_config") or {}
    active_template = proj_cfg.get("template") or default_style

    variants: list[dict[str, Any]] = []
    for style_id in DUAL_DEFAULT_THUMBNAIL_STYLES:
        path = project.path("output", "thumbnails", f"style_{style_id}.png")
        if not path.is_file():
            continue
        meta = TEMPLATES.get(style_id) or {}
        mtime_ms = int(path.stat().st_mtime * 1000)
        mob_audit = audit_mobile_thumbnail_readability(path)
        variants.append({
            "style_id": style_id,
            "label": meta.get("name", style_id),
            "description": meta.get("description", ""),
            "is_default": style_id == default_style,
            "active": style_id == active_template,
            "rel": project.rel(path),
            "url": f"/media/{project.id}/{project.rel(path)}?t={mtime_ms}",
            "mobile_readability": mob_audit,
        })
    return variants


def render_default_style_pair(
    project,
    options: Optional[dict[str, Any]] = None,
    *,
    preserve_active_primary: bool = False,
) -> dict[str, Any]:
    """Generate BOTH Style 2 (yellow_ink_graphic, default) and Style 3 (cream_emerald_editorial).

    Reuses the same copy & background so both options appear side-by-side in the Thumbnail Creator
    window with 1-click switching. When preserve_active_primary=True, existing output/thumbnail.png
    and thumbnail_config are preserved intact while any missing style_*.png cards are backfilled.
    """
    import copy
    import shutil

    default_cfg = get_default_thumbnail_config()
    primary_style = default_cfg.get("template") if default_cfg.get("template") in DUAL_DEFAULT_THUMBNAIL_STYLES else "yellow_ink_graphic"
    primary_path = project.path("output", "thumbnail.png")
    backup_bytes = primary_path.read_bytes() if (preserve_active_primary and primary_path.is_file()) else None
    orig_cfg = copy.deepcopy(project.data.settings.get("thumbnail_config"))

    base_opts = dict(default_cfg)
    if isinstance(orig_cfg, dict):
        base_opts.update({k: v for k, v in orig_cfg.items() if v is not None})
    if options:
        base_opts.update({k: v for k, v in options.items() if v is not None})

    # Ensure shared copy exists ONCE so both styles have identical copy (avoid double LLM calls)
    if not base_opts.get("clear_text") and (not base_opts.get("main_title") or base_opts.get("auto_copy")):
        copy_zh = generate_thumbnail_copy_zh_tw(project, use_llm=bool(base_opts.get("use_llm_copy", True)))
        for k, v in copy_zh.items():
            if not base_opts.get(k) or base_opts.get("auto_copy"):
                base_opts[k] = v
        if base_opts.get("default_top_kicker") and not (options or {}).get("top_kicker"):
            base_opts["top_kicker"] = str(base_opts["default_top_kicker"]).strip()
    base_opts.pop("auto_copy", None)
    base_opts["clear_text"] = False

    # Render alternate style first, then primary default last so primary becomes active output/thumbnail.png
    ordered_styles = [s for s in DUAL_DEFAULT_THUMBNAIL_STYLES if s != primary_style] + [primary_style]
    active_result: dict[str, Any] = {}
    try:
        for style_id in ordered_styles:
            style_file = project.path("output", "thumbnails", f"style_{style_id}.png")
            if preserve_active_primary and style_file.is_file():
                continue
            preset_key = _style_preset_for_template(style_id)
            preset = COLOR_PRESETS[preset_key]
            style_opts = dict(base_opts)
            style_opts.update({
                "template": style_id,
                "color_preset": preset_key,
                "primary_color": preset["primary"],
                "secondary_color": preset["secondary"],
                "kicker_color": preset["kicker"],
                "random_color": False,
                "clear_text": False,
            })
            active_result = render_project_thumbnail(project, options=style_opts)
    finally:
        if preserve_active_primary and backup_bytes is not None:
            primary_path.write_bytes(backup_bytes)
            with project.lock:
                if orig_cfg is not None:
                    project.data.settings["thumbnail_config"] = orig_cfg
                project.save()

    variants = list_project_style_variants(project)
    return {
        "status": "ok",
        "active_style": (project.data.settings.get("thumbnail_config") or {}).get("template", primary_style),
        "thumbnail_path": project.rel(primary_path) if primary_path.is_file() else active_result.get("thumbnail_path"),
        "config": project.data.settings.get("thumbnail_config") or active_result.get("config") or {},
        "style_variants": variants,
    }


def select_project_thumbnail_style(project, style_id: str) -> dict[str, Any]:
    """Activate one of the dual default styles as the project's primary output/thumbnail.png."""
    import shutil

    sid = (style_id or "").strip()
    if sid not in DUAL_DEFAULT_THUMBNAIL_STYLES:
        raise ValueError(f"不支援的預設縮圖風格：{sid}")

    style_file = project.path("output", "thumbnails", f"style_{sid}.png")
    preset_key = _style_preset_for_template(sid)
    preset = COLOR_PRESETS[preset_key]

    if not style_file.is_file():
        res = render_project_thumbnail(
            project,
            options={
                "template": sid,
                "color_preset": preset_key,
                "primary_color": preset["primary"],
                "secondary_color": preset["secondary"],
                "kicker_color": preset["kicker"],
                "random_color": False,
                "clear_text": False,
            },
        )
        cfg = res["config"]
    else:
        primary_path = project.path("output", "thumbnail.png")
        primary_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(style_file), str(primary_path))
        cfg = dict(get_default_thumbnail_config())
        existing = project.data.settings.get("thumbnail_config") or {}
        if isinstance(existing, dict):
            cfg.update({k: v for k, v in existing.items() if v is not None})
        cfg.update({
            "template": sid,
            "color_preset": preset_key,
            "primary_color": preset["primary"],
            "secondary_color": preset["secondary"],
            "kicker_color": preset["kicker"],
            "random_color": False,
            "clear_text": False,
        })
        with project.lock:
            project.data.settings["thumbnail_config"] = cfg
            project.data.outputs["thumbnail"] = project.rel(primary_path)
            project.save()

    return {
        "status": "ok",
        "style_id": sid,
        "thumbnail_path": str(project.path("output", "thumbnail.png")),
        "thumbnail_url": f"/media/{project.id}/output/thumbnail.png?t={int(time.time() * 1000)}",
        "config": cfg,
        "style_variants": list_project_style_variants(project),
    }


