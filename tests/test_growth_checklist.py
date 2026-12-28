"""Unit tests for the YouTube 48h Growth Checklist (1萬點閱 × 1萬訂閱 checks)."""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from core.chapter_framework import plan_chapter_chunks
from core.growth_checklist import (
    audit_analytical_neutrality,
    audit_first_30s_retention,
    audit_mobile_thumbnail_readability,
    audit_mobile_title,
    get_growth_brief,
    get_post_upload_tracker,
    save_growth_brief,
    update_post_upload_tracker,
    validate_pinned_comment,
)


class _DummyProject:
    def __init__(self, tmp_path: Path, title: str = "花1兆美元竟造不出船？美軍致命死穴", topic: str = "美軍造船危機", scenes=None):
        self.id = "test_proj"
        self.root = tmp_path
        self.lock = threading.Lock()
        self.data = SimpleNamespace(
            title=title,
            topic=topic,
            settings={},
            outputs={},
        )
        self._scenes = scenes or []
        self.saved = 0

    def active_scenes(self):
        return list(self._scenes)

    def save(self):
        self.saved += 1


def _scene(sid: int, nar: str, dur: float = 5.0, section: str = "Body"):
    return SimpleNamespace(
        scene_id=sid,
        narration=nar,
        audio_duration=dur,
        estimated_duration=dur,
        duration=dur,
        section=section,
        enabled=True,
    )


def test_mobile_title_truncation_detection():
    from core.growth_checklist import MOBILE_TITLE_SAFE_UNITS

    assert MOBILE_TITLE_SAFE_UNITS == 26.0

    short_ok = audit_mobile_title("5分鐘瞭解:花1兆美元竟造不出船？美軍死穴")
    assert short_ok["status"] == "pass"
    assert short_ok["will_truncate"] is False

    hinton_over = audit_mobile_title("人類只配守發電廠當奴隸？AI教父反擊黃仁勳，留下一句震撼鐵律")
    assert hinton_over["status"] == "warning"
    assert hinton_over["will_truncate"] is True

    too_long = audit_mobile_title("5分鐘瞭解:為什麼美軍花了一兆美元的國防預算最後竟然連一艘主力軍艦都造不出來背後的驚人真相")
    assert too_long["status"] == "warning"
    assert too_long["will_truncate"] is True
    assert len(too_long["truncated_part"]) > 0


def test_mobile_thumbnail_readability_audit(tmp_path: Path):
    # Flat muddy gray image should fail or warn
    muddy = tmp_path / "muddy.png"
    Image.new("RGB", (1280, 720), (120, 120, 120)).save(muddy)
    muddy_res = audit_mobile_thumbnail_readability(muddy)
    assert muddy_res["status"] in ("warning", "fail")
    assert muddy_res["score"] < 7.5

    # High-contrast crisp banner should pass
    crisp = tmp_path / "crisp.png"
    im = Image.new("RGB", (1280, 720), (10, 14, 24))
    dr = ImageDraw.Draw(im)
    dr.rectangle([80, 180, 1200, 540], fill=(255, 230, 0))
    dr.rectangle([160, 260, 1120, 460], fill=(15, 23, 42))
    im.save(crisp)
    crisp_res = audit_mobile_thumbnail_readability(crisp)
    assert crisp_res["status"] == "pass"
    assert crisp_res["score"] >= 7.5


def test_first_30s_retention_audit_flags_greeting_and_passes_strong_hook(tmp_path: Path):
    bad_scenes = [
        _scene(1, "大家好，歡迎來到我們的頻道，今天我們要來介紹美軍造船。", dur=12.0, section="Intro"),
        _scene(2, "接下來我們先從歷史背景開始說起。", dur=15.0, section="Body"),
    ]
    bad_proj = _DummyProject(tmp_path, scenes=bad_scenes)
    bad_res = audit_first_30s_retention(bad_proj)
    assert bad_res["status"] in ("warning", "fail")
    assert bad_res["score"] < 8.0

    good_scenes = [
        _scene(1, "花1兆美元竟然造不出一艘新軍艦？美軍最怕曝光的死穴就在這。", dur=5.0, section="Hook"),
        _scene(2, "這背後的代價遠比你想得恐怖，三大造船廠同時陷入停擺。", dur=5.0, section="Hook"),
        _scene(3, "關鍵數字顯示交期已經延後三年，敵國卻正在加速下水。", dur=5.0, section="Act 1"),
        _scene(4, "為什麼全球最強海軍會落到這個地步？第一個陷阱是供應鏈。", dur=5.0, section="Act 1"),
        _scene(5, "接著看第二個更致命的結構問題。", dur=6.0, section="Act 1"),
    ]
    good_proj = _DummyProject(tmp_path, scenes=good_scenes)
    good_res = audit_first_30s_retention(good_proj)
    assert good_res["status"] == "pass"
    assert good_res["score"] >= 8.0


