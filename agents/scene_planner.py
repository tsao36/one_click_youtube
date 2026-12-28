"""Stage 3 - split narration into visual scenes (deterministic timing + LLM visual direction)."""
from __future__ import annotations

import random
import re

from core.logging_setup import log
from core.models import CAMERA_MOTIONS, Scene
from agents.script_writer import strip_narration_citation_markers, strip_narration_timing_headers
from core.narration_text import normalize_spoken_narration
from providers.llm import LLMClient
from rendering.ken_burns import choose_motions

SYSTEM = (
    "You are a documentary director and storyboard artist. For each narration line you design one strong, "
    "filmable still image that a text-to-image model can render. "
    "CRITICAL VISUAL RELEVANCE & CRISIS STORYTELLING: When narration describes outages, system crashes, failures, or paralyzed infrastructure (e.g. airports grounded, hospitals frozen, blue screens), design concrete, dramatic visual storytelling scenes (e.g. flight departure boards glowing red with CANCELLED notices, computers glowing with Blue Screen of Death, empty airport gates with abandoned luggage, darkened hospital corridors under emergency lights) rather than vague monochrome static or abstract floating tech boxes. "
    "RECURRING ENTITIES INTEGRITY: ONLY attach recurring entities if that character, object, or facility is physically and explicitly present in this specific shot. Never attach datacenter or server facility entities to public real-world scenes like airports, hospitals, streets, or offices. "
    "CRITICAL HUMAN ANATOMY & ERGONOMICS: When human subjects appear, enforce natural human ergonomics and biologically plausible biomechanics. "
    "Describe strictly ONE coherent physical action per character at a time with exactly two natural arms and two hands (never contradictory, overlapping gestures that generate 4 hands or extra limbs). "
    "CRITICAL FACIAL CLARITY & NON-IDENTICAL DIVERSITY: All human figures must have clear, detailed, recognizable facial features. "
    "When multiple people, children, crowds, or ensembles appear, explicitly depict distinct individual faces with diverse varied features, unique facial structures, different hairstyles, and varied appearances (strictly NO identical faces, no cloned faces, no duplicate twins or triplets, no same face syndrome). Each individual person must have a distinct facial structure, different haircut, and personal expression. "
    "Never ask for readable text, captions, logos or UI in images. "
    "CRITICAL 100% HISTORICAL & PERIOD ACCURACY: Every historical visual_description MUST explicitly specify all 3 pillars in context of the narration: "
    "(1) CHARACTER COSTUME & RANK VARIETY (exact century/culture armor, headgear, footwear, and plain rank-and-file troops vs. officers — no clone horned generals or cross-culture armor hybrids), "
    "(2) LITERAL PHYSICAL CONSTRUCTION OF PERIOD WEAPONS/BANNERS/PROPS (e.g., thin wooden cheek-stock matchlock tanegashima with no buttstock or magazine, tall narrow rectangular vertical nobori/sashimono banners with zero gibberish text, never flaming fantasy spears or European pennants), and "
    "(3) BACKGROUND VIEW MATCHING THE SCENE (exact terrain, fortifications, native foliage, time-of-day, weather, and troop orientation — e.g., standing bamboo take-taba shields on an earthwork rampart, not a WWI trench; cloth camp curtains, not a burning glass-window cabin). "
    "CRITICAL: All visual_description fields MUST be written strictly in ENGLISH even if narration is in Chinese or other languages, because the image generation models (SDXL) require English. "
    "Output only JSON."
)


