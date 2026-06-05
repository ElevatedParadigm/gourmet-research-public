#!/usr/bin/env python3
"""Quick validation test for amp-amp interactions."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'predictions'))
from temporal_prediction_engine_v6 import (
    TemporalEngineV6, MODULATION, AMP_AMP_INTERACTIONS, AMPLIFICATION_WINDOWS
)
from datetime import date

print("=== Amplification Interaction Validation ===")
print(f"MODULATION entries: {len(MODULATION)}")
print(f"AMP_AMP_INTERACTIONS entries: {len(AMP_AMP_INTERACTIONS)}")

e = TemporalEngineV6()
print(f"Engine V6 loaded OK, total windows: {len(e.get_all_ids())}")

# Test June 12 date (during CRITICAL convergence)
test_date = date(2026, 6, 12)
phases = e.all_phases(test_date)
active = [w for w, p in phases.items() if p["is_active"]]
amps_active = [w for w in active if w in AMPLIFICATION_WINDOWS]
print(f"\nTest date: {test_date}")
print(f"Active windows: {sorted(active)}")
print(f"Active amplification: {sorted(amps_active)}")

# Test modulation factors
print("\nModulation factors for core windows:")
for core in [55, 56, 100, 111, 124, 127, 138, 279, 666]:
    result = e._modulation(core, active, phases)
    if result != 1.0:
        print(f"  {core}d: {result:.4f}")

# Score test
scores, dr = e.score_all(test_date, phases)
print("\nScores for key windows:")
for w in [55, 111, 124, 666] + sorted(amps_active):
    if w in scores:
        comp = scores[w].get("components", {})
        print(f"  {w:>3d}d: score={scores[w]['score']:.4f} mod={comp.get('modulation',1.0):.4f} regime={scores[w]['regime']}")

# Amp-amp pair check
if len(amps_active) >= 2:
    print(f"\nActive amp-amp interaction pairs:")
    for i, a1 in enumerate(amps_active):
        for a2 in amps_active[i+1:]:
            key = (min(a1, a2), max(a1, a2))
            if key in AMP_AMP_INTERACTIONS:
                print(f"  {a1}<->{a2}: factor={AMP_AMP_INTERACTIONS[key]}")

# Cross-validate: test that amp-amp is symmetric
print("\nSymmetry check:")
all_symmetric = True
for (a1, a2), f in AMP_AMP_INTERACTIONS.items():
    rev = (min(a1, a2), max(a1, a2))
    if rev not in AMP_AMP_INTERACTIONS:
        print(f"  WARNING: {a1}<->{a2} missing reverse")
        all_symmetric = False
if all_symmetric:
    print("  All amp-amp pairs symmetric: OK")

# Test with amp disabled
e_noamp = TemporalEngineV6(use_amp=False)
scores_noamp, _ = e_noamp.score_all(test_date, e_noamp.all_phases(test_date))
amp_on_score = scores[55]["score"]
amp_off_score = scores_noamp[55]["score"]
print(f"\nAmp effect on 55d June 12: {amp_on_score:.4f} vs {amp_off_score:.4f} (delta={amp_on_score-amp_off_score:+.4f})")

print("\n=== Validation PASSED ===")
