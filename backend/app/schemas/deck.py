from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class DeckResponse(BaseModel):
    id: UUID
    title: str
    sourceFilename: Optional[str]
    status: str
    createdAt: datetime


class DeckSummaryResponse(BaseModel):
    id: UUID
    title: str
    sourceFilename: Optional[str]
    status: str
    createdAt: datetime
    hasPdf: bool
    pdfGeneratedAt: Optional[datetime]
