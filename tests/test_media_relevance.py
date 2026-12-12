from core import real_asset_pipeline
from core.media_relevance import refine_scene_search_keyword, verify_scene_photo_candidates


def test_refine_scene_search_keyword_puts_named_subject_first(monkeypatch):
    captured = {}

    def fake_gemini_json(parts, max_tokens):
        captured["prompt"] = parts[0]["text"]
        captured["max_tokens"] = max_tokens
        return {"subject": "Yodobashi Camera", "country": "Japan", "era": "1980s"}

    monkeypatch.setattr(real_asset_pipeline, "_gemini_json", fake_gemini_json)

    query = refine_scene_search_keyword(
        "市場買氣瞬間急凍。起家於新宿的友都八喜，",
        "A late-1980s Shinjuku camera shop with 35mm cameras and lenses.",
        "Shinjuku West Exit Yodobashi Camera 1980s Japan",
        "Japanese electronics retailers",
    )

    assert query == "Yodobashi Camera Japan 1980s"
    assert "nearby city, station, or district" in captured["prompt"]
    assert captured["max_tokens"] >= 8192


def test_verify_scene_photo_candidates_only_accepts_direct_high_score(monkeypatch):
    captured = {}

    def fake_gemini_json(parts, max_tokens):
        captured["parts"] = parts
        return [
            {"index": 0, "direct_match": True, "score": 9, "visible_subject": "Camera shop", "reason": "Matches."},
            {"index": 1, "direct_match": True, "score": 7, "visible_subject": "Station", "reason": "Too broad."},
            {"index": 2, "direct_match": False, "score": 10, "visible_subject": "Station hall", "reason": "Wrong subject."},
        ]

    monkeypatch.setattr(real_asset_pipeline, "_gemini_json", fake_gemini_json)
    monkeypatch.setattr(real_asset_pipeline, "_jpeg_b64", lambda path, edge: "ZmFrZQ==")
    candidates = [
        {"path": "camera-shop.jpg", "title": "Yodobashi Camera"},
        {"path": "west-exit.jpg", "title": "Shinjuku West Exit"},
        {"path": "station.jpg", "title": "Shinjuku Station"},
    ]

    checks = verify_scene_photo_candidates(
        candidates,
        "Yodobashi Camera in Japan in the 1980s.",
        "A late-1980s camera shop with displayed cameras.",
        minimum_score=8,
    )

    assert [check["direct_match"] for check in checks] == [True, False, False]
    assert len([part for part in captured["parts"] if "inline_data" in part]) == 3


def test_verify_scene_photo_candidates_fails_closed_on_missing_verdict(monkeypatch):
    monkeypatch.setattr(real_asset_pipeline, "_gemini_json", lambda parts, max_tokens: [])
    monkeypatch.setattr(real_asset_pipeline, "_jpeg_b64", lambda path, edge: "ZmFrZQ==")

    checks = verify_scene_photo_candidates(
        [{"path": "unverified.jpg", "title": "Potential match"}],
        "A named store.",
        "A photo of that store.",
    )

    assert checks == []
