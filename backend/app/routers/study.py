from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.study import ReviewRequest, ReviewResponse, StudyQueueResponse
from app.security import get_current_user
from app.services import scheduler_service

router = APIRouter(prefix="/api/study", tags=["study"])


@router.get("/queue", response_model=list[StudyQueueResponse])
def get_queue(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return scheduler_service.build_queue(db, user.id)


@router.post("/review", response_model=ReviewResponse)
def submit_review(
    request: ReviewRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return scheduler_service.submit_review(db, user.id, request)
