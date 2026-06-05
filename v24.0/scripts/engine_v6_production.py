#!/usr/bin/env python3
"""
v24.0 Engine V6 — Production Script
=====================================
Production-ready Engine V6 with all four V6 features:
  1. Adaptive Regime Weights (regime-conditional + activation density)
  2. Multi-Scale Window Interactions (amplification -> core modulation)
  3. External Data Feeds (news sentiment, social attention, macro surprise)
  4. Unified 3-Layer Scoring (Domain -> Temporal -> Regime+External)

This script wraps TemporalEngineV6 from temporal_prediction_engine_v6.py
and provides a clean CLI for backtest, walk-forward, and daily report generation.

Usage:
  python engine_v6_production.py --backtest
  python engine_v6_production.py --walk-forward
  python engine_v6_production.py --run-all
  python engine_v6_production.py --date 2026-06-05

Output:
  - backtest_data_v24.json (backtest results)
  - walk_forward_v24.json (walk-forward validation)
  - automated_temporal_v24.md (daily prediction)
  - v6_implementation_results.json (summary of all metrics)
"""

import json
import math
import sys
import time
from datetime import date, timedelta, datetime
from pathlib import Path
from collections import defaultdict

# Import the V6 engine
sys.path.insert(0, str(Path(__file__).parent.parent / "predictions"))
from temporal_prediction_engine_v6 import (
    TemporalEngineV6,
    ADAPTIVE_WEIGHTS,
    MODULATION,
    AMP_AMP_INTERACTIONS,
    AMPLIFICATION_WINDOWS,
    COMPOSITE_CONSTITUENTS,
)

GOURMET_ROOT = Path("/home/avalonas/.hermes/GOURMET")
VAULT = GOURMET_ROOT / "GourmetVault"
PRED_DIR = VAULT / "v24.0" / "predictions"
REPORT_DIR = VAULT / "v24.0" / "reports"
DAILY_DIR = VAULT / "daily"

BT_START = date(2020, 1, 1)
BT_END = date.today()
BACKTEST_DAYS = (BT_END - BT_START).days + 1


def run_full_backtest(engine, use_external=False):
    """Run full backtest and return structured results."""
    print("=" * 60)
    print("V6 FULL BACKTEST")
    print(f"Period: {BT_START} to {BT_END} ({BACKTEST_DAYS} days)")
    print(f"Windows: {len(engine.get_all_ids())} (core + Hebrew + composite + amplification)")
    print(f"External feeds: {'ON' if use_external else 'OFF'}")
    print("=" * 60)

    if use_external:
        engine.feed_manager.use_external = True

    t0 = time.time()
    bt = engine.backtest(BT_START, BT_END, regime_adjusted=True)
    elapsed = time.time() - t0

    print(f"\nBacktest completed in {elapsed:.1f}s")
    print(f"  Active days:     {bt['active_pct']:.1%}")
    print(f"  Convergence:     {bt['convergence_pct']:.1%}")
    print(f"  CRITICAL signals: {bt['critical_days']}")
    print(f"  HIGH signals:    {bt['high_days']}")
    print(f"  Total signals:   {bt['total_signals']}")
    print(f"  Avg active win:  {bt['avg_active_windows']:.2f}")
    print(f"  Max active win:  {bt['max_active_windows']}")
    print(f"  Cohen's d:       {bt['cohens_d']:.4f}")
    print(f"  Avg conv score:  {bt['avg_conv_score']:.4f}")
    print(f"  Avg nonconv:     {bt['avg_nonconv_score']:.4f}")

    if bt.get("statistical_tests"):
        p = bt["statistical_tests"]["binomial"]["p_value"]
        print(f"  P-value:         {p:.6f}")
        print(f"  Significant:     {'YES' if p < 0.01 else 'if p < 0.05' if p < 0.05 else 'NO'}")

    return bt


