from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.test import SubmitTestRequest, TestHistoryItem, TestQuestionsResponse, TestResultResponse
from app.security import get_current_user
from app.services import test_service

router = APIRouter(tags=["test"])


@router.get("/api/decks/{deck_id}/test", response_model=TestQuestionsResponse)
def get_test(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return test_service.build_questions(db, deck_id, user.id)


@router.post("/api/decks/{deck_id}/test/submit", response_model=TestResultResponse)
def submit_test(
    deck_id: UUID,
    request: SubmitTestRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    req = SubmitTestRequest(deckId=deck_id, answers=request.answers)
    return test_service.submit_test(db, user.id, req)


@router.get("/api/test/history", response_model=list[TestHistoryItem])
def get_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return test_service.get_history(db, user.id)
