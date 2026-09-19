import io
import logging

from pypdf import PdfReader

from app.services.text_sanitize import sanitize

logger = logging.getLogger("pdf_extraction_service")

MAX_CHARS = 60_000


def extract_text(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to extract text from PDF", exc_info=e)
        raise ValueError(f"Could not read PDF file: {e}") from e

    if not text or not text.strip():
        raise ValueError("PDF contains no extractable text. Is it a scanned image?")

    text = sanitize(text)

    if len(text) > MAX_CHARS:
        logger.warning("PDF text truncated from %d to %d chars", len(text), MAX_CHARS)
        text = text[:MAX_CHARS]

    return text.strip()
