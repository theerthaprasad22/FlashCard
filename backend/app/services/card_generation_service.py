import json
import logging
from typing import List
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Card, CardDependency, Deck
from app.services import ai_service

logger = logging.getLogger("card_generation_service")

CARD_GEN_SYSTEM = (
    "You are an expert educator and instructional designer. Generate high-quality "
    "flashcards from educational text. Rules: Each card tests understanding not just "
    "recall. Cover key definitions, conceptual relationships, common misconceptions, "
    "worked examples. Assign concept_name as a short unique label. Assign "
    "concept_category: one of [definition, relationship, procedure, example, "
    "misconception]. Assign difficulty: 1=foundational, 2=intermediate, 3=advanced. "
    "Return ONLY valid JSON, no preamble, no markdown fences. "
    'Schema: {"cards":[{"front":"str","back":"str","concept_name":"str",'
    '"concept_category":"str","difficulty":1}]}'
)

DEP_SYSTEM = (
    "You are an expert in knowledge graph construction for education. Given concept "
    "names from flashcards, identify prerequisite relationships. Rules: A prerequisite "
    "means a student cannot correctly understand concept B without first understanding "
    "concept A. Only include HIGH-CONFIDENCE relationships. Do not invent relationships "
    "not present in the concepts. Return ONLY valid JSON, no preamble, no markdown "
    'fences. Schema: {"dependencies":[{"concept":"str","requires":"str"}]} '
    "where concept needs requires to be mastered first."
)


def generate_cards(db: Session, deck_id: UUID, extracted_text: str) -> None:
    deck = db.query(Deck).filter(Deck.id == deck_id).first()
    if deck is None:
        raise RuntimeError(f"Deck not found: {deck_id}")

    saved_cards = _generate_and_save_cards(db, deck, extracted_text)
    if not saved_cards:
        logger.warning("No cards generated for deck %s", deck_id)
        return

    _extract_and_save_dependencies(db, saved_cards)


def _generate_and_save_cards(db: Session, deck: Deck, text: str) -> List[Card]:
    user_msg = f"Generate flashcards from this text: {text}"
    try:
        response_text = ai_service.call(CARD_GEN_SYSTEM, user_msg)
        root = json.loads(response_text)

        if isinstance(root, dict) and "cards" in root:
            cards_array = root["cards"]
        elif isinstance(root, list):
            cards_array = root
        else:
            cards_array = None

        if not isinstance(cards_array, list):
            logger.error("Unexpected card response shape for deck %s. Raw Response: %s",
                         deck.id, response_text)
            return []

        saved: List[Card] = []
        for node in cards_array:
            try:
                card = Card(
                    deck_id=deck.id,
                    front=node["front"],
                    back=node["back"],
                    concept_name=node["concept_name"],
                    concept_category=node["concept_category"],
                    difficulty=int(node.get("difficulty", 1)),
                )
                db.add(card)
                db.flush()
                saved.append(card)
            except Exception as e:  # noqa: BLE001
                logger.error("Skipping malformed card node for deck %s: %s", deck.id, e)

        db.commit()
        logger.info("Saved %d cards for deck %s", len(saved), deck.id)
        return saved

    except Exception as e:  # noqa: BLE001
        logger.error("Card generation failed for deck %s", deck.id, exc_info=e)
        return []


def _extract_and_save_dependencies(db: Session, cards: List[Card]) -> None:
    if len(cards) < 2:
        return

    concept_names = ", ".join(c.concept_name for c in cards)
    user_msg = f"Here are the concept names: {concept_names}. Identify prerequisite relationships."

    try:
        response_text = ai_service.call(DEP_SYSTEM, user_msg)
        root = json.loads(response_text)

        if isinstance(root, dict) and "dependencies" in root:
            deps_array = root["dependencies"]
        elif isinstance(root, list):
            deps_array = root
        else:
            deps_array = None

        if not isinstance(deps_array, list):
            logger.warning("No dependency array in response — skipping dependency save. Raw: %s",
                           response_text)
            return

        concept_to_card = {}
        for c in cards:
            concept_to_card.setdefault(c.concept_name, c)

        saved_count = 0
        for dep_node in deps_array:
            try:
                concept = dep_node["concept"]
                requires = dep_node["requires"]

                concept_card = concept_to_card.get(concept)
                requires_card = concept_to_card.get(requires)
                if concept_card is None or requires_card is None:
                    continue
                if concept_card.id == requires_card.id:
                    continue

                dep = CardDependency(card_id=concept_card.id, requires_card_id=requires_card.id)
                db.add(dep)
                saved_count += 1
            except Exception as e:  # noqa: BLE001
                logger.error("Skipping malformed dependency node: %s", e)

        db.commit()
        logger.info("Saved %d dependencies for %d cards", saved_count, len(cards))

    except Exception as e:  # noqa: BLE001
        logger.error("Dependency extraction failed (non-fatal): %s", e)
