"""Flask web app for the stock trend scanner."""
from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request

from agents.scanner import ScanResult, StockScannerAgent

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("stockscanner.app")

app = Flask(__name__)

# In-memory cache so repeated page loads don't hammer upstream sources.
_CACHE: dict[str, ScanResult] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_TTL_SECONDS = int(os.environ.get("SCAN_CACHE_TTL", "1800"))  # 30 min default


def _cache_key(lookback: int, top_n: int, min_mentions: int, skip_analysts: bool) -> str:
    return f"{lookback}:{top_n}:{min_mentions}:{int(skip_analysts)}"


def _get_scan(lookback: int, top_n: int, min_mentions: int,
              skip_analysts: bool, force: bool = False) -> ScanResult:
    key = _cache_key(lookback, top_n, min_mentions, skip_analysts)
    now = datetime.now(timezone.utc)

    with _CACHE_LOCK:
        cached = _CACHE.get(key)
        if cached and not force:
            age = (now - cached.generated_at).total_seconds()
            if age < _CACHE_TTL_SECONDS:
                log.info("serving cached scan (age=%.0fs)", age)
                return cached

    agent = StockScannerAgent(
        lookback_days=lookback,
        top_n=top_n,
        min_mentions=min_mentions,
        fetch_analysts=not skip_analysts,
    )
    result = agent.run()

    with _CACHE_LOCK:
        _CACHE[key] = result
    return result


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scan")
def api_scan():
    try:
        lookback = max(1, min(30, int(request.args.get("lookback", 14))))
        top_n = max(1, min(50, int(request.args.get("top", 20))))
        min_mentions = max(1, min(10, int(request.args.get("min_mentions", 2))))
    except ValueError:
        return jsonify({"error": "invalid query parameter"}), 400

    skip_analysts = request.args.get("skip_analysts", "").lower() in {"1", "true", "yes"}
    force = request.args.get("refresh", "").lower() in {"1", "true", "yes"}

    try:
        result = _get_scan(lookback, top_n, min_mentions, skip_analysts, force=force)
    except Exception as exc:
        log.exception("scan failed")
        return jsonify({"error": str(exc)}), 500

    return jsonify(result.to_dict())


@app.route("/api/health")
def api_health():
    return jsonify({"status": "ok", "time": datetime.now(timezone.utc).isoformat()})


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host=host, port=port, debug=os.environ.get("DEBUG") == "1")
