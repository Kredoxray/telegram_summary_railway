import json
import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator

from config import DB_FILE

logger = logging.getLogger("rail_monitor.storage")

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_items (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    source            TEXT NOT NULL,
    source_type       TEXT NOT NULL,          -- 'telegram' | 'website' | 'rzd'
    title             TEXT,
    text              TEXT NOT NULL,
    url               TEXT,
    published_at      TEXT,                   -- ISO-8601
    collected_at      TEXT NOT NULL,
    keyword_matches   TEXT DEFAULT '[]',      -- JSON list of matched keywords
    keyword_tags      TEXT DEFAULT '[]',      -- JSON list of matched tag groups
    included_in_digest INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS digests (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,
    digest_text  TEXT NOT NULL,
    items_count  INTEGER DEFAULT 0,
    sources_count INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_raw_items_collected ON raw_items(collected_at);
CREATE INDEX IF NOT EXISTS idx_raw_items_source    ON raw_items(source);
CREATE INDEX IF NOT EXISTS idx_digests_created     ON digests(created_at);
"""


@contextmanager
def _get_conn(db_path: Path = DB_FILE) -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DB_FILE) -> None:
    with _get_conn(db_path) as conn:
        conn.executescript(SCHEMA)
    logger.info("Database initialised at %s", db_path)


def save_items(items: list[dict[str, Any]], db_path: Path = DB_FILE) -> int:
    """Insert items; skip exact-URL duplicates. Returns number of new rows."""
    if not items:
        return 0

    inserted = 0
    now = datetime.now(timezone.utc).isoformat()

    with _get_conn(db_path) as conn:
        for item in items:
            url = item.get("url", "")
            if url:
                existing = conn.execute(
                    "SELECT id FROM raw_items WHERE url = ?", (url,)
                ).fetchone()
                if existing:
                    continue

            conn.execute(
                """
                INSERT INTO raw_items
                  (source, source_type, title, text, url,
                   published_at, collected_at, keyword_matches, keyword_tags)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.get("source", ""),
                    item.get("source_type", ""),
                    item.get("title", ""),
                    item.get("text", ""),
                    url,
                    item.get("published_at", ""),
                    now,
                    json.dumps(item.get("keyword_matches", []), ensure_ascii=False),
                    json.dumps(item.get("keyword_tags", []), ensure_ascii=False),
                ),
            )
            inserted += 1

    logger.info("Saved %d new items to DB", inserted)
    return inserted


def get_recent_items(
    hours: int = 24, db_path: Path = DB_FILE
) -> list[dict[str, Any]]:
    """Return items collected within the last `hours` hours."""
    with _get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM raw_items
            WHERE collected_at >= datetime('now', ?)
            ORDER BY collected_at DESC
            """,
            (f"-{hours} hours",),
        ).fetchall()

    result = []
    for row in rows:
        d = dict(row)
        d["keyword_matches"] = json.loads(d.get("keyword_matches") or "[]")
        d["keyword_tags"] = json.loads(d.get("keyword_tags") or "[]")
        result.append(d)
    return result


def save_digest(
    digest_text: str,
    items_count: int,
    sources_count: int,
    db_path: Path = DB_FILE,
) -> int:
    now = datetime.now(timezone.utc).isoformat()
    with _get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO digests (created_at, digest_text, items_count, sources_count)
            VALUES (?, ?, ?, ?)
            """,
            (now, digest_text, items_count, sources_count),
        )
    logger.info("Digest saved (id=%d, items=%d)", cur.lastrowid, items_count)
    return cur.lastrowid


def mark_items_included(item_ids: list[int], db_path: Path = DB_FILE) -> None:
    if not item_ids:
        return
    placeholders = ",".join("?" * len(item_ids))
    with _get_conn(db_path) as conn:
        conn.execute(
            f"UPDATE raw_items SET included_in_digest=1 WHERE id IN ({placeholders})",
            item_ids,
        )


def get_source_stats(days: int = 7, db_path: Path = DB_FILE) -> list[dict]:
    """Return per-source item counts for the last `days` days."""
    with _get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT source, source_type, COUNT(*) as item_count
            FROM raw_items
            WHERE collected_at >= datetime('now', ?)
            GROUP BY source, source_type
            ORDER BY item_count DESC
            """,
            (f"-{days} days",),
        ).fetchall()
    return [dict(r) for r in rows]


def get_digest_history(limit: int = 10, db_path: Path = DB_FILE) -> list[dict]:
    with _get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT id, created_at, items_count, sources_count FROM digests "
            "ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