def count_units(text: str) -> int:
    """Accurately count spoken units: CJK characters + Latin words."""
    cjk = len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text))
    if cjk > 0:
        latin_words = len(re.findall(r"[a-zA-Z0-9'-]+", re.sub(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", " ", text)))
        return cjk + latin_words
    return len(re.findall(r"\b[\w'-]+\b", text))


def split_sentences(text: str) -> list[str]:
    """Split text into sentences, strictly respecting quotation marks and brackets."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    # Track quote / bracket depth so punctuation inside quotes does NOT sever sentences
    open_quotes = {"「": "」", "『": "』", "“": "”", '"': '"', "（": "）", "(": ")", "《": "》", "【": "】"}
    close_quotes = {v: k for k, v in open_quotes.items()}

    quote_stack = []
    sentence_end_chars = set("。！？!?；;…\n")
    closing_quote_chars = set("」』”\"’')）》】")

    sentences = []
    current = []

    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        current.append(ch)

        # Update quotation balance
        if ch in open_quotes:
            if ch == '"' and quote_stack and quote_stack[-1] == '"':
                quote_stack.pop()
            else:
                quote_stack.append(ch)
        elif ch in close_quotes:
            expected_open = close_quotes[ch]
            if quote_stack and quote_stack[-1] == expected_open:
                quote_stack.pop()
            elif ch == '"' and not quote_stack:
                quote_stack.append(ch)

        # Only split if we are strictly outside all quotes and brackets
        if not quote_stack and ch in sentence_end_chars:
            # Consume any immediately following closing quote characters so they attach to this sentence
            while i + 1 < n and text[i + 1] in closing_quote_chars:
                i += 1
                current.append(text[i])
            s = "".join(current).strip()
            if s:
                sentences.append(s)
            current = []
        i += 1

    if current:
        s = "".join(current).strip()
        if s:
            sentences.append(s)

    return sentences


def _split_long(sentence: str, max_units: int) -> list[str]:
    """Split an over-long sentence at clause boundaries, respecting quotation marks."""
    if count_units(sentence) <= max_units:
        return [sentence]

    open_quotes = {"「": "」", "『": "』", "“": "”", '"': '"', "（": "）", "(": ")", "《": "》", "【": "】"}
    close_quotes = {v: k for k, v in open_quotes.items()}
    quote_stack = []
    # Include full-width Chinese clause punctuation.  In particular, treating
    # `：` as ordinary text can push a perfectly valid clause into the hard
    # split fallback below (e.g. `殺人祭鬼者` -> `殺` + `人祭鬼者`).
    delims = set("，、：,;:；—–")

    clauses = []
    cur = []
    i = 0
    n = len(sentence)
    while i < n:
        ch = sentence[i]
        cur.append(ch)
        if ch in open_quotes:
            if ch == '"' and quote_stack and quote_stack[-1] == '"':
                quote_stack.pop()
            else:
                quote_stack.append(ch)
        elif ch in close_quotes:
            expected_open = close_quotes[ch]
            if quote_stack and quote_stack[-1] == expected_open:
                quote_stack.pop()
            elif ch == '"' and not quote_stack:
                quote_stack.append(ch)

        # Only split on clause boundaries when outside quotes
        numeric_separator = ch in ",，" and i > 0 and i + 1 < n and sentence[i - 1].isdigit() and sentence[i + 1].isdigit()
        if not quote_stack and ch in delims and not numeric_separator:
            while i + 1 < n and sentence[i + 1] in delims:
                i += 1
                cur.append(sentence[i])
            clauses.append("".join(cur))
            cur = []
        i += 1
    if cur:
        clauses.append("".join(cur))

    out, buf = [], ""
    for c in clauses:
        if buf and count_units(buf + c) > max_units:
            out.append(buf.strip())
            buf = c
        else:
            buf += c
    if buf:
        out.append(buf.strip())

    final = []
    for o in out:
        if count_units(o) <= max_units:
            final.append(o)
        else:
            if re.search(r"[\u4e00-\u9fff]", o):
                # Never slice CJK text by character count: without a
                # tokenizer that can cut a lexical unit in half.  Preserve
                # the clause as one scene unit; pacing may be longer, but the
                # narration remains semantically and grammatically intact.
                final.append(o)
            else:
                w = o.split()
                while len(w) > max_units:
                    final.append(" ".join(w[:max_units]))
                    w = w[max_units:]
                if w:
                    final.append(" ".join(w))
    # A clause separator should not be the last character of a scene. When a
    # long narration is split at an enumeration comma, discard that trailing
    # separator from the preceding scene; keep internal punctuation intact.
    return [piece.rstrip("、") for piece in final if piece.rstrip("、")]


def balance_scene_quotes(scenes: list[dict]) -> list[dict]:
    """Validate and heal any scene boundaries that sever paired quotes or brackets across scenes."""
    pairs = [("「", "」"), ("『", "』"), ("“", "”"), ("（", "）"), ("《", "》"), ("【", "】")]

    for i in range(len(scenes) - 1):
        s1 = scenes[i]
        s2 = scenes[i + 1]
        n1 = s1.get("narration", "")
        n2 = s2.get("narration", "")

        for o_ch, c_ch in pairs:
            # If s1 has an unclosed open quote and s2 has the closing quote
            if n1.count(o_ch) > n1.count(c_ch) and n2.count(c_ch) > n2.count(o_ch):
                last_open = n1.rfind(o_ch)
                if last_open != -1:
                    # Look backwards for a natural clause lead-in before the quote (e.g. preceding comma, colon, or sentence end)
                    comma_pos = max(n1.rfind("，", 0, last_open), n1.rfind("。", 0, last_open), n1.rfind("、", 0, last_open), n1.rfind("：", 0, last_open))
                    cut_pos = (comma_pos + 1) if comma_pos != -1 else last_open

                    unclosed_fragment = n1[cut_pos:]
                    s1["narration"] = n1[:cut_pos].rstrip("，、,;:—– ")
                    if s1["narration"] and not s1["narration"].endswith(("。", "！", "？", "!", "?", "…")):
                        s1["narration"] += "。"
                    s2["narration"] = unclosed_fragment + s2["narration"]
                    n1 = s1["narration"]
                    n2 = s2["narration"]

    # Clean any orphan leading closing marks or trailing unclosed quotes from each scene
    for s in scenes:
        nar = s.get("narration", "")
        for o_ch, c_ch in pairs:
            if nar.startswith(c_ch) and nar.count(o_ch) < nar.count(c_ch):
                nar = nar[len(c_ch):].lstrip()
            if nar.endswith(o_ch) and nar.count(o_ch) > nar.count(c_ch):
                nar = nar[:-len(o_ch)].rstrip()
        s["narration"] = nar

    return scenes


def strip_filler_words(text: str) -> str:
    """Strip common verbal crutches and empty filler words from CJK narration."""
    if not text or not re.search(r"[\u4e00-\u9fff]", text):
        return text
    fillers = [
        r"(?:^|(?<=[，。！？!?；;\n]))\s*(?:其實呢|我們可以看到|接下來我們看|值得一提的是|也就是說)\s*[，、]?",
        r"(?:^|(?<=[，。！？!?；;\n]))\s*(?:然後|其實|可以看到|接下來|事實上)\s*[，、]",
        r"[，、]\s*(?:其實呢|我們可以看到|接下來我們看|值得一提的是|也就是說)\s*[，、]?",
    ]
    cleaned = text
    for pat in fillers:
        cleaned = re.sub(pat, "", cleaned)
    cleaned = re.sub(r"[，、]{2,}", "，", cleaned)
    cleaned = re.sub(r"^[，、]+", "", cleaned)
    return cleaned.strip()


def is_data_heavy(text: str) -> bool:
    """Detect if narration line contains dense metrics, percentages, comparisons or numbers."""
    if not text:
        return False
    pattern = (
        r"(\d+[\d,.]*\s*(?:%|倍|折|億|萬|千|百|元|公分|公尺|公里|毫米|公厘|微米|奈米|"
        r"秒|毫秒|分|小時|年|片|顆|台|條|線道|尊|卡|晶片|GHz|MHz|Gbps|Mbps|TB|GB|MB|KW|MW|GW))"
    )
    return bool(re.search(pattern, text, flags=re.IGNORECASE))


def split_subtitle_chunks(narration: str, max_chars: int = 15) -> list[str]:
    """Split narration into single-line subtitle strings (max 12-15 chars), stripping all punctuation except '?'."""
    if not narration:
        return []
    cleaned = re.sub(r"[，。、！!；;：“”\"''（）()《》【】…—–\-~`#*]", " ", narration)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []

    if len(cleaned) <= max_chars:
        return [cleaned]

    tokens = cleaned.split(" ")
    chunks = []
    current = ""
    for tok in tokens:
        if not tok:
            continue
        if len(tok) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            for i in range(0, len(tok), max_chars):
                sub = tok[i:i + max_chars].strip()
                if sub:
                    chunks.append(sub)
        elif len(current) + len(tok) + (1 if current and not re.search(r"[\u4e00-\u9fff]", current + tok) else 0) <= max_chars:
            sep = "" if re.search(r"[\u4e00-\u9fff]", current + tok) else " "
            current = f"{current}{sep}{tok}" if current else tok
        else:
            if current:
                chunks.append(current.strip())
            current = tok
    if current:
        chunks.append(current.strip())
    return [c for c in chunks if c]


def extract_overlay_tag(narration: str) -> str | None:
    """Extract an optional 2-6 character keyword pill badge from narration."""
    if not narration:
        return None
    quoted = re.findall(r"[「『“]([^\s」』”]{2,6})[」』”]", narration)
    if quoted:
        return quoted[0]

    patterns = [
        r"(每年[沉降長超升降]\s*約?\s*\d+\s*[^\s，。！？、]{1,3})",
        r"(整座[都是由很超][^\s，。！？、]{1,4})",
        r"((?:高達|超過|僅有|歷時|耗時|沉約)\s*\d+[^\s，。！？、]{1,4})",
        r"(\d+[\d,.]*\s*(?:%|倍|折|公分|公尺|公里|毫米|奈米|微米|秒|年|萬|億)[^\s，。！？、]{0,2})",
    ]
    for pat in patterns:
        m = re.search(pat, narration)
        if m:
            candidate = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", m.group(1)).strip()
            if 2 <= len(candidate) <= 7:
                return candidate

    return None


def extract_metric_callout(narration: str) -> dict[str, str] | None:
    """Extract structured metric callout {value, unit, label} from narration."""
    if not narration:
        return None
    metric_regex = (
        r"(?<![A-Za-z0-9])(\d+[\d,.]*\s*[億萬千百]?)\s*(%|折|倍|層|片|顆|滴|尊|線道|卡|晶片|"
        r"公分|公尺|公里|公釐|公厘|毫米|微米|奈米|度|秒|分鐘|小時|年|世紀|"
        r"歐元|美元|美金|台幣|元|瓦|KW|MW|GW|GHz|MHz|Gbps|Mbps|ms|毫秒|TB|GB|PB)"
    )
    m = re.search(metric_regex, narration, flags=re.IGNORECASE)
    if not m:
        return None

    val = m.group(1).strip()
    unit = m.group(2).strip()

    span_start, span_end = m.span()
    pre_text = narration[max(0, span_start - 10):span_start].strip("，、。 ")
    post_text = narration[span_end:min(len(narration), span_end + 10)].strip("，、。 ")

    label = ""
    for candidate in [pre_text, post_text]:
        clean_cand = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", candidate)
        if 2 <= len(clean_cand) <= 6:
            label = clean_cand
            break
    if not label:
        label = "核心數據"

    return {"value": val, "unit": unit, "label": label}


def calculate_pause_after_ms(scene_idx: int, narration: str, next_narration: str = "") -> int | None:
    """Calculate intentional pause in ms (400-600ms) before rhetorical turns or cadence beats."""
    rhetorical_triggers = (
        "但是", "可是", "然而", "不過", "結果", "那是不是", "沒想到", "問題是", "關鍵是",
        "事實上卻", "真正的問題", "相反地", "反觀"
    )
    next_clean = (next_narration or "").strip()
    for trig in rhetorical_triggers:
        if next_clean.startswith(trig):
            return 500

    if narration.strip().endswith(("？", "?")):
        return 500

    if scene_idx > 0 and (scene_idx % 3 == 0 or scene_idx % 4 == 0):
        return 450

    return None


def segment(sections: list[dict], wpm: float, avg: float, mn: float, mx: float, seed: int = 0) -> list[dict]:
    """Group sentences into scenes with tight micro-documentary pacing (3.0-5.0s, accelerating to 2.5-3.0s on data)."""
    rnd = random.Random(seed)
    scenes = []
    for sec in sections:
        raw_text = strip_narration_timing_headers(strip_narration_citation_markers(sec.get("text", "")))
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", raw_text))
        # Micro-documentary pacing: ~250-265 CJK chars/min corresponds to 4.2 chars/sec
        wps = 4.2 if has_cjk else (wpm / 60.0)

        units = []
        for s in split_sentences(raw_text):
            s_clean = strip_filler_words(s) if has_cjk else s
            if not s_clean:
                continue
            if has_cjk:
                dense = is_data_heavy(s_clean)
                max_units = 14 if dense else 22
            else:
                max_units = int(mx * wps)
            units += _split_long(s_clean, max_units)

        buf: list[str] = []
        sep = "" if has_cjk else " "
        for u in units:
            u_clean = strip_filler_words(u) if has_cjk else u
            if not u_clean:
                continue
            dense = is_data_heavy(u_clean) or (buf and is_data_heavy("".join(buf)))
            if has_cjk:
                cur_mn = 2.5 if dense else 3.0
                cur_mx = 3.0 if dense else 5.0
                max_char_limit = 14 if dense else 22
            else:
                cur_mn = max(mn, avg - 2.0)
                cur_mx = min(mx, avg + 2.0)
                max_char_limit = 9999

            target = rnd.uniform(cur_mn, cur_mx)
            cur = count_units(sep.join(buf)) / wps
            add = count_units(u_clean) / wps
            cur_chars = count_units(sep.join(buf))
            add_chars = count_units(u_clean)

            if buf and (cur >= target or cur + add > cur_mx or cur_chars + add_chars > max_char_limit):
                nar_clean = sep.join(buf).strip()
                if nar_clean:
                    scenes.append({"section": sec["name"], "narration": nar_clean})
                buf = []
            buf.append(u_clean)

        if buf:
            tail = sep.join(buf).strip()
            if tail:
                min_threshold = 2.0 if (has_cjk and is_data_heavy(tail)) else mn
                max_threshold = 3.2 if (has_cjk and is_data_heavy(tail)) else (5.0 if has_cjk else mx)
                if scenes and scenes[-1]["section"] == sec["name"] and count_units(tail) / wps < min_threshold and \
                        (count_units(scenes[-1]["narration"]) + count_units(tail)) / wps <= max_threshold:
                    scenes[-1]["narration"] += (sep + tail)
                else:
                    scenes.append({"section": sec["name"], "narration": tail})

    scenes = balance_scene_quotes(scenes)
    for i, s in enumerate(scenes):
        s["scene_id"] = i + 1
        s["narration"] = normalize_spoken_narration(s["narration"])
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", s["narration"]))
        s["narration"] = strip_narration_citation_markers(s["narration"])
        s["narration"] = strip_filler_words(s["narration"]) if has_cjk else s["narration"]
        wps = 4.2 if has_cjk else (wpm / 60.0)
        s["estimated_duration"] = round(count_units(s["narration"]) / wps, 2)
        s["subtitle_chunks"] = split_subtitle_chunks(s["narration"])
        s["overlay_tag"] = extract_overlay_tag(s["narration"])
        s["metric_callout"] = extract_metric_callout(s["narration"])

    for i, s in enumerate(scenes):
        next_n = scenes[i + 1]["narration"] if i + 1 < len(scenes) else ""
        s["pause_after_ms"] = calculate_pause_after_ms(i, s["narration"], next_n)

    return scenes


def _clamp01(x, default=0.5) -> float:
    try:
        return max(0.0, min(1.0, float(x)))
    except (TypeError, ValueError):
        return default


def visual_bible(topic: str, script_text: str, client: LLMClient) -> dict:
    prompt = (f"Topic: {topic}\nNarration:\n{script_text[:9000]}\n\n"
              "List the recurring visual entities (people, places, objects, eras) that appear in several scenes and "
              "must look consistent. Give each a short fixed visual description (appearance, colours, clothing, materials). "
              'Return JSON: {"entities": [{"name": "short name", "description": "fixed visual description"}]} '
              "with at most 8 entities. Use generic descriptions for fictional roles, but extract verified historical, political, scientific, or corporate figures with their canonical search name when explicitly mentioned in the narration.")
    try:
        data = client.json(prompt, SYSTEM, temperature=0.4)
        ents = [e for e in data.get("entities", []) if e.get("name") and e.get("description")][:8]
        return {"entities": ents}
    except Exception as e:  # non-critical
        log.warning("Visual bible failed (%s); continuing without it", e)
        return {"entities": []}


def extract_auto_callout(narration: str) -> tuple[str | None, str | None]:
    """Extract prominent metric, number with units, or key technical phrase if narration has one."""
    if not narration:
        return None, None
    units_regex = (
        r"(\b\d[\d,.]*\s*(?:[億萬千百]?\s*(?:滴/秒|滴|顆|nm|奈米|微米|公厘|公分|公尺|公里|"
        r"度|秒|分鐘|小時|年|世紀|歐元|美元|美金|台幣|瓦|KW|MW|GW|%|折|倍|層|片|片/小時|NA|EV)))"
    )
    m = re.search(units_regex, narration, flags=re.IGNORECASE)
    if m:
        clean = m.group(1).strip()
        if not clean.startswith("⚡"):
            clean = f"⚡ {clean}"
        return clean, "metric"

    record_regex = r"((?:每秒|高達|超過|達到|僅有|歷時|耗時)\s*\d[\d,.]*\s*[^\s，。！？、]{1,6})"
    m2 = re.search(record_regex, narration)
    if m2:
        clean = m2.group(1).strip()
        if not clean.startswith("⚡"):
            clean = f"⚡ {clean}"
        return clean, "metric"

    return None, None


def extract_phase_turn_text(section_name: str, narration: str, topic: str = "") -> str:
    """Extract an impactful 8-22 character critical text in Traditional Chinese to foretell the next phase's story."""
    clean_sec = re.sub(r"\s*[\(（][^\)）]*[\)）]", "", section_name).strip() if section_name else ""
    is_template_sec = bool(
        not clean_sec
        or re.match(
            r"^(intro|introduction|hook|conclusion|summary|background|section\s*\d*|"
            r"開場鉤子|開場引言|開場|背景導引|背景介紹|前言背景|前言|旁白|解說|講稿|主題核心解析|核心觀點探討|核心解析|總結啟發|總結與展望|總結|結尾|尾聲)$",
            clean_sec.strip().lower(),
        )
        or not re.search(r"[\u4e00-\u9fff]", clean_sec)
    )

    if narration:
        sentences = [p.strip() for p in re.split(r"[。！？!?]+", narration) if p.strip()]
        # 1. Search for sentences with dramatic turning / investigative keywords
        for sent in sentences[:3]:
            clean_s = re.sub(r"^(但是|然而|不過|其實|所以|事實上|也就是說)，?", "", sent).strip()
            if any(k in clean_s for k in ["真相", "憑什麼", "事實", "到底", "關鍵", "革命", "轉折", "代價", "秘密", "為什麼", "如何", "不只是", "考驗", "試煉"]):
                if 6 <= len(clean_s) <= 22:
                    return clean_s
                elif len(clean_s) > 22:
                    sub_parts = [c.strip() for c in re.split(r"[，,：:；;]", clean_s) if c.strip()]
                    if sub_parts and 6 <= len(sub_parts[0]) <= 22:
                        return sub_parts[0]

        # 2. If section_name is a template word (e.g. Introduction/Hook), extract first punchy clause from opening narration
        if is_template_sec:
            for sent in sentences[:2]:
                clean_s = re.sub(r"^(但是|然而|不過|其實|所以|事實上|也就是說)，?", "", sent).strip()
                sub_parts = [c.strip() for c in re.split(r"[，,：:；;]", clean_s) if c.strip()]
                for p in sub_parts:
                    if 6 <= len(p) <= 20:
                        return f"關鍵轉折：{p}" if not p.startswith("關鍵") else p

    if clean_sec and not is_template_sec:
        if "核心" in clean_sec or "解析" in clean_sec or "主題" in clean_sec:
            return "關鍵真相：深度核心解析"
        if "總結" in clean_sec or "啟發" in clean_sec:
            return "關鍵啟發：未來影響與啟發"
        if "轉折" in clean_sec or "危機" in clean_sec:
            return f"關鍵轉折：{clean_sec}"
        return f"關鍵真相：{clean_sec}"

    if topic:
        clean_topic = re.sub(r"^(關於|探討|解析|深度解析)", "", topic).strip()[:14]
        return f"關鍵真相：{clean_topic}"

    return "關鍵轉折：核心真相解析"


def ensure_word_boundaries(pattern_str: str) -> str:
    """Ensure all ASCII/Latin alphanumeric tokens inside a regex alternation have strict \\b word boundaries.
    
    Prevents false substring matches like 'Putin' inside 'computing', 'Su' inside 'issue', etc.
    """
    inner = pattern_str
    has_non_capturing = False
    has_capturing = False
    if pattern_str.startswith("(?:") and pattern_str.endswith(")"):
        inner = pattern_str[3:-1]
        has_non_capturing = True
    elif pattern_str.startswith("(") and pattern_str.endswith(")"):
        inner = pattern_str[1:-1]
        has_capturing = True

    branches = inner.split("|")
    new_branches = []
    for b in branches:
        b_strip = b.strip()
        starts_ascii = bool(re.match(r"^[A-Za-z0-9]", b_strip))
        ends_ascii = bool(re.search(r"[A-Za-z0-9]$", b_strip))
        prefix = r"\b" if starts_ascii and not b_strip.startswith(r"\b") else ""
        suffix = r"\b" if ends_ascii and not b_strip.endswith(r"\b") else ""
        new_branches.append(f"{prefix}{b_strip}{suffix}")

    joined = "|".join(new_branches)
    if has_non_capturing:
        return f"(?:{joined})"
    elif has_capturing:
        return f"({joined})"
    return joined

# Domain-specific tech hardware & software patterns (only evaluated for tech hardware topics)
TECH_HARDWARE_PATTERNS: list[tuple[str, str, str]] = [
    # Key Tech Personalities & Leaders (authentic biographical portraits)
    (r"(?:Yann LeCun|楊立昆|LeCun)", "Yann LeCun", "stock_portrait"),
    (r"(?:Jensen Huang|黃仁勳)", "Jensen Huang", "stock_portrait"),
    (r"(?:Sam Altman|奧特曼)", "Sam Altman", "stock_portrait"),
    (r"(?:Elon Musk|馬斯克)", "Elon Musk", "stock_portrait"),
    (r"(?:Demis Hassabis|哈薩比斯)", "Demis Hassabis", "stock_portrait"),
    (r"(?:Ilya Sutskever)", "Ilya Sutskever", "stock_portrait"),
    (r"(?:Geoffrey Hinton|辛頓)", "Geoffrey Hinton", "stock_portrait"),
    (r"(?:Mark Zuckerberg|祖克柏|扎克伯格)", "Mark Zuckerberg", "stock_portrait"),
    (r"(?:Satya Nadella|納德拉)", "Satya Nadella", "stock_portrait"),
    (r"(?:Tim Cook|庫克)", "Tim Cook", "stock_portrait"),
    (r"(?:Lisa Su|蘇姿丰)", "Lisa Su", "stock_portrait"),
    (r"(?:Morris Chang|張忠謀)", "Morris Chang", "stock_portrait"),
    (r"(?:Steve Jobs|賈伯斯)", "Steve Jobs", "stock_portrait"),
    (r"(?:Andrew Ng|吳恩達)", "Andrew Ng", "stock_portrait"),
    (r"(?:Fei-Fei Li|李飛飛)", "Fei-Fei Li", "stock_portrait"),
    (r"(?:Linus Torvalds|李納斯|托瓦茲)", "Linus Torvalds", "stock_portrait"),
    (r"(?:Sundar Pichai|皮查伊)", "Sundar Pichai", "stock_portrait"),
    (r"(?:Jeff Bezos|貝佐斯)", "Jeff Bezos", "stock_portrait"),
    (r"(?:Bill Gates|比爾蓋茲|比爾·蓋茨)", "Bill Gates", "stock_portrait"),

    # Robotics, Autonomous Vehicles & Live Product Demos (prefer YouTube clips)
    (r"(?:Sora|OpenAI Sora)", "OpenAI Sora demo", "youtube_snippet"),
    (r"(?:Boston Dynamics|波士頓動力|Atlas robot)", "Boston Dynamics Atlas robot demo", "youtube_snippet"),
    (r"(?:Tesla Optimus|Optimus|特斯拉機器人)", "Tesla Optimus robot demo", "youtube_snippet"),
    (r"(?:Tesla Cybercab|Cybercab|Robotaxi|特斯拉無人計程車)", "Tesla Cybercab Robotaxi unveil", "youtube_snippet"),
    (r"(?:Waymo|自駕車|自動駕駛)", "Waymo autonomous vehicle drive", "youtube_snippet"),
    (r"(?:Figure 01|Figure 02)", "Figure 01 humanoid robot demo", "youtube_snippet"),
    (r"(?:Unitree|宇樹科技|宇樹機器人)", "Unitree humanoid robot demo", "youtube_snippet"),
    (r"(?:Apple Vision Pro|Vision Pro)", "Apple Vision Pro demo review", "youtube_snippet"),
    (r"(?:Neuralink|腦機介面)", "Neuralink patient demo", "youtube_snippet"),
    (r"(?:SpaceX Starship|星艦)", "SpaceX Starship launch", "youtube_snippet"),
    (r"(?:World Model|世界模型|V-JEPA|JEPA)", "World Models AI Yann LeCun JEPA", "youtube_snippet"),

    # Networking, Wi-Fi, Routers & Telecom (prefer authentic Wikimedia Commons photos)
    (r"(?:Wi-Fi 8|802\.11bn|WiFi 8)", "Wi-Fi router antenna wireless technology", "wikimedia"),
    (r"(?:Wi-Fi 7|802\.11be|WiFi 7)", "Wi-Fi 7 wireless router hardware", "wikimedia"),
    (r"(?:Wi-Fi 6E|Wi-Fi 6|802\.11ax)", "Wi-Fi router antenna", "wikimedia"),
    (r"(?:路由器|無線路由器|Wi-Fi AP|無線AP|Router)", "wireless router hardware network", "wikimedia"),
    (r"(?:基地台|5G基地台|通訊塔|行動基地台)", "cellular base station antenna tower", "wikimedia"),
    (r"(?:光纖|光纖電纜|海底電纜)", "fiber optic cable telecommunication glowing", "wikimedia"),
    (r"(?:低軌衛星|通訊衛星|Starlink|星鏈)", "communications satellite solar array space", "wikimedia"),

    # Semiconductor, Chips & Hardware (prefer authentic Wikimedia Commons photos)
    (r"(?:ASML|High-NA EUV|微影機|光刻機)", "ASML EUV machine cleanroom lithography", "wikimedia"),
    (r"(?:TSMC|台積電|晶圓代工)", "TSMC semiconductor wafer cleanroom fab", "wikimedia"),
    (r"(?:矽晶圓|半導體晶圓|Wafer)", "semiconductor silicon wafer cleanroom", "wikimedia"),
    (r"(?:Blackwell|GB200|B200|H100|H200|Nvidia GPU)", "Nvidia GPU processor board chip", "wikimedia"),
    (r"(?:Apple M4|Apple M3|Apple Silicon|M4晶片|M3晶片)", "Apple silicon processor chip die", "wikimedia"),
    (r"(?:微處理器|中央處理器|CPU晶片|晶片架構)", "microprocessor integrated circuit silicon die", "wikimedia"),
    (r"(?:量子電腦|超導量子|IBM Quantum)", "IBM quantum computer cryostat dilution", "wikimedia"),
    (r"(?:伺服器機房|資料中心|機房伺服器|Server rack)", "data center server rack row interior", "wikimedia"),
    (r"(?:液冷散熱|水冷伺服器|浸沒式冷卻)", "liquid cooling computer heat sink radiator", "wikimedia"),
    (r"(?:太陽能板|太陽能發電|光伏)", "solar photovoltaic panel array renewable", "wikimedia"),
    (r"(?:風力發電機|風力發電|風力發電廠)", "wind turbine wind farm renewable energy", "wikimedia"),
    (r"(?:大型強子對撞機|粒子加速器|CERN)", "Large Hadron Collider CERN particle detector", "wikimedia"),
]

# General, Historical, Political & Geographic patterns (evaluated across all documentary topics)
GENERAL_AND_HISTORY_PATTERNS: list[tuple[str, str, str]] = [
    # Historical Events, Treaties, Figures & Landmarks (prefer authentic Wikimedia Commons photos)
    (r"(?:臺北公會堂|中山堂)", "Taipei Zhongshan Hall Public Hall", "wikimedia"),
    (r"(?:受降典禮|受降儀式|臺灣省受降|受降)", "Surrender ceremony Japan Taiwan 1945", "wikimedia"),
    (r"(?:安藤利吉)", "Ando Rikichi Governor-General", "wikimedia"),
    (r"(?:陳儀)", "General Chen Yi 1945", "wikimedia"),
    (r"(?:林獻堂)", "Lin Hsien-tang Taiwan", "wikimedia"),
    (r"(?:丘念臺)", "Chiu Nien-tai Taiwan", "wikimedia"),
    (r"(?:臺灣總督府|總督府|長官公署)", "Taiwan Governor-General Office", "wikimedia"),
    (r"(?:開羅宣言)", "Cairo Conference 1943 Chiang Kai-shek", "wikimedia"),
    (r"(?:舊金山和約)", "Treaty of San Francisco 1951", "wikimedia"),
    (r"(?:中日和約|臺北和約)", "Treaty of Taipei 1952", "wikimedia"),
    (r"(?:二二八事件|228事件)", "228 Incident monument Taiwan", "wikimedia"),
    (r"(?:麥克阿瑟|一般命令第一號)", "General Douglas MacArthur 1945", "wikimedia"),
    (r"(?:蔣介石|蔣中正)", "Chiang Kai-shek portrait", "wikimedia"),
    (r"(?:日本投降|終戰|玉音放送)", "Japanese surrender 1945", "wikimedia"),
    (r"(?:孫中山|國父)", "Sun Yat-sen", "stock_portrait"),
    (r"(?:李登輝)", "Lee Teng-hui", "stock_portrait"),
    (r"(?:白色恐怖)", "White Terror Taiwan memorial", "wikimedia"),
    (r"(?:邱吉爾|Churchill)", "Winston Churchill", "stock_portrait"),
    (r"(?:羅斯福|Roosevelt)", "Franklin D Roosevelt", "stock_portrait"),
    (r"(?:愛因斯坦|Einstein)", "Albert Einstein", "stock_portrait"),
    (r"(?:奧本海默|Oppenheimer|曼哈頓計畫)", "J Robert Oppenheimer Manhattan Project", "wikimedia"),
    (r"(?:圖靈|Alan Turing)", "Alan Turing", "stock_portrait"),
    (r"(?:阿波羅計畫|登月|Apollo 11)", "Apollo 11 Moon landing NASA", "wikimedia"),
    (r"(?:NASA|甘迺迪太空中心)", "NASA Kennedy Space Center", "wikimedia"),
    (r"(?:白宮|White House)", "White House Washington DC", "wikimedia"),
    (r"(?:聯合國|United Nations)", "United Nations Headquarters New York", "wikimedia"),

    # Taiwanese & Contemporary Political, Civic & Academic figures & institutions
    (r"(?:沈柏洋|沈伯洋|Puma Shen)", "Puma Shen", "wikimedia"),
    (r"(?:黑熊學院|Kuma Academy)", "Kuma Academy Puma Shen", "wikimedia"),
    (r"(?:黃國昌)", "黃國昌", "stock_portrait"),
    (r"(?:柯文哲)", "柯文哲", "stock_portrait"),
    (r"(?:賴清德)", "賴清德", "stock_portrait"),
    (r"(?:蕭美琴)", "蕭美琴", "stock_portrait"),
    (r"(?:蔡英文)", "蔡英文", "stock_portrait"),
    (r"(?:馬英九)", "馬英九", "stock_portrait"),
    (r"(?:蔣萬安)", "蔣萬安", "wikimedia"),
    (r"(?:陳水扁)", "陳水扁", "wikimedia"),
    (r"(?:韓國瑜)", "韓國瑜", "wikimedia"),
    (r"(?:蘇貞昌)", "蘇貞昌", "wikimedia"),
    (r"(?:游錫堃)", "游錫堃", "wikimedia"),
    (r"(?:郭台銘)", "郭台銘", "stock_portrait"),
    (r"(?:曹興誠)", "曹興誠", "stock_portrait"),
    (r"(?:立法院|立法院議場|國會議場)", "立法院議場", "wikimedia"),
    (r"(?:行政院)", "行政院", "wikimedia"),
    (r"(?:總統府|臺灣總統府)", "Taiwan Presidential Office Building", "wikimedia"),
    (r"(?:司法院|監察院|中選會)", "Taiwan government building", "wikimedia"),
    (r"(?:五分埔)", "Wufenpu Taipei", "wikimedia"),
    (r"(?:臺大|國立臺灣大學|台大)", "National Taiwan University", "wikimedia"),
    (r"(?:清大|國立清華大學)", "National Tsing Hua University", "wikimedia"),
    (r"(?:陽明交大|交大|國立交通大學)", "National Yang Ming Chiao Tung University", "wikimedia"),
    (r"(?:中研院|中央研究院)", "Academia Sinica Taiwan", "wikimedia"),

    # International Leaders & Contemporary Public Figures
    (r"(?:川普|特朗普|Donald Trump)", "Donald Trump", "stock_portrait"),
    (r"(?:拜登|Joe Biden)", "Joe Biden", "stock_portrait"),
    (r"(?:賀錦麗|Kamala Harris)", "Kamala Harris", "stock_portrait"),
    (r"(?:歐巴馬|Barack Obama)", "Barack Obama", "stock_portrait"),
    (r"(?:習近平|Xi Jinping)", "Xi Jinping", "stock_portrait"),
    (r"(?:普丁|普京|\bPutin\b)", "Vladimir Putin", "stock_portrait"),
]

# Combined real media patterns
# Ensure strict word boundaries on all pattern definitions
TECH_HARDWARE_PATTERNS = [(ensure_word_boundaries(p[0]), p[1], p[2]) for p in TECH_HARDWARE_PATTERNS]
GENERAL_AND_HISTORY_PATTERNS = [(ensure_word_boundaries(p[0]), p[1], p[2]) for p in GENERAL_AND_HISTORY_PATTERNS]
REAL_MEDIA_PATTERNS: list[tuple[str, str, str]] = TECH_HARDWARE_PATTERNS + GENERAL_AND_HISTORY_PATTERNS

TECH_HARDWARE_KEYWORDS = re.compile(
    r"(?:晶片|半導體|AI|人工智慧|硬體|科技|Wi-Fi|WiFi|路由器|製程|GPU|CPU|伺服器|機器人|自駕|對撞機|加速器|高能物理|量子|光刻|微影|散熱|算力|LLM|模型|電子|通訊|晶圓|ASML|TSMC|Nvidia|Intel|AMD|OpenAI|CERN)",
    re.IGNORECASE,
)


def is_tech_hardware_topic(topic: str) -> bool:
    """Return True if topic is related to technology, electronics, semiconductors or hardware."""
    if not topic:
        return False
    return bool(TECH_HARDWARE_KEYWORDS.search(topic))


# Legacy backward-compatibility alias
REAL_ENTITY_PATTERNS = [(p[0], p[1]) for p in REAL_MEDIA_PATTERNS]

# Regex classifying person/leader entity patterns
PERSON_ENTITY_REGEX = re.compile(
    r"(?:Yann LeCun|楊立昆|LeCun|Jensen Huang|黃仁勳|Sam Altman|奧特曼|Elon Musk|馬斯克|"
    r"Demis Hassabis|哈薩比斯|Ilya Sutskever|Geoffrey Hinton|辛頓|Mark Zuckerberg|祖克柏|扎克伯格|"
    r"Satya Nadella|納德拉|Tim Cook|庫克|Lisa Su|蘇姿丰|Morris Chang|張忠謀|Steve Jobs|賈伯斯|"
    r"Andrew Ng|吳恩達|Fei-Fei Li|李飛飛|Linus Torvalds|李納斯|Sundar Pichai|皮查伊|Jeff Bezos|貝佐斯|"
    r"Bill Gates|比爾蓋茲|比爾·蓋茨|Richard Feynman|費曼|Max Planck|普朗克|Niels Bohr|波耳|"
    r"安藤利吉|陳儀|林獻堂|丘念臺|麥克阿瑟|"
    r"蔣介石|蔣中正|孫中山|國父|李登輝|邱吉爾|Churchill|羅斯福|Roosevelt|愛因斯坦|Einstein|"
    r"奧本海默|Oppenheimer|曼哈頓計畫|圖靈|Alan Turing|"
    r"沈柏洋|沈伯洋|Puma Shen|黃國昌|柯文哲|賴清德|蕭美琴|蔡英文|馬英九|蔣萬安|陳水扁|"
    r"韓國瑜|蘇貞昌|游錫堃|郭台銘|曹興誠|川普|特朗普|Donald Trump|拜登|Joe Biden|"
    r"賀錦麗|Kamala Harris|歐巴馬|Barack Obama|習近平|Xi Jinping|普丁|普京|\bPutin\b)",
    re.IGNORECASE,
)

# Inanimate macro / still life / document / object shot indicators in visual descriptions
MACRO_STILL_LIFE_REGEX = re.compile(
    r"\b(macro|tabletop|still life|pocket watch|watch|clock|pen|fountain pen|stamp pad|official seal|"
    r"inkwell|desk|conference table|document|documents|parchment|blueprint|microchip|silicon die|"
    r"circuit board|antenna|cable|microscope|radio set)\b",
    re.IGNORECASE,
)

# Human figure depiction indicators in visual descriptions
PERSON_DEPICTION_REGEX = re.compile(
    r"\b(portrait|face|man|woman|person|figure|standing|speaking|talking|seated|sitting|walking|"
    r"podium|officer|general|leader|commander|elder|aide|delegates|crowd|audience)\b",
    re.IGNORECASE,
)

# Landmark / building patterns that shouldn't override macro object shots
PLACE_BUILDING_PATTERNS = re.compile(
    r"(?:臺北公會堂|中山堂|臺灣總督府|總督府|長官公署|白宮|White House|聯合國|United Nations)",
    re.IGNORECASE,
)


def detect_real_world_footage_target(narration: str, visual_desc: str = "", mode: str = "balanced", topic: str = "") -> tuple[str | None, str]:
    """Auto-detect real-world tech figures, company demos, chips or hardware for authentic footage lookup.
    
    Modes:
      - 'disabled': 100% pure AI generation.
      - 'balanced': Figures/demos -> YouTube snippet; hardware/chips/routers -> Wikimedia Commons.
      - 'aggressive': Aggressively search Wikimedia / YouTube even on general tech keywords.
      - 'youtube_only': Map all detected entities to YouTube snippet/screenshot.
      - 'wikimedia_only': Map all detected entities to Wikimedia Commons high-res photos.
    """
    if mode == "disabled" or not narration:
        return None, "ai"

    comb_text = f"{narration} {visual_desc}".strip()

    # 1. Check curated high-precision real entity patterns
    # Domain Gating: only evaluate tech hardware patterns if topic is tech/hardware related
    patterns_to_check = (TECH_HARDWARE_PATTERNS if is_tech_hardware_topic(topic) else []) + GENERAL_AND_HISTORY_PATTERNS
    for pattern, query, pref_source in patterns_to_check:
        # In tech/hardware topics, general historical/political figures must NEVER match on pure English visual descriptions
        if is_tech_hardware_topic(topic) and PERSON_ENTITY_REGEX.search(pattern):
            if any(pattern == gp[0] for gp in GENERAL_AND_HISTORY_PATTERNS):
                if not re.search(pattern, narration, flags=re.IGNORECASE):
                    continue
        if re.search(pattern, comb_text, flags=re.IGNORECASE):
            # Guard A: If entity is a person, but visual_desc is an inanimate object/macro shot without depicting a person
            if PERSON_ENTITY_REGEX.search(pattern) and visual_desc:
                if MACRO_STILL_LIFE_REGEX.search(visual_desc) and not PERSON_DEPICTION_REGEX.search(visual_desc):
                    continue
                # If person only appeared in narration as a citation/attribution, and visual_desc doesn't depict the person
                if not re.search(pattern, visual_desc, flags=re.IGNORECASE) and not PERSON_DEPICTION_REGEX.search(visual_desc):
                    continue

            # Guard B: If entity is a building/place, but visual_desc is a macro/tabletop object shot
            if PLACE_BUILDING_PATTERNS.search(pattern) and visual_desc:
                if MACRO_STILL_LIFE_REGEX.search(visual_desc):
                    if not re.search(r"\b(hall|building|exterior|interior|auditorium|facade|architecture)\b", visual_desc, flags=re.IGNORECASE):
                        continue

            if mode == "youtube_only":
                return query, "youtube_snippet"
            elif mode == "wikimedia_only":
                return query, "wikimedia"
            else:
                if PERSON_ENTITY_REGEX.search(pattern) and pref_source != "youtube_snippet":
                    return query, "stock_portrait"
                return query, pref_source

    # 2. Dynamic Topic-Subject Extraction: If project topic specifies a real person or institution
    if topic:
        # Strip common topic suffixes/prefixes
        clean_topic = re.sub(r"[：:—\-·|].*$", "", topic).strip()
        clean_topic = re.sub(r"(?:人生哲學|生平|經歷|專題|故事|解析|選戰|秘辛|內幕|紀錄片|從.*到.*)$", "", clean_topic).strip()
        if 2 <= len(clean_topic) <= 20:
            if re.search(re.escape(clean_topic), comb_text, flags=re.IGNORECASE):
                if not (MACRO_STILL_LIFE_REGEX.search(visual_desc) and not PERSON_DEPICTION_REGEX.search(visual_desc)):
                    pref_src = "youtube_snippet" if mode == "youtube_only" else ("wikimedia" if mode == "wikimedia_only" else "wikimedia")
                    return clean_topic, pref_src

    # 3. Dynamic Institution / Landmark Extraction in Narration
    if mode != "disabled":
        inst_match = re.search(r"([\u4e00-\u9fa5]{2,12}(?:學院|大學|研究所|委員會|議事堂|議會|法院|公署|中樞|大樓|中心))", comb_text)
        if inst_match:
            candidate = inst_match.group(1).strip()
            candidate = re.sub(r"^(?:他在|他在這個|在這個|這是一個|我們的|身為|在|進入|出任|參加|加入|成立了|創立了|透過|關於)", "", candidate).strip()
            GENERIC_STOP = ("我們的社會", "這個世界", "現代社會", "日常生活", "社會大眾", "委員會", "中心", "法院", "大學", "學院", "議會", "議事堂")
            if len(candidate) >= 3 and candidate not in GENERIC_STOP:
                pref_src = "wikimedia"
                return candidate, pref_src

    # 4. Aggressive mode: extract concrete technical / device keywords
    if mode == "aggressive":
        from providers.stock_client import extract_stock_search_keywords
        kws = extract_stock_search_keywords(visual_desc or narration)
        if kws and kws[0] not in ("modern technology", "clean energy landscape", "nature landscape"):
            return kws[0], "wikimedia"

    return None, "ai"


def direct_scenes(topic: str, raw: list[dict], bible: dict, settings: dict, client: LLMClient,
                  progress=None, world_setting: dict | None = None) -> list[Scene]:
    batch = int(settings.get("scenes", {}).get("llm_batch_size", 8))
    ent_names = [e["name"] for e in bible.get("entities", [])]
    directions: dict[int, dict] = {}
    for b in range(0, len(raw), batch):
        chunk = raw[b:b + batch]
        lines = "\n".join(f'{s["scene_id"]}. [{s["section"]}] {s["narration"]}' for s in chunk)
        world_ctx = ""
        if world_setting:
            era = world_setting.get("temporal_era", "")
            env = world_setting.get("environment_reality", "")
            settings_desc = world_setting.get("key_settings", "")
            ensembles = world_setting.get("ensemble_specs", "")
            negatives = world_setting.get("negative_anachronisms", [])
            neg_str = ", ".join(negatives) if isinstance(negatives, list) else str(negatives)
            world_ctx = (
                f"\n[WORLD SETTING & HISTORICAL ACCURACY CONSTRAINTS]\n"
                f"- Era / Time Period: {era}\n"
                f"- Physical Environment & Damage Reality: {env}\n"
                f"- Key Settings & Architectural Locations: {settings_desc}\n"
                f"- Ensemble & Demographic Specifications: {ensembles}\n"
                f"- Forbidden Anachronisms: {neg_str}\n"
                f"CRITICAL: All visual descriptions MUST strictly obey the above era, architectural, and demographic constraints.\n\n"
            )

        prompt = (f"Video topic: {topic}\n{world_ctx}Recurring entities: {ent_names}\n\nScenes:\n{lines}\n\n"
                  "For EVERY scene id return a visual plan. JSON shape:\n"
                  '{"scenes": [{"id": 1, "visual_description": "one concrete photographable shot: subject, action, setting", '
                  '"media_source": "youtube_snippet, wikimedia, stock_portrait, or ai", '
                  '"search_keyword": "a concise search phrase grounded in this exact narration line, or empty string", '
                  '"visual_type": "image or diagram", "importance": 0.0-1.0, "motion_potential": 0.0-1.0, '
                  '"narrative_emphasis": 0.0-1.0, "camera_motion": "one of ' + "|".join(CAMERA_MOTIONS) + '", '
                  '"entities": ["names from recurring entities used in this shot"], '
                  '"callout_text": "for scenes with a key metric, technical term, or core insight, a concise fOx Hsiao style kinetic callout card in Traditional Chinese formatted as TAG | KEY_TERM_OR_NUMBER | SHORT_CONTEXT (e.g. 📊 關鍵規模數據 | 八千尊陶俑 | 秦始皇陵地下軍團奇蹟), or empty string", '
                  '"overlay_tag": "optional 2-6 character keyword pill badge in Traditional Chinese (e.g. 整座都是垃圾, 每年沉約2公分, 核心跑道), or empty string", '
                  '"metric_callout": {"value": "numerical value e.g. 2, 8000, 99.9", "unit": "unit e.g. 公分, 尊, %", "label": "short label"} or null, '
                  '"pause_after_ms": 400 to 600 if immediately before major rhetorical turns (但是, 結果, 那是不是) or major cadence breathing room, otherwise null, '
                  '"phase_turn_text": "for the opening scene of a new section/phase, a dramatic 8-18 character critical turning title or question in Traditional Chinese that foretells the next phase of the story (e.g. 關鍵真相：客廳 AI 革命), otherwise empty string"}]}\n'
                  "Vary shot sizes (wide, medium, close-up, macro, aerial). For any people, ensure strictly two arms and two hands, clear detailed facial features, and distinct non-identical faces for multiple people (strictly no duplicate faces or cloned lookalikes). Never request readable text or logos on images. "
                  "Choose reference media from each scene's narration, not from the topic alone. For real events, live demonstrations, "
                  "a person performing an action, or technology in motion, prefer youtube_snippet so the scene can use moving footage. "
                  "For a static portrait, historical document, building, or object, prefer the matching real-photo source. Use ai when "
                  "no specific, searchable real subject is supported by that scene's narration. Keep search_keyword short and factual; "
                  "when narration names a company, store, brand, product, person, or event, put that named subject first in search_keyword; "
                  "keep a nearby city, station, or district secondary (for example, a Shinjuku-founded Yodobashi scene should search "
                  "for Yodobashi Camera in Japan in the 1980s, not Shinjuku West Exit). "
                  "never invent a URL or claim that a source exists. It is expected that several distinct scenes may use YouTube clips "
                  "when their narration supports moving footage. Use phase_turn_text at key section turns to foretell the dramatic direction of the next phase.")

        def val(d, ids=[s["scene_id"] for s in chunk]):
            items = d.get("scenes", []) if isinstance(d, dict) else []
            if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
                raise ValueError("Expected a scene list")
            got = {int(x.get("id", -1)): x for x in items}
            if len(got) != len(items):
                raise ValueError("Duplicate scene ids")
            if set(got) == set(ids):
                resolved = got
            elif set(got) == set(range(1, len(ids) + 1)):
                resolved = {scene_id: got[index] for index, scene_id in enumerate(ids, start=1)}
            else:
                raise ValueError(f"Scene ids do not cover this batch: expected {ids}, got {sorted(got)}")
            missing = [i for i in ids if not str(resolved[i].get("visual_description") or "").strip()]
            if missing:
                raise ValueError(f"Missing concrete visual descriptions for scene ids: {missing}")
            return resolved

        try:
            directions.update(client.json(prompt, SYSTEM, temperature=0.6, max_tokens=4096, validate=val))
        except Exception as e:
            raise RuntimeError(f"Visual direction batch {b // batch + 1} failed; refusing narration-only scene prompts: {e}") from e
        if progress:
            progress(min(b + batch, len(raw)), len(raw))

    hints = [directions.get(s["scene_id"], {}).get("camera_motion") for s in raw]
    motions = choose_motions(len(raw), seed=len(raw), hints=hints)
    scenes = []
    for s, motion in zip(raw, motions):
        d = directions.get(s["scene_id"], {})
        vt = d.get("visual_type", "image")
        phase_turn = (d.get("phase_turn_text") or "").strip()
        callout_txt = (d.get("callout_text") or "").strip()
        is_first_in_sec = not scenes or scenes[-1].section != s["section"]
        if is_first_in_sec and not phase_turn and len(scenes) > 0:
            phase_turn = extract_phase_turn_text(s["section"], s["narration"], topic)

        # Detect Author's Take / Editorial Conclusion Section
        is_author_take = any(k in (s.get("section") or "").lower() for k in ["作者觀點", "author's take", "what's my take", "我的觀點"])
        if is_author_take:
            if not callout_txt:
                callout_txt = "💡 核心反思 | 作者觀點 | 歷史的迴響"
            if vt == "image":
                vt = "editorial_take"

        auto_stock_mode = settings.get("images", {}).get("auto_stock_mode") or settings.get("auto_stock_mode", "balanced")
        search_kw = (d.get("search_keyword") or "").strip()
        media_src = (d.get("media_source") or "ai").strip()
        # A storyboard LLM may emit a stale URL/keyword without declaring a
        # real-media source.  Do not silently reinterpret that as YouTube;
        # only explicit source assignments or deterministic auto-detection may
        # opt a scene into external reference media.
        if search_kw and media_src == "ai":
            search_kw = ""
        if not search_kw and auto_stock_mode != "disabled":
            auto_kw, auto_src = detect_real_world_footage_target(
                s["narration"],
                visual_desc=(d.get("visual_description") or ""),
                mode=auto_stock_mode,
                topic=topic
            )
            if auto_kw:
                search_kw = auto_kw
                media_src = auto_src
        if search_kw and media_src not in ("youtube_snippet", "youtube_screenshot", "stock_portrait", "wikimedia", "stock"):
            media_src = "wikimedia" if auto_stock_mode == "wikimedia_only" else "youtube_snippet"

        overlay = (d.get("overlay_tag") or "").strip() or s.get("overlay_tag") or extract_overlay_tag(s["narration"])
        metric = d.get("metric_callout") if (isinstance(d.get("metric_callout"), dict) and d["metric_callout"].get("value")) else (s.get("metric_callout") or extract_metric_callout(s["narration"]))
        pause_val = d.get("pause_after_ms") if (isinstance(d.get("pause_after_ms"), (int, float)) and d.get("pause_after_ms") > 0) else s.get("pause_after_ms")
        sub_chunks = s.get("subtitle_chunks") or split_subtitle_chunks(s["narration"])

        scenes.append(Scene(
            scene_id=s["scene_id"], section=s["section"], narration=s["narration"],
            estimated_duration=s["estimated_duration"],
            visual_type=vt if vt in ("image", "diagram") else "image",
            visual_description=str(d["visual_description"]).strip()[:600],
            camera_motion=motion,
            importance=_clamp01(d.get("importance")), motion_potential=_clamp01(d.get("motion_potential")),
            narrative_emphasis=_clamp01(d.get("narrative_emphasis")),
            entities=[e for e in d.get("entities", []) if e in ent_names] if isinstance(d.get("entities"), list) else [],
            callout_text=callout_txt or None,
            callout_type="fox_card" if callout_txt else None,
            overlay_tag=overlay if overlay else None,
            metric_callout=metric if (metric and isinstance(metric, dict)) else None,
            pause_after_ms=int(pause_val) if pause_val else None,
            subtitle_chunks=sub_chunks,
            visual_prompt=str(d["visual_description"]).strip()[:600],
            phase_turn_text=phase_turn or None,
            search_keyword=search_kw or None,
            media_source=media_src if search_kw else "ai",
            transition=settings.get("rendering", {}).get("transition", "crossfade"),
        ))
    # section openings get a fade-through-black for rhythm; everything else uses the default
    # Presenter scenes always crossfade smoothly into content, never dip to black
    for prev, cur in zip(scenes, scenes[1:]):
        if cur.section != prev.section:
            is_prev_presenter = getattr(prev, "is_presenter", False) or getattr(prev, "visual_type", "") == "talking_head"
            if not is_prev_presenter:
                prev.transition = "fadeblack"
    return scenes
