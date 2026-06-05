#!/usr/bin/env python3
"""
v22.0_004: Hebrew Letter Bridge Pathway Temporal Validation
============================================================
Performs rigorous temporal validation of 10 Hebrew letter bridge pathways
against the existing 30 bridge pathways and the 2347-day backtest dataset.

Research axes:
1. Cross-reference Hebrew letter bridges with existing 30 pathways
2. Test activation during predicted convergence windows
3. Identify unique convergence patterns
4. Validate against historical events
"""

import json
import math
from datetime import date, timedelta
from collections import defaultdict

# === CONFIGURATION ===
# Analysis period: 2020-01-01 to 2026-06-04 (2347 days)
START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 6, 4)

# Core temporal windows (9 windows from engine v5)
WINDOWS = {
    55:  {"name": "ACTIVATION",     "epoch": date(2024, 1, 11), "zone": 8},
    56:  {"name": "CONFIRMATION",   "epoch": date(2024, 1, 12), "zone": 8},
    100: {"name": "AUTHORITY",      "epoch": date(2024, 1, 20), "zone": 9},
    111: {"name": "AWAKENING",      "epoch": date(2024, 3, 4),  "zone": 9},
    124: {"name": "BRIDGE",         "epoch": date(2024, 2, 1),  "zone": 10},
    127: {"name": "ENFORCEMENT",    "epoch": date(2024, 1, 27), "zone": 10},
    138: {"name": "BRIDGE_PLUS",    "epoch": date(2024, 4, 1),  "zone": 10},
    279: {"name": "TURNING",        "epoch": date(2024, 6, 1),  "zone": 12},
    666: {"name": "BIBO_COMPLETION","epoch": date(2025, 8, 1),  "zone": 14},
}

# Amplification windows (5 validated in v22)
AMP_WINDOWS = {
    222: {"epoch": date(2024, 3, 15), "zone": 8},
    333: {"epoch": date(2024, 6, 1),  "zone": 8},
    555: {"epoch": date(2024, 1, 11), "zone": 8},
    777: {"epoch": date(2024, 4, 1),  "zone": 8},
    888: {"epoch": date(2024, 2, 1),  "zone": 8},
}

# Hebrew letter bridges (10 new pathways from v21 mapping)
HEBREW_BRIDGES = {
    # letter: (value, target_window, bridge_type, multiplier)
    "Aleph":  {"value": 1,   "target": 111, "type": "AWAKENING", "multiplier": 111.0},
    "Vav":    {"value": 6,   "target": 124, "type": "BRIDGE",    "multiplier": 20.67},
    "Kaf":    {"value": 20,  "target": 100, "type": "AUTHORITY", "multiplier": 5.0},
    "Lamed":  {"value": 30,  "target": 124, "type": "BRIDGE",    "multiplier": 4.13},
    "Mem":    {"value": 40,  "target": 124, "type": "BRIDGE",    "multiplier": 3.1},
    "Nun":    {"value": 50,  "target": 100, "type": "AUTHORITY", "multiplier": 2.0},
    "Samekh": {"value": 60,  "target": 124, "type": "BRIDGE",    "multiplier": 2.07},
    "Ayin":   {"value": 70,  "target": 127, "type": "ENFORCEMENT","multiplier": 1.81},
    "Pei":    {"value": 80,  "target": 138, "type": "BRIDGE_PLUS","multiplier": 1.725},
    "Tav":    {"value": 400, "target": 666, "type": "BIBO",      "multiplier": 1.665},
}

