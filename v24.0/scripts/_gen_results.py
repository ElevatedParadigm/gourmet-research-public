#!/usr/bin/env python3
"""Compute V5 baseline from backtest, generate v6_implementation_results.json"""
import sys
import json
import math
from datetime import date, timedelta
from collections import Counter

sys.path.insert(0, "/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions")
from temporal_prediction_engine_v6 import (
    ADAPTIVE_ZONES,
    WINDOW_EPOCHS,
    WINDOWS as V6_WINDOWS,
    AMPLIFICATION_WINDOWS as V6_AW,
)

BT_START = date(2020, 1, 1)
BT_END = date.today()
BACKTEST_DAYS = (BT_END - BT_START).days + 1

# V5 windows: 9 core + 5 amplification = 14 total
V5_WINDOW_IDS = [55, 56, 100, 111, 124, 127, 138, 279, 666, 222, 333, 555, 777, 888]

def get_v5_window_info(w):
    if w in V6_WINDOWS:
        return V6_WINDOWS[w]
    if w in V6_AW:
        return {**V6_AW[w], "domains": ["all"]}
    return {"base": 0.7, "accuracy": 0.7, "domains": []}

def phase_v5(d, w):
    epoch = WINDOW_EPOCHS.get(w, date(2024, 1, 11))
    zone = ADAPTIVE_ZONES.get(w, 8)
    pos = (d - epoch).days % w
    dtp = min(pos, w - pos)
    return dtp <= zone, dtp <= max(1, zone // 3)

print(f"Computing V5 baseline ({BACKTEST_DAYS} days, {len(V5_WINDOW_IDS)} windows)...")
sys.stdout.flush()

v5_scores = []
v5_regimes = []
v5_conv_scores = []
v5_nonconv_scores = []
v5_critical = 0
v5_high = 0
v5_active_days = 0
v5_conv_days = 0

current = BT_START
for i in range(BACKTEST_DAYS):
    d = current

    # Regime classification (simplified 60-day lookback)
    conv_rates = []
    for delta in range(60, 0, -1):
        cd = d - timedelta(days=delta)
        active = sum(1 for w in V5_WINDOW_IDS if phase_v5(cd, w)[0])
        conv_rates.append(active / len(V5_WINDOW_IDS))
    avg = sum(conv_rates) / len(conv_rates) if conv_rates else 0
    if avg >= 0.40:
        regime = "HIGH"
    elif avg >= 0.10:
        regime = "MODERATE"
    else:
        regime = "ZERO"
    v5_regimes.append(regime)

    # Score
    active = []
    total_score = 0
    for w in V5_WINDOW_IDS:
        is_act, is_peak = phase_v5(d, w)
        if is_act:
            active.append(w)
            info = get_v5_window_info(w)
            base = info["base"]
            pm = 1.2 if is_peak else 1.0
            nc = len(active) - 1
            cm = min(2.0, 1.0 + 0.5 * nc) if nc > 0 else 1.0
            total_score += base * pm * cm * info["accuracy"]

    n_active = len(active)
    raw = total_score / n_active if n_active > 0 else 0
    score = min(1.0, raw * 0.9 + (n_active / len(V5_WINDOW_IDS)) * 0.1)

    if regime == "ZERO":
        score = 0.0

    v5_scores.append(score)

    if n_active > 0:
        v5_active_days += 1
    if n_active >= 2:
        v5_conv_days += 1
        v5_conv_scores.append(score)
    else:
        v5_nonconv_scores.append(score)

    if score >= 0.85:
        v5_critical += 1
    elif score >= 0.70:
        v5_high += 1

    if (i + 1) % 500 == 0:
        print(f"  {i+1}/{BACKTEST_DAYS}...")
        sys.stdout.flush()

    current += timedelta(days=1)

v5_mean = sum(v5_scores) / len(v5_scores)
v5_std = math.sqrt(sum((x - v5_mean) ** 2 for x in v5_scores) / len(v5_scores))

# Walk-forward V5 (10-fold)
fold_size = BACKTEST_DAYS // 10
v5_fold_means = []
for fold in range(10):
    s = fold * fold_size
    e = min(s + fold_size, BACKTEST_DAYS)
    fold_data = v5_scores[s:e]
    v5_fold_means.append(sum(fold_data) / len(fold_data) if fold_data else 0)

v5_wf_std = math.sqrt(sum((x - sum(v5_fold_means) / 10) ** 2 for x in v5_fold_means) / 10)
v5_zero_folds = sum(1 for m in v5_fold_means if m == 0)

# Cohen's d
if v5_conv_scores and v5_nonconv_scores:
    n1, n2 = len(v5_conv_scores), len(v5_nonconv_scores)
    m1 = sum(v5_conv_scores) / n1
    m2 = sum(v5_nonconv_scores) / n2
    v1 = sum((x - m1) ** 2 for x in v5_conv_scores) / max(1, n1 - 1)
    v2 = sum((x - m2) ** 2 for x in v5_nonconv_scores) / max(1, n2 - 1)
    ps = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / max(1, n1 + n2 - 2))
    v5_cd = (m1 - m2) / ps if ps > 0 else 0
else:
    v5_cd = 0

regime_counts = Counter(v5_regimes)

