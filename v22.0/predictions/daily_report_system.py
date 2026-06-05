#!/usr/bin/env python3
"""
GOURMET v22.0 - Automated Daily Oracle Report System
=====================================================
Combines all oracle systems into a single daily brief:
  - Temporal Engine V5 (14 windows, regime detection, optimized weights)
  - VIX-55 Oracle (real-time volatility signal)
  - Entity Oracle (30 entities, 44 bridge pathways)
  - CBDC Oracle (3 signals, 21 CBDC epochs)
  - BIBO Cycle Analysis (666-day)
  - 30-Day Forward Predictions

Output: GourmetVault/daily/YYYY-MM-DD.md + HTML dashboard
Cron: 0 6 * * * (06:00 UTC daily)

Usage:
    python3 daily_report_system.py [--date YYYY-MM-DD] [--no-vix] [--html] [--json]
"""

import json
import os
import sys
import math
import argparse
from datetime import datetime, timedelta, date
from pathlib import Path
from collections import defaultdict

# -- PATHS ---------------------------------------------------------------------
VAULT = Path("/home/avalonas/.hermes/GOURMET/GourmetVault")
DAILY_DIR = VAULT / "daily"
PRED_DIR = VAULT / "v22.0" / "predictions"
REPORT_DIR = VAULT / "v22.0" / "reports"
DASHBOARD_DIR = VAULT / "v22.0" / "dashboards"
LOG_DIR = Path("/home/avalonas/.hermes/GOURMET/logs")

