import random
from uuid import UUID

from sqlalchemy.orm import Session

from app.exceptions import DeckNotFoundException
from app.models import Card, Deck, MisconceptionLog, TestSession, User
from app.schemas.study import ReviewRequest
from app.schemas.test import (
    CategoryScore, McqQuestion, QuestionResult, SubmitTestRequest,
    TestHistoryItem, TestQuestionsResponse, TestResultResponse,
)
from app.services import scheduler_service


def build_questions(db: Session, deck_id: UUID, user_id: UUID) -> TestQuestionsResponse:
    """
    Build MCQ questions for a deck. Each question: card.front as question,
    card.back as correct answer, 3 random distractors from other cards' backs
    in the same deck.
    """
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)

    cards = db.query(Card).filter(Card.deck_id == deck_id).all()
    if len(cards) < 2:
        raise ValueError("Deck must have at least 2 cards to take a test.")

    rng = random.Random()
    questions: list[McqQuestion] = []

    for card in cards:
        pool = [c.back for c in cards if c.id != card.id]
        rng.shuffle(pool)
        distractors = pool[:3]

        options = distractors + [card.back]
        rng.shuffle(options)

        correct_index = options.index(card.back)

        questions.append(McqQuestion(
            cardId=card.id,
            question=card.front,
            options=options,
            correctIndex=correct_index,
        ))

    rng.shuffle(questions)
    return TestQuestionsResponse(questions=questions)


def submit_test(db: Session, user_id: UUID, request: SubmitTestRequest) -> TestResultResponse:
    """
    correct   -> submitReview(rating=5)
    incorrect -> submitReview(rating=0), logs misconception
    saves a test_session row, returns full result breakdown.
    """
    deck = db.query(Deck).filter(Deck.id == request.deckId, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(request.deckId)

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise ValueError(f"User not found: {user_id}")

    deck_cards = db.query(Card).filter(Card.deck_id == request.deckId).all()
    card_map = {c.id: c for c in deck_cards}

    total = len(request.answers)
    correct = 0

    results: list[QuestionResult] = []
    cat_scores: dict[str, list[int]] = {}  # category -> [correct, total]

    for answer in request.answers:
        card = card_map.get(answer.cardId)
        if card is None:
            continue

        selected = (answer.selectedAnswer or "").strip()
        is_correct = card.back.strip().lower() == selected.lower()

        if is_correct:
            correct += 1
            scheduler_service.submit_review(db, user_id, ReviewRequest(cardId=answer.cardId, rating=5))
        else:
            scheduler_service.submit_review(db, user_id, ReviewRequest(cardId=answer.cardId, rating=0))
            db.add(MisconceptionLog(
                user_id=user_id,
                card_id=card.id,
                selected_distractor=answer.selectedAnswer,
                misconception_type=card.concept_category,
            ))

        cat = card.concept_category if card.concept_category else "unknown"
        bucket = cat_scores.setdefault(cat, [0, 0])
        bucket[1] += 1
        if is_correct:
            bucket[0] += 1

        results.append(QuestionResult(
            cardId=card.id,
            question=card.front,
            correctAnswer=card.back,
            selectedAnswer=answer.selectedAnswer,
            correct=is_correct,
            conceptCategory=cat,
        ))

    score_pct = round(correct * 100.0 / total, 2) if total > 0 else 0

    session = TestSession(user_id=user_id, deck_id=request.deckId,
                           total=total, correct=correct, score_pct=score_pct)
    db.add(session)
    db.commit()
    db.refresh(session)

    breakdown = [
        CategoryScore(
            category=cat,
            correct=vals[0],
            total=vals[1],
            pct=round(vals[0] * 100.0 / vals[1], 2) if vals[1] > 0 else 0,
        )
        for cat, vals in cat_scores.items()
    ]

    return TestResultResponse(
        sessionId=session.id,
        total=total,
        correct=correct,
        scorePct=score_pct,
        results=results,
        categoryBreakdown=breakdown,
    )


def get_history(db: Session, user_id: UUID) -> list[TestHistoryItem]:
    sessions = (
        db.query(TestSession)
        .filter(TestSession.user_id == user_id)
        .order_by(TestSession.taken_at.desc())
        .all()
    )
    return [
        TestHistoryItem(
            sessionId=s.id,
            deckId=s.deck.id,
            deckTitle=s.deck.title,
            total=s.total,
            correct=s.correct,
            scorePct=s.score_pct,
            takenAt=s.taken_at,
        )
        for s in sessions
    ]