v5_results = {
    "mean": round(v5_mean, 4),
    "std": round(v5_std, 4),
    "active_pct": round(v5_active_days / BACKTEST_DAYS, 4),
    "convergence_pct": round(v5_conv_days / BACKTEST_DAYS, 4),
    "critical_days": v5_critical,
    "high_days": v5_high,
    "total_signals": v5_critical + v5_high,
    "cohens_d": round(v5_cd, 4),
    "wf_std": round(v5_wf_std, 4),
    "zero_folds": v5_zero_folds,
    "regime_distribution": dict(regime_counts),
    "n_windows": len(V5_WINDOW_IDS),
}

print("\nV5 Baseline Results:")
for k, v in v5_results.items():
    print(f"  {k}: {v}")

# Load V6 backtest and walk-forward
with open("/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions/backtest_data_v24.json") as f:
    bt = json.load(f)
with open("/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions/walk_forward_v24.json") as f:
    wf = json.load(f)

# Build comparison
results = {
    "engine": "V6",
    "version": "v24.0",
    "date": date.today().isoformat(),
    "backtest_period": f"{BT_START} to {BT_END}",
    "backtest_days": BACKTEST_DAYS,
    "windows": {
        "v5_count": len(V5_WINDOW_IDS),
        "v6_count": bt["total_windows"],
        "v6_breakdown": {
            "core": 9,
            "hebrew_letter": 7,
            "composite": 2,
            "amplification": 7,
        }
    },
    "v6_results": {
        "active_pct": bt["active_pct"],
        "convergence_pct": bt["convergence_pct"],
        "critical_days": bt["critical_days"],
        "high_days": bt["high_days"],
        "total_signals": bt["total_signals"],
        "avg_active_windows": bt["avg_active_windows"],
        "max_active_windows": bt["max_active_windows"],
        "cohens_d": bt["cohens_d"],
        "avg_conv_score": bt["avg_conv_score"],
    },
    "v5_baseline": v5_results,
    "walk_forward": {
        "fold_count": wf["fold_count"],
        "avg_train_conv": wf["avg_train_conv"],
        "avg_test_conv": wf["avg_test_conv"],
        "std_test_conv": wf["std_test_conv"],
        "is_stable": wf["is_stable"],
        "zero_fold_count": wf["zero_fold_count"],
        "zero_folds": wf["zero_convergence_folds"],
        "total_critical": wf["total_critical"],
        "total_high": wf["total_high"],
    },
    "comparison": {
        "wf_std_v5": round(v5_wf_std, 4),
        "wf_std_v6": wf["std_test_conv"],
        "wf_std_delta": round(wf["std_test_conv"] - v5_wf_std, 4),
        "zero_folds_v5": v5_zero_folds,
        "zero_folds_v6": wf["zero_fold_count"],
        "zero_folds_delta": wf["zero_fold_count"] - v5_zero_folds,
        "critical_delta": bt["critical_days"] - v5_critical,
        "high_delta": bt["high_days"] - v5_high,
        "active_pct_delta": round(bt["active_pct"] - v5_results["active_pct"], 4),
    },
    "targets": {
        "wf_std": {"target": "<=0.18", "v5": round(v5_wf_std, 4), "v6": wf["std_test_conv"], "met": wf["std_test_conv"] <= 0.18},
        "zero_folds": {"target": "<=3", "v5": v5_zero_folds, "v6": wf["zero_fold_count"], "met": wf["zero_fold_count"] <= 3},
    },
}

out_path = "/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions/v6_implementation_results.json"
with open(out_path, "w") as f:
    json.dump(results, f, indent=2)

print(f"\nResults saved to: {out_path}")

# Print summary
print("\n=== V5 vs V6 COMPARISON ===")
print(f"{'Metric':<25} {'V5':>10} {'V6':>10} {'Delta':>10}")
print("-" * 57)
print(f"{'Active %':<25} {v5_results['active_pct']:>10.1%} {bt['active_pct']:>10.1%} {results['comparison']['active_pct_delta']:>+10.1%}")
print(f"{'Convergence %':<25} {v5_results['convergence_pct']:>10.1%} {bt['convergence_pct']:>10.1%}")
print(f"{'Critical':<25} {v5_critical:>10} {bt['critical_days']:>10} {results['comparison']['critical_delta']:>+10}")
print(f"{'High':<25} {v5_high:>10} {bt['high_days']:>10} {results['comparison']['high_delta']:>+10}")
print(f"{'WF sigma':<25} {v5_wf_std:>10.4f} {wf['std_test_conv']:>10.4f} {results['comparison']['wf_std_delta']:>+10.4f}")
print(f"{'Zero folds':<25} {v5_zero_folds:>10} {wf['zero_fold_count']:>10} {results['comparison']['zero_folds_delta']:>+10}")
print(f"{'Cohen d':<25} {v5_cd:>10.4f} {bt['cohens_d']:>10.4f}")
print(f"{'WF folds':<25} {'10':>10} {wf['fold_count']:>10}")
print(f"\nTargets met: WF sigma={'PASS' if results['targets']['wf_std']['met'] else 'FAIL'}, Zero-folds={'PASS' if results['targets']['zero_folds']['met'] else 'FAIL'}")
