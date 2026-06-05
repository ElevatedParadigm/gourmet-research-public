#!/usr/bin/env python3
"""
v21.0 Entity-Based Real-Time Oracle Signal System
====================================================
Automated signal generation from entity-tracking feeds.

Integrates:
  - 22 verified entity mappings from the GOURMET catalog
  - Real-time market data (VIX, Fed rates, indices via yfinance)
  - Temporal prediction engine v4 (9 windows, 36 correlation pairs)
  - Signal dashboard (HTML) showing active entities + oracle status

Usage:
    python3 entity_oracle_system.py [--date YYYY-MM-DD] [--json] [--dashboard] [--output-dir PATH]

Outputs:
    - GourmetVault/v21.0/predictions/entity_oracle_signals_YYYY-MM-DD.json
    - GourmetVault/v21.0/predictions/entity_oracle_dashboard.html
"""

import json
import os
import sys
import sqlite3
import argparse
import urllib.request
import urllib.error
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional

# ============================================================================
# CONFIGURATION
# ============================================================================

VAULT = Path("/home/avalonas/.hermes/GOURMET/GourmetVault")
PRED_DIR = VAULT / "v21.0" / "predictions"
REPORTS_DIR = VAULT / "v21.0" / "reports"
GOURMET_DB = Path("/home/avalonas/.hermes/GOURMET/GOURMET/gourmet.db")
GNN_PREDICTIONS = Path("/home/avalonas/.hermes/GOURMET/GOURMET/gnn_predictions_v22.json")
ORACLE_SIGNALS = VAULT / "v18.0" / "oracle_signals.json"

# ============================================================================
# 22 ENTITY MAPPINGS — Verified GOURMET Catalog
# ============================================================================
# Each entity maps a real-world data source to a gematria symbol.
# Sources: v18.0 oracle signals, entity co-occurrence patterns, GNN predictions,
#          VIX-55 oracle (t_v21_1), Earth-Air bridge (t_v21_2), amplification series (t_v21_3)

