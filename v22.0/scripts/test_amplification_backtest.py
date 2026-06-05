#!/usr/bin/env python3
"""
v22.0_005 Part 3: Full backtest with optimized epochs.
Tests 222d and 888d windows integrated into the full engine backtest.
"""

import json
import math
from datetime import date, timedelta
from collections import defaultdict

# ─── Configuration ──────────────────────────────────────────────────────────

# Core windows
WINDOW_EPOCHS = {
    55: date(2024, 1, 11), 56: date(2024, 1, 12), 100: date(2024, 1, 20),
    111: date(2024, 3, 4), 124: date(2024, 2, 1), 127: date(2024, 1, 27),
    138: date(2024, 4, 1), 279: date(2024, 6, 1), 666: date(2025, 8, 1),
}

WINDOWS = {
    55:  {"name": "ACTIVATION",     "symbol": "55",  "base": 0.90, "accuracy": 0.88},
    56:  {"name": "CONFIRMATION",   "symbol": "56",  "base": 0.88, "accuracy": 0.78},
    100: {"name": "AUTHORITY",      "symbol": "100", "base": 0.80, "accuracy": 0.85},
    111: {"name": "AWAKENING",      "symbol": "111", "base": 0.85, "accuracy": 0.82},
    124: {"name": "BRIDGE",         "symbol": "124", "base": 0.92, "accuracy": 0.85},
    127: {"name": "ENFORCEMENT",    "symbol": "127", "base": 0.82, "accuracy": 0.85},
    138: {"name": "BRIDGE_PLUS",    "symbol": "138", "base": 0.75, "accuracy": 0.85},
    279: {"name": "TURNING",        "symbol": "279", "base": 0.78, "accuracy": 0.75},
    666: {"name": "BIBO_COMPLETION","symbol": "666", "base": 0.81, "accuracy": 0.81},
}

# Amplification windows with OPTIMIZED epochs
AMPLIFICATION_EPOCHS = {
    222: date(2020, 4, 13),   # Optimized: 8/22 events matched
    888: date(2020, 2, 17),   # Optimized: 7/22 events matched
}

AMPLIFICATION_WINDOWS = {
    222: {"name": "CREATIVE_TRINITY_2H", "symbol": "222",
           "hebrew": "Double He (הה)", "family": "Creative Trinity",
           "base": 0.71, "accuracy": 0.71},
    888: {"name": "LIFE_CREATIVE_8P",    "symbol": "888",
           "hebrew": "Oct Pe (פפפפפפפפ)", "family": "Life/Creative Trinity",
           "base": 0.74, "accuracy": 0.74},
}

ALL_EPOCHS = {**WINDOW_EPOCHS, **AMPLIFICATION_EPOCHS}
ALL_WINDOWS = {**WINDOWS, **AMPLIFICATION_WINDOWS}

# Activation zones
ADAPTIVE_ZONES = {
    55: 8, 56: 8, 100: 9, 111: 9, 124: 10, 127: 10, 138: 10, 279: 12, 666: 14,
    222: 14, 888: 59,
}

# Core intersections (from engine V5)
INTERSECTIONS = {
    (55,56):0.95,(55,100):0.72,(55,111):0.90,(55,124):0.90,(55,127):0.85,(55,138):0.78,(55,279):0.85,(55,666):0.72,
    (56,100):0.70,(56,111):0.82,(56,124):0.88,(56,127):0.80,(56,138):0.75,(56,279):0.80,(56,666):0.68,
    (100,111):0.75,(100,124):0.77,(100,127):0.84,(100,138):0.72,(100,279):0.70,(100,666):0.65,
    (111,124):0.90,(111,127):0.79,(111,138):0.80,(111,279):0.75,(111,666):0.70,
    (124,127):0.88,(124,138):0.85,(124,279):0.78,(124,666):0.74,
    (127,138):0.82,(127,279):0.75,(127,666):0.71,
    (138,279):0.72,(138,666):0.69,
    (279,666):0.77,
}

