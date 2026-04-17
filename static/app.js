const $ = (id) => document.getElementById(id);

function setStatus(msg, isError = false) {
  const el = $("status");
  el.textContent = msg || "";
  el.classList.toggle("error", !!isError);
}

function setLoading(loading) {
  $("scan-btn").disabled = loading;
  $("refresh-btn").disabled = loading;
  if (loading) {
    setStatus("");
    $("status").innerHTML = '<span class="spinner"></span>Scanning market news and analyst data — this can take 20–60 seconds...';
  }
}

function renderMeta(data) {
  const meta = $("meta");
  const generated = new Date(data.generated_at);
  meta.classList.remove("hidden");
  meta.innerHTML = `
    <strong>${data.reports.length}</strong> trending tickers ·
    <strong>${data.total_news_items}</strong> news items ·
    <strong>${data.unique_tickers}</strong> unique symbols detected ·
    lookback: <strong>${data.lookback_days} days</strong> ·
    generated: <strong>${generated.toLocaleString()}</strong>
  `;
}

function card(r) {
  const verdict = (r.verdict || "hold").toLowerCase();
  const sentiment = r.news_sentiment;
  const sentimentTxt = sentiment > 0 ? `+${sentiment}` : `${sentiment}`;

  const analystBits = r.analyst ? `
      <span>Analysts: <strong>${r.analyst.num_analysts ?? "?"}</strong></span>
      <span>Consensus: <strong>${(r.analyst.recommendation || "n/a").toUpperCase()}</strong></span>
      ${r.analyst.target_mean ? `<span>Target: <strong>$${r.analyst.target_mean.toFixed(2)}</strong></span>` : ""}
      ${r.analyst.upside_pct !== null && r.analyst.upside_pct !== undefined ? `<span>Upside: <strong>${r.analyst.upside_pct > 0 ? "+" : ""}${r.analyst.upside_pct}%</strong></span>` : ""}
      ${r.analyst.recent_upgrades ? `<span>Upgrades (14d): <strong>${r.analyst.recent_upgrades}</strong></span>` : ""}
      ${r.analyst.recent_downgrades ? `<span>Downgrades (14d): <strong>${r.analyst.recent_downgrades}</strong></span>` : ""}
  ` : "";

  const headline = r.headline ? `
    <div class="headline">Top headline: <a href="${r.headline.link}" target="_blank" rel="noopener">${escapeHtml(r.headline.title)}</a> — ${escapeHtml(r.headline.source)}</div>
  ` : "";

  return `
    <div class="card">
      <div class="ticker-block">
        <div class="ticker">${escapeHtml(r.ticker)}</div>
        <div class="score">score ${r.score}</div>
      </div>
      <div class="body">
        <p class="summary">${escapeHtml(r.summary)}</p>
        <div class="meta-row">
          <span>Mentions: <strong>${r.mentions}</strong></span>
          <span>Sources: <strong>${r.sources.length}</strong></span>
          <span>News sentiment: <strong>${sentimentTxt}</strong></span>
          ${analystBits}
        </div>
        ${headline}
      </div>
      <div class="verdict ${verdict}">${verdict}</div>
    </div>
  `;
}

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;",
  }[c]));
}

async function runScan({ refresh = false } = {}) {
  const params = new URLSearchParams({
    lookback: $("lookback").value,
    top: $("top").value,
    min_mentions: $("min_mentions").value,
    skip_analysts: $("skip_analysts").checked ? "1" : "0",
  });
  if (refresh) params.set("refresh", "1");

  setLoading(true);
  try {
    const resp = await fetch(`/api/scan?${params.toString()}`);
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.error || `HTTP ${resp.status}`);
    }
    const data = await resp.json();
    renderMeta(data);
    const html = data.reports.map(card).join("") ||
      '<p style="color:var(--muted)">No trending tickers met the thresholds. Try lowering <em>Min mentions</em>.</p>';
    $("results").innerHTML = html;
    setStatus(`Scan complete — ${data.reports.length} results.`);
  } catch (e) {
    setStatus(`Scan failed: ${e.message}`, true);
  } finally {
    setLoading(false);
  }
}

$("scan-btn").addEventListener("click", () => runScan({ refresh: false }));
$("refresh-btn").addEventListener("click", () => runScan({ refresh: true }));

// Auto-run on first load so users see results immediately.
window.addEventListener("DOMContentLoaded", () => runScan({ refresh: false }));
