#!/usr/bin/env python3
"""Run V5 vs V6 comparison for Cohen's d, WF sigma, zero-folds."""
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

    # ===== V5 =====
    print("=" * 70)
    print("V5 BASELINE")
    print("=" * 70)
    engine_v5 = TemporalEngineV5()

    # Walk-forward
    wf_v5 = engine_v5.walk_forward(bt_start, bt_end)
    sigma_v5 = wf_v5['std_test_conv']
    zf_v5 = wf_v5['zero_fold_count']
    print(f"  WF: folds={wf_v5['fold_count']} sigma={sigma_v5:.4f} zero_folds={zf_v5}")
    for f in wf_v5['folds']:
        print(f"    Fold {f['fold']}: test_conv={f['test_conv_pct']}% critical={f['critical']}")

    # Scores for Cohen's d
    print(f"  Extracting V5 scores ({days_total} days)...")
    conv_v5, nonconv_v5 = [], []
    for i in range(days_total):
        d = bt_start + timedelta(days=i)
        ph = engine_v5.all_phases(d)
        active = [w for w, p in ph.items() if p['is_active']]
        scores = [engine_v5.score_v5(w, d, active, ph) for w in V5_WINDOWS]
        ms = max(scores) if scores else 0
        (conv_v5 if len(active) >= 2 else nonconv_v5).append(ms)

    cd_v5 = cohens_d(conv_v5, nonconv_v5)
    print(f"  Cohen's d: {cd_v5:.4f}")

    # ===== V6 =====
    print()
    print("=" * 70)
    print("V6")
    print("=" * 70)
    engine_v6 = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)

    wf_v6 = engine_v6.walk_forward(bt_start, bt_end)
    sigma_v6 = wf_v6['std_test_conv']
    zf_v6 = wf_v6['zero_fold_count']
    print(f"  WF: folds={wf_v6['fold_count']} sigma={sigma_v6:.4f} zero_folds={zf_v6}")
    for f in wf_v6['folds']:
        print(f"    Fold {f['fold']}: test_conv={f['test_conv_pct']}% critical={f['critical']}")

    print(f"  Extracting V6 scores ({days_total} days)...")
    conv_v6, nonconv_v6 = [], []
    for i in range(days_total):
        d = bt_start + timedelta(days=i)
        ph = engine_v6.all_phases(d)
        active = [w for w, p in ph.items() if p['is_active']]
        scores, _ = engine_v6.score_all(d, ph)
        ms = max(s['score'] for s in scores.values()) if scores else 0
        (conv_v6 if len(active) >= 2 else nonconv_v6).append(ms)

    cd_v6 = cohens_d(conv_v6, nonconv_v6)
    print(f"  Cohen's d: {cd_v6:.4f}")

    # ===== COMPARISON =====
    print()
    print("=" * 70)
    print("V5 vs V6 COMPARISON")
    print("=" * 70)
    print(f"  WF sigma:     V5={sigma_v5:.4f} -> V6={sigma_v6:.4f}  (target<=0.18)  {'PASS' if sigma_v6 <= 0.18 else 'FAIL'}")
    print(f"  Zero-folds:   V5={zf_v5} -> V6={zf_v6}  (target<=3)  {'PASS' if zf_v6 <= 3 else 'FAIL'}")
    print(f"  Cohen's d:    V5={cd_v5:.4f} -> V6={cd_v6:.4f}  delta={cd_v6-cd_v5:+.4f}  (target>=+0.1698)  {'PASS' if (cd_v6-cd_v5) >= 0.1698 else 'FAIL'}")

    report = {
        "comparison_date": date.today().isoformat(),
        "period": f"{bt_start} to {bt_end}",
        "days": days_total,
        "v5": {
            "wf_sigma": sigma_v5,
            "wf_zero_folds": zf_v5,
            "wf_fold_count": wf_v5['fold_count'],
            "cohens_d": round(cd_v5, 4),
            "conv_n": len(conv_v5),
            "nonconv_n": len(nonconv_v5),
        },
        "v6": {
            "wf_sigma": sigma_v6,
            "wf_zero_folds": zf_v6,
            "wf_fold_count": wf_v6['fold_count'],
            "cohens_d": round(cd_v6, 4),
            "conv_n": len(conv_v6),
            "nonconv_n": len(nonconv_v6),
        },
        "improvement": {
            "sigma_reduction": round(sigma_v5 - sigma_v6, 4),
            "zero_fold_reduction": zf_v5 - zf_v6,
            "cohens_d_improvement": round(cd_v6 - cd_v5, 4),
        },
        "targets": {
            "sigma_le_0.18": {"target": 0.18, "v6": sigma_v6, "pass": sigma_v6 <= 0.18},
            "zero_folds_le_3": {"target": 3, "v6": zf_v6, "pass": zf_v6 <= 3},
            "cohens_d_ge_0.1698": {"target": 0.1698, "delta": round(cd_v6 - cd_v5, 4), "pass": (cd_v6 - cd_v5) >= 0.1698},
        }
    }

    out = PRED_DIR / "v5_v6_comparison.json"
    out.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nSaved: {out}")

if __name__ == "__main__":
    main()