# 30 existing bridge pathway convergence zones (from v21_006)
EXISTING_BRIDGE_ZONES = {
    # Core Symbol pathways
    "COR-01": {"windows": [55, 56],   "strength": 0.95},
    "COR-02": {"windows": [55, 111],  "strength": 0.90},
    "COR-03": {"windows": [55, 124],  "strength": 0.90},
    "COR-04": {"windows": [111, 124], "strength": 0.90},
    "COR-05": {"windows": [55, 100],  "strength": 0.72},
    "COR-06": {"windows": [100, 127], "strength": 0.84},
    "COR-07": {"windows": [124, 127], "strength": 0.88},
    "COR-08": {"windows": [55, 279],  "strength": 0.85},
    "COR-09": {"windows": [55, 138],  "strength": 0.78},
    "COR-10": {"windows": [124, 138], "strength": 0.85},
    # Amplification pathways
    "AMP-01": {"windows": [55, 222],  "strength": 0.72},
    "AMP-02": {"windows": [138, 444], "strength": 0.68},
    "AMP-03": {"windows": [666, 999], "strength": 0.75},
    "AMP-04": {"windows": [56, 777],  "strength": 0.70},
    "AMP-05": {"windows": [111, 888], "strength": 0.78},
    "AMP-06": {"windows": [124, 555], "strength": 0.65},
    # Earth-Air IAC pathways
    "IAC-01": {"windows": [55, 138],  "strength": 0.83},
    "IAC-02": {"windows": [100, 124], "strength": 0.85},
    "IAC-03": {"windows": [55, 279],  "strength": 0.88},
    "IAC-04": {"windows": [127, 138], "strength": 0.86},
    "IAC-05": {"windows": [100, 138], "strength": 0.90},
    "IAC-06": {"windows": [124, 279], "strength": 0.84},
    # Elemental Tension pathways
    "ELM-01": {"windows": [279, 138], "strength": 0.67},
    "ELM-02": {"windows": [55, 138],  "strength": 0.72},
    "ELM-03": {"windows": [111, 279], "strength": 0.70},
    "ELM-04": {"windows": [55, 666],  "strength": 0.72},
    "ELM-05": {"windows": [124, 666], "strength": 0.74},
    "ELM-06": {"windows": [127, 666], "strength": 0.71},
    "ELM-07": {"windows": [279, 666], "strength": 0.77},
    "ELM-08": {"windows": [138, 666], "strength": 0.69},
}

# Historical events for validation (9 BIBO + Hebrew-specific)
HISTORICAL_EVENTS = {
    # Major financial/political events (BIBO series)
    "2008-09-15": {"event": "Lehman Collapse",           "type": "financial_crisis", "severity": 5},
    "2010-05-06": {"event": "Flash Crash",               "type": "market_crash",     "severity": 4},
    "2011-08-05": {"event": "US Credit Downgrade",       "type": "political",        "severity": 4},
    "2013-06-19": {"event": "Taper Tantrum",             "type": "monetary_policy",  "severity": 3},
    "2015-08-24": {"event": "Black Monday China",       "type": "market_crash",     "severity": 4},
    "2017-05-17": {"event": "Trump-Russia Peak",         "type": "political",        "severity": 3},
    "2019-08-14": {"event": "Yield Curve Inversion",     "type": "economic",         "severity": 3},
    "2020-03-13": {"event": "COVID Circuit Breaker",     "type": "financial_crisis", "severity": 5},
    "2020-03-23": {"event": "COVID Market Bottom",       "type": "financial_crisis", "severity": 5},
    "2021-01-28": {"event": "GameStop Squeeze",          "type": "market_anomaly",   "severity": 3},
    "2022-02-24": {"event": "Russia Invades Ukraine",    "type": "military",         "severity": 5},
    "2022-06-13": {"event": "Crypto Winter Begins",      "type": "market_crash",     "severity": 3},
    "2022-09-13": {"event": "UK Gilt Crisis",            "type": "financial_crisis", "severity": 4},
    "2023-03-10": {"event": "SVB Collapse",              "type": "financial_crisis", "severity": 4},
    "2023-05-01": {"event": "First Republic Failure",    "type": "financial_crisis", "severity": 3},
    "2023-10-07": {"event": "Hamas Attack on Israel",     "type": "military",         "severity": 5},
    "2024-08-05": {"event": "Global Market Selloff",     "type": "market_crash",     "severity": 4},
    "2025-04-09": {"event": "Tariff Volatility",         "type": "economic",         "severity": 3},
    # Hebrew-specific events (Jewish calendar alignments)
    "2020-04-15": {"event": "Yom HaShoah 2020",          "type": "hebrew_calendar",  "severity": 2},
    "2020-12-10":{"event": "Hanukkah Begins 2020",       "type": "hebrew_calendar",  "severity": 1},
    "2021-03-27":{"event": "Purim 2021",                 "type": "hebrew_calendar",  "severity": 1},
    "2021-09-06":{"event": "Rosh Hashanah 5782",         "type": "hebrew_calendar",  "severity": 2},
    "2022-09-25":{"event": "Rosh Hashanah 5783",         "type": "hebrew_calendar",  "severity": 2},
    "2023-04-05":{"event": "Passover 2023",              "type": "hebrew_calendar",  "severity": 2},
    "2023-09-15":{"event": "Rosh Hashanah 5784",         "type": "hebrew_calendar",  "severity": 2},
    "2024-04-22":{"event": "Passover 2024",              "type": "hebrew_calendar",  "severity": 2},
    "2024-10-02":{"event": "Rosh Hashanah 5785",         "type": "hebrew_calendar",  "severity": 2},
    "2025-09-22":{"event": "Rosh Hashanah 5786",         "type": "hebrew_calendar",  "severity": 2},
}


