#!/usr/bin/env python3
"""Quick backtest comparing amp-amp on 90-day window."""
import sys, os, time, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'predictions'))
from temporal_prediction_engine_v6 import TemporalEngineV6
from datetime import date, timedelta

BT_START = date(2026, 3, 1)
BT_END = date(2026, 6, 4)
BACKTEST_DAYS = (BT_END - BT_START).days + 1

def run_backtest(engine, label):
    print(f"\n{label}")
    print(f"Period: {BT_START} to {BT_END} ({BACKTEST_DAYS} days)")
    
    t0 = time.time()
    scores_list = []
    conv_scores = []
    nonconv_scores = []
    critical_days = 0
    high_days = 0
    total_active = 0
    max_active = 0
    amp_amp_active_days = 0
    
    current = BT_START
    for i in range(BACKTEST_DAYS):
        phases = engine.all_phases(current)
        active = [w for w, p in phases.items() if p["is_active"]]
        n_active = len(active)
        total_active += n_active
        max_active = max(max_active, n_active)
        
        scores, dr = engine.score_all(current, phases)
        max_score = max(s["score"] for s in scores.values()) if scores else 0
        scores_list.append(max_score)
        
        # Check if any amp-amp pair is both active and near peak
        amps_active = [w for w in active if w in {222,333,444,555,777,888,999}]
        for j, a1 in enumerate(amps_active):
            for a2 in amps_active[j+1:]:
                p1 = phases[a1]["position_ratio"]
                p2 = phases[a2]["position_ratio"]
                d1 = abs(p1 - 0.5) * 2
                d2 = abs(p2 - 0.5) * 2
                if d1 <= 0.3 and d2 <= 0.3:
                    amp_amp_active_days += 1
                    break
            else:
                continue
            break
        
        if n_active >= 2:
            conv_scores.append(max_score)
            if max_score >= 0.85:
                critical_days += 1
            elif max_score >= 0.70:
                high_days += 1
        else:
            nonconv_scores.append(max_score)
        
        current += timedelta(days=1)
    
    elapsed = time.time() - t0
    
    mean_score = sum(scores_list) / len(scores_list) if scores_list else 0
    conv_mean = sum(conv_scores) / len(conv_scores) if conv_scores else 0
    nonconv_mean = sum(nonconv_scores) / len(nonconv_scores) if nonconv_scores else 0
    
    if conv_scores and nonconv_scores:
        n1, n2 = len(conv_scores), len(nonconv_scores)
        m1, m2 = conv_mean, nonconv_mean
        v1 = sum((x-m1)**2 for x in conv_scores) / (n1-1) if n1 > 1 else 0
        v2 = sum((x-m2)**2 for x in nonconv_scores) / (n2-1) if n2 > 1 else 0
        ps = math.sqrt(((n1-1)*v1 + (n2-1)*v2) / (n1+n2-2)) if (n1+n2-2) > 0 else 0
        cohens_d = (m1-m2)/ps if ps > 0 else 0
    else:
        cohens_d = 0
    
    conv_pct = len(conv_scores) / BACKTEST_DAYS if BACKTEST_DAYS > 0 else 0
    avg_active = total_active / BACKTEST_DAYS if BACKTEST_DAYS > 0 else 0
    
    print(f"  Time: {elapsed:.1f}s | Active: {conv_pct:.1%} | CRIT: {critical_days} | HIGH: {high_days}")
    print(f"  Avg active: {avg_active:.2f} | Max active: {max_active}")
    print(f"  Conv mean: {conv_mean:.4f} | Nonconv: {nonconv_mean:.4f} | Cohen's d: {cohens_d:.4f}")
    print(f"  Amp-amp peak days: {amp_amp_active_days}")
    
    return {
        "label": label, "elapsed": elapsed, "conv_pct": conv_pct,
        "critical": critical_days, "high": high_days, "avg_active": avg_active,
        "conv_mean": conv_mean, "nonconv_mean": nonconv_mean, "cohens_d": cohens_d,
        "amp_amp_days": amp_amp_active_days,
    }

# Test 1: Full V6 with amp-amp
e_full = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)
r1 = run_backtest(e_full, "V6 Full (amp-core + amp-amp)")

# Test 2: V6 amp-core only
import temporal_prediction_engine_v6 as eng
saved = eng.AMP_AMP_INTERACTIONS
eng.AMP_AMP_INTERACTIONS = {}
e_core = TemporalEngineV6(use_regime=True, use_external=False, use_amp=True)
r2 = run_backtest(e_core, "V6 Amp-Core Only")
eng.AMP_AMP_INTERACTIONS = saved

# Test 3: No amplification
e_no = TemporalEngineV6(use_regime=True, use_external=False, use_amp=False)
r3 = run_backtest(e_no, "V6 No Amplification")

print(f"\n{'='*50}")
print("DELTA: Amp-Amp vs Amp-Core Only")
print(f"  Cohen's d: {r1['cohens_d'] - r2['cohens_d']:+.4f}")
print(f"  CRITICAL:  {r1['critical'] - r2['critical']:+d}")
print(f"  Conv mean: {r1['conv_mean'] - r2['conv_mean']:+.4f}")

print(f"\nDELTA: Full vs No Amp")
print(f"  Cohen's d: {r1['cohens_d'] - r3['cohens_d']:+.4f}")
print(f"  CRITICAL:  {r1['critical'] - r3['critical']:+d}")
print(f"  Conv mean: {r1['conv_mean'] - r3['conv_mean']:+.4f}")

print("\n=== Done ===")
