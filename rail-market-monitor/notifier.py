"""
Telegram digest sender via Bot API (no Telethon required).

Splits long messages to stay within Telegram's 4096-char limit.
"""

import logging

import requests

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, REQUEST_TIMEOUT

logger = logging.getLogger("rail_monitor.notifier")

TELEGRAM_API_BASE = "https://api.telegram.org/bot"
MAX_MESSAGE_LEN = 4000  # conservative, below Telegram's 4096


def _send_message(text: str, parse_mode: str = "HTML") -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram bot credentials not configured — cannot send message.")
        return False

    url = f"{TELEGRAM_API_BASE}{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }
    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return True
    except requests.RequestException as exc:
        logger.error("Failed to send Telegram message: %s", exc)
        return False


def _split_text(text: str, max_len: int = MAX_MESSAGE_LEN) -> list[str]:
    """Split text on paragraph boundaries to stay under max_len."""
    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for paragraph in text.split("\n\n"):
        para_len = len(paragraph) + 2  # +2 for the "\n\n"
        if current_len + para_len > max_len and current:
            chunks.append("\n\n".join(current))
            current = [paragraph]
            current_len = para_len
        else:
            current.append(paragraph)
            current_len += para_len

    if current:
        chunks.append("\n\n".join(current))
    return chunks


def send_digest(digest_text: str, items_count: int, sources_count: int) -> bool:
    """Format and send the digest. Returns True if all parts were sent."""
    from datetime import datetime, timezone

    date_str = datetime.now(timezone.utc).strftime("%d.%m.%Y")
    header = (
        f"<b>Дайджест рынка ж/д перевозок — {date_str}</b>\n"
        f"<i>Источников: {sources_count} | Материалов: {items_count}</i>\n\n"
    )

    full_text = header + digest_text
    parts = _split_text(full_text)

    success = True
    for i, part in enumerate(parts):
        if not _send_message(part):
            logger.error("Failed to send digest part %d/%d", i + 1, len(parts))
            success = False

    if success:
        logger.info("Digest sent (%d part(s))", len(parts))
    return success


def send_error_notification(error_msg: str) -> None:
    """Send a short error notice so the user knows the run failed."""
    from datetime import datetime, timezone

    date_str = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M")
    text = f"⚠️ <b>Rail Monitor — ошибка [{date_str}]</b>\n\n{error_msg}"
    _send_message(text)
