#!/usr/bin/env python3
"""Full V6 backtest + walk-forward. Run as background task."""
import sys
import time
import json
from datetime import date

sys.path.insert(0, "/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions")
from temporal_prediction_engine_v6 import TemporalEngineV6

engine = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)

BT_START = date(2020, 1, 1)
BT_END = date.today()
days = (BT_END - BT_START).days + 1

print(f"V6 Full Backtest: {BT_START} to {BT_END} ({days} days, {len(engine.get_all_ids())} windows)")
sys.stdout.flush()

t0 = time.time()
bt = engine.backtest(BT_START, BT_END)
bt_time = time.time() - t0
print(f"Backtest: {bt_time:.1f}s")
sys.stdout.flush()

# Save backtest
import pathlib
out = pathlib.Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions")
(out / "backtest_data_v24.json").write_text(json.dumps(bt, indent=2, default=str))
print(f"Saved backtest_data_v24.json")

# Walk-forward
print(f"Walk-forward...")
sys.stdout.flush()
t0 = time.time()
wf = engine.walk_forward(BT_START, BT_END, train_days=90, test_days=30, step_days=30)
wf_time = time.time() - t0
print(f"Walk-forward: {wf_time:.1f}s")

(out / "walk_forward_v24.json").write_text(json.dumps(wf, indent=2))
print(f"Saved walk_forward_v24.json")

# Summary
print(f"\n=== V6 FULL RESULTS ===")
print(f"Backtest days: {bt['total_days']}")
print(f"Active: {bt['active_pct']:.1%}")
print(f"Convergence: {bt['convergence_pct']:.1%}")
print(f"Critical: {bt['critical_days']}")
print(f"High: {bt['high_days']}")
print(f"Total signals: {bt['total_signals']}")
print(f"Avg active windows: {bt['avg_active_windows']:.2f}")
print(f"Cohen's d: {bt['cohens_d']:.4f}")
if bt.get('statistical_tests'):
    print(f"P-value: {bt['statistical_tests']['binomial']['p_value']:.6f}")
print(f"\nWalk-forward folds: {wf['fold_count']}")
print(f"Test σ: {wf['std_test_conv']:.4f}")
print(f"Zero folds: {wf['zero_fold_count']}")
print(f"Stable: {wf['is_stable']}")
print(f"Total CRITICAL (WF): {wf['total_critical']}")
print(f"Total HIGH (WF): {wf['total_high']}")
print(f"\nTarget WF σ ≤0.18: {'✓' if wf['std_test_conv'] <= 0.18 else '✗'} ({wf['std_test_conv']:.4f})")
print(f"Target zero-folds ≤3: {'✓' if wf['zero_fold_count'] <= 3 else '✗'} ({wf['zero_fold_count']})")
print(f"Total time: {bt_time + wf_time:.1f}s")

# Output summary JSON for the caller
summary = {
    "backtest": {
        "active_pct": bt["active_pct"],
        "convergence_pct": bt["convergence_pct"],
        "critical_days": bt["critical_days"],
        "high_days": bt["high_days"],
        "total_signals": bt["total_signals"],
        "avg_active_windows": bt["avg_active_windows"],
        "cohens_d": bt["cohens_d"],
        "p_value": bt.get("statistical_tests", {}).get("binomial", {}).get("p_value", 1.0),
    },
    "walk_forward": {
        "fold_count": wf["fold_count"],
        "std_test_conv": wf["std_test_conv"],
        "zero_fold_count": wf["zero_fold_count"],
        "is_stable": wf["is_stable"],
        "total_critical": wf["total_critical"],
        "total_high": wf["total_high"],
    },
    "bt_time": bt_time,
    "wf_time": wf_time,
}
print(f"\n__SUMMARY__:{json.dumps(summary)}")
