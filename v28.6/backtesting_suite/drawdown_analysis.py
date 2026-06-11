#!/usr/bin/env python3
"""
GOURMET v28.6 - Drawdown Analysis Module
Calculates maximum drawdown, average drawdown, and drawdown duration metrics.
"""

import numpy as np
from typing import List, Optional, NamedTuple, Dict, Sequence
from dataclasses import dataclass


@dataclass
class DrawdownResult:
    """Container for drawdown analysis results"""
    max_drawdown: float
    avg_drawdown: float
    max_drawdown_duration: int
    avg_drawdown_duration: int
    current_drawdown: float
    num_drawdown_periods: int


class DrawdownAnalyzer:
    """
    Analyzes drawdown characteristics of an equity curve.
    
    Tracks:
    - Maximum drawdown (peak-to-trough decline)
    - Average drawdown across all drawdown periods
    - Maximum drawdown duration (in periods)
    - Average drawdown duration
    - Current drawdown
    - Number of drawdown periods
    """
    
    def __init__(self, equity_curve: Sequence[float]):
        """
        Initialize with equity curve data.
        
        Args:
            equity_curve: Array of portfolio values over time (accepts List[int], List[float], or numpy array)
        """
        self.equity_curve = np.array(equity_curve, dtype=float)
        
    def analyze(self) -> DrawdownResult:
        """
        Perform comprehensive drawdown analysis.
        
        Returns:
            DrawdownResult with all drawdown metrics
        """
        if len(self.equity_curve) < 2:
            return DrawdownResult(
                max_drawdown=0.0,
                avg_drawdown=0.0,
                max_drawdown_duration=0,
                avg_drawdown_duration=0,
                current_drawdown=0.0,
                num_drawdown_periods=0
            )
        
        # Calculate rolling peak and drawdown
        peak = np.maximum.accumulate(self.equity_curve)
        drawdown = (self.equity_curve - peak) / peak
        
        # Current drawdown
        current_drawdown = abs(drawdown[-1]) if drawdown[-1] < 0 else 0.0
        
        # Find drawdown periods
        in_drawdown = drawdown < 0
        drawdown_periods = []
        current_period_start = None
        
        for i, is_dd in enumerate(in_drawdown):
            if is_dd and current_period_start is None:
                current_period_start = i
            elif not is_dd and current_period_start is not None:
                drawdown_periods.append((current_period_start, i - 1))
                current_period_start = None
        
        # Handle case where we're still in drawdown at the end
        if current_period_start is not None:
            drawdown_periods.append((current_period_start, len(drawdown) - 1))
        
        # Calculate metrics for each drawdown period
        max_drawdown = 0.0
        drawdown_magnitudes = []
        drawdown_durations = []
        
        for start, end in drawdown_periods:
            # Magnitude: minimum (most negative) drawdown in this period
            period_dd = abs(drawdown[start:end + 1].min())
            drawdown_magnitudes.append(period_dd)
            
            # Duration: number of periods
            duration = end - start + 1
            drawdown_durations.append(duration)
            
            # Update max drawdown
            if period_dd > max_drawdown:
                max_drawdown = period_dd
        
        # Calculate averages
        avg_drawdown = float(np.mean(drawdown_magnitudes)) if drawdown_magnitudes else 0.0
        avg_drawdown_duration = int(np.mean(drawdown_durations)) if drawdown_durations else 0
        max_drawdown_duration = int(max(drawdown_durations)) if drawdown_durations else 0
        num_drawdown_periods = len(drawdown_periods)
        
        return DrawdownResult(
            max_drawdown=max_drawdown,
            avg_drawdown=avg_drawdown,
            max_drawdown_duration=max_drawdown_duration,
            avg_drawdown_duration=avg_drawdown_duration,
            current_drawdown=current_drawdown,
            num_drawdown_periods=num_drawdown_periods
        )


def calculate_drawdown_metrics(equity_curve: Sequence[float]) -> Dict[str, float]:
    """
    Convenience function to calculate drawdown metrics.
    
    Args:
        equity_curve: Array of portfolio values over time (accepts List[int], List[float], or numpy array)
        
    Returns:
        Dictionary with drawdown metrics
    """
    analyzer = DrawdownAnalyzer(equity_curve)
    result = analyzer.analyze()
    
    return {
        'max_drawdown': result.max_drawdown,
        'avg_drawdown': result.avg_drawdown,
        'max_drawdown_duration': result.max_drawdown_duration,
        'avg_drawdown_duration': result.avg_drawdown_duration,
        'current_drawdown': result.current_drawdown,
        'num_drawdown_periods': result.num_drawdown_periods
    }


def calculate_max_drawdown(equity_curve: Sequence[float]) -> float:
    """
    Calculate only the maximum drawdown (simplified version).
    
    Args:
        equity_curve: Array of portfolio values over time (accepts List[int], List[float], or numpy array)
        
    Returns:
        Maximum drawdown as a positive fraction
    """
    analyzer = DrawdownAnalyzer(equity_curve)
    result = analyzer.analyze()
    return result.max_drawdown
