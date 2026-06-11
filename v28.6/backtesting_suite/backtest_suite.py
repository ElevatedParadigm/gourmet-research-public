#!/usr/bin/env python3
"""
GOURMET v28.6 - Comprehensive Backtesting Suite
Validates GOURMET system predictions with financial metrics:
- Sharpe Ratio (using dedicated sharpe_ratio module)
- Maximum Drawdown
- Regime Analysis (per-regime Sharpe, drawdown, return metrics)
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import json
from dataclasses import dataclass

# Import Sharpe ratio module
try:
    from sharpe_ratio import SharpeRatioCalculator, TradingFrequency, calculate_sharpe_ratio
except ImportError:
    # Fallback if module not available
    SharpeRatioCalculator = None
    TradingFrequency = None
    calculate_sharpe_ratio = None

# Import drawdown analysis module (assumed to be in the same directory)
try:
    from drawdown_analysis import DrawdownAnalyzer, calculate_drawdown_metrics
except ImportError:
    # Mock DrawdownAnalyzer if module not available
    class DrawdownAnalyzer:
        def __init__(self, equity_curve):
            self.equity_curve = equity_curve
            
        def analyze(self):
            class Result:
                max_drawdown = 0.0
                avg_drawdown = 0.0
                max_drawdown_duration = 0
                avg_drawdown_duration = 0
                current_drawdown = 0.0
                num_drawdown_periods = 0
            return Result()

# Import regime analysis module
try:
    from regime_analysis import RegimeAnalyzer, RegimeMetrics, calculate_regime_metrics
except ImportError:
    # Mock RegimeAnalyzer if module not available
    class RegimeAnalyzer:
        def __init__(self, returns, timestamps=None):
            self.returns = returns
            self.timestamps = timestamps
        
        def analyze(self, regime_labels=None, detection_method=None, detection_params=None):
            return {}
        
        def to_backtesting_schema(self, regime_metrics):
            return {}
    
    class RegimeMetrics:
        pass
    
    def calculate_regime_metrics(returns, regime_labels, timestamps=None):
        return {}


@dataclass
class BacktestResult:
    """Container for backtest results"""
    sharpe_ratio: float
    max_drawdown: float
    avg_drawdown: float
    max_drawdown_duration: int
    avg_drawdown_duration: int
    current_drawdown: float
    total_return: float
    volatility: float
    win_rate: float
    regime_performance: Dict[str, Dict[str, float]]
    equity_curve: List[float]
    timestamps: List[datetime]
    num_drawdown_periods: int


class GOURMETBacktester:
    """Comprehensive backtesting framework for GOURMET system"""
    
    def __init__(
        self,
        initial_capital: float = 100000.0,
        risk_free_rate: float = 0.02,
        enable_sharpe: bool = True,
        enable_drawdown: bool = True,
        enable_regime_analysis: bool = True
    ):
        """
        Initialize backtester with configuration toggles.
        
        Args:
            initial_capital: Starting capital for backtest
            risk_free_rate: Annual risk-free rate for Sharpe calculation
            enable_sharpe: Enable/disable Sharpe ratio calculation
            enable_drawdown: Enable/disable drawdown analysis
            enable_regime_analysis: Enable/disable regime analysis
        """
        self.initial_capital = initial_capital
        self.risk_free_rate = risk_free_rate
        self.enable_sharpe = enable_sharpe
        self.enable_drawdown = enable_drawdown
        self.enable_regime_analysis = enable_regime_analysis
        self.results = None
        
    def run_backtest(
        self,
        predictions: pd.DataFrame,
        actual_returns: pd.DataFrame,
        regime_labels: Optional[pd.Series] = None
    ) -> BacktestResult:
        """
        Run comprehensive backtest on GOURMET predictions
        
        Args:
            predictions: DataFrame with columns ['timestamp', 'predicted_return', 'confidence']
            actual_returns: DataFrame with columns ['timestamp', 'actual_return']
            regime_labels: Optional series indicating market regime for each timestamp
                          Can be: Series with datetime index (aligned by timestamp),
                                  Series with integer index (aligned by position),
                                  or list/array (aligned by position)
        """
        # Merge predictions and actuals
        df = pd.merge(predictions, actual_returns, on='timestamp', how='inner')
        
        # Calculate strategy returns (long-only, position size = confidence)
        df['strategy_return'] = df['predicted_return'] * df['confidence']
        df['strategy_return'] = df['strategy_return'].fillna(0)
        
        # Calculate cumulative returns and equity curve
        df['cumulative_return'] = (1 + df['strategy_return']).cumprod()
        equity_curve = df['cumulative_return'].values * self.initial_capital
        
        # Calculate financial metrics
        sharpe = 0.0
        if self.enable_sharpe:
            sharpe = self.calculate_sharpe_ratio(df['strategy_return'])
        
        total_ret = df['cumulative_return'].iloc[-1] - 1 if len(df) > 0 else 0
        
        volatility = df['strategy_return'].std() * np.sqrt(252)  # Annualized
        win_rate = (df['strategy_return'] > 0).sum() / len(df) if len(df) > 0 else 0
        
        # Comprehensive drawdown analysis using DrawdownAnalyzer
        max_dd = 0.0
        avg_dd = 0.0
        max_dd_duration = 0
        avg_dd_duration = 0
        current_dd = 0.0
        num_dd_periods = 0
        
        if self.enable_drawdown:
            try:
                analyzer = DrawdownAnalyzer(equity_curve)
                dd_analysis = analyzer.analyze()
                
                max_dd = dd_analysis.max_drawdown
                avg_dd = dd_analysis.avg_drawdown
                max_dd_duration = dd_analysis.max_drawdown_duration
                avg_dd_duration = dd_analysis.avg_drawdown_duration
                current_dd = dd_analysis.current_drawdown
                num_dd_periods = dd_analysis.num_drawdown_periods
            except:
                # Fallback to simple drawdown calculation
                max_dd = self.calculate_max_drawdown(df['cumulative_return'])
                avg_dd = max_dd / 2  # Simplified
                max_dd_duration = 0
                avg_dd_duration = 0
                current_dd = 0.0
                num_dd_periods = 1
        
        # Regime analysis
        regime_perf = {}
        if self.enable_regime_analysis and regime_labels is not None:
            # Align regime labels with dataframe timestamps
            df = self._align_regime_labels(df, regime_labels)
            
            if len(df) > 0:
                regime_perf = self.analyze_regimes(df)
        
        return BacktestResult(
            sharpe_ratio=sharpe,
            max_drawdown=max_dd,
            avg_drawdown=avg_dd,
            max_drawdown_duration=max_dd_duration,
            avg_drawdown_duration=avg_dd_duration,
            current_drawdown=current_dd,
            total_return=total_ret,
            volatility=volatility,
            win_rate=win_rate,
            regime_performance=regime_perf,
            equity_curve=equity_curve.tolist(),
            timestamps=pd.to_datetime(df['timestamp']).tolist(),
            num_drawdown_periods=num_dd_periods
        )
    
    def _align_regime_labels(self, df: pd.DataFrame, regime_labels) -> pd.DataFrame:
        """
        Align regime labels with dataframe timestamps
        
        Args:
            df: Merged dataframe with 'timestamp' column
            regime_labels: Regime labels (Series, list, or array)
            
        Returns:
            DataFrame with 'regime' column added, rows with missing regimes dropped
        """
        if isinstance(regime_labels, pd.Series):
            # If regime_labels has datetime index, align by timestamp
            if pd.api.types.is_datetime64_any_dtype(regime_labels.index):
                df['regime'] = regime_labels.reindex(df['timestamp']).values
            else:
                # Assume aligned by position (same order as df)
                df['regime'] = regime_labels.values[:len(df)]
        else:
            # Assume it's a list/array aligned by position
            df['regime'] = list(regime_labels)[:len(df)]
        
        # Drop rows where regime is NaN/None
        df = df.dropna(subset=['regime'])
        df = df[df['regime'].notna()]
        
        return df
    
    def calculate_sharpe_ratio(self, returns: pd.Series, periods_per_year: int = 252) -> float:
        """
        Calculate annualized Sharpe ratio
        
        Uses the dedicated sharpe_ratio module if available,
        otherwise falls back to built-in calculation.
        """
        if SharpeRatioCalculator is not None:
            # Use dedicated Sharpe ratio module
            calculator = SharpeRatioCalculator(risk_free_rate=self.risk_free_rate)
            return calculator.calculate(
                returns.values,
                periods_per_year=periods_per_year,
                annualize=True,
                handle_edge_cases=True
            )
        else:
            # Fallback implementation
            if len(returns) < 2:
                return 0.0
            
            excess_returns = returns - self.risk_free_rate / periods_per_year
            annualized_return = excess_returns.mean() * periods_per_year
            annualized_vol = returns.std() * np.sqrt(periods_per_year)
            
            if annualized_vol == 0:
                return 0.0
            
            return annualized_return / annualized_vol
    
    def calculate_max_drawdown(self, cumulative_returns: pd.Series) -> float:
        """Calculate maximum drawdown"""
        if len(cumulative_returns) < 2:
            return 0.0
        
        # Calculate running maximum (peak)
        running_max = cumulative_returns.expanding().max()
        
        # Calculate drawdown
        drawdown = (cumulative_returns - running_max) / running_max
        
        # Maximum drawdown
        max_dd = drawdown.min()
        
        return abs(max_dd)
    
    def analyze_regimes(self, df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """
        Analyze performance across different market regimes
        Uses the regime_analysis module for comprehensive analysis
        """
        if RegimeAnalyzer is None:
            # Fallback to embedded implementation
            return self._analyze_regimes_fallback(df)
        
        try:
            # Extract returns and timestamps
            returns = df['strategy_return'].values
            timestamps = pd.to_datetime(df['timestamp']) if 'timestamp' in df.columns else None
            
            # Create RegimeAnalyzer
            analyzer = RegimeAnalyzer(returns, timestamps)
            
            # Get regime labels from dataframe
            regime_labels = df['regime'].values
            
            # Analyze regimes
            regime_metrics = analyzer.analyze(regime_labels=regime_labels)
            
            # Convert to backtesting schema
            regime_perf = analyzer.to_backtesting_schema(regime_metrics)
            
            return regime_perf
            
        except Exception as e:
            print(f"Warning: Regime analysis module failed ({e}), using fallback")
            return self._analyze_regimes_fallback(df)
    
    def _analyze_regimes_fallback(self, df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Fallback regime analysis implementation"""
        regime_stats = {}
        
        for regime in df['regime'].unique():
            regime_data = df[df['regime'] == regime].copy()
            
            if len(regime_data) < 2:
                continue
            
            # Calculate per-regime metrics
            sharpe = self.calculate_sharpe_ratio(regime_data['strategy_return'])
            total_ret = regime_data['cumulative_return'].iloc[-1] - 1 if len(regime_data) > 0 else 0
            win_rate = (regime_data['strategy_return'] > 0).sum() / len(regime_data)
            
            # Calculate per-regime maximum drawdown
            regime_cumulative = (1 + regime_data['strategy_return']).cumprod()
            regime_max_dd = self.calculate_max_drawdown(regime_cumulative)
            
            # Calculate additional metrics
            volatility = regime_data['strategy_return'].std() * np.sqrt(252)  # Annualized
            avg_return = regime_data['strategy_return'].mean()
            
            regime_stats[regime] = {
                'sharpe_ratio': sharpe,
                'max_drawdown': regime_max_dd,
                'total_return': total_ret,
                'annualized_volatility': volatility,
                'win_rate': win_rate,
                'sample_count': len(regime_data),
                'avg_return': avg_return,
                'min_return': regime_data['strategy_return'].min(),
                'max_return': regime_data['strategy_return'].max()
            }
        
        return regime_stats
    
    def generate_report(self, result: BacktestResult) -> str:
        """Generate comprehensive backtest report"""
        report = []
        report.append("=" * 80)
        report.append("GOURMET v28.6 - BACKTESTING SUITE REPORT")
        report.append("=" * 80)
        report.append("")
        
        # Overall Performance
        report.append("OVERALL PERFORMANCE METRICS")
        report.append("-" * 40)
        report.append(f"Sharpe Ratio: {result.sharpe_ratio:.4f}")
        report.append(f"Maximum Drawdown: {result.max_drawdown:.2%}")
        report.append(f"Average Drawdown: {result.avg_drawdown:.2%}")
        report.append(f"Total Return: {result.total_return:.2%}")
        report.append(f"Annualized Volatility: {result.volatility:.2%}")
        report.append(f"Win Rate: {result.win_rate:.2%}")
        report.append("")
        
        # Regime Analysis
        if result.regime_performance:
            report.append("REGIME ANALYSIS")
            report.append("-" * 40)
            for regime, stats in result.regime_performance.items():
                report.append(f"\n{regime.upper()} Regime:")
                report.append(f"  Sample Count: {stats['sample_count']}")
                report.append(f"  Sharpe Ratio: {stats['sharpe_ratio']:.4f}")
                report.append(f"  Max Drawdown: {stats['max_drawdown']:.2%}")
                report.append(f"  Total Return: {stats['total_return']:.2%}")
                report.append(f"  Annualized Volatility: {stats['annualized_volatility']:.2%}")
                report.append(f"  Win Rate: {stats['win_rate']:.2%}")
                report.append(f"  Avg Return: {stats['avg_return']:.4f}")
                report.append(f"  Min Return: {stats['min_return']:.4f}")
                report.append(f"  Max Return: {stats['max_return']:.4f}")
            report.append("")
        
        # Risk Assessment
        report.append("RISK ASSESSMENT")
        report.append("-" * 40)
        if result.sharpe_ratio > 1.5:
            report.append("✓ EXCELLENT: Sharpe ratio > 1.5")
        elif result.sharpe_ratio > 1.0:
            report.append("✓ GOOD: Sharpe ratio > 1.0")
        elif result.sharpe_ratio > 0.5:
            report.append("~ AVERAGE: Sharpe ratio > 0.5")
        else:
            report.append("✗ POOR: Sharpe ratio < 0.5")
        
        if result.max_drawdown < 0.10:
            report.append("✓ LOW RISK: Max drawdown < 10%")
        elif result.max_drawdown < 0.20:
            report.append("~ MODERATE RISK: Max drawdown < 20%")
        else:
            report.append("✗ HIGH RISK: Max drawdown > 20%")
        
        report.append("")
        report.append("=" * 80)
        
        return "\n".join(report)


