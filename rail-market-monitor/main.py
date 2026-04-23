#!/usr/bin/env python3
"""
Rail Market Monitor — entry point / orchestrator.

Usage:
  python main.py               # full run: collect → analyse → send
  python main.py --test        # verify imports and config only (no API calls)
  python main.py --collect     # collect and save only (no digest)
  python main.py --digest-only # build and send digest from stored items (no new collection)
  python main.py --auth        # interactive Telegram auth (creates session.session)
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap logging BEFORE any other import
# ---------------------------------------------------------------------------
from config import setup_logging, SOURCES_FILE, HOURS_LOOKBACK, BASE_DIR

logger = setup_logging()
log = logging.getLogger("rail_monitor.main")


def load_sources() -> dict:
    if not SOURCES_FILE.exists():
        log.error("sources.json not found at %s", SOURCES_FILE)
        sys.exit(1)
    with open(SOURCES_FILE, encoding="utf-8") as f:
        return json.load(f)


def run_collection(sources: dict) -> list[dict]:
    """Collect items from all source types. Each parser handles its own errors."""
    from parsers import telegram_parser, news_parser, rzd_parser
    import storage

    storage.init_db()
    all_items: list[dict] = []

    # 1. Telegram (async, may skip if no session)
    log.info("--- Starting Telegram collection ---")
    tg_items = telegram_parser.run(sources.get("telegram_channels", []))
    all_items.extend(tg_items)

    # 2. News websites
    log.info("--- Starting website collection ---")
    web_items = news_parser.run(sources.get("websites", []))
    all_items.extend(web_items)

    # 3. RZD/Rosstat statistics
    log.info("--- Starting RZD/Rosstat collection ---")
    rzd_items = rzd_parser.run()
    all_items.extend(rzd_items)

    saved = storage.save_items(all_items)
    log.info("Collection complete: %d total items, %d new in DB", len(all_items), saved)
    return all_items


def run_digest(all_items: list[dict] | None = None) -> str | None:
    """Build and send digest. Returns digest text or None on failure."""
    import storage
    from analyzer import build_digest
    from notifier import send_digest, send_error_notification

    if all_items is None:
        all_items = storage.get_recent_items(hours=HOURS_LOOKBACK)

    if not all_items:
        log.warning("No items collected — digest skipped.")
        return None

    date_str = datetime.now(timezone.utc).strftime("%d.%m.%Y")
    sources_set = {item.get("source", "") for item in all_items}

    log.info("Building digest from %d items, %d sources...", len(all_items), len(sources_set))
    digest_text = build_digest(all_items, date_str)

    if not digest_text or digest_text.startswith("Ошибка"):
        log.error("Digest build failed: %s", digest_text)
        send_error_notification(digest_text or "Пустой дайджест")
        return None

    storage.save_digest(digest_text, len(all_items), len(sources_set))
    sent = send_digest(digest_text, len(all_items), len(sources_set))

    if sent:
        log.info("Digest sent successfully.")
    else:
        log.error("Digest built but failed to send.")

    return digest_text


def cmd_test() -> None:
    """Verify all imports and print config summary. Does NOT call any external API."""
    print("\n=== Rail Market Monitor — import & config test ===\n")

    modules = [
        "config",
        "storage",
        "analyzer",
        "notifier",
        "source_manager",
        "parsers.telegram_parser",
        "parsers.news_parser",
        "parsers.rzd_parser",
    ]
    ok = True
    for mod in modules:
        try:
            __import__(mod)
            print(f"  ✅  {mod}")
        except ImportError as exc:
            print(f"  ❌  {mod}: {exc}")
            ok = False

    from config import (
        TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_BOT_TOKEN,
        TELEGRAM_CHAT_ID, ANTHROPIC_API_KEY, HOURS_LOOKBACK, MIN_KEYWORD_MATCHES,
    )
    print("\n=== Config ===")
    print(f"  TELEGRAM_API_ID     : {'set' if TELEGRAM_API_ID else 'NOT SET'}")
    print(f"  TELEGRAM_API_HASH   : {'set' if TELEGRAM_API_HASH else 'NOT SET'}")
    print(f"  TELEGRAM_BOT_TOKEN  : {'set' if TELEGRAM_BOT_TOKEN else 'NOT SET'}")
    print(f"  TELEGRAM_CHAT_ID    : {'set' if TELEGRAM_CHAT_ID else 'NOT SET'}")
    print(f"  ANTHROPIC_API_KEY   : {'set' if ANTHROPIC_API_KEY else 'NOT SET'}")
    print(f"  HOURS_LOOKBACK      : {HOURS_LOOKBACK}")
    print(f"  MIN_KEYWORD_MATCHES : {MIN_KEYWORD_MATCHES}")

    sources = load_sources()
    n_tg = len(sources.get("telegram_channels", []))
    n_ws = len(sources.get("websites", []))
    print(f"\n=== sources.json ===")
    print(f"  Telegram каналов : {n_tg}")
    print(f"  Веб-сайтов       : {n_ws}")

    session_path = Path(BASE_DIR / "session.session")
    print(f"\n  session.session  : {'present' if session_path.exists() else 'missing (Telegram will be skipped)'}")
    print()

    if ok:
        print("All imports OK. Ready to run.\n")
    else:
        print("Some imports failed — install missing packages from requirements.txt\n")
        sys.exit(1)


def cmd_auth() -> None:
    """Interactive Telegram authentication — creates session.session."""
    from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, SESSION_FILE

    if not (TELEGRAM_API_ID and TELEGRAM_API_HASH):
        print("Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env first.")
        sys.exit(1)

    try:
        from telethon.sync import TelegramClient
    except ImportError:
        print("telethon is not installed. Run: pip install telethon")
        sys.exit(1)

    print("Starting Telegram authentication...")
    with TelegramClient(SESSION_FILE, TELEGRAM_API_ID, TELEGRAM_API_HASH) as client:
        client.start()
        me = client.get_me()
        print(f"Authenticated as: {me.first_name} (@{me.username})")
        print(f"Session saved to: {SESSION_FILE}.session")


def main() -> None:
    parser = argparse.ArgumentParser(description="Rail Market Monitor")
    parser.add_argument("--test", action="store_true", help="Verify imports and config")
    parser.add_argument("--collect", action="store_true", help="Collect only, no digest")
    parser.add_argument("--digest-only", action="store_true", help="Build digest from stored items")
    parser.add_argument("--auth", action="store_true", help="Telegram interactive auth")
    args = parser.parse_args()

    if args.test:
        cmd_test()
        return

    if args.auth:
        cmd_auth()
        return

    sources = load_sources()

    if args.digest_only:
        result = run_digest()
        if result:
            print("\n" + result)
        return

    items = run_collection(sources)

    if not args.collect:
        run_digest(items)


if __name__ == "__main__":
    main()
