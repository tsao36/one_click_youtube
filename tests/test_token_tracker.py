"""Unit tests for token tracking, waste calculation, and JSON database."""
import json
import pytest
from unittest.mock import MagicMock, patch

from core.token_tracker import (
    load_usage_db,
    record_usage,
    get_token_summary,
    get_daily_history,
    _empty_db,
    _atomic_write_json,
    USAGE_DB_PATH,
)
from providers.llm.base import LLMProvider
from providers.llm.gemini_provider import GeminiProvider
from providers.llm.openai_compat_provider import OpenAICompatProvider
from providers.llm.ollama_provider import OllamaProvider
from providers.llm import LLMClient


@pytest.fixture(autouse=True)
def clean_db(tmp_path, monkeypatch):
    """Use a temporary path for the token database for each test."""
    temp_db_path = tmp_path / "api_usage_test.json"
    monkeypatch.setattr("core.token_tracker.USAGE_DB_PATH", temp_db_path)
    _atomic_write_json(temp_db_path, _empty_db())
    yield temp_db_path


def test_record_usage_and_cumulative_ranking():
    # Record stage: research (1500 tokens)
    record_usage(
        stage="research",
        model="gemini-3.8-flash",
        prompt_tokens=1000,
        completion_tokens=500,
        wasted_tokens=0,
    )

    # Record stage: script (4000 tokens) - should be top consumer
    record_usage(
        stage="script",
        model="gemini-3.8-flash",
        prompt_tokens=2500,
        completion_tokens=1500,
        wasted_tokens=0,
    )

    # Record stage: scenes (800 tokens)
    record_usage(
        stage="scenes",
        model="gemini-3.8-flash",
        prompt_tokens=500,
        completion_tokens=300,
        wasted_tokens=0,
    )

    summary = get_token_summary()
    assert summary["total_tokens"] == 6300
    assert summary["prompt_tokens"] == 4000
    assert summary["completion_tokens"] == 2300
    assert summary["top_consumer"] == "script"

    stages = summary["stages"]
    assert len(stages) == 3
    # Check that stages are ranked in descending order of total_tokens
    assert stages[0]["stage"] == "script"
    assert stages[0]["total_tokens"] == 4000

    assert stages[1]["stage"] == "research"
    assert stages[1]["total_tokens"] == 1500

    assert stages[2]["stage"] == "scenes"
    assert stages[2]["total_tokens"] == 800


def test_wasted_tokens_calculation():
    # Successful call: 2000 tokens
    record_usage(
        stage="research",
        model="gemini-3.8-flash",
        prompt_tokens=1200,
        completion_tokens=800,
        wasted_tokens=0,
        is_failure=False,
    )

    # Failed retry attempt: 1000 wasted tokens
    record_usage(
        stage="research",
        model="gemini-3.8-flash",
        prompt_tokens=800,
        completion_tokens=200,
        wasted_tokens=1000,
        is_failure=True,
    )

    summary = get_token_summary()
    assert summary["total_tokens"] == 3000
    assert summary["wasted_tokens"] == 1000
    assert summary["total_requests"] == 2
    assert summary["total_failed_requests"] == 1
    # 1000 / 3000 = 33.3%
    assert 33.0 <= summary["waste_pct"] <= 33.5


def test_daily_history():
    record_usage(
        stage="prompts",
        model="gemini-3.8-flash",
        prompt_tokens=500,
        completion_tokens=300,
    )
    hist = get_daily_history(days=7)
    assert len(hist) >= 1
    today_rec = hist[0]
    assert today_rec["total_tokens"] == 800


def test_gemini_provider_token_extraction():
    prov = GeminiProvider({"api_key_env": "DUMMY"}, model="gemini-flash-latest")
    prov._call = MagicMock(return_value={
        "candidates": [{"content": {"parts": [{"text": "Sample answer"}]}}],
        "usageMetadata": {
            "promptTokenCount": 150,
            "candidatesTokenCount": 45,
            "totalTokenCount": 195,
        }
    })

    text = prov.generate("Hello world")
    assert text == "Sample answer"
    assert prov.last_usage["prompt_tokens"] == 150
    assert prov.last_usage["completion_tokens"] == 45
    assert prov.last_usage["total_tokens"] == 195


