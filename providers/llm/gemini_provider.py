"""Google Gemini (REST) provider, incl. optional Google Search grounding for research."""
from __future__ import annotations

import logging
import time
import requests

from core.config import get_secret
from providers.llm.base import LLMError, LLMProvider

log = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Recommended models in preferential order if primary model is unavailable
FALLBACK_CANDIDATES = ["gemini-flash-latest", "gemini-flash-lite-latest"]


class GeminiProvider(LLMProvider):
    name = "gemini"
    is_cloud = True

    @property
    def key(self) -> str:
        return get_secret(self.cfg.get("api_key_env", "GEMINI_API_KEY"))

    def available(self) -> tuple[bool, str]:
        return (True, "API key set") if self.key else (False, "GEMINI_API_KEY not set in .env")

    def _call(self, body: dict) -> dict:
        if not self.key:
            raise LLMError("GEMINI_API_KEY missing")

        primary = self.model or "gemini-flash-latest"
        candidates = [primary]
        for fb in FALLBACK_CANDIDATES:
            if fb not in candidates:
                candidates.append(fb)

        has_tools = bool(body.get("tools"))

        last_err = None
        for cand in candidates:
            is_thinking_model = any(k in cand.lower() for k in ("neon", "hydrogen", "carbon", "pro"))
            timeout = 150 if is_thinking_model else (65 if has_tools else 45)
            # If search grounding is used, 1 attempt is sufficient to prevent long duplicate freezes
            max_attempts = 1 if has_tools else 2
            for attempt in range(max_attempts):
                try:
                    r = requests.post(
                        API.format(model=cand),
                        json=body,
                        headers={"x-goog-api-key": self.key},
                        timeout=timeout
                    )
                except requests.ReadTimeout as e:
                    last_err = LLMError(f"Gemini timeout ({cand}, {timeout}s): {e.__class__.__name__}")
                    log.warning(
                        "Gemini model '%s' timed out after %ds (server may still bill tokens); falling back without retrying same model",
                        cand, timeout,
                    )
                    break
                except requests.RequestException as e:
                    last_err = LLMError(f"Gemini request failed: {e.__class__.__name__}")
                    continue

                if r.status_code == 200:
                    data = r.json()
                    self.last_model = data.get("modelVersion") or cand
                    return data
                elif r.status_code == 503 and attempt == 0:
                    # High demand temporary spike: quick backoff retry
                    time.sleep(1.0)
                    continue
                elif r.status_code in (404, 503):
                    last_err = LLMError(f"Gemini HTTP {r.status_code} ({cand}): {r.text[:300]}")
                    log.warning("Gemini model '%s' returned HTTP %d; trying next candidate...", cand, r.status_code)
                    break
                else:
                    raise LLMError(f"Gemini HTTP {r.status_code}: {r.text[:300]}")

        raise last_err or LLMError("All candidate Gemini models failed")

    @staticmethod
    def _text(data: dict) -> str:
        try:
            cand = data["candidates"][0]
            if cand.get("finishReason") == "MAX_TOKENS":
                log.warning("Gemini output reached MAX_TOKENS and may be truncated")
            parts = cand["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError) as e:
            raise LLMError(f"Unexpected Gemini response: {str(data)[:300]}") from e

    def _record_tokens(self, data: dict, prompt: str, text: str, grounded_search: bool = False) -> None:
        usage = data.get("usageMetadata", {}) or {}
        p_tok = usage.get("promptTokenCount")
        c_tok = usage.get("candidatesTokenCount")
        th_tok = usage.get("thoughtsTokenCount") or 0
        cached_tok = usage.get("cachedContentTokenCount") or 0
        t_tok = usage.get("totalTokenCount")

        if p_tok is None or p_tok <= 0:
            p_tok = self.estimate_tokens(prompt)
        if c_tok is None or c_tok <= 0:
            c_tok = self.estimate_tokens(text)

        # Gemini thinking models (e.g. Gemini 4 Neon) bill thoughtsTokenCount at the output token rate.
        billable_out = c_tok + th_tok
        if t_tok and t_tok > (p_tok + billable_out):
            inferred_thoughts = t_tok - p_tok - c_tok
            th_tok = max(th_tok, inferred_thoughts)
            billable_out = t_tok - p_tok
        if t_tok is None or t_tok <= 0:
            t_tok = p_tok + billable_out

        self.last_usage = {
            "prompt_tokens": p_tok,
            "cached_tokens": cached_tok,
            "completion_tokens": billable_out,
            "thoughts_tokens": th_tok,
            "total_tokens": t_tok,
            "grounded_search": grounded_search,
            "model": data.get("modelVersion") or getattr(self, "last_model", None) or self.model or "gemini",
        }

    def generate(self, prompt, system="", json_mode=False, temperature=0.7, max_tokens=8192) -> str:
        # Thinking models (e.g. Gemini 2.0+ Flash) count internal reasoning tokens toward maxOutputTokens.
        # Ensure a generous output budget (minimum 8192 tokens) so reasoning never starves JSON output.
        effective_tokens = max(max_tokens, 8192)
        body: dict = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": effective_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        raw_res = self._call(body)
        res_text = self._text(raw_res)
        self._record_tokens(raw_res, prompt, res_text)
        return res_text

    def generate_with_search(self, prompt, system="", json_mode: bool = False, temperature: float = 0.7, max_tokens: int = 8192) -> str:
        effective_sys = system or (
            "STRICT FACTUAL INTEGRITY & SOURCE DIRECTIVE: 100% avoid retrieving or citing materials, sources, or domains "
            "from the People's Republic of China (.cn domains, PRC state media, or mainland Chinese platforms), "
            "as China frequently alters and twists facts for political purposes. 100% avoid Simplified Chinese sources. "
            "Only retrieve verified Taiwan Traditional Chinese (.tw / Taiwanese academic / governmental / educational archives) "
            "and reputable international sources (e.g. Nature, Science, Reuters, AP, BBC, zh-tw / en Wikipedia)."
        )
        body: dict = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "tools": [{"google_search": {}}],
            "generationConfig": {"maxOutputTokens": max(max_tokens, 8192), "temperature": temperature},
            "systemInstruction": {"parts": [{"text": effective_sys}]},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        try:
            raw_res = self._call(body)
            res_text = self._text(raw_res)
            self._record_tokens(raw_res, prompt, res_text, grounded_search=True)
            return res_text
        except LLMError as e:
            # If Google Search grounding hits quota or tool restrictions, fall back to standard generation
            log.warning("Google search grounding unavailable (%s); falling back to direct LLM generation", e)
            return self.generate(prompt, system=system, json_mode=json_mode, temperature=temperature, max_tokens=max_tokens)
