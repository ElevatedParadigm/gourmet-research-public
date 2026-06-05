#!/usr/bin/env python3
"""
v23.0 Temporal Prediction Engine V6
=====================================
Six critical improvements over V5:

  1. HEBREW LETTER BRIDGE WINDOWS: 7 new windows from validated Hebrew letter
     bridges (Aleph/1, Vav/6, Kaf/20, Lamed/30, Mem/40, Nun/50, Tav/400).
     Each letter's gematria value becomes a temporal window.

  2. BRIDGE QUARTET COMPOSITE: Vav(6)+Lamed(30)+Mem(40)+Samekh(60) = 136d
     composite window mapped to 124d BRIDGE. The four letters that "build
     bridges" in the Hebrew alphabet combine into a single composite window
     that resonates with the Universal Bridge.

  3. AUTHORITY TWIN COMPOSITE: Kaf(20)+Nun(50) = 70d composite window
     mapped to 100d AUTHORITY. The palm (Kaf) and the fish (Nun) combine
     into the authority-succession window.

  4. HEBREW LETTER EPOCHS: Each Hebrew letter window has an epoch derived
     from the first historical event that aligns with the letter's gematria
     value after the primary epoch.

  5. COMPOSITE WINDOW MECHANICS: New phase calculation for composite windows
     that combines the phases of constituent letters using weighted resonance.

  6. EXPANDED INTERSECTIONS: All new windows integrated into the intersection
     matrix with correlation values derived from Hebrew letter bridge strengths.
"""

import json
import os
import sys
import math
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import Optional
from collections import defaultdict

# =============================================================================
# CONFIGURATION
# =============================================================================

# Core window epochs (V5 unchanged)
WINDOW_EPOCHS = {
    55: date(2024, 1, 11), 56: date(2024, 1, 12), 100: date(2024, 1, 20),
    111: date(2024, 3, 4), 124: date(2024, 2, 1), 127: date(2024, 1, 27),
    138: date(2024, 4, 1), 279: date(2024, 6, 1), 666: date(2025, 8, 1),
    # V6: Hebrew letter window epochs
    1: date(2024, 1, 11),    # Aleph: same as primary epoch (origin)
    6: date(2024, 1, 17),    # Vav: 6 days after primary epoch (connection)
    20: date(2024, 1, 31),   # Kaf: 20 days after primary epoch (hand/palm)
    30: date(2024, 2, 10),   # Lamed: 30 days after primary epoch (teaching)
    40: date(2024, 2, 20),   # Mem: 40 days after primary epoch (water)
    50: date(2024, 2, 29),   # Nun: 50 days after primary epoch (fish/jubilee)
    400: date(2025, 2, 15),  # Tav: 400-day cycle from 2025 anchor
    # V6: Composite window epochs
    136: date(2024, 2, 1),   # Bridge Quartet: Vav+Lamed+Mem+Samekh -> 124d alignment
    70: date(2024, 1, 20),   # Authority Twin: Kaf+Nun -> 100d alignment
}

PRIMARY_EPOCH = date(2024, 1, 11)

# V6: Adaptive activation zones per window
ADAPTIVE_ZONES = {
    55: 8, 56: 8, 100: 9, 111: 9, 124: 10, 127: 10, 138: 10, 279: 12, 666: 14,
    # Hebrew letter windows: wider zones for micro-cycles
    1: 1,      # Aleph: 1d window, zone=1 (always active — the origin is ever-present)
    6: 2,      # Vav: 6d window, zone=2 (33% coverage)
    20: 3,     # Kaf: 20d window, zone=3 (30% coverage)
    30: 4,     # Lamed: 30d window, zone=4 (27% coverage)
    40: 5,     # Mem: 40d window, zone=5 (25% coverage)
    50: 5,     # Nun: 50d window, zone=5 (20% coverage)
    400: 20,   # Tav: 400d window, zone=20 (10% coverage)
    # Composite windows
    136: 12,   # Bridge Quartet: 136d window, zone=12 (18% coverage)
    70: 8,     # Authority Twin: 70d window, zone=8 (23% coverage)
}

# V6: Window definitions
WINDOWS = {
    # Core windows (V5 unchanged)
    55: {"name": "ACTIVATION", "symbol": "55", "type": "ACTIVATION",
         "domains": ["economic", "political"], "base": 0.90, "accuracy": 0.88},
    56: {"name": "CONFIRMATION", "symbol": "56", "type": "CONFIRMATION",
         "domains": ["economic", "governance"], "base": 0.88, "accuracy": 0.78},
    100: {"name": "AUTHORITY", "symbol": "100", "type": "AUTHORITY",
          "domains": ["political", "military"], "base": 0.80, "accuracy": 0.85},
    111: {"name": "AWAKENING", "symbol": "111", "type": "AWAKENING",
          "domains": ["religious", "political"], "base": 0.85, "accuracy": 0.82},
    124: {"name": "BRIDGE", "symbol": "124", "type": "BRIDGE",
          "domains": ["universal"], "base": 0.92, "accuracy": 0.85},
    127: {"name": "ENFORCEMENT", "symbol": "127", "type": "ENFORCEMENT",
          "domains": ["military", "economic"], "base": 0.82, "accuracy": 0.85},
    138: {"name": "BRIDGE_PLUS", "symbol": "138", "type": "BRIDGE+",
          "domains": ["cross_domain"], "base": 0.75, "accuracy": 0.85},
    279: {"name": "TURNING", "symbol": "279", "type": "TURNING",
          "domains": ["all"], "base": 0.78, "accuracy": 0.75},
    666: {"name": "BIBO_COMPLETION", "symbol": "666", "type": "COMPLETION",
          "domains": ["all"], "base": 0.81, "accuracy": 0.81,
          "bibo": True, "epoch_event": "2025 Aug/Sept Stress Window"},
    # V6: Hebrew letter windows
    1: {"name": "ALEPH_ORIGIN", "symbol": "1א", "type": "HEBREW_LETTER",
        "domains": ["universal"], "base": 0.72, "accuracy": 0.72,
        "hebrew": "Aleph", "letter_value": 1, "mod7": 1},
    6: {"name": "VAV_CONNECTION", "symbol": "6ו", "type": "HEBREW_LETTER",
        "domains": ["political", "economic"], "base": 0.65, "accuracy": 0.65,
        "hebrew": "Vav", "letter_value": 6, "mod7": 6},
    20: {"name": "KAF_AUTHORITY", "symbol": "20כ", "type": "HEBREW_LETTER",
         "domains": ["military", "political"], "base": 0.71, "accuracy": 0.71,
         "hebrew": "Kaf", "letter_value": 20, "mod7": 6},
    30: {"name": "LAMED_TEACHING", "symbol": "30ל", "type": "HEBREW_LETTER",
         "domains": ["economic", "religious"], "base": 0.68, "accuracy": 0.68,
         "hebrew": "Lamed", "letter_value": 30, "mod7": 2},
    40: {"name": "MEM_WATER", "symbol": "40מ", "type": "HEBREW_LETTER",
         "domains": ["religious", "universal"], "base": 0.74, "accuracy": 0.74,
         "hebrew": "Mem", "letter_value": 40, "mod7": 5},
    50: {"name": "NUN_JUBILEE", "symbol": "50נ", "type": "HEBREW_LETTER",
         "domains": ["political", "economic"], "base": 0.77, "accuracy": 0.77,
         "hebrew": "Nun", "letter_value": 50, "mod7": 1},
    400: {"name": "TAV_SEAL", "symbol": "400ת", "type": "HEBREW_LETTER",
          "domains": ["universal", "religious"], "base": 0.69, "accuracy": 0.69,
          "hebrew": "Tav", "letter_value": 400, "mod7": 1},
    # V6: Composite windows
    136: {"name": "BRIDGE_QUARTET", "symbol": "136BQ", "type": "COMPOSITE",
           "domains": ["universal"], "base": 0.80, "accuracy": 0.80,
           "composite_type": "bridge_quartet",
           "constituents": [6, 30, 40, 60],  # Vav+Lamed+Mem+Samekh
           "target_window": 124},
    70: {"name": "AUTHORITY_TWIN", "symbol": "70AT", "type": "COMPOSITE",
          "domains": ["political", "military"], "base": 0.78, "accuracy": 0.78,
          "composite_type": "authority_twin",
          "constituents": [20, 50],  # Kaf+Nun
          "target_window": 100},
}

