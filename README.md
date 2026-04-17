# Stock Trend Scanner

An advanced scanning agent that crawls major stock-market news sources, cross-references
analyst consensus from Yahoo Finance, and produces a ranked list of trending tickers with a
**buy / hold / sell** verdict and a one-sentence summary.

## What it does

1. **News scan** — pulls recent headlines from ~10 public RSS feeds (MarketWatch, Yahoo
   Finance, CNBC, Nasdaq, Seeking Alpha, Investing.com, Reuters, etc.) over a configurable
   lookback window (default 14 days).
2. **Ticker tagging** — extracts stock symbols from each headline/summary using
   parenthesized exchange refs (`(NASDAQ: AAPL)`), `$`-prefixes, `NYSE:` prefixes, and a
   curated universe of well-known US tickers.
3. **Sentiment scoring** — runs each article through a finance-tuned VADER lexicon
   (beats, misses, upgrade, downgrade, plunge, surge, etc.).
4. **Analyst lookup** — queries `yfinance` for consensus recommendation, mean rating,
   number of covering analysts, mean price target, implied upside, and any upgrades /
   downgrades within the lookback window.
5. **Verdict** — combines news sentiment and analyst consensus. If they disagree on the
   direction, the verdict is downgraded to **hold**.
6. **Ranking** — scores each ticker by mention count × source diversity × |sentiment|,
   with a small bonus if analysts cover it, then returns the top N.

## Quick start

### Web app

```bash
pip install -r requirements.txt
python app.py
# open http://localhost:5000
```

The first scan takes 20–60 seconds (news + yfinance calls). Subsequent loads are served
from an in-memory cache for 30 minutes. Tweak the lookback window, top N, and minimum
mention threshold from the UI, or tick **Skip analyst fetch** for a much faster run.

### CLI

```bash
python scan_cli.py --lookback 14 --top 20
python scan_cli.py --skip-analysts --json > trending.json
```

### API

- `GET /api/scan?lookback=14&top=20&min_mentions=2&skip_analysts=0&refresh=0` — returns
  the full scan as JSON.
- `GET /api/health` — liveness check.

## Output shape

```json
{
  "generated_at": "2026-04-17T12:34:56+00:00",
  "lookback_days": 14,
  "total_news_items": 487,
  "unique_tickers": 92,
  "reports": [
    {
      "ticker": "NVDA",
      "mentions": 23,
      "sources": ["CNBC — Investing", "MarketWatch — Top Stories", "..."],
      "news_sentiment": 0.412,
      "news_label": "buy",
      "verdict": "buy",
      "score": 29.8,
      "summary": "NVDA: BUY — 58 analysts lean BUY with ~+18% price-target upside; driven by \"Nvidia tops Q1 estimates on record data-center demand\" (CNBC — Investing).",
      "headline": {"title": "...", "source": "...", "link": "...", "published": "..."},
      "analyst": {
        "recommendation": "buy",
        "mean_rating": 1.6,
        "num_analysts": 58,
        "target_mean": 1150.0,
        "current_price": 975.2,
        "upside_pct": 17.9,
        "recent_upgrades": 3,
        "recent_downgrades": 0
      }
    }
  ]
}
```

## Configuration

| Env var | Default | Meaning |
|---|---|---|
| `PORT` | `5000` | Flask port |
| `HOST` | `0.0.0.0` | Bind address |
| `SCAN_CACHE_TTL` | `1800` | Cache TTL in seconds |
| `DEBUG` | unset | Set to `1` to enable Flask debug mode |
| `LOG_LEVEL` | `INFO` | Log level |

## Project layout

```
app.py                  Flask web app + JSON API
scan_cli.py             CLI entry point
agents/
  scanner.py            Orchestrator; produces the final ranked report
  news_scanner.py       RSS fetcher across MarketWatch, Yahoo, CNBC, etc.
  ticker_extractor.py   Regex + known-universe ticker extraction
  analyst_scanner.py    yfinance consensus + upgrades/downgrades
  sentiment.py          VADER with finance-tuned lexicon
templates/index.html    Dashboard UI
static/style.css        Styling
static/app.js           Frontend fetch + rendering
```

## Caveats

- Public RSS feeds occasionally change URLs; one or two failures is expected and logged.
- `yfinance` pulls are unofficial and can rate-limit; use **Skip analyst fetch** if you
  hit errors.
- Sentiment is algorithmic. **This is not investment advice.**
