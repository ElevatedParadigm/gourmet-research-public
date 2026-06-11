#!/usr/bin/env python3
"""
GOURMET v28.6 - Sharpe Ratio Module
Comprehensive Sharpe ratio computation with proper edge case handling.

Features:
- Annualized Sharpe ratio with configurable risk-free rate
- Handles edge cases: zero/negative volatility, insufficient data
- Supports different trading period frequencies
- Industry-standard calculation matching major financial libraries
"""

import numpy as np
import pandas as pd
from typing import Union, Optional, Tuple
from enum import Enum


class TradingFrequency(Enum):
    """Common trading period frequencies for annualization"""
    DAILY = 252
    WEEKLY = 52
    MONTHLY = 12
    QUARTERLY = 4
    ANNUAL = 1
    HOURLY = 252 * 6.5  # 6.5 hour trading day
    MINUTE = 252 * 6.5 * 60


class SharpeRatioCalculator:
    """
    Calculate annualized Sharpe ratio with robust edge case handling.
    
    The Sharpe ratio measures risk-adjusted return:
    Sharpe = (R_p - R_f) / σ_p
    
    Where:
    - R_p = Portfolio return
    - R_f = Risk-free rate
    - σ_p = Portfolio standard deviation (volatility)
    
    Annualized Sharpe = Sharpe * sqrt(periods_per_year)
    """
    
    def __init__(self, risk_free_rate: float = 0.0):
        """
        Initialize Sharpe ratio calculator.
        
        Args:
            risk_free_rate: Annual risk-free rate (default 0.0)
                          Examples: 0.02 for 2%, 0.05 for 5%
        """
        self.risk_free_rate = risk_free_rate
    
    def calculate(
        self,
        returns: Union[pd.Series, np.ndarray, list],
        periods_per_year: int = TradingFrequency.DAILY.value,
        annualize: bool = True,
        handle_edge_cases: bool = True
    ) -> float:
        """
        Calculate annualized Sharpe ratio from return series.
        
        Args:
            returns: Array-like of periodic returns (not prices)
            periods_per_year: Number of trading periods in a year
                            Use TradingFrequency enum or custom int
            annualize: If True, annualize the Sharpe ratio
            handle_edge_cases: If True, return 0.0 for edge cases
                            If False, raise exceptions for edge cases
        
        Returns:
            Annualized Sharpe ratio (or periodic if annualize=False)
            
        Raises:
            ValueError: If returns have insufficient data and handle_edge_cases=False
            ValueError: If volatility is zero/negative and handle_edge_cases=False
        """
        # Convert to numpy array for computation
        returns_array = self._to_numpy(returns)
        
        # Edge case: Insufficient data
        if len(returns_array) < 2:
            if handle_edge_cases:
                return 0.0
            else:
                raise ValueError(
                    f"Insufficient data: need at least 2 returns, got {len(returns_array)}"
                )
        
        # Edge case: All returns are NaN
        if np.all(np.isnan(returns_array)):
            if handle_edge_cases:
                return 0.0
            else:
                raise ValueError("All returns are NaN")
        
        # Remove NaN values
        returns_array = returns_array[~np.isnan(returns_array)]
        
        # Re-check after removing NaN
        if len(returns_array) < 2:
            if handle_edge_cases:
                return 0.0
            else:
                raise ValueError(
                    f"Insufficient data after removing NaN: got {len(returns_array)} valid returns"
                )
        
        # Calculate mean return and volatility
        mean_return = np.mean(returns_array)
        volatility = np.std(returns_array, ddof=1)  # Sample standard deviation
        
        # Edge case: Zero or negative volatility
        if volatility <= 0:
            if handle_edge_cases:
                return 0.0
            else:
                raise ValueError(
                    f"Invalid volatility: {volatility}. Must be positive."
                )
        
        # Calculate periodic Sharpe ratio
        # Adjust risk-free rate for the period
        periodic_rf = self.risk_free_rate / periods_per_year
        excess_return = mean_return - periodic_rf
        sharpe_periodic = excess_return / volatility
        
        # Annualize if requested
        if annualize:
            sharpe_annualized = sharpe_periodic * np.sqrt(periods_per_year)
            return sharpe_annualized
        else:
            return sharpe_periodic
    
    def calculate_from_prices(
        self,
        prices: Union[pd.Series, np.ndarray, list],
        periods_per_year: int = TradingFrequency.DAILY.value,
        annualize: bool = True,
        handle_edge_cases: bool = True
    ) -> float:
        """
        Calculate Sharpe ratio from price series (computes returns internally).
        
        Args:
            prices: Array-like of prices (not returns)
            periods_per_year: Number of trading periods in a year
            annualize: If True, annualize the Sharpe ratio
            handle_edge_cases: If True, return 0.0 for edge cases
        
        Returns:
            Annualized Sharpe ratio
        """
        prices_array = self._to_numpy(prices)
        
        # Calculate returns from prices
        returns = np.diff(prices_array) / prices_array[:-1]
        
        return self.calculate(
            returns,
            periods_per_year=periods_per_year,
            annualize=annualize,
            handle_edge_cases=handle_edge_cases
        )
    
    def calculate_rolling(
        self,
        returns: Union[pd.Series, np.ndarray, list],
        window: int = 63,  # ~3 months of trading days
        periods_per_year: int = TradingFrequency.DAILY.value,
        annualize: bool = True,
        handle_edge_cases: bool = True
    ) -> np.ndarray:
        """
        Calculate rolling Sharpe ratio over a sliding window.
        
        Args:
            returns: Array-like of periodic returns
            window: Size of the rolling window
            periods_per_year: Number of trading periods in a year
            annualize: If True, annualize the Sharpe ratios
            handle_edge_cases: If True, return NaN for insufficient windows
        
        Returns:
            Array of rolling Sharpe ratios (same length as input, with NaN for early periods)
        """
        returns_array = self._to_numpy(returns)
        
        if len(returns_array) < window:
            if handle_edge_cases:
                return np.full(len(returns_array), np.nan)
            else:
                raise ValueError(
                    f"Insufficient data for rolling window: "
                    f"need at least {window} returns, got {len(returns_array)}"
                )
        
        rolling_sharpe = np.full(len(returns_array), np.nan)
        
        for i in range(window - 1, len(returns_array)):
            window_returns = returns_array[i - window + 1:i + 1]
            sharpe = self.calculate(
                window_returns,
                periods_per_year=periods_per_year,
                annualize=annualize,
                handle_edge_cases=handle_edge_cases
            )
            rolling_sharpe[i] = sharpe
        
        return rolling_sharpe
    
    def calculate_with_confidence_interval(
        self,
        returns: Union[pd.Series, np.ndarray, list],
        periods_per_year: int = TradingFrequency.DAILY.value,
        confidence: float = 0.95,
        n_bootstrap: int = 1000,
        annualize: bool = True
    ) -> Tuple[float, float, float]:
        """
        Calculate Sharpe ratio with confidence interval using bootstrap.
        
        Args:
            returns: Array-like of periodic returns
            periods_per_year: Number of trading periods in a year
            confidence: Confidence level (e.g., 0.95 for 95% CI)
            n_bootstrap: Number of bootstrap samples
            annualize: If True, annualize the Sharpe ratios
        
        Returns:
            Tuple of (sharpe_ratio, lower_bound, upper_bound)
        """
        returns_array = self._to_numpy(returns)
        
        # Calculate point estimate
        sharpe_point = self.calculate(
            returns_array,
            periods_per_year=periods_per_year,
            annualize=annualize,
            handle_edge_cases=True
        )
        
        # Bootstrap for confidence interval
        n = len(returns_array)
        bootstrap_sharpe = []
        
        for _ in range(n_bootstrap):
            # Resample with replacement
            sample = np.random.choice(returns_array, size=n, replace=True)
            
            # Calculate Sharpe for this bootstrap sample
            sharpe_sample = self.calculate(
                sample,
                periods_per_year=periods_per_year,
                annualize=annualize,
                handle_edge_cases=True
            )
            bootstrap_sharpe.append(sharpe_sample)
        
        # Calculate confidence interval
        alpha = 1 - confidence
        lower_percentile = (alpha / 2) * 100
        upper_percentile = (1 - alpha / 2) * 100
        
        lower_bound = np.percentile(bootstrap_sharpe, lower_percentile)
        upper_bound = np.percentile(bootstrap_sharpe, upper_percentile)
        
        return sharpe_point, lower_bound, upper_bound
    
    def _to_numpy(self, data: Union[pd.Series, np.ndarray, list]) -> np.ndarray:
        """Convert input to numpy array"""
        if isinstance(data, pd.Series):
            return data.values
        elif isinstance(data, np.ndarray):
            return data
        elif isinstance(data, list):
            return np.array(data)
        else:
            raise TypeError(f"Unsupported type: {type(data)}")


