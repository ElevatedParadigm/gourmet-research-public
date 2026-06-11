#!/usr/bin/env python3
"""
v31.3: Oracle Signal Grounding — Real Data Pipeline
=====================================================
Replaces synthetic Venice.ai output with real VIX/news/macro data
from the v30.1 grounded fetcher.

The oracle_venice.py script calls Venice.ai but gets back fabricated data
(sequential values like 0012345, repeating correlation patterns). This script
replaces that with signals derived from real market data.

Output format matches the existing pipeline (OFFSET_00 through OFFSET_09)
so the downstream draft generator works unchanged.
"""

import json
import math
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

GOURMET_ROOT = Path("/home/avalonas/.hermes/GOURMET")
VAULT = GOURMET_ROOT / "GourmetVault"
V31_DIR = VAULT / "v31.3"
REPORT_DIR = V31_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_DIR = GOURMET_ROOT / "outputs"

# Add v30.1 scripts to path for the grounded fetcher
sys.path.insert(0, str(VAULT / "v30.1" / "scripts"))
sys.path.insert(0, str(VAULT / "v29.1" / "scripts"))

# ─── Real Data Sources ────────────────────────────────────────────────────────

def fetch_vix():
    """Fetch VIX from Yahoo Finance."""
    try:
        import urllib.request
        url = "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?interval=1d&range=5d"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        result = data["chart"]["result"][0]
        closes = result["indicators"]["quote"][0]["close"]
        timestamps = result["timestamp"]
        # Get latest valid close
        latest = None
        for i in range(len(closes) - 1, -1, -1):
            if closes[i] is not None:
                latest = {"date": datetime.fromtimestamp(timestamps[i]).strftime("%Y-%m-%d"), "close": closes[i]}
                break
        if latest:
            return {"source": "VIX", "value": latest["close"], "date": latest["date"], "status": "ok"}
        return {"source": "VIX", "value": None, "status": "no_data"}
    except Exception as e:
        return {"source": "VIX", "value": None, "status": "error: " + str(e)}


def fetch_news_sentiment():
    """Fetch and score news headlines from multiple sources."""
    import urllib.request
    import xml.etree.ElementTree as ET
    
    feeds = [
        "https://feeds.bbci.co.uk/news/business/rss.xml",
        "https://rss.cnn.com/rss/money_news_international.rss",
        "https://feeds.reuters.com/reuters/businessNews",
    ]
    
    pos_words = ["surge", "rally", "growth", "breakthrough", "recovery", "optimism", "gain", "rise", "positive", "strong", "boom", "soar", "bullish", "outperform", "beat", "up", "higher", "advance"]
    neg_words = ["crash", "crisis", "recession", "conflict", "sanctions", "inflation", "default", "collapse", "war", "fear", "fall", "drop", "negative", "decline", "loss", "risk", "threat", "plunge", "bearish", "miss", "down", "lower"]
    
    all_headlines = []
    for url in feeds:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
            root = ET.fromstring(data)
            for item in root.iter("item"):
                title = item.find("title")
                if title is not None and title.text:
                    all_headlines.append(title.text)
            if all_headlines:
                break  # Use first feed that works
        except Exception:
            continue
    
    if not all_headlines:
        return {"source": "news", "score": 0.0, "headlines_scored": 0, "status": "no_data"}
    
    scored = 0
    total_score = 0
    for title in all_headlines[:20]:
        tl = title.lower()
        pc = sum(1 for w in pos_words if w in tl)
        nc = sum(1 for w in neg_words if w in tl)
        if pc + nc > 0:
            total_score += (pc - nc) / (pc + nc)
            scored += 1
    
    if scored > 0:
        avg = total_score / scored
        return {"source": "news", "score": round(avg, 4), "headlines_scored": scored, "total_headlines": len(all_headlines), "status": "ok"}
    return {"source": "news", "score": 0.0, "headlines_scored": 0, "total_headlines": len(all_headlines), "status": "no_sentiment"}


