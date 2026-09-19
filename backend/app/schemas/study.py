from datetime import date
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    cardId: UUID
    rating: int = Field(ge=0, le=5)


class ReviewResponse(BaseModel):
    cardId: UUID
    newIntervalDays: int
    newEasinessFactor: float
    newRepetitions: int
    nextReviewAt: Optional[date]


class StudyQueueResponse(BaseModel):
    cardId: UUID
    front: str
    back: str
    conceptName: str
    conceptCategory: Optional[str]
    difficulty: int
    intervalDays: int
    repetitions: int