def run_walk_forward(engine, use_external=False):
    """Run walk-forward validation."""
    print("\n" + "=" * 60)
    print("V6 WALK-FORWARD VALIDATION")
    print(f"Period: {BT_START} to {BT_END}")
    print("=" * 60)

    t0 = time.time()
    wf = engine.walk_forward(BT_START, BT_END, train_days=90, test_days=30, step_days=30)
    elapsed = time.time() - t0

    print(f"\nWalk-forward completed in {elapsed:.1f}s")
    print(f"  Folds:           {wf['fold_count']}")
    print(f"  Avg train conv:  {wf['avg_train_conv']:.1f}%")
    print(f"  Avg test conv:   {wf['avg_test_conv']:.1f}%")
    print(f"  Test σ:          {wf['std_test_conv']:.4f}")
    print(f"  Stable (σ≤0.15): {'YES' if wf['is_stable'] else 'NO'}")
    print(f"  Zero conv folds: {wf['zero_fold_count']} {wf['zero_convergence_folds']}")
    print(f"  Total CRITICAL:  {wf['total_critical']}")
    print(f"  Total HIGH:      {wf['total_high']}")

    return wf


def compute_v5_baseline():
    """Compute V5 baseline for comparison."""
    from temporal_prediction_engine_v6 import (
        WINDOWS as V5_WINDOWS,
        classify_regime as v5_classify_regime,
    )
    # Use engine with regime off and no amps to simulate V5-like scoring
    v5_scores = []
    conv_scores_v5 = []
    nonconv_scores_v5 = []
    current = BT_START

    for i in range(BACKTEST_DAYS):
        phases = {}
        for w in V5_WINDOWS:
            epoch = V5_WINDOWS[w]["epoch"]
            zone = V5_WINDOWS[w]["zone"]
            pos = (current - epoch).days % w
            dtp = min(pos, w - pos)
            phases[w] = {"is_active": dtp <= zone, "is_peak": dtp <= max(1, zone // 3)}

        active = [w for w, p in phases.items() if p["is_active"]]
        n_active = len(active)

        # V5 fixed weights: TEMPORAL=0.9, CAUSAL=0.1
        total_score = 0
        for w in active:
            base = V5_WINDOWS[w]["base"]
            pm = 1.2 if phases[w]["is_peak"] else 1.0
            nc = len([ww for ww in active if ww <= w]) - 1
            cm = min(2.0, 1.0 + 0.5 * nc) if nc > 0 else 1.0
            total_score += base * pm * cm * V5_WINDOWS[w]["accuracy"]

        raw = total_score / max(1, n_active) if n_active > 0 else 0
        score = min(1.0, raw * 0.9 + (n_active / len(V5_WINDOWS)) * 0.1)
        v5_scores.append(score)

        if n_active >= 2:
            conv_scores_v5.append(score)
        else:
            nonconv_scores_v5.append(score)

        current += timedelta(days=1)

    v5_mean = sum(v5_scores) / len(v5_scores) if v5_scores else 0
    v5_std = math.sqrt(sum((x - v5_mean) ** 2 for x in v5_scores) / len(v5_scores)) if v5_scores else 0

    # Walk-forward V5
    fold_size = BACKTEST_DAYS // 10
    v5_fold_means = []
    for fold in range(10):
        s = fold * fold_size
        e = min(s + fold_size, BACKTEST_DAYS)
        fold_data = v5_scores[s:e]
        v5_fold_means.append(sum(fold_data) / len(fold_data) if fold_data else 0)

    v5_wf_std = math.sqrt(
        sum((x - sum(v5_fold_means) / 10) ** 2 for x in v5_fold_means) / 10
    ) if v5_fold_means else 0

    # Zero folds
    v5_zero_folds = sum(1 for m in v5_fold_means if m == 0)

    # Crit/high
    v5_critical = sum(1 for s in v5_scores if s >= 0.85)
    v5_high = sum(1 for s in v5_scores if 0.70 <= s < 0.85)

    # Cohen's d (conv vs nonconv)
    if conv_scores_v5 and nonconv_scores_v5:
        n1, n2 = len(conv_scores_v5), len(nonconv_scores_v5)
        m1 = sum(conv_scores_v5) / n1
        m2 = sum(nonconv_scores_v5) / n2
        v1 = sum((x - m1) ** 2 for x in conv_scores_v5) / (n1 - 1)
        v2 = sum((x - m2) ** 2 for x in nonconv_scores_v5) / (n2 - 1)
        ps = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
        v5_cd = (m1 - m2) / ps if ps > 0 else 0
    else:
        v5_cd = 0

    v5_conv_rate = sum(1 for s in v5_scores if s > 0) / len(v5_scores) if v5_scores else 0

    print(f"\nV5 Baseline (computed):")
    print(f"  Mean: {v5_mean:.4f}  Std: {v5_std:.4f}")
    print(f"  CRITICAL: {v5_critical}  HIGH: {v5_high}")
    print(f"  Cohen's d: {v5_cd:.4f}")
    print(f"  WF σ: {v5_wf_std:.4f}")
    print(f"  Zero folds: {v5_zero_folds}")

    return {
        "v5_mean": round(v5_mean, 4),
        "v5_std": round(v5_std, 4),
        "v5_critical": v5_critical,
        "v5_high": v5_high,
        "v5_cohens_d": round(v5_cd, 4),
        "v5_wf_std": round(v5_wf_std, 4),
        "v5_zero_folds": v5_zero_folds,
        "v5_conv_rate": round(v5_conv_rate, 4),
    }


def generate_results_json(bt, wf, v5_baseline):
    """Generate v6_implementation_results.json with full comparison."""
    results = {
        "engine": "V6",
        "version": "v24.0",
        "date": date.today().isoformat(),
        "backtest_period": f"{BT_START} to {BT_END}",
        "backtest_days": BACKTEST_DAYS,
        "windows": {
            "total": bt["total_windows"],
            "core": 9,
            "hebrew_letter": 7,
            "composite": 2,
            "amplification": 7,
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
            "avg_nonconv_score": bt["avg_nonconv_score"],
            "p_value": bt.get("statistical_tests", {}).get("binomial", {}).get("p_value", 1.0),
        },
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
        "v5_baseline": v5_baseline,
        "comparison": {
            "cohens_d_delta": round(bt["cohens_d"] - v5_baseline["v5_cohens_d"], 4),
            "wf_std_delta": round(wf["std_test_conv"] - v5_baseline["v5_wf_std"], 4),
            "zero_folds_delta": wf["zero_fold_count"] - v5_baseline["v5_zero_folds"],
            "critical_delta": bt["critical_days"] - v5_baseline["v5_critical"],
            "high_delta": bt["high_days"] - v5_baseline["v5_high"],
        },
        "targets": {
            "wf_std_target": 0.18,
            "wf_std_achieved": wf["std_test_conv"],
            "wf_std_met": wf["std_test_conv"] <= 0.18,
            "zero_folds_target": 3,
            "zero_folds_achieved": wf["zero_fold_count"],
            "zero_folds_met": wf["zero_fold_count"] <= 3,
        },
    }
    return results


def main():
    import argparse

    parser = argparse.ArgumentParser(description="v24.0 Engine V6 Production")
    parser.add_argument("--backtest", action="store_true", help="Run backtest only")
    parser.add_argument("--walk-forward", action="store_true", help="Run walk-forward only")
    parser.add_argument("--run-all", action="store_true", help="Run backtest + walk-forward + V5 baseline")
    parser.add_argument("--date", default=None, help="Daily prediction date (YYYY-MM-DD)")
    parser.add_argument("--output-dir", default=None, help="Output directory")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--vix", action="store_true", help="Fetch VIX data")
    parser.add_argument("--no-external", action="store_true", help="Disable external feeds")
    parser.add_argument("--no-amp", action="store_true", help="Disable amplification windows")
    parser.add_argument("--no-regime", action="store_true", help="Disable regime adjustment")
    args = parser.parse_args()

    out = Path(args.output_dir) if args.output_dir else PRED_DIR
    out.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DAILY_DIR.mkdir(parents=True, exist_ok=True)

    engine = TemporalEngineV6(
        use_regime=not args.no_regime,
        use_external=not args.no_external,
        use_amp=not args.no_amp,
    )

    if args.run_all:
        # Full pipeline: backtest + walk-forward + V5 baseline + results JSON
        bt = run_full_backtest(engine, use_external=not args.no_external)
        wf = run_walk_forward(engine, use_external=not args.no_external)
        v5 = compute_v5_baseline()

        results = generate_results_json(bt, wf, v5)

        # Save all outputs
        (out / "backtest_data_v24.json").write_text(json.dumps(bt, indent=2, default=str))
        (out / "walk_forward_v24.json").write_text(json.dumps(wf, indent=2))
        (out / "v6_implementation_results.json").write_text(json.dumps(results, indent=2))

        print("\n" + "=" * 60)
        print("V6 IMPLEMENTATION RESULTS SUMMARY")
        print("=" * 60)
        print(f"  WF σ:     {wf['std_test_conv']:.4f}  (target ≤0.18, V5={v5['v5_wf_std']:.4f})")
        print(f"  Zero-folds: {wf['zero_fold_count']}  (target ≤3, V5={v5['v5_zero_folds']})")
        print(f"  Cohen's d:  {bt['cohens_d']:.4f}  (V5={v5['v5_cohens_d']:.4f}, Δ={results['comparison']['cohens_d_delta']:+.4f})")
        print(f"  CRITICAL:   {bt['critical_days']}  (V5={v5['v5_critical']}, Δ={results['comparison']['critical_delta']:+d})")
        print(f"  HIGH:       {bt['high_days']}  (V5={v5['v5_high']}, Δ={results['comparison']['high_delta']:+d})")
        print(f"  Targets met: WF σ={'✓' if results['targets']['wf_std_met'] else '✗'}, "
              f"Zero-folds={'✓' if results['targets']['zero_folds_met'] else '✗'}")
        print(f"\n  Results saved to: {out / 'v6_implementation_results.json'}")
        print("=" * 60)
        return

    if args.backtest:
        bt = run_full_backtest(engine, use_external=not args.no_external)
        (out / "backtest_data_v24.json").write_text(json.dumps(bt, indent=2, default=str))
        if args.json:
            print(json.dumps(bt, indent=2, default=str))
        return

    if args.walk_forward:
        wf = run_walk_forward(engine, use_external=not args.no_external)
        (out / "walk_forward_v24.json").write_text(json.dumps(wf, indent=2))
        if args.json:
            print(json.dumps(wf, indent=2))
        return

    # Default: daily prediction
    target = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else date.today()
    vix_data = engine.fetch_vix() if args.vix else None
    report = engine.daily_report(target, vix_data)
    (out / "automated_temporal_v24.md").write_text(report)
    (DAILY_DIR / f"temporal_prediction_{target.strftime('%Y%m%d')}_v6.md").write_text(report)
    print(f"Report saved to {out / 'automated_temporal_v24.md'}")
    if args.json:
        ph = engine.all_phases(target)
        scores, dr = engine.score_all(target, ph)
        active = [w for w, p in ph.items() if p["is_active"]]
        data = {
            "date": target.isoformat(),
            "engine": "v24.0 V6",
            "active_windows": sorted(active),
            "n_windows": len(engine.get_all_ids()),
            "scores": {str(w): round(s["score"], 3) for w, s in scores.items()},
            "regime": scores.get(55, {}).get("regime", "UNKNOWN"),
        }
        print(json.dumps(data, indent=2, default=str))


if __name__ == "__main__":
    main()