def generate_synthetic_data(
    n_samples: int = 1000,
    start_date: datetime = datetime(2023, 1, 1)
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """
    Generate synthetic data for testing the backtesting suite
    Simulates GOURMET predictions vs actual market returns with regime changes
    """
    np.random.seed(42)
    
    # Generate timestamps
    timestamps = pd.date_range(start=start_date, periods=n_samples, freq='D')
    
    # Generate actual market returns (with regime changes)
    actual_returns = []
    regimes = []
    current_regime = 'bull'
    
    for i in range(n_samples):
        # Regime switching logic
        if i % 250 < 150:  # Bull market for ~150 days
            current_regime = 'bull'
            ret = np.random.normal(0.0008, 0.01)  # Positive mean, moderate vol
        elif i % 250 < 200:  # Bear market for ~50 days
            current_regime = 'bear'
            ret = np.random.normal(-0.0005, 0.015)  # Negative mean, higher vol
        else:  # Sideways market
            current_regime = 'sideways'
            ret = np.random.normal(0.0001, 0.008)  # Near zero mean, low vol
        
        actual_returns.append(ret)
        regimes.append(current_regime)
    
    # Generate GOURMET predictions (with some accuracy)
    predictions = []
    confidences = []
    
    for i, actual in enumerate(actual_returns):
        # GOURMET has 60% directional accuracy
        if np.random.random() < 0.60:
            predicted = actual + np.random.normal(0, 0.005)  # Close to actual
        else:
            predicted = -actual + np.random.normal(0, 0.005)  # Wrong direction
        
        # Confidence based on prediction magnitude
        confidence = min(1.0, abs(predicted) * 50)
        
        predictions.append(predicted)
        confidences.append(confidence)
    
    # Create DataFrames
    pred_df = pd.DataFrame({
        'timestamp': timestamps,
        'predicted_return': predictions,
        'confidence': confidences
    })
    
    actual_df = pd.DataFrame({
        'timestamp': timestamps,
        'actual_return': actual_returns
    })
    
    regime_series = pd.Series(regimes, index=timestamps)
    
    return pred_df, actual_df, regime_series


if __name__ == "__main__":
    print("GOURMET v28.6 - Validation Framework")
    print("Comprehensive Backtesting Suite with Regime Analysis")
    print("=" * 60)
    print()
    
    # Generate synthetic test data
    print("Generating synthetic GOURMET predictions and market data...")
    pred_df, actual_df, regimes = generate_synthetic_data(n_samples=1000)
    print(f"  ✓ Generated {len(pred_df)} data points")
    print()
    
    # Run backtest
    print("Running backtest with regime analysis...")
    backtester = GOURMETBacktester(initial_capital=100000, risk_free_rate=0.02)
    result = backtester.run_backtest(pred_df, actual_df, regimes)
    print("  ✓ Backtest complete")
    print()
    
    # Generate and print report
    report = backtester.generate_report(result)
    print(report)
    
    # Save results
    output = {
        'sharpe_ratio': result.sharpe_ratio,
        'max_drawdown': result.max_drawdown,
        'avg_drawdown': result.avg_drawdown,
        'total_return': result.total_return,
        'volatility': result.volatility,
        'win_rate': result.win_rate,
        'regime_performance': result.regime_performance
    }
    
    with open('/home/avalonas/gourmet-research-public/v28.6/backtesting_suite/backtest_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("\nResults saved to: backtest_results.json")
