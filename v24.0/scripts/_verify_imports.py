#!/usr/bin/env python3
"""Verify production script imports."""
import sys
sys.path.insert(0, 'scripts')
sys.path.insert(0, 'predictions')
from engine_v6_production import generate_results_json
from temporal_prediction_engine_v6 import AMP_AMP_INTERACTIONS, MODULATION
print("Production script imports OK")
print("MODULATION: %d amp windows" % len(MODULATION))
print("AMP_AMP_INTERACTIONS: %d pairs" % len(AMP_AMP_INTERACTIONS))
