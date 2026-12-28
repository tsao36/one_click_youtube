"""Unit tests for YouTube SEO keyword tagging, autocomplete packing, and hashtag policy."""
from __future__ import annotations

import re

from core.models import Scene, Status
from core.project_manager import Project
from core import youtube_seo as yseo
from core import youtube_uploader as yu


def test_pack_youtube_tags_respects_500_char_limit_and_filters_spam():
    # Generate 40 tags that would easily exceed 500 chars
    raw_tags = ["AI影片", "YouTube", "台積電", "TSMC", "台積電 2奈米"] + [
        f"台灣半導體產業鏈深度關鍵字第{i:02d}組" for i in range(40)
    ]
    packed = yseo.pack_youtube_tags(raw_tags, max_chars=480, topic_context="台積電 2奈米製程")

    assert "AI影片" not in packed
    assert "YouTube" not in packed
    assert packed[0] == "台積電"
    assert packed[1] == "TSMC"
    assert yseo.youtube_tags_total_length(packed) <= 480
    assert len(packed) <= yseo.YOUTUBE_MAX_TAGS_COUNT

    # When topic is genuinely about AI video generation, "AI影片" is allowed
    packed_ai = yseo.pack_youtube_tags(["AI影片", "Sora 2", "影片生成"], topic_context="Sora AI影片生成革命")
    assert "AI影片" in packed_ai


def test_append_upload_hashtags_caps_at_5_total():
    many_tags = [f"關鍵字{i}" for i in range(30)]
    desc = "測試影片說明\n\n#既有標籤1 #既有標籤2"
    updated = yu._append_upload_hashtags(desc, many_tags)

    hashtags = re.findall(r"(?<!\w)#([^\s#]+)", updated)
    assert len(hashtags) == 5
    assert "既有標籤1" in hashtags
    assert "既有標籤2" in hashtags

    # If description already has 5 hashtags, no more are appended
    desc_full = "測試\n\n#一 #二 #三 #四 #五"
    assert yu._append_upload_hashtags(desc_full, many_tags) == desc_full


def test_extract_seed_queries_and_fast_fallback_tags():
    seeds = yseo.extract_seed_queries(
        "台積電2奈米為何讓Intel與Samsung追不上？",
        "5分鐘瞭解:台積電2奈米技術護城河",
        "TSMC 與 NVIDIA 合作推動 AI 晶片革命",
    )
    assert len(seeds) >= 2
    assert any("台積電" in s for s in seeds)

    tags = yseo.build_fast_fallback_tags(
        "台積電2奈米為何讓Intel與Samsung追不上？",
        "5分鐘瞭解:台積電2奈米技術護城河",
        "TSMC 與 NVIDIA 合作推動 AI 晶片革命",
    )
    assert len(tags) >= 6
    assert "AI影片" not in tags
    assert "5分鐘瞭解" in tags
    assert yseo.youtube_tags_total_length(tags) <= 480