def test_pinned_comment_validation():
    assert validate_pinned_comment("記得訂閱")["valid"] is False
    assert validate_pinned_comment("https://youtu.be/abc12345678")["valid"] is False
    good = validate_pinned_comment(
        "看完這支還想搞懂背後的晶片戰局？點這支 5 分鐘一次看懂完整推演 👉 https://youtu.be/abc12345678"
    )
    assert good["valid"] is True


def test_growth_brief_and_48h_tracker_single_variable(tmp_path: Path):
    proj = _DummyProject(tmp_path)
    proj.data.outputs["youtube_video_id"] = "dQw4w9WgXcQ"
    proj.data.outputs["youtube_url"] = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    proj.data.outputs["youtube_uploaded_at"] = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()

    save_growth_brief(proj, {
        "target_audience": "關心國際局勢與科技趨勢的台灣觀眾",
        "click_reason": "1 兆美元卻造不出船的極端反差",
        "next_step_video_title": "台積電的真正底牌",
        "next_step_video_url": "https://youtu.be/abc12345678",
    })
    brief = get_growth_brief(proj)
    assert "關心國際局勢與科技趨勢" in brief["target_audience"]

    # Inside 48h window with low impressions -> title edit guarded
    t1 = update_post_upload_tracker(proj, {"retention_30s_pct": 72.5, "impressions": 450, "ctr_pct": 4.2})
    assert t1["retention_status"] == "healthy"
    assert t1["in_48h_window"] is True
    assert t1["can_edit_title"] is False

    # Single-variable experiment log rejects invalid variable
    with pytest.raises(ValueError):
        update_post_upload_tracker(proj, {"add_experiment": {"variable": "title_and_thumb", "note": "both"}})

    # Logging two different variables within 24h emits single-variable warning
    update_post_upload_tracker(proj, {"add_experiment": {"variable": "thumbnail", "note": "上傳 A/B/C 縮圖"}})
    t2 = update_post_upload_tracker(proj, {"impressions": 3200, "add_experiment": {"variable": "title", "note": "微調前 10 字"}})
    assert t2["can_edit_title"] is True
    assert len(t2["experiments"]) == 2
    assert "一次只改一個變因" in t2["experiments"][-1]["warning"]


def test_chapter_framework_prevents_micro_fragmentation():
    # 12 scenes x 25s = 300s (5 minutes) across 6 sections -> default 45s min should merge tiny slices
    scenes = [
        _scene(i + 1, f"段落 {i + 1} 內容", dur=25.0, section=f"章節{i + 1}")
        for i in range(12)
    ]
    chunks = plan_chapter_chunks(scenes)
    assert len(chunks) <= 7
    assert len(chunks) >= 3


