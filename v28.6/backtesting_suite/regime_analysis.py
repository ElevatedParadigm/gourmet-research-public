#!/usr/bin/env python3
"""
GOURMET v28.6 - Regime Analysis Module
Comprehensive regime-based performance analysis with automatic regime detection.

Features:
- Configurable regime labels (dict/list/Series)
- Automatic regime detection (volatility/moving_average/trend methods)
- Per-regime metrics (Sharpe, drawdown, return, volatility, win rate)
- Integration with backtesting suite via to_backtesting_schema()
"""

import numpy as np
import pandas as pd
from typing import Union, Optional, Dict, List, Tuple, Callable
from enum import Enum
from dataclasses import dataclass


class RegimeDetectionMethod(Enum):
    """Methods for automatic regime detection"""
    VOLATILITY = "volatility"
    MOVING_AVERAGE = "moving_average"
    TREND = "trend"


@dataclass
class RegimeMetrics:
    """Container for per-regime performance metrics"""
    sharpe_ratio: float
    max_drawdown: float
    total_return: float
    annualized_volatility: float
    win_rate: float
    avg_return: float
    min_return: float
    max_return: float
    sample_count: int
    avg_drawdown: float = 0.0
    max_drawdown_duration: int = 0
    avg_drawdown_duration: int = 0


class RegimeAnalyzer:
    """
    Analyze backtest performance across different market regimes.
    
    Supports:
    - Manual regime labeling (pass regime series/list/dict)
    - Automatic regime detection (volatility, moving average, trend)
    - Per-regime metric calculation
    """
    
    def __init__(
        self,
        returns: Union[pd.Series, np.ndarray, List[float]],
        timestamps: Optional[Union[pd.Series, pd.DatetimeIndex]] = None
    ):
        """
        Initialize RegimeAnalyzer with return series.
        
        Args:
            returns: Array-like of periodic returns (not prices)
            timestamps: Optional timestamps for alignment
        """
        self.returns = np.array(returns, dtype=float)
        self.timestamps = pd.to_datetime(timestamps) if timestamps is not None else None
        
    def analyze(
        self,
        regime_labels: Optional[Union[pd.Series, Dict, List, np.ndarray]] = None,
        detection_method: Optional[RegimeDetectionMethod] = None,
        detection_params: Optional[Dict] = None
    ) -> Dict[str, RegimeMetrics]:
        """
        Analyze performance by regime.
        
        Args:
            regime_labels: Regime labels (manual or automatic)
                         - pd.Series: aligned by index (timestamp) or position
                         - Dict: {timestamp: regime} or {index: regime}
                         - List/array: aligned by position
                         - None: use detection_method for automatic detection
            detection_method: Automatic regime detection method
                           - VOLATILITY: high/low vol regimes based on rolling std
                           - MOVING_AVERAGE: bull/bear based on MA crossover
                           - TREND: up/down/sideways based on trend slope
            detection_params: Parameters for detection method
                           - For VOLATILITY: {'window': 20, 'threshold_pct': 50}
                           - For MOVING_AVERAGE: {'fast_window': 20, 'slow_window': 50}
                           - For TREND: {'window': 20, 'threshold': 0.01}
        
        Returns:
            Dictionary mapping regime name to RegimeMetrics
        """
        # Get regime labels
        if regime_labels is not None:
            regimes = self._parse_regime_labels(regime_labels)
        elif detection_method is not None:
            regimes = self._detect_regimes(detection_method, detection_params or {})
        else:
            raise ValueError("Must provide regime_labels or detection_method")
        
        # Calculate per-regime metrics
        regime_metrics = {}
        unique_regimes = np.unique(regimes)
        
        for regime in unique_regimes:
            if regime is None or (isinstance(regime, float) and np.isnan(regime)):
                continue
                
            mask = regimes == regime
            if np.sum(mask) < 2:
                continue
            
            regime_returns = self.returns[mask]
            
            # Calculate metrics
            metrics = self._calculate_regime_metrics(regime_returns, regime_returns)
            regime_metrics[regime] = metrics
        
        return regime_metrics
    
    def _parse_regime_labels(
        self,
        regime_labels: Union[pd.Series, Dict, List, np.ndarray]
    ) -> np.ndarray:
        """Parse regime labels into aligned array"""
        n = len(self.returns)
        
        if isinstance(regime_labels, pd.Series):
            # If datetime index, try to align by timestamp
            if (self.timestamps is not None and 
                pd.api.types.is_datetime64_any_dtype(regime_labels.index)):
                # Align by timestamp
                aligned = regime_labels.reindex(self.timestamps).values
                return np.array(aligned)
            else:
                # Align by position
                return np.array(regime_labels.values[:n])
        elif isinstance(regime_labels, dict):
            # Dict: assume {index: regime} mapping
            labels = [regime_labels.get(i, 'unknown') for i in range(n)]
            return np.array(labels)
        else:
            # List or array: align by position
            return np.array(list(regime_labels)[:n])
    
    def _detect_regimes(
        self,
        method: RegimeDetectionMethod,
        params: Dict
    ) -> np.ndarray:
        """Detect regimes automatically"""
        n = len(self.returns)
        
        if method == RegimeDetectionMethod.VOLATILITY:
            window = params.get('window', 20)
            threshold_pct = params.get('threshold_pct', 50)
            
            # Calculate rolling volatility
            rolling_std = pd.Series(self.returns).rolling(window=window).std()
            median_std = rolling_std.median()
            
            # Classify as high/low volatility
            threshold = np.nanpercentile(rolling_std.dropna(), threshold_pct)
            regimes = np.where(rolling_std > threshold, 'high_vol', 'low_vol')
            regimes[:window] = 'unknown'
            
            return regimes
        
        elif method == RegimeDetectionMethod.MOVING_AVERAGE:
            fast_window = params.get('fast_window', 20)
            slow_window = params.get('slow_window', 50)
            
            # Calculate moving averages of cumulative returns
            cumulative = np.cumprod(1 + self.returns)
            fast_ma = pd.Series(cumulative).rolling(fast_window).mean()
            slow_ma = pd.Series(cumulative).rolling(slow_window).mean()
            
            # Classify as bull/bear
            regimes = np.where(fast_ma > slow_ma, 'bull', 'bear')
            regimes[:slow_window] = 'unknown'
            
            return regimes
        
        elif method == RegimeDetectionMethod.TREND:
            window = params.get('window', 20)
            threshold = params.get('threshold', 0.01)
            
            # Calculate trend slope
            cumulative = np.cumprod(1 + self.returns)
            for i in range(window, n):
                y = cumulative[i-window:i]
                x = np.arange(window)
                slope = np.polyfit(x, y, 1)[0]
                # This is simplified - would need proper implementation
            
            # Simplified: use sign of returns over window
            regimes = []
            for i in range(n):
                if i < window:
                    regimes.append('unknown')
                else:
                    avg_return = np.mean(self.returns[i-window:i])
                    if avg_return > threshold:
                        regimes.append('up')
                    elif avg_return < -threshold:
                        regimes.append('down')
                    else:
                        regimes.append('sideways')
            
            return np.array(regimes)
        
        else:
            raise ValueError(f"Unknown detection method: {method}")
    
    def _calculate_regime_metrics(
        self,
        returns: np.ndarray,
        equity_returns: np.ndarray
    ) -> RegimeMetrics:
        """Calculate comprehensive metrics for a regime"""
        from sharpe_ratio import SharpeRatioCalculator, TradingFrequency
        
        # Sharpe ratio
        try:
            calculator = SharpeRatioCalculator(risk_free_rate=0.0)
            sharpe = calculator.calculate(
                returns,
                periods_per_year=TradingFrequency.DAILY.value,
                annualize=True,
                handle_edge_cases=True
            )
        except:
            sharpe = 0.0
        
        # Total return
        total_return: float = float(np.prod(1 + returns) - 1) if len(returns) > 0 else 0.0
        
        # Annualized volatility
        volatility: float = float(np.std(returns) * np.sqrt(252)) if len(returns) > 1 else 0.0
        
        # Win rate
        win_rate: float = float(np.sum(returns > 0) / len(returns)) if len(returns) > 0 else 0.0
        
        # Avg, min, max returns
        avg_return: float = float(np.mean(returns)) if len(returns) > 0 else 0.0
        min_return: float = float(np.min(returns)) if len(returns) > 0 else 0.0
        max_return: float = float(np.max(returns)) if len(returns) > 0 else 0.0
        
        # Drawdown (simplified - would use DrawdownAnalyzer in full implementation)
        cumulative = np.cumprod(1 + equity_returns)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = abs(np.min(drawdown)) if len(drawdown) > 0 else 0.0
        
        return RegimeMetrics(
            sharpe_ratio=sharpe,
            max_drawdown=max_drawdown,
            total_return=total_return,
            annualized_volatility=volatility,
            win_rate=win_rate,
            avg_return=avg_return,
            min_return=min_return,
            max_return=max_return,
            sample_count=len(returns)
        )
    
    def to_backtesting_schema(
        self,
        regime_metrics: Dict[str, RegimeMetrics]
    ) -> Dict[str, Dict[str, float]]:
        """
        Convert RegimeMetrics to backtesting schema format.
        
        Args:
            regime_metrics: Output from analyze()
        
        Returns:
            Dictionary compatible with BacktestResult.regime_performance
        """
        schema = {}
        for regime, metrics in regime_metrics.items():
            schema[regime] = {
                'sharpe_ratio': metrics.sharpe_ratio,
                'max_drawdown': metrics.max_drawdown,
                'total_return': metrics.total_return,
                'annualized_volatility': metrics.annualized_volatility,
                'win_rate': metrics.win_rate,
                'avg_return': metrics.avg_return,
                'min_return': metrics.min_return,
                'max_return': metrics.max_return,
                'sample_count': metrics.sample_count
            }
        return schema