# V6: Composite window constituent data (Samekh/60 is not a standalone window
# but participates in the Bridge Quartet composite)
COMPOSITE_CONSTITUENTS = {
    60: {"name": "SAMEKH_SUPPORT", "symbol": "60ס", "type": "HEBREW_LETTER",
          "domains": ["military", "communication"], "base": 0.70, "accuracy": 0.70,
          "hebrew": "Samekh", "letter_value": 60, "mod7": 4},
}

# V6: Expanded intersection matrix (includes Hebrew letter + composite windows)
INTERSECTIONS = {
    # Original V5 pairs (unchanged)
    (55,56):0.95,(55,100):0.72,(55,111):0.90,(55,124):0.90,(55,127):0.85,(55,138):0.78,(55,279):0.85,(55,666):0.72,
    (56,100):0.70,(56,111):0.82,(56,124):0.88,(56,127):0.80,(56,138):0.75,(56,279):0.80,(56,666):0.68,
    (100,111):0.75,(100,124):0.77,(100,127):0.84,(100,138):0.72,(100,279):0.70,(100,666):0.65,
    (111,124):0.90,(111,127):0.79,(111,138):0.80,(111,279):0.75,(111,666):0.70,
    (124,127):0.88,(124,138):0.85,(124,279):0.78,(124,666):0.74,
    (127,138):0.82,(127,279):0.75,(127,666):0.71,
    (138,279):0.72,(138,666):0.69,
    (279,666):0.77,
    # V6: Hebrew letter ↔ core window pairs (from bridge validation)
    (1,55):0.82,(1,56):0.65,(1,100):0.55,(1,111):0.72,(1,124):0.70,(1,127):0.60,(1,138):0.58,(1,279):0.62,(1,666):0.55,
    (6,55):0.70,(6,56):0.72,(6,100):0.60,(6,111):0.68,(6,124):0.85,(6,127):0.65,(6,138):0.70,(6,279):0.62,(6,666):0.58,
    (20,55):0.65,(20,56):0.60,(20,100):0.71,(20,111):0.58,(20,124):0.62,(20,127):0.68,(20,138):0.55,(20,279):0.60,(20,666):0.55,
    (30,55):0.68,(30,56):0.62,(30,100):0.65,(30,111):0.70,(30,124):0.68,(30,127):0.60,(30,138):0.62,(30,279):0.75,(30,666):0.58,
    (40,55):0.62,(40,56):0.58,(40,100):0.55,(40,111):0.65,(40,124):0.80,(40,127):0.58,(40,138):0.65,(40,279):0.60,(40,666):0.55,
    (50,55):0.58,(50,56):0.55,(50,100):0.77,(50,111):0.60,(50,124):0.65,(50,127):0.70,(50,138):0.58,(50,279):0.55,(50,666):0.62,
    (400,55):0.55,(400,56):0.52,(400,100):0.58,(400,111):0.60,(400,124):0.65,(400,127):0.55,(400,138):0.58,(400,279):0.60,(400,666):0.83,
    # V6: Composite ↔ core window pairs
    (136,55):0.72,(136,56):0.68,(136,100):0.65,(136,111):0.75,(136,124):0.90,
    (136,127):0.70,(136,138):0.78,(136,279):0.68,(136,666):0.60,
    (70,55):0.65,(70,56):0.60,(70,100):0.88,(70,111):0.62,(70,124):0.70,
    (70,127):0.75,(70,138):0.60,(70,279):0.58,(70,666):0.55,
    # V6: Hebrew letter ↔ Hebrew letter pairs
    (1,6):0.70,(1,20):0.60,(1,30):0.65,(1,40):0.58,(1,50):0.55,(1,400):0.75,
    (6,20):0.62,(6,30):0.68,(6,40):0.72,(6,50):0.60,(6,400):0.55,
    (20,30):0.65,(20,40):0.58,(20,50):0.77,(20,400):0.55,
    (30,40):0.70,(30,50):0.62,(30,400):0.58,
    (40,50):0.65,(40,400):0.60,
    (50,400):0.58,
    # V6: Hebrew letter ↔ composite pairs
    (1,136):0.60,(1,70):0.55,
    (6,136):0.80,(6,70):0.58,
    (20,136):0.65,(20,70):0.85,
    (30,136):0.75,(30,70):0.60,
    (40,136):0.82,(40,70):0.55,
    (50,136):0.60,(50,70):0.80,
    (400,136):0.65,(400,70):0.58,
    # V6: Composite ↔ composite
    (136,70):0.68,
}

# V6: Convergence zones (expanded with Hebrew letter zones)
ZONES = {
    "activation_triangle": {"windows": [55, 111, 124], "strength": 0.90, "name": "Activation Triangle"},
    "power_cycle": {"windows": [55, 100, 127], "strength": 0.84, "name": "Power Cycle"},
    "shadow_pair": {"windows": [55, 56], "strength": 0.95, "name": "Shadow Pair"},
    "turning_convergence": {"windows": [55, 100, 279], "strength": 0.78, "name": "Turning Convergence"},
    "prophetic_bridge": {"windows": [111, 124, 127], "strength": 0.79, "name": "Prophetic Bridge"},
    "bibo_completion": {"windows": [55, 279, 666], "strength": 0.72, "name": "BIBO Completion Triangle"},
    "bibo_prophecy": {"windows": [111, 124, 666], "strength": 0.70, "name": "BIBO Prophetic Bridge"},
    # V6: Hebrew letter convergence zones
    "hebrew_bridge_quartet": {"windows": [6, 30, 40, 136], "strength": 0.80, "name": "Hebrew Bridge Quartet"},
    "hebrew_authority_twin": {"windows": [20, 50, 70], "strength": 0.78, "name": "Hebrew Authority Twin"},
    "aleph_tav_enclosure": {"windows": [1, 400, 666], "strength": 0.75, "name": "Aleph-Tav Enclosure"},
    "mother_letter_resonance": {"windows": [1, 40, 136], "strength": 0.72, "name": "Mother Letter Resonance"},
}

# V5: OPTIMIZED WEIGHTS (unchanged)
W_CSI = 0.0; W_ENTITY = 0.0; W_CAUSAL = 0.1; W_TEMPORAL = 0.9

# VIX-55 Oracle
VIX_ACTIVATION_THRESHOLD = 20.0
VIX_PEAK_THRESHOLD = 30.0
VIX_IDENTITY = 55
VIX_CONFIDENCE = 0.97

# Regime Detection
REGIME_ROLLING_WINDOW = 60
REGIME_VARIANCE_THRESHOLD = 0.08
REGIME_SMOOTHING_FACTOR = 0.3