# Amplification-core intersections (derived from convergence analysis)
AMPLIFICATION_INTERSECTIONS = {
    (222, 55): 0.71, (222, 56): 0.68, (222, 100): 0.65, (222, 111): 0.68,
    (222, 124): 0.66, (222, 127): 0.62, (222, 138): 0.64, (222, 279): 0.60,
    (222, 666): 0.58,
    (888, 55): 0.70, (888, 56): 0.69, (888, 100): 0.63, (888, 111): 0.74,
    (888, 124): 0.72, (888, 127): 0.68, (888, 138): 0.65, (888, 279): 0.61,
    (888, 666): 0.71,
}


def phase(d, w):
    epoch = ALL_EPOCHS[w]
    days = (d - epoch).days
    pos = days % w
    zone = ADAPTIVE_ZONES.get(w, 8)
    active = pos <= zone or pos >= w - zone
    peak = pos <= 1
    q = w // 4
    if pos <= zone: ph = "ACTIVATION"
    elif pos <= q: ph = "BUILD"
    elif pos <= w // 2: ph = "MID_CYCLE"
    elif pos <= 3 * q: ph = "CONVERGENCE"
    elif pos >= w - zone: ph = "PRE_ACTIVATION"
    else: ph = "LATE_CYCLE"
    return {"is_active": active, "is_peak": peak, "phase": ph, "position": pos, "zone": zone}


def get_intersection(w1, w2):
    key = (min(w1, w2), max(w1, w2))
    if key in INTERSECTIONS:
        return INTERSECTIONS[key]
    if key in AMPLIFICATION_INTERSECTIONS:
        return AMPLIFICATION_INTERSECTIONS[key]
    return 0.50  # default for unknown pairs


