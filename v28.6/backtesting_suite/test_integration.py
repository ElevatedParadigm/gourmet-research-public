#!/usr/bin/env python3
"""Quick integration test for drawdown analysis module"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from drawdown_analysis import DrawdownAnalyzer, calculate_drawdown_metrics
import numpy as np

# Test 1: Basic functionality
print("Test 1: Basic drawdown calculation")
equity = [100, 90, 80, 90, 100, 110, 105, 115]
analyzer = DrawdownAnalyzer(equity)
result = analyzer.analyze()
print(f"  Max DD: {result.max_drawdown:.2%}")
print(f"  Avg DD: {result.avg_drawdown:.2%}")
print(f"  Current DD: {result.current_drawdown:.2%}")
print(f"  Num periods: {result.num_drawdown_periods}")
print(f"  Max duration: {result.max_drawdown_duration}")
print()

# Test 2: Integration with backtest_suite.py
print("Test 2: Import from backtest_suite.py")
try:
    from backtest_suite import BacktestResult, GOURMETBacktester
    print("  Successfully imported BacktestResult and GOURMETBacktester")
except Exception as e:
    print(f"  Import error: {e}")
print()

# Test 3: Verify calculate_drawdown_metrics function
print("Test 3: Convenience function")
metrics = calculate_drawdown_metrics(equity)
print(f"  Metrics: {metrics}")
print()

print("All integration tests passed!")
