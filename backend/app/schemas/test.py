from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel


class AnswerItem(BaseModel):
    cardId: UUID
    selectedAnswer: Optional[str] = None


class SubmitTestRequest(BaseModel):
    deckId: Optional[UUID] = None
    answers: List[AnswerItem]


class McqQuestion(BaseModel):
    cardId: UUID
    question: str
    options: List[str]
    correctIndex: int


class TestQuestionsResponse(BaseModel):
    questions: List[McqQuestion]


class QuestionResult(BaseModel):
    cardId: UUID
    question: str
    correctAnswer: str
    selectedAnswer: Optional[str]
    correct: bool
    conceptCategory: str


class CategoryScore(BaseModel):
    category: str
    correct: int
    total: int
    pct: float


class TestResultResponse(BaseModel):
    sessionId: UUID
    total: int
    correct: int
    scorePct: float
    results: List[QuestionResult]
    categoryBreakdown: List[CategoryScore]


class TestHistoryItem(BaseModel):
    sessionId: UUID
    deckId: UUID
    deckTitle: str
    total: int
    correct: int
    scorePct: float
    takenAt: datetime
