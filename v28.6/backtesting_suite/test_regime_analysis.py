#!/usr/bin/env python3
"""
Unit tests for regime analysis module in GOURMET v28.6 backtesting suite
"""

import unittest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from backtest_suite import GOURMETBacktester, BacktestResult, generate_synthetic_data


class TestRegimeAnalysis(unittest.TestCase):
    """Test regime analysis functionality"""
    
    def setUp(self):
        """Set up test data"""
        self.n_samples = 500
        self.start_date = datetime(2023, 1, 1)
        
        # Generate synthetic data
        self.pred_df, self.actual_df, self.regime_series = generate_synthetic_data(
            n_samples=self.n_samples, start_date=self.start_date
        )
        
        # Initialize backtester
        self.backtester = GOURMETBacktester(
            initial_capital=100000.0, risk_free_rate=0.02
        )
    
    def test_regime_alignment(self):
        """Test that regimes are correctly aligned with backtest periods"""
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        # Check that regime_performance has entries
        self.assertIsNotNone(result.regime_performance)
        self.assertGreater(len(result.regime_performance), 0)
        
        # Check that all expected regimes are present
        expected_regimes = {'bull', 'bear', 'sideways'}
        actual_regimes = set(result.regime_performance.keys())
        self.assertTrue(expected_regimes.issubset(actual_regimes))
    
    def test_per_regime_sharpe_calculation(self):
        """Test per-regime Sharpe ratio calculation"""
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        for regime, stats in result.regime_performance.items():
            # Sharpe ratio should be a float
            self.assertIn('sharpe_ratio', stats)
            self.assertIsInstance(stats['sharpe_ratio'], float)
            
            # Sharpe ratio should be finite
            self.assertFalse(np.isnan(stats['sharpe_ratio']))
            self.assertFalse(np.isinf(stats['sharpe_ratio']))
    
    def test_per_regime_max_drawdown_calculation(self):
        """Test per-regime maximum drawdown calculation"""
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        for regime, stats in result.regime_performance.items():
            # Max drawdown should be present
            self.assertIn('max_drawdown', stats)
            self.assertIsInstance(stats['max_drawdown'], float)
            
            # Max drawdown should be non-negative
            self.assertGreaterEqual(stats['max_drawdown'], 0.0)
            
            # Max drawdown should be less than 1 (100%)
            self.assertLessEqual(stats['max_drawdown'], 1.0)
    
    def test_per_regime_total_return_calculation(self):
        """Test per-regime total return calculation"""
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        for regime, stats in result.regime_performance.items():
            # Total return should be present
            self.assertIn('total_return', stats)
            self.assertIsInstance(stats['total_return'], float)
    
    def test_per_regime_volatility_calculation(self):
        """Test per-regime annualized volatility calculation"""
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        for regime, stats in result.regime_performance.items():
            # Annualized volatility should be present
            self.assertIn('annualized_volatility', stats)
            self.assertIsInstance(stats['annualized_volatility'], float)
            self.assertGreaterEqual(stats['annualized_volatility'], 0.0)
    
    def test_custom_regime_input(self):
        """Test support for custom regime labels"""
        # Create custom regime labels (high/low volatility instead of bull/bear)
        timestamps = pd.date_range(
            start=self.start_date, periods=self.n_samples, freq='D'
        )
        
        # Simple custom regime: alternate between high and low vol
        custom_regimes = pd.Series(
            ['high_vol' if i % 100 < 50 else 'low_vol' for i in range(self.n_samples)],
            index=timestamps
        )
        
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, custom_regimes
        )
        
        # Check that custom regimes are recognized
        self.assertIn('high_vol', result.regime_performance)
        self.assertIn('low_vol', result.regime_performance)
    
    def test_regime_performance_schema_integrity(self):
        """Test that regime performance output integrates with existing schema"""
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        # Check BacktestResult has regime_performance
        self.assertIsInstance(result, BacktestResult)
        self.assertIsInstance(result.regime_performance, dict)
        
        # Check each regime's stats have required fields
        required_fields = [
            'sharpe_ratio', 'max_drawdown', 'total_return',
            'annualized_volatility', 'win_rate', 'sample_count',
            'avg_return', 'min_return', 'max_return'
        ]
        
        for regime, stats in result.regime_performance.items():
            for field in required_fields:
                self.assertIn(field, stats, f"Missing field '{field}' in {regime} stats")
    
    def test_empty_regime_handling(self):
        """Test handling of empty or invalid regime data"""
        # Test with None regimes
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, None
        )
        
        # Should have empty regime performance
        self.assertEqual(len(result.regime_performance), 0)
    
    def test_single_sample_regime(self):
        """Test regime with only one sample (edge case)"""
        # Create data with one regime having only one sample
        timestamps = pd.date_range(
            start=self.start_date, periods=10, freq='D'
        )
        
        # 9 samples of 'bull', 1 sample of 'bear'
        regimes = pd.Series(
            ['bull'] * 9 + ['bear'],
            index=timestamps
        )
        
        pred_df = pd.DataFrame({
            'timestamp': timestamps,
            'predicted_return': np.random.normal(0.001, 0.01, 10),
            'confidence': np.random.uniform(0.5, 1.0, 10)
        })
        
        actual_df = pd.DataFrame({
            'timestamp': timestamps,
            'actual_return': np.random.normal(0.0005, 0.01, 10)
        })
        
        result = self.backtester.run_backtest(
            pred_df, actual_df, regimes
        )
        
        # Bear regime has only 1 sample, should be skipped
        self.assertNotIn('bear', result.regime_performance)
        self.assertIn('bull', result.regime_performance)
    
    def test_position_aligned_regime_input(self):
        """Test regime input aligned by position (not timestamp)"""
        # Create regime labels as a list (aligned by position)
        regimes_list = ['bull'] * 300 + ['bear'] * 200
        
        # Trim to match n_samples
        regimes_list = regimes_list[:self.n_samples]
        
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, regimes_list
        )
        
        # Check that regimes are recognized
        self.assertIn('bull', result.regime_performance)
        self.assertIn('bear', result.regime_performance)
    
    def test_regime_aware_strategy_simulation(self):
        """Test regime-aware strategy simulation"""
        # This test simulates a strategy that adjusts based on regime
        # For now, just verify that regime analysis works with simulated strategy returns
        result = self.backtester.run_backtest(
            self.pred_df, self.actual_df, self.regime_series
        )
        
        # Check that per-regime metrics are calculated
        for regime in ['bull', 'bear', 'sideways']:
            if regime in result.regime_performance:
                stats = result.regime_performance[regime]
                self.assertIn('sharpe_ratio', stats)
                self.assertIn('max_drawdown', stats)
                self.assertIn('total_return', stats)


if __name__ == '__main__':
    unittest.main(verbosity=2)