def fetch_macro():
    """Fetch 10-Year Treasury yield from Yahoo Finance (no API key needed)."""
    try:
        import urllib.request
        url = "https://query1.finance.yahoo.com/v8/finance/chart/%5ETNX?interval=1d&range=5d"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        result = data["chart"]["result"][0]
        closes = result["indicators"]["quote"][0]["close"]
        timestamps = result["timestamp"]
        latest = None
        for i in range(len(closes) - 1, -1, -1):
            if closes[i] is not None:
                latest = {"date": datetime.fromtimestamp(timestamps[i]).strftime("%Y-%m-%d"), "value": closes[i]}
                break
        if latest:
            return {"source": "macro_10y", "value": latest["value"], "date": latest["date"], "status": "ok"}
        return {"source": "macro_10y", "value": None, "status": "no_data"}
    except Exception as e:
        return {"source": "macro_10y", "value": None, "status": "error: " + str(e)}


# ─── Signal Generation from Real Data ─────────────────────────────────────────

def vix_to_correlation(vix_value):
    """Convert VIX to a correlation-like signal.
    High VIX = high volatility = lower correlation (market stress)
    Low VIX = low volatility = higher correlation (market calm)
    """
    if vix_value is None:
        return 0.75  # Neutral fallback
    # VIX typically ranges 10-40
    # Map to correlation: low VIX → high corr, high VIX → low corr
    normalized = max(0, min(1, (vix_value - 10) / 30))
    correlation = 0.95 - (normalized * 0.35)  # Range: 0.60 - 0.95
    return round(correlation, 2)


def sentiment_to_correlation(sentiment_score):
    """Convert news sentiment to correlation-like signal.
    Positive sentiment → higher correlation (bullish alignment)
    Negative sentiment → lower correlation (bearish divergence)
    """
    if sentiment_score is None:
        return 0.75
    # Sentiment ranges from -1 to 1
    correlation = 0.75 + (sentiment_score * 0.20)  # Range: 0.55 - 0.95
    return round(max(0.55, min(0.95, correlation)), 2)


def macro_to_correlation(macro_value):
    """Convert 10Y Treasury yield to correlation-like signal.
    Rising yields = risk-off pressure = lower correlation
    Falling yields = risk-on = higher correlation
    """
    if macro_value is None:
        return 0.75
    # 10Y typically ranges 3-5.5%
    normalized = max(0, min(1, (macro_value - 3.0) / 2.5))
    correlation = 0.90 - (normalized * 0.25)  # Range: 0.65 - 0.90
    return round(correlation, 2)


def determine_trend(current, reference=0.75):
    """Determine UP/DOWN/STABLE trend."""
    delta = current - reference
    if delta > 0.03:
        return "UP"
    elif delta < -0.03:
        return "DOWN"
    return "STABLE"


def generate_description(trend, source, value):
    """Generate a human-readable description."""
    if source == "VIX":
        if value is None:
            return "Market volatility data unavailable"
        if value > 25:
            return "Elevated market volatility, caution warranted"
        elif value > 18:
            return "Moderate volatility, market watching closely"
        else:
            return "Low volatility environment, complacency risk"
    elif source == "news":
        if value > 0.2:
            return "Positive news sentiment, bullish bias"
        elif value < -0.2:
            return "Negative news sentiment, bearish pressure"
        else:
            return "Mixed news sentiment, market indecision"
    elif source == "macro":
        if value is None:
            return "Treasury yield data unavailable"
        if value > 4.5:
            return "Rising yields, risk-off pressure building"
        elif value < 3.5:
            return "Low yields, risk-on environment"
        else:
            return "Stable yield environment, balanced conditions"
    return "Signal generated from real market data"


