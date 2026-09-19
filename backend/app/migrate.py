"""
Minimal Flyway-equivalent migration runner.

The original Java project used Flyway to apply the SQL files under
db/migration on startup, tracking which versions had already run.
This module does the same thing in plain SQL: it applies any
V<N>__description.sql file that hasn't been recorded in the
schema_migrations table yet, in version order, inside a transaction.
"""
import logging
import re
from pathlib import Path

from sqlalchemy import text

from app.database import engine

logger = logging.getLogger("migrate")

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "db" / "migration"

VERSION_RE = re.compile(r"^V(\d+)__(.+)\.sql$")


def _discover_migrations():
    migrations = []
    for path in MIGRATIONS_DIR.glob("*.sql"):
        m = VERSION_RE.match(path.name)
        if not m:
            continue
        version = int(m.group(1))
        description = m.group(2).replace("_", " ")
        migrations.append((version, description, path))
    migrations.sort(key=lambda t: t[0])
    return migrations


def run_migrations():
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version     INTEGER PRIMARY KEY,
                description VARCHAR(255) NOT NULL,
                applied_at  TIMESTAMP NOT NULL DEFAULT now()
            )
        """))
        applied = {row[0] for row in conn.execute(text("SELECT version FROM schema_migrations"))}

    for version, description, path in _discover_migrations():
        if version in applied:
            continue
        sql = path.read_text()
        logger.info("Applying migration V%s: %s", version, description)
        with engine.begin() as conn:
            for statement in _split_statements(sql):
                if statement.strip():
                    conn.execute(text(statement))
            conn.execute(
                text("INSERT INTO schema_migrations (version, description) VALUES (:v, :d)"),
                {"v": version, "d": description},
            )


def _split_statements(sql: str):
    # Our migration files don't use $$-quoted function bodies, so a simple
    # semicolon split is safe here.
    return [s for s in sql.split(";")]
