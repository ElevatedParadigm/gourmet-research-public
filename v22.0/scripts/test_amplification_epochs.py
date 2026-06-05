#!/usr/bin/env python3
"""
v22.0_005 Part 2: Epoch optimization and event-driven validation.
Tests multiple epoch alignments for 222d and 888d windows to find
the alignment that maximizes historical event coverage.
"""

import json
import math
from datetime import date, timedelta
from collections import defaultdict

# Historical events for validation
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

EVENT_DATES = [date.fromisoformat(d) for d, _ in HISTORICAL_EVENTS]


def phase(d, w, epoch):
    days = (d - epoch).days
    pos = days % w
    zone = max(8, int(w * 0.067))  # ~6.7% activation zone
    active = pos <= zone or pos >= w - zone
    peak = pos <= 1
    return {"is_active": active, "is_peak": peak, "position": pos, "zone": zone}


def count_events_in_window(w, epoch, events, tolerance=0):
    """Count events falling within activation zone."""
    count = 0
    matched = []
    for d, desc in events:
        event_date = date.fromisoformat(d)
        p = phase(event_date, w, epoch)
        if p["is_active"]:
            count += 1
            matched.append((d, desc, "ACTIVE"))
        elif tolerance > 0:
            # Check if within tolerance days of activation
            for offset in range(1, tolerance + 1):
                before = event_date - timedelta(days=offset)
                after = event_date + timedelta(days=offset)
                if phase(before, w, epoch)["is_active"]:
                    count += 1
                    matched.append((d, desc, f"{offset}d before"))
                    break
                if phase(after, w, epoch)["is_active"]:
                    count += 1
                    matched.append((d, desc, f"{offset}d after"))
                    break
    return count, matched


def find_best_epoch(window_days, events, search_start, search_end, label):
    """Brute-force search for the epoch that maximizes event coverage."""
    best_count = 0
    best_epoch = None
    best_matched = []
    total_days = (search_end - search_start).days + 1

    # Test every possible epoch in the search range
    for i in range(0, total_days, 7):  # weekly steps for speed
        candidate = search_start + timedelta(days=i)
        count, matched = count_events_in_window(window_days, candidate, events, tolerance=7)
        if count > best_count:
            best_count = count
            best_epoch = candidate
            best_matched = matched

    # Fine-tune around best weekly result
    if best_epoch:
        for i in range(-6, 7):
            candidate = best_epoch + timedelta(days=i)
            count, matched = count_events_in_window(window_days, candidate, events, tolerance=7)
            if count > best_count:
                best_count = count
                best_epoch = candidate
                best_matched = matched

    print(f"\n{label} ({window_days}d):")
    print(f"  Best epoch: {best_epoch.isoformat()}")
    print(f"  Events matched: {best_count}/{len(events)}")
    for d, desc, status in best_matched:
        print(f"    {d} [{status}]: {desc}")

    return best_epoch, best_count, best_matched


def analyze_activation_dates(window_days, epoch, start, end):
    """List all activation periods for a window."""
    activations = []
    in_activation = False
    activation_start = None

    total_days = (end - start).days + 1
    zone = max(8, int(window_days * 0.067))

    for i in range(total_days):
        d = start + timedelta(days=i)
        p = phase(d, window_days, epoch)
        if p["is_active"] and not in_activation:
            in_activation = True
            activation_start = d
        elif not p["is_active"] and in_activation:
            in_activation = False
            activations.append({
                "start": activation_start.isoformat(),
                "end": d.isoformat(),
                "duration": (d - activation_start).days,
            })

    if in_activation:
        activations.append({
            "start": activation_start.isoformat(),
            "end": end.isoformat(),
            "duration": (end - activation_start).days,
        })

    return activations


def analyze_event_intervals(window_days, epoch, events):
    """Analyze intervals between events that fall in activation zones."""
    activation_events = []
    for d, desc in events:
        event_date = date.fromisoformat(d)
        p = phase(event_date, window_days, epoch)
        if p["is_active"]:
            activation_events.append(event_date)

    intervals = []
    for i in range(1, len(activation_events)):
        intervals.append((activation_events[i] - activation_events[i - 1]).days)

    return intervals