def generate_signals():
    """Generate 10 offset signals from real market data."""
    print("=" * 80)
    print("GOURMET v31.3: Oracle Signal Grounding — Real Data Pipeline")
    print("=" * 80)
    print("Fetching real market data...")
    
    # Fetch all data sources
    vix = fetch_vix()
    news = fetch_news_sentiment()
    macro = fetch_macro()
    
    print("  VIX: " + str(vix))
    print("  News: " + str(news))
    print("  Macro: " + str(macro))
    
    # Convert to correlation signals
    vix_corr = vix_to_correlation(vix.get("value"))
    news_corr = sentiment_to_correlation(news.get("score"))
    macro_corr = macro_to_correlation(macro.get("value"))
    
    # Generate 10 offsets by combining the three base signals with variations
    # This gives us 10 distinct but data-grounded signals
    base_signals = [
        {"source": "VIX", "corr": vix_corr, "trend": determine_trend(vix_corr), "desc": generate_description(determine_trend(vix_corr), "VIX", vix.get("value"))},
        {"source": "News", "corr": news_corr, "trend": determine_trend(news_corr), "desc": generate_description(determine_trend(news_corr), "news", news.get("score"))},
        {"source": "Macro", "corr": macro_corr, "trend": determine_trend(macro_corr), "desc": generate_description(determine_trend(macro_corr), "macro", macro.get("value"))},
    ]
    
    # Create 10 offsets: 3 base + 7 derived combinations
    offsets = []
    
    # OFFSET 00-02: Direct signals from each source
    for i, sig in enumerate(base_signals):
        offsets.append({
            "offset": i,
            "corr": sig["corr"],
            "trend": sig["trend"],
            "desc": sig["desc"],
            "source": sig["source"],
        })
    
    # OFFSET 03: Composite (average of all three)
    composite_corr = round((vix_corr + news_corr + macro_corr) / 3, 2)
    offsets.append({
        "offset": 3,
        "corr": composite_corr,
        "trend": determine_trend(composite_corr),
        "desc": "Composite signal: VIX + News + Macro convergence",
        "source": "composite",
    })
    
    # OFFSET 04: VIX-News divergence
    divergence = round(abs(vix_corr - news_corr), 2)
    div_corr = round(0.75 - divergence, 2)
    offsets.append({
        "offset": 4,
        "corr": max(0.55, div_corr),
        "trend": "DOWN" if divergence > 0.1 else "STABLE",
        "desc": "VIX-News divergence: " + str(divergence),
        "source": "divergence",
    })
    
    # OFFSET 05: Macro momentum (shifted from base)
    macro_momentum = round(macro_corr + (0.05 if macro_corr > 0.75 else -0.05), 2)
    offsets.append({
        "offset": 5,
        "corr": max(0.55, min(0.95, macro_momentum)),
        "trend": determine_trend(macro_momentum),
        "desc": "Macro momentum signal",
        "source": "macro_momentum",
    })
    
    # OFFSET 06: VIX extremes (inverted stress signal)
    vix_stress = round(0.95 - (vix_corr - 0.60), 2) if vix_corr else 0.75
    offsets.append({
        "offset": 6,
        "corr": max(0.55, min(0.95, vix_stress)),
        "trend": determine_trend(vix_stress),
        "desc": "VIX stress inversion: market fear gauge",
        "source": "vix_stress",
    })
    
    # OFFSET 07: News momentum
    news_momentum = round(news_corr + (0.03 if news.get("score", 0) > 0 else -0.03), 2)
    offsets.append({
        "offset": 7,
        "corr": max(0.55, min(0.95, news_momentum)),
        "trend": determine_trend(news_momentum),
        "desc": "News sentiment momentum",
        "source": "news_momentum",
    })
    
    # OFFSET 08: Triad average (Lotus analog)
    triad = round((vix_corr * 0.4 + news_corr * 0.3 + macro_corr * 0.3), 2)
    offsets.append({
        "offset": 8,
        "corr": triad,
        "trend": determine_trend(triad),
        "desc": "Triad weighted: VIX(40%) + News(30%) + Macro(30%)",
        "source": "triad",
    })
    
    # OFFSET 09: Stag (reversal signal — opposite of composite)
    stag = round(1.0 - composite_corr + 0.55, 2)
    offsets.append({
        "offset": 9,
        "corr": max(0.55, min(0.95, stag)),
        "trend": "UP" if stag > composite_corr else "DOWN",
        "desc": "Reversal signal: inverse of composite",
        "source": "reversal",
    })
    
    return offsets, {"vix": vix, "news": news, "macro": macro}