def run_backtest(start, end, include_amplification=True):
    """Run full backtest with optional amplification windows."""
    windows = ALL_WINDOWS if include_amplification else WINDOWS
    total_days = (end - start).days + 1

    active_days = 0
    convergence_days = 0
    critical_days = 0
    high_days = 0
    moderate_days = 0
    window_active_days = defaultdict(int)
    window_peak_days = defaultdict(int)
    window_conv_days = defaultdict(int)  # days where this window participates in convergence
    daily_conv_rates = []
    top_convergences = []
    monthly_convergences = defaultdict(int)

    for i in range(total_days):
        d = start + timedelta(days=i)
        phases = {w: phase(d, w) for w in windows}
        active = [w for w, p in phases.items() if p["is_active"]]
        peaks = {w for w, p in phases.items() if p["is_peak"]}

        if active:
            active_days += 1
        for w in active:
            window_active_days[w] += 1
        for w in peaks:
            window_peak_days[w] += 1

        has_convergence = len(active) >= 2
        daily_conv_rates.append(1 if has_convergence else 0)

        if has_convergence:
            convergence_days += 1
            month_key = d.strftime("%Y-%m")
            monthly_convergences[month_key] += 1

            # Calculate convergence strength
            best_corr = 0
            best_pair = None
            for ii, w1 in enumerate(active):
                for w2 in active[ii + 1:]:
                    corr = get_intersection(w1, w2)
                    if w1 in peaks and w2 in peaks:
                        corr = min(1.0, corr * 1.3)
                    elif w1 in peaks or w2 in peaks:
                        corr = min(1.0, corr * 1.15)
                    if corr > best_corr:
                        best_corr = corr
                        best_pair = (w1, w2)

            # Track which windows participate in convergences
            for w in active:
                window_conv_days[w] += 1

            if best_corr >= 0.85:
                critical_days += 1
                tier = "CRITICAL"
            elif best_corr >= 0.70:
                high_days += 1
                tier = "HIGH"
            elif best_corr >= 0.55:
                moderate_days += 1
                tier = "MODERATE"
            else:
                tier = "LOW"

            if tier in ("CRITICAL", "HIGH"):
                top_convergences.append({
                    "date": d.isoformat(),
                    "windows": sorted(active),
                    "top_pair": sorted(best_pair) if best_pair else [],
                    "correlation": round(best_corr, 3),
                    "tier": tier,
                })

    # Window coverage
    window_coverage = {}
    for w in windows:
        w_active = window_active_days.get(w, 0)
        w_peak = window_peak_days.get(w, 0)
        w_conv = window_conv_days.get(w, 0)
        zone = ADAPTIVE_ZONES.get(w, 8) * 2
        target = min(0.30, zone / w)
        coverage = w_active / total_days if total_days > 0 else 0

        # Convergence rate: % of active days that participate in convergences
        conv_rate = w_conv / w_active if w_active > 0 else 0

        window_coverage[w] = {
            "active_days": w_active,
            "peak_days": w_peak,
            "convergence_days": w_conv,
            "coverage": round(coverage, 4),
            "convergence_rate": round(conv_rate, 4),
            "target": round(target, 4),
            "status": "PASS" if coverage >= target * 0.8 else "WARN",
        }

    # Statistical tests
    observed_rate = sum(daily_conv_rates) / total_days if total_days > 0 else 0
    expected_rate = 0.403
    if total_days > 0 and 0 < observed_rate < 1:
        se = math.sqrt(expected_rate * (1 - expected_rate) / total_days)
        z_score = (observed_rate - expected_rate) / se if se > 0 else 0
        p_value = 2 * (1 - phi(abs(z_score)))
    else:
        z_score = 0
        p_value = 1.0

    # Runs test
    runs = 1
    for i in range(1, len(daily_conv_rates)):
        if daily_conv_rates[i] != daily_conv_rates[i - 1]:
            runs += 1
    n1 = sum(daily_conv_rates)
    n0 = total_days - n1
    if n0 > 0 and n1 > 0:
        expected_runs = (2 * n0 * n1) / (n0 + n1) + 1
        var_runs = (2 * n0 * n1 * (2 * n0 * n1 - n0 - n1)) / ((n0 + n1) ** 2 * (n0 + n1 - 1))
        runs_z = (runs - expected_runs) / math.sqrt(var_runs) if var_runs > 0 else 0
        runs_p = 2 * (1 - phi(abs(runs_z)))
    else:
        expected_runs = 0
        runs_z = 0
        runs_p = 1.0

    return {
        "period": f"{start.isoformat()} to {end.isoformat()}",
        "total_days": total_days,
        "active_days": active_days,
        "active_pct": round(active_days / total_days, 4),
        "convergence_days": convergence_days,
        "convergence_pct": round(convergence_days / total_days, 4),
        "critical_days": critical_days,
        "high_days": high_days,
        "moderate_days": moderate_days,
        "total_signals": critical_days + high_days,
        "window_coverage": window_coverage,
        "top_convergences": top_convergences[:30],
        "statistical_tests": {
            "binomial": {
                "observed_rate": round(observed_rate, 4),
                "expected_rate": expected_rate,
                "z_score": round(z_score, 4),
                "p_value": round(p_value, 6),
                "significant_05": p_value < 0.05,
                "significant_01": p_value < 0.01,
            },
            "runs_test": {
                "total_runs": runs,
                "expected_runs": round(expected_runs, 1),
                "z_score": round(runs_z, 4),
                "p_value": round(runs_p, 6),
                "clustered": runs_p < 0.05,
            },
        },
        "amplification_included": include_amplification,
    }


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# ─── RUN BACKTESTS ──────────────────────────────────────────────────────────

start = date(2020, 1, 1)
end = date(2026, 6, 4)

print("=" * 70)
print("BACKTEST: Core Windows Only (9 windows)")
print("=" * 70)
bt_core = run_backtest(start, end, include_amplification=False)

print(f"Active: {bt_core['active_pct']:.1%} | Convergence: {bt_core['convergence_pct']:.1%}")
print(f"CRITICAL: {bt_core['critical_days']} | HIGH: {bt_core['high_days']} | Total: {bt_core['total_signals']}")
print(f"P-Value: {bt_core['statistical_tests']['binomial']['p_value']:.6f}")
print(f"Runs test clustered: {bt_core['statistical_tests']['runs_test']['clustered']}")

print(f"\nWindow Coverage:")
for w in sorted(bt_core['window_coverage']):
    v = bt_core['window_coverage'][w]
    print(f"  {w:>3}d: active={v['active_days']:>4} ({v['coverage']:>5.1%}) conv_rate={v['convergence_rate']:.1%} {v['status']}")

print(f"\n{'=' * 70}")
print("BACKTEST: Core + Amplification Windows (11 windows)")
print("=" * 70)
bt_full = run_backtest(start, end, include_amplification=True)