def window_active_on(target_window, d, all_windows=WINDOWS):
    """Check if a window is active on a given date."""
    if target_window in all_windows:
        w = all_windows[target_window]
    elif target_window in AMP_WINDOWS:
        w = AMP_WINDOWS[target_window]
    else:
        return False
    delta = abs((d - w["epoch"]).days)
    cycle_pos = delta % target_window
    return cycle_pos <= w["zone"] or (target_window - cycle_pos) <= w["zone"]


def get_active_windows(d, all_windows=WINDOWS):
    """Get all windows active on a given date."""
    active = []
    for wval, wdata in all_windows.items():
        delta = abs((d - wdata["epoch"]).days)
        cycle_pos = delta % wval
        if cycle_pos <= wdata["zone"] or (wval - cycle_pos) <= wdata["zone"]:
            active.append(wval)
    return active


def compute_convergence_score(d):
    """Compute convergence score for a date (how many windows active)."""
    active = get_active_windows(d)
    return len(active)


def compute_hebrew_activation(d, hebrew_letter):
    """Check if a Hebrew letter bridge is active on a given date."""
    hb = HEBREW_BRIDGES[hebrew_letter]
    return window_active_on(hb["target"], d)


def compute_existing_bridge_activation(d, bridge_id):
    """Check if an existing bridge pathway is active on a given date."""
    bridge = EXISTING_BRIDGE_ZONES[bridge_id]
    active_count = sum(1 for w in bridge["windows"] if window_active_on(w, d))
    return active_count >= 2  # Bridge activates when both windows are active


def correlation(x, y):
    """Pearson correlation coefficient."""
    n = len(x)
    if n < 3:
        return 0.0
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    var_x = sum((xi - mean_x) ** 2 for xi in x)
    var_y = sum((yi - mean_y) ** 2 for yi in y)
    if var_x == 0 or var_y == 0:
        return 0.0
    return cov / math.sqrt(var_x * var_y)


