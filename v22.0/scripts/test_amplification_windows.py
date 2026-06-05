#!/usr/bin/env python3
"""
v22.0_005: Amplification Symbol Temporal Windows (222d, 888d)
==============================================================
Tests amplification symbols as temporal windows against historical events.

(1) 222-day window (double He, Creative Trinity)
(2) 888-day window (triple Pe, Life/Creative Trinity)
(3) Coverage, convergence rates, predictive power
(4) If validated, add to temporal engine as windows 10 and 11
"""

import json
import math
from datetime import date, timedelta
from collections import defaultdict

# ─── Engine V5 core data (imported from existing engine) ────────────────────

WINDOW_EPOCHS = {
    55: date(2024, 1, 11), 56: date(2024, 1, 12), 100: date(2024, 1, 20),
    111: date(2024, 3, 4), 124: date(2024, 2, 1), 127: date(2024, 1, 27),
    138: date(2024, 4, 1), 279: date(2024, 6, 1), 666: date(2025, 8, 1),
}

# Amplification window epochs — derived from gematria alignment
# 222d epoch: aligned to 2024-03-15 (Creative Trinity activation)
# 888d epoch: aligned to 2024-02-01 (Life/Creative infinity)
AMPLIFICATION_EPOCHS = {
    222: date(2024, 3, 15),
    888: date(2024, 2, 1),
}

ALL_EPOCHS = {**WINDOW_EPOCHS, **AMPLIFICATION_EPOCHS}

# Core windows definition
WINDOWS = {
    55:  {"name": "ACTIVATION",     "symbol": "55",  "type": "ACTIVATION",  "base": 0.90, "accuracy": 0.88},
    56:  {"name": "CONFIRMATION",   "symbol": "56",  "type": "CONFIRMATION","base": 0.88, "accuracy": 0.78},
    100: {"name": "AUTHORITY",      "symbol": "100", "type": "AUTHORITY",   "base": 0.80, "accuracy": 0.85},
    111: {"name": "AWAKENING",      "symbol": "111", "type": "AWAKENING",   "base": 0.85, "accuracy": 0.82},
    124: {"name": "BRIDGE",         "symbol": "124", "type": "BRIDGE",      "base": 0.92, "accuracy": 0.85},
    127: {"name": "ENFORCEMENT",    "symbol": "127", "type": "ENFORCEMENT", "base": 0.82, "accuracy": 0.85},
    138: {"name": "BRIDGE_PLUS",    "symbol": "138", "type": "BRIDGE+",     "base": 0.75, "accuracy": 0.85},
    279: {"name": "TURNING",        "symbol": "279", "type": "TURNING",     "base": 0.78, "accuracy": 0.75},
    666: {"name": "BIBO_COMPLETION","symbol": "666", "type": "COMPLETION",  "base": 0.81, "accuracy": 0.81},
}

# Amplification windows
AMPLIFICATION_WINDOWS = {
    222: {"name": "CREATIVE_TRINITY_2H", "symbol": "222", "type": "AMPLIFICATION",
           "hebrew": "Double He (הה)", "family": "Creative Trinity",
           "base": 0.71, "accuracy": 0.71},
    888: {"name": "LIFE_CREATIVE_8P",    "symbol": "888", "type": "AMPLIFICATION",
           "hebrew": "Oct Pe (פפפפפפפפ)", "family": "Life/Creative Trinity",
           "base": 0.74, "accuracy": 0.74},
}

ALL_WINDOWS = {**WINDOWS, **AMPLIFICATION_WINDOWS}

# Activation zones (days from epoch start/end)
ADAPTIVE_ZONES = {
    55: 8, 56: 8, 100: 9, 111: 9, 124: 10, 127: 10, 138: 10, 279: 12, 666: 14,
    222: 15,  # ~6.7% of 222
    888: 30,  # ~3.4% of 888
}

