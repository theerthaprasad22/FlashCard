import logging
import re

import httpx

from app.config import settings

logger = logging.getLogger("ai_service")

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com"

# The verified fallback chain using exact names from the Gemini API model list.
MODEL_CHAIN = [
    "gemini-2.5-flash-lite",      # 1st: most stable, lightweight, high-availability model
    "gemini-flash-lite-latest",   # 2nd: auto-updating alias for the lite model
    "gemini-2.5-flash",           # 3rd: standard mid-size model as a final safety net
]

_FENCE_RE = re.compile(r"```json", re.IGNORECASE)


class AIUnavailableError(RuntimeError):
    pass


def call(system_prompt: str, user_message: str) -> str:
    response_json = _generate({
        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_message}"}]}],
    }, MODEL_CHAIN, timeout=60.0)
    return _extract_and_clean_text(response_json)


def study_text(system_prompt: str, contents: list[dict], *, max_tokens: int) -> str:
    models = list(dict.fromkeys((settings.gemini_model, *MODEL_CHAIN)))
    response_json = _generate({
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"maxOutputTokens": max_tokens},
    }, models, timeout=18.0, version="v1beta")
    try:
        parts = response_json["candidates"][0]["content"]["parts"]
        answer = "\n".join(part["text"] for part in parts if "text" in part and not part.get("thought"))
        if answer.strip():
            return answer.strip()
    except (KeyError, IndexError, TypeError):
        pass
    raise AIUnavailableError("The AI did not return a usable answer. Try rephrasing your request.")


def _generate(body: dict, models: list[str], *, timeout: float, version: str = "v1") -> dict:
    if not settings.gemini_api_key.strip():
        raise AIUnavailableError("Set GEMINI_API_KEY on the backend to use AI features.")

    with httpx.Client(timeout=timeout, headers={"x-goog-api-key": settings.gemini_api_key}) as client:
        for model in models:
            url = f"{GEMINI_BASE_URL}/{version}/models/{model}:generateContent"
            try:
                response = client.post(url, json=body)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                logger.warning("Gemini model %s returned HTTP %d", model, status)
                if status in (401, 403):
                    raise AIUnavailableError("Gemini rejected the backend's credentials.") from None
            except (httpx.RequestError, ValueError) as exc:
                logger.warning("Gemini model %s failed: %s", model, type(exc).__name__)
                if version == "v1beta":
                    break

    raise AIUnavailableError("Gemini is temporarily unavailable. Please try again shortly.")


def _extract_and_clean_text(response_json: dict) -> str:
    try:
        raw_text = response_json["candidates"][0]["content"]["parts"][0]["text"]
        cleaned = _FENCE_RE.sub("", raw_text)
        cleaned = cleaned.replace("```", "")
        return cleaned.strip()
    except (KeyError, IndexError, TypeError) as e:
        logger.error("Failed to parse the AI's response format.")
        raise RuntimeError("JSON parsing failed") from e