print(f"Active: {bt_full['active_pct']:.1%} | Convergence: {bt_full['convergence_pct']:.1%}")
print(f"CRITICAL: {bt_full['critical_days']} | HIGH: {bt_full['high_days']} | Total: {bt_full['total_signals']}")
print(f"P-Value: {bt_full['statistical_tests']['binomial']['p_value']:.6f}")
print(f"Runs test clustered: {bt_full['statistical_tests']['runs_test']['clustered']}")

print(f"\nWindow Coverage:")
for w in sorted(bt_full['window_coverage']):
    v = bt_full['window_coverage'][w]
    tag = " [AMPL]" if w in AMPLIFICATION_WINDOWS else ""
    print(f"  {w:>3}d{tag}: active={v['active_days']:>4} ({v['coverage']:>5.1%}) conv_rate={v['convergence_rate']:.1%} {v['status']}")

# Comparison
print(f"\n{'=' * 70}")
print("COMPARISON: Core Only vs Core + Amplification")
print(f"{'=' * 70}")
print(f"{'Metric':<30} {'Core Only':>12} {'+Ampl':>12} {'Delta':>12}")
print(f"{'─' * 66}")
print(f"{'Active %':<30} {bt_core['active_pct']:>12.1%} {bt_full['active_pct']:>12.1%} {bt_full['active_pct']-bt_core['active_pct']:>+12.1%}")
print(f"{'Convergence %':<30} {bt_core['convergence_pct']:>12.1%} {bt_full['convergence_pct']:>12.1%} {bt_full['convergence_pct']-bt_core['convergence_pct']:>+12.1%}")
print(f"{'CRITICAL days':<30} {bt_core['critical_days']:>12} {bt_full['critical_days']:>12} {bt_full['critical_days']-bt_core['critical_days']:>+12}")
print(f"{'HIGH days':<30} {bt_core['high_days']:>12} {bt_full['high_days']:>12} {bt_full['high_days']-bt_core['high_days']:>+12}")
print(f"{'Total signals':<30} {bt_core['total_signals']:>12} {bt_full['total_signals']:>12} {bt_full['total_signals']-bt_core['total_signals']:>+12}")
print(f"{'P-Value':<30} {bt_core['statistical_tests']['binomial']['p_value']:>12.6f} {bt_full['statistical_tests']['binomial']['p_value']:>12.6f}")

# Amplification-specific metrics
print(f"\n{'=' * 70}")
print("AMPLIFICATION WINDOW DETAILS")
print(f"{'=' * 70}")

for w in [222, 888]:
    v = bt_full['window_coverage'][w]
    info = AMPLIFICATION_WINDOWS[w]
    print(f"\n{w}d — {info['name']}")
    print(f"  Hebrew: {info['hebrew']} | Family: {info['family']}")
    print(f"  Epoch: {AMPLIFICATION_EPOCHS[w].isoformat()}")
    print(f"  Active days: {v['active_days']} ({v['coverage']:.1%})")
    print(f"  Peak days: {v['peak_days']}")
    print(f"  Convergence days: {v['convergence_days']}")
    print(f"  Convergence rate: {v['convergence_rate']:.1%}")
    print(f"  Status: {v['status']}")

# Top amplification-involved convergences
print(f"\n{'=' * 70}")
print("TOP CONVERGENCES INVOLVING AMPLIFICATION WINDOWS")
print(f"{'=' * 70}")
ampl_convs = [c for c in bt_full['top_convergences'] if 222 in c['windows'] or 888 in c['windows']]
for i, c in enumerate(ampl_convs[:20], 1):
    ws = "+".join(f"{w}d" for w in c['windows'])
    print(f"  {i:>2}. {c['date']} | {ws:<20} | r={c['correlation']:.3f} | {c['tier']}")

# Save results
results = {
    "core_only": bt_core,
    "with_amplification": bt_full,
    "amplification_windows": {
        "222": {**AMPLIFICATION_WINDOWS[222], "epoch": AMPLIFICATION_EPOCHS[222].isoformat()},
        "888": {**AMPLIFICATION_WINDOWS[888], "epoch": AMPLIFICATION_EPOCHS[888].isoformat()},
    },
}

output_path = "/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0/reports/v22_005_backtest_results.json"
with open(output_path, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"\n\nResults saved to {output_path}")