def test_openai_compat_token_extraction():
    prov = OpenAICompatProvider({"base_url": "http://localhost:8000"}, model="gpt-4o-mini")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": "Sample OpenAI reply"}}],
        "usage": {
            "prompt_tokens": 120,
            "completion_tokens": 30,
            "total_tokens": 150,
        }
    }
    with patch("requests.post", return_value=mock_resp):
        text = prov.generate("Test prompt")
        assert text == "Sample OpenAI reply"
        assert prov.last_usage["prompt_tokens"] == 120
        assert prov.last_usage["completion_tokens"] == 30
        assert prov.last_usage["total_tokens"] == 150


def test_openai_compat_newer_models_use_max_completion_tokens():
    prov = OpenAICompatProvider({"base_url": "http://localhost:8000"}, model="gpt-6-luna")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": "{}"}}],
        "usage": {},
    }
    with patch("requests.post", return_value=mock_resp) as mock_post:
        prov.generate("Review this script", max_tokens=12000)

    body = mock_post.call_args.kwargs["json"]
    assert body["max_completion_tokens"] == 12000
    assert "max_tokens" not in body
    assert "temperature" not in body


def test_ollama_provider_token_extraction():
    prov = OllamaProvider({"base_url": "http://localhost:11434"}, model="llama3")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "message": {"content": "Ollama local response"},
        "prompt_eval_count": 80,
        "eval_count": 25,
    }
    with patch("requests.post", return_value=mock_resp):
        text = prov.generate("Local test")
        assert text == "Ollama local response"
        assert prov.last_usage["prompt_tokens"] == 80
        assert prov.last_usage["completion_tokens"] == 25
        assert prov.last_usage["total_tokens"] == 105


def test_api_system_token_usage_endpoints():
    from fastapi.testclient import TestClient
    from api_server import app

    record_usage(
        stage="research",
        model="gemini-3.8-flash",
        prompt_tokens=600,
        completion_tokens=200,
    )

    client = TestClient(app)
    res = client.get("/api/token-usage")
    assert res.status_code == 200
    data = res.json()
    assert data["total_tokens"] == 800
    assert data["top_consumer"] == "research"

    res_hist = client.get("/api/token-usage/history")
    assert res_hist.status_code == 200
    hist_data = res_hist.json()
    assert "history" in hist_data
    assert len(hist_data["history"]) >= 1


def test_updated_gemini_rates_cached_tier_and_2027_hike():
    import datetime
    from core.pricing import PRICING, estimate_llm_cost

    # 3.8 Flash in Dec 2026: $0.75 in / $3.75 out / $0.075 cached
    c_2026, _ = estimate_llm_cost(
        "gemini-3.8-flash",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
        cached_tokens=500_000,
        as_of=datetime.date(2026, 12, 7),
    )
    assert c_2026 == pytest.approx(0.375 + 0.0375 + 3.75, rel=1e-6)

    # 3.8 Flash on Jan 1, 2027: doubles to $1.50 in / $7.50 out / $0.15 cached
    c_2027, _ = estimate_llm_cost(
        "gemini-3.8-flash",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
        as_of=datetime.date(2027, 1, 1),
    )
    assert c_2027 == pytest.approx(1.50 + 7.50, rel=1e-6)

    # 3.5 Flash Lite: $0.30 in / $2.50 out / $0.03 cached
    c_lite, _ = estimate_llm_cost(
        "gemini-3.5-flash-lite",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
        cached_tokens=0,
    )
    assert c_lite == pytest.approx(0.30 + 2.50, rel=1e-6)

    # Neon with cached input + Priority tier (1.8x)
    c_neon_prio, _ = estimate_llm_cost(
        "gemini-4-neon",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
        cached_tokens=1_000_000,
        tier="priority",
    )
    assert c_neon_prio == pytest.approx((0.15 + 15.00) * 1.8, rel=1e-6)
    assert PRICING["search"]["gemini_search"] == pytest.approx(0.014, rel=1e-6)


