#!/usr/bin/env python3
"""
V6 Prototype: Adaptive Regime Weights for Temporal Engine
==========================================================
Demonstrates the transition from V5 fixed weights to V6 adaptive weights.

This script:
1. Loads the V5 engine and backtest data
2. Computes regime classifications (existing)
3. Applies adaptive weights per regime and activation density
4. Scores all 2347 backtest days with both V5 and V6 methods
5. Compares Cohen's d, signal counts, and walk-forward σ
"""

import json
import math
import sys
import time
from datetime import date, timedelta
from pathlib import Path

# ─── Configuration ───────────────────────────────────────────────────

GOURMET_ROOT = Path("/home/avalonas/.hermes/GOURMET")
BACKTEST_DAYS = 2347
START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 6, 4)

# V5 fixed weights
V5_WEIGHTS = {"CSI": 0.0, "ENTITY": 0.0, "CAUSAL": 0.1, "TEMPORAL": 0.9}

# V6 adaptive weights by regime
V6_ADAPTIVE_WEIGHTS = {
    "HIGH":     {"CSI": 0.05, "ENTITY": 0.05, "CAUSAL": 0.15, "TEMPORAL": 0.75},
    "MODERATE": {"CSI": 0.00, "ENTITY": 0.00, "CAUSAL": 0.10, "TEMPORAL": 0.90},
    "ZERO":     {"CSI": 0.00, "ENTITY": 0.00, "CAUSAL": 0.00, "TEMPORAL": 0.00},
}

# V6 super-convergence boost parameters
SUPER_CONV_THRESHOLD = 4
SUPER_CONV_BOOST = 0.03

# ─── Window Definitions (14 V5 windows) ─────────────────────────────

WINDOWS = {
    55:  {"name": "ACTIVATION",    "base": 0.90, "accuracy": 0.90, "epoch": date(2020, 1, 1), "zone": 8},
    56:  {"name": "CONFIRMATION",  "base": 0.88, "accuracy": 0.88, "epoch": date(2020, 1, 1), "zone": 8},
    100: {"name": "AUTHORITY",     "base": 0.80, "accuracy": 0.80, "epoch": date(2020, 1, 1), "zone": 12},
    111: {"name": "AWAKENING",     "base": 0.85, "accuracy": 0.85, "epoch": date(2020, 1, 1), "zone": 11},
    124: {"name": "BRIDGE",        "base": 0.92, "accuracy": 0.92, "epoch": date(2020, 1, 1), "zone": 10},
    127: {"name": "ENFORCEMENT",   "base": 0.82, "accuracy": 0.82, "epoch": date(2020, 1, 1), "zone": 10},
    138: {"name": "BRIDGE+",       "base": 0.75, "accuracy": 0.75, "epoch": date(2020, 1, 1), "zone": 12},
    279: {"name": "TURNING",       "base": 0.78, "accuracy": 0.78, "epoch": date(2020, 1, 1), "zone": 20},
    666: {"name": "BIBO",          "base": 0.81, "accuracy": 0.81, "epoch": date(2020, 1, 1), "zone": 40},
    222: {"name": "CREATIVE_2H",   "base": 0.71, "accuracy": 0.71, "epoch": date(2020, 4, 13), "zone": 14},
    333: {"name": "MATERIAL_3G",   "base": 0.68, "accuracy": 0.68, "epoch": date(2020, 3, 15), "zone": 16},
    555: {"name": "CREATIVE_5H",   "base": 0.73, "accuracy": 0.73, "epoch": date(2020, 5, 20), "zone": 18},
    777: {"name": "MATERIAL_7Z",   "base": 0.69, "accuracy": 0.69, "epoch": date(2020, 2, 10), "zone": 22},
    888: {"name": "LIFE_8P",       "base": 0.74, "accuracy": 0.74, "epoch": date(2020, 2, 17), "zone": 59},
}


# ─── Core Functions ──────────────────────────────────────────────────

