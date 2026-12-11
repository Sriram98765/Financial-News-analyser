import os
from typing import Sequence

import httpx


class GeminiError(RuntimeError):
    pass


def generate_response(messages: Sequence[dict]) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiError("Gemini is not configured. Set GEMINI_API_KEY on the backend.")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    instruction = (
        "You are FinPulse Financial Assistant. Answer financial and mathematical questions in one conversation. "
        "For calculations, double-check arithmetic, show the formula, substitute the given values, show concise steps, "
        "include units/currency, distinguish exact from approximate results, and state assumptions. Never invent missing values. "
        "Ask for clarification when essential information is missing. Financial answers are educational, not investment advice; "
        "do not invent live prices, news, or market statistics. Politely decline unrelated requests. Use Markdown."
    )
    contents = [{"role": "user", "parts": [{"text": instruction}]}]
    for message in messages[-24:]:
        contents.append({"role": "model" if message["role"] == "assistant" else "user", "parts": [{"text": message["content"][:6000]}]})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        response = httpx.post(url, params={"key": api_key}, json={"contents": contents, "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1400}}, timeout=35)
        if response.status_code == 429:
            raise GeminiError("Gemini rate limit reached. Please try again shortly.")
        if response.status_code == 503:
            raise GeminiError("Gemini is temporarily at capacity. Please retry in a moment.")
        if response.status_code == 404:
            raise GeminiError(f"Configured Gemini model '{model}' is unavailable. Update GEMINI_MODEL on the backend.")
        response.raise_for_status()
        data = response.json()
        text = "".join(part.get("text", "") for part in data.get("candidates", [{}])[0].get("content", {}).get("parts", []))
        if not text.strip():
            raise GeminiError("Gemini returned an empty response.")
        return text.strip()
    except GeminiError:
        raise
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
        raise GeminiError("Gemini could not answer this request right now.") from exc