def test_generate_youtube_seo_bundle_combines_tiers_autocomplete_and_caches(monkeypatch):
    p = Project.create("test_yt_seo_bundle")
    try:
        p.data.topic = "美軍軍費1兆美元為何造船輸給中國"
        p.data.title = "美軍軍費1兆美元為何造船輸給中國"
        s1 = Scene(scene_id=1, section="開場", narration="美國國防預算突破1兆美元，但造船產能面臨瓶頸。", audio_duration=6.0)
        s1.audio.status = Status.COMPLETED
        p.set_scenes([s1])

        llm_calls = {"count": 0}

        class _FakeLLM:
            def __init__(self, *args, **kwargs):
                pass

            def json(self, *args, **kwargs):
                llm_calls["count"] += 1
                return {
                    "core_queries": ["美國軍費", "美軍造船", "中美海軍", "國防預算"],
                    "long_tail_queries": ["美國軍費為什麼這麼高", "美軍造船廠現況", "中美軍事實力對比", "美國海軍造船落後原因"],
                    "entities_and_bilingual": ["US Navy", "五角大廈", "神盾艦", "GDP"],
                    "niche_clusters": ["地緣政治", "軍事科技", "國際局勢", "深度解析"],
                    "hashtags": ["美國軍費", "地緣政治", "軍事解析", "5分鐘瞭解"],
                    "seo_hook": "美國軍費飆破1兆美元，為何海軍造船速度卻大幅落後？帶你5分鐘看懂美軍造船廠背後的關鍵瓶頸與地緣政治影響。",
                }

        monkeypatch.setattr(
            yseo,
            "fetch_youtube_autocomplete_suggestions",
            lambda seeds, **kw: ["美國軍費 2026", "美軍造船 落後", "中美海軍 實力"],
        )
        monkeypatch.setattr("providers.llm.LLMClient", _FakeLLM)

        bundle = yseo.generate_youtube_seo_bundle(
            p,
            topic=p.data.topic,
            title=p.data.title,
            script_text="美國國防預算突破1兆美元...",
        )
        assert llm_calls["count"] == 1
        assert "美國軍費" in bundle["tags"]
        assert "美國軍費 2026" in bundle["tags"]
        assert "US Navy" in bundle["tags"]
        assert "5分鐘瞭解" in bundle["tags"]
        assert "AI影片" not in bundle["tags"]
        assert 3 <= len(bundle["hashtags"]) <= 5
        assert all(h.startswith("#") for h in bundle["hashtags"])
        assert "1兆美元" in bundle["seo_hook"]
        assert bundle["char_count"] <= 480

        # Second call uses cache (no extra LLM call)
        bundle2 = yseo.generate_youtube_seo_bundle(
            p,
            topic=p.data.topic,
            title=p.data.title,
            script_text="美國國防預算突破1兆美元...",
        )
        assert llm_calls["count"] == 1
        assert bundle2["tags"] == bundle["tags"]

        # force_refresh regenerates
        yseo.generate_youtube_seo_bundle(
            p,
            topic=p.data.topic,
            title=p.data.title,
            script_text="美國國防預算突破1兆美元...",
            force_refresh=True,
        )
        assert llm_calls["count"] == 2
    finally:
        Project.delete_project(p.id)


def test_generate_youtube_metadata_defer_slow_marks_tags_pending(monkeypatch):
    p = Project.create("test_yt_seo_fast")
    try:
        p.data.topic = "Wi-Fi 7 技術原理與實測"
        p.data.title = "Wi-Fi 7 技術原理與實測"
        s1 = Scene(scene_id=1, section="開場", narration="Wi-Fi 7 帶來 MLO 多重連接技術。", audio_duration=5.0)
        s2 = Scene(scene_id=2, section="核心", narration="320MHz 頻寬與 4K-QAM 調變。", audio_duration=5.0)
        s3 = Scene(scene_id=3, section="結尾", narration="現在值得升級嗎？", audio_duration=5.0)
        p.set_scenes([s1, s2, s3])

        def _boom(*args, **kwargs):
            raise AssertionError("Slow SEO generator must not run in defer_slow=True mode")

        monkeypatch.setattr(yu, "generate_luring_youtube_title", _boom)
        monkeypatch.setattr(yu, "generate_youtube_seo_bundle", _boom)

        meta = yu.generate_youtube_metadata(p, defer_slow=True)
        assert meta["tags_pending"] is True
        assert len(meta["tags"]) >= 5
        assert "AI影片" not in meta["tags"]
        assert len(meta["hashtags"]) <= 5
        assert meta["tags_char_count"] <= 480
    finally:
        Project.delete_project(p.id)


def test_generate_luring_youtube_title_uses_max_bait_and_retention_prompt(monkeypatch):
    p = Project.create("test_yt_max_bait_title")
    try:
        p.data.topic = "美軍軍費1兆美元為何造船輸給中國"
        p.data.title = "美軍軍費1兆美元為何造船輸給中國"
        captured: dict[str, str] = {}

        class _FakeLLM:
            def __init__(self, *args, **kwargs):
                pass

            def json(self, prompt, system="", **kwargs):
                captured["prompt"] = prompt
                captured["system"] = system
                return {
                    "best_title": "花1兆美元竟造不出船？美軍最怕曝光的致命死穴",
                    "candidates": [
                        "花1兆美元竟造不出船？美軍最怕曝光的致命死穴",
                        "你以為美國海軍無敵？這項產能竟落後200倍",
                        "五角大廈絕口不提的危機：為何錢越多船越少？",
                    ],
                }

        monkeypatch.setattr("providers.llm.LLMClient", _FakeLLM)

        best, cands = yu.generate_luring_youtube_title(
            p,
            p.data.title,
            script_text="美國國防預算突破1兆美元，但造船產能卻面臨驚人瓶頸。",
            force_refresh=True,
        )
        assert best == "花1兆美元竟造不出船？美軍最怕曝光的致命死穴"
        assert len(cands) == 3
        assert "Max Bait & Retention Focus" in captured["prompt"]
        assert "Open Loop" in captured["prompt"]
        assert "Delayed Payoff" in captured["prompt"]
        assert "18～26" in captured["prompt"]
        assert "maximum-bait CTR" in captured["system"]
        assert p.data.settings["youtube_luring_title_cache"]["strategy"] == "max_bait_and_retention"
        assert p.data.settings["youtube_luring_title_cache"]["mobile_safe_v2"] is True
    finally:
        Project.delete_project(p.id)


