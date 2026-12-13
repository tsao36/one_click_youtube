"""Tests for Pinterest real photo search integration in providers.stock_client."""
from __future__ import annotations

import providers.stock_client as sc


class _FakeResponse:
    def __init__(self, status_code: int = 200, text: str = "", payload=None):
        self.status_code = status_code
        self.text = text
        self._payload = payload

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, responses):
        self.headers = {}
        self.calls = []
        self._responses = list(responses)

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, params, headers, dict(self.headers)))
        return self._responses.pop(0)


def test_normalize_pinterest_cookie():
    assert sc._normalize_pinterest_cookie("") == ""
    assert sc._normalize_pinterest_cookie("abc123token") == "_pinterest_sess=abc123token"
    assert sc._normalize_pinterest_cookie("Cookie: _pinterest_sess=xyz; csrftoken=123") == "_pinterest_sess=xyz; csrftoken=123"


def test_search_pinterest_parses_pins_and_skips_promoted_and_tiny(monkeypatch):
    payload = {
        "resource_response": {
            "data": {
                "results": [
                    {
                        "id": "promoted1",
                        "is_promoted": True,
                        "images": {"orig": {"url": "https://i.pinimg.com/originals/ad.jpg", "width": 1200, "height": 800}},
                    },
                    {
                        "id": "tiny1",
                        "images": {"orig": {"url": "https://i.pinimg.com/originals/tiny.jpg", "width": 100, "height": 100}},
                    },
                    {
                        "id": "pin123",
                        "grid_title": "Sunset Over Ocean",
                        "pinner": {"full_name": "Alice Photo"},
                        "images": {
                            "orig": {"url": "https://i.pinimg.com/originals/ok1.jpg", "width": 1600, "height": 1066},
                            "474x": {"url": "https://i.pinimg.com/474x/ok1.jpg", "width": 474, "height": 316},
                        },
                    },
                ]
            }
        }
    }
    fake_session = _FakeSession([
        _FakeResponse(200, text='{"appVersion":"deadbeef"}'),
        _FakeResponse(200, payload=payload),
    ])
    monkeypatch.setattr(sc.requests, "Session", lambda: fake_session)
    monkeypatch.setattr(sc, "get_secret", lambda key: "_pinterest_sess=testcookie" if key == "PINTEREST_COOKIE" else None)

    items = sc.search_pinterest("ocean sunset", media_type="image", limit=10)

    assert len(items) == 1
    assert items[0]["id"] == "pinterest_pin123"
    assert items[0]["source"] == "pinterest"
    assert items[0]["type"] == "image"
    assert items[0]["title"] == "Sunset Over Ocean"
    assert items[0]["author"] == "Alice Photo"
    assert items[0]["media_url"] == "https://i.pinimg.com/originals/ok1.jpg"
    assert items[0]["thumbnail_url"] == "https://i.pinimg.com/474x/ok1.jpg"
    assert items[0]["width"] == 1600
    assert items[0]["height"] == 1066
    assert fake_session.calls[1][2]["X-APP-VERSION"] == "deadbeef"
    assert fake_session.calls[1][3]["Cookie"] == "_pinterest_sess=testcookie"


def test_search_pinterest_skips_video_mode():
    assert sc.search_pinterest("ocean", media_type="video", limit=5) == []


def test_search_stock_media_routes_to_pinterest(monkeypatch):
    called = []
    monkeypatch.setattr(
        sc,
        "search_pinterest",
        lambda q, media_type="all", limit=15: called.append((q, media_type, limit)) or [
            {"id": "pinterest_1", "media_url": "https://i.pinimg.com/originals/a.jpg", "source": "pinterest", "type": "image"}
        ],
    )

    res = sc.search_stock_media("Taipei 101", media_type="image", source="pinterest", limit=8)

    assert len(res) == 1
    assert res[0]["source"] == "pinterest"
    assert called == [("Taipei 101", "image", 8)]
