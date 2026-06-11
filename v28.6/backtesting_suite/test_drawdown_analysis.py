#!/usr/bin/env python3
"""
Test suite for drawdown_analysis.py module
Tests peak calculation, drawdown computation, duration tracking, and edge cases.
"""

import unittest
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from drawdown_analysis import DrawdownAnalyzer, calculate_drawdown_metrics, calculate_max_drawdown


class TestDrawdownAnalyzer(unittest.TestCase):
    """Test cases for DrawdownAnalyzer class"""
    
    def test_empty_equity_curve(self):
        """Test with empty equity curve"""
        analyzer = DrawdownAnalyzer([])
        result = analyzer.analyze()
        
        self.assertEqual(result.max_drawdown, 0.0)
        self.assertEqual(result.avg_drawdown, 0.0)
        self.assertEqual(result.max_drawdown_duration, 0)
        self.assertEqual(result.avg_drawdown_duration, 0)
        self.assertEqual(result.current_drawdown, 0.0)
        self.assertEqual(result.num_drawdown_periods, 0)
    
    def test_single_value(self):
        """Test with single value in equity curve"""
        analyzer = DrawdownAnalyzer([100.0])
        result = analyzer.analyze()
        
        self.assertEqual(result.max_drawdown, 0.0)
        self.assertEqual(result.current_drawdown, 0.0)
        self.assertEqual(result.num_drawdown_periods, 0)
    
    def test_monotonically_increasing(self):
        """Test with constantly increasing equity curve (no drawdown)"""
        equity_curve = [100, 110, 121, 133.1, 146.41]  # 10% growth each period
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.max_drawdown, 0.0)
        self.assertEqual(result.avg_drawdown, 0.0)
        self.assertEqual(result.num_drawdown_periods, 0)
        self.assertEqual(result.current_drawdown, 0.0)
    
    def test_simple_drawdown(self):
        """Test with a single drawdown period"""
        # Peak at 100, drops to 80, recovers to 100
        equity_curve = [100, 100, 100, 90, 80, 85, 90, 95, 100]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        # Max drawdown = 20/100 = 0.2
        self.assertAlmostEqual(result.max_drawdown, 0.2, places=4)
        self.assertEqual(result.num_drawdown_periods, 1)
        self.assertEqual(result.max_drawdown_duration, 5)  # Periods 3-7 (0-indexed)
        self.assertEqual(result.current_drawdown, 0.0)  # Recovered
    
    def test_multiple_drawdown_periods(self):
        """Test with multiple drawdown periods"""
        # Two drawdown periods: 100->80 (20% DD), 120->90 (25% DD)
        equity_curve = [100, 100, 90, 80, 90, 100, 120, 120, 110, 100, 90, 100, 110]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.num_drawdown_periods, 2)
        self.assertAlmostEqual(result.max_drawdown, 0.25, places=4)  # Second DD is larger
    
    def test_current_drawdown(self):
        """Test current drawdown when still in drawdown"""
        equity_curve = [100, 100, 90, 80, 85]  # Never recovers
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        # Current value is 85, peak was 100, so current drawdown = 15/100 = 0.15
        self.assertAlmostEqual(result.current_drawdown, 0.15, places=4)
    
    def test_drawdown_duration_tracking(self):
        """Test accurate tracking of drawdown durations"""
        # DD period 1: 2 periods (indices 1-2: 90, 80, then recovers at 100)
        # DD period 2: 2 periods (indices 5-6: 100, 90, then recovers at 110)
        equity_curve = [100, 90, 80, 100, 110, 100, 90, 110]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.num_drawdown_periods, 2)
        self.assertEqual(result.max_drawdown_duration, 2)
        self.assertEqual(result.avg_drawdown_duration, 2)  # (2+2)/2 = 2
    
    def test_average_drawdown_calculation(self):
        """Test average drawdown across periods"""
        # Two DDs: 20% and 10%
        equity_curve = [100, 80, 100, 100, 90, 100]  # DD1: 20%, DD2: 10%
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        # Average of 0.2 and 0.1 = 0.15
        self.assertAlmostEqual(result.avg_drawdown, 0.15, places=4)
    
    def test_new_all_time_high(self):
        """Test handling of new all-time highs"""
        # Peak updates to 110, so 105 is a drawdown from 110
        equity_curve = [100, 90, 100, 110, 105, 115]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        # Two DD periods: 100->90 (10%), 110->105 (4.5%)
        self.assertEqual(result.num_drawdown_periods, 2)
        self.assertAlmostEqual(result.max_drawdown, 0.1, places=4)  # First DD is larger
        self.assertEqual(result.current_drawdown, 0.0)  # At new high
    
    def test_zero_drawdown_recovery(self):
        """Test when equity returns exactly to peak (not above)"""
        equity_curve = [100, 90, 100, 100, 100]  # Returns to peak but doesn't exceed
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.num_drawdown_periods, 1)
        self.assertEqual(result.current_drawdown, 0.0)  # Exactly at peak
    
    def test_flat_equity_curve(self):
        """Test with no change in equity"""
        equity_curve = [100, 100, 100, 100, 100]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.max_drawdown, 0.0)
        self.assertEqual(result.num_drawdown_periods, 0)
    
    def test_rapid_recovery(self):
        """Test drawdown that recovers in one period"""
        equity_curve = [100, 90, 100]  # DD for only 1 period
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.num_drawdown_periods, 1)
        self.assertEqual(result.max_drawdown_duration, 1)
    
    def test_calculate_drawdown_metrics_function(self):
        """Test the convenience function calculate_drawdown_metrics"""
        equity_curve = [100, 90, 80, 90, 100]
        metrics = calculate_drawdown_metrics(equity_curve)
        
        self.assertIn('max_drawdown', metrics)
        self.assertIn('avg_drawdown', metrics)
        self.assertIn('max_drawdown_duration', metrics)
        self.assertIn('current_drawdown', metrics)
        self.assertIn('num_drawdown_periods', metrics)
        self.assertAlmostEqual(metrics['max_drawdown'], 0.2, places=4)
    
    def test_calculate_max_drawdown_function(self):
        """Test the simplified calculate_max_drawdown function"""
        equity_curve = [100, 90, 80, 90, 100, 100, 85, 100]
        max_dd = calculate_max_drawdown(equity_curve)
        
        # Two DDs: 20% and 15%, max is 20%
        self.assertAlmostEqual(max_dd, 0.2, places=4)
    
    def test_large_drawdown(self):
        """Test with very large drawdown (near 100%)"""
        equity_curve = [100, 50, 10, 5, 10, 50, 100]  # 95% drawdown
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertAlmostEqual(result.max_drawdown, 0.95, places=4)
        self.assertEqual(result.num_drawdown_periods, 1)
    
    def test_small_drawdown(self):
        """Test with very small drawdown"""
        equity_curve = [100, 99.9, 99.8, 99.9, 100]  # 0.2% drawdown
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertAlmostEqual(result.max_drawdown, 0.002, places=4)
    
    def test_two_value_equity_curve(self):
        """Test with exactly 2 values (minimal case)"""
        # No drawdown: [100, 110]
        equity_curve = [100, 110]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        self.assertEqual(result.num_drawdown_periods, 0)
        
        # With drawdown: [100, 90]
        equity_curve = [100, 90]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        self.assertEqual(result.num_drawdown_periods, 1)
        self.assertAlmostEqual(result.max_drawdown, 0.1, places=4)
        self.assertAlmostEqual(result.current_drawdown, 0.1, places=4)  # Still in DD
    
    def test_alternating_peaks(self):
        """Test with multiple small peaks and drawdowns"""
        # Four DDs: 5%, 2%, 3%, 4% (average = 3.5%)
        equity_curve = [100, 95, 100, 98, 100, 97, 100, 96, 100]
        analyzer = DrawdownAnalyzer(equity_curve)
        result = analyzer.analyze()
        
        self.assertEqual(result.num_drawdown_periods, 4)
        self.assertAlmostEqual(result.avg_drawdown, 0.035, places=4)  # Average of 5%, 2%, 3%, 4% DDs


if __name__ == '__main__':
    unittest.main()
