"""Orchestrates news + analyst scans and produces the final trending list."""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

from .analyst_scanner import AnalystScanner, AnalystView
from .news_scanner import NewsItem, NewsScanner
from .sentiment import SentimentAnalyzer
from .ticker_extractor import extract_tickers

log = logging.getLogger(__name__)


@dataclass
class StockReport:
    ticker: str
    mentions: int
    sources: list[str]
    news_sentiment: float                # mean compound score across headlines
    news_label: str                      # buy / hold / sell from news
    analyst: AnalystView | None
    verdict: str                         # final buy / hold / sell
    score: float                         # trending score
    headline: NewsItem | None
    summary: str
    all_headlines: list[NewsItem] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "mentions": self.mentions,
            "sources": self.sources,
            "news_sentiment": round(self.news_sentiment, 3),
            "news_label": self.news_label,
            "verdict": self.verdict,
            "score": round(self.score, 2),
            "summary": self.summary,
            "headline": {
                "title": self.headline.title,
                "source": self.headline.source,
                "link": self.headline.link,
                "published": self.headline.published.isoformat(),
            } if self.headline else None,
            "analyst": {
                "recommendation": self.analyst.recommendation if self.analyst else None,
                "mean_rating": self.analyst.mean_rating if self.analyst else None,
                "num_analysts": self.analyst.num_analysts if self.analyst else None,
                "target_mean": self.analyst.target_mean if self.analyst else None,
                "current_price": self.analyst.current_price if self.analyst else None,
                "upside_pct": round(self.analyst.upside_pct, 1) if self.analyst and self.analyst.upside_pct is not None else None,
                "recent_upgrades": self.analyst.recent_upgrades if self.analyst else 0,
                "recent_downgrades": self.analyst.recent_downgrades if self.analyst else 0,
            } if self.analyst else None,
        }


@dataclass
class ScanResult:
    generated_at: datetime
    lookback_days: int
    total_news_items: int
    unique_tickers: int
    reports: list[StockReport]

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at.isoformat(),
            "lookback_days": self.lookback_days,
            "total_news_items": self.total_news_items,
            "unique_tickers": self.unique_tickers,
            "reports": [r.to_dict() for r in self.reports],
        }


def _combine_verdict(news_label: str, analyst: AnalystView | None) -> str:
    """Combine news sentiment with analyst consensus.

    Analyst data is weighted more heavily when present.
    """
    if analyst and analyst.recommendation:
        a = analyst.recommendation
        if a == news_label:
            return a
        # Disagreement → downgrade conviction to hold unless one side is missing.
        if {a, news_label} == {"buy", "sell"}:
            return "hold"
        # one says hold, the other buy/sell → lean analyst
        return a
    return news_label


def _summarize(ticker: str, top_news: NewsItem | None, analyst: AnalystView | None,
               news_label: str, verdict: str, mentions: int) -> str:
    parts: list[str] = []
    if analyst and analyst.recommendation and analyst.num_analysts:
        upside = analyst.upside_pct
        upside_txt = f" with ~{upside:+.0f}% price-target upside" if upside is not None else ""
        parts.append(
            f"{analyst.num_analysts} analysts lean {analyst.recommendation.upper()}{upside_txt}"
        )
    if top_news:
        snippet = top_news.title.rstrip(".")
        # keep summary to one sentence, cap length
        if len(snippet) > 140:
            snippet = snippet[:137] + "..."
        parts.append(f'driven by "{snippet}" ({top_news.source})')
    if not parts:
        parts.append(f"mentioned {mentions} times in recent market news")
    body = "; ".join(parts)
    return f"{ticker}: {verdict.upper()} — {body}."


class StockScannerAgent:
    """High-level agent: scrapes news, pulls analyst data, ranks tickers."""

    def __init__(
        self,
        lookback_days: int = 14,
        top_n: int = 20,
        min_mentions: int = 2,
        fetch_analysts: bool = True,
    ):
        self.lookback_days = lookback_days
        self.top_n = top_n
        self.min_mentions = min_mentions
        self.fetch_analysts = fetch_analysts
        self.news_scanner = NewsScanner(lookback_days=lookback_days)
        self.analyst_scanner = AnalystScanner(lookback_days=lookback_days)
        self.sentiment = SentimentAnalyzer()

    def _tag_tickers(self, items: Iterable[NewsItem]) -> dict[str, list[NewsItem]]:
        index: dict[str, list[NewsItem]] = defaultdict(list)
        for item in items:
            tickers = extract_tickers(item.text())
            item.tickers = tickers
            for t in tickers:
                index[t].append(item)
        return index

    def run(self) -> ScanResult:
        log.info("Scanning news (lookback=%d days)...", self.lookback_days)
        news_items = self.news_scanner.scan()
        log.info("Fetched %d news items", len(news_items))

        ticker_index = self._tag_tickers(news_items)
        log.info("Tagged %d unique tickers", len(ticker_index))

        # Rank by mention count; take the top candidates before pulling analyst data.
        ranked = sorted(
            ticker_index.items(),
            key=lambda kv: len(kv[1]),
            reverse=True,
        )
        candidates = [
            (t, items) for t, items in ranked
            if len(items) >= self.min_mentions
        ][: self.top_n]

        reports: list[StockReport] = []
        for ticker, items in candidates:
            scores = [self.sentiment.score(i.text()) for i in items]
            mean_score = sum(scores) / len(scores) if scores else 0.0
            news_label = SentimentAnalyzer.label(mean_score)

            analyst = None
            if self.fetch_analysts:
                try:
                    analyst = self.analyst_scanner.fetch(ticker)
                except Exception as exc:
                    log.warning("analyst fetch failed for %s: %s", ticker, exc)

            verdict = _combine_verdict(news_label, analyst)

            # Choose the most sentiment-heavy headline as the anchor quote.
            top = max(
                items,
                key=lambda n: abs(self.sentiment.score(n.text())),
            ) if items else None

            summary = _summarize(ticker, top, analyst, news_label, verdict, len(items))

            # Trending score: mentions weighted by source diversity and |sentiment|.
            sources = sorted({i.source for i in items})
            score = (
                len(items)
                + 0.5 * len(sources)
                + 2.0 * abs(mean_score)
                + (1.0 if analyst and analyst.num_analysts else 0.0)
            )

            reports.append(
                StockReport(
                    ticker=ticker,
                    mentions=len(items),
                    sources=sources,
                    news_sentiment=mean_score,
                    news_label=news_label,
                    analyst=analyst,
                    verdict=verdict,
                    score=score,
                    headline=top,
                    summary=summary,
                    all_headlines=items[:5],
                )
            )

        reports.sort(key=lambda r: r.score, reverse=True)

        return ScanResult(
            generated_at=datetime.now(timezone.utc),
            lookback_days=self.lookback_days,
            total_news_items=len(news_items),
            unique_tickers=len(ticker_index),
            reports=reports,
        )