def test_generate_luring_youtube_title_retries_and_falls_back_on_oversized(monkeypatch):
    from core.growth_checklist import compute_mobile_display_units

    p = Project.create("test_yt_mobile_gate_retry")
    try:
        raw = "諾貝爾AI教父回擊黃仁勳！還曝超智慧只須一句鐵律"
        p.data.topic = raw
        p.data.title = raw

        # Case 1: first call oversized, retry succeeds with <= 26 units
        calls = {"n": 0}

        class _RetryOkLLM:
            def __init__(self, *args, **kwargs):
                pass

            def json(self, prompt, system="", **kwargs):
                calls["n"] += 1
                if calls["n"] == 1:
                    return {
                        "best_title": "人類只配守發電廠當奴隸？AI教父反擊黃仁勳，留下一句震撼鐵律",
                        "candidates": [
                            "人類只配守發電廠當奴隸？AI教父反擊黃仁勳，留下一句震撼鐵律",
                            "0%風險vs10%滅絕！AI教父正面反擊黃仁勳，曝超智慧唯一鐵律",
                        ],
                    }
                return {
                    "best_title": "AI教父反擊黃仁勳！留下一句鐵律",
                    "candidates": ["AI教父反擊黃仁勳！留下一句鐵律"],
                }

        monkeypatch.setattr("providers.llm.LLMClient", _RetryOkLLM)
        best, _ = yu.generate_luring_youtube_title(p, raw, force_refresh=True)
        assert calls["n"] == 2
        assert compute_mobile_display_units(best) <= 26.0
        assert best == "AI教父反擊黃仁勳！留下一句鐵律"

        # ensure_luring_youtube_title returns mobile_title_check
        enriched = yu.ensure_luring_youtube_title(p, force_refresh=False)
        assert enriched["mobile_title_check"]["status"] == "pass"
        assert enriched["mobile_title_check"]["will_truncate"] is False

        # Case 2: retry still oversized -> falls back to mobile-safe raw_title
        class _AlwaysLongLLM:
            def __init__(self, *args, **kwargs):
                pass

            def json(self, prompt, system="", **kwargs):
                long_t = "人類只配守發電廠當奴隸？AI教父反擊黃仁勳，留下一句震撼鐵律"
                return {"best_title": long_t, "candidates": [long_t]}

        monkeypatch.setattr("providers.llm.LLMClient", _AlwaysLongLLM)
        best2, _ = yu.generate_luring_youtube_title(p, raw, force_refresh=True)
        assert best2 == raw
        assert compute_mobile_display_units(best2) <= 26.0
    finally:
        Project.delete_project(p.id)


def test_app_js_refreshes_mobile_preview_on_async_title_swap():
    from pathlib import Path

    app_js = Path(r"c:\AI Project\Youtube_video\ui\app.js").read_text(encoding="utf-8")
    assert "const cutoff = isShort ? 24.0 : 26.0;" in app_js
    assert "let totalUnits = 0.0;" in app_js
    assert "if (res.mobile_title_check) currentYouTubeMetadata.mobile_title_check = res.mobile_title_check;" in app_js
    assert "if (typeof refreshYouTubeMobilePreview === 'function') refreshYouTubeMobilePreview();" in app_js