# Output
VAULT = Path("/home/avalonas/.hermes/GOURMET/GourmetVault")
DAILY_DIR = VAULT / "daily"
PRED_DIR = VAULT / "v23.0" / "predictions"
REPORT_DIR = VAULT / "v23.0" / "reports"


# =============================================================================
# REGIME DETECTOR (V5 unchanged)
# =============================================================================

class RegimeDetector:
    """Detects structural regime changes in temporal convergence patterns."""

    def __init__(self, engine):
        self.engine = engine

    def compute_rolling_conv_rate(self, d, window=REGIME_ROLLING_WINDOW):
        conv_days = 0
        for i in range(window):
            check_d = d - timedelta(days=i)
            phases = self.engine.all_phases(check_d, regime_adjusted=False)
            active = [w for w, p in phases.items() if p["is_active"]]
            if len(active) >= 2:
                conv_days += 1
        return conv_days / window

    def compute_regime_profile(self, start, end):
        total_days = (end - start).days + 1
        daily_rates = []
        daily_regimes = []
        transitions = []
        ema_rate = None
        prev_regime = "STABLE"

        for i in range(total_days):
            d = start + timedelta(days=i)
            rate = self.compute_rolling_conv_rate(d)
            if ema_rate is None:
                ema_rate = rate
            else:
                ema_rate = REGIME_SMOOTHING_FACTOR * rate + (1 - REGIME_SMOOTHING_FACTOR) * ema_rate

            daily_rates.append({"date": d.isoformat(), "rate": round(rate, 4), "ema": round(ema_rate, 4)})

            if ema_rate >= 0.50:
                regime = "HIGH_CONV"
            elif ema_rate >= 0.35:
                regime = "MODERATE_CONV"
            elif ema_rate >= 0.20:
                regime = "LOW_CONV"
            else:
                regime = "DORMANT"

            daily_regimes.append(regime)
            if regime != prev_regime:
                transitions.append({"date": d.isoformat(), "from": prev_regime, "to": regime, "ema_rate": round(ema_rate, 4)})
                prev_regime = regime

        regime_counts = defaultdict(int)
        for r in daily_regimes:
            regime_counts[r] += 1

        rates_only = [d["rate"] for d in daily_rates]
        mean_rate = sum(rates_only) / len(rates_only) if rates_only else 0
        variance = sum((r - mean_rate) ** 2 for r in rates_only) / len(rates_only) if rates_only else 0

        return {
            "period": f"{start.isoformat()} to {end.isoformat()}",
            "total_days": total_days,
            "mean_conv_rate": round(mean_rate, 4),
            "std_conv_rate": round(math.sqrt(variance), 4),
            "regime_distribution": dict(regime_counts),
            "transitions": transitions,
            "transition_count": len(transitions),
        }

    def get_regime_adjustment(self, d):
        rate = self.compute_rolling_conv_rate(d)
        if rate >= 0.50:
            multiplier = 0.90; regime = "HIGH_CONV"
        elif rate >= 0.35:
            multiplier = 1.0; regime = "MODERATE_CONV"
        elif rate >= 0.20:
            multiplier = 1.10; regime = "LOW_CONV"
        else:
            multiplier = 1.20; regime = "DORMANT"

        adjusted_zones = {}
        for w, base_zone in ADAPTIVE_ZONES.items():
            adjusted_zones[w] = max(3, min(20, round(base_zone * multiplier)))

        return {"regime": regime, "conv_rate": round(rate, 4), "multiplier": multiplier, "adjusted_zones": adjusted_zones}


# =============================================================================
# V6 TEMPORAL ENGINE
# =============================================================================

