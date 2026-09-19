from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.progress import DeckProgressResponse, ProgressSummaryResponse
from app.security import get_current_user
from app.services import progress_service

router = APIRouter(prefix="/api/progress", tags=["progress"])


@router.get("/summary", response_model=ProgressSummaryResponse)
def get_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return progress_service.get_summary(db, user.id)


@router.get("/deck/{deck_id}", response_model=DeckProgressResponse)
def get_deck_progress(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return progress_service.get_deck_progress(db, deck_id, user.id)
