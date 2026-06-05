#!/usr/bin/env python3
"""V6 validation script — produces metrics for the v24.0 validation report."""
import json
import sys
import math
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from temporal_prediction_engine_v6 import TemporalEngineV6

PRED_DIR = Path(__file__).parent

def main():
    print("=" * 70)
    print("V6 VALIDATION — v24.0 Temporal Engine V6")
    print("=" * 70)

    # --- Full backtest ---
    engine = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)
    bt_start = date(2025, 12, 1)
    bt_end = date.today()
    print(f"\n[1] BACKTEST: {bt_start} to {bt_end}")
    bt = engine.backtest(bt_start, bt_end, regime_adjusted=True)

    print(f"  Active days:    {bt['active_pct']:.1%}")
    print(f"  Conv days:      {bt['convergence_pct']:.1%}")
    print(f"  Critical days:  {bt['critical_days']}")
    print(f"  High days:      {bt['high_days']}")
    print(f"  Total signals:  {bt['total_signals']}")
    print(f"  Total windows:  {bt['total_windows']}")
    # avg_active_windows is a string "X.XXX" — convert to float
    aaw = bt.get('avg_active_windows', 0)
    if isinstance(aaw, str):
        aaw = float(aaw)
    print(f"  Avg active W:   {aaw:.3f}")
    maw = bt.get('max_active_windows', 0)
    if isinstance(maw, str):
        maw = int(maw)
    print(f"  Max active W:   {maw}")

    cd = bt.get('cohens_d', 0.0)
    if isinstance(cd, str):
        cd = float(cd)
    print(f"  Cohen's d:      {cd:.4f}")

    # Window coverage
    wc = bt.get('window_coverage', {})
    pass_count = sum(1 for v in wc.values() if v.get('status') == 'PASS')
    warn_count = sum(1 for v in wc.values() if v.get('status') == 'WARN')
    print(f"  Window coverage: {pass_count} PASS / {warn_count} WARN / {len(wc)} total")

    # Statistical tests
    st = bt.get('statistical_tests', {})
    if st:
        bp = st.get('binomial', {}).get('p_value', 1.0)
        if isinstance(bp, str):
            bp = float(bp)
        print(f"  Binomial p-val: {bp:.6f}")
        rp = st.get('runs_test', {}).get('p_value', 1.0)
        if isinstance(rp, str):
            rp = float(rp)
        print(f"  Runs test p-val: {rp:.6f}")

    # --- Walk-forward ---
    print(f"\n[2] WALK-FORWARD: {bt_start} to {bt_end} (90d train / 30d test / 30d step)")
    wf = engine.walk_forward(bt_start, bt_end)
    print(f"  Folds:           {wf['fold_count']}")
    print(f"  Avg train conv:  {wf['avg_train_conv']:.1f}%")
    print(f"  Avg test conv:   {wf['avg_test_conv']:.1f}%")
    print(f"  Test conv sigma: {wf['std_test_conv']:.4f}")
    print(f"  Is stable:       {wf['is_stable']}")
    print(f"  Zero-conv folds: {wf['zero_fold_count']}")
    print(f"  Total critical:  {wf['total_critical']}")
    print(f"  Total high:      {wf['total_high']}")

    for f in wf['folds']:
        print(f"    Fold {f['fold']}: {f['test_period']} | "
              f"test_conv={f['test_conv_pct']:.1f}% | "
              f"critical={f['critical']} high={f['high']} | "
              f"max_active={f['max_active']}")

    # --- TARGET COMPARISON ---
    print(f"\n[3] TARGET COMPARISON (V5 baseline vs V6 achieved)")
    print(f"  WF sigma:     V5=0.27  target<=0.18  V6={wf['std_test_conv']:.4f}  "
          f"{'PASS' if wf['std_test_conv'] <= 0.18 else 'FAIL'}")
    print(f"  Zero-folds:   V5=6     target<=3     V6={wf['zero_fold_count']}      "
          f"{'PASS' if wf['zero_fold_count'] <= 3 else 'FAIL'}")
    print(f"  Cohen's d:    target +0.1698 over V5 (needs V5 baseline)")

    # --- WINDOW COVERAGE DETAIL ---
    print(f"\n[4] WINDOW COVERAGE DETAIL")
    for w in sorted(wc.keys(), key=lambda x: int(x) if str(x).isdigit() else 0):
        v = wc[w]
        print(f"  {str(w).rjust(3)}d: coverage={v['coverage']:.4f} target={v['target']:.4f} [{v['status']}]")

    # --- Save validation report ---
    report = {
        "validation_date": date.today().isoformat(),
        "engine": "V6",
        "version": "v24.0",
        "backtest": {
            "period": f"{bt_start} to {bt_end}",
            "total_days": bt['total_days'],
            "active_pct": bt['active_pct'],
            "convergence_pct": bt['convergence_pct'],
            "critical_days": bt['critical_days'],
            "high_days": bt['high_days'],
            "total_signals": bt['total_signals'],
            "avg_active_windows": aaw,
            "max_active_windows": maw,
            "cohens_d": cd,
            "window_pass": pass_count,
            "window_warn": warn_count,
        },
        "walk_forward": {
            "fold_count": wf['fold_count'],
            "avg_train_conv_pct": wf['avg_train_conv'],
            "avg_test_conv_pct": wf['avg_test_conv'],
            "sigma": wf['std_test_conv'],
            "is_stable": wf['is_stable'],
            "zero_fold_count": wf['zero_fold_count'],
            "total_critical": wf['total_critical'],
            "total_high": wf['total_high'],
        },
        "target_comparison": {
            "wf_sigma": {"v5": 0.27, "target": 0.18, "v6": wf['std_test_conv'],
                         "pass": wf['std_test_conv'] <= 0.18},
            "zero_folds": {"v5": 6, "target_max": 3, "v6": wf['zero_fold_count'],
                           "pass": wf['zero_fold_count'] <= 3},
            "cohens_d_target": 0.1698,
            "cohens_d_note": "V5 baseline needed for comparison",
        },
        "window_coverage": {str(k): v for k, v in wc.items()},
    }

    out_path = PRED_DIR / "v6_validation_report.json"
    with open(out_path, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\n[5] Validation report saved to: {out_path}")

    # Also save the full walk-forward data
    wf_path = PRED_DIR / "walk_forward_v24_detailed.json"
    with open(wf_path, 'w') as f:
        json.dump(wf, f, indent=2, default=str)
    print(f"    Detailed WF data saved to: {wf_path}")

    print("\n" + "=" * 70)
    print("V6 VALIDATION COMPLETE")
    print("=" * 70)

if __name__ == "__main__":
    main()