def test_early_spoiler_detection_in_opening_and_title(tmp_path: Path):
    # Early reveal inside 0-25s should trigger warning
    spoiler_scenes = [
        _scene(1, "所有名嘴都在分析盧秀燕和鄭麗文，但他們全看錯了？", dur=6.0, section="Hook"),
        _scene(2, "2028最大贏家極大機率不是這三個人，而是現在低調到消失的侯友宜。", dur=6.0, section="Hook"),
        _scene(3, "關鍵數據一攤開，局面立刻明朗。", dur=6.0, section="Act 1"),
        _scene(4, "第一步先看選後民調板塊。", dur=6.0, section="Act 1"),
        _scene(5, "接著看第二組結構指標。", dur=6.0, section="Act 1"),
    ]
    proj_early = _DummyProject(tmp_path, title="2028最大贏家竟是沒人提的他？", scenes=spoiler_scenes)
    res_early = audit_first_30s_retention(proj_early)
    spoiler_check = next(c for c in res_early["checks"] if c["title"] == "開頭防爆雷與懸念保留")
    assert spoiler_check["status"] == "warning"

    # Title itself spoiling the named answer should also warn
    clean_scenes = [
        _scene(1, "所有名嘴都在分析三大熱門人選，但他們可能漏看了什麼？", dur=6.0, section="Hook"),
        _scene(2, "選後民調出現一個詭異斷層，讓整個藍營僵住。", dur=6.0, section="Hook"),
        _scene(3, "關鍵數字顯示交接時間點正在改變局勢。", dur=6.0, section="Act 1"),
        _scene(4, "第一步先看選後版圖怎麼重新洗牌。", dur=6.0, section="Act 1"),
        _scene(5, "真正的變數我們留在後面揭曉。", dur=6.0, section="Act 1"),
    ]
    proj_title_spoiler = _DummyProject(tmp_path, title="鄭麗文必敗！2028最大贏家竟是侯友宜？", scenes=clean_scenes)
    res_title = audit_first_30s_retention(proj_title_spoiler)
    title_check = next(c for c in res_title["checks"] if c["title"] == "開頭防爆雷與懸念保留")
    assert title_check["status"] == "warning"
    assert "影片標題" in title_check["detail"]

    # Clean open-loop title + narration passes
    proj_ok = _DummyProject(tmp_path, title="鄭麗文必敗！2028最大贏家竟是沒人提的他？", scenes=clean_scenes)
    res_ok = audit_first_30s_retention(proj_ok)
    ok_check = next(c for c in res_ok["checks"] if c["title"] == "開頭防爆雷與懸念保留")
    assert ok_check["status"] == "pass"


def test_act1_preamble_speed_guard(tmp_path: Path):
    slow_scenes = [
        _scene(1, "大家都在討論誰會勝出，關鍵其實不在表面？", dur=20.0, section="開場引言"),
        _scene(2, "時間回到開票夜，四個人陷入僵局。", dur=35.0, section="前言背景"),
        _scene(3, "現在回顧選區結構與基本盤。", dur=35.0, section="前言背景"),
        _scene(4, "現在才進入 Act 1 第一項證據。", dur=20.0, section="Act 1"),
    ]
    proj_slow = _DummyProject(tmp_path, title="誰會勝出？", scenes=slow_scenes)
    res_slow = audit_first_30s_retention(proj_slow)
    assert res_slow["act1_start_seconds"] == 90.0
    act_check = next(c for c in res_slow["checks"] if "Act 1" in c["title"])
    assert act_check["status"] == "warning"

    fast_scenes = [
        _scene(1, "誰會勝出？關鍵數字藏在台中選區。", dur=6.0, section="Hook"),
        _scene(2, "開票夜的結果讓檯面三人同時受困。", dur=8.0, section="Intro"),
        _scene(3, "Act 1 直接看第一份民調斷層。", dur=6.0, section="Act 1"),
        _scene(4, "中間選民的移動幅度高達 14%。", dur=6.0, section="Act 1"),
    ]
    proj_fast = _DummyProject(tmp_path, title="誰會勝出？", scenes=fast_scenes)
    res_fast = audit_first_30s_retention(proj_fast)
    assert res_fast["act1_start_seconds"] == 14.0
    act_check_fast = next(c for c in res_fast["checks"] if "Act 1" in c["title"])
    assert act_check_fast["status"] == "pass"


def test_analytical_neutrality_flags_loaded_terms_and_passes_neutral():
    loaded_scenes = [
        _scene(1, "先看選後民調板塊。", dur=30.0, section="Hook"),
        _scene(2, "她代表親外部敵對勢力、向威脅低頭的路線。", dur=20.0, section="Act 1"),
    ]
    res_bad = audit_analytical_neutrality(loaded_scenes)
    assert res_bad["status"] == "warning"
    assert len(res_bad["matches"]) == 1
    assert res_bad["matches"][0]["timestamp_seconds"] == 30.0
    assert "外部敵對勢力" in res_bad["matches"][0]["terms"]

    neutral_scenes = [
        _scene(1, "選後民調顯示，她在中間選民支持度滑落至 21%。", dur=20.0, section="Act 1"),
        _scene(2, "地方候選人選前刻意拉開距離，以降低跨區外溢效應。", dur=20.0, section="Act 1"),
    ]
    res_ok = audit_analytical_neutrality(neutral_scenes)
    assert res_ok["status"] == "pass"
    assert res_ok["matches"] == []


