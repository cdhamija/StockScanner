"""Command-line entry point: prints the trending-stock report to the terminal."""
from __future__ import annotations

import argparse
import json
import logging
import sys

from agents.scanner import StockScannerAgent


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan market news + analysts for trending stocks.")
    ap.add_argument("--lookback", type=int, default=14, help="Days of news to scan (default 14)")
    ap.add_argument("--top", type=int, default=20, help="Max number of trending tickers to report")
    ap.add_argument("--min-mentions", type=int, default=2, help="Minimum news mentions to qualify")
    ap.add_argument("--skip-analysts", action="store_true", help="Skip yfinance analyst lookup (faster, offline)")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of a table")
    ap.add_argument("--verbose", "-v", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    agent = StockScannerAgent(
        lookback_days=args.lookback,
        top_n=args.top,
        min_mentions=args.min_mentions,
        fetch_analysts=not args.skip_analysts,
    )
    result = agent.run()

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
        return 0

    print()
    print(f"Scanned {result.total_news_items} articles across a {result.lookback_days}-day window.")
    print(f"Detected {result.unique_tickers} unique tickers; showing top {len(result.reports)} by trending score.")
    print("-" * 80)
    header = f"{'TICKER':<8} {'VERDICT':<8} {'MENTIONS':<9} {'SCORE':<7} SUMMARY"
    print(header)
    print("-" * 80)
    for r in result.reports:
        print(f"{r.ticker:<8} {r.verdict.upper():<8} {r.mentions:<9} {r.score:<7.2f} {r.summary}")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
