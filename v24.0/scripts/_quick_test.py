#!/usr/bin/env python3
"""Quick validation: 30-day backtest of Engine V6"""
import sys
import time
import json
from datetime import date

sys.path.insert(0, "/home/avalonas/.hermes/GOURMET/GourmetVault/v24.0/predictions")
from temporal_prediction_engine_v6 import TemporalEngineV6

engine = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)
print(f"Total windows: {len(engine.get_all_ids())}")

# Quick test: 90 days
start = date(2026, 3, 1)
end = date(2026, 6, 4)
days = (end - start).days + 1
print(f"Backtest: {start} to {end} ({days} days)")

t0 = time.time()
bt = engine.backtest(start, end)
elapsed = time.time() - t0

print(f"\nBacktest completed in {elapsed:.1f}s ({elapsed/days*1000:.1f}ms/day)")
print(f"  Active: {bt['active_pct']:.1%}")
print(f"  Convergence: {bt['convergence_pct']:.1%}")
print(f"  Critical: {bt['critical_days']}  High: {bt['high_days']}")
print(f"  Cohen's d: {bt['cohens_d']:.4f}")
print(f"  Avg active windows: {bt['avg_active_windows']:.2f}")

# Walk-forward
print(f"\nWalk-forward...")
t0 = time.time()
wf = engine.walk_forward(start, end, train_days=30, test_days=15, step_days=15)
elapsed_wf = time.time() - t0

print(f"Walk-forward: {elapsed_wf:.1f}s")
print(f"  Folds: {wf['fold_count']}")
print(f"  Test σ: {wf['std_test_conv']:.4f}")
print(f"  Zero folds: {wf['zero_fold_count']}")
print(f"  Stable: {wf['is_stable']}")

# Speed estimate for full backtest
est_full = elapsed / days * 2347
print(f"\nEstimated full backtest (2347 days): {est_full:.0f}s ({est_full/60:.1f}min)")
