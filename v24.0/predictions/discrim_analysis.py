#!/usr/bin/env python3
"""Compute additional discrimination metrics for V5 vs V6."""
import json
import sys
import math
from datetime import date, timedelta
from pathlib import Path

def cohens_d(g1, g2):
    n1, n2 = len(g1), len(g2)
    if n1 < 2 or n2 < 2: return 0.0
    m1, m2 = sum(g1) / n1, sum(g2) / n2
    v1 = sum((x - m1)**2 for x in g1) / (n1 - 1)
    v2 = sum((x - m2)**2 for x in g2) / (n2 - 1)
    ps = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
    return (m1 - m2) / ps if ps > 0 else 0.0

def stats(label, scores):
    n = len(scores)
    if n == 0: return f"{label}: empty"
    m = sum(scores) / n
    v = sum((x - m)**2 for x in scores) / max(1, n - 1)
    return f"{label}: n={n} mean={m:.4f} std={math.sqrt(v):.4f} min={min(scores):.4f} max={max(scores):.4f}"

def main():
    PRED_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions")
    V5_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0/predictions")
    sys.path.insert(0, str(V5_DIR))
    from temporal_prediction_engine_v5 import TemporalEngineV5, WINDOWS as V5_WINDOWS
    sys.path.insert(0, str(PRED_DIR))
    from temporal_prediction_engine_v6 import TemporalEngineV6

    bt_start = date(2025, 12, 1)
    bt_end = date.today()
    days_total = (bt_end - bt_start).days + 1

    engine_v5 = TemporalEngineV5()
    engine_v6 = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)

    # Collect per-window scores for both engines
    print("Collecting V5 scores...")
    v5_all_scores = []  # all window scores across all days
    v5_max_scores = []  # max score per day
    v5_conv_max = []    # max score on convergence days
    v5_nonconv_max = [] # max score on non-convergence days

    for i in range(days_total):
        d = bt_start + timedelta(days=i)
        ph = engine_v5.all_phases(d)
        active = [w for w, p in ph.items() if p['is_active']]
        scores = [engine_v5.score_v5(w, d, active, ph) for w in V5_WINDOWS]
        v5_all_scores.extend(scores)
        ms = max(scores) if scores else 0
        v5_max_scores.append(ms)
        if len(active) >= 2:
            v5_conv_max.append(ms)
        else:
            v5_nonconv_max.append(ms)

    print("Collecting V6 scores...")
    v6_all_scores = []
    v6_max_scores = []
    v6_conv_max = []
    v6_nonconv_max = []

    for i in range(days_total):
        d = bt_start + timedelta(days=i)
        ph = engine_v6.all_phases(d)
        active = [w for w, p in ph.items() if p['is_active']]
        scores, _ = engine_v6.score_all(d, ph)
        all_s = [s['score'] for s in scores.values()]
        v6_all_scores.extend(all_s)
        ms = max(all_s) if all_s else 0
        v6_max_scores.append(ms)
        if len(active) >= 2:
            v6_conv_max.append(ms)
        else:
            v6_nonconv_max.append(ms)

    print()
    print("=" * 70)
    print("DISCRIMINATION ANALYSIS")
    print("=" * 70)

    print(f"\nV5:")
    print(f"  {stats('all scores', v5_all_scores)}")
    print(f"  {stats('max/day', v5_max_scores)}")
    print(f"  {stats('conv max', v5_conv_max)}")
    print(f"  {stats('nonconv max', v5_nonconv_max)}")
    cd_v5 = cohens_d(v5_conv_max, v5_nonconv_max)
    print(f"  Cohen's d (conv vs nonconv): {cd_v5:.4f}")

    print(f"\nV6:")
    print(f"  {stats('all scores', v6_all_scores)}")
    print(f"  {stats('max/day', v6_max_scores)}")
    print(f"  {stats('conv max', v6_conv_max)}")
    print(f"  {stats('nonconv max', v6_nonconv_max)}")
    cd_v6 = cohens_d(v6_conv_max, v6_nonconv_max)
    print(f"  Cohen's d (conv vs nonconv): {cd_v6:.4f}")

    # Alternative: score variance (higher variance = better discrimination)
    def variance(lst):
        n = len(lst)
        if n < 2: return 0
        m = sum(lst) / n
        return sum((x - m)**2 for x in lst) / (n - 1)

    print(f"\nScore variance (all windows, all days):")
    print(f"  V5: {variance(v5_all_scores):.6f}")
    print(f"  V6: {variance(v6_all_scores):.6f}")

    print(f"\nScore variance (max per day):")
    print(f"  V5: {variance(v5_max_scores):.6f}")
    print(f"  V6: {variance(v6_max_scores):.6f}")

    # Top-score discrimination: how well does max score separate conv vs nonconv?
    # Use a threshold-based approach
    print(f"\nThreshold analysis (max score >= 0.5):")
    for label, conv, nonconv in [("V5", v5_conv_max, v5_nonconv_max), ("V6", v6_conv_max, v6_nonconv_max)]:
        tp = sum(1 for s in conv if s >= 0.5)
        fn = sum(1 for s in conv if s < 0.5)
        tn = sum(1 for s in nonconv if s < 0.5)
        fp = sum(1 for s in nonconv if s >= 0.5)
        sens = tp / max(1, tp + fn)
        spec = tn / max(1, tn + fp)
        print(f"  {label}: TP={tp} FN={fn} TN={tn} FP={fp} sens={sens:.3f} spec={spec:.3f}")

    # Save
    report = {
        "v5": {
            "all_scores_n": len(v5_all_scores),
            "all_scores_var": round(variance(v5_all_scores), 6),
            "max_per_day_var": round(variance(v5_max_scores), 6),
            "cohens_d": round(cd_v5, 4),
        },
        "v6": {
            "all_scores_n": len(v6_all_scores),
            "all_scores_var": round(variance(v6_all_scores), 6),
            "max_per_day_var": round(variance(v6_max_scores), 6),
            "cohens_d": round(cd_v6, 4),
        },
    }
    out = PRED_DIR / "discrimination_analysis.json"
    out.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nSaved: {out}")

if __name__ == "__main__":
    main()
