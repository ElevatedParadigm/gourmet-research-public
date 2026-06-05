#!/usr/bin/env python3
"""Run V5 backtest + walk-forward for comparison against V6."""
import json
import sys
import math
from datetime import date, timedelta
from pathlib import Path

V5_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0/predictions")
sys.path.insert(0, str(V5_DIR))

from temporal_prediction_engine_v5 import TemporalEngineV5

def cohens_d(g1, g2):
    n1, n2 = len(g1), len(g2)
    if n1 < 2 or n2 < 2: return 0.0
    m1, m2 = sum(g1) / n1, sum(g2) / n2
    v1 = sum((x - m1)**2 for x in g1) / (n1 - 1)
    v2 = sum((x - m2)**2 for x in g2) / (n2 - 1)
    ps = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
    return (m1 - m2) / ps if ps > 0 else 0.0

def main():
    print("=" * 70)
    print("V5 BASELINE — for Cohen's d comparison")
    print("=" * 70)

    engine = TemporalEngineV5()
    bt_start = date(2025, 12, 1)
    bt_end = date.today()

    print(f"\n[1] V5 BACKTEST: {bt_start} to {bt_end}")
    bt = engine.backtest(bt_start, bt_end)
    print(f"  Keys: {sorted(bt.keys())}")
    print(f"  Active: {bt.get('active_pct', bt.get('active_days', 0))}")
    print(f"  Conv: {bt.get('convergence_pct', bt.get('convergence_days', 0))}")

    # Walk-forward
    print(f"\n[2] V5 WALK-FORWARD")
    wf = engine.walk_forward(bt_start, bt_end)
    print(f"  Keys: {sorted(wf.keys())}")
    sigma = wf.get('std_test_conv', wf.get('sigma', 'N/A'))
    zf = wf.get('zero_fold_count', wf.get('zero_folds', 'N/A'))
    fc = wf.get('fold_count', len(wf.get('folds', [])))
    print(f"  Folds: {fc} | Sigma: {sigma} | Zero-folds: {zf}")

    for f in wf.get('folds', []):
        print(f"    Fold {f.get('fold', '?')}: test_conv={f.get('test_conv_pct', f.get('test_conv', '?'))}% | critical={f.get('critical', '?')}")

    # Get scores for Cohen's d
    print(f"\n[3] V5 score extraction for Cohen's d...")
    conv_scores = []
    nonconv_scores = []
    days_total = (bt_end - bt_start).days + 1
    for i in range(days_total):
        d = bt_start + timedelta(days=i)
        ph = engine.all_phases(d)
        active = [w for w, p in ph.items() if p['is_active']]
        scores = engine.score_all(d, ph)
        ms = max(s['score'] for s in scores.values()) if scores else 0
        if len(active) >= 2:
            conv_scores.append(ms)
        else:
            nonconv_scores.append(ms)

    cd = cohens_d(conv_scores, nonconv_scores)
    print(f"  V5 Cohen's d: {cd:.4f} (conv_n={len(conv_scores)}, nonconv_n={len(nonconv_scores)})")

    # Save
    report = {
        "engine": "V5",
        "backtest_period": f"{bt_start} to {bt_end}",
        "bt_summary": {k: v for k, v in bt.items() if not isinstance(v, (list, dict)) or k in ('window_coverage',)},
        "wf_summary": {k: v for k, v in wf.items() if k != 'folds'},
        "cohens_d": round(cd, 4),
        "conv_scores_n": len(conv_scores),
        "nonconv_scores_n": len(nonconv_scores),
    }
    out = Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions/v5_baseline_report.json")
    out.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nV5 baseline saved to: {out}")

if __name__ == "__main__":
    main()