def test_extract_seed_queries_skips_generic_verbs_and_filters_irrelevant_autocomplete(monkeypatch):
    topic = "買了 Wi-Fi 7 卻覺得沒變快？揭開「MLO 多重連線」的底層真相與工程妥協"
    title = "別被極速規格騙了！Wi-Fi 7真正王牌是MLO，但廠商絕口不提這硬傷"

    seeds = yseo.extract_seed_queries(topic, title)
    assert "揭開" not in seeds
    assert all(s not in yseo._GENERIC_SEED_STOPWORDS for s in seeds)
    assert any("Wi-Fi" in s or "MLO" in s for s in seeds)

    raw_suggestions = [
        "揭開隱孕的真相",
        "揭開白月光騙局",
        "揭開鍋底見人心",
        "揭開深海秘藏",
        "揭開迷霧",
        "揭開",
        "Wi-Fi 7 MLO 缺點",
        "WiFi 7 路由器推薦",
    ]
    filtered = yseo.filter_relevant_autocomplete_hits(raw_suggestions, topic, title)
    assert filtered == ["Wi-Fi 7 MLO 缺點", "WiFi 7 路由器推薦"]

    # Also verify generate_youtube_seo_bundle filters polluted autocomplete before caching/tagging.
    p = Project.create("test_yt_seo_filter_ac")
    try:
        p.data.topic = topic
        p.data.title = title
        monkeypatch.setattr(
            yseo,
            "fetch_youtube_autocomplete_suggestions",
            lambda _seeds, **kw: raw_suggestions,
        )

        class _FakeLLM:
            def __init__(self, *args, **kwargs):
                pass

            def json(self, *args, **kwargs):
                return {
                    "core_queries": ["Wi-Fi 7", "MLO 多重連線", "Wi-Fi 7 缺點", "Wi-Fi 7 原理"],
                    "long_tail_queries": ["Wi-Fi 7 MLO 是什麼", "Wi-Fi 7 為什麼沒變快"],
                    "entities_and_bilingual": ["MLO", "eMLSR", "STR"],
                    "niche_clusters": ["硬體科普", "網路知識"],
                    "hashtags": ["WiFi7", "MLO技術", "網路科普"],
                    "seo_hook": "如果你正在找 Wi-Fi 7 MLO，這支影片我帶你看懂多重連線與工程妥協。",
                }

        monkeypatch.setattr("providers.llm.LLMClient", _FakeLLM)
        bundle = yseo.generate_youtube_seo_bundle(p, topic=topic, title=title)
        for junk in ("揭開隱孕的真相", "揭開白月光騙局", "揭開鍋底見人心", "揭開深海秘藏", "揭開迷霧", "揭開"):
            assert junk not in bundle["tags"]
            assert junk not in bundle["autocomplete_hits"]
        assert "Wi-Fi 7 MLO 缺點" in bundle["autocomplete_hits"]
        assert "WiFi 7 路由器推薦" in bundle["autocomplete_hits"]
        assert p.data.settings["youtube_seo_tags_cache"]["version"] == yseo.SEO_CACHE_VERSION
    finally:
        Project.delete_project(p.id)


def test_extract_seed_queries_and_autocomplete_block_slicing_and_offtopic():
    from core.taiwan_mandarin import normalize_to_taiwan_mandarin

    assert normalize_to_taiwan_mandarin("美國國家安全局") == "美國國家安全局"

    hinton_topic = "The Godfather of AI Geoffrey Hinton on AI Risks | TEDAI Vienna 2026 (Summary)"
    hinton_seeds = yseo.extract_seed_queries(hinton_topic, "諾貝爾AI教父回擊黃仁勳！還曝超智慧只須一句鐵律")
    for bad in ("The Godfat", "TEDAI Vien", "of AI", "on AI", "The Godfather", "Summary", "Risks"):
        assert bad not in hinton_seeds, f"Unexpected sliced/junk seed {bad!r} in {hinton_seeds}"

    sengoku_topic = "日本戰國時代 小牧・長久手之戰"
    sengoku_seeds = yseo.extract_seed_queries(sengoku_topic, "10萬打3萬竟卡關9個月？家康靠1座小山反殺2萬精銳！")
    for s in sengoku_seeds:
        assert not s.endswith("・"), f"Dangling punctuation in seed {s!r}"
        assert s != "日本戰國時代 小牧・"

    noisy_ac = [
        "anthropic ipo live",
        "anthropic pronunciation",
        "the man who sold the world david bowie",
        "Anthropic AI 加密漏洞",
        "AI 資安危機",
    ]
    clean_ac = yseo.filter_relevant_autocomplete_hits(
        noisy_ac,
        "Anthropic AI 挖出全球加密漏洞！CEO 急叩 NSA 攔截",
        "Anthropic AI 挖出全球加密漏洞",
    )
    assert "anthropic ipo live" not in clean_ac
    assert "anthropic pronunciation" not in clean_ac
    assert "the man who sold the world david bowie" not in clean_ac
    assert "Anthropic AI 加密漏洞" in clean_ac
    assert "AI 資安危機" in clean_ac
