"""Sentiment scoring tuned for financial headlines."""
from __future__ import annotations

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# Domain-specific lexicon tweaks — VADER's defaults underweight these.
_FINANCE_LEXICON = {
    "beats": 2.5,
    "beat": 2.0,
    "tops": 2.0,
    "surges": 3.0,
    "surged": 3.0,
    "soars": 3.0,
    "soared": 3.0,
    "jumps": 2.0,
    "jumped": 2.0,
    "rallies": 2.5,
    "rallied": 2.5,
    "upgrade": 2.5,
    "upgraded": 2.5,
    "outperform": 2.5,
    "overweight": 1.5,
    "bullish": 3.0,
    "record": 1.5,
    "raises": 1.5,
    "raised": 1.5,
    "guides": 1.0,
    "misses": -2.5,
    "miss": -2.0,
    "plunges": -3.0,
    "plunged": -3.0,
    "tumbles": -3.0,
    "tumbled": -3.0,
    "slumps": -2.5,
    "slumped": -2.5,
    "downgrade": -2.5,
    "downgraded": -2.5,
    "underperform": -2.5,
    "underweight": -1.5,
    "bearish": -3.0,
    "lawsuit": -2.0,
    "probe": -1.5,
    "recall": -2.0,
    "cuts": -1.5,
    "cut": -1.5,
    "layoffs": -2.5,
    "bankruptcy": -4.0,
    "fraud": -3.5,
}


class SentimentAnalyzer:
    def __init__(self) -> None:
        self.vader = SentimentIntensityAnalyzer()
        self.vader.lexicon.update(_FINANCE_LEXICON)

    def score(self, text: str) -> float:
        """Return compound score in [-1, 1]."""
        if not text:
            return 0.0
        return float(self.vader.polarity_scores(text)["compound"])

    @staticmethod
    def label(score: float) -> str:
        if score >= 0.15:
            return "buy"
        if score <= -0.15:
            return "sell"
        return "hold"