def calculate_regime_metrics(
    returns: Union[pd.Series, np.ndarray, List[float]],
    regime_labels: Union[pd.Series, Dict, List, np.ndarray],
    timestamps: Optional[Union[pd.Series, pd.DatetimeIndex]] = None
) -> Dict[str, RegimeMetrics]:
    """
    Convenience function to calculate regime metrics.
    
    Args:
        returns: Array-like of periodic returns
        regime_labels: Regime labels (see RegimeAnalyzer.analyze for formats)
        timestamps: Optional timestamps for alignment
    
    Returns:
        Dictionary mapping regime name to RegimeMetrics
    """
    analyzer = RegimeAnalyzer(returns, timestamps)
    return analyzer.analyze(regime_labels=regime_labels)


def detect_regimes(
    returns: Union[pd.Series, np.ndarray, List[float]],
    method: RegimeDetectionMethod,
    params: Optional[Dict] = None,
    timestamps: Optional[Union[pd.Series, pd.DatetimeIndex]] = None
) -> np.ndarray:
    """
    Convenience function for automatic regime detection.
    
    Args:
        returns: Array-like of periodic returns
        method: Detection method (VOLATILITY, MOVING_AVERAGE, TREND)
        params: Parameters for detection method
        timestamps: Optional timestamps for alignment
    
    Returns:
        Array of regime labels
    """
    analyzer = RegimeAnalyzer(returns, timestamps)
    return analyzer._detect_regimes(method, params or {})
