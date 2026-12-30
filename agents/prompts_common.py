"""Shared prompt fragments for the writing agents."""

BANNED_PHRASES = [
    "in today's world", "in today's fast-paced", "delve", "let's dive in", "dive deep", "buckle up",
    "game-changer", "tapestry", "in conclusion", "it's important to note", "at the end of the day",
    "unlock the secrets", "embark on a journey", "fascinating world", "without further ado",
    "but here's the thing", "the answer may surprise you", "stay tuned",
]

BANNED_MAINLAND_PHRASES = [
    # 3C, tech, internet
    "視頻", "短視頻", "軟件", "硬件", "芯片", "內存", "磁盤", "服務器", "算法", "數據庫",
    "屏幕", "默認", "界面", "交互", "鏈接", "超鏈接", "互聯網", "局域網", "激光", "硅谷",
    "航天", "打印機", "複印", "數組", "宏定義", "優化", "概率", "空間站", "航天飛機",
    "航天員", "宇航員", "巡航導彈", "隱身戰機", "核聚變", "核裂變", "納米", "多普勒效應",
    # Buzzwords & slang
    "立馬", "給力", "走心", "膠水語言", "閉環", "賦能", "痛點", "抓手", "打法", "降維打擊",
    "忽悠", "吐槽", "老鐵", "小夥伴", "接地氣", "腦洞大開", "總而言之", "綜上所述", "讓我們拭目以待",
    "妥妥的", "特麼", "牛逼", "打call", "吃瓜", "帶節奏", "割韭菜", "智商稅", "高大上", "內卷",
    # Mainland translation names (foreign figures & places)
    "奧巴馬", "特朗普", "撒切爾", "普京", "澤連斯基", "戈爾巴喬夫", "斯大林", "丘吉爾",
    "艾森豪威爾", "肯尼迪", "里根", "尼克松", "基辛格", "喬布斯", "蓋茨", "扎克伯格", "貝索斯",
    "斯皮爾伯格", "達芬奇", "梵高", "畢加索", "莫奈", "肖邦", "莫扎特", "玻爾", "薛定諤",
    "開普勒", "奧本海默", "馮諾依曼", "笛卡爾", "新西蘭", "悉尼", "堪培拉", "聖何塞", "得州",
    "休斯敦", "蒙特利爾", "迪拜", "阿布扎比", "卡塔爾", "沙特", "伊斯坦布爾", "戛納", "佛羅倫薩",
    "格魯吉亞", "阿塞拜疆", "肯尼亞", "尼日利亞", "埃塞俄比亞", "索馬里", "坦桑尼亞", "莫桑比克"
]

# Universal Negative Prompt Tokens that apply to all videos & image generations:
# Enforces strictly correct human anatomy, clear high-definition facial features, and no identical faces
UNIVERSAL_ANATOMY_NEGATIVE = (
    "extra arms, extra hands, multiple arms, 4 arms, 3 arms, duplicate arms, duplicate hands, "
    "extra limbs, mutated hands, deformed fingers, extra fingers, missing fingers, fused fingers, "
    "malformed limbs, malformed hands, poorly drawn hands, floating limbs, disconnected limbs, "
    "unnatural body posture, unergonomic body, physically impossible anatomy, bad anatomy, "
    "deformed anatomy, distorted body, duplicate body parts"
)

UNIVERSAL_FACE_QUALITY_NEGATIVE = (
    "featureless face, blurry face, low quality face, indistinct facial features, blank face, "
    "melted face, deformed face, poorly drawn face, disfigured face, faceless, bad face proportions, "
    "distorted eyes, asymmetrical face, morbid facial features, missing facial features"
)

UNIVERSAL_ANTI_CLONE_NEGATIVE = (
    "multiple people with the same face, cloned faces, identical faces, duplicate faces, "
    "identical twins, triplets, clone army, copy-paste faces, identical hairstyles, "
    "identical clothing, identical expressions, repeated facial features across different people, "
    "cloned crowd, identical facial structure, lookalike group, uniform faces, identical siblings, "
    "cloned children, identical boy faces, same face syndrome"
)

UNIVERSAL_TEXT_NEGATIVE = (
    "text, watermark, logo, chinese text, chinese characters, hanzi, kanji, subtitles, "
    "typography, words, letters, signage text, billboard text, newspaper text, labels, "
    "distorted letters, faux chinese, gibberish characters, text on screens, text on signs, "
    "distorted typography, artificial glyphs, unreadable writing"
)

