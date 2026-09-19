from datetime import date
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel


class CardMasteryDto(BaseModel):
    cardId: UUID
    conceptName: str
    masteryLevel: str  # "mastered" | "shaky" | "new"
    nextReviewAt: Optional[date]


class ProgressSummaryResponse(BaseModel):
    totalCards: int
    mastered: int
    shaky: int
    newCards: int
    dueToday: int


class DeckProgressResponse(BaseModel):
    deckId: UUID
    deckTitle: str
    totalCards: int
    mastered: int
    shaky: int
    newCards: int
    dueToday: int
    cards: List[CardMasteryDto]