def test_mobile_thumbnail_readability_flags_cluttered_config(tmp_path: Path):
    crisp = tmp_path / "crisp.png"
    im = Image.new("RGB", (1280, 720), (10, 14, 24))
    dr = ImageDraw.Draw(im)
    dr.rectangle([80, 180, 1200, 540], fill=(255, 230, 0))
    dr.rectangle([160, 260, 1120, 460], fill=(15, 23, 42))
    im.save(crisp)

    cluttered_cfg = {
        "top_kicker": "2028 藍營最大逆轉",
        "main_title": "鄭敗盧蔣不動",
        "left_line1": "台中失守衝擊",
        "left_line2": "守住400萬票倉",
        "right_line1": "12/25卸任零包袱",
        "right_line2": "坐等戰場清場",
    }
    res_cluttered = audit_mobile_thumbnail_readability(crisp, thumbnail_config=cluttered_cfg)
    assert res_cluttered["text_blocks_count"] == 6
    assert "文字區塊過多" in res_cluttered["message"]

    minimal_cfg = {
        "top_kicker": "",
        "main_title": "2028大逆轉",
        "left_line1": "他竟沒沾到血",
        "left_line2": "",
        "right_line1": "",
        "right_line2": "",
    }
    res_minimal = audit_mobile_thumbnail_readability(crisp, thumbnail_config=minimal_cfg)
    assert res_minimal["text_blocks_count"] == 2
    assert res_minimal["status"] == "pass"
    assert res_minimal["score"] > res_cluttered["score"]


def test_first_sentence_hook_recognizes_chinese_quantities_and_still_flags_flat_or_greeting(tmp_path: Path):
    # Authentic Taiwan Mandarin spoken quantity + conflict hook should pass
    bt_scenes = [
        _scene(1, "你花了八千塊買旗艦藍牙耳機，走到路口還是瞬間斷線。", dur=4.7, section="Hook"),
        _scene(2, "這筆帳九成的人都算在耳機頭上，但手機跟筆電裡藏著元兇。", dur=6.4, section="Hook"),
        _scene(3, "藍牙連線從來不是耳機一個人的事。", dur=2.6, section="Intro"),
        _scene(4, "它是三方接力賽，任一層搶拍聲音就會蒸發。", dur=8.5, section="Intro"),
        _scene(5, "藍牙跟 Wi-Fi 全都擠在 2.4 GHz 車道上。", dur=6.5, section="Act 1"),
    ]
    res_bt = audit_first_30s_retention(_DummyProject(tmp_path, title="藍牙耳機斷線真兇？", topic="藍牙耳機斷線", scenes=bt_scenes))
    hook_check = next(c for c in res_bt["checks"] if "開頭第一句抓力" in c["title"])
    assert hook_check["status"] == "pass"
    pace_check = next(c for c in res_bt["checks"] if "前 30 秒畫面節奏" in c["title"])
    assert pace_check["status"] == "pass"

    # Flat declarative opening without hook signal must still warn
    flat_scenes = [
        _scene(1, "這是一段關於無線技術的說明。", dur=5.0, section="Intro"),
        _scene(2, "接著介紹基本原理。", dur=5.0, section="Act 1"),
        _scene(3, "第三段討論硬體。", dur=5.0, section="Act 1"),
        _scene(4, "第四段討論軟體。", dur=5.0, section="Act 1"),
    ]
    res_flat = audit_first_30s_retention(_DummyProject(tmp_path, title="無線技術說明", topic="無線技術", scenes=flat_scenes))
    flat_check = next(c for c in res_flat["checks"] if "開頭第一句抓力" in c["title"])
    assert flat_check["status"] == "warning"

    # Greeting opener must still fail
    greet_scenes = [_scene(1, "大家好，歡迎收看今天的節目。", dur=5.0, section="Intro")]
    res_greet = audit_first_30s_retention(_DummyProject(tmp_path, title="節目", topic="節目", scenes=greet_scenes))
    greet_check = next(c for c in res_greet["checks"] if "開頭第一句抓力" in c["title"])
    assert greet_check["status"] == "fail"