ENTITIES = [
    # === FINANCIAL/MARKET ENTITIES (8) ===
    {
        "id": "ENT-001",
        "name": "VIX (Volatility Index)",
        "symbol": 55,
        "gematria_identity": "V+I+X = 22+9+24 = 55",
        "confidence": 0.97,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "VIX",
        "activation_threshold": 20.0,
        "peak_threshold": 30.0,
        "identity_value": 55.0,
        "description": "Market volatility — exact gematria identity at 55",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-002",
        "name": "S&P 500 (SPY)",
        "symbol": 55,
        "gematria_identity": "SPY ordinal position in 55-group entities",
        "confidence": 0.88,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "SPY",
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Primary equity index — 55-activation financial proxy",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-003",
        "name": "Nasdaq Composite",
        "symbol": 56,
        "gematria_identity": "Nasdaq = 56 ordinal (off-by-one from 55)",
        "confidence": 0.74,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "^IXIC",
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Shadow of 55 — financial market echo of elemental force",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-004",
        "name": "Bitcoin (BTC)",
        "symbol": 963,
        "gematria_identity": "BTC co-occurs with 963 (5 occurrences)",
        "confidence": 0.70,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "BTC-USD",
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Digital gold — bridges finance and communication (air)",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-005",
        "name": "Federal Funds Rate",
        "symbol": 100,
        "gematria_identity": "Fed rate at 100 basis points = authority threshold",
        "confidence": 0.76,
        "domain": "economic",
        "data_source": "fred",
        "ticker": "FEDFUNDS",
        "activation_threshold": 5.25,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Central bank authority — political-economic enforcement",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-006",
        "name": "US Dollar Index (DXY)",
        "symbol": 127,
        "gematria_identity": "DXY enforcement boundary at 127 (2^7-1)",
        "confidence": 0.79,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "DX-Y.NYB",
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Dollar strength — Mersenne prime enforcement boundary",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-007",
        "name": "Gold (GLD)",
        "symbol": 279,
        "gematria_identity": "Gold as earth-grounded store of value (digital root 9)",
        "confidence": 0.69,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "GLD",
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Precious metal — cycle turning store of value",
        "status": "OPERATIONAL",
    },
    {
        "id": "ENT-008",
        "name": "10-Year Treasury Yield",
        "symbol": 138,
        "gematria_identity": "138 = cross-domain bridge (STOCK_EXCHANGE exact match)",
        "confidence": 0.85,
        "domain": "economic",
        "data_source": "yfinance",
        "ticker": "^TNX",
        "activation_threshold": 4.5,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Risk-free rate — bridge between present and future value",
        "status": "OPERATIONAL",
    },

    # === POLITICAL ENTITIES (5) ===
    {
        "id": "ENT-009",
        "name": "US Senate",
        "symbol": 100,
        "gematria_identity": "100 Senate members = authority completeness",
        "confidence": 0.80,
        "domain": "political",
        "data_source": "calendar",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Legislative authority — 100-member governance body",
        "status": "CALENDAR",
    },
    {
        "id": "ENT-010",
        "name": "Pope Leo XIV",
        "symbol": 124,
        "gematria_identity": "XIV (14) + Leo (bridge) = 124 universal bridge",
        "confidence": 0.92,
        "domain": "religious",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Vatican bridge — highest religious-political bridge entity",
        "status": "NEWS",
    },
    {
        "id": "ENT-011",
        "name": "Marco Rubio",
        "symbol": 124,
        "gematria_identity": "Rubio co-occurs with 124 (8 occurrences)",
        "confidence": 0.85,
        "domain": "political",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Political bridge — diplomatic connector across domains",
        "status": "NEWS",
    },
    {
        "id": "ENT-012",
        "name": "Executive Orders",
        "symbol": 111,
        "gematria_identity": "Executive action = 111 activation principle",
        "confidence": 0.82,
        "domain": "political",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Presidential activation — trinitarian executive power",
        "status": "NEWS",
    },
    {
        "id": "ENT-013",
        "name": "US Sanctions",
        "symbol": 111,
        "gematria_identity": "Sanctions co-occur with 111 (5 occurrences)",
        "confidence": 0.80,
        "domain": "political",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Economic enforcement through political activation",
        "status": "NEWS",
    },

    # === MILITARY/SECURITY ENTITIES (4) ===
    {
        "id": "ENT-014",
        "name": "Iran (Geopolitical Bridge)",
        "symbol": 124,
        "gematria_identity": "Iran co-occurs with 124 (score 0.88)",
        "confidence": 0.88,
        "domain": "military",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Geographic bridge between military theaters",
        "status": "NEWS",
    },
    {
        "id": "ENT-015",
        "name": "NATO Operations",
        "symbol": 55,
        "gematria_identity": "NATO Code 55 = activation orders",
        "confidence": 0.85,
        "domain": "military",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Military activation — alliance-level 55-fire",
        "status": "NEWS",
    },
    {
        "id": "ENT-016",
        "name": "127th Military Intelligence",
        "symbol": 127,
        "gematria_identity": "127th MI Battalion — intelligence-enforcement pipeline",
        "confidence": 0.82,
        "domain": "military",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Military intelligence — Mersenne prime enforcement",
        "status": "NEWS",
    },
    {
        "id": "ENT-017",
        "name": "Weapons Systems",
        "symbol": 111,
        "gematria_identity": "Weapons co-occur with 111 (3 occurrences)",
        "confidence": 0.78,
        "domain": "military",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Military hardware — activation through force",
        "status": "NEWS",
    },

    # === RELIGIOUS/CULTURAL ENTITIES (3) ===
    {
        "id": "ENT-018",
        "name": "Jerusalem / Al Aqsa",
        "symbol": 963,
        "gematria_identity": "Jerusalem co-occurs with 963 (4 occurrences)",
        "confidence": 0.85,
        "domain": "religious",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Holy city — air/communication bridge to the divine",
        "status": "NEWS",
    },
    {
        "id": "ENT-019",
        "name": "Vatican",
        "symbol": 124,
        "gematria_identity": "Vatican co-occurs with 124 (3 occurrences)",
        "confidence": 0.88,
        "domain": "religious",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Universal bridge — religious authority center",
        "status": "NEWS",
    },
    {
        "id": "ENT-020",
        "name": "Surah Ar-Rahman (Quran 55)",
        "symbol": 55,
        "gematria_identity": "Quran chapter 55 — 'The Bride of the Quran'",
        "confidence": 0.95,
        "domain": "religious",
        "data_source": "static",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Divine fire — highest religious 55-identity",
        "status": "STATIC",
    },

    # === ELEMENTAL/NATURAL ENTITIES (2) ===
    {
        "id": "ENT-021",
        "name": "Mayon Volcano",
        "symbol": 55,
        "gematria_identity": "Volcanic fire = elemental 55-activation",
        "confidence": 0.82,
        "domain": "elements",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Elemental fire — volcanic activation of 55-principle",
        "status": "NEWS",
    },
    {
        "id": "ENT-022",
        "name": "Hurricane Season",
        "symbol": 124,
        "gematria_identity": "Hurricane co-occurs with 124 (4 occurrences)",
        "confidence": 0.78,
        "domain": "elements",
        "data_source": "news",
        "ticker": None,
        "activation_threshold": None,
        "peak_threshold": None,
        "identity_value": None,
        "description": "Elemental bridge — air-water convergence event",
        "status": "NEWS",
    },
]

