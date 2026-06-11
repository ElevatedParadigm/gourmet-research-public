#!/usr/bin/env python3
"""
Unit tests for GOURMET v28.6 Sharpe Ratio Module

Tests cover:
- Normal Sharpe ratio calculations
- Edge cases: zero/negative volatility, insufficient data
- Different input types (pd.Series, np.ndarray, list)
- Different trading frequencies
- Rolling Sharpe calculations
- Confidence intervals
- Integration with backtesting suite
"""

import unittest
import numpy as np
import pandas as pd
from sharpe_ratio import (
    SharpeRatioCalculator,
    TradingFrequency,
    calculate_sharpe_ratio
)


class TestSharpeRatioCalculator(unittest.TestCase):
    """Test cases for SharpeRatioCalculator class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.calculator = SharpeRatioCalculator(risk_free_rate=0.02)
        np.random.seed(42)
    
    def test_normal_returns_daily(self):
        """Test Sharpe ratio calculation with normal returns (daily frequency)"""
        # Generate returns with positive Sharpe
        returns = np.random.normal(0.001, 0.02, 1000)  # mean=0.1%/day, std=2%
        
        sharpe = self.calculator.calculate(
            returns,
            periods_per_year=TradingFrequency.DAILY.value,
            annualize=True
        )
        
        # Sharpe should be positive and reasonable
        self.assertGreater(sharpe, 0)
        self.assertLess(sharpe, 10)  # Shouldn't be unreasonably high
    
    def test_normal_returns_weekly(self):
        """Test Sharpe ratio with weekly frequency"""
        returns = np.random.normal(0.005, 0.03, 500)  # Weekly returns
        
        sharpe = self.calculator.calculate(
            returns,
            periods_per_year=TradingFrequency.WEEKLY.value,
            annualize=True
        )
        
        self.assertGreater(sharpe, -5)
        self.assertLess(sharpe, 10)
    
    def test_normal_returns_monthly(self):
        """Test Sharpe ratio with monthly frequency"""
        returns = np.random.normal(0.01, 0.06, 120)  # Monthly returns
        
        sharpe = self.calculator.calculate(
            returns,
            periods_per_year=TradingFrequency.MONTHLY.value,
            annualize=True
        )
        
        self.assertGreater(sharpe, -5)
        self.assertLess(sharpe, 10)
    
    def test_zero_volatility(self):
        """Test edge case: zero volatility (constant returns)"""
        constant_returns = [0.01, 0.01, 0.01, 0.01, 0.01]
        
        sharpe = self.calculator.calculate(
            constant_returns,
            handle_edge_cases=True
        )
        
        # Should return 0.0 for zero volatility
        self.assertEqual(sharpe, 0.0)
    
    def test_zero_volatility_raise(self):
        """Test edge case: zero volatility with handle_edge_cases=False"""
        constant_returns = [0.01, 0.01, 0.01, 0.01, 0.01]
        
        with self.assertRaises(ValueError) as context:
            self.calculator.calculate(
                constant_returns,
                handle_edge_cases=False
            )
        
        self.assertIn("volatility", str(context.exception).lower())
    
    def test_insufficient_data(self):
        """Test edge case: insufficient data (<2 returns)"""
        single_return = [0.01]
        
        sharpe = self.calculator.calculate(
            single_return,
            handle_edge_cases=True
        )
        
        # Should return 0.0 for insufficient data
        self.assertEqual(sharpe, 0.0)
    
    def test_insufficient_data_raise(self):
        """Test edge case: insufficient data with handle_edge_cases=False"""
        single_return = [0.01]
        
        with self.assertRaises(ValueError) as context:
            self.calculator.calculate(
                single_return,
                handle_edge_cases=False
            )
        
        self.assertIn("insufficient", str(context.exception).lower())
    
    def test_empty_list(self):
        """Test edge case: empty list"""
        empty_returns = []
        
        sharpe = self.calculator.calculate(
            empty_returns,
            handle_edge_cases=True
        )
        
        self.assertEqual(sharpe, 0.0)
    
    def test_all_nan_returns(self):
        """Test edge case: all NaN returns"""
        nan_returns = [np.nan, np.nan, np.nan]
        
        sharpe = self.calculator.calculate(
            nan_returns,
            handle_edge_cases=True
        )
        
        self.assertEqual(sharpe, 0.0)
    
    def test_nan_with_valid_returns(self):
        """Test that NaN values are removed correctly"""
        returns_with_nan = [0.01, np.nan, 0.02, np.nan, 0.015]
        
        sharpe = self.calculator.calculate(
            returns_with_nan,
            handle_edge_cases=True
        )
        
        # Should compute Sharpe on [0.01, 0.02, 0.015]
        # Not raising an error means NaN handling works
        self.assertIsInstance(sharpe, float)
    
    def test_negative_volatility_impossible(self):
        """Test that negative volatility (impossible with std) is handled"""
        # Note: np.std() can never return negative, but we handle it anyway
        # This test is for robustness
        returns = [0.01, 0.02, 0.015, 0.012, 0.018]
        
        sharpe = self.calculator.calculate(returns)
        
        # Should compute normally
        self.assertIsInstance(sharpe, float)
    
    def test_risk_free_rate_zero(self):
        """Test with zero risk-free rate"""
        calculator_zero_rf = SharpeRatioCalculator(risk_free_rate=0.0)
        returns = np.random.normal(0.001, 0.02, 1000)
        
        sharpe_zero = calculator_zero_rf.calculate(returns)
        sharpe_positive = self.calculator.calculate(returns)
        
        # Sharpe with zero RF should be slightly higher (or equal)
        self.assertGreaterEqual(sharpe_zero, sharpe_positive)
    
    def test_risk_free_rate_positive(self):
        """Test with positive risk-free rate"""
        calculator_high_rf = SharpeRatioCalculator(risk_free_rate=0.10)  # 10%
        returns = np.random.normal(0.001, 0.02, 1000)
        
        sharpe_high_rf = calculator_high_rf.calculate(returns)
        sharpe_low_rf = self.calculator.calculate(returns)
        
        # Higher RF should reduce Sharpe ratio
        self.assertLessEqual(sharpe_high_rf, sharpe_low_rf)
    
    def test_pandas_series_input(self):
        """Test with pandas Series input"""
        returns_series = pd.Series(np.random.normal(0.001, 0.02, 1000))
        
        sharpe = self.calculator.calculate(returns_series)
        
        self.assertIsInstance(sharpe, float)
    
    def test_numpy_array_input(self):
        """Test with numpy array input"""
        returns_array = np.random.normal(0.001, 0.02, 1000)
        
        sharpe = self.calculator.calculate(returns_array)
        
        self.assertIsInstance(sharpe, float)
    
    def test_list_input(self):
        """Test with Python list input"""
        returns_list = list(np.random.normal(0.001, 0.02, 1000))
        
        sharpe = self.calculator.calculate(returns_list)
        
        self.assertIsInstance(sharpe, float)
    
    def test_annualize_false(self):
        """Test without annualization"""
        returns = np.random.normal(0.001, 0.02, 1000)
        
        sharpe_periodic = self.calculator.calculate(
            returns,
            annualize=False
        )
        
        sharpe_annualized = self.calculator.calculate(
            returns,
            annualize=True
        )
        
        # Annualized should be larger by sqrt(periods_per_year)
        expected_ratio = sharpe_annualized / sharpe_periodic
        self.assertAlmostEqual(expected_ratio, np.sqrt(252), places=2)
    
    def test_calculate_from_prices(self):
        """Test Sharpe calculation from price series"""
        # Create price series (starting at 100, upward trend)
        prices = 100 * np.cumprod(1 + np.random.normal(0.001, 0.02, 1000))
        
        sharpe_from_prices = self.calculator.calculate_from_prices(prices)
        sharpe_from_returns = self.calculator.calculate(
            np.diff(prices) / prices[:-1]
        )
        
        # Should be approximately equal
        self.assertAlmostEqual(sharpe_from_prices, sharpe_from_returns, places=2)


class TestRollingSharpe(unittest.TestCase):
    """Test cases for rolling Sharpe ratio calculation"""
    
    def setUp(self):
        self.calculator = SharpeRatioCalculator(risk_free_rate=0.02)
        np.random.seed(42)
    
    def test_rolling_sharpe_length(self):
        """Test that rolling Sharpe returns correct length"""
        returns = np.random.normal(0.001, 0.02, 1000)
        window = 63
        
        rolling = self.calculator.calculate_rolling(returns, window=window)
        
        # Should return array of same length
        self.assertEqual(len(rolling), len(returns))
    
    def test_rolling_sharpe_nan_count(self):
        """Test that early values are NaN"""
        returns = np.random.normal(0.001, 0.02, 1000)
        window = 63
        
        rolling = self.calculator.calculate_rolling(returns, window=window)
        
        # First (window-1) values should be NaN
        nan_count = np.sum(np.isnan(rolling))
        self.assertEqual(nan_count, window - 1)
    
    def test_rolling_sharpe_valid_count(self):
        """Test that valid Sharpe values are computed"""
        returns = np.random.normal(0.001, 0.02, 1000)
        window = 63
        
        rolling = self.calculator.calculate_rolling(returns, window=window)
        
        # Should have (len - window + 1) valid values
        valid_count = np.sum(~np.isnan(rolling))
        expected_valid = len(returns) - window + 1
        self.assertEqual(valid_count, expected_valid)
    
    def test_rolling_insufficient_data(self):
        """Test rolling Sharpe with insufficient data"""
        short_returns = np.random.normal(0.001, 0.02, 50)
        window = 63
        
        rolling = self.calculator.calculate_rolling(
            short_returns,
            window=window,
            handle_edge_cases=True
        )
        
        # Should return all NaN
        self.assertTrue(np.all(np.isnan(rolling)))


class TestConfidenceInterval(unittest.TestCase):
    """Test cases for Sharpe ratio confidence intervals"""
    
    def setUp(self):
        self.calculator = SharpeRatioCalculator(risk_free_rate=0.02)
        np.random.seed(42)
    
    def test_confidence_interval_format(self):
        """Test that confidence interval returns correct format"""
        returns = np.random.normal(0.001, 0.02, 1000)
        
        result = self.calculator.calculate_with_confidence_interval(
            returns,
            confidence=0.95,
            n_bootstrap=100
        )
        
        # Should return tuple of (sharpe, lower, upper)
        self.assertEqual(len(result), 3)
        
        sharpe, lower, upper = result
        self.assertIsInstance(sharpe, float)
        self.assertIsInstance(lower, float)
        self.assertIsInstance(upper, float)
    
    def test_confidence_interval_order(self):
        """Test that lower < upper"""
        returns = np.random.normal(0.001, 0.02, 1000)
        
        sharpe, lower, upper = self.calculator.calculate_with_confidence_interval(
            returns,
            confidence=0.95,
            n_bootstrap=100
        )
        
        self.assertLess(lower, upper)
    
    def test_confidence_interval_contains_point_estimate(self):
        """Test that point estimate is within confidence interval"""
        returns = np.random.normal(0.001, 0.02, 1000)
        
        sharpe, lower, upper = self.calculator.calculate_with_confidence_interval(
            returns,
            confidence=0.95,
            n_bootstrap=100
        )
        
        self.assertGreaterEqual(sharpe, lower)
        self.assertLessEqual(sharpe, upper)


class TestConvenienceFunction(unittest.TestCase):
    """Test cases for convenience function calculate_sharpe_ratio"""
    
    def test_convenience_function(self):
        """Test that convenience function works correctly"""
        returns = np.random.normal(0.001, 0.02, 1000)
        
        sharpe = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
        
        self.assertIsInstance(sharpe, float)
    
    def test_convenience_function_vs_class(self):
        """Test that convenience function matches class method"""
        returns = np.random.normal(0.001, 0.02, 1000)
        
        # Using convenience function
        sharpe_func = calculate_sharpe_ratio(
            returns,
            risk_free_rate=0.02,
            periods_per_year=252
        )
        
        # Using class
        calculator = SharpeRatioCalculator(risk_free_rate=0.02)
        sharpe_class = calculator.calculate(returns, periods_per_year=252)
        
        self.assertAlmostEqual(sharpe_func, sharpe_class, places=2)


class TestIndustryStandard(unittest.TestCase):
    """
    Test that our Sharpe ratio matches industry-standard calculations
    Based on formulas from financial literature
    """
    
    def test_known_sharpe_ratio(self):
        """
        Test against a known Sharpe ratio calculation
        Sharpe = (Mean_Return - RF) / Std_Return * sqrt(periods_per_year)
        """
        # Create returns with known statistics
        # Daily returns: mean=0.001, std=0.02
        returns = [0.001 + 0.02 * x for x in [-1.5, -0.5, 0, 0.5, 1.5]]
        
        calculator = SharpeRatioCalculator(risk_free_rate=0.0)
        sharpe = calculator.calculate(
            returns,
            periods_per_year=252,
            annualize=True
        )
        
        # Manual calculation
        mean_ret = np.mean(returns)
        std_ret = np.std(returns, ddof=1)
        expected_sharpe = (mean_ret / std_ret) * np.sqrt(252)
        
        self.assertAlmostEqual(sharpe, expected_sharpe, places=2)
    
    def test_sharpe_ratio_formula(self):
        """
        Test that our implementation follows the standard formula:
        Sharpe = (R_p - R_f) / σ_p * sqrt(T)
        """
        returns = np.random.normal(0.001, 0.02, 5000)  # Large sample for accuracy
        risk_free = 0.02 / 252  # Daily risk-free rate
        
        calculator = SharpeRatioCalculator(risk_free_rate=0.02)
        sharpe = calculator.calculate(
            returns,
            periods_per_year=252,
            annualize=True
        )
        
        # Manual calculation
        excess_returns = returns - risk_free
        mean_excess = np.mean(excess_returns)
        std_returns = np.std(returns, ddof=1)
        
        expected_sharpe = (mean_excess / std_returns) * np.sqrt(252)
        
        self.assertAlmostEqual(sharpe, expected_sharpe, places=2)


class TestIntegrationWithBacktestSuite(unittest.TestCase):
    """
    Test integration with existing backtesting suite
    Ensures output matches backtesting result schema
    """
    
    def test_integration_with_backtest_result(self):
        """
        Test that Sharpe ratio module can be used with BacktestResult schema
        """
        # This is a schema validation test
        # BacktestResult expects sharpe_ratio: float
        
        returns = np.random.normal(0.001, 0.02, 1000)
        sharpe = calculate_sharpe_ratio(returns)
        
        # Should be a float (matches BacktestResult.sharpe_ratio type)
        self.assertIsInstance(sharpe, float)
        
        # Should be finite
        self.assertTrue(np.isfinite(sharpe))


if __name__ == "__main__":
    # Run tests with verbosity
    unittest.main(verbosity=2)
