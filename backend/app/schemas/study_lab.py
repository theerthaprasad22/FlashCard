from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

StudyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
StudySource = Literal["pdf", "flashcards"]


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: StudyText


class StudyChatRequest(BaseModel):
    message: Annotated[StudyText, StringConstraints(max_length=2000)]
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)
    mode: Literal["tutor", "practice"] = "tutor"


class StudyChatResponse(BaseModel):
    answer: str
    source: StudySource


class StudyNotesResponse(BaseModel):
    notes: str | None
    source: StudySource
