import uuid
from datetime import datetime, date

from sqlalchemy import (
    Column, String, Boolean, Integer, Float, Text, ForeignKey, DateTime, Date,
    LargeBinary, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import deferred, relationship

from app.database import Base


def gen_uuid():
    return uuid.uuid4()


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    email = Column(String(255), nullable=False, unique=True)
    password_hash = Column("password_hash", String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token = Column(String(512), nullable=False, unique=True)
    expires_at = Column("expires_at", DateTime(timezone=True), nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    user = relationship("User")

    def is_expired(self) -> bool:
        now = datetime.utcnow()
        exp = self.expires_at
        if exp.tzinfo is not None:
            exp = exp.replace(tzinfo=None)
        return now > exp

    def is_valid(self) -> bool:
        return not self.revoked and not self.is_expired()


class Deck(Base):
    __tablename__ = "decks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    source_filename = Column("source_filename", String(255))
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    status = Column(String(20), nullable=False, default="PROCESSING")  # PROCESSING | READY | FAILED
    pdf_data = Column("pdf_data", LargeBinary)
    pdf_generated_at = Column("pdf_generated_at", DateTime(timezone=True))
    source_text = deferred(Column(Text))
    study_notes = deferred(Column(Text))

    user = relationship("User")


class Card(Base):
    __tablename__ = "cards"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    deck_id = Column(UUID(as_uuid=True), ForeignKey("decks.id", ondelete="CASCADE"), nullable=False)
    front = Column(Text, nullable=False)
    back = Column(Text, nullable=False)
    concept_name = Column("concept_name", String(255), nullable=False)
    concept_category = Column("concept_category", String(50))
    difficulty = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    deck = relationship("Deck")


class CardDependency(Base):
    __tablename__ = "card_dependencies"

    card_id = Column(UUID(as_uuid=True), ForeignKey("cards.id", ondelete="CASCADE"), primary_key=True)
    requires_card_id = Column("requires_card_id", UUID(as_uuid=True),
                               ForeignKey("cards.id", ondelete="CASCADE"), primary_key=True)


class CardReview(Base):
    __tablename__ = "card_reviews"
    __table_args__ = (UniqueConstraint("user_id", "card_id", name="card_reviews_user_id_card_id_key"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    card_id = Column(UUID(as_uuid=True), ForeignKey("cards.id", ondelete="CASCADE"), nullable=False)
    easiness_factor = Column("easiness_factor", Float, nullable=False, default=2.5)
    interval_days = Column("interval_days", Integer, nullable=False, default=1)
    repetitions = Column(Integer, nullable=False, default=0)
    next_review_at = Column("next_review_at", Date)
    last_reviewed_at = Column("last_reviewed_at", DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class MisconceptionLog(Base):
    __tablename__ = "misconception_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    card_id = Column(UUID(as_uuid=True), ForeignKey("cards.id", ondelete="CASCADE"), nullable=False)
    selected_distractor = Column("selected_distractor", Text)
    misconception_type = Column("misconception_type", String(255))
    logged_at = Column("logged_at", DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class TestSession(Base):
    __tablename__ = "test_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=gen_uuid)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    deck_id = Column(UUID(as_uuid=True), ForeignKey("decks.id", ondelete="CASCADE"), nullable=False)
    total = Column(Integer, nullable=False, default=0)
    correct = Column(Integer, nullable=False, default=0)
    score_pct = Column("score_pct", Float, nullable=False, default=0)
    taken_at = Column("taken_at", DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    deck = relationship("Deck")