UNIVERSAL_ANACHRONISM_NEGATIVE = (
    "modern weapons, bolt-action rifle, semi-automatic rifle, assault rifle, box magazine, "
    "tactical scope, iron post rifle sight, plastic gun stock, flaming fantasy spear, glowing magic blade, "
    "modern military uniform, modern helmet, European plate armor in Asian battles, Mongol or wrong-dynasty armor hybrid, "
    "European triangular swallowtail pennant, clone army of identical horned helmets, gibberish kanji on lanterns or banners, "
    "tall steep pointed wizard cone hat with knob finial, Qing dynasty funnel hat, steep bamboo coolie cone hat, "
    "Chinese seal stamp, WWI dirt trench with wooden crates, modern glass-window cabin, modern buildings, skyscrapers, "
    "asphalt roads, power lines, telephone poles, modern vehicles, anachronistic props, fantasy armor, sci-fi elements"
)

HISTORICAL_VISUAL_PILLARS_RULE = (
    "3-PILLAR HISTORICAL VISUAL FIDELITY (COSTUME × WEAPON/PROP MECHANICS × CONTEXTUAL BACKGROUND VIEW):\n"
    "   - Pillar 1 — Character Costume: Match the exact century/culture garment & armor silhouette, headgear, footwear, "
    "fabric/lacquer materials, and faction colors with RANK-ACCURATE VARIETY (rank-and-file soldiers in plain period "
    "headgear/armor vs. distinct officers — NEVER a clone army of identical horned generals or European/Mongol/wrong-dynasty hybrids; "
    "Japanese ashigaru wear VERY LOW, wide, smooth rounded shallow-dome matte-iron jingasa war hats (flat inverted saucer/bowl silhouette "
    "with smooth rounded top — NEVER steep pointed cones or knobbed funnel hats) over plain dark iron okashi-gusoku breastplates with "
    "cloth waist sash and hanging kusazuri tassets).\n"
    "   - Pillar 2 — Weapon & Prop Mechanics: Describe the LITERAL PHYSICAL CONSTRUCTION of period weapons, banners, and lighting "
    "(e.g. 1584 Japanese tanegashima matchlock: slender octagonal dark-iron barrel bound with brass bands to a thin tapered wooden "
    "cheek-stock with NO shoulder buttstock, brass serpentine matchlock with burning rope slow-match, zero box magazine/scope; "
    "Japanese banners as tall narrow vertical rectangular nobori/sashimono on L-shaped bamboo poles with zero gibberish text, "
    "NEVER European triangular pennants; plain pine torches or blank paper lanterns, NEVER flaming fantasy spears).\n"
    "   - Pillar 3 — Background View in Scene Context: Background topography, fortifications, architecture, native foliage, weather, "
    "time-of-day, and troop movement direction MUST strictly match the exact scene description (e.g. standing bundled bamboo take-taba "
    "shields lashed atop a packed-earth rampart overlooking Japanese plains — NOT a WWI dirt trench with wooden crates; Sengoku cloth "
    "jinmaku camp curtains and iron cooking pots in cedar mist — NOT a burning modern cabin with glass windows)."
)

UNIVERSAL_HISTORICAL_ACCURACY_RULE = (
    "100% HISTORICAL FACT ACCURACY (ZERO FABRICATION / ZERO ANACHRONISMS): "
    "Every historical date, year, battle chronology, troop size, casualty figure, commander name, "
    "clan/faction allegiance at the exact time of the event, weapon/equipment, tactic, treaty, "
    "and geographic location MUST adhere 100% strictly to verified historical facts and mainstream "
    "academic consensus. ZERO fabricated events, ZERO invented dialogue or dramatic heroics, "
    "ZERO conflated timelines, and ZERO exaggerated casualty/wipeout claims; when primary sources "
    "give a scholarly range, state it explicitly as an attested estimate/range."
)

SINGLE_PROMPT_NO_LEAKAGE_RULE = (
    "SINGLE-PROMPT POSITIVE-ONLY ENCODING (NO NEGATIVE-WORD LEAKAGE): "
    "When calling single-prompt image generators that lack a separate negative_prompt field (e.g. fal-ai/flux-pro/v1.1), "
    "NEVER write negative phrases containing unwanted nouns ('NO Qing hat', 'NO feather plumes', 'NO knob', 'NO Chinese hanfu') "
    "— those tokens activate the unwanted concepts! Use ONLY purely positive target-culture/era visual nouns and cinema references "
    "(e.g. Kurosawa's Ran / Sekigahara 2017), OR prefer reference-conditioned image generation (Nano Banana) referencing "
    "data/references/sengoku_ashigaru_jingasa_ref.jpg for Japanese ashigaru."
)