# ─── MAIN ANALYSIS ──────────────────────────────────────────────────────────

print("=" * 70)
print("v22.0_005 Part 2: Epoch Optimization & Event-Driven Validation")
print("=" * 70)

# Search range: 2 years before to 1 year after the backtest start
search_start = date(2018, 1, 1)
search_end = date(2025, 12, 31)

# Find best epochs
best_222, count_222, matched_222 = find_best_epoch(
    222, HISTORICAL_EVENTS, search_start, search_end, "222d (Double He)"
)

best_888, count_888, matched_888 = find_best_epoch(
    888, HISTORICAL_EVENTS, search_start, search_end, "888d (Oct Pe)"
)

# Analyze activation dates with best epochs
print(f"\n{'=' * 70}")
print("ACTIVATION PERIODS WITH OPTIMIZED EPOCHS")
print(f"{'=' * 70}")

bt_start = date(2020, 1, 1)
bt_end = date(2026, 6, 4)

print(f"\n222d activations (epoch={best_222.isoformat()}):")
acts_222 = analyze_activation_dates(222, best_222, bt_start, bt_end)
for a in acts_222:
    print(f"  {a['start']} to {a['end']} ({a['duration']} days)")

print(f"\n888d activations (epoch={best_888.isoformat()}):")
acts_888 = analyze_activation_dates(888, best_888, bt_start, bt_end)
for a in acts_888:
    print(f"  {a['start']} to {a['end']} ({a['duration']} days)")

# Event intervals
print(f"\n{'=' * 70}")
print("EVENT INTERVALS FOR ACTIVATION-ALIGNED EVENTS")
print(f"{'=' * 70}")

intervals_222 = analyze_event_intervals(222, best_222, HISTORICAL_EVENTS)
intervals_888 = analyze_event_intervals(888, best_888, HISTORICAL_EVENTS)

if intervals_222:
    avg_222 = sum(intervals_222) / len(intervals_222)
    print(f"\n222d: {len(intervals_222)} intervals, avg={avg_222:.1f}d (target=222d)")
    print(f"  Intervals: {intervals_222}")

if intervals_888:
    avg_888 = sum(intervals_888) / len(intervals_888)
    print(f"\n888d: {len(intervals_888)} intervals, avg={avg_888:.1f}d (target=888d)")
    print(f"  Intervals: {intervals_888}")

# Coverage with optimized epochs
print(f"\n{'=' * 70}")
print("COVERAGE WITH OPTIMIZED EPOCHS")
print(f"{'=' * 70}")

for w, epoch in [(222, best_222), (888, best_888)]:
    total = (bt_end - bt_start).days + 1
    active = sum(1 for i in range(total) if phase(bt_start + timedelta(days=i), w, epoch)["is_active"])
    zone = max(8, int(w * 0.067))
    print(f"\n{w}d (epoch={epoch.isoformat()}):")
    print(f"  Active: {active}/{total} ({active/total:.1%})")
    print(f"  Zone: ±{zone}d ({zone*2}d total, {zone*2/w:.1%} of cycle)")

# Save results
results = {
    "222d": {
        "best_epoch": best_222.isoformat(),
        "events_matched": count_222,
        "total_events": len(HISTORICAL_EVENTS),
        "matched_events": [{"date": d, "event": e, "status": s} for d, e, s in matched_222],
        "activations": acts_222,
        "event_intervals": intervals_222,
    },
    "888d": {
        "best_epoch": best_888.isoformat(),
        "events_matched": count_888,
        "total_events": len(HISTORICAL_EVENTS),
        "matched_events": [{"date": d, "event": e, "status": s} for d, e, s in matched_888],
        "activations": acts_888,
        "event_intervals": intervals_888,
    },
}

output_path = "/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0/reports/v22_005_epoch_optimization.json"
with open(output_path, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"\n\nResults saved to {output_path}")
