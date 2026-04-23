"""
Telegram channel reader via Telethon.

Gracefully skips if:
- session file is missing
- credentials are not configured
- a channel is unavailable / private
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from config import (
    TELEGRAM_API_ID,
    TELEGRAM_API_HASH,
    SESSION_FILE,
    HOURS_LOOKBACK,
    MIN_KEYWORD_MATCHES,
    MAX_ITEMS_PER_SOURCE,
    KEYWORDS,
    ALL_KEYWORDS,
)

logger = logging.getLogger("rail_monitor.telegram")


def _match_keywords(text: str) -> tuple[list[str], list[str]]:
    """Return (matched_keywords, matched_tag_groups) for a lowercased text."""
    lower = text.lower()
    matched_kws: list[str] = []
    matched_tags: set[str] = set()
    for tag, kws in KEYWORDS.items():
        for kw in kws:
            if kw in lower:
                matched_kws.append(kw)
                matched_tags.add(tag)
    return matched_kws, list(matched_tags)


async def _fetch_channel(
    client: Any,
    channel: dict,
    since: datetime,
) -> list[dict]:
    handle = channel["handle"].lstrip("@")
    items: list[dict] = []

    try:
        entity = await client.get_entity(handle)
        async for msg in client.iter_messages(entity, limit=MAX_ITEMS_PER_SOURCE):
            if msg.date is None:
                continue
            msg_dt = msg.date.replace(tzinfo=timezone.utc)
            if msg_dt < since:
                break

            text = msg.text or ""
            if not text.strip():
                continue

            kws, tags = _match_keywords(text)
            if len(kws) < MIN_KEYWORD_MATCHES:
                continue

            url = f"https://t.me/{handle}/{msg.id}"
            items.append(
                {
                    "source": channel.get("name", handle),
                    "source_type": "telegram",
                    "title": "",
                    "text": text[:2000],
                    "url": url,
                    "published_at": msg_dt.isoformat(),
                    "keyword_matches": kws,
                    "keyword_tags": tags,
                }
            )
    except Exception as exc:
        logger.warning("Telegram channel %s skipped: %s", handle, exc)

    logger.info("Telegram @%s: collected %d items", handle, len(items))
    return items


async def fetch_all(channels: list[dict]) -> list[dict]:
    """Fetch all active Telegram channels. Returns [] if session is unavailable."""
    import os
    from pathlib import Path

    session_path = Path(SESSION_FILE + ".session")

    if not (TELEGRAM_API_ID and TELEGRAM_API_HASH):
        logger.info("Telegram credentials not configured — skipping Telegram.")
        return []

    if not session_path.exists():
        logger.info(
            "Session file %s not found — skipping Telegram. "
            "Run 'python main.py --auth' to authenticate.",
            session_path,
        )
        return []

    try:
        from telethon import TelegramClient
    except ImportError:
        logger.warning("telethon not installed — skipping Telegram.")
        return []

    active = [c for c in channels if c.get("active", True)]
    if not active:
        return []

    since = datetime.now(timezone.utc) - timedelta(hours=HOURS_LOOKBACK)
    all_items: list[dict] = []

    # Sort high-priority first
    priority_order = {"high": 0, "medium": 1, "low": 2}
    active.sort(key=lambda c: priority_order.get(c.get("priority", "medium"), 1))

    async with TelegramClient(SESSION_FILE, TELEGRAM_API_ID, TELEGRAM_API_HASH) as client:
        for channel in active:
            try:
                items = await _fetch_channel(client, channel, since)
                all_items.extend(items)
            except Exception as exc:
                logger.error("Unhandled error for channel %s: %s", channel.get("handle"), exc)

    logger.info("Telegram total: %d items from %d channels", len(all_items), len(active))
    return all_items


def run(channels: list[dict]) -> list[dict]:
    """Synchronous entry point."""
    return asyncio.run(fetch_all(channels))
