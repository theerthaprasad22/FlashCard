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


def call(system_prompt: str, user_message: str) -> str:
    combined_prompt = (
        f"{system_prompt}\n\n"
        "CRITICAL: Return ONLY a raw JSON array. No markdown, no conversational text.\n\n"
        f"{user_message}"
    )

    body = {
        "contents": [
            {"parts": [{"text": combined_prompt}]}
        ]
    }

    last_error = None
    for model in MODEL_CHAIN:
        try:
            logger.info("Attempting generation with model: %s", model)
            url = f"{GEMINI_BASE_URL}/v1/models/{model}:generateContent"
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(url, params={"key": settings.gemini_api_key}, json=body)
                resp.raise_for_status()
                response_json = resp.json()

            logger.info("Success! Generated response using %s", model)
            return _extract_and_clean_text(response_json)

        except Exception as e:  # noqa: BLE001 - mirror the broad catch in the Java version
            last_error = e
            logger.warning("Model %s failed (%s). Trying next available model...", model, e)

    raise RuntimeError("CRITICAL: All verified AI models in the fallback chain failed.") from last_error


def _extract_and_clean_text(response_json: dict) -> str:
    try:
        raw_text = response_json["candidates"][0]["content"]["parts"][0]["text"]
        cleaned = _FENCE_RE.sub("", raw_text)
        cleaned = cleaned.replace("```", "")
        return cleaned.strip()
    except (KeyError, IndexError, TypeError) as e:
        logger.error("Failed to parse the AI's response format.")
        raise RuntimeError("JSON parsing failed") from e