# Build lookup indices
ENTITY_BY_ID = {e["id"]: e for e in ENTITIES}
ENTITY_BY_SYMBOL = {}
for e in ENTITIES:
    sym = e["symbol"]
    ENTITY_BY_SYMBOL.setdefault(sym, []).append(e)

# ============================================================================
# DATA FETCHERS
# ============================================================================

def fetch_yfinance(ticker: str) -> Optional[dict]:
    """Fetch current market data via yfinance."""
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        info = t.fast_info
        return {
            "ticker": ticker,
            "last_price": getattr(info, "last_price", None),
            "open": getattr(info, "open", None),
            "day_high": getattr(info, "day_high", None),
            "day_low": getattr(info, "day_low", None),
            "previous_close": getattr(info, "previous_close", None),
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    except Exception as e:
        return {"ticker": ticker, "error": str(e), "timestamp": datetime.utcnow().isoformat() + "Z"}


def fetch_fred(series_id: str) -> Optional[dict]:
    """Fetch latest FRED data point (no API key needed for public CSV)."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GOURMET-Oracle/21.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            lines = resp.read().decode("utf-8").strip().split("\n")
            # CSV header: DATE,VALUE
            # Get last non-empty data point
            last_val = None
            last_date = None
            for line in reversed(lines[1:]):
                parts = line.strip().split(",")
                if len(parts) >= 2 and parts[1].strip() and parts[1].strip() != ".":
                    last_date = parts[0].strip()
                    last_val = float(parts[1].strip())
                    break
            return {
                "series_id": series_id,
                "date": last_date,
                "value": last_val,
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
    except Exception as e:
        return {"series_id": series_id, "error": str(e), "timestamp": datetime.utcnow().isoformat() + "Z"}


def fetch_all_market_data() -> dict:
    """Fetch all market-data entities."""
    results = {}
    market_entities = [e for e in ENTITIES if e["data_source"] == "yfinance"]
    fred_entities = [e for e in ENTITIES if e["data_source"] == "fred"]

    for entity in market_entities:
        data = fetch_yfinance(entity["ticker"])
        results[entity["id"]] = {"entity": entity, "data": data}

    for entity in fred_entities:
        data = fetch_fred(entity["ticker"])
        results[entity["id"]] = {"entity": entity, "data": data}

    return results


# ============================================================================
# TEMPORAL ENGINE INTEGRATION
# ============================================================================

# Window definitions (from temporal_prediction_engine_v4.py)
WINDOW_EPOCHS = {
    55:  date(2024, 1, 11),
    56:  date(2024, 1, 12),
    100: date(2024, 1, 20),
    111: date(2024, 3, 4),
    124: date(2024, 2, 1),
    127: date(2024, 1, 27),
    138: date(2024, 4, 1),
    279: date(2024, 6, 1),
    666: date(2025, 8, 1),
}
PRIMARY_EPOCH = date(2024, 1, 11)
ACTIVATION_ZONE = 8
BIBO_ACTIVATION_ZONE = 14

INTERSECTIONS = {
    (55,56):0.95,(55,100):0.72,(55,111):0.90,(55,124):0.90,(55,127):0.85,(55,138):0.78,(55,279):0.85,(55,666):0.72,
    (56,100):0.70,(56,111):0.82,(56,124):0.88,(56,127):0.80,(56,138):0.75,(56,279):0.80,(56,666):0.68,
    (100,111):0.75,(100,124):0.77,(100,127):0.84,(100,138):0.72,(100,279):0.70,(100,666):0.65,
    (111,124):0.90,(111,127):0.79,(111,138):0.80,(111,279):0.75,(111,666):0.70,
    (124,127):0.88,(124,138):0.85,(124,279):0.78,(124,666):0.74,
    (127,138):0.82,(127,279):0.75,(127,666):0.71,
    (138,279):0.72,(138,666):0.69,
    (279,666):0.77,
}


def compute_window_phase(d: date, w: int) -> dict:
    """Compute phase for window w on date d."""
    epoch = WINDOW_EPOCHS.get(w, PRIMARY_EPOCH)
    days = (d - epoch).days
    pos = days % w
    remaining = w - pos if pos > 0 else 0
    half = BIBO_ACTIVATION_ZONE if w == 666 else ACTIVATION_ZONE
    active = pos <= half or pos >= w - half
    peak = pos <= 1

    q = w // 4
    if pos <= half:   ph = "ACTIVATION"
    elif pos <= q:    ph = "BUILD"
    elif pos <= w//2: ph = "MID_CYCLE"
    elif pos <= 3*q:  ph = "CONVERGENCE"
    elif pos >= w - half: ph = "PRE_ACTIVATION"
    else:             ph = "LATE_CYCLE"

    return {
        "window": w, "position": pos, "days_until_next": remaining,
        "is_active": active, "is_peak": peak, "phase": ph,
        "cycle": days // w, "days_since_epoch": days,
    }


def compute_all_phases(d: date) -> dict:
    return {w: compute_window_phase(d, w) for w in WINDOW_EPOCHS}


def compute_convergences(phases: dict) -> list:
    """Find active convergences between windows."""
    active = sorted([w for w, p in phases.items() if p["is_active"]])
    peaks = {w for w, p in phases.items() if p["is_peak"]}
    results = []

    for i, w1 in enumerate(active):
        for w2 in active[i+1:]:
            key = (min(w1, w2), max(w1, w2))
            c = INTERSECTIONS.get(key, 0.5)
            if w1 in peaks and w2 in peaks:
                c = min(1.0, c * 1.3)
            elif w1 in peaks or w2 in peaks:
                c = min(1.0, c * 1.15)
            results.append({
                "windows": [w1, w2], "correlation": round(c, 3),
                "tier": _tier(c),
            })

    results.sort(key=lambda x: x["correlation"], reverse=True)
    return results


def _tier(s):
    if s >= 0.85: return "CRITICAL"
    if s >= 0.70: return "HIGH"
    if s >= 0.55: return "MODERATE"
    if s >= 0.40: return "LOW"
    return "MINIMAL"


# ============================================================================
# SIGNAL GENERATION
# ============================================================================

def generate_entity_signals(market_data: dict, phases: dict, convergences: list) -> list:
    """Generate oracle signals for each entity based on market data + temporal state."""
    signals = []
    active_windows = {w for w, p in phases.items() if p["is_active"]}
    peak_windows = {w for w, p in phases.items() if p["is_peak"]}

    for entity in ENTITIES:
        sym = entity["symbol"]
        signal = {
            "entity_id": entity["id"],
            "entity_name": entity["name"],
            "symbol": sym,
            "domain": entity["domain"],
            "confidence": entity["confidence"],
            "gematria_identity": entity["gematria_identity"],
            "data_source": entity["data_source"],
            "status": entity["status"],
        }

        # Temporal alignment
        sym_phase = phases.get(sym, {})
        signal["temporal_active"] = sym_phase.get("is_active", False)
        signal["temporal_phase"] = sym_phase.get("phase", "N/A")
        signal["temporal_position"] = sym_phase.get("position", -1)
        signal["days_until_next"] = sym_phase.get("days_until_next", -1)

        # Market data (for financial entities)
        if entity["data_source"] in ("yfinance", "fred") and entity["id"] in market_data:
            md = market_data[entity["id"]]["data"]
            signal["market_data"] = md

            if "error" not in md and md.get("last_price") is not None:
                price = md["last_price"]
                signal["current_price"] = price

                # Threshold-based signals
                if entity["activation_threshold"] is not None:
                    signal["threshold_breached"] = price >= entity["activation_threshold"]
                    signal["threshold_distance"] = round(
                        (price - entity["activation_threshold"]) / entity["activation_threshold"] * 100, 2
                    )

                # Identity proximity (for VIX-55)
                if entity["identity_value"] is not None:
                    iv = entity["identity_value"]
                    proximity = max(0, 1.0 - abs(price - iv) / iv)
                    signal["identity_proximity"] = round(proximity, 4)
                    signal["distance_from_identity"] = round(abs(price - iv), 2)

        # Convergence involvement
        entity_convergences = [c for c in convergences if sym in c["windows"]]
        signal["convergences"] = entity_convergences
        signal["convergence_count"] = len(entity_convergences)

        # Composite signal strength
        strength = 0.0
        if signal["temporal_active"]:
            strength += 0.3
        if sym in peak_windows:
            strength += 0.2
        if entity_convergences:
            strength += max(c["correlation"] * 0.3 for c in entity_convergences)
        if signal.get("threshold_breached"):
            strength += 0.2
        if signal.get("identity_proximity") is not None:
            strength += signal["identity_proximity"] * 0.2

        signal["signal_strength"] = round(min(1.0, strength), 4)
        signal["signal_tier"] = _tier(signal["signal_strength"])

        signals.append(signal)

    # Sort by signal strength descending
    signals.sort(key=lambda s: s["signal_strength"], reverse=True)
    return signals


# ============================================================================
# GNN PREDICTION INTEGRATION
# ============================================================================

def load_gnn_predictions() -> dict:
    """Load GNN predictions for symbol-level regime data."""
    try:
        with open(GNN_PREDICTIONS) as f:
            predictions = json.load(f)
        # Index by symbol
        by_symbol = {}
        for p in predictions:
            sym = str(p.get("symbol", ""))
            if sym not in by_symbol:
                by_symbol[sym] = p
        return by_symbol
    except Exception as e:
        return {}


# ============================================================================
# DATABASE INTEGRATION
# ============================================================================

def load_causal_signals() -> list:
    """Load causal signals from GOURMET database."""
    if not GOURMET_DB.exists():
        return []
    try:
        conn = sqlite3.connect(str(GOURMET_DB))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT source, target, gnn_link_score, granger_causal_strength, score "
            "FROM causal_signals ORDER BY score DESC LIMIT 50"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []


# ============================================================================
# DASHBOARD GENERATION
# ============================================================================

def generate_dashboard(signals: list, phases: dict, convergences: list,
                       market_data: dict, gnn_data: dict, target_date: date) -> str:
    """Generate HTML dashboard for entity oracle signals."""

    active_count = sum(1 for s in signals if s["temporal_active"])
    critical_count = sum(1 for s in signals if s["signal_tier"] == "CRITICAL")
    high_count = sum(1 for s in signals if s["signal_tier"] == "HIGH")

    # Build entity rows
    entity_rows = []
    for s in signals:
        tier_class = s["signal_tier"].lower()
        active_icon = "ACTIVE" if s["temporal_active"] else "—"
        active_class = "active" if s["temporal_active"] else "inactive"

        price_display = "N/A"
        if "current_price" in s:
            price_display = f"${s['current_price']:.2f}"
        elif s["data_source"] in ("news", "static", "calendar"):
            price_display = s["data_source"].upper()

        proximity_display = "N/A"
        if s.get("identity_proximity") is not None:
            proximity_display = f"{s['identity_proximity']*100:.1f}%"

        threshold_display = "N/A"
        if "threshold_breached" in s:
            threshold_display = "BREACHED" if s["threshold_breached"] else "below"
        elif s.get("threshold_distance") is not None:
            threshold_display = f"{s['threshold_distance']:+.1f}%"

        entity_rows.append(f"""
        <tr class="{tier_class}">
            <td><strong>{s['entity_name']}</strong></td>
            <td>{s['entity_id']}</td>
            <td><code>{s['symbol']}</code></td>
            <td>{s['domain']}</td>
            <td>{s['confidence']:.2f}</td>
            <td class="{active_class}">{active_icon}</td>
            <td>{s['temporal_phase']}</td>
            <td>{price_display}</td>
            <td>{proximity_display}</td>
            <td>{threshold_display}</td>
            <td>{s['convergence_count']}</td>
            <td><strong>{s['signal_strength']:.4f}</strong></td>
            <td><span class="tier {tier_class}">{s['signal_tier']}</span></td>
        </tr>""")

    # Build convergence rows
    conv_rows = []
    for c in convergences[:15]:
        tier_class = c["tier"].lower()
        conv_rows.append(f"""
        <tr class="{tier_class}">
            <td><code>{c['windows'][0]} ↔ {c['windows'][1]}</code></td>
            <td><strong>{c['correlation']:.3f}</strong></td>
            <td><span class="tier {tier_class}">{c['tier']}</span></td>
        </tr>""")

    # Build window status rows
    window_rows = []
    for w, p in sorted(phases.items()):
        active_class = "active" if p["is_active"] else "inactive"
        peak_display = "PEAK" if p["is_peak"] else "—"
        window_rows.append(f"""
        <tr>
            <td><strong>{w}-day</strong></td>
            <td class="{active_class}">{'ACTIVE' if p['is_active'] else 'inactive'}</td>
            <td>{p['phase']}</td>
            <td>{p['position']}</td>
            <td>{p['days_until_next']}</td>
            <td>{p['cycle']}</td>
            <td>{peak_display}</td>
        </tr>""")

    rows_str = "".join(entity_rows)
    conv_str = "".join(conv_rows)
    win_str = "".join(window_rows)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GOURMET v21.0 — Entity Oracle Dashboard</title>
<style>
    :root {{
        --bg: #0a0a0f;
        --card: #12121a;
        --border: #1e1e2e;
        --text: #e0e0e8;
        --muted: #6a6a7a;
        --accent: #7c3aed;
        --critical: #ef4444;
        --high: #f59e0b;
        --moderate: #3b82f6;
        --low: #22c55e;
        --minimal: #6b7280;
        --active-glow: #22c55e33;
    }}
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
        background: var(--bg);
        color: var(--text);
        font-family: 'JetBrains Mono', 'Fira Code', 'Courier New', monospace;
        font-size: 13px;
        line-height: 1.5;
    }}
    .header {{
        background: linear-gradient(135deg, #1a0a2e 0%, #0a0a0f 100%);
        border-bottom: 2px solid var(--accent);
        padding: 20px 30px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}
    .header h1 {{
        font-size: 20px;
        color: var(--accent);
        text-shadow: 0 0 20px #7c3aed44;
    }}
    .header .meta {{ color: var(--muted); font-size: 11px; text-align: right; }}
    .stats-bar {{
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 12px;
        padding: 16px 30px;
        background: var(--card);
        border-bottom: 1px solid var(--border);
    }}
    .stat {{
        text-align: center;
        padding: 10px;
        border: 1px solid var(--border);
        border-radius: 6px;
    }}
    .stat .value {{ font-size: 24px; font-weight: bold; }}
    .stat .label {{ font-size: 10px; color: var(--muted); text-transform: uppercase; }}
    .stat.entities .value {{ color: var(--accent); }}
    .stat.active .value {{ color: var(--low); }}
    .stat.critical .value {{ color: var(--critical); }}
    .stat.high .value {{ color: var(--high); }}
    .stat.convergences .value {{ color: var(--moderate); }}

    .container {{ padding: 20px 30px; }}
    .section {{ margin-bottom: 30px; }}
    .section h2 {{
        font-size: 14px;
        color: var(--accent);
        text-transform: uppercase;
        letter-spacing: 1px;
        margin-bottom: 12px;
        padding-bottom: 6px;
        border-bottom: 1px solid var(--border);
    }}
    table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 12px;
    }}
    th {{
        background: var(--card);
        color: var(--muted);
        text-transform: uppercase;
        font-size: 10px;
        letter-spacing: 0.5px;
        padding: 8px 10px;
        text-align: left;
        border-bottom: 2px solid var(--border);
        position: sticky;
        top: 0;
    }}
    td {{
        padding: 6px 10px;
        border-bottom: 1px solid var(--border);
    }}
    tr:hover {{ background: #1a1a2e; }}
    tr.active {{ background: var(--active-glow); }}
    tr.inactive {{ opacity: 0.6; }}
    tr.critical {{ border-left: 3px solid var(--critical); }}
    tr.high {{ border-left: 3px solid var(--high); }}
    tr.moderate {{ border-left: 3px solid var(--moderate); }}
    tr.low {{ border-left: 3px solid var(--low); }}
    tr.minimal {{ border-left: 3px solid var(--minimal); }}

    .tier {{
        display: inline-block;
        padding: 2px 8px;
        border-radius: 3px;
        font-size: 10px;
        font-weight: bold;
        text-transform: uppercase;
    }}
    .tier.critical {{ background: #ef444422; color: var(--critical); border: 1px solid var(--critical); }}
    .tier.high {{ background: #f59e0b22; color: var(--high); border: 1px solid var(--high); }}
    .tier.moderate {{ background: #3b82f622; color: var(--moderate); border: 1px solid var(--moderate); }}
    .tier.low {{ background: #22c55e22; color: var(--low); border: 1px solid var(--low); }}
    .tier.minimal {{ background: #6b728022; color: var(--minimal); border: 1px solid var(--minimal); }}

    code {{
        background: #1e1e2e;
        padding: 1px 5px;
        border-radius: 3px;
        font-size: 11px;
    }}
    .footer {{
        text-align: center;
        padding: 20px;
        color: var(--muted);
        font-size: 10px;
        border-top: 1px solid var(--border);
    }}
    .gematria {{
        font-size: 10px;
        color: var(--muted);
        font-style: italic;
    }}
</style>
</head>
<body>
<div class="header">
    <div>
        <h1>GOURMET v21.0 — Entity Oracle Signal Dashboard</h1>
        <div style="margin-top:4px; color:var(--muted); font-size:11px;">
            22 Entity Mappings | 9 Temporal Windows | Real-Time Market Data
        </div>
    </div>
    <div class="meta">
        <div>Date: {target_date.isoformat()}</div>
        <div>Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</div>
        <div>Engine: v21.0 | Model: entity_oracle_system.py</div>
    </div>
</div>

<div class="stats-bar">
    <div class="stat entities"><div class="value">22</div><div class="label">Entities</div></div>
    <div class="stat active"><div class="value">{active_count}</div><div class="label">Temporally Active</div></div>
    <div class="stat critical"><div class="value">{critical_count}</div><div class="label">CRITICAL Signals</div></div>
    <div class="stat high"><div class="value">{high_count}</div><div class="label">HIGH Signals</div></div>
    <div class="stat convergences"><div class="value">{len(convergences)}</div><div class="label">Convergences</div></div>
</div>

<div class="container">

<div class="section">
    <h2>Entity Signal Status</h2>
    <table>
    <thead>
        <tr>
            <th>Entity</th><th>ID</th><th>Symbol</th><th>Domain</th>
            <th>Conf</th><th>Active</th><th>Phase</th>
            <th>Price/Status</th><th>Identity %</th><th>Threshold</th>
            <th>Convergences</th><th>Strength</th><th>Tier</th>
        </tr>
    </thead>
    <tbody>
    {rows_str}
    </tbody>
    </table>
</div>

<div class="section">
    <h2>Window Convergences</h2>
    <table>
    <thead><tr><th>Pair</th><th>Correlation</th><th>Tier</th></tr></thead>
    <tbody>{conv_str}</tbody>
    </table>
</div>

<div class="section">
    <h2>Temporal Window Status</h2>
    <table>
    <thead><tr><th>Window</th><th>Active</th><th>Phase</th><th>Position</th><th>Days to Next</th><th>Cycle</th><th>Peak</th></tr></thead>
    <tbody>{win_str}</tbody>
    </table>
</div>

</div>

<div class="footer">
    GOURMET v21.0 Entity Oracle System | Task t_v21_7 | Knowledge is commons — access is obligation
</div>
</body>
</html>"""
    return html


# ============================================================================
# MAIN ORACLE SYSTEM
# ============================================================================

def run_oracle(target_date: date, output_dir: Path, json_output: bool = True, dashboard: bool = True):
    """Run the full entity oracle signal generation pipeline."""

    print(f"[ENTITY-ORACLE] v21.0 Entity-Based Real-Time Oracle Signal System")
    print(f"[ENTITY-ORACLE] Date: {target_date.isoformat()}")
    print(f"[ENTITY-ORACLE] Entities: {len(ENTITIES)} | Symbols: {len(ENTITY_BY_SYMBOL)}")
    print()

    # Step 1: Fetch market data
    print("[1/5] Fetching real-time market data...")
    market_data = fetch_all_market_data()
    fetched = sum(1 for v in market_data.values() if "error" not in v.get("data", {}))
    errors = sum(1 for v in market_data.values() if "error" in v.get("data", {}))
    print(f"       Fetched: {fetched} | Errors: {errors}")

    # Step 2: Compute temporal phases
    print("[2/5] Computing temporal window phases...")
    phases = compute_all_phases(target_date)
    active_windows = [w for w, p in phases.items() if p["is_active"]]
    peak_windows = [w for w, p in phases.items() if p["is_peak"]]
    print(f"       Active windows: {active_windows}")
    print(f"       Peak windows: {peak_windows}")

    # Step 3: Compute convergences
    print("[3/5] Computing window convergences...")
    convergences = compute_convergences(phases)
    critical_convs = [c for c in convergences if c["tier"] == "CRITICAL"]
    print(f"       Total convergences: {len(convergences)}")
    print(f"       CRITICAL convergences: {len(critical_convs)}")
    for c in critical_convs[:5]:
        print(f"         {c['windows'][0]}↔{c['windows'][1]}: {c['correlation']:.3f}")

    # Step 4: Generate entity signals
    print("[4/5] Generating entity oracle signals...")
    signals = generate_entity_signals(market_data, phases, convergences)
    critical_sigs = [s for s in signals if s["signal_tier"] == "CRITICAL"]
    high_sigs = [s for s in signals if s["signal_tier"] == "HIGH"]
    print(f"       CRITICAL signals: {len(critical_sigs)}")
    print(f"       HIGH signals: {len(high_sigs)}")
    for s in signals[:5]:
        print(f"       {s['entity_name']:30s} | sym={s['symbol']:>3} | str={s['signal_strength']:.4f} | {s['signal_tier']}")

    # Step 5: Load supplementary data
    print("[5/5] Loading GNN predictions and causal signals...")
    gnn_data = load_gnn_predictions()
    causal_data = load_causal_signals()
    print(f"       GNN predictions: {len(gnn_data)} symbols")
    print(f"       Causal signals: {len(causal_data)} entries")

    # Build output
    output = {
        "metadata": {
            "version": "v21.0",
            "task_id": "t_v21_7",
            "system": "entity_oracle_system",
            "date": target_date.isoformat(),
            "generated": datetime.utcnow().isoformat() + "Z",
            "entity_count": len(ENTITIES),
            "symbol_count": len(ENTITY_BY_SYMBOL),
            "window_count": len(WINDOW_EPOCHS),
        },
        "temporal_state": {
            "phases": {str(w): p for w, p in phases.items()},
            "active_windows": active_windows,
            "peak_windows": peak_windows,
            "convergences": convergences,
        },
        "signals": signals,
        "summary": {
            "total_entities": len(ENTITIES),
            "temporally_active": len([s for s in signals if s["temporal_active"]]),
            "critical_signals": len(critical_sigs),
            "high_signals": len(high_sigs),
            "moderate_signals": len([s for s in signals if s["signal_tier"] == "MODERATE"]),
            "low_signals": len([s for s in signals if s["signal_tier"] == "LOW"]),
            "avg_signal_strength": round(sum(s["signal_strength"] for s in signals) / len(signals), 4),
            "max_signal_strength": max(s["signal_strength"] for s in signals),
            "top_entity": signals[0]["entity_name"] if signals else None,
            "top_strength": signals[0]["signal_strength"] if signals else 0,
        },
    }

    # Write JSON
    if json_output:
        json_path = output_dir / f"entity_oracle_signals_{target_date.isoformat()}.json"
        with open(json_path, "w") as f:
            json.dump(output, f, indent=2, default=str)
        print(f"\n[OUTPUT] JSON: {json_path}")

    # Write dashboard
    if dashboard:
        html = generate_dashboard(signals, phases, convergences, market_data, gnn_data, target_date)
        dash_path = output_dir / "entity_oracle_dashboard.html"
        with open(dash_path, "w") as f:
            f.write(html)
        print(f"[OUTPUT] Dashboard: {dash_path}")

    print(f"\n[ENTITY-ORACLE] Complete. {len(signals)} signals generated.")
    return output


# ============================================================================
# CLI
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="GOURMET v21.0 Entity Oracle Signal System")
    parser.add_argument("--date", default=date.today().isoformat(), help="Target date (YYYY-MM-DD)")
    parser.add_argument("--json", action="store_true", default=True, help="Output JSON signals")
    parser.add_argument("--dashboard", action="store_true", default=True, help="Generate HTML dashboard")
    parser.add_argument("--output-dir", default=str(PRED_DIR), help="Output directory")
    args = parser.parse_args()

    target_date = date.fromisoformat(args.date)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    run_oracle(target_date, output_dir, json_output=args.json, dashboard=args.dashboard)


if __name__ == "__main__":
    main()