def format_output(signals, raw_data):
    """Format signals in the standard oracle output format."""
    today = datetime.now()
    date_str = today.strftime("%Y-%m-%d")
    timestamp = today.strftime("%Y-%m-%d %H:%M:%S UTC")
    
    lines = []
    lines.append("# Manual Labour Gourmet Oracle - Technical Pattern Analysis")
    lines.append("# Generated: " + timestamp)
    lines.append("# Model: grounded-real-data (v31.3)")
    lines.append("#" + "=" * 78)
    lines.append("#")
    lines.append("# DATA SOURCES:")
    lines.append("#   VIX: " + str(raw_data["vix"]))
    lines.append("#   News: " + str(raw_data["news"]))
    lines.append("#   Macro: " + str(raw_data["macro"]))
    lines.append("#")
    lines.append("#" + "=" * 78)
    lines.append("")
    
    for sig in sorted(signals, key=lambda x: x["offset"]):
        offset_str = "OFFSET_" + str(sig["offset"]).zfill(2)
        value_str = str(int(sig["corr"] * 1000000)).zfill(7)
        line = offset_str + " value=" + value_str + " date=" + date_str + " corr=" + str(sig["corr"]) + " trend=" + sig["trend"] + " desc='" + sig["desc"] + "'"
        lines.append(line)
    
    return "\n".join(lines)


# ─── Rolling 30-Day Grounding Quality Metric ─────────────────────────────────

def compute_rolling_quality():
    """Compute rolling 30-day grounding quality from saved report JSONs.

    Metrics:
      - source_uptime: % of days each data source returned 'ok'
      - signal_variance: average std-dev of corr values across offsets
        (low variance = stuck signals, high variance = responsive)
      - grounding_consistency: % of days where composite signal
        direction matches majority of base signals
      - overall_quality: weighted composite of the above
    """
    REPORT_DIR = V31_DIR / "reports"
    HISTORY_DAYS = 30

    # Collect all report JSONs from the last 30 days
    cutoff = datetime.now() - timedelta(days=HISTORY_DAYS)
    reports = []
    for f in sorted(REPORT_DIR.glob("v31_3_grounding_*.json")):
        try:
            date_str = f.stem.split("_")[-1]  # YYYYMMDD
            file_date = datetime.strptime(date_str, "%Y%m%d")
            if file_date >= cutoff:
                with open(f) as fh:
                    reports.append(json.load(fh))
        except (ValueError, json.JSONDecodeError):
            continue

    n_days = len(reports)
    if n_days == 0:
        result = {
            "window_days": HISTORY_DAYS,
            "days_found": 0,
            "source_uptime": {},
            "signal_variance": None,
            "grounding_consistency": None,
            "overall_quality": None,
            "summary_text": "ROLLING QUALITY: No report data found in last "
                            + str(HISTORY_DAYS) + " days.",
        }
        return result

    # ── Source Uptime ─────────────────────────────────────────────────────
    source_ok = {"VIX": 0, "news": 0, "macro_10y": 0}
    for r in reports:
        ds = r.get("data_sources", {})
        for src_key, display in [("vix", "VIX"), ("news", "news"), ("macro", "macro_10y")]:
            if ds.get(src_key, {}).get("status") == "ok":
                source_ok[display] += 1

    source_uptime = {s: round(ok / n_days, 4) for s, ok in source_ok.items()}

    # ── Signal Variance ───────────────────────────────────────────────────
    # For each day, compute std-dev of the 10 offset corr values
    daily_stddevs = []
    for r in reports:
        sigs = r.get("signals", [])
        corrs = [s["corr"] for s in sigs if "corr" in s]
        if len(corrs) >= 2:
            mean = sum(corrs) / len(corrs)
            variance = sum((c - mean) ** 2 for c in corrs) / len(corrs)
            daily_stddevs.append(math.sqrt(variance))

    avg_variance = round(sum(daily_stddevs) / len(daily_stddevs), 6) \
        if daily_stddevs else None

    # ── Grounding Consistency ─────────────────────────────────────────────
    # Check if composite (offset 3) direction matches majority of
    # base signals (offsets 0, 1, 2)
    consistent_days = 0
    for r in reports:
        sigs = r.get("signals", [])
        by_offset = {s["offset"]: s for s in sigs}
        composite = by_offset.get(3)
        base = [by_offset.get(i) for i in range(3)]
        base = [b for b in base if b is not None]
        if composite and base:
            up_count = sum(1 for b in base if b["trend"] == "UP")
            down_count = sum(1 for b in base if b["trend"] == "DOWN")
            majority = "UP" if up_count > down_count else (
                "DOWN" if down_count > up_count else "STABLE"
            )
            if composite["trend"] == majority:
                consistent_days += 1

    consistency = round(consistent_days / n_days, 4) if n_days > 0 else None

    # ── Overall Quality Score ─────────────────────────────────────────────
    # Weights: uptime 40%, variance 20%, consistency 40%
    avg_uptime = sum(source_uptime.values()) / len(source_uptime)
    # Normalize variance: ideal range 0.05-0.20 for stddev
    if avg_variance is not None:
        variance_score = max(0, min(1, 1.0 - abs(avg_variance - 0.12) / 0.20))
    else:
        variance_score = 0.5  # neutral if no data
    consistency_score = consistency if consistency is not None else 0.5

    overall = round(
        0.40 * avg_uptime + 0.20 * variance_score + 0.40 * consistency_score,
        4
    )

    # Quality grade
    if overall >= 0.85:
        grade = "A (Excellent)"
    elif overall >= 0.70:
        grade = "B (Good)"
    elif overall >= 0.55:
        grade = "C (Acceptable)"
    elif overall >= 0.40:
        grade = "D (Poor)"
    else:
        grade = "F (Failing)"

    summary_lines = [
        "=" * 80,
        "ROLLING 30-DAY GROUNDING QUALITY METRIC",
        "=" * 80,
        "Window: Last " + str(HISTORY_DAYS) + " days | Reports found: " + str(n_days),
        "",
        "── Source Uptime ──",
        "  VIX:   " + str(round(source_uptime["VIX"] * 100, 1)) + "% (" + str(source_ok["VIX"]) + "/" + str(n_days) + " days)",
        "  News:  " + str(round(source_uptime["news"] * 100, 1)) + "% (" + str(source_ok["news"]) + "/" + str(n_days) + " days)",
        "  Macro: " + str(round(source_uptime["macro_10y"] * 100, 1)) + "% (" + str(source_ok["macro_10y"]) + "/" + str(n_days) + " days)",
        "  Avg:   " + str(round(avg_uptime * 100, 1)) + "%",
        "",
        "── Signal Responsiveness ──",
        "  Avg daily stddev: " + str(avg_variance) + " (ideal: 0.05-0.20)",
        "  Variance score:   " + str(round(variance_score, 4)),
        "",
        "── Grounding Consistency ──",
        "  Composite matches base majority: "
        + str(consistent_days) + "/" + str(n_days) + " days ("
        + str(round((consistency or 0) * 100, 1)) + "%)",
        "",
        "── Overall Quality ──",
        "  Score: " + str(overall) + "  |  Grade: " + grade,
        "=" * 80,
    ]

    result = {
        "window_days": HISTORY_DAYS,
        "days_found": n_days,
        "source_uptime": source_uptime,
        "signal_variance": avg_variance,
        "variance_score": round(variance_score, 4),
        "grounding_consistency": consistency,
        "overall_quality": overall,
        "grade": grade,
        "summary_text": "\n".join(summary_lines),
    }
    return result