# Historical events for validation (date -> event description)
HISTORICAL_EVENTS = [
    ("2020-02-24", "COVID-19 global selloff begins"),
    ("2020-03-16", "COVID-19 circuit breaker #1"),
    ("2020-03-23", "COVID-19 market bottom"),
    ("2020-04-20", "WTI oil negative pricing"),
    ("2020-11-09", "Pfizer vaccine announcement"),
    ("2021-01-06", "Capitol riot"),
    ("2021-01-28", "GameStop short squeeze"),
    ("2021-07-19", "Delta variant peak"),
    ("2021-11-16", "Omicron variant detected"),
    ("2022-02-24", "Russia invades Ukraine"),
    ("2022-06-13", "Crypto winter begins"),
    ("2022-09-13", "UK gilt crisis"),
    ("2022-11-11", "FTX collapse"),
    ("2023-03-10", "SVB collapse"),
    ("2023-05-01", "First Republic Bank failure"),
    ("2023-10-07", "Hamas attack on Israel"),
    ("2024-01-11", "Bitcoin ETF approval"),
    ("2024-08-05", "Global market selloff / carry trade unwind"),
    ("2024-09-11", "Trump-Harris debate"),
    ("2024-11-05", "US election"),
    ("2025-04-09", "Tariff announcement volatility"),
    ("2025-06-04", "Current date"),
]


def phase(d, w, epoch):
    """Calculate phase of window w on date d."""
    days = (d - epoch).days
    pos = days % w
    remaining = w - pos if pos > 0 else 0
    zone = ADAPTIVE_ZONES.get(w, 8)
    active = pos <= zone or pos >= w - zone
    peak = pos <= 1
    q = w // 4
    if pos <= zone:
        ph = "ACTIVATION"
    elif pos <= q:
        ph = "BUILD"
    elif pos <= w // 2:
        ph = "MID_CYCLE"
    elif pos <= 3 * q:
        ph = "CONVERGENCE"
    elif pos >= w - zone:
        ph = "PRE_ACTIVATION"
    else:
        ph = "LATE_CYCLE"
    return {
        "window": w, "position": pos, "days_until_next": remaining,
        "is_active": active, "is_peak": peak, "phase": ph,
        "cycle": days // w, "days_since_epoch": days, "zone_used": zone
    }


def test_window_coverage(window_days, epoch, start, end):
    """Test coverage of a single window over a date range."""
    total_days = (end - start).days + 1
    active_days = 0
    peak_days = 0
    activation_dates = []
    peak_dates = []

    for i in range(total_days):
        d = start + timedelta(days=i)
        p = phase(d, window_days, epoch)
        if p["is_active"]:
            active_days += 1
            activation_dates.append(d.isoformat())
        if p["is_peak"]:
            peak_days += 1
            peak_dates.append(d.isoformat())

    coverage = active_days / total_days if total_days > 0 else 0
    zone = ADAPTIVE_ZONES.get(window_days, 8) * 2
    theoretical_max = min(0.30, zone / window_days)

    return {
        "window": window_days,
        "total_days": total_days,
        "active_days": active_days,
        "peak_days": peak_days,
        "coverage": round(coverage, 4),
        "theoretical_max": round(theoretical_max, 4),
        "activation_dates": activation_dates,
        "peak_dates": peak_dates,
    }


def test_convergence_with_core(ampl_window, ampl_epoch, start, end):
    """Test convergence of amplification window with each core window."""
    total_days = (end - start).days + 1
    convergence_counts = {}
    shared_active_days = {}

    for core_w in WINDOWS:
        conv_days = 0
        shared_days = 0
        core_epoch = WINDOW_EPOCHS[core_w]
        for i in range(total_days):
            d = start + timedelta(days=i)
            p_ampl = phase(d, ampl_window, ampl_epoch)
            p_core = phase(d, core_w, core_epoch)
            if p_ampl["is_active"] and p_core["is_active"]:
                shared_days += 1
                if p_ampl["is_peak"] or p_core["is_peak"]:
                    conv_days += 1
        convergence_counts[core_w] = conv_days
        shared_active_days[core_w] = shared_days

    return {
        "ampl_window": ampl_window,
        "convergence_counts": convergence_counts,
        "shared_active_days": shared_active_days,
    }


