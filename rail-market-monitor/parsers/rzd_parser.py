"""
Parser for publicly available RZD and Rosstat transport statistics pages.

Sources:
  - RZD press releases: https://press.rzd.ru/news/public/ru
  - Rosstat transport stats: https://rosstat.gov.ru/folder/23455
  - RZD monthly loading stats: https://www.rzd.ru/ru/9323  (main news)

Falls back gracefully if endpoints are unavailable.
"""

import logging
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT, USER_AGENT, MAX_ITEMS_PER_SOURCE, KEYWORDS

logger = logging.getLogger("rail_monitor.rzd")

_HEADERS = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9"}

# Static list of RZD/Rosstat sources with their selectors
RZD_SOURCES = [
    {
        "url": "https://press.rzd.ru/news/public/ru",
        "name": "РЖД Пресс-служба",
        "selector": "li.news-list__item",
        "link_selector": "a",
    },
    {
        "url": "https://www.rzd.ru/ru/9323",
        "name": "РЖД Новости",
        "selector": "li.news-list__item",
        "link_selector": "a",
    },
    {
        "url": "https://rosstat.gov.ru/folder/23455",
        "name": "Росстат Транспорт",
        "selector": "div.document-item",
        "link_selector": "a",
    },
]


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


def _fetch_source(source: dict) -> list[dict]:
    url = source["url"]
    name = source["name"]
    selector = source["selector"]
    link_selector = source.get("link_selector", "a")
    items: list[dict] = []

    try:
        resp = requests.get(url, headers=_HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
    except requests.RequestException as exc:
        logger.warning("%s unavailable: %s", name, exc)
        return []

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        elements = soup.select(selector)[:MAX_ITEMS_PER_SOURCE]
    except Exception as exc:
        logger.warning("Parse error for %s: %s", name, exc)
        return []

    now_iso = datetime.now(timezone.utc).isoformat()

    for el in elements:
        text = " ".join(el.get_text(separator=" ").split())
        if len(text) < 20:
            continue

        kws, tags = _match_keywords(text)
        # RZD sources are always relevant — include even with 0 keyword matches
        # but tag them with "network" by default
        if not tags:
            tags = ["network"]
            kws = ["ржд"]

        anchor = el.find(link_selector, href=True)
        link = ""
        if anchor:
            href = anchor["href"]
            from urllib.parse import urljoin
            link = urljoin(url, href) if not href.startswith("http") else href

        heading_el = el.find(["h1", "h2", "h3", "h4", "a"])
        title = " ".join(heading_el.get_text().split()) if heading_el else text[:120]

        items.append(
            {
                "source": name,
                "source_type": "rzd",
                "title": title[:300],
                "text": text[:2000],
                "url": link,
                "published_at": now_iso,
                "keyword_matches": kws,
                "keyword_tags": tags,
            }
        )

    logger.info("%s: collected %d items", name, len(items))
    return items


def run(extra_sources: list[dict] | None = None) -> list[dict]:
    """Fetch all RZD/Rosstat sources."""
    sources = list(RZD_SOURCES)
    if extra_sources:
        sources.extend(extra_sources)

    all_items: list[dict] = []
    for source in sources:
        try:
            all_items.extend(_fetch_source(source))
        except Exception as exc:
            logger.error("RZD source %s failed: %s", source.get("name"), exc)

    logger.info("RZD/Rosstat total: %d items", len(all_items))
    return all_items
