from uuid import UUID

from sqlalchemy.orm import Session

from app.exceptions import DeckNotFoundException
from app.models import Card, CardDependency, Deck
from app.schemas.card import GraphResponse, NodeDto


def build_graph(db: Session, deck_id: UUID, user_id: UUID) -> GraphResponse:
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user_id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)

    cards = db.query(Card).filter(Card.deck_id == deck_id).all()

    nodes = [NodeDto(id=c.id, conceptName=c.concept_name) for c in cards]

    edges = []
    for card in cards:
        deps = db.query(CardDependency).filter(CardDependency.card_id == card.id).all()
        for dep in deps:
            edges.append({"from": dep.card_id, "to": dep.requires_card_id})

    return GraphResponse(nodes=nodes, edges=edges)
