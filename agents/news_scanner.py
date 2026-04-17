"""Collects recent stock market news from multiple public feeds."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable

import feedparser
import requests
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (compatible; StockScannerBot/1.0; +https://example.com/bot)"
)

DEFAULT_FEEDS: list[tuple[str, str]] = [
    ("MarketWatch — Top Stories", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("MarketWatch — Real-time Headlines", "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines"),
    ("MarketWatch — Market Pulse", "https://feeds.content.dowjones.io/public/rss/mw_marketpulse"),
    ("Yahoo Finance — Headlines", "https://finance.yahoo.com/news/rssindex"),
    ("CNBC — Top News", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("CNBC — Investing", "https://www.cnbc.com/id/15839069/device/rss/rss.html"),
    ("Seeking Alpha — Market News", "https://seekingalpha.com/market_currents.xml"),
    ("Investing.com — Stock Market News", "https://www.investing.com/rss/news_25.rss"),
    ("Nasdaq — Stocks News", "https://www.nasdaq.com/feed/rssoutbound?category=Stocks"),
    ("Reuters — Business", "https://www.reutersagency.com/feed/?best-topics=business-finance&post_type=best"),
]


@dataclass
class NewsItem:
    source: str
    title: str
    summary: str
    link: str
    published: datetime
    tickers: list[str] = field(default_factory=list)

    def text(self) -> str:
        return f"{self.title}. {self.summary}".strip()


def _parse_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = date_parser.parse(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "lxml")
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


class NewsScanner:
    """Pulls market news from a curated list of RSS feeds."""

    def __init__(
        self,
        feeds: Iterable[tuple[str, str]] | None = None,
        lookback_days: int = 14,
        timeout: int = 10,
    ):
        self.feeds = list(feeds) if feeds else DEFAULT_FEEDS
        self.lookback = timedelta(days=lookback_days)
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

    def _fetch_feed(self, name: str, url: str) -> list[NewsItem]:
        try:
            resp = self.session.get(url, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            log.warning("Feed fetch failed for %s: %s", name, exc)
            return []

        parsed = feedparser.parse(resp.content)
        cutoff = datetime.now(timezone.utc) - self.lookback
        items: list[NewsItem] = []

        for entry in parsed.entries:
            published = _parse_date(
                getattr(entry, "published", None)
                or getattr(entry, "updated", None)
                or getattr(entry, "pubDate", None)
            )
            if published is None or published < cutoff:
                continue
            title = _clean_html(entry.get("title", ""))
            summary = _clean_html(
                entry.get("summary", "") or entry.get("description", "")
            )
            link = entry.get("link", "")
            if not title:
                continue
            items.append(
                NewsItem(
                    source=name,
                    title=title,
                    summary=summary,
                    link=link,
                    published=published,
                )
            )
        log.info("%s — %d items within lookback window", name, len(items))
        return items

    def scan(self) -> list[NewsItem]:
        all_items: list[NewsItem] = []
        for name, url in self.feeds:
            all_items.extend(self._fetch_feed(name, url))
        all_items.sort(key=lambda n: n.published, reverse=True)
        return all_items