HISTORICAL_PORTRAIT_AUTHENTICITY_RULE = (
    "HISTORICAL PORTRAIT AGE, HAIR & ATTIRE ACCURACY: "
    "Always match the commander's exact historical age and facial hair at the battle year (e.g. 19-year-old clean-shaven Kobayakawa Hideaki — "
    "zero mustache/beard). For Sengoku samurai portraits, depict unmistakable Japanese kabuto + layered shikoro neck guard + tosei-gusoku armor "
    "(avoid bareheaded topknot prompts in text-only models, which drift into Chinese wuxia robes). "
    "Every saved portrait file in assets/portraits/ MUST be wired into index.html with a localized Kanji name."
)

UNIVERSAL_QUALITY_NEGATIVE = (
    f"{UNIVERSAL_ANATOMY_NEGATIVE}, {UNIVERSAL_FACE_QUALITY_NEGATIVE}, "
    f"{UNIVERSAL_ANTI_CLONE_NEGATIVE}, {UNIVERSAL_TEXT_NEGATIVE}"
)


def build_historically_grounded_video_prompt(
    prompt: str,
    world_setting: dict | None = None,
    strict_historical_accuracy: bool = True,
) -> str:
    """Append an era-locked 100% historical accuracy directive to AI image-to-video prompts."""
    base = str(prompt or "").strip()
    if not strict_historical_accuracy:
        return base
    ws = world_setting if isinstance(world_setting, dict) else {}
    era = str(ws.get("temporal_era") or "").strip()
    env = str(ws.get("environment_reality") or "").strip()
    negs = ws.get("negative_anachronisms") or []
    if isinstance(negs, list):
        neg_str = ", ".join(str(x).strip() for x in negs if str(x).strip())
    else:
        neg_str = str(negs).strip()
    parts = [
        "100% historical accuracy across character costume/armor rank variety, literal period weapon/banner construction, "
        "and contextual background view matching the exact scene description"
    ]
    if era and era.lower() not in {"contemporary", "modern"}:
        parts.append(f"exact era: {era}")
    if env and env.lower() not in {"realistic authentic environment"}:
        parts.append(f"authentic setting: {env[:160]}")
    avoid = neg_str or UNIVERSAL_ANACHRONISM_NEGATIVE
    parts.append(f"strictly avoid anachronisms ({avoid[:240]})")
    suffix = "; ".join(parts) + "."
    return f"{base} {suffix}".strip() if base else suffix


def build_image_system_prompt(negative_prompt: str | list[str] | None = None) -> str:
    """Builds a strict system prompt instruction for image generation backends (Gemini, Imagen, etc.).
    
    Explicitly enforces visual style faithfulness, anti-cloning negative constraints, distinct individual
    facial diversity, biologically accurate anatomy, and total avoidance of malformed Chinese or English text.
    """
    full_neg = merge_negative_prompts(UNIVERSAL_QUALITY_NEGATIVE, negative_prompt)
    return (
        "You are an expert visual director and versatile image generator executing the requested art style with strict visual fidelity.\n"
        "CRITICAL SYSTEM DIRECTIVES & STRICT NEGATIVE CONSTRAINTS:\n"
        "1. STRICT VISUAL STYLE FAITHFULNESS:\n"
        "   - Strictly adhere to the primary medium and visual art style specified in the prompt.\n"
        "   - When a 2D vector illustration, flat line-art, editorial graphic, or minimalist cartoon style is requested, "
        "STRICTLY NEVER render 3D CGI, 3D claymation, Pixar-style 3D characters, or photorealistic human skin textures.\n"
        "2. STRICTLY NO IDENTICAL FACES / ANTI-CLONING:\n"
        "   - When multiple people, children, groups, or crowds appear in the scene, EVERY SINGLE individual "
        "MUST have a distinct, unique facial appearance, individual bone structure, different eye shape, "
        "distinct haircut or hairstyle, varied skin tone/texture, and individual personal facial expressions.\n"
        "   - NEVER generate cloned faces, identical lookalikes, duplicate triplets/twins, copy-paste features, "
        "or same face syndrome across different people in the same frame.\n"
        "3. BIOLOGICALLY ACCURATE ANATOMY:\n"
        "   - Every human figure must have strictly and exactly two natural arms, two natural hands, "
        "five fingers per hand, and natural ergonomic posture.\n"
        "4. STRICTLY NO TEXT / NO CHINESE CHARACTERS:\n"
        "   - Absolutely NO written text, no Chinese characters (漢字), no English letters, no words, no subtitles, "
        "no watermarks, and no fake gibberish typography anywhere in the image.\n"
        "   - All signboards, digital screens, monitors, blueprints, newspapers, documents, street banners, and "
        "commercial billboards must be completely blank, unwritten, or contain purely abstract visual graphics/icons "
        "with zero readable text or characters.\n"
        "5. STRICT HISTORICAL & PERIOD ACCURACY (ZERO ANACHRONISMS):\n"
        f"   - {HISTORICAL_VISUAL_PILLARS_RULE}\n"
        "   - Strictly avoid anachronisms, modern buildings, asphalt roads, power lines, fantasy armor, or wrong-era insignia.\n"
        f"6. NEGATIVE PROMPT (STRICTLY AVOID AND EXCLUDE):\n"
        f"   {full_neg}\n"
    )