def calculate_sharpe_ratio(
    returns: Union[pd.Series, np.ndarray, list],
    risk_free_rate: float = 0.0,
    periods_per_year: int = 252,
    annualize: bool = True
) -> float:
    """
    Convenience function for one-off Sharpe ratio calculation.
    
    Args:
        returns: Array-like of periodic returns
        risk_free_rate: Annual risk-free rate (default 0.0)
        periods_per_year: Number of trading periods in a year (default 252 for daily)
        annualize: If True, annualize the Sharpe ratio (default True)
    
    Returns:
        Annualized Sharpe ratio
    
    Example:
        >>> returns = [0.01, 0.02, -0.005, 0.015, 0.003]
        >>> sharpe = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
        >>> print(f"Sharpe ratio: {sharpe:.4f}")
    """
    calculator = SharpeRatioCalculator(risk_free_rate=risk_free_rate)
    return calculator.calculate(
        returns,
        periods_per_year=periods_per_year,
        annualize=annualize,
        handle_edge_cases=True
    )


if __name__ == "__main__":
    # Demo and validation
    print("=" * 80)
    print("GOURMET v28.6 - Sharpe Ratio Module Demo")
    print("=" * 80)
    print()
    
    # Test with synthetic data
    np.random.seed(42)
    
    # Case 1: Normal returns
    print("Case 1: Normal returns (mean=0.001, std=0.02)")
    normal_returns = np.random.normal(0.001, 0.02, 1000)
    sharpe = calculate_sharpe_ratio(normal_returns, risk_free_rate=0.02)
    print(f"  Sharpe Ratio: {sharpe:.4f}")
    print()
    
    # Case 2: High return, low volatility (high Sharpe)
    print("Case 2: High return, low volatility (mean=0.002, std=0.01)")
    high_sharpe_returns = np.random.normal(0.002, 0.01, 1000)
    sharpe = calculate_sharpe_ratio(high_sharpe_returns, risk_free_rate=0.02)
    print(f"  Sharpe Ratio: {sharpe:.4f}")
    print()
    
    # Case 3: Low return, high volatility (low Sharpe)
    print("Case 3: Low return, high volatility (mean=0.0005, std=0.03)")
    low_sharpe_returns = np.random.normal(0.0005, 0.03, 1000)
    sharpe = calculate_sharpe_ratio(low_sharpe_returns, risk_free_rate=0.02)
    print(f"  Sharpe Ratio: {sharpe:.4f}")
    print()
    
    # Case 4: Using calculator class with different frequencies
    print("Case 4: Different trading frequencies")
    calculator = SharpeRatioCalculator(risk_free_rate=0.02)
    
    # Daily data
    daily_sharpe = calculator.calculate(normal_returns, periods_per_year=252)
    print(f"  Daily data (252 periods/year): {daily_sharpe:.4f}")
    
    # Weekly data (assuming returns are already weekly)
    weekly_returns = normal_returns[::5]  # Every 5th day ≈ weekly
    weekly_sharpe = calculator.calculate(weekly_returns, periods_per_year=52)
    print(f"  Weekly data (52 periods/year): {weekly_sharpe:.4f}")
    
    # Monthly data
    monthly_returns = normal_returns[::21]  # Every 21st day ≈ monthly
    monthly_sharpe = calculator.calculate(monthly_returns, periods_per_year=12)
    print(f"  Monthly data (12 periods/year): {monthly_sharpe:.4f}")
    print()
    
    # Case 5: Edge cases
    print("Case 5: Edge case handling")
    
    # Insufficient data
    edge_result = calculator.calculate([0.01], handle_edge_cases=True)
    print(f"  Insufficient data (1 return): {edge_result} (expected: 0.0)")
    
    # Zero volatility
    edge_result = calculator.calculate([0.01, 0.01, 0.01, 0.01], handle_edge_cases=True)
    print(f"  Zero volatility (constant returns): {edge_result} (expected: 0.0)")
    
    # Empty list
    edge_result = calculator.calculate([], handle_edge_cases=True)
    print(f"  Empty list: {edge_result} (expected: 0.0)")
    print()
    
    # Case 6: Rolling Sharpe
    print("Case 6: Rolling Sharpe ratio (63-day window)")
    rolling = calculator.calculate_rolling(normal_returns, window=63)
    print(f"  Rolling Sharpe (last value): {rolling[-1]:.4f}")
    print(f"  Number of valid windows: {np.sum(~np.isnan(rolling))}")
    print()
    
    # Case 7: Confidence interval
    print("Case 7: Sharpe ratio with 95% confidence interval")
    sharpe_point, lower, upper = calculator.calculate_with_confidence_interval(
        normal_returns, confidence=0.95, n_bootstrap=1000
    )
    print(f"  Sharpe Ratio: {sharpe_point:.4f}")
    print(f"  95% CI: [{lower:.4f}, {upper:.4f}]")
    print()
    
    print("=" * 80)
    print("Module validation complete!")
    print("=" * 80)
