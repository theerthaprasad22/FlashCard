from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.config import build_sqlalchemy_url

# HikariCP in the Java app was capped at maximum-pool-size=2 for the free tier.
# Keep the same small pool here.
engine = create_engine(
    build_sqlalchemy_url(),
    pool_size=2,
    max_overflow=0,
    pool_timeout=20,
    pool_recycle=600,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