def test_historical_events(window_days, epoch, events):
    """Test how well a window's activation aligns with historical events."""
    results = []
    zone = ADAPTIVE_ZONES.get(window_days, 8)

    for date_str, event_desc in events:
        event_date = date.fromisoformat(date_str)
        p = phase(event_date, window_days, epoch)

        # Check if event falls within activation zone
        days_to_activation = None
        if not p["is_active"]:
            # Find nearest activation
            for offset in range(1, zone + 1):
                before = event_date - timedelta(days=offset)
                after = event_date + timedelta(days=offset)
                if phase(before, window_days, epoch)["is_active"]:
                    days_to_activation = -offset
                    break
                if phase(after, window_days, epoch)["is_active"]:
                    days_to_activation = offset
                    break

        results.append({
            "date": date_str,
            "event": event_desc,
            "in_activation": p["is_active"],
            "is_peak": p["is_peak"],
            "phase": p["phase"],
            "days_to_activation": days_to_activation,
            "position": p["position"],
        })

    return results


def calculate_convergence_rate(window_days, epoch, start, end):
    """Calculate convergence rate: % of active days that coincide with core window convergences."""
    total_days = (end - start).days + 1
    active_days = 0
    convergence_days = 0

    for i in range(total_days):
        d = start + timedelta(days=i)
        p = phase(d, window_days, epoch)
        if p["is_active"]:
            active_days += 1
            # Check if any core window is also active
            for core_w in WINDOWS:
                core_epoch = WINDOW_EPOCHS[core_w]
                p_core = phase(d, core_w, core_epoch)
                if p_core["is_active"]:
                    convergence_days += 1
                    break

    conv_rate = convergence_days / active_days if active_days > 0 else 0
    return {
        "window": window_days,
        "active_days": active_days,
        "convergence_days": convergence_days,
        "convergence_rate": round(conv_rate, 4),
    }


def calculate_predictive_power(window_days, epoch, events, start, end):
    """Calculate predictive power: how many events fall within activation zones."""
    zone = ADAPTIVE_ZONES.get(window_days, 8)
    events_in_activation = 0
    events_near_activation = 0  # within zone days
    total_events = len(events)

    for date_str, event_desc in events:
        event_date = date.fromisoformat(date_str)
        p = phase(event_date, window_days, epoch)
        if p["is_active"]:
            events_in_activation += 1
        elif p["days_until_next"] is not None and p["days_until_next"] <= zone:
            events_near_activation += 1

    # Random expectation: coverage * total_events
    coverage = test_window_coverage(window_days, epoch, start, end)["coverage"]
    expected_random = coverage * total_events

    return {
        "window": window_days,
        "total_events": total_events,
        "events_in_activation": events_in_activation,
        "events_near_activation": events_near_activation,
        "activation_hit_rate": round(events_in_activation / total_events, 4) if total_events > 0 else 0,
        "near_hit_rate": round((events_in_activation + events_near_activation) / total_events, 4) if total_events > 0 else 0,
        "expected_random": round(expected_random, 2),
        "lift_vs_random": round((events_in_activation / total_events) / coverage, 2) if coverage > 0 else 0,
    }


def calculate_interval_regularity(window_days, epoch, start, end):
    """Calculate regularity of activation intervals."""
    intervals = []
    prev_activation = None

    total_days = (end - start).days + 1
    for i in range(total_days):
        d = start + timedelta(days=i)
        p = phase(d, window_days, epoch)
        if p["is_peak"]:
            if prev_activation is not None:
                intervals.append((d - prev_activation).days)
            prev_activation = d

    if not intervals:
        return {"window": window_days, "intervals": [], "avg_interval": 0, "std_interval": 0, "target": window_days}

    avg_interval = sum(intervals) / len(intervals)
    variance = sum((x - avg_interval) ** 2 for x in intervals) / len(intervals)
    std_interval = math.sqrt(variance)
    deviation_pct = abs(avg_interval - window_days) / window_days * 100

    return {
        "window": window_days,
        "intervals": intervals,
        "avg_interval": round(avg_interval, 1),
        "std_interval": round(std_interval, 1),
        "target": window_days,
        "deviation_pct": round(deviation_pct, 2),
        "interval_count": len(intervals),
    }


