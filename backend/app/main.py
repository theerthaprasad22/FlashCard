import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.exceptions import (
    CardNotFoundException, DeckNotFoundException, EmailAlreadyExistsException,
    InvalidCredentialsException, InvalidTokenException, RateLimitExceededException,
)
from app.migrate import run_migrations
from app.routers import auth, decks, progress, study, test

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger("flashcard_engine")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Running database migrations...")
    run_migrations()
    logger.info("Startup complete.")
    yield


app = FastAPI(title="Flashcard Engine", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(decks.router)
app.include_router(study.router)
app.include_router(test.router)
app.include_router(progress.router)


@app.get("/actuator/health")
def health():
    return {"status": "UP"}


# ── Error handling — mirrors GlobalExceptionHandler.java ───────────────────

def _error_body(status_code: int, error: str, message):
    return {
        "status": status_code,
        "error": error,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.exception_handler(EmailAlreadyExistsException)
def handle_email_exists(request: Request, exc: EmailAlreadyExistsException):
    return JSONResponse(status_code=409, content=_error_body(409, "Conflict", str(exc)))


@app.exception_handler(InvalidCredentialsException)
def handle_invalid_credentials(request: Request, exc: InvalidCredentialsException):
    return JSONResponse(status_code=401, content=_error_body(401, "Unauthorized", str(exc)))


@app.exception_handler(InvalidTokenException)
def handle_invalid_token(request: Request, exc: InvalidTokenException):
    return JSONResponse(status_code=401, content=_error_body(401, "Unauthorized", str(exc)))


@app.exception_handler(DeckNotFoundException)
def handle_deck_not_found(request: Request, exc: DeckNotFoundException):
    return JSONResponse(status_code=404, content=_error_body(404, "Not Found", str(exc)))


@app.exception_handler(CardNotFoundException)
def handle_card_not_found(request: Request, exc: CardNotFoundException):
    return JSONResponse(status_code=404, content=_error_body(404, "Not Found", str(exc)))


@app.exception_handler(RateLimitExceededException)
def handle_rate_limit(request: Request, exc: RateLimitExceededException):
    return JSONResponse(status_code=429, content=_error_body(429, "Too Many Requests", str(exc)))


@app.exception_handler(HTTPException)
def handle_http_exception(request: Request, exc: HTTPException):
    # Some endpoints raise HTTPException(401, detail={...}) with an already-shaped
    # body (see security.get_current_user); pass those through unchanged.
    if isinstance(exc.detail, dict) and "status" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    error = "Unauthorized" if exc.status_code == 401 else "Bad Request" if exc.status_code == 400 else "Error"
    return JSONResponse(status_code=exc.status_code, content=_error_body(exc.status_code, error, exc.detail))


@app.exception_handler(ValueError)
def handle_value_error(request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content=_error_body(400, "Bad Request", str(exc)))


@app.exception_handler(RequestValidationError)
def handle_validation_error(request: Request, exc: RequestValidationError):
    field_errors = {}
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"][1:]) or err["loc"][-1]
        field_errors[field] = err["msg"]
    return JSONResponse(status_code=400, content=_error_body(400, "Bad Request", field_errors))


@app.exception_handler(Exception)
def handle_all(request: Request, exc: Exception):
    logger.error("Unhandled exception", exc_info=exc)
    return JSONResponse(
        status_code=500, content=_error_body(500, "Internal Server Error", "An unexpected error occurred")
    )
