"""Pulls analyst recommendations and price-target data via yfinance."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import yfinance as yf

log = logging.getLogger(__name__)


@dataclass
class AnalystView:
    ticker: str
    recommendation: str | None       # "buy" / "hold" / "sell" / None
    mean_rating: float | None        # 1 = strong buy, 5 = strong sell (Yahoo scale)
    num_analysts: int | None
    target_mean: float | None
    target_high: float | None
    target_low: float | None
    current_price: float | None
    upside_pct: float | None
    recent_upgrades: int = 0
    recent_downgrades: int = 0

    @property
    def label(self) -> str:
        if self.recommendation:
            return self.recommendation.upper()
        return "N/A"


def _bucket_from_rating(rating: float | None) -> str | None:
    if rating is None:
        return None
    if rating <= 2.0:
        return "buy"
    if rating <= 3.3:
        return "hold"
    return "sell"


class AnalystScanner:
    """Queries yfinance for consensus analyst data."""

    def __init__(self, lookback_days: int = 14):
        self.lookback = timedelta(days=lookback_days)

    def fetch(self, ticker: str) -> AnalystView | None:
        try:
            tk = yf.Ticker(ticker)
            info = tk.info or {}
        except Exception as exc:  # yfinance raises a variety of errors
            log.warning("yfinance info failed for %s: %s", ticker, exc)
            return None

        rating = info.get("recommendationMean")
        rec_key = info.get("recommendationKey")  # "buy", "hold", "sell"...
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        target_mean = info.get("targetMeanPrice")
        upside = None
        if price and target_mean:
            try:
                upside = (target_mean - price) / price * 100.0
            except ZeroDivisionError:
                upside = None

        recommendation = rec_key if rec_key in {"buy", "strong_buy", "hold", "sell", "strong_sell", "underperform", "outperform"} else _bucket_from_rating(rating)
        # normalize strong_* and outperform/underperform to the three buckets
        if recommendation in {"strong_buy", "outperform"}:
            recommendation = "buy"
        elif recommendation in {"strong_sell", "underperform"}:
            recommendation = "sell"

        up, down = self._count_recent_actions(tk)

        return AnalystView(
            ticker=ticker,
            recommendation=recommendation,
            mean_rating=float(rating) if rating is not None else None,
            num_analysts=info.get("numberOfAnalystOpinions"),
            target_mean=target_mean,
            target_high=info.get("targetHighPrice"),
            target_low=info.get("targetLowPrice"),
            current_price=price,
            upside_pct=upside,
            recent_upgrades=up,
            recent_downgrades=down,
        )

    def _count_recent_actions(self, tk: "yf.Ticker") -> tuple[int, int]:
        try:
            upgrades = tk.upgrades_downgrades
        except Exception:
            return 0, 0
        if upgrades is None or upgrades.empty:
            return 0, 0
        cutoff = datetime.now(timezone.utc) - self.lookback
        try:
            df = upgrades.reset_index()
            date_col = "GradeDate" if "GradeDate" in df.columns else df.columns[0]
            df[date_col] = df[date_col].apply(
                lambda d: d if hasattr(d, "tzinfo") and d.tzinfo else d
            )
            up = 0
            down = 0
            for _, row in df.iterrows():
                d = row[date_col]
                try:
                    d = d.to_pydatetime() if hasattr(d, "to_pydatetime") else d
                except Exception:
                    continue
                if getattr(d, "tzinfo", None) is None:
                    d = d.replace(tzinfo=timezone.utc)
                if d < cutoff:
                    continue
                action = str(row.get("Action", "")).lower()
                if "up" in action:
                    up += 1
                elif "down" in action:
                    down += 1
            return up, down
        except Exception as exc:
            log.debug("failed parsing upgrades_downgrades: %s", exc)
            return 0, 0
