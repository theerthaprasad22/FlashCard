import re
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import DeckNotFoundException
from app.models import User
from app.ratelimit import rate_limiter, study_rate_limiter
from app.schemas.card import CardResponse, GraphResponse
from app.schemas.deck import DeckResponse, DeckSummaryResponse
from app.schemas.study_lab import StudyChatRequest, StudyChatResponse, StudyNotesResponse
from app.security import get_current_user
from app.services import deck_service, dependency_graph_service, study_lab_service
from app.services.ai_service import AIUnavailableError
from app.models import Card, Deck

router = APIRouter(prefix="/api/decks", tags=["decks"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def _to_deck_response(deck: Deck) -> DeckResponse:
    return DeckResponse(
        id=deck.id, title=deck.title, sourceFilename=deck.source_filename,
        status=deck.status, createdAt=deck.created_at,
    )


def _to_deck_summary(deck: Deck) -> DeckSummaryResponse:
    return DeckSummaryResponse(
        id=deck.id, title=deck.title, sourceFilename=deck.source_filename,
        status=deck.status, createdAt=deck.created_at,
        hasPdf=deck.pdf_data is not None, pdfGeneratedAt=deck.pdf_generated_at,
    )


def _to_card_response(card: Card) -> CardResponse:
    return CardResponse(
        id=card.id, deckId=card.deck_id, front=card.front, back=card.back,
        conceptName=card.concept_name, conceptCategory=card.concept_category,
        difficulty=card.difficulty, createdAt=card.created_at,
    )


@router.get("", response_model=list[DeckSummaryResponse])
def list_decks(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    decks = deck_service.list_decks(db, user.id)
    return [_to_deck_summary(d) for d in decks]


@router.post("", response_model=DeckResponse, status_code=201)
async def create_deck(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    file_bytes = await file.read()

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds 10 MB limit.")
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")
    if not file_bytes:
        raise HTTPException(status_code=400, detail="No file provided")

    rate_limiter.consume(user.id)

    deck = deck_service.create_deck(db, user.id, file.filename, file_bytes)
    return _to_deck_response(deck)


@router.get("/{deck_id}", response_model=DeckResponse)
def get_deck(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    deck = deck_service.get_deck(db, deck_id, user.id)
    return _to_deck_response(deck)


@router.delete("/{deck_id}", status_code=204)
def delete_deck(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    deck_service.delete_deck(db, deck_id, user.id)
    return Response(status_code=204)


@router.get("/{deck_id}/pdf")
def download_pdf(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    pdf_bytes = deck_service.get_deck_pdf_bytes(db, deck_id, user.id)
    if pdf_bytes is None:
        raise HTTPException(status_code=404)

    deck = deck_service.get_deck(db, deck_id, user.id)
    filename = re.sub(r"[^a-zA-Z0-9_\-]", "_", deck.title) + "_flashcards.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{deck_id}/cards", response_model=list[CardResponse])
def get_cards(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    deck = db.query(Deck).filter(Deck.id == deck_id, Deck.user_id == user.id).first()
    if deck is None:
        raise DeckNotFoundException(deck_id)

    cards = db.query(Card).filter(Card.deck_id == deck_id).all()
    return [_to_card_response(c) for c in cards]


@router.get("/{deck_id}/graph", response_model=GraphResponse)
def get_graph(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return dependency_graph_service.build_graph(db, deck_id, user.id)


@router.get("/{deck_id}/study-notes", response_model=StudyNotesResponse)
def get_study_notes(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    deck = deck_service.get_deck(db, deck_id, user.id)
    return StudyNotesResponse(notes=deck.study_notes, source="pdf" if deck.source_text else "flashcards")


@router.post("/{deck_id}/study-notes", response_model=StudyNotesResponse)
def create_study_notes(deck_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    deck = deck_service.get_deck(db, deck_id, user.id)
    source = "pdf" if deck.source_text else "flashcards"
    notes = deck.study_notes
    if notes is None:
        study_rate_limiter.consume(user.id)
        try:
            notes = study_lab_service.generate_notes(db, deck)
        except AIUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    return StudyNotesResponse(notes=notes, source=source)


@router.post("/{deck_id}/study-chat", response_model=StudyChatResponse)
def study_chat(
    deck_id: UUID, request: StudyChatRequest,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    deck = deck_service.get_deck(db, deck_id, user.id)
    source = "pdf" if deck.source_text else "flashcards"
    study_rate_limiter.consume(user.id)
    try:
        answer = study_lab_service.chat(db, deck, request)
    except AIUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return StudyChatResponse(answer=answer, source=source)
