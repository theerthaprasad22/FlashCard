from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from app.exceptions import DeckNotFoundException
from app.models import Card, CardReview, Deck
from app.schemas.progress import CardMasteryDto, DeckProgressResponse, ProgressSummaryResponse


def _compute_mastery(review: CardReview | None) -> str:
    """
    mastered : repetitions >= 3 AND easiness_factor >= 2.1
    shaky    : repetitions >= 1 AND easiness_factor < 2.1
    new      : no card_review row for this user+card
    """
    if review is None:
        return "new"
    if review.repetitions >= 3 and review.easiness_factor >= 2.1:
        return "mastered"
    if review.repetitions >= 1:
        return "shaky"
    return "new"


def _is_due_today(review: CardReview | None) -> bool:
    if review is None:
        return True  # never studied -> due
    if review.next_review_at is None:
        return True
    return review.next_review_at <= date.today()


def get_summary(db: Session, user_id: UUID) -> ProgressSummaryResponse:
    ready_decks = db.query(Deck).filter(Deck.user_id == user_id, Deck.status == "READY").all()
    if not ready_decks:
        return ProgressSummaryResponse(totalCards=0, mastered=0, shaky=0, newCards=0, dueToday=0)

    deck_ids = [d.id for d in ready_decks]
    cards = db.query(Card).filter(Card.deck_id.in_(deck_ids)).all()

    review_map = {
        cr.card_id: cr for cr in db.query(CardReview).filter(CardReview.user_id == user_id).all()
    }

    mastered = shaky = new_cards = due_today = 0

    for card in cards:
        review = review_map.get(card.id)
        level = _compute_mastery(review)
        if level == "mastered":
            mastered += 1
        elif level == "shaky":
            shaky += 1
        else:
            new_cards += 1
        if _is_due_today(review):
            due_today += 1

    return ProgressSummaryResponse(
        totalCards=len(cards), mastered=mastered, shaky=shaky, newCards=new_cards, dueToday=due_today
    )


def get_deck_progress(db: Session, deck_id: UUID, user_id: UUID) -> DeckProgressResponse:
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)

    cards = db.query(Card).filter(Card.deck_id == deck_id).all()

    review_map = {
        cr.card_id: cr for cr in db.query(CardReview).filter(CardReview.user_id == user_id).all()
    }

    mastered = shaky = new_cards = due_today = 0
    card_dtos: list[CardMasteryDto] = []

    for card in cards:
        review = review_map.get(card.id)
        level = _compute_mastery(review)
        next_review = review.next_review_at if review else None

        if level == "mastered":
            mastered += 1
        elif level == "shaky":
            shaky += 1
        else:
            new_cards += 1
        if _is_due_today(review):
            due_today += 1

        card_dtos.append(CardMasteryDto(
            cardId=card.id, conceptName=card.concept_name, masteryLevel=level, nextReviewAt=next_review
        ))

    return DeckProgressResponse(
        deckId=deck.id,
        deckTitle=deck.title,
        totalCards=len(cards),
        mastered=mastered,
        shaky=shaky,
        newCards=new_cards,
        dueToday=due_today,
        cards=card_dtos,
    )