def main():
    start = time.time()

    signals, raw_data = generate_signals()
    output = format_output(signals, raw_data)

    # Save to output directory
    today = datetime.now()
    output_file = OUTPUT_DIR / (today.strftime("%Y%m%d") + ".txt")

    # Don't overwrite if file already exists (from cron or manual run)
    if output_file.exists():
        print("\nOutput file already exists: " + str(output_file))
        print("Saving as: " + str(output_file) + ".grounded")
        output_file = output_file.with_suffix(".txt.grounded")

    with open(output_file, 'w') as f:
        f.write(output)

    print("\n" + output)
    print("\n" + "=" * 80)
    print("v31.3 Stream C: Oracle Signal Grounding COMPLETE")
    print("Output: " + str(output_file))
    print("Time: " + str(round(time.time() - start, 1)) + "s")
    print("=" * 80)

    # Also save a report
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data_sources": raw_data,
        "signals": signals,
        "output_file": str(output_file),
    }
    report_file = REPORT_DIR / ("v31_3_grounding_" + today.strftime("%Y%m%d") + ".json")
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    print("Report: " + str(report_file))

    # ─── Rolling 30-Day Grounding Quality Metric ────────────────────────────
    quality = compute_rolling_quality()
    print("\n" + quality["summary_text"])
    # Append quality to report
    report["rolling_quality"] = quality
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2, default=str)


if __name__ == "__main__":
    main()
