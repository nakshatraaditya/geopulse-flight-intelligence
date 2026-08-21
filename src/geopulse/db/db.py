import logging
import sqlite3
from pathlib import Path

from geopulse.db.schema import ALL_TABLES

logger = logging.getLogger(__name__)


def get_connection(db_path: str) -> sqlite3.Connection:
    parent = Path(db_path).parent
    if str(parent) not in ("", "."):
        parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def initialise_db(db_path: str) -> None:
    conn = get_connection(db_path)
    try:
        for statement in ALL_TABLES:
            conn.execute(statement)
        conn.commit()
        logger.info("Database initialised at %s", db_path)
    finally:
        conn.close()