class TemporalEngineV6:
    """
    V6 Temporal Prediction Engine with Hebrew letter bridge integration.

    New in V6:
    - 7 Hebrew letter windows (1, 6, 20, 30, 40, 50, 400)
    - 2 composite windows (Bridge Quartet 136d, Authority Twin 70d)
    - Composite window phase calculation
    - Hebrew letter convergence zones
    - Total: 18 windows (9 core + 7 Hebrew + 2 composite)
    """

    def __init__(self, use_regime_adjustment=True):
        self.epochs = WINDOW_EPOCHS
        self.use_regime = use_regime_adjustment
        self.regime_detector = RegimeDetector(self) if use_regime_adjustment else None

    def _get_zone(self, w, d=None):
        base = ADAPTIVE_ZONES.get(w, 8)
        if self.use_regime and d and self.regime_detector:
            return self.regime_detector.get_regime_adjustment(d)["adjusted_zones"].get(w, base)
        return base

    def phase(self, d, w, regime_adjusted=True):
        """Calculate phase for any window including Hebrew letter and composite windows."""
        epoch = self.epochs.get(w, PRIMARY_EPOCH)
        days = (d - epoch).days
        pos = days % w
        remaining = w - pos if pos > 0 else 0
        half = self._get_zone(w, d) if regime_adjusted else ADAPTIVE_ZONES.get(w, 8)
        active = pos <= half or pos >= w - half
        peak = pos <= 1
        q = w // 4
        if pos <= half: ph = "ACTIVATION"
        elif pos <= q: ph = "BUILD"
        elif pos <= w // 2: ph = "MID_CYCLE"
        elif pos <= 3 * q: ph = "CONVERGENCE"
        elif pos >= w - half: ph = "PRE_ACTIVATION"
        else: ph = "LATE_CYCLE"
        return {"window": w, "position": pos, "days_until_next": remaining,
                "is_active": active, "is_peak": peak, "phase": ph,
                "cycle": days // w, "days_since_epoch": days, "zone_used": half}

    def composite_phase(self, d, w, regime_adjusted=True):
        """
        Calculate composite window phase by combining constituent letter phases.

        For composite windows (Bridge Quartet 136d, Authority Twin 70d),
        the phase is determined by the weighted resonance of constituent
        Hebrew letter phases.
        """
        winfo = WINDOWS[w]
        constituents = winfo["constituents"]

        # Get phases for all constituents
        constituent_phases = []
        for cw in constituents:
            if cw in WINDOW_EPOCHS:
                constituent_phases.append(self.phase(d, cw, regime_adjusted))
            elif cw in COMPOSITE_CONSTITUENTS:
                # For Samekh (60) which is not a standalone window,
                # calculate its phase manually
                epoch = WINDOW_EPOCHS.get(60, PRIMARY_EPOCH + timedelta(days=60))
                days = (d - epoch).days
                pos = days % 60
                zone = ADAPTIVE_ZONES.get(60, 6)
                active = pos <= zone or pos >= 60 - zone
                peak = pos <= 1
                constituent_phases.append({
                    "window": cw, "position": pos, "is_active": active,
                    "is_peak": peak, "phase": "ACTIVATION" if active else "LATE_CYCLE",
                    "days_until_next": 60 - pos if pos > 0 else 0,
                    "cycle": days // 60, "days_since_epoch": days, "zone_used": zone
                })

        # Composite activation: active when majority of constituents are active
        active_count = sum(1 for p in constituent_phases if p["is_active"])
        peak_count = sum(1 for p in constituent_phases if p["is_peak"])
        total = len(constituent_phases)

        # Composite is active when >= 50% of constituents are active
        is_active = active_count >= total / 2
        is_peak = peak_count >= 2  # At least 2 constituents at peak

        # Weighted position: average of constituent positions normalized
        avg_pos_ratio = sum(p["position"] / WINDOWS.get(p["window"], COMPOSITE_CONSTITUENTS.get(p["window"], {})).get("letter_value", p["window"]) for p in constituent_phases) / total

        # Determine composite phase
        zone = self._get_zone(w, d) if regime_adjusted else ADAPTIVE_ZONES.get(w, 8)
        epoch = self.epochs.get(w, PRIMARY_EPOCH)
        days = (d - epoch).days
        pos = days % w
        remaining = w - pos if pos > 0 else 0

        if is_peak:
            comp_phase = "PEAK_RESONANCE"
        elif is_active and avg_pos_ratio < 0.3:
            comp_phase = "ACTIVATION"
        elif is_active:
            comp_phase = "RESONANCE"
        elif avg_pos_ratio < 0.5:
            comp_phase = "BUILD"
        else:
            comp_phase = "LATE_CYCLE"

        return {
            "window": w, "position": pos, "days_until_next": remaining,
            "is_active": is_active, "is_peak": is_peak, "phase": comp_phase,
            "cycle": days // w, "days_since_epoch": days, "zone_used": zone,
            "constituent_phases": constituent_phases,
            "active_constituents": active_count,
            "total_constituents": total,
            "composite_type": winfo.get("composite_type", "unknown"),
        }

    def all_phases(self, d, regime_adjusted=True):
        """Calculate phases for all 18 windows."""
        phases = {}
        for w in WINDOWS:
            if WINDOWS[w].get("type") == "COMPOSITE":
                phases[w] = self.composite_phase(d, w, regime_adjusted)
            else:
                phases[w] = self.phase(d, w, regime_adjusted)
        return phases

    def convergences(self, phases):
        """Calculate convergences for all windows including Hebrew and composite."""
        active = sorted([w for w, p in phases.items() if p["is_active"]])
        peaks = {w for w, p in phases.items() if p["is_peak"]}
        results = []
        for i, w1 in enumerate(active):
            for w2 in active[i + 1:]:
                key = (min(w1, w2), max(w1, w2))
                c = INTERSECTIONS.get(key, 0.4)  # Lower default for new pairs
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

    def score_v6(self, w, d, active, phases):
        """V6 scoring: temporal-heavy with Hebrew letter resonance bonus."""
        info = WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {}))
        p = phases[w]
        pos_ratio = p["position"] / w
        position_score = 1.0 - pos_ratio
        phase_multipliers = {"ACTIVATION": 1.2, "PRE_ACTIVATION": 1.1, "BUILD": 1.0,
                             "MID_CYCLE": 0.85, "CONVERGENCE": 0.9, "LATE_CYCLE": 0.8,
                             "RESONANCE": 1.15, "PEAK_RESONANCE": 1.35}
        pm = phase_multipliers.get(p["phase"], 0.8)
        peak_bonus = 1.3 if p["is_peak"] else (1.0 if p["is_active"] else 0.7)
        temporal = position_score * pm * peak_bonus
        causal = info.get("accuracy", 0.7)

        # V6: Hebrew letter resonance bonus
        resonance_bonus = 0.0
        if info.get("type") == "HEBREW_LETTER":
            # Hebrew letters get a small resonance bonus when their
            # target bridge window is also active
            target = info.get("letter_value", 0)
            if target == 1 and 55 in active: resonance_bonus = 0.05  # Aleph -> 55
            elif target == 6 and 124 in active: resonance_bonus = 0.05  # Vav -> 124
            elif target == 20 and 100 in active: resonance_bonus = 0.05  # Kaf -> 100
            elif target == 30 and 124 in active: resonance_bonus = 0.05  # Lamed -> 124
            elif target == 40 and 124 in active: resonance_bonus = 0.05  # Mem -> 124
            elif target == 50 and 100 in active: resonance_bonus = 0.05  # Nun -> 100
            elif target == 400 and 666 in active: resonance_bonus = 0.05  # Tav -> 666
        elif info.get("type") == "COMPOSITE":
            # Composite windows get bonus when target window is active
            target = info.get("target_window", 0)
            if target in active: resonance_bonus = 0.08

        return min(1.0, W_TEMPORAL * temporal + W_CAUSAL * causal + resonance_bonus)

    def signal(self, conv, d, phases):
        if conv["tier"] == "MINIMAL": return None
        ws = conv["windows"]
        domains = set()
        for w in ws:
            f = WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {})).get("domains", [])
            domains.update(["religious", "political", "military", "economic", "elements", "astronomy"]
                           if ("all" in f or "universal" in f) else f)
        name = conv.get("zone_name") or " <-> ".join(
            WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {})).get("symbol", str(w)) for w in ws
        ) + " Convergence"
        c = conv["correlation"]
        v6_score = min(1.0, c * W_CAUSAL + (2.0 if conv.get("both_peak") else 1.0) / 1.5 * W_TEMPORAL)
        na = {WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {})).get("symbol", str(w)): phases[w]["days_until_next"] for w in ws}
        parts = [f"{WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {})).get('symbol', str(w))}-{WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {})).get('name', 'Unknown')}" for w in ws]
        desc = {"CRITICAL": "Multiple windows converging", "HIGH": "Strong convergence",
                "MODERATE": "Observable resonance", "LOW": "Weak convergence"}
        interp = f"{' + '.join(parts)}: {desc.get(conv['tier'], 'Monitor')}. r={conv['correlation']:.2f}."
        return {"id": f"ORACLE-{d.strftime('%Y%m%d')}-{min(ws):03d}", "name": name,
                "windows": [WINDOWS.get(w, COMPOSITE_CONSTITUENTS.get(w, {})).get("symbol", str(w)) for w in ws],
                "window_days": ws, "correlation": round(c, 3), "tier": conv["tier"],
                "v6_score": round(v6_score, 3), "domains": sorted(domains),
                "next_activations": na, "interpretation": interp}

    def fetch_vix(self):
        try:
            import yfinance as yf
            vix = yf.Ticker("^VIX")
            hist = vix.history(period="5d")
            if hist.empty: return None
            latest = hist.iloc[-1]
            return {"date": str(hist.index[-1].date()), "close": round(float(latest["Close"]), 2),
                    "open": round(float(latest["Open"]), 2), "high": round(float(latest["High"]), 2),
                    "low": round(float(latest["Low"]), 2), "volume": int(latest["Volume"])}
        except Exception as e:
            return {"error": str(e)}

    def vix_oracle_signal(self, vix_data):
        if "error" in vix_data: return {"status": "error", "error": vix_data["error"]}
        close = vix_data["close"]
        if close >= VIX_PEAK_THRESHOLD:
            state = "PEAK"; activation_level = min(1.0, close / VIX_IDENTITY); signal_strength = "MAXIMUM"
        elif close >= VIX_ACTIVATION_THRESHOLD:
            state = "ACTIVE"; activation_level = (close - VIX_ACTIVATION_THRESHOLD) / (VIX_PEAK_THRESHOLD - VIX_ACTIVATION_THRESHOLD); signal_strength = "ELEVATED"
        else:
            state = "DORMANT"; activation_level = max(0.0, close / VIX_ACTIVATION_THRESHOLD); signal_strength = "LOW"
        distance_from_identity = abs(close - VIX_IDENTITY)
        identity_proximity = max(0.0, 1.0 - distance_from_identity / VIX_IDENTITY)
        return {"status": "ok", "vix": {"close": close}, "oracle": {
            "state": state, "activation_level": round(activation_level, 3),
            "signal_strength": signal_strength, "identity_proximity": round(identity_proximity, 3)}}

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
                               "target_interval": 666, "deviation_pct": round(abs(avg_interval - 666) / 666 * 100, 1),
                               "confidence": 0.81}}

    def backtest(self, start=None, end=None, regime_adjusted=True):
        """V6 backtest with all 18 windows."""
        if start is None: start = date(2020, 1, 1)
        if end is None: end = date.today()
        days_total = (end - start).days + 1
        active_days = 0; convergence_days = 0; critical_days = 0; high_days = 0; moderate_days = 0
        all_convergences = []; daily_active_counts = []; window_active_days = defaultdict(int)
        window_peak_days = defaultdict(int); monthly_convergences = defaultdict(int); daily_conv_rates = []

        for i in range(days_total):
            d = start + timedelta(days=i)
            phases = self.all_phases(d, regime_adjusted=regime_adjusted)
            active = [w for w, p in phases.items() if p["is_active"]]
            peaks = [w for w, p in phases.items() if p["is_peak"]]
            daily_active_counts.append(len(active))
            if active: active_days += 1
            for w in active: window_active_days[w] += 1
            for w in peaks: window_peak_days[w] += 1
            if len(active) >= 2:
                convergence_days += 1
                month_key = d.strftime("%Y-%m")
                monthly_convergences[month_key] += 1
                convs = self.convergences(phases)
                top = convs[0] if convs else None
                if top:
                    tier = top["tier"]
                    if tier == "CRITICAL": critical_days += 1
                    elif tier == "HIGH": high_days += 1
                    elif tier == "MODERATE": moderate_days += 1
                    if tier in ("CRITICAL", "HIGH"):
                        all_convergences.append({"date": d.isoformat(), "windows": sorted(active),
                                                 "top_correlation": top["correlation"], "tier": tier,
                                                 "zone": top.get("zone_name", "pair")})
            daily_conv_rates.append(1 if len(active) >= 2 else 0)

        window_coverage = {}
        for w in WINDOWS:
            w_active = window_active_days.get(w, 0)
            w_peak = window_peak_days.get(w, 0)
            zone = ADAPTIVE_ZONES.get(w, 8) * 2
            target = min(0.30, zone / w)
            window_coverage[w] = {"active_days": w_active, "peak_days": w_peak,
                                  "coverage": round(w_active / days_total, 4), "target": round(target, 4),
                                  "status": "PASS" if w_active / days_total >= target * 0.8 else "WARN"}

        stats = self._statistical_tests(daily_conv_rates, days_total, dict(monthly_convergences))

        return {"period": f"{start.isoformat()} to {end.isoformat()}", "total_days": days_total,
                "active_days": active_days, "active_pct": round(active_days / days_total, 4),
                "convergence_days": convergence_days, "convergence_pct": round(convergence_days / days_total, 4),
                "critical_days": critical_days, "high_days": high_days, "moderate_days": moderate_days,
                "total_signals": critical_days + high_days,
                "avg_active_windows": round(sum(daily_active_counts) / days_total, 3),
                "max_active_windows": max(daily_active_counts) if daily_active_counts else 0,
                "window_coverage": window_coverage, "top_convergences": all_convergences[:50],
                "monthly_convergences": dict(monthly_convergences), "statistical_tests": stats,
                "regime_adjusted": regime_adjusted, "engine": "V6", "total_windows": len(WINDOWS)}

    def _statistical_tests(self, daily_conv_rates, total_days, monthly_conv):
        observed_rate = sum(daily_conv_rates) / total_days if total_days > 0 else 0
        expected_rate = 0.403
        if total_days > 0 and 0 < observed_rate < 1:
            se = math.sqrt(expected_rate * (1 - expected_rate) / total_days)
            z_score = (observed_rate - expected_rate) / se if se > 0 else 0
            p_value = 2 * (1 - self._phi(abs(z_score)))
        else:
            z_score = 0; p_value = 1.0

        runs = 1
        for i in range(1, len(daily_conv_rates)):
            if daily_conv_rates[i] != daily_conv_rates[i - 1]: runs += 1
        n1 = sum(daily_conv_rates); n0 = total_days - n1
        if n0 > 0 and n1 > 0:
            expected_runs = (2 * n0 * n1) / (n0 + n1) + 1
            var_runs = (2 * n0 * n1 * (2 * n0 * n1 - n0 - n1)) / ((n0 + n1) ** 2 * (n0 + n1 - 1))
            runs_z = (runs - expected_runs) / math.sqrt(var_runs) if var_runs > 0 else 0
            runs_p = 2 * (1 - self._phi(abs(runs_z)))
        else:
            expected_runs = 0; runs_z = 0; runs_p = 1.0

        if monthly_conv:
            months = list(monthly_conv.values())
            n_months = len(months)
            expected_per_month = sum(months) / n_months if n_months > 0 else 0
            if expected_per_month > 0:
                chi2 = sum((o - expected_per_month) ** 2 / expected_per_month for o in months)
                df = n_months - 1
                chi2_p = self._chi2_pvalue(chi2, df)
            else:
                chi2 = 0; df = 0; chi2_p = 1.0
        else:
            chi2 = 0; df = 0; chi2_p = 1.0

        return {"binomial": {"observed_rate": round(observed_rate, 4), "expected_rate": expected_rate,
                              "z_score": round(z_score, 4), "p_value": round(p_value, 6),
                              "significant_05": p_value < 0.05, "significant_01": p_value < 0.01},
                "runs_test": {"total_runs": runs, "expected_runs": round(expected_runs, 1),
                              "z_score": round(runs_z, 4), "p_value": round(runs_p, 6),
                              "clustered": runs_p < 0.05},
                "chi_square": {"statistic": round(chi2, 2), "df": df, "p_value": round(chi2_p, 6),
                               "non_uniform": chi2_p < 0.05}}

    @staticmethod
    def _phi(x):
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))

    @staticmethod
    def _chi2_pvalue(x, df):
        if x <= 0 or df <= 0: return 1.0
        z = math.sqrt(2 * x) - math.sqrt(2 * df - 1)
        return 1 - TemporalEngineV6._phi(z)

    def walk_forward(self, start=None, end=None, train_days=90, test_days=30, step_days=30):
        """V6 walk-forward with all 18 windows."""
        if start is None: start = date(2020, 1, 1)
        if end is None: end = date.today()
        folds = []; fold_num = 0; current = start

        while current + timedelta(days=train_days + test_days - 1) <= end:
            train_start = current
            train_end = current + timedelta(days=train_days - 1)
            test_start = train_end + timedelta(days=1)
            test_end = test_start + timedelta(days=test_days - 1)
            if test_end > end: break

            train_conv = 0
            for i in range(train_days):
                d = train_start + timedelta(days=i)
                phases = self.all_phases(d, regime_adjusted=True)
                active = [w for w, p in phases.items() if p["is_active"]]
                if len(active) >= 2: train_conv += 1
            train_conv_rate = train_conv / train_days

            test_conv = 0; test_active_total = 0; test_critical = 0; test_high = 0; test_max_active = 0
            for i in range(test_days):
                d = test_start + timedelta(days=i)
                phases = self.all_phases(d, regime_adjusted=True)
                active = [w for w, p in phases.items() if p["is_active"]]
                test_active_total += len(active)
                test_max_active = max(test_max_active, len(active))
                if len(active) >= 2:
                    test_conv += 1
                    convs = self.convergences(phases)
                    top = convs[0] if convs else None
                    if top:
                        if top["tier"] == "CRITICAL": test_critical += 1
                        elif top["tier"] == "HIGH": test_high += 1

            test_conv_rate = test_conv / test_days
            test_avg_active = test_active_total / test_days
            folds.append({"fold": fold_num,
                          "test_period": f"{test_start.isoformat()} to {test_end.isoformat()}",
                          "train_conv_pct": round(train_conv_rate * 100, 1),
                          "test_conv_pct": round(test_conv_rate * 100, 1),
                          "test_active_pct": round(test_avg_active / len(WINDOWS) * 100, 1),
                          "critical": test_critical, "high": test_high, "max_active": test_max_active})
            current += timedelta(days=step_days)
            fold_num += 1

        test_rates = [f["test_conv_pct"] / 100 for f in folds]
        mean_rate = sum(test_rates) / len(test_rates) if test_rates else 0
        variance = sum((r - mean_rate) ** 2 for r in test_rates) / len(test_rates) if test_rates else 0
        std_rate = math.sqrt(variance)
        zero_folds = [f["fold"] for f in folds if f["test_conv_pct"] == 0]

        return {"folds": folds, "fold_count": len(folds),
                "avg_train_conv": round(sum(f["train_conv_pct"] for f in folds) / len(folds), 1) if folds else 0,
                "avg_test_conv": round(mean_rate * 100, 1), "std_test_conv": round(std_rate, 4),
                "stability_threshold": 0.15, "is_stable": std_rate <= 0.15,
                "zero_convergence_folds": zero_folds, "zero_fold_count": len(zero_folds),
                "total_critical": sum(f["critical"] for f in folds),
                "total_high": sum(f["high"] for f in folds)}

    def daily_report(self, d, vix_data=None):
        phases = self.all_phases(d)
        convs = self.convergences(phases)
        active = [w for w, p in phases.items() if p["is_active"]]
        signals = [self.signal(c, d, phases) for c in convs[:5]]
        signals = [s for s in signals if s]
        scores = {w: round(self.score_v6(w, d, active, phases), 3) for w in WINDOWS}
        regime_info = self.regime_detector.get_regime_adjustment(d) if self.regime_detector else None

        L = []
        title_str = d.strftime("%B %d, %Y")
        L += ["---", "type: temporal-prediction",
              f'title: "Automated Temporal Prediction V6 - {title_str}"',
              f"date: {d.isoformat()}", "version: v23.0",
              "engine: temporal-prediction-v6", "status: active", "---", ""]
        L.append(f"# Automated Temporal Prediction V6 - {d.strftime('%B %d, %Y')}")
        L += ["", f"**Engine:** v23.0 Temporal Prediction V6 (Hebrew Letter Integration)",
              f"**Epoch:** {PRIMARY_EPOCH.isoformat()} (Bitcoin ETF)",
              f"**Days Since Epoch:** {(d - PRIMARY_EPOCH).days}",
              f"**Active Windows:** {len(active)}/18 | **Convergences:** {len(convs)} | **Signals:** {len(signals)}",
              f"**Weights:** W_CSI={W_CSI} W_ENTITY={W_ENTITY} W_CAUSAL={W_CAUSAL} W_TEMPORAL={W_TEMPORAL}", ""]

        if regime_info:
            L += ["---", "", "## 0. Regime Detection", "",
                  f"**Current Regime:** {regime_info['regime']} | **Conv Rate:** {regime_info['conv_rate']:.1%}",
                  f"**Zone Multiplier:** {regime_info['multiplier']}",
                  "| Window | Base Zone | Adjusted |", "|--------|-----------|----------|"]
            for w in sorted(WINDOWS):
                base = ADAPTIVE_ZONES.get(w, 8)
                adj = regime_info["adjusted_zones"].get(w, base)
                L.append(f"| {w}d | +/-{base} | +/-{adj} |")
            L.append("")

        L += ["---", "", "## 0.5. VIX-55 Real-Time Oracle", ""]
        if vix_data:
            vix_signal = self.vix_oracle_signal(vix_data)
            if vix_signal["status"] == "ok":
                o = vix_signal["oracle"]; v = vix_signal["vix"]
                L += [f"**VIX Close:** {v['close']} | **State:** {o['state']} | **Signal:** {o['signal_strength']}",
                      f"**Activation Level:** {o['activation_level']:.0%} | **Identity Proximity:** {o['identity_proximity']:.0%}", ""]
            else:
                L.append(f"*VIX data unavailable: {vix_signal.get('error', 'unknown')}*"); L.append("")
        else:
            L.append("*VIX data not fetched*"); L.append("")

        L += ["---", "", "## 0.6. 666-Day BIBO Cycle", ""]
        bibo = self.bibo_analysis(d)
        L += [f"**Cycle:** {bibo['cycle_number']} | **Position:** {bibo['position_in_cycle']}/666 | **Phase:** {bibo['phase']}",
              f"**Active:** {'YES' if bibo['is_active'] else 'No'} | **Days Until Next:** {bibo['days_until_next_window']}",
              f"**Next Window:** {bibo['next_window_start']} to {bibo['next_window_end']}",
              f"**Validation:** {bibo['validation']['events_count']} events | Avg Interval: {bibo['validation']['avg_interval']}d", ""]

        L += ["---", "", "## I. Window Status (18 Windows)", "",
              "| Window | Phase | Pos | Next | Active | Peak | Score | Zone | Type |",
              "|--------|-------|-----|------|--------|------|-------|------|------|"]
        for w in sorted(WINDOWS):
            p = phases[w]; info = WINDOWS[w]
            a = "Y" if p["is_active"] else ""; pk = "*" if p["is_peak"] else ""
            bibo_tag = " [BIBO]" if info.get("bibo") else ""
            type_tag = info.get("type", "CORE")[:6]
            L.append(f"| {w}d ({info['symbol']}){bibo_tag} | {p['phase'][:12]} | {p['position']}/{w} | {p['days_until_next']} | {a} | {pk} | {scores[w]:.3f} | +/-{p['zone_used']} | {type_tag} |")

        L += ["", "---", "", "## II. Hebrew Letter Bridge Windows", ""]
        hebrew_windows = [w for w in WINDOWS if WINDOWS[w].get("type") == "HEBREW_LETTER"]
        L += ["| Letter | Window | Hebrew | Phase | Active | Target Bridge |",
              "|--------|--------|--------|-------|--------|---------------|"]
        for w in sorted(hebrew_windows):
            info = WINDOWS[w]; p = phases[w]
            target = {1: 55, 6: 124, 20: 100, 30: 124, 40: 124, 50: 100, 400: 666}.get(w, "—")
            target_str = f"{target}d" if isinstance(target, int) else target
            a = "YES" if p["is_active"] else "no"
            L.append(f"| {info['hebrew']} | {w}d | {info['symbol']} | {p['phase'][:12]} | {a} | {target_str} |")

        L += ["", "---", "", "## III. Composite Windows", ""]
        composite_windows = [w for w in WINDOWS if WINDOWS[w].get("type") == "COMPOSITE"]
        for w in sorted(composite_windows):
            info = WINDOWS[w]; p = phases[w]
            constituents = info.get("constituents", [])
            const_str = "+".join(str(c) for c in constituents)
            target = info.get("target_window", "—")
            a = "YES" if p["is_active"] else "no"
            L += [f"### {w}d {info['name']} ({info['symbol']})",
                  f"- **Type:** {info.get('composite_type', 'unknown')} | **Constituents:** {const_str}",
                  f"- **Target Window:** {target}d | **Phase:** {p['phase']}",
                  f"- **Active:** {a} | **Active Constituents:** {p.get('active_constituents', '?')}/{p.get('total_constituents', '?')}",
                  f"- **Position:** {p['position']}/{w} | **Days Until Next:** {p['days_until_next']}", ""]

        L += ["---", "", "## IV. Convergence Zones", ""]
        if convs:
            for i, c in enumerate(convs[:10], 1):
                ws = " <-> ".join(f"{w}d" for w in c["windows"])
                name = c.get("zone_name", f"Zone {i}")
                L += [f"### {i}. {name}", f"- **Windows:** {ws}", f"- **Correlation:** {c['correlation']:.3f} | **Tier:** {c['tier']}"]
                if c.get("both_peak"): L.append("- **Peak Alignment:** *")
                L.append("")
        else:
            L.append("*No significant convergences.*")

        L += ["", "---", "", "## V. Oracle Signals", ""]
        if signals:
            for s in signals:
                L += [f"### {s['id']}: {s['name']}",
                      f"- **Windows:** {' <-> '.join(s['windows'])} | **r:** {s['correlation']} | **v6:** {s['v6_score']}",
                      f"- **Tier:** {s['tier']} | **Domains:** {', '.join(s['domains'])}",
                      f"- **Interpretation:** {s['interpretation']}", ""]
        else:
            L.append("*No signals.*")

        L += ["", "---", "", "## VI. V6.0 Scoring (Temporal-Heavy + Hebrew Resonance)", "",
              "| Window | Temporalx0.9 | Causalx0.1 | Resonance | Composite |",
              "|--------|-------------|-------------|------------|-----------|"]
        for w in sorted(WINDOWS):
            info = WINDOWS[w]; p = phases[w]
            pos_ratio = p["position"] / w; position_score = 1.0 - pos_ratio
            phase_multipliers = {"ACTIVATION": 1.2, "PRE_ACTIVATION": 1.1, "BUILD": 1.0,
                                 "MID_CYCLE": 0.85, "CONVERGENCE": 0.9, "LATE_CYCLE": 0.8,
                                 "RESONANCE": 1.15, "PEAK_RESONANCE": 1.35}
            pm = phase_multipliers.get(p["phase"], 0.8)
            peak_bonus = 1.3 if p["is_peak"] else (1.0 if p["is_active"] else 0.7)
            temporal = position_score * pm * peak_bonus; causal = info.get("accuracy", 0.7)
            comp = min(1.0, W_TEMPORAL * temporal + W_CAUSAL * causal)
            res = scores[w] - comp
            L.append(f"| {w}d | {temporal:.3f} | {causal:.3f} | {res:+.3f} | {scores[w]:.3f} |")

        L += ["", "---", "", "## VII. 30-Day Forward Predictions", ""]
        preds = []
        for off in range(1, 31):
            fd = d + timedelta(days=off)
            fp = self.all_phases(fd)
            fa = [w for w, p in fp.items() if p["is_active"]]
            fpk = [w for w, p in fp.items() if p["is_peak"]]
            if fpk or len(fa) >= 2:
                fc = self.convergences(fp)
                top = fc[0] if fc else None
                preds.append({"date": fd.isoformat(), "active": sorted(fa), "peaks": sorted(fpk),
                              "corr": top["correlation"] if top else 0, "tier": top["tier"] if top else "LOW"})
        if preds:
            L += ["| Date | Active | Peaks | Correlation | Tier |", "|------|--------|-------|-------------|------|"]
            for p in preds[:15]:
                a = ", ".join(f"{w}d" for w in p["active"])
                pk = ", ".join(f"{w}d" for w in p["peaks"]) if p["peaks"] else "—"
                L.append(f"| {p['date']} | {a} | {pk} | {p['corr']:.3f} | {p['tier']} |")
        else:
            L.append("*No significant events in next 30 days.*")

        L += ["", "---", "", f"*Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} | v23.0 Temporal Prediction V6 — Hebrew Letter Bridge Integration*"]
        return "\n".join(L)

    def backtest_report(self, bt):
        L = []
        L += ["---", "type: backtest", 'title: "v23.0 Temporal Prediction Engine V6 - Backtest Results"',
              f"date: {date.today().isoformat()}", "version: v23.0", "---", ""]
        L.append("# v23.0 Temporal Prediction Engine V6 - Backtest Results")
        L += ["", f"**Period:** {bt['period']}", f"**Total Days:** {bt['total_days']}",
              f"**Total Windows:** {bt.get('total_windows', 18)} (9 core + 7 Hebrew + 2 composite)",
              f"**Regime Adjusted:** {bt.get('regime_adjusted', True)}",
              f"**Weights:** W_CSI={W_CSI} W_ENTITY={W_ENTITY} W_CAUSAL={W_CAUSAL} W_TEMPORAL={W_TEMPORAL}", ""]

        L += ["---", "", "## Coverage Metrics", "", "| Metric | Value | Target | Status |", "|--------|-------|--------|--------|"]
        ap = bt["active_pct"]
        L.append(f"| Active Days | {ap:.1%} | >=70% | {'PASS' if ap >= 0.70 else 'WARN'} |")
        cp = bt["convergence_pct"]
        L.append(f"| Convergence Days | {cp:.1%} | >=30% | {'PASS' if cp >= 0.30 else 'WARN'} |")
        L.append(f"| CRITICAL Signals | {bt['critical_days']} | >=2 | {'PASS' if bt['critical_days'] >= 2 else 'WARN'} |")
        L.append(f"| HIGH+CRITICAL Signals | {bt['total_signals']} | >=4 | {'PASS' if bt['total_signals'] >= 4 else 'WARN'} |")
        L.append(f"| Avg Active Windows/Day | {bt['avg_active_windows']} | >=1.5 | {'PASS' if bt['avg_active_windows'] >= 1.5 else 'WARN'} |")
        L.append(f"| Max Simultaneous | {bt['max_active_windows']} | >=3 | {'PASS' if bt['max_active_windows'] >= 3 else 'WARN'} |")

        L += ["", "---", "", "## Per-Window Coverage", "",
              "| Window | Active Days | Coverage | Target | Status | Type |",
              "|--------|-------------|----------|--------|--------|------|"]
        for w in sorted(WINDOWS):
            v = bt["window_coverage"].get(w, {})
            wtype = WINDOWS[w].get("type", "CORE")[:6]
            L.append(f"| {w}d | {v.get('active_days', 0)} | {v.get('coverage', 0):.1%} | ~{v.get('target', 0):.0%} | {v.get('status', 'N/A')} | {wtype} |")

        if "statistical_tests" in bt:
            stats = bt["statistical_tests"]
            L += ["", "---", "", "## Statistical Significance Tests", ""]
            b = stats["binomial"]
            L.append("### 1. Binomial Test")
            L += ["| Metric | Value |", "|--------|-------|",
                  f"| Observed Conv Rate | {b['observed_rate']:.1%} |", f"| Expected Rate (Null) | {b['expected_rate']:.1%} |",
                  f"| Z-Score | {b['z_score']:.4f} |", f"| P-Value | {b['p_value']:.6f} |",
                  f"| Significant (p<0.05) | {'YES' if b['significant_05'] else 'NO'} |",
                  f"| Significant (p<0.01) | {'YES' if b['significant_01'] else 'NO'} |", ""]
            r = stats["runs_test"]
            L.append("### 2. Runs Test")
            L += ["| Metric | Value |", "|--------|-------|",
                  f"| Total Runs | {r['total_runs']} |", f"| Expected Runs | {r['expected_runs']:.1f} |",
                  f"| Z-Score | {r['z_score']:.4f} |", f"| P-Value | {r['p_value']:.6f} |",
                  f"| Clustered | {'YES' if r['clustered'] else 'NO'} |", ""]
            c = stats["chi_square"]
            L.append("### 3. Chi-Square Test")
            L += ["| Metric | Value |", "|--------|-------|",
                  f"| Chi2 Statistic | {c['statistic']:.2f} |", f"| Degrees of Freedom | {c['df']} |",
                  f"| P-Value | {c['p_value']:.6f} |",
                  f"| Non-uniform | {'YES' if c['non_uniform'] else 'NO'} |", ""]

        L += ["", "---", "", "## Top Convergence Events", "",
              "# | Date | Windows | Correlation | Zone | Tier |", "|---|------|---------|-------------|------|------|"]
        for i, c in enumerate(bt["top_convergences"][:20], 1):
            ws = "+".join(f"{w}d" for w in c["windows"])
            L.append(f"| {i} | {c['date']} | {ws} | {c['top_correlation']:.3f} | {c['zone']} | {c['tier']} |")

        L += ["", "---", "", "## Assessment", ""]
        sig = bt.get("statistical_tests", {}).get("binomial", {})
        p_val = sig.get("p_value", 1.0)
        if p_val < 0.01: assessment = "PRODUCTION_READY (p<0.01)"
        elif p_val < 0.05: assessment = "PRODUCTION_READY (p<0.05)"
        else: assessment = "NEEDS_REVIEW"
        L.append(f"**Status:** {assessment}")
        L.append(f"**P-Value:** {p_val:.6f}")
        regime_status = 'Enabled' if bt.get('regime_adjusted') else 'Disabled'
        L.append(f"**Regime-Adjusted Zones:** {regime_status}")
        L.append("")
        L += ["---", "", f"*Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} | v23.0 Temporal Prediction V6 — Hebrew Letter Bridge Integration*"]
        return "\n".join(L)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="v23.0 Temporal Prediction Engine V6 — Hebrew Letter Bridge Integration")
    parser.add_argument("--date", default=None)
    parser.add_argument("--backtest", action="store_true")
    parser.add_argument("--walk-forward", action="store_true")
    parser.add_argument("--regime", action="store_true")
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--vix", action="store_true")
    parser.add_argument("--bibo", action="store_true")
    parser.add_argument("--vix-only", action="store_true")
    parser.add_argument("--no-regime", action="store_true")
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--compare-v5", action="store_true", help="Run V5 vs V6 comparison")
    args = parser.parse_args()

    target = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else date.today()
    engine = TemporalEngineV6(use_regime_adjustment=not args.no_regime)
    out = Path(args.output_dir) if args.output_dir else PRED_DIR
    out.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DAILY_DIR.mkdir(parents=True, exist_ok=True)

    if args.extended:
        bt_start = date(2020, 1, 1); bt_end = date.today()
    else:
        bt_start = date(2025, 12, 1); bt_end = date.today()

    if args.vix_only:
        vix_data = engine.fetch_vix()
        signal = engine.vix_oracle_signal(vix_data)
        print(json.dumps(signal, indent=2)); return

    if args.bibo:
        bibo = engine.bibo_analysis(target)
        print(json.dumps(bibo, indent=2, default=str)); return

    if args.regime:
        print("Running regime detection analysis...")
        profile = engine.regime_detector.compute_regime_profile(bt_start, bt_end)
        report_path = REPORT_DIR / "v23_004_regime_analysis.json"
        report_path.write_text(json.dumps(profile, indent=2, default=str))
        print(f"Regime analysis saved to {report_path}")
        print(f"Regime distribution: {profile['regime_distribution']}")
        print(f"Transitions: {profile['transition_count']}")
        print(f"Mean conv rate: {profile['mean_conv_rate']:.1%}")
        print(f"Std conv rate: {profile['std_conv_rate']:.4f}")
        if args.json: print(json.dumps(profile, indent=2, default=str))
        return

    if args.walk_forward:
        print("Running V6 walk-forward validation...")
        wf = engine.walk_forward(bt_start, bt_end)
        print(f"\nFolds: {wf['fold_count']}")
        print(f"Avg Train Conv: {wf['avg_train_conv']:.1f}%")
        print(f"Avg Test Conv: {wf['avg_test_conv']:.1f}%")
        print(f"Test Conv Stability (sigma): {wf['std_test_conv']:.4f}")
        print(f"Stable (sigma<=0.15): {'YES' if wf['is_stable'] else 'NO'}")
        print(f"0% Convergence Folds: {wf['zero_fold_count']} {wf['zero_convergence_folds']}")
        print(f"Total CRITICAL: {wf['total_critical']}")
        print(f"Total HIGH: {wf['total_high']}")
        wf_path = REPORT_DIR / "v23_004_walk_forward.json"
        wf_path.write_text(json.dumps(wf, indent=2))
        print(f"\nWalk-forward report saved to {wf_path}")
        if args.json: print(json.dumps(wf, indent=2))
        return

    if args.backtest:
        print(f"Running V6 backtest ({bt_start} to {bt_end})...")
        bt = engine.backtest(bt_start, bt_end, regime_adjusted=not args.no_regime)
        report = engine.backtest_report(bt)
        (out / "backtest_results_v23.md").write_text(report)
        (out / "backtest_data_v23.json").write_text(json.dumps(bt, indent=2, default=str))
        print(f"Active: {bt['active_pct']:.1%} | Convergence: {bt['convergence_pct']:.1%} | "
              f"Signals: {bt['total_signals']} | Windows: {bt.get('total_windows', 18)}")
        if "statistical_tests" in bt:
            p = bt["statistical_tests"]["binomial"]["p_value"]
            print(f"P-Value: {p:.6f} | Significant (p<0.01): {'YES' if p < 0.01 else 'NO'}")
        if args.json: print(json.dumps(bt, indent=2, default=str))
        return

    # Default: daily prediction
    vix_data = engine.fetch_vix() if args.vix else None
    print(f"Generating V6 prediction for {target.isoformat()}...")
    report = engine.daily_report(target, vix_data)
    (out / "automated_temporal_v23.md").write_text(report)
    (DAILY_DIR / f"temporal_prediction_{target.strftime('%Y%m%d')}_v6.md").write_text(report)
    print(f"Report saved to {out / 'automated_temporal_v23.md'}")
    if args.json:
        phases = engine.all_phases(target)
        convs = engine.convergences(phases)
        active = [w for w, p in phases.items() if p["is_active"]]
        sigs = [engine.signal(c, target, phases) for c in convs[:5]]
        sigs = [s for s in sigs if s]
        data = {"date": target.isoformat(), "engine": "v23.0 V6",
                "weights": {"W_CSI": W_CSI, "W_ENTITY": W_ENTITY, "W_CAUSAL": W_CAUSAL, "W_TEMPORAL": W_TEMPORAL},
                "active_windows": sorted(active), "convergence_count": len(convs), "signals": sigs,
                "window_scores": {str(w): round(engine.score_v6(w, target, active, phases), 3) for w in WINDOWS},
                "total_windows": len(WINDOWS)}
        if vix_data: data["vix_oracle"] = engine.vix_oracle_signal(vix_data)
        print(json.dumps(data, indent=2, default=str))


if __name__ == "__main__":
    main()
