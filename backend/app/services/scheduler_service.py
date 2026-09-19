from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from app.exceptions import CardNotFoundException
from app.models import Card, CardDependency, CardReview, Deck, User
from app.schemas.study import ReviewRequest, ReviewResponse, StudyQueueResponse
from app.services import sm2_service


def build_queue(db: Session, user_id: UUID) -> list[StudyQueueResponse]:
    """
    Topology Gate rules:
      1. Only cards from READY decks owned by the user.
      2. A prerequisite is "mastered" if repetitions >= 2 AND easiness_factor >= 2.0.
      3. If ANY prerequisite is not mastered -> skip the card.
      4. Include card if next_review_at <= today OR no review row exists.
    """
    ready_decks = db.query(Deck).filter(Deck.user_id == user_id, Deck.status == "READY").all()
    if not ready_decks:
        return []

    deck_ids = [d.id for d in ready_decks]
    all_cards = db.query(Card).filter(Card.deck_id.in_(deck_ids)).all()
    if not all_cards:
        return []

    review_map = {
        cr.card_id: cr for cr in db.query(CardReview).filter(CardReview.user_id == user_id).all()
    }

    today = date.today()
    queue: list[StudyQueueResponse] = []

    for card in all_cards:
        deps = db.query(CardDependency).filter(CardDependency.card_id == card.id).all()

        all_prereqs_mastered = True
        for dep in deps:
            prereq_review = review_map.get(dep.requires_card_id)
            if prereq_review is None or prereq_review.repetitions < 2 or prereq_review.easiness_factor < 2.0:
                all_prereqs_mastered = False
                break

        if not all_prereqs_mastered:
            continue

        review = review_map.get(card.id)
        is_due = review is None or review.next_review_at is None or review.next_review_at <= today
        if not is_due:
            continue

        interval_days = review.interval_days if review else 1
        repetitions = review.repetitions if review else 0

        queue.append(StudyQueueResponse(
            cardId=card.id,
            front=card.front,
            back=card.back,
            conceptName=card.concept_name,
            conceptCategory=card.concept_category,
            difficulty=card.difficulty,
            intervalDays=interval_days,
            repetitions=repetitions,
        ))

    return queue


def submit_review(db: Session, user_id: UUID, request: ReviewRequest) -> ReviewResponse:
    """Apply SM-2 to a card review and persist it."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise ValueError(f"User not found: {user_id}")

    card = db.query(Card).filter(Card.id == request.cardId).first()
    if card is None:
        raise CardNotFoundException(request.cardId)

    review = (
        db.query(CardReview)
        .filter(CardReview.user_id == user_id, CardReview.card_id == request.cardId)
        .first()
    )
    if review is None:
        review = CardReview(user_id=user_id, card_id=request.cardId,
                             easiness_factor=2.5, interval_days=1, repetitions=0)
        db.add(review)

    result = sm2_service.calculate(
        request.rating, review.easiness_factor, review.interval_days, review.repetitions
    )

    review.easiness_factor = result.new_easiness_factor
    review.interval_days = result.new_interval_days
    review.repetitions = result.new_repetitions
    review.next_review_at = result.next_review_at
    from datetime import datetime
    review.last_reviewed_at = datetime.utcnow()

    db.commit()

    return ReviewResponse(
        cardId=request.cardId,
        newIntervalDays=result.new_interval_days,
        newEasinessFactor=result.new_easiness_factor,
        newRepetitions=result.new_repetitions,
        nextReviewAt=result.next_review_at,
    )
