import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.exceptions import DeckNotFoundException
from app.models import Card, Deck, User
from app.services import card_generation_service, flashcard_pdf_service, pdf_extraction_service

logger = logging.getLogger("deck_service")

# Mirrors AsyncConfig's taskExecutor (core=2, max=5) used for @Async deck processing.
_executor = ThreadPoolExecutor(max_workers=5, thread_name_prefix="deck-processor-")


def list_decks(db: Session, user_id: UUID) -> list[Deck]:
    return (
        db.query(Deck)
        .filter(Deck.user_id == user_id)
        .order_by(Deck.created_at.desc())
        .all()
    )


def get_deck(db: Session, deck_id: UUID, user_id: UUID) -> Deck:
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)
    return deck


def create_deck(db: Session, user_id: UUID, filename: str, file_bytes: bytes) -> Deck:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise ValueError(f"User not found: {user_id}")

    title = re.sub(r"(?i)\.pdf$", "", filename) if filename else "Untitled"

    deck = Deck(user_id=user.id, title=title, source_filename=filename, status="PROCESSING")
    db.add(deck)
    db.commit()
    db.refresh(deck)

    _executor.submit(_process_deck_async, deck.id, file_bytes)
    return deck


def _process_deck_async(deck_id: UUID, file_bytes: bytes) -> None:
    """Runs on a worker thread with its own DB session — mirrors DeckService.processDeckAsync."""
    db = SessionLocal()
    try:
        text = pdf_extraction_service.extract_text(file_bytes)
        deck = db.get(Deck, deck_id)
        if deck is None:
            return
        deck.source_text = text
        db.commit()
        card_generation_service.generate_cards(db, deck_id, text)
        _update_deck_status(db, deck_id, "READY")
        _generate_flashcard_pdf(db, deck_id)
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to process deck %s", deck_id, exc_info=e)
        _update_deck_status(db, deck_id, "FAILED")
    finally:
        db.close()


def _update_deck_status(db: Session, deck_id: UUID, status: str) -> None:
    deck = db.query(Deck).filter(Deck.id == deck_id).first()
    if deck is not None:
        deck.status = status
        db.commit()


def _generate_flashcard_pdf(db: Session, deck_id: UUID) -> None:
    deck = db.query(Deck).filter(Deck.id == deck_id).first()
    if deck is None:
        return
    try:
        cards = db.query(Card).filter(Card.deck_id == deck_id).all()
        if not cards:
            return
        pdf_bytes = flashcard_pdf_service.generate(deck, cards)
        deck.pdf_data = pdf_bytes
        deck.pdf_generated_at = datetime.utcnow()
        db.commit()
        logger.info("Flashcard PDF generated for deck %s (%d bytes)", deck_id, len(pdf_bytes))
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to generate flashcard PDF for deck %s", deck_id, exc_info=e)
        # Non-fatal — deck stays READY, PDF just won't be available


def delete_deck(db: Session, deck_id: UUID, user_id: UUID) -> None:
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)
    db.delete(deck)
    db.commit()


def get_deck_pdf_bytes(db: Session, deck_id: UUID, user_id: UUID) -> bytes | None:
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)
    return deck.pdf_data