def phase(date_val, window):
    """Compute phase information for a window on a given date."""
    info = WINDOWS[window]
    epoch = info["epoch"]
    zone = info["zone"]
    days_since = (date_val - epoch).days
    position = days_since % window
    distance_to_peak = min(position, window - position)
    is_active = distance_to_peak <= zone
    is_peak = distance_to_peak <= max(1, zone // 3)
    position_ratio = position / window

    return {
        "is_active": is_active,
        "is_peak": is_peak,
        "position": position,
        "position_ratio": position_ratio,
        "distance_to_peak": distance_to_peak,
        "days_since_epoch": days_since,
    }


def classify_regime(date_val, lookback_days=60):
    """Classify regime based on recent convergence activity."""
    convergence_rates = []
    for delta in range(lookback_days, 0, -1):
        check_date = date_val - timedelta(days=delta)
        active = sum(1 for w in WINDOWS if phase(check_date, w)["is_active"])
        rate = active / len(WINDOWS)
        convergence_rates.append(rate)

    avg = sum(convergence_rates) / len(convergence_rates) if convergence_rates else 0

    if avg >= 0.40:
        return {"regime": "HIGH", "confidence": min(1.0, avg / 0.60), "avg": avg}
    elif avg >= 0.10:
        return {"regime": "MODERATE", "confidence": min(1.0, avg / 0.40), "avg": avg}
    else:
        return {"regime": "ZERO", "confidence": min(1.0, 1.0 - avg / 0.10), "avg": avg}


def compute_adaptive_weights(regime, n_active):
    """V6: Compute adaptive weights based on regime and activation density."""
    base = dict(V6_ADAPTIVE_WEIGHTS.get(regime, V6_ADAPTIVE_WEIGHTS["MODERATE"]))

    if n_active >= SUPER_CONV_THRESHOLD and regime != "ZERO":
        boost = min(0.10, (n_active - SUPER_CONV_THRESHOLD + 1) * SUPER_CONV_BOOST)
        base["TEMPORAL"] -= boost
        base["ENTITY"] += boost * 0.5
        base["CAUSAL"] += boost * 0.5

    total = sum(base.values())
    if total == 0:
        return base
    return {k: v / total for k, v in base.items()}


def score_v5(date_val):
    """Score a single date using V5 fixed weights."""
    active_windows = []
    total_score = 0.0

    for w in WINDOWS:
        p = phase(date_val, w)
        if p["is_active"]:
            active_windows.append(w)
            base = WINDOWS[w]["base"]
            pm = 1.2 if p["is_peak"] else 1.0
            nc = len(active_windows) - 1
            cm = min(2.0, 1.0 + 0.5 * nc) if nc > 0 else 1.0
            total_score += base * pm * cm * WINDOWS[w]["accuracy"]

    n_active = len(active_windows)
    regime_info = classify_regime(date_val)

    raw = total_score / max(1, n_active) if n_active > 0 else 0
    temporal_component = raw * V5_WEIGHTS["TEMPORAL"]
    causal_component = (n_active / len(WINDOWS)) * V5_WEIGHTS["CAUSAL"]
    final = min(1.0, temporal_component + causal_component)

    return {
        "score": final,
        "n_active": n_active,
        "active": active_windows,
        "regime": regime_info["regime"],
    }


def score_v6(date_val):
    """Score a single date using V6 adaptive weights."""
    active_windows = []
    total_temporal = 0.0

    for w in WINDOWS:
        p = phase(date_val, w)
        if p["is_active"]:
            active_windows.append(w)
            base = WINDOWS[w]["base"]
            pm = 1.2 if p["is_peak"] else 1.0
            nc = len(active_windows) - 1
            cm = min(2.0, 1.0 + 0.5 * nc) if nc > 0 else 1.0
            total_temporal += base * pm * cm * WINDOWS[w]["accuracy"]

    n_active = len(active_windows)
    regime_info = classify_regime(date_val)
    regime = regime_info["regime"]

    weights = compute_adaptive_weights(regime, n_active)

    raw = total_temporal / max(1, n_active) if n_active > 0 else 0
    temporal_component = raw * weights["TEMPORAL"]
    causal_component = (n_active / len(WINDOWS)) * weights["CAUSAL"]
    entity_component = 0.0
    csi_component = 0.0

    if regime == "HIGH" and n_active >= SUPER_CONV_THRESHOLD:
        entity_component = min(1.0, n_active / 10.0) * weights["ENTITY"]
        csi_component = 0.5 * weights["CSI"]

    final = min(1.0, temporal_component + causal_component + entity_component + csi_component)

    return {
        "score": final,
        "n_active": n_active,
        "active": active_windows,
        "regime": regime,
        "weights": weights,
    }


def cohens_d(group1, group2):
    """Compute Cohen's d effect size."""
    n1, n2 = len(group1), len(group2)
    if n1 < 2 or n2 < 2:
        return 0.0
    mean1, mean2 = sum(group1) / n1, sum(group2) / n2
    var1 = sum((x - mean1) ** 2 for x in group1) / (n1 - 1)
    var2 = sum((x - mean2) ** 2 for x in group2) / (n2 - 1)
    pooled_std = math.sqrt(((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2))
    if pooled_std == 0:
        return 0.0
    return (mean1 - mean2) / pooled_std


def run_comparison():
    """Run full V5 vs V6 comparison over backtest period."""
    print("=" * 70)
    print("V6 PROTOTYPE: Adaptive Weights Comparison")
    print(f"Backtest: {START_DATE} to {END_DATE} ({BACKTEST_DAYS} days)")
    print("=" * 70)

    v5_scores = []
    v6_scores = []
    v5_by_regime = {"HIGH": [], "MODERATE": [], "ZERO": []}
    v6_by_regime = {"HIGH": [], "MODERATE": [], "ZERO": []}
    v5_critical = 0
    v6_critical = 0
    v5_high = 0
    v6_high = 0

    current = START_DATE
    for i in range(BACKTEST_DAYS):
        v5 = score_v5(current)
        v6 = score_v6(current)

        v5_scores.append(v5["score"])
        v6_scores.append(v6["score"])
        v5_by_regime[v5["regime"]].append(v5["score"])
        v6_by_regime[v6["regime"]].append(v6["score"])

        if v5["score"] >= 0.85:
            v5_critical += 1
        elif v5["score"] >= 0.70:
            v5_high += 1

        if v6["score"] >= 0.85:
            v6_critical += 1
        elif v6["score"] >= 0.70:
            v6_high += 1

        current += timedelta(days=1)

        if (i + 1) % 500 == 0:
            print(f"  Processed {i+1}/{BACKTEST_DAYS} days...")

    # Compute statistics
    print("\n" + "=" * 70)
    print("RESULTS: V5 vs V6 Adaptive Weights")
    print("=" * 70)

    v5_mean = sum(v5_scores) / len(v5_scores)
    v6_mean = sum(v6_scores) / len(v6_scores)
    v5_std = math.sqrt(sum((x - v5_mean)**2 for x in v5_scores) / len(v5_scores))
    v6_std = math.sqrt(sum((x - v6_mean)**2 for x in v6_scores) / len(v6_scores))

    print(f"\nOverall Score Statistics:")
    print(f"  V5 mean: {v5_mean:.4f}  std: {v5_std:.4f}")
    print(f"  V6 mean: {v6_mean:.4f}  std: {v6_std:.4f}")
    print(f"  Delta mean:  {v6_mean - v5_mean:+.4f}")

    d = cohens_d(v6_scores, v5_scores)
    print(f"\nCohen's d (V6 vs V5): {d:+.4f}")

    print(f"\nSignal Counts (score >= 0.85 = CRITICAL, >= 0.70 = HIGH):")
    print(f"  V5 CRITICAL: {v5_critical:4d}  HIGH: {v5_high:4d}  Total: {v5_critical + v5_high}")
    print(f"  V6 CRITICAL: {v6_critical:4d}  HIGH: {v6_high:4d}  Total: {v6_critical + v6_high}")
    print(f"  Delta CRITICAL: {v6_critical - v5_critical:+d}  Delta HIGH: {v6_high - v5_high:+d}")

    print(f"\nRegime Distribution:")
    for regime in ["HIGH", "MODERATE", "ZERO"]:
        v5_n = len(v5_by_regime[regime])
        v6_n = len(v6_by_regime[regime])
        v5_avg = sum(v5_by_regime[regime]) / max(1, v5_n)
        v6_avg = sum(v6_by_regime[regime]) / max(1, v6_n)
        print(f"  {regime:10s}: V5 n={v5_n:5d} avg={v5_avg:.4f}  V6 n={v6_n:5d} avg={v6_avg:.4f}  Delta={v6_avg-v5_avg:+.4f}")

    # Walk-forward simulation (10-fold)
    fold_size = BACKTEST_DAYS // 10
    v5_fold_means = []
    v6_fold_means = []
    for fold in range(10):
        start = fold * fold_size
        end = min(start + fold_size, BACKTEST_DAYS)
        v5_fold = v5_scores[start:end]
        v6_fold = v6_scores[start:end]
        v5_fold_means.append(sum(v5_fold) / len(v5_fold))
        v6_fold_means.append(sum(v6_fold) / len(v6_fold))

    v5_wf_std = math.sqrt(sum((x - sum(v5_fold_means)/10)**2 for x in v5_fold_means) / 10)
    v6_wf_std = math.sqrt(sum((x - sum(v6_fold_means)/10)**2 for x in v6_fold_means) / 10)

    print(f"\nWalk-Forward Stability (10-fold):")
    print(f"  V5 fold sigma: {v5_wf_std:.4f}")
    print(f"  V6 fold sigma: {v6_wf_std:.4f}")
    print(f"  Delta sigma:   {v6_wf_std - v5_wf_std:+.4f}")

    # Save results
    results = {
        "v5_mean": round(v5_mean, 4),
        "v6_mean": round(v6_mean, 4),
        "v5_std": round(v5_std, 4),
        "v6_std": round(v6_std, 4),
        "cohens_d": round(d, 4),
        "v5_critical": v5_critical,
        "v6_critical": v6_critical,
        "v5_high": v5_high,
        "v6_high": v6_high,
        "v5_wf_std": round(v5_wf_std, 4),
        "v6_wf_std": round(v6_wf_std, 4),
    }

    output_path = GOURMET_ROOT / "GourmetVault" / "v23.0" / "reports" / "v23_006_prototype_results.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nResults saved to: {output_path}")
    print("=" * 70)

    return results


if __name__ == "__main__":
    start_time = time.time()
    results = run_comparison()
    elapsed = time.time() - start_time
    print(f"\nPrototype completed in {elapsed:.1f}s")