def merge_negative_prompts(*prompts: str | list[str] | None) -> str:
    """Combines negative prompt strings or lists into a unified, deduplicated comma-separated string."""
    seen = set()
    tokens = []
    for p in prompts:
        if not p:
            continue
        if isinstance(p, list):
            raw_items = p
        else:
            raw_items = str(p).split(",")
        for item in raw_items:
            clean = item.strip().strip('"').strip("'")
            if not clean:
                continue
            key = clean.lower()
            if key not in seen:
                seen.add(key)
                tokens.append(clean)
    return ", ".join(tokens)

NARRATION_RULES = f"""Rules for narration:
- Build a memorable story, not a list of facts: establish a central curiosity question, raise or complicate the stakes across sections, and pay it off clearly.
- Opening rule: begin with a concrete image, surprising detail, or unresolved question. Do not open by correcting the premise, disclaiming what is unproven, or listing an expert's interpretation. Earn the audience's curiosity first; introduce concise evidence limits alongside the relevant evidence later.
- Avoid repetitive hedging: attribute disputed claims clearly once, then move on. Do not stack variations of "not proven", "not confirmed", or "needs independent evidence" in adjacent sentences. Preserve necessary uncertainty without making every line a disclaimer.
- The hook and introduction must move quickly toward the first concrete piece of evidence. The hook poses the central question; the introduction advances it with a specific clue and must not repeat the hook or spend a paragraph explaining what the video cannot conclude.
- Give each section a distinct dramatic job and at least one concrete scene, decision, contrast, or reveal grounded in the research; vary pace between explanation and vivid moments.
- Prefer specific, surprising details over generic claims. Use restraint: never invent conflict, emotion, dialogue, or certainty for drama.
- End on one resonant image, consequence, question, or creator insight that grows naturally from the evidence; avoid generic moralizing or a routine recap.
- Write for the ear: natural spoken sentences, varied length, mostly 8-22 words.
- For Chinese narration, write decades in their natural spoken form (六〇年代 as 六十年代, 二〇〇〇年代 as 兩千年代); never use 〇. Write film and book titles as plain spoken words without Chinese title brackets, quotation marks, or colons; retain commas and sentence-ending punctuation for natural pauses.
- Fast micro-documentary pacing: break narration into short, punchy clauses (6-14 Chinese characters per clause), with tight 14-22 character semantic beats.
- Zero filler words: Strictly eliminate verbal crutches and empty filler phrases such as "然後", "其實呢", "其實", "我們可以看到", "可以看到", "接下來我們看", "值得一提的是", "也就是說", "事實上". Move the narrative forward with direct subject-verb-impact delivery.
- Concrete examples and numbers beat vague claims. Do not invent precise statistics; prefer ranges or qualitative statements when unsure.
- Number formatting for every scene's narration: never use punctuation as a thousands-grouping separator. Write 1000, not 1,000; write 11萬3900, not 11萬3,900. Keep numerical values contiguous and preserve their meaning; decimal points or signs may be used when mathematically necessary.
- No markdown, no headings, no bullet points, no emojis, no stage directions, no speaker labels.
- Never include editorial timing labels such as [00:00 - 00:35] in narration; timing belongs in scene metadata, not spoken text.
- Do not recap the previous section; move the story forward.
- Never use these English buzzwords: {", ".join(BANNED_PHRASES)}.
- When writing in Chinese, strictly use Taiwan Traditional Chinese (台灣正體中文 / 國語詞彙) and standard Taiwan translations (台灣翻譯名稱), and never use Mainland Chinese buzzwords, tech jargon, or translation names: {", ".join(BANNED_MAINLAND_PHRASES)}.
- Strict factual grounding: Technical specifications, data rates, version features, and multipliers MUST strictly match the verified research dossier. Never guess or conflate version metrics (e.g. do not misattribute old speeds or bit rates to newer Bluetooth versions). Relative multipliers (e.g. "快上 X 倍") must mathematically agree with the referenced baseline number.
- {UNIVERSAL_HISTORICAL_ACCURACY_RULE}
"""
