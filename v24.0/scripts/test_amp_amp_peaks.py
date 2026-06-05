#!/usr/bin/env python3
"""Test amplification interactions with correct epoch math."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'predictions'))
from temporal_prediction_engine_v6 import (
    TemporalEngineV6, MODULATION, AMP_AMP_INTERACTIONS, AMPLIFICATION_WINDOWS,
    ADAPTIVE_ZONES, WINDOW_EPOCHS
)
from datetime import date, timedelta

e = TemporalEngineV6()

# Check epoch alignment for 888
epoch888 = WINDOW_EPOCHS[888]
zone888 = ADAPTIVE_ZONES[888]  # 88
peak888 = max(1, zone888 // 3)  # 29

print(f"888 epoch: {epoch888}, zone: {zone888}, peak: {peak888}")
print(f"888 cycle length: 888 days")
print(f"888 active zone: positions 0-{zone888} and {888-zone888}-887")
print(f"888 peak zone: positions 0-{peak888} and {888-peak888}-887")

# Find when 888 was at position 0 (peak start) near June 2026
# days_since_epoch % 888 == 0 means position 0
# Find the cycle number
days_to_june = (date(2026, 6, 1) - epoch888).days
cycle_num = days_to_june // 888
print(f"\nDays from 888 epoch to 2026-06-01: {days_to_june}")
print(f"888 cycle number at June 2026: ~{cycle_num}")
print(f"Next 888 peak (pos=0): {epoch888 + timedelta(days=(cycle_num+1)*888)}")
print(f"Prev 888 peak (pos=0): {epoch888 + timedelta(days=cycle_num*888)}")

# Test the actual June convergence dates
print("\n=== June 10-17 2026 detail ===")
for day in range(10, 18):
    d = date(2026, 6, day)
    phases = e.all_phases(d)
    active = sorted([w for w, p in phases.items() if p["is_active"]])
    amps = sorted([w for w in active if w in AMPLIFICATION_WINDOWS])
    cores = sorted([w for w in active if w in [55,56,100,111,124,127,138,279,666]])
    
    # Compute modulation for active cores
    mods = {}
    for c in cores:
        mods[c] = e._modulation(c, active, phases)
    
    print(f"  June {day}: cores={cores} amps={amps}")
    for c in cores:
        if mods[c] != 1.0:
            print(f"    {c}d modulation: {mods[c]:.4f}")

# Test: 222+888 amp-amp interaction
print("\n=== 222+888 overlap scan ===")
epoch222 = WINDOW_EPOCHS[222]
print(f"222 epoch: {epoch222}, zone: {ADAPTIVE_ZONES[222]}")
for i in range(365):
    d = date(2026, 6, 1) + timedelta(days=i)
    phases = e.all_phases(d)
    if phases[222]["is_active"] and phases[888]["is_active"]:
        p2 = phases[222]["position_ratio"]
        p8 = phases[888]["position_ratio"]
        d2 = abs(p2 - 0.5) * 2
        d8 = abs(p8 - 0.5) * 2
        active = [w for w, p in phases.items() if p["is_active"]]
        mod55 = e._modulation(55, active, phases)
        print(f"  {d}: 222@pr={p2:.3f}(pd={d2:.3f}) 888@pr={p8:.3f}(pd={d8:.3f}) mod55={mod55:.4f}")
        if i > 30:
            break

print("\n=== Done ===")