for d in [DAILY_DIR, PRED_DIR, REPORT_DIR, DASHBOARD_DIR, LOG_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# -- TEMPORAL ENGINE V5 (embedded core) ----------------------------------------

WINDOW_EPOCHS = {
    55: date(2024, 1, 11), 56: date(2024, 1, 12), 100: date(2024, 1, 20),
    111: date(2024, 3, 4), 124: date(2024, 2, 1), 127: date(2024, 1, 27),
    138: date(2024, 4, 1), 279: date(2024, 6, 1), 666: date(2025, 8, 1),
}
PRIMARY_EPOCH = date(2024, 1, 11)

ADAPTIVE_ZONES = {
    55: 8, 56: 8, 100: 9, 111: 9, 124: 10, 127: 10, 138: 10, 279: 12, 666: 14,
}

WINDOWS = {
    55:  {"name": "ACTIVATION",      "symbol": "55",  "type": "ACTIVATION",
          "domains": ["economic", "political"], "base": 0.90, "accuracy": 0.88},
    56:  {"name": "CONFIRMATION",    "symbol": "56",  "type": "CONFIRMATION",
          "domains": ["economic", "governance"], "base": 0.88, "accuracy": 0.78},
    100: {"name": "AUTHORITY",       "symbol": "100", "type": "AUTHORITY",
          "domains": ["political", "military"], "base": 0.80, "accuracy": 0.85},
    111: {"name": "AWAKENING",       "symbol": "111", "type": "AWAKENING",
          "domains": ["religious", "political"], "base": 0.85, "accuracy": 0.82},
    124: {"name": "BRIDGE",          "symbol": "124", "type": "BRIDGE",
          "domains": ["universal"], "base": 0.92, "accuracy": 0.85},
    127: {"name": "ENFORCEMENT",     "symbol": "127", "type": "ENFORCEMENT",
          "domains": ["military", "economic"], "base": 0.82, "accuracy": 0.85},
    138: {"name": "BRIDGE_PLUS",     "symbol": "138", "type": "BRIDGE+",
          "domains": ["cross_domain"], "base": 0.75, "accuracy": 0.85},
    279: {"name": "TURNING",         "symbol": "279", "type": "TURNING",
          "domains": ["all"], "base": 0.78, "accuracy": 0.75},
    666: {"name": "BIBO_COMPLETION", "symbol": "666", "type": "COMPLETION",
          "domains": ["all"], "base": 0.81, "accuracy": 0.81,
          "bibo": True, "epoch_event": "2025 Aug/Sept Stress Window"},
}

AMP_WINDOWS = {
    77:  {"name": "AMPL_77",  "symbol": "77A",  "type": "AMPLIFICATION",
          "domains": ["economic", "technology"], "base": 0.70, "accuracy": 0.72},
    99:  {"name": "AMPL_99",  "symbol": "99A",  "type": "AMPLIFICATION",
          "domains": ["governance", "political"], "base": 0.72, "accuracy": 0.74},
    144: {"name": "AMPL_144", "symbol": "144A", "type": "AMPLIFICATION",
          "domains": ["universal", "elements"], "base": 0.76, "accuracy": 0.76},
    202: {"name": "AMPL_202", "symbol": "202A", "type": "AMPLIFICATION",
          "domains": ["military", "economic"], "base": 0.68, "accuracy": 0.70},
    318: {"name": "AMPL_318", "symbol": "318A", "type": "AMPLIFICATION",
          "domains": ["religious", "political"], "base": 0.71, "accuracy": 0.73},
}

ALL_WINDOWS = {**WINDOWS, **AMP_WINDOWS}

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

ZONES = {
    "activation_triangle": {"windows": [55, 111, 124], "strength": 0.90, "name": "Activation Triangle"},
    "power_cycle":         {"windows": [55, 100, 127], "strength": 0.84, "name": "Power Cycle"},
    "shadow_pair":         {"windows": [55, 56],       "strength": 0.95, "name": "Shadow Pair"},
    "turning_convergence": {"windows": [55, 100, 279], "strength": 0.78, "name": "Turning Convergence"},
    "prophetic_bridge":    {"windows": [111, 124, 127], "strength": 0.79, "name": "Prophetic Bridge"},
    "bibo_completion":     {"windows": [55, 279, 666], "strength": 0.72, "name": "BIBO Completion Triangle"},
    "bibo_prophecy":       {"windows": [111, 124, 666], "strength": 0.70, "name": "BIBO Prophetic Bridge"},
}

W_CSI = 0.0; W_ENTITY = 0.0; W_CAUSAL = 0.1; W_TEMPORAL = 0.9

VIX_ACTIVATION_THRESHOLD = 20.0
VIX_PEAK_THRESHOLD = 30.0
VIX_IDENTITY = 55

REGIME_ROLLING_WINDOW = 60
REGIME_SMOOTHING_FACTOR = 0.3


# -- ENTITY ORACLE DATA --------------------------------------------------------

ENTITIES = {
    "ENT-001": {"name": "VIX (Volatility Index)", "symbol": 55, "domain": "economic", "confidence": 0.97, "data_source": "yfinance", "ticker": "VIX"},
    "ENT-002": {"name": "S&P 500 (SPY)", "symbol": 55, "domain": "economic", "confidence": 0.88, "data_source": "yfinance", "ticker": "SPY"},
    "ENT-003": {"name": "Nasdaq Composite", "symbol": 56, "domain": "economic", "confidence": 0.74, "data_source": "yfinance", "ticker": "^IXIC"},
    "ENT-004": {"name": "Gold (GLD)", "symbol": 127, "domain": "economic", "confidence": 0.80, "data_source": "yfinance", "ticker": "GLD"},
    "ENT-005": {"name": "Federal Funds Rate", "symbol": 100, "domain": "economic", "confidence": 0.76, "data_source": "fred"},
    "ENT-006": {"name": "US Dollar Index (DXY)", "symbol": 127, "domain": "economic", "confidence": 0.79, "data_source": "yfinance", "ticker": "DX-Y.NYB"},
    "ENT-007": {"name": "Bitcoin (BTC)", "symbol": 55, "domain": "economic", "confidence": 0.85, "data_source": "yfinance", "ticker": "BTC-USD"},
    "ENT-008": {"name": "10-Year Treasury Yield", "symbol": 138, "domain": "economic", "confidence": 0.85, "data_source": "yfinance", "ticker": "^TNX"},
    "ENT-009": {"name": "US Senate", "symbol": 100, "domain": "political", "confidence": 0.80, "data_source": "calendar"},
    "ENT-010": {"name": "Pope Leo XIV", "symbol": 124, "domain": "religious", "confidence": 0.92, "data_source": "news"},
    "ENT-011": {"name": "Marco Rubio", "symbol": 124, "domain": "political", "confidence": 0.85, "data_source": "news"},
    "ENT-012": {"name": "Executive Orders", "symbol": 111, "domain": "political", "confidence": 0.82, "data_source": "news"},
    "ENT-013": {"name": "US Sanctions", "symbol": 111, "domain": "political", "confidence": 0.80, "data_source": "news"},
    "ENT-014": {"name": "Iran (Geopolitical Bridge)", "symbol": 124, "domain": "military", "confidence": 0.88, "data_source": "news"},
    "ENT-015": {"name": "NATO Operations", "symbol": 55, "domain": "military", "confidence": 0.85, "data_source": "news"},
    "ENT-016": {"name": "127th Military Intelligence", "symbol": 127, "domain": "military", "confidence": 0.82, "data_source": "news"},
    "ENT-017": {"name": "Weapons Systems", "symbol": 111, "domain": "military", "confidence": 0.78, "data_source": "news"},
    "ENT-018": {"name": "Crude Oil (WTI)", "symbol": 55, "domain": "economic", "confidence": 0.83, "data_source": "yfinance", "ticker": "CL=F"},
    "ENT-019": {"name": "Vatican", "symbol": 124, "domain": "religious", "confidence": 0.88, "data_source": "news"},
    "ENT-020": {"name": "Surah Ar-Rahman (Quran 55)", "symbol": 55, "domain": "religious", "confidence": 0.95, "data_source": "static"},
    "ENT-021": {"name": "Mayon Volcano", "symbol": 55, "domain": "elements", "confidence": 0.82, "data_source": "news"},
    "ENT-022": {"name": "Hurricane Season", "symbol": 124, "domain": "elements", "confidence": 0.78, "data_source": "news"},
    "ENT-023": {"name": "Silver (SLV)", "symbol": 127, "domain": "economic", "confidence": 0.75, "data_source": "yfinance", "ticker": "SLV"},
    "ENT-024": {"name": "SWIFT", "symbol": 55, "domain": "economic", "confidence": 0.78, "data_source": "news"},
    "ENT-025": {"name": "IMF", "symbol": 111, "domain": "economic", "confidence": 0.75, "data_source": "calendar"},
    "ENT-026": {"name": "NATO (new)", "symbol": 100, "domain": "military", "confidence": 0.81, "data_source": "calendar"},
    "ENT-027": {"name": "WHO", "symbol": 124, "domain": "governance", "confidence": 0.68, "data_source": "news"},
    "ENT-028": {"name": "EU Parliament", "symbol": 100, "domain": "governance", "confidence": 0.70, "data_source": "calendar"},
    "ENT-029": {"name": "Temasek", "symbol": 124, "domain": "economic", "confidence": 0.65, "data_source": "news"},
    "ENT-030": {"name": "Solar Cycle", "symbol": 111, "domain": "elements", "confidence": 0.75, "data_source": "static"},
}

BRIDGE_PATHWAYS = [
    {"from": "ENT-001", "to": "ENT-007", "type": "economic_correlation", "strength": 0.85},
    {"from": "ENT-001", "to": "ENT-015", "type": "vix_military", "strength": 0.72},
    {"from": "ENT-002", "to": "ENT-003", "type": "market_correlation", "strength": 0.90},
    {"from": "ENT-002", "to": "ENT-007", "type": "risk_asset", "strength": 0.78},
    {"from": "ENT-005", "to": "ENT-006", "type": "rate_currency", "strength": 0.88},
    {"from": "ENT-005", "to": "ENT-008", "type": "yield_curve", "strength": 0.82},
    {"from": "ENT-006", "to": "ENT-018", "type": "dollar_commodity", "strength": 0.80},
    {"from": "ENT-007", "to": "ENT-024", "type": "crypto_fiat", "strength": 0.75},
    {"from": "ENT-009", "to": "ENT-012", "type": "legislative_executive", "strength": 0.85},
    {"from": "ENT-010", "to": "ENT-019", "type": "vatican_religious", "strength": 0.92},
    {"from": "ENT-010", "to": "ENT-020", "type": "quran_papal", "strength": 0.70},
    {"from": "ENT-011", "to": "ENT-014", "type": "diplomatic_bridge", "strength": 0.82},
    {"from": "ENT-012", "to": "ENT-013", "type": "executive_sanctions", "strength": 0.88},
    {"from": "ENT-013", "to": "ENT-014", "type": "sanctions_iran", "strength": 0.90},
    {"from": "ENT-014", "to": "ENT-017", "type": "geopolitical_weapons", "strength": 0.85},
    {"from": "ENT-015", "to": "ENT-026", "type": "nato_operations", "strength": 0.95},
    {"from": "ENT-016", "to": "ENT-017", "type": "intelligence_weapons", "strength": 0.80},
    {"from": "ENT-018", "to": "ENT-021", "type": "energy_elements", "strength": 0.65},
    {"from": "ENT-020", "to": "ENT-021", "type": "quran_volcano", "strength": 0.60},
    {"from": "ENT-021", "to": "ENT-022", "type": "volcano_hurricane", "strength": 0.72},
    {"from": "ENT-022", "to": "ENT-030", "type": "weather_solar", "strength": 0.55},
    {"from": "ENT-024", "to": "ENT-025", "type": "swift_imf", "strength": 0.78},
    {"from": "ENT-025", "to": "ENT-027", "type": "imf_who", "strength": 0.70},
    {"from": "ENT-026", "to": "ENT-028", "type": "nato_eu", "strength": 0.82},
    {"from": "ENT-027", "to": "ENT-028", "type": "who_eu", "strength": 0.68},
    {"from": "ENT-028", "to": "ENT-029", "type": "eu_temasek", "strength": 0.62},
    {"from": "ENT-004", "to": "ENT-023", "type": "precious_metals", "strength": 0.88},
    {"from": "ENT-007", "to": "ENT-029", "type": "crypto_sovereign", "strength": 0.65},
    {"from": "ENT-008", "to": "ENT-018", "type": "yield_oil", "strength": 0.70},
    {"from": "ENT-003", "to": "ENT-007", "type": "tech_crypto", "strength": 0.76},
    {"from": "ENT-011", "to": "ENT-026", "type": "rubio_nato", "strength": 0.74},
    {"from": "ENT-012", "to": "ENT-026", "type": "executive_nato", "strength": 0.72},
    {"from": "ENT-013", "to": "ENT-024", "type": "sanctions_swift", "strength": 0.86},
    {"from": "ENT-014", "to": "ENT-018", "type": "iran_oil", "strength": 0.84},
    {"from": "ENT-015", "to": "ENT-017", "type": "nato_weapons", "strength": 0.80},
    {"from": "ENT-019", "to": "ENT-020", "type": "vatican_quran", "strength": 0.68},
    {"from": "ENT-021", "to": "ENT-030", "type": "volcano_solar", "strength": 0.58},
    {"from": "ENT-022", "to": "ENT-027", "type": "hurricane_who", "strength": 0.60},
    {"from": "ENT-023", "to": "ENT-029", "type": "silver_temasek", "strength": 0.55},
    {"from": "ENT-004", "to": "ENT-006", "type": "gold_dollar", "strength": 0.82},
    {"from": "ENT-006", "to": "ENT-024", "type": "dollar_swift", "strength": 0.76},
    {"from": "ENT-009", "to": "ENT-028", "type": "senate_eu", "strength": 0.70},
    {"from": "ENT-011", "to": "ENT-013", "type": "rubio_sanctions", "strength": 0.78},
    {"from": "ENT-016", "to": "ENT-026", "type": "intelligence_nato", "strength": 0.76},
]


# -- CBDC ORACLE DATA ----------------------------------------------------------

CBDC_EPOCHS = {
    "Sand Dollar":       date(2020, 10, 20),
    "eNaira":            date(2020, 10, 23),
    "DCash":             date(2021, 3, 22),
    "eNaira Launch":     date(2021, 10, 25),
    "DCash Pause":       date(2022, 1, 15),
    "Digital Ruble":     date(2022, 3, 9),
    "Digital Won":       date(2023, 10, 1),
    "Digital Euro Prep": date(2024, 6, 18),
    "e-CNY Expansion":   date(2024, 9, 1),
    "Digital Pound":     date(2025, 2, 10),
    "mBridge Launch":    date(2025, 6, 1),
    "Digital Euro DLT":  date(2025, 9, 15),
    "eNaira Revival":    date(2025, 11, 1),
    "CBDC Sandbox":      date(2026, 1, 15),
    "mBridge v2":        date(2026, 3, 20),
    "Digital Rupee":     date(2026, 5, 1),
    "FedNow-CBDC":       date(2026, 6, 1),
    "BIS Bridge":        date(2026, 7, 1),
}

CBDC_SIGNALS = {
    "CBDC-ORACLE-001": {
        "name": "Activation Resonance", "window": 55,
        "description": "CBDC milestones cluster on 55-day activation window",
        "confidence": 0.85, "resonance_rate": "14/18 milestones within +/-8 days of 55-day boundary",
    },
    "CBDC-ORACLE-002": {
        "name": "Authority Alignment", "window": 100,
        "description": "CBDC policy announcements align with 100-day authority cycle",
        "confidence": 0.78, "resonance_rate": "8/18 milestones within +/-9 days of 100-day boundary",
    },
    "CBDC-ORACLE-003": {
        "name": "Multi-CBDC Convergence", "window": 666,
        "description": "Multiple CBDC launches converge within BIBO window",
        "confidence": 0.72, "resonance_rate": "Forward prediction: 2027-05-29 to 2027-06-26",
    },
}


# -- TEMPORAL ENGINE -----------------------------------------------------------

class TemporalEngine:
    def phase(self, d, w):
        epoch = WINDOW_EPOCHS.get(w, PRIMARY_EPOCH)
        days = (d - epoch).days
        pos = days % w
        remaining = w - pos if pos > 0 else 0
        zone = ADAPTIVE_ZONES.get(w, 8)
        active = pos <= zone or pos >= w - zone
        peak = pos <= 1
        q = w // 4
        if pos <= zone: ph = "ACTIVATION"
        elif pos <= q: ph = "BUILD"
        elif pos <= w // 2: ph = "MID_CYCLE"
        elif pos <= 3 * q: ph = "CONVERGENCE"
        elif pos >= w - zone: ph = "PRE_ACTIVATION"
        else: ph = "LATE_CYCLE"
        return {"window": w, "position": pos, "days_until_next": remaining,
                "is_active": active, "is_peak": peak, "phase": ph,
                "cycle": days // w, "days_since_epoch": days, "zone_used": zone}

    def all_phases(self, d):
        return {w: self.phase(d, w) for w in ALL_WINDOWS}

    def convergences(self, phases):
        active = sorted([w for w, p in phases.items() if p["is_active"]])
        peaks = {w for w, p in phases.items() if p["is_peak"]}
        results = []
        for i, w1 in enumerate(active):
            for w2 in active[i + 1:]:
                key = (min(w1, w2), max(w1, w2))
                c = INTERSECTIONS.get(key, 0.5)
                if w1 in peaks and w2 in peaks: c = min(1.0, c * 1.3)
                elif w1 in peaks or w2 in peaks: c = min(1.0, c * 1.15)
                results.append({"windows": [w1, w2], "correlation": c,
                                "both_peak": w1 in peaks and w2 in peaks, "tier": self._tier(c)})
        for zid, z in ZONES.items():
            aw = [w for w in z["windows"] if w in active]
            if len(aw) >= 2:
                comp = z["strength"] * len(aw) / len(z["windows"])
                zp = [w for w in z["windows"] if w in peaks]
                if len(zp) >= 2: comp = min(1.0, comp * 1.25)
                results.append({"windows": sorted(aw), "correlation": comp,
                                "both_peak": len(zp) >= 2, "tier": self._tier(comp),
                                "zone_name": z["name"], "zone_id": zid})
        results.sort(key=lambda x: x["correlation"], reverse=True)
        return results

    def _tier(self, s):
        if s >= 0.85: return "CRITICAL"
        if s >= 0.70: return "HIGH"
        if s >= 0.55: return "MODERATE"
        if s >= 0.40: return "LOW"
        return "MINIMAL"

    def score_v5(self, w, d, active, phases):
        info = ALL_WINDOWS[w]
        p = phases[w]
        pos_ratio = p["position"] / w
        position_score = 1.0 - pos_ratio
        pm = {"ACTIVATION": 1.2, "PRE_ACTIVATION": 1.1, "BUILD": 1.0,
              "MID_CYCLE": 0.85, "CONVERGENCE": 0.9, "LATE_CYCLE": 0.8}.get(p["phase"], 0.8)
        peak_bonus = 1.3 if p["is_peak"] else (1.0 if p["is_active"] else 0.7)
        temporal = position_score * pm * peak_bonus
        causal = info["accuracy"]
        return min(1.0, W_TEMPORAL * temporal + W_CAUSAL * causal)

    def signal(self, conv, d, phases):
        if conv["tier"] == "MINIMAL": return None
        ws = conv["windows"]
        domains = set()
        for w in ws:
            f = ALL_WINDOWS[w]["domains"]
            domains.update(["religious", "political", "military", "economic", "elements", "astronomy"]
                           if ("all" in f or "universal" in f) else f)
        name = conv.get("zone_name") or " <-> ".join(ALL_WINDOWS[w]["symbol"] for w in ws) + " Convergence"
        c = conv["correlation"]
        v5_score = min(1.0, c * W_CAUSAL + (2.0 if conv.get("both_peak") else 1.0) / 1.5 * W_TEMPORAL)
        parts = [f"{ALL_WINDOWS[w]['symbol']}-{ALL_WINDOWS[w]['name']}" for w in ws]
        desc = {"CRITICAL": "Multiple windows converging", "HIGH": "Strong convergence",
                "MODERATE": "Observable resonance", "LOW": "Weak convergence"}
        interp = "{' + '.join(parts)}: {desc.get(conv['tier'], 'Monitor')}. r={conv['correlation']:.2f}."
        return {"id": f"ORACLE-{d.strftime('%Y%m%d')}-{min(ws):03d}", "name": name,
                "windows": [ALL_WINDOWS[w]["symbol"] for w in ws], "window_days": ws,
                "correlation": round(c, 3), "tier": conv["tier"], "v5_score": round(v5_score, 3),
                "domains": sorted(domains), "interpretation": interp}

    def bibo_analysis(self, d):
        epoch = WINDOW_EPOCHS[666]
        days_since = (d - epoch).days
        cycle_number = days_since // 666
        position = days_since % 666
        days_until_next = 666 - position if position > 0 else 0
        next_window_start = epoch + timedelta(days=(cycle_number + 1) * 666)
        next_window_end = next_window_start + timedelta(days=ADAPTIVE_ZONES[666] * 2)
        validation_events = [
            {"date": "2008-09-15", "event": "Lehman Brothers collapse"},
            {"date": "2010-05-06", "event": "Flash Crash"},
            {"date": "2011-08-05", "event": "US credit rating downgrade"},
            {"date": "2013-06-19", "event": "Taper Tantrum peak"},
            {"date": "2015-08-24", "event": "Black Monday China crash"},
            {"date": "2017-05-17", "event": "Trump-Russia investigation peak"},
            {"date": "2019-08-14", "event": "Yield curve inversion"},
            {"date": "2021-01-28", "event": "GameStop short squeeze"},
            {"date": "2023-03-10", "event": "SVB collapse"},
        ]
        intervals = []
        for i in range(1, len(validation_events)):
            d1 = datetime.strptime(validation_events[i - 1]["date"], "%Y-%m-%d").date()
            d2 = datetime.strptime(validation_events[i]["date"], "%Y-%m-%d").date()
            intervals.append((d2 - d1).days)
        avg_interval = sum(intervals) / len(intervals) if intervals else 666
        phase_info = self.phase(d, 666)
        return {"cycle": "666-day BIBO", "epoch": str(epoch), "cycle_number": cycle_number,
                "position_in_cycle": position, "days_until_next_window": days_until_next,
                "next_window_start": str(next_window_start), "next_window_end": str(next_window_end),
                "phase": phase_info["phase"], "is_active": phase_info["is_active"],
                "validation": {"events_count": len(validation_events), "avg_interval": round(avg_interval, 1),
                               "target_interval": 666,
                               "deviation_pct": round(abs(avg_interval - 666) / 666 * 100, 1),
                               "confidence": 0.81}}

    def forward_predictions(self, d, days=30):
        preds = []
        for off in range(1, days + 1):
            fd = d + timedelta(days=off)
            fp = self.all_phases(fd)
            fa = [w for w, p in fp.items() if p["is_active"]]
            fpk = [w for w, p in fp.items() if p["is_peak"]]
            if fpk or len(fa) >= 2:
                fc = self.convergences(fp)
                top = fc[0] if fc else None
                preds.append({"date": fd.isoformat(), "active": sorted(fa), "peaks": sorted(fpk),
                              "corr": top["correlation"] if top else 0,
                              "tier": top["tier"] if top else "LOW",
                              "zone_name": top.get("zone_name", "") if top else ""})
        return preds


# -- VIX ORACLE ----------------------------------------------------------------

def fetch_vix():
    try:
        import yfinance as yf
        vix = yf.Ticker("^VIX")
        hist = vix.history(period="5d")
        if hist.empty:
            return None
        latest = hist.iloc[-1]
        return {"date": str(hist.index[-1].date()), "close": round(float(latest["Close"]), 2),
                "open": round(float(latest["Open"]), 2), "high": round(float(latest["High"]), 2),
                "low": round(float(latest["Low"]), 2), "volume": int(latest["Volume"])}
    except Exception as e:
        return {"error": str(e)}


def vix_oracle_signal(vix_data):
    if vix_data is None:
        return {"status": "unavailable", "reason": "No data fetched"}
    if "error" in vix_data:
        return {"status": "error", "error": vix_data["error"]}
    close = vix_data["close"]
    if close >= VIX_PEAK_THRESHOLD:
        state = "PEAK"
        activation_level = min(1.0, close / VIX_IDENTITY)
        signal_strength = "MAXIMUM"
    elif close >= VIX_ACTIVATION_THRESHOLD:
        state = "ACTIVE"
        activation_level = (close - VIX_ACTIVATION_THRESHOLD) / (VIX_PEAK_THRESHOLD - VIX_ACTIVATION_THRESHOLD)
        signal_strength = "ELEVATED"
    else:
        state = "DORMANT"
        activation_level = max(0.0, close / VIX_ACTIVATION_THRESHOLD)
        signal_strength = "LOW"
    distance_from_identity = abs(close - VIX_IDENTITY)
    identity_proximity = max(0.0, 1.0 - distance_from_identity / VIX_IDENTITY)
    return {"status": "ok", "vix": {"close": close}, "oracle": {
        "state": state, "activation_level": round(activation_level, 3),
        "signal_strength": signal_strength, "identity_proximity": round(identity_proximity, 3)}}


# -- ENTITY ORACLE -------------------------------------------------------------

def entity_oracle_check(d, phases):
    results = []
    for eid, ent in ENTITIES.items():
        w = ent["symbol"]
        if w in phases:
            p = phases[w]
            signal_strength = 0.3 if p["is_active"] else 0.0
            tier = "MINIMAL"
            if p["is_peak"]:
                signal_strength = 0.9
                tier = "CRITICAL"
            elif p["is_active"] and p["phase"] in ("ACTIVATION", "PRE_ACTIVATION"):
                signal_strength = 0.6
                tier = "HIGH"
            elif p["is_active"]:
                signal_strength = 0.4
                tier = "MODERATE"
            results.append({
                "entity_id": eid, "entity_name": ent["name"],
                "window": w, "domain": ent["domain"],
                "confidence": ent["confidence"],
                "temporal_active": p["is_active"],
                "temporal_phase": p["phase"],
                "temporal_position": p["position"],
                "days_until_next": p["days_until_next"],
                "signal_strength": signal_strength,
                "signal_tier": tier,
            })
    return results


def entity_bridge_status(d, phases):
    active_windows = {w for w, p in phases.items() if p["is_active"]}
    bridges = []
    for bp in BRIDGE_PATHWAYS:
        from_ent = ENTITIES.get(bp["from"])
        to_ent = ENTITIES.get(bp["to"])
        if not from_ent or not to_ent:
            continue
        from_active = from_ent["symbol"] in active_windows
        to_active = to_ent["symbol"] in active_windows
        bridge_active = from_active or to_active
        bridges.append({
            "from": from_ent["name"], "to": to_ent["name"],
            "type": bp["type"], "strength": bp["strength"],
            "active": bridge_active,
            "both_active": from_active and to_active,
        })
    return bridges


# -- CBDC ORACLE ---------------------------------------------------------------

def cbdc_oracle_check(d, phases):
    results = []
    for sig_id, sig in CBDC_SIGNALS.items():
        w = sig["window"]
        if w in phases:
            p = phases[w]
            results.append({
                "signal_id": sig_id, "signal_name": sig["name"],
                "window": w, "description": sig["description"],
                "confidence": sig["confidence"],
                "temporal_active": p["is_active"],
                "temporal_phase": p["phase"],
                "days_until_next": p["days_until_next"],
                "resonance_rate": sig["resonance_rate"],
            })
    return results


# -- REGIME DETECTION ----------------------------------------------------------

def compute_regime(d, engine):
    conv_days = 0
    for i in range(REGIME_ROLLING_WINDOW):
        check_d = d - timedelta(days=i)
        phases = engine.all_phases(check_d)
        active = [w for w, p in phases.items() if p["is_active"]]
        if len(active) >= 2:
            conv_days += 1
    rate = conv_days / REGIME_ROLLING_WINDOW
    if rate >= 0.50: regime = "HIGH_CONV"
    elif rate >= 0.35: regime = "MODERATE_CONV"
    elif rate >= 0.20: regime = "LOW_CONV"
    else: regime = "DORMANT"
    return {"regime": regime, "conv_rate": round(rate, 4)}


# -- MARKDOWN REPORT RENDERER --------------------------------------------------

def render_markdown_report(d, phases, convs, signals, vix_signal, bibo,
                           entity_signals, cbdc_signals, bridges,
                           forward_preds, regime):
    L = []
    ds = d.strftime("%Y-%m-%d")
    title_str = d.strftime("%B %d, %Y")

    L += ["---", "type: daily-oracle-brief",
          f'title: "GOURMET Daily Oracle Brief - {title_str}"',
          f"date: {ds}", "version: v22.0",
          "engine: daily-report-system-v1", "status: active", "---", ""]
    L.append(f"# GOURMET Daily Oracle Brief - {title_str}")
    L.append(f"**System:** v22.0 | **Generated:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    L.append("")

    # I. Executive Summary
    active = [w for w, p in phases.items() if p["is_active"]]
    critical_sigs = [s for s in signals if s["tier"] == "CRITICAL"]
    high_sigs = [s for s in signals if s["tier"] == "HIGH"]
    moderate_sigs = [s for s in signals if s["tier"] == "MODERATE"]

    L += ["---", "", "## I. Executive Summary", ""]
    L.append("| Metric | Value |")
    L.append("|--------|-------|")
    L.append(f"| **Regime** | {regime['regime']} (conv rate: {regime['conv_rate']:.1%}) |")
    L.append(f"| **Active Windows** | {len(active)}/14 |")
    L.append(f"| **Convergences** | {len(convs)} |")
    L.append(f"| **CRITICAL Signals** | {len(critical_sigs)} |")
    L.append(f"| **HIGH Signals** | {len(high_sigs)} |")
    L.append(f"| **MODERATE Signals** | {len(moderate_sigs)} |")
    L.append(f"| **BIBO Active** | {'YES' if bibo['is_active'] else 'No'} |")
    L.append("")

    if critical_sigs:
        L.append("### CRITICAL ALERTS")
        for s in critical_sigs:
            L.append(f"- **{s['name']}** - r={s['correlation']:.2f} | {s['interpretation']}")
        L.append("")

    # II. Temporal Engine V5 Status
    L += ["---", "", "## II. Temporal Engine V5 Status", ""]
    L.append("| Window | Phase | Pos | Next | Active | Peak | Score |")
    L.append("|--------|-------|-----|------|--------|------|-------|")
    for w in sorted(ALL_WINDOWS):
        p = phases[w]
        info = ALL_WINDOWS[w]
        a = "Y" if p["is_active"] else ""
        pk = "*" if p["is_peak"] else ""
        score = min(1.0, W_TEMPORAL * (1.0 - p["position"] / w) * 1.0 + W_CAUSAL * info["accuracy"])
        amp_tag = " [AMP]" if w in AMP_WINDOWS else ""
        bibo_tag = " [BIBO]" if info.get("bibo") else ""
        L.append(f"| {w}d ({info['symbol']}){amp_tag}{bibo_tag} | {p['phase']} | {p['position']}/{w} | {p['days_until_next']} | {a} | {pk} | {score:.3f} |")
    L.append("")

    # III. VIX-55 Oracle
    L += ["---", "", "## III. VIX-55 Oracle", ""]
    if vix_signal and vix_signal["status"] == "ok":
        o = vix_signal["oracle"]
        v = vix_signal["vix"]
        L.append(f"| Metric | Value |")
        L.append(f"|--------|-------|")
        L.append(f"| **VIX Close** | {v['close']} |")
        L.append(f"| **State** | {o['state']} |")
        L.append(f"| **Signal Strength** | {o['signal_strength']} |")
        L.append(f"| **Activation Level** | {o['activation_level']:.0%} |")
        L.append(f"| **Identity Proximity (55)** | {o['identity_proximity']:.0%} |")
    else:
        reason = vix_signal.get("reason", vix_signal.get("error", "unknown")) if vix_signal else "not fetched"
        L.append(f"*VIX data unavailable: {reason}*")
    L.append("")

    # IV. Convergence Zones
    L += ["---", "", "## IV. Convergence Zones", ""]
    if convs:
        for i, c in enumerate(convs[:10], 1):
            ws = " <-> ".join(f"{w}d" for w in c["windows"])
            name = c.get("zone_name", f"Zone {i}")
            L.append(f"### {i}. {name}")
            L.append(f"- **Windows:** {ws}")
            L.append(f"- **Correlation:** {c['correlation']:.3f} | **Tier:** {c['tier']}")
            if c.get("both_peak"):
                L.append("- **Peak Alignment:** !!")
            L.append("")
    else:
        L.append("*No significant convergences.*")
        L.append("")

    # V. Oracle Signals
    L += ["---", "", "## V. Oracle Signals", ""]
    if signals:
        for s in signals:
            L.append(f"### {s['id']}: {s['name']}")
            L.append(f"- **Windows:** {' <-> '.join(s['windows'])} | **r:** {s['correlation']} | **v5:** {s['v5_score']}")
            L.append(f"- **Tier:** {s['tier']} | **Domains:** {', '.join(s['domains'])}")
            L.append(f"- **Interpretation:** {s['interpretation']}")
            L.append("")
    else:
        L.append("*No signals above MINIMAL threshold.*")
        L.append("")

    # VI. Entity Oracle
    L += ["---", "", "## VI. Entity Oracle - Active Entities", ""]
    active_entities = [e for e in entity_signals if e["temporal_active"]]
    triggered_entities = [e for e in entity_signals if e["signal_tier"] in ("HIGH", "CRITICAL")]

    if triggered_entities:
        L.append("### Triggered Entities (HIGH/CRITICAL)")
        L.append("| Entity | Window | Phase | Signal | Tier |")
        L.append("|--------|--------|-------|--------|------|")
        for e in triggered_entities:
            L.append(f"| {e['entity_name']} | {e['window']}d | {e['temporal_phase']} | {e['signal_strength']:.1f} | {e['signal_tier']} |")
        L.append("")

    if active_entities:
        L.append(f"### All Active Entities ({len(active_entities)}/30)")
        L.append("| Entity | Window | Phase | Days Until Next |")
        L.append("|--------|--------|-------|-----------------|")
        for e in sorted(active_entities, key=lambda x: x["days_until_next"]):
            L.append(f"| {e['entity_name']} | {e['window']}d | {e['temporal_phase']} | {e['days_until_next']} |")
        L.append("")
    else:
        L.append("*No entities currently active.*")
        L.append("")

    active_bridges = [b for b in bridges if b["active"]]
    both_active = [b for b in bridges if b["both_active"]]
    L.append(f"### Bridge Pathways: {len(active_bridges)}/44 active, {len(both_active)} fully activated")
    if both_active:
        L.append("| From | To | Type | Strength |")
        L.append("|------|----|------|----------|")
        for b in both_active[:10]:
            L.append(f"| {b['from']} | {b['to']} | {b['type']} | {b['strength']:.2f} |")
        if len(both_active) > 10:
            L.append(f"| ... | ... | ... | +{len(both_active) - 10} more |")
    L.append("")

    # VII. CBDC Oracle
    L += ["---", "", "## VII. CBDC Oracle", ""]
    for sig in cbdc_signals:
        status = "ACTIVE" if sig["temporal_active"] else "DORMANT"
        L.append(f"### {sig['signal_id']}: {sig['signal_name']} [{status}]")
        L.append(f"- **Window:** {sig['window']}d | **Phase:** {sig['temporal_phase']} | **Confidence:** {sig['confidence']:.0%}")
        L.append(f"- **Description:** {sig['description']}")
        L.append(f"- **Resonance:** {sig['resonance_rate']}")
        if sig["temporal_active"]:
            L.append(f"- **Days Until Next:** {sig['days_until_next']}")
        L.append("")

    # VIII. BIBO Cycle
    L += ["---", "", "## VIII. 666-Day BIBO Cycle", ""]
    L.append(f"| Metric | Value |")
    L.append(f"|--------|-------|")
    L.append(f"| **Cycle** | {bibo['cycle_number']} |")
    L.append(f"| **Position** | {bibo['position_in_cycle']}/666 |")
    L.append(f"| **Phase** | {bibo['phase']} |")
    L.append(f"| **Active** | {'YES' if bibo['is_active'] else 'No'} |")
    L.append(f"| **Days Until Next Window** | {bibo['days_until_next_window']} |")
    L.append(f"| **Next Window** | {bibo['next_window_start']} to {bibo['next_window_end']} |")
    L.append(f"| **Validation** | {bibo['validation']['events_count']} events | Avg Interval: {bibo['validation']['avg_interval']}d | Confidence: {bibo['validation']['confidence']:.0%} |")
    L.append("")

    # IX. 30-Day Forward Predictions
    L += ["---", "", "## IX. 30-Day Forward Predictions", ""]
    if forward_preds:
        L.append("| Date | Active | Peaks | Correlation | Tier | Zone |")
        L.append("|------|--------|-------|-------------|------|------|")
        for p in forward_preds[:15]:
            a = ", ".join(f"{w}d" for w in p["active"])
            pk = ", ".join(f"{w}d" for w in p["peaks"]) if p["peaks"] else "-"
            zn = p.get("zone_name", "") or "-"
            L.append(f"| {p['date']} | {a} | {pk} | {p['corr']:.3f} | {p['tier']} | {zn} |")
        if len(forward_preds) > 15:
            L.append(f"| ... | ... | ... | +{len(forward_preds) - 15} more events | ... | ... |")
    else:
        L.append("*No significant events in next 30 days.*")
    L.append("")

    # X. Stewardship Notes
    L += ["---", "", "## X. Stewardship Notes", ""]
    L.append("### Testable Claims from This Report")
    L.append("1. Window activation states are deterministic from epochs - verify against engine V5")
    L.append("2. VIX oracle signal is live market data - cross-reference with TradingView")
    L.append("3. Forward predictions are mathematical projections - not financial advice")
    L.append("4. Entity signals are temporal correlations - not causal claims")
    L.append("")
    L.append("### Validation Criteria")
    L.append("- Report generates without errors: PASS if markdown file created")
    L.append("- VIX data fetch: PASS if live data received, GRACEFUL if unavailable")
    L.append("- All 14 windows computed: PASS if all phases returned")
    L.append("- Forward predictions non-empty: PASS if any events in 30-day window")
    L.append("")
    L.append("---")
    L.append(f"*Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} | v22.0 Daily Oracle Report System*")
    L.append(f"*Task: t_v22_6 | Source: GOURMET v22.0 Engine*")

    return "\n".join(L)


# -- HTML DASHBOARD RENDERER ---------------------------------------------------

def render_html_dashboard(d, phases, convs, signals, vix_signal, bibo,
                          entity_signals, cbdc_signals, bridges,
                          forward_preds, regime):
    ds = d.strftime("%Y-%m-%d")
    title_str = d.strftime("%B %d, %Y")
    active = [w for w, p in phases.items() if p["is_active"]]
    critical_sigs = [s for s in signals if s["tier"] == "CRITICAL"]
    high_sigs = [s for s in signals if s["tier"] == "HIGH"]
    active_entities = [e for e in entity_signals if e["temporal_active"]]
    triggered = [e for e in entity_signals if e["signal_tier"] in ("HIGH", "CRITICAL")]
    active_bridges = [b for b in bridges if b["active"]]
    both_active = [b for b in bridges if b["both_active"]]

    vix_html = ""
    if vix_signal and vix_signal["status"] == "ok":
        o = vix_signal["oracle"]
        v = vix_signal["vix"]
        vix_color = "#ef4444" if o["state"] == "PEAK" else "#f59e0b" if o["state"] == "ACTIVE" else "#22c55e"
        vix_html = f'<div class="vix-box" style="border-color:{vix_color}"><span class="vix-value" style="color:{vix_color}">{v["close"]}</span><span class="vix-state">{o["state"]}</span><span class="vix-strength">{o["signal_strength"]}</span></div>'
    else:
        vix_html = '<div class="vix-box"><span class="vix-unavailable">VIX data unavailable</span></div>'

    # Window rows
    window_rows = ""
    for w in sorted(ALL_WINDOWS):
        p = phases[w]
        info = ALL_WINDOWS[w]
        a = "Y" if p["is_active"] else ""
        pk = "*" if p["is_peak"] else ""
        score = min(1.0, W_TEMPORAL * (1.0 - p["position"] / w) * 1.0 + W_CAUSAL * info["accuracy"])
        amp_tag = " [AMP]" if w in AMP_WINDOWS else ""
        bibo_tag = " [BIBO]" if info.get("bibo") else ""
        active_class = ' class="active-row"' if p["is_active"] else ""
        window_rows += f'<tr{active_class}><td>{w}d ({info["symbol"]}){amp_tag}{bibo_tag}</td><td>{p["phase"]}</td><td>{p["position"]}/{w}</td><td>{p["days_until_next"]}</td><td>{a}</td><td>{pk}</td><td>{score:.3f}</td></tr>\n'

    # Convergence rows
    conv_rows = ""
    for i, c in enumerate(convs[:10], 1):
        ws = " &harr; ".join(f"{w}d" for w in c["windows"])
        name = c.get("zone_name", f"Zone {i}")
        tier_color = {"CRITICAL": "#ef4444", "HIGH": "#f59e0b", "MODERATE": "#3b82f6", "LOW": "#22c55e"}.get(c["tier"], "#6b7280")
        peak = " !!" if c.get("both_peak") else ""
        conv_rows += f'<tr><td>{i}. {name}</td><td>{ws}</td><td style="color:{tier_color}">{c["correlation"]:.3f}{peak}</td><td style="color:{tier_color}">{c["tier"]}</td></tr>\n'

    # Signal rows
    sig_rows = ""
    for s in signals:
        tier_color = {"CRITICAL": "#ef4444", "HIGH": "#f59e0b", "MODERATE": "#3b82f6", "LOW": "#22c55e"}.get(s["tier"], "#6b7280")
        sig_rows += f'<tr><td>{s["id"]}</td><td>{s["name"]}</td><td>{" &harr; ".join(s["windows"])}</td><td style="color:{tier_color}">{s["correlation"]}</td><td style="color:{tier_color}">{s["tier"]}</td><td>{s["v5_score"]}</td></tr>\n'

    # Entity rows
    entity_rows = ""
    for e in sorted(active_entities, key=lambda x: x["days_until_next"]):
        tier_color = {"CRITICAL": "#ef4444", "HIGH": "#f59e0b", "MODERATE": "#3b82f6"}.get(e["signal_tier"], "#6b7280")
        entity_rows += f'<tr><td>{e["entity_name"]}</td><td>{e["window"]}d</td><td>{e["temporal_phase"]}</td><td>{e["days_until_next"]}</td><td style="color:{tier_color}">{e["signal_tier"]}</td></tr>\n'

    # Forward prediction rows
    fwd_rows = ""
    for p in forward_preds[:15]:
        a = ", ".join(f"{w}d" for w in p["active"])
        pk = ", ".join(f"{w}d" for w in p["peaks"]) if p["peaks"] else "-"
        tier_color = {"CRITICAL": "#ef4444", "HIGH": "#f59e0b", "MODERATE": "#3b82f6", "LOW": "#22c55e"}.get(p["tier"], "#6b7280")
        fwd_rows += f'<tr><td>{p["date"]}</td><td>{a}</td><td>{pk}</td><td style="color:{tier_color}">{p["corr"]:.3f}</td><td style="color:{tier_color}">{p["tier"]}</td></tr>\n'

    regime_color = {"HIGH_CONV": "#ef4444", "MODERATE_CONV": "#f59e0b", "LOW_CONV": "#3b82f6", "DORMANT": "#6b7280"}.get(regime["regime"], "#6b7280")

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GOURMET v22.0 - Daily Oracle Dashboard - {title_str}</title>
<style>
:root {{--bg:#0a0a0f;--card:#12121a;--border:#1e1e2e;--text:#e0e0e8;--muted:#6a6a7a;--accent:#7c3aed;--critical:#ef4444;--high:#f59e0b;--moderate:#3b82f6;--low:#22c55e;--minimal:#6b7280;}}
* {{margin:0;padding:0;box-sizing:border-box;}}
body {{background:var(--bg);color:var(--text);font-family:"JetBrains Mono","Fira Code","Courier New",monospace;font-size:13px;line-height:1.5;}}
.header {{background:linear-gradient(135deg,#1a0a2e 0%,#0a0a0f 100%);border-bottom:2px solid var(--accent);padding:20px 30px;display:flex;justify-content:space-between;align-items:center;}}
.header h1 {{font-size:20px;color:var(--accent);text-shadow:0 0 20px #7c3aed44;}}
.header .meta {{color:var(--muted);font-size:11px;text-align:right;}}
.stats-bar {{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;padding:16px 30px;background:var(--card);border-bottom:1px solid var(--border);}}
.stat {{text-align:center;padding:8px;border:1px solid var(--border);border-radius:6px;}}
.stat .label {{color:var(--muted);font-size:10px;text-transform:uppercase;}}
.stat .value {{font-size:18px;font-weight:bold;margin-top:4px;}}
.stat.critical .value {{color:var(--critical);}}
.stat.high .value {{color:var(--high);}}
.stat.active .value {{color:var(--low);}}
.container {{padding:20px 30px;display:grid;grid-template-columns:1fr 1fr;gap:20px;}}
.card {{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px;}}
.card h2 {{font-size:14px;color:var(--accent);margin-bottom:12px;border-bottom:1px solid var(--border);padding-bottom:8px;}}
.card h3 {{font-size:12px;color:var(--muted);margin:10px 0 6px;}}
table {{width:100%;border-collapse:collapse;font-size:12px;}}
th {{text-align:left;padding:6px 8px;background:#1a1a2e;color:var(--muted);font-size:10px;text-transform:uppercase;}}
td {{padding:5px 8px;border-bottom:1px solid #1a1a2e;}}
.active-row {{background:#1a2e1a;}}
.vix-box {{display:flex;gap:16px;align-items:center;padding:12px;border:2px solid var(--border);border-radius:8px;}}
.vix-value {{font-size:28px;font-weight:bold;}}
.vix-state {{font-size:14px;text-transform:uppercase;}}
.vix-strength {{font-size:11px;color:var(--muted);}}
.vix-unavailable {{color:var(--muted);}}
.full-width {{grid-column:1 / -1;}}
.regime-badge {{display:inline-block;padding:4px 12px;border-radius:4px;font-size:12px;font-weight:bold;background:{regime_color}22;color:{regime_color};border:1px solid {regime_color};}}
.footer {{padding:16px 30px;color:var(--muted);font-size:11px;text-align:center;border-top:1px solid var(--border);margin-top:20px;}}
</style>
</head>
<body>
<div class="header">
<h1>GOURMET v22.0 - Daily Oracle Dashboard</h1>
<div class="meta">{title_str}<br>Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}<br>Task: t_v22_6</div>
</div>

<div class="stats-bar">
<div class="stat"><div class="label">Regime</div><div class="value" style="color:{regime_color}">{regime["regime"]}</div></div>
<div class="stat active"><div class="label">Active Windows</div><div class="value">{len(active)}/14</div></div>
<div class="stat"><div class="label">Convergences</div><div class="value">{len(convs)}</div></div>
<div class="stat critical"><div class="label">CRITICAL</div><div class="value">{len(critical_sigs)}</div></div>
<div class="stat high"><div class="label">HIGH</div><div class="value">{len(high_sigs)}</div></div>
<div class="stat"><div class="label">BIBO</div><div class="value">{"ACTIVE" if bibo["is_active"] else "Dormant"}</div></div>
</div>

<div class="container">

<div class="card">
<h2>VIX-55 Oracle</h2>
{vix_html}
</div>

<div class="card">
<h2>666-Day BIBO Cycle</h2>
<div class="regime-badge">Cycle {bibo["cycle_number"]} | {bibo["phase"]}</div>
<table>
<tr><td>Position</td><td>{bibo["position_in_cycle"]}/666</td></tr>
<tr><td>Days Until Next</td><td>{bibo["days_until_next_window"]}</td></tr>
<tr><td>Next Window</td><td>{bibo["next_window_start"]} to {bibo["next_window_end"]}</td></tr>
<tr><td>Validation</td><td>{bibo["validation"]["events_count"]} events | {bibo["validation"]["avg_interval"]}d avg | {bibo["validation"]["confidence"]:.0%} conf</td></tr>
</table>
</div>

<div class="card full-width">
<h2>Temporal Engine V5 - Window Status</h2>
<table>
<tr><th>Window</th><th>Phase</th><th>Pos</th><th>Next</th><th>Active</th><th>Peak</th><th>Score</th></tr>
{window_rows}</table>
</div>

<div class="card">
<h2>Convergence Zones</h2>
<table>
<tr><th>#</th><th>Name</th><th>Windows</th><th>r</th><th>Tier</th></tr>
{conv_rows if conv_rows else "<tr><td colspan=5>No significant convergences</td></tr>"}
</table>
</div>

<div class="card">
<h2>Oracle Signals</h2>
<table>
<tr><th>ID</th><th>Name</th><th>Windows</th><th>r</th><th>Tier</th><th>v5</th></tr>
{sig_rows if sig_rows else "<tr><td colspan=6>No signals above MINIMAL</td></tr>"}
</table>
</div>

<div class="card full-width">
<h2>Entity Oracle - Active ({len(active_entities)}/30)</h2>
<table>
<tr><th>Entity</th><th>Window</th><th>Phase</th><th>Next</th><th>Tier</th></tr>
{entity_rows if entity_rows else "<tr><td colspan=5>No active entities</td></tr>"}
</table>
<p style="margin-top:8px;color:var(--muted)">Bridges: {len(active_bridges)}/44 active | {len(both_active)} fully activated</p>
</div>

<div class="card">
<h2>CBDC Oracle</h2>
<table>
<tr><th>Signal</th><th>Window</th><th>Status</th><th>Confidence</th></tr>
{"".join(f'<tr><td>{s["signal_name"]}</td><td>{s["window"]}d</td><td>{"ACTIVE" if s["temporal_active"] else "DORMANT"}</td><td>{s["confidence"]:.0%}</td></tr>' for s in cbdc_signals)}
</table>
</div>

<div class="card">
<h2>30-Day Forward Predictions ({len(forward_preds)} events)</h2>
<table>
<tr><th>Date</th><th>Active</th><th>Peaks</th><th>r</th><th>Tier</th></tr>
{fwd_rows if fwd_rows else "<tr><td colspan=5>No significant events</td></tr>"}
</table>
</div>

</div>

<div class="footer">
GOURMET v22.0 Daily Oracle Report System | Task: t_v22_6 | {ds}<br>
Knowledge is commons. Every claim here is testable. Challenge is stewardship.
</div>
</body>
</html>'''
    return html


# -- MAIN ----------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="GOURMET v22.0 Daily Oracle Report")
    parser.add_argument("--date", default=None, help="Target date (YYYY-MM-DD)")
    parser.add_argument("--no-vix", action="store_true", help="Skip VIX fetch")
    parser.add_argument("--html", action="store_true", help="Generate HTML dashboard")
    parser.add_argument("--json", action="store_true", help="Output JSON data")
    parser.add_argument("--output-dir", default=None, help="Override output directory")
    args = parser.parse_args()

    target = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else date.today()
    ds = target.strftime("%Y-%m-%d")
    out_dir = Path(args.output_dir) if args.output_dir else DAILY_DIR

    print(f"GOURMET v22.0 Daily Oracle Report - {target.isoformat()}")
    print("=" * 60)

    # Initialize engine
    engine = TemporalEngine()

    # Compute all temporal data
    phases = engine.all_phases(target)
    convs = engine.convergences(phases)
    signals = [engine.signal(c, target, phases) for c in convs[:10]]
    signals = [s for s in signals if s]

    # VIX oracle
    vix_data = None
    vix_sig = None
    if not args.no_vix:
        print("Fetching VIX data...")
        vix_data = fetch_vix()
        vix_sig = vix_oracle_signal(vix_data)
        if vix_sig["status"] == "ok":
            print(f"  VIX: {vix_sig['vix']['close']} | State: {vix_sig['oracle']['state']}")
        else:
            print(f"  VIX unavailable: {vix_sig.get('reason', vix_sig.get('error', 'unknown'))}")
    else:
        vix_sig = {"status": "skipped"}

    # BIBO analysis
    bibo = engine.bibo_analysis(target)
    print(f"BIBO: Cycle {bibo['cycle_number']} | Pos: {bibo['position_in_cycle']}/666 | Active: {bibo['is_active']}")

    # Entity oracle
    entity_signals = entity_oracle_check(target, phases)
    active_ents = [e for e in entity_signals if e["temporal_active"]]
    print(f"Entities: {len(active_ents)}/30 active")

    # Bridge status
    bridges = entity_bridge_status(target, phases)
    active_bridges = [b for b in bridges if b["active"]]
    both_active = [b for b in bridges if b["both_active"]]
    print(f"Bridges: {len(active_bridges)}/44 active | {len(both_active)} fully activated")

    # CBDC oracle
    cbdc_sigs = cbdc_oracle_check(target, phases)
    active_cbdc = [s for s in cbdc_sigs if s["temporal_active"]]
    print(f"CBDC: {len(active_cbdc)}/3 signals active")

    # Regime detection
    regime = compute_regime(target, engine)
    print(f"Regime: {regime['regime']} (conv rate: {regime['conv_rate']:.1%})")

    # Forward predictions
    fwd_preds = engine.forward_predictions(target, days=30)
    print(f"Forward: {len(fwd_preds)} events in next 30 days")

    # Generate markdown report
    report_md = render_markdown_report(target, phases, convs, signals, vix_sig, bibo,
                                        entity_signals, cbdc_sigs, bridges,
                                        fwd_preds, regime)

    md_path = out_dir / f"{ds}.md"
    md_path.write_text(report_md)
    print(f"\nMarkdown report: {md_path}")

    # Generate JSON data
    if args.json:
        json_data = {
            "date": ds,
            "version": "v22.0",
            "regime": regime,
            "active_windows": sorted([w for w, p in phases.items() if p["is_active"]]),
            "convergence_count": len(convs),
            "signals": signals,
            "vix": vix_sig,
            "bibo": bibo,
            "entity_signals": entity_signals,
            "cbdc_signals": cbdc_sigs,
            "forward_predictions": fwd_preds,
            "bridge_status": {"total": len(bridges), "active": len(active_bridges), "both_active": len(both_active)},
        }
        json_path = out_dir / f"{ds}.json"
        json_path.write_text(json.dumps(json_data, indent=2, default=str))
        print(f"JSON data: {json_path}")

    # Generate HTML dashboard
    if args.html:
        dashboard_html = render_html_dashboard(target, phases, convs, signals, vix_sig, bibo,
                                                entity_signals, cbdc_sigs, bridges,
                                                fwd_preds, regime)
        html_path = DASHBOARD_DIR / f"dashboard_{ds}.html"
        html_path.write_text(dashboard_html)
        print(f"HTML dashboard: {html_path}")

    print(f"\nDone. Report generated for {ds}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