def test_gemini_provider_bills_thinking_and_cached_tokens():
    prov = GeminiProvider({"api_key_env": "DUMMY"}, model="gemini-4-neon")
    prov._call = MagicMock(return_value={
        "modelVersion": "gemini-4-neon",
        "candidates": [{"content": {"parts": [{"text": "Final answer"}]}}],
        "usageMetadata": {
            "promptTokenCount": 10_000,
            "cachedContentTokenCount": 4_000,
            "candidatesTokenCount": 500,
            "thoughtsTokenCount": 8_500,
            "totalTokenCount": 19_000,
        },
    })
    prov.generate("Solve this")
    assert prov.last_usage["prompt_tokens"] == 10_000
    assert prov.last_usage["cached_tokens"] == 4_000
    assert prov.last_usage["thoughts_tokens"] == 8_500
    assert prov.last_usage["completion_tokens"] == 9_000  # 500 visible + 8,500 thoughts
    assert prov.last_usage["total_tokens"] == 19_000


def test_gemini_provider_timeout_falls_back_without_retrying_same_model():
    import requests

    prov = GeminiProvider({"api_key_env": "DUMMY"}, model="gemini-4-neon")
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.json.return_value = {
        "modelVersion": "gemini-3.8-flash",
        "candidates": [{"content": {"parts": [{"text": "ok"}]}}],
        "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 20, "totalTokenCount": 120},
    }
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs["timeout"]))
        if "gemini-4-neon" in url:
            raise requests.ReadTimeout("timed out")
        return ok_resp

    with patch("providers.llm.gemini_provider.get_secret", return_value="k"), \
         patch("requests.post", side_effect=fake_post):
        out = prov.generate("hi")

    assert out == "ok"
    # Neon called only ONCE with 150s timeout, then fell back to gemini-flash-latest
    assert len(calls) == 2
    assert "gemini-4-neon" in calls[0][0] and calls[0][1] == 150
    assert "gemini-flash-latest" in calls[1][0]


def test_llm_client_json_fails_fast_on_402_and_does_not_double_count_stale_usage():
    from providers.llm.base import LLMError

    fake_prov = MagicMock()
    fake_prov.name = "gemini"
    fake_prov.model = "gemini-4-neon"
    fake_prov.last_usage = {"prompt_tokens": 9999, "completion_tokens": 9999, "total_tokens": 19998, "model": "gemini-4-neon"}
    fake_prov.generate.side_effect = LLMError("Gemini HTTP 402: Payment Required")

    with patch.object(LLMClient, "_resolve", return_value=fake_prov):
        client = LLMClient("scene_planning", json_retries=3)
        with pytest.raises(LLMError, match="402"):
            client.json("plan scenes")

    # Failed fast on attempt 1 (did not retry 3x) and did NOT log stale 9999 tokens
    assert fake_prov.generate.call_count == 1
    summary = get_token_summary()
    assert summary["total_tokens"] == 0
    assert summary["cost_usd"] == 0.0
    assert summary["total_failed_requests"] == 1


def test_per_project_usage_context_feeds_calculate_project_costs():
    from types import SimpleNamespace
    from core.pricing import calculate_project_costs
    from core.token_tracker import get_project_usage, project_usage_context

    with project_usage_context("proj_live_42"):
        record_usage(
            stage="prompts",
            model="gemini-4-neon",
            prompt_tokens=23_115,
            completion_tokens=44_146,
            thoughts_tokens=36_192,
        )

    proj_usage = get_project_usage("proj_live_42")
    assert proj_usage["stages"]["prompts"]["thoughts_tokens"] == 36_192

    fake_proj = SimpleNamespace(
        id="proj_live_42",
        settings={"stage_models": {"prompts": "gemini-4-neon"}},
        data=None,
        scenes=[SimpleNamespace(narration="x", image=None, audio=None, animation=None) for _ in range(64)],
        read_json=lambda *_a, **_kw: {},
    )
    res = calculate_project_costs(fake_proj)
    prompts_det = res["stage_details"]["prompts"]
    assert prompts_det["source"] == "actual"
    assert prompts_det["thoughts_tokens"] == 36_192
    assert res["stage_costs"]["prompts"] == pytest.approx(0.73154, rel=1e-3)
    assert "36,192 thoughts" in prompts_det["description"]