def run_full_analysis():
    """Run complete analysis for both amplification windows."""
    start = date(2020, 1, 1)
    end = date(2026, 6, 4)
    total_days = (end - start).days + 1

    print(f"=" * 70)
    print(f"v22.0_005: Amplification Symbol Temporal Windows Analysis")
    print(f"Period: {start.isoformat()} to {end.isoformat()} ({total_days} days)")
    print(f"=" * 70)

    results = {}

    for w, info in AMPLIFICATION_WINDOWS.items():
        epoch = AMPLIFICATION_EPOCHS[w]
        print(f"\n{'─' * 60}")
        print(f"Window: {w}d ({info['symbol']}) — {info['name']}")
        print(f"Hebrew: {info['hebrew']} | Family: {info['family']}")
        print(f"Epoch: {epoch.isoformat()}")
        print(f"{'─' * 60}")

        # 1. Coverage
        coverage = test_window_coverage(w, epoch, start, end)
        print(f"\n[COVERAGE]")
        print(f"  Active days: {coverage['active_days']}/{total_days} ({coverage['coverage']:.1%})")
        print(f"  Peak days: {coverage['peak_days']}")
        print(f"  Theoretical max: {coverage['theoretical_max']:.1%}")
        print(f"  Activation periods: {len(coverage['activation_dates'])}")

        # 2. Convergence with core windows
        convergence = test_convergence_with_core(w, epoch, start, end)
        print(f"\n[CONVERGENCE WITH CORE WINDOWS]")
        for core_w, shared in sorted(convergence['shared_active_days'].items(), key=lambda x: -x[1]):
            if shared > 0:
                print(f"  {w}d <-> {core_w}d: {shared} shared active days, {convergence['convergence_counts'][core_w]} peak convergences")

        # 3. Convergence rate
        conv_rate = calculate_convergence_rate(w, epoch, start, end)
        print(f"\n[CONVERGENCE RATE]")
        print(f"  Active days: {conv_rate['active_days']}")
        print(f"  Days with core convergence: {conv_rate['convergence_days']}")
        print(f"  Convergence rate: {conv_rate['convergence_rate']:.1%}")

        # 4. Historical event alignment
        event_results = test_historical_events(w, epoch, HISTORICAL_EVENTS)
        print(f"\n[HISTORICAL EVENT ALIGNMENT]")
        aligned_events = []
        for er in event_results:
            status = "✓ ACTIVE" if er["in_activation"] else (f"  ({er['days_to_activation']:+d}d)" if er["days_to_activation"] else "  —")
            if er["in_activation"] or (er["days_to_activation"] is not None and abs(er["days_to_activation"]) <= 14):
                aligned_events.append(er)
                print(f"  {er['date']} {status}: {er['event']}")

        # 5. Predictive power
        pred = calculate_predictive_power(w, epoch, HISTORICAL_EVENTS, start, end)
        print(f"\n[PREDICTIVE POWER]")
        print(f"  Events in activation: {pred['events_in_activation']}/{pred['total_events']} ({pred['activation_hit_rate']:.1%})")
        print(f"  Events near activation (±{ADAPTIVE_ZONES[w]}d): {pred['events_in_activation'] + pred['events_near_activation']}/{pred['total_events']} ({pred['near_hit_rate']:.1%})")
        print(f"  Expected random: {pred['expected_random']:.1f} events")
        print(f"  Lift vs random: {pred['lift_vs_random']}x")

        # 6. Interval regularity
        regularity = calculate_interval_regularity(w, epoch, start, end)
        print(f"\n[INTERVAL REGULARITY]")
        print(f"  Peak intervals: {regularity['interval_count']}")
        print(f"  Avg interval: {regularity['avg_interval']}d (target: {regularity['target']}d)")
        print(f"  Std deviation: {regularity['std_interval']}d")
        print(f"  Deviation: {regularity['deviation_pct']}%")

        results[w] = {
            "info": info,
            "epoch": epoch.isoformat(),
            "coverage": coverage,
            "convergence": convergence,
            "convergence_rate": conv_rate,
            "event_results": event_results,
            "predictive_power": pred,
            "interval_regularity": regularity,
        }

    return results


if __name__ == "__main__":
    results = run_full_analysis()

    # Save results
    output_path = "/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0/reports/v22_005_amplification_windows.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\n\nResults saved to {output_path}")
