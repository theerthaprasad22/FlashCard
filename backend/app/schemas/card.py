from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel


class CardResponse(BaseModel):
    id: UUID
    deckId: UUID
    front: str
    back: str
    conceptName: str
    conceptCategory: Optional[str]
    difficulty: int
    createdAt: datetime


class NodeDto(BaseModel):
    id: UUID
    conceptName: str


class GraphResponse(BaseModel):
    nodes: List[NodeDto]
    # Each edge is {"from": <card_id>, "to": <prerequisite_card_id>}
    edges: List[dict]
