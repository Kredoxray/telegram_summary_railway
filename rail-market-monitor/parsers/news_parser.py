"""
Universal news website scraper using requests + BeautifulSoup.

Each website entry from sources.json must specify a CSS `selector`
pointing to the article/item elements.
"""

import logging
import time
from datetime import datetime, timezone
from typing import Any

import requests
from bs4 import BeautifulSoup

from config import (
    REQUEST_TIMEOUT,
    USER_AGENT,
    MAX_ITEMS_PER_SOURCE,
    MIN_KEYWORD_MATCHES,
    KEYWORDS,
)

logger = logging.getLogger("rail_monitor.news")

_HEADERS = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"}


def _match_keywords(text: str) -> tuple[list[str], list[str]]:
    lower = text.lower()
    matched_kws: list[str] = []
    matched_tags: set[str] = set()
    for tag, kws in KEYWORDS.items():
        for kw in kws:
            if kw in lower:
                matched_kws.append(kw)
                matched_tags.add(tag)
    return matched_kws, list(matched_tags)


def _extract_text(element: Any) -> str:
    """Return stripped text from a BS4 element."""
    return " ".join(element.get_text(separator=" ").split())


def _extract_link(element: Any, base_url: str) -> str:
    """Try to find the first <a href> inside element."""
    anchor = element.find("a", href=True)
    if not anchor:
        return ""
    href = anchor["href"]
    if href.startswith("http"):
        return href
    from urllib.parse import urljoin
    return urljoin(base_url, href)


def fetch_site(site: dict) -> list[dict]:
    url = site["url"]
    selector = site.get("selector", "article")
    name = site.get("name", url)
    items: list[dict] = []

    try:
        resp = requests.get(
            url,
            headers=_HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
    except requests.RequestException as exc:
        logger.warning("Site %s unavailable: %s", name, exc)
        return []

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        elements = soup.select(selector)[:MAX_ITEMS_PER_SOURCE]
    except Exception as exc:
        logger.warning("Parsing failed for %s: %s", name, exc)
        return []

    now_iso = datetime.now(timezone.utc).isoformat()

    for el in elements:
        raw_text = _extract_text(el)
        if len(raw_text) < 30:
            continue

        kws, tags = _match_keywords(raw_text)
        if len(kws) < MIN_KEYWORD_MATCHES:
            continue

        # Try to extract a headline from <h1-h3> or <a>
        heading_el = el.find(["h1", "h2", "h3", "h4"])
        title = _extract_text(heading_el) if heading_el else raw_text[:120]

        link = _extract_link(el, url)

        items.append(
            {
                "source": name,
                "source_type": "website",
                "title": title[:300],
                "text": raw_text[:2000],
                "url": link,
                "published_at": now_iso,
                "keyword_matches": kws,
                "keyword_tags": tags,
            }
        )

    logger.info("Site %s: collected %d items", name, len(items))
    return items


def run(websites: list[dict]) -> list[dict]:
    """Fetch all active websites sequentially with a small delay between requests."""
    active = [s for s in websites if s.get("active", True)]
    if not active:
        return []

    priority_order = {"high": 0, "medium": 1, "low": 2}
    active.sort(key=lambda s: priority_order.get(s.get("priority", "medium"), 1))

    all_items: list[dict] = []
    for site in active:
        try:
            items = fetch_site(site)
            all_items.extend(items)
        except Exception as exc:
            logger.error("Unhandled error for site %s: %s", site.get("url"), exc)
        time.sleep(1)  # polite crawl delay

    logger.info("Websites total: %d items from %d sources", len(all_items), len(active))
    return all_items