def run_validation():
    """Run the full validation pipeline."""
    total_days = (END_DATE - START_DATE).days + 1
    
    print(f"=" * 70)
    print(f"HEBREW LETTER BRIDGE PATHWAY TEMPORAL VALIDATION")
    print(f"Analysis period: {START_DATE} to {END_DATE} ({total_days} days)")
    print(f"=" * 70)
    
    # === AXIS 1: Cross-reference Hebrew bridges with existing pathways ===
    print("\n[AXIS 1] Cross-referencing Hebrew letter bridges with 30 existing pathways...")
    
    # For each Hebrew letter, compute activation overlap with each existing bridge
    hebrew_existing_overlap = {}
    for letter in HEBREW_BRIDGES:
        hebrew_existing_overlap[letter] = {}
        for bridge_id in EXISTING_BRIDGE_ZONES:
            overlap_days = 0
            hebrew_active_days = 0
            both_active_days = 0
            for i in range(total_days):
                d = START_DATE + timedelta(days=i)
                h_active = compute_hebrew_activation(d, letter)
                e_active = compute_existing_bridge_activation(d, bridge_id)
                if h_active:
                    hebrew_active_days += 1
                if h_active and e_active:
                    both_active_days += 1
                if e_active:
                    overlap_days += 1
            
            # Jaccard-like overlap score
            union_days = hebrew_active_days + overlap_days - both_active_days
            overlap_score = both_active_days / union_days if union_days > 0 else 0
            
            # Conditional probability: P(Hebrew active | existing bridge active)
            cond_prob = both_active_days / overlap_days if overlap_days > 0 else 0
            
            hebrew_existing_overlap[letter][bridge_id] = {
                "overlap_score": round(overlap_score, 4),
                "cond_prob": round(cond_prob, 4),
                "both_active_days": both_active_days,
                "hebrew_active_days": hebrew_active_days,
                "existing_active_days": overlap_days,
            }
    
    # Find strongest overlaps
    print("\nStrongest Hebrew-Existing Bridge Overlaps:")
    for letter in HEBREW_BRIDGES:
        sorted_bridges = sorted(hebrew_existing_overlap[letter].items(), 
                                key=lambda x: x[1]["overlap_score"], reverse=True)
        top3 = sorted_bridges[:3]
        print(f"  {letter} ({HEBREW_BRIDGES[letter]['value']}):")
        for bid, data in top3:
            print(f"    {bid}: overlap={data['overlap_score']:.3f}, "
                  f"P(H|E)={data['cond_prob']:.3f}, "
                  f"both_active={data['both_active_days']}d")
    
    # === AXIS 2: Test activation during predicted convergence windows ===
    print("\n[AXIS 2] Testing Hebrew letter bridge activation during convergence windows...")
    
    # Define convergence windows (2+ core windows active)
    convergence_days = []
    hebrew_activation_during_conv = {letter: {"active": 0, "total_conv": 0} for letter in HEBREW_BRIDGES}
    
    for i in range(total_days):
        d = START_DATE + timedelta(days=i)
        active = get_active_windows(d)
        is_convergence = len(active) >= 2
        if is_convergence:
            convergence_days.append(d)
            for letter in HEBREW_BRIDGES:
                hebrew_activation_during_conv[letter]["total_conv"] += 1
                if compute_hebrew_activation(d, letter):
                    hebrew_activation_during_conv[letter]["active"] += 1
    
    print(f"\nTotal convergence days: {len(convergence_days)} ({100*len(convergence_days)/total_days:.1f}%)")
    print("\nHebrew letter activation during convergence windows:")
    
    hebrew_conv_rates = {}
    for letter in HEBREW_BRIDGES:
        data = hebrew_activation_during_conv[letter]
        rate = data["active"] / data["total_conv"] if data["total_conv"] > 0 else 0
        hebrew_conv_rates[letter] = rate
        print(f"  {letter:10s} ({HEBREW_BRIDGES[letter]['value']:>3d}): "
              f"{data['active']:>4d}/{data['total_conv']:>4d} = {rate:.3f} ({100*rate:.1f}%)")
    
    # Baseline: Hebrew activation on ALL days
    print("\nHebrew letter activation on ALL days (baseline):")
    hebrew_baseline_rates = {}
    for letter in HEBREW_BRIDGES:
        active_count = sum(1 for i in range(total_days) 
                          if compute_hebrew_activation(START_DATE + timedelta(days=i), letter))
        rate = active_count / total_days
        hebrew_baseline_rates[letter] = rate
        print(f"  {letter:10s} ({HEBREW_BRIDGES[letter]['value']:>3d}): "
              f"{active_count:>4d}/{total_days} = {rate:.3f} ({100*rate:.1f}%)")
    
    # Convergence amplification ratio
    print("\nConvergence Amplification Ratio (conv_rate / baseline_rate):")
    amplification_ratios = {}
    for letter in HEBREW_BRIDGES:
        conv_rate = hebrew_conv_rates[letter]
        baseline_rate = hebrew_baseline_rates[letter]
        ratio = conv_rate / baseline_rate if baseline_rate > 0 else 0
        amplification_ratios[letter] = ratio
        print(f"  {letter:10s}: {ratio:.3f}x ({'AMPLIFIED' if ratio > 1.1 else 'NEUTRAL' if ratio > 0.9 else 'SUPPRESSED'})")
    
    # === AXIS 3: Identify unique convergence patterns ===
    print("\n[AXIS 3] Identifying unique convergence patterns for Hebrew letter pathways...")
    
    # Pattern 1: Hebrew letters that activate together (co-activation matrix)
    print("\nHebrew Letter Co-activation Matrix:")
    co_activation = {}
    for l1 in HEBREW_BRIDGES:
        co_activation[l1] = {}
        for l2 in HEBREW_BRIDGES:
            if l1 != l2:
                both_active = 0
                l1_active = 0
                for i in range(total_days):
                    d = START_DATE + timedelta(days=i)
                    a1 = compute_hebrew_activation(d, l1)
                    a2 = compute_hebrew_activation(d, l2)
                    if a1:
                        l1_active += 1
                    if a1 and a2:
                        both_active += 1
                co_act = both_active / l1_active if l1_active > 0 else 0
                co_activation[l1][l2] = co_act
    
    # Print top co-activations
    for l1 in HEBREW_BRIDGES:
        sorted_co = sorted(co_activation[l1].items(), key=lambda x: x[1], reverse=True)
        top = sorted_co[:2]
        print(f"  {l1}: strongest co-activation with {top[0][0]} ({top[0][1]:.3f}), {top[1][0]} ({top[1][1]:.3f})")
    
    # Pattern 2: Hebrew-specific convergence windows (where Hebrew activates but no existing bridge does)
    print("\nHebrew-Unique Convergence Days (Hebrew active, no existing bridge active):")
    hebrew_unique_days = {letter: 0 for letter in HEBREW_BRIDGES}
    for i in range(total_days):
        d = START_DATE + timedelta(days=i)
        any_existing = any(compute_existing_bridge_activation(d, bid) for bid in EXISTING_BRIDGE_ZONES)
        for letter in HEBREW_BRIDGES:
            if compute_hebrew_activation(d, letter) and not any_existing:
                hebrew_unique_days[letter] += 1
    
    for letter in HEBREW_BRIDGES:
        print(f"  {letter:10s}: {hebrew_unique_days[letter]:>4d} unique days "
              f"({100*hebrew_unique_days[letter]/total_days:.2f}% of total)")
    
    # Pattern 3: Temporal clustering of Hebrew activations
    print("\nTemporal Clustering Analysis (Hebrew activation runs):")
    for letter in HEBREW_BRIDGES:
        runs = []
        current_run = 0
        for i in range(total_days):
            d = START_DATE + timedelta(days=i)
            if compute_hebrew_activation(d, letter):
                current_run += 1
            else:
                if current_run > 0:
                    runs.append(current_run)
                current_run = 0
        if current_run > 0:
            runs.append(current_run)
        
        avg_run = sum(runs) / len(runs) if runs else 0
        max_run = max(runs) if runs else 0
        print(f"  {letter:10s}: {len(runs):>4d} runs, avg={avg_run:.1f}d, max={max_run}d")
    
    # === AXIS 4: Validate against historical events ===
    print("\n[AXIS 4] Validating against historical events...")
    
    event_results = {}
    for date_str, event_data in HISTORICAL_EVENTS.items():
        event_date = date.fromisoformat(date_str)
        if event_date < START_DATE or event_date > END_DATE:
            continue
        
        # Check which Hebrew letters are active on this date
        active_hebrew = [l for l in HEBREW_BRIDGES if compute_hebrew_activation(event_date, l)]
        
        # Check convergence score
        conv_score = compute_convergence_score(event_date)
        
        # Check which existing bridges are active
        active_existing = [bid for bid in EXISTING_BRIDGE_ZONES 
                          if compute_existing_bridge_activation(event_date, bid)]
        
        event_results[date_str] = {
            "event": event_data["event"],
            "type": event_data["type"],
            "severity": event_data["severity"],
            "active_hebrew": active_hebrew,
            "hebrew_count": len(active_hebrew),
            "convergence_score": conv_score,
            "active_existing": len(active_existing),
        }
    
    print(f"\n{'Date':<12} {'Event':<30} {'Type':<18} {'Sev':>3} {'HB':>2} {'Conv':>4} {'Exist':>5}")
    print("-" * 80)
    for date_str in sorted(event_results.keys()):
        r = event_results[date_str]
        print(f"{date_str:<12} {r['event']:<30} {r['type']:<18} {r['severity']:>3} "
              f"{r['hebrew_count']:>2} {r['convergence_score']:>4} {r['active_existing']:>5}")
    
    # Statistical summary
    print("\nEvent Validation Summary:")
    financial_events = [r for r in event_results.values() if r["type"] in 
                       ("financial_crisis", "market_crash", "monetary_policy", "economic", "market_anomaly")]
    hebrew_events = [r for r in event_results.values() if r["type"] == "hebrew_calendar"]
    military_events = [r for r in event_results.values() if r["type"] in ("military", "political")]
    
    for category, events in [("Financial/Market", financial_events), 
                              ("Hebrew Calendar", hebrew_events),
                              ("Military/Political", military_events)]:
        if events:
            avg_hebrew = sum(e["hebrew_count"] for e in events) / len(events)
            avg_conv = sum(e["convergence_score"] for e in events) / len(events)
            avg_exist = sum(e["active_existing"] for e in events) / len(events)
            print(f"  {category:>20s}: n={len(events)}, avg_hebrew={avg_hebrew:.1f}, "
                  f"avg_conv={avg_conv:.1f}, avg_existing={avg_exist:.1f}")
    
    # === COMPOSITE VALIDATION SCORES ===
    print("\n" + "=" * 70)
    print("COMPOSITE VALIDATION SCORES")
    print("=" * 70)
    
    validation_scores = {}
    for letter in HEBREW_BRIDGES:
        # Component 1: Convergence amplification (weight 0.3)
        amp_score = min(amplification_ratios[letter] / 1.5, 1.0)  # Normalize to 1.5x = perfect
        
        # Component 2: Event coverage (weight 0.3)
        events_with_letter = sum(1 for r in event_results.values() if letter in r["active_hebrew"])
        event_score = min(events_with_letter / 5, 1.0)  # 5+ events = perfect
        
        # Component 3: Overlap with existing bridges (weight 0.2)
        max_overlap = max(hebrew_existing_overlap[letter][bid]["overlap_score"] 
                         for bid in EXISTING_BRIDGE_ZONES)
        overlap_score = min(max_overlap / 0.15, 1.0)  # 15% overlap = perfect
        
        # Component 4: Unique signal (weight 0.2)
        unique_ratio = hebrew_unique_days[letter] / total_days
        unique_score = min(unique_ratio / 0.05, 1.0)  # 5% unique days = perfect
        
        composite = 0.3 * amp_score + 0.3 * event_score + 0.2 * overlap_score + 0.2 * unique_score
        
        validation_scores[letter] = {
            "composite": round(composite, 4),
            "amplification": round(amp_score, 4),
            "event_coverage": round(event_score, 4),
            "bridge_overlap": round(overlap_score, 4),
            "unique_signal": round(unique_score, 4),
            "status": "VALIDATED" if composite >= 0.55 else "DEFERRED" if composite >= 0.40 else "REJECTED"
        }
    
    print(f"\n{'Letter':<10} {'Value':>5} {'Composite':>9} {'Amp':>5} {'Event':>5} {'Overlap':>7} {'Unique':>6} {'Status':<10}")
    print("-" * 65)
    for letter in HEBREW_BRIDGES:
        s = validation_scores[letter]
        print(f"{letter:<10} {HEBREW_BRIDGES[letter]['value']:>5} {s['composite']:>9.4f} "
              f"{s['amplification']:>5.3f} {s['event_coverage']:>5.3f} {s['bridge_overlap']:>7.3f} "
              f"{s['unique_signal']:>6.3f} {s['status']:<10}")
    
    validated = sum(1 for s in validation_scores.values() if s["status"] == "VALIDATED")
    deferred = sum(1 for s in validation_scores.values() if s["status"] == "DEFERRED")
    rejected = sum(1 for s in validation_scores.values() if s["status"] == "REJECTED")
    
    print(f"\nResults: {validated} validated, {deferred} deferred, {rejected} rejected "
          f"out of {len(HEBREW_BRIDGES)} Hebrew letter bridges")
    
    # === OUTPUT JSON ===
    output = {
        "metadata": {
            "task": "t_v22_4",
            "title": "v22.0_004: Hebrew Letter Bridge Pathway Temporal Validation",
            "date": "2026-06-04",
            "analysis_period": f"{START_DATE} to {END_DATE}",
            "total_days": total_days,
            "convergence_days": len(convergence_days),
            "convergence_pct": round(100 * len(convergence_days) / total_days, 2),
        },
        "hebrew_bridges": {
            letter: {
                "value": HEBREW_BRIDGES[letter]["value"],
                "target_window": HEBREW_BRIDGES[letter]["target"],
                "target_name": WINDOWS.get(HEBREW_BRIDGES[letter]["target"], {}).get("name", "AMP"),
                "bridge_type": HEBREW_BRIDGES[letter]["type"],
                "multiplier": HEBREW_BRIDGES[letter]["multiplier"],
                "convergence_rate": round(hebrew_conv_rates[letter], 4),
                "baseline_rate": round(hebrew_baseline_rates[letter], 4),
                "amplification_ratio": round(amplification_ratios[letter], 4),
                "unique_days": hebrew_unique_days[letter],
                "validation": validation_scores[letter],
            }
            for letter in HEBREW_BRIDGES
        },
        "summary": {
            "validated": validated,
            "deferred": deferred,
            "rejected": rejected,
            "total": len(HEBREW_BRIDGES),
            "validation_rate": round(validated / len(HEBREW_BRIDGES), 4),
        }
    }
    
    output_path = "/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0/reports/v22_004_validation_data.json"
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nValidation data saved to: {output_path}")
    
    return output


if __name__ == "__main__":
    results = run_validation()
