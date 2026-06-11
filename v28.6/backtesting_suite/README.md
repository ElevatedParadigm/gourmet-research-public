# GOURMET v28.6 - Comprehensive Backtesting Suite

## Overview

The GOURMET v28.6 backtesting suite provides comprehensive validation of GOURMET system predictions with financial metrics. It integrates three specialized modules for deep performance analysis:

1. **Sharpe Ratio Module** (`sharpe_ratio.py`) - Risk-adjusted return analysis
2. **Drawdown Analysis Module** (`drawdown_analysis.py`) - Equity curve drawdown characteristics
3. **Regime Analysis Module** (`regime_analysis.py`) - Per-regime performance breakdown

## Modules

### 1. Sharpe Ratio Module (`sharpe_ratio.py`)

Calculates annualized Sharpe ratio with robust edge case handling.

**Key Features:**
- Configurable risk-free rate
- Multiple trading frequencies (daily, weekly, monthly, etc.)
- Rolling Sharpe ratio with sliding window
- Bootstrap confidence intervals
- Handles edge cases: zero/negative volatility, insufficient data, NaN values

**Usage:**
```python
from sharpe_ratio import SharpeRatioCalculator, TradingFrequency

calculator = SharpeRatioCalculator(risk_free_rate=0.02)
sharpe = calculator.calculate(returns, periods_per_year=TradingFrequency.DAILY.value)
```

### 2. Drawdown Analysis Module (`drawdown_analysis.py`)

Comprehensive drawdown characteristics of an equity curve.

**Key Features:**
- Maximum drawdown
- Average drawdown across all periods
- Maximum/average drawdown duration
- Current drawdown
- Number of drawdown periods

**Usage:**
```python
from drawdown_analysis import DrawdownAnalyzer

analyzer = DrawdownAnalyzer(equity_curve)
result = analyzer.analyze()
print(f"Max Drawdown: {result.max_drawdown:.2%}")
```

### 3. Regime Analysis Module (`regime_analysis.py`)

Analyzes performance across different market regimes.

**Key Features:**
- Manual regime labeling (Series, dict, list, or array)
- Automatic regime detection (volatility, moving average, trend methods)
- Per-regime metrics (Sharpe, drawdown, return, volatility, win rate)
- Integration with backtesting schema via `to_backtesting_schema()`

**Usage:**
```python
from regime_analysis import RegimeAnalyzer, RegimeDetectionMethod

analyzer = RegimeAnalyzer(returns, timestamps)
regime_metrics = analyzer.analyze(
    detection_method=RegimeDetectionMethod.VOLATILITY,
    detection_params={'window': 20, 'threshold_pct': 50}
)
```

## Using the Integrated Suite

### Basic Usage

```python
from backtest_suite import GOURMETBacktester, generate_synthetic_data

# Create backtester with default settings (all metrics enabled)
backtester = GOURMETBacktester(
    initial_capital=100000.0,
    risk_free_rate=0.02
)

# Generate or load data
pred_df, actual_df, regime_series = generate_synthetic_data(n_samples=1000)

# Run backtest
result = backtester.run_backtest(pred_df, actual_df, regime_series)

# Access results
print(f"Sharpe Ratio: {result.sharpe_ratio:.4f}")
print(f"Max Drawdown: {result.max_drawdown:.2%}")
print(f"Total Return: {result.total_return:.2%}")

# Regime performance
for regime, stats in result.regime_performance.items():
    print(f"\n{regime.upper()} Regime:")
    print(f"  Sharpe Ratio: {stats['sharpe_ratio']:.4f}")
    print(f"  Max Drawdown: {stats['max_drawdown']:.2%}")
```

### Configuration Toggles

Disable specific metrics for faster execution or custom analysis:

```python
# Disable regime analysis (sharpe and drawdown still calculated)
backtester = GOURMETBacktester(
    initial_capital=100000.0,
    risk_free_rate=0.02,
    enable_sharpe=True,
    enable_drawdown=True,
    enable_regime_analysis=False  # Disable regime analysis
)

# Run backtest without regime analysis
result = backtester.run_backtest(pred_df, actual_df)  # No regime_series needed
```

### Input Data Format

**Predictions DataFrame (`pred_df`):**
```
timestamp | predicted_return | confidence
----------|------------------|------------
2023-01-01| 0.0012          | 0.85
2023-01-02| -0.0005         | 0.45
...
```

**Actual Returns DataFrame (`actual_df`):**
```
timestamp | actual_return
----------|--------------
2023-01-01| 0.0010
2023-01-02| -0.0008
...
```

**Regime Labels (`regime_series`):**
```python
# As pandas Series with datetime index
regime_series = pd.Series(
    ['bull', 'bull', 'bear', ...],
    index=pd.date_range('2023-01-01', periods=1000)
)

# Or as list/array (aligned by position)
regime_labels = ['bull', 'bull', 'bear', ...]
```

## Output Schema

### BacktestResult Dataclass

```python
@dataclass
class BacktestResult:
    sharpe_ratio: float              # Annualized Sharpe ratio
    max_drawdown: float              # Maximum drawdown (as decimal)
    avg_drawdown: float              # Average drawdown (as decimal)
    max_drawdown_duration: int       # Longest drawdown period (in periods)
    avg_drawdown_duration: int       # Average drawdown period length
    current_drawdown: float          # Current drawdown (0.0 if at peak)
    total_return: float              # Total cumulative return
    volatility: float                # Annualized volatility
    win_rate: float                  # Percentage of positive returns
    regime_performance: Dict[str, Dict[str, float]]  # Per-regime metrics
    equity_curve: List[float]       # Equity curve values
    timestamps: List[datetime]      # Timestamps for each period
    num_drawdown_periods: int       # Total number of drawdown periods
```

### Regime Performance Dictionary

```python
regime_performance = {
    'bull': {
        'sharpe_ratio': 1.25,
        'max_drawdown': 0.08,
        'total_return': 0.15,
        'annualized_volatility': 0.12,
        'win_rate': 0.58,
        'avg_return': 0.0008,
        'min_return': -0.015,
        'max_return': 0.022,
        'sample_count': 150
    },
    'bear': { ... },
    'sideways': { ... }
}
```

## Running Tests

All modules include comprehensive unit tests:

```bash
cd /home/avalonas/gourmet-research-public/v28.6/backtesting_suite

# Run all tests
python -m unittest test_sharpe_ratio.py test_drawdown_analysis.py test_regime_analysis.py test_integration.py -v

# Run individual test modules
python test_sharpe_ratio.py
python test_drawdown_analysis.py
python test_regime_analysis.py
python test_integration.py
```

**Test Coverage:**
- Sharpe Ratio: 30 tests
- Drawdown Analysis: 18 tests
- Regime Analysis: 21 tests
- Integration: 3 tests
- **Total: 72 tests**

## Examples

### Example 1: Basic Backtest with Report

```python
from backtest_suite import GOURMETBacktester, generate_synthetic_data

# Generate synthetic data
pred_df, actual_df, regimes = generate_synthetic_data(n_samples=1000)

# Run backtest
backtester = GOURMETBacktester(initial_capital=100000, risk_free_rate=0.02)
result = backtester.run_backtest(pred_df, actual_df, regimes)

# Generate and print report
report = backtester.generate_report(result)
print(report)
```

### Example 2: Custom Regime Labels

```python
from backtest_suite import GOURMETBacktester
import pandas as pd

# Create custom regime labels (position-aligned)
regime_labels = ['low_vol'] * 250 + ['high_vol'] * 250 + ['low_vol'] * 500

# Run backtest with custom regimes
backtester = GOURMETBacktester()
result = backtester.run_backtest(pred_df, actual_df, regime_labels)

# Access per-regime performance
for regime, stats in result.regime_performance.items():
    print(f"{regime}: Sharpe={stats['sharpe_ratio']:.4f}")
```

### Example 3: Using Individual Modules

```python
from sharpe_ratio import SharpeRatioCalculator
from drawdown_analysis import DrawdownAnalyzer
from regime_analysis import RegimeAnalyzer, RegimeDetectionMethod
import numpy as np

# Example returns
returns = np.random.normal(0.0008, 0.01, 1000)

# Sharpe ratio
calculator = SharpeRatioCalculator(risk_free_rate=0.02)
sharpe = calculator.calculate(returns)
print(f"Sharpe Ratio: {sharpe:.4f}")

# Drawdown analysis
equity_curve = np.cumprod(1 + returns) * 100000
analyzer = DrawdownAnalyzer(equity_curve)
dd_result = analyzer.analyze()
print(f"Max Drawdown: {dd_result.max_drawdown:.2%}")

# Regime analysis with automatic detection
regime_analyzer = RegimeAnalyzer(returns)
regime_metrics = regime_analyzer.analyze(
    detection_method=RegimeDetectionMethod.VOLATILITY,
    detection_params={'window': 20, 'threshold_pct': 50}
)
print(f"Detected regimes: {list(regime_metrics.keys())}")
```

## Integration Details

### Module Import Fallbacks

The `backtest_suite.py` includes fallback implementations if any module is missing:

```python
# If sharpe_ratio.py is missing, uses simplified calculation
# If drawdown_analysis.py is missing, uses simplified drawdown calculation
# If regime_analysis.py is missing, uses embedded fallback implementation
```

### Schema Alignment

All three modules follow consistent patterns:
- Accept multiple input types (pd.Series, np.ndarray, list)
- Return structured output (dataclasses or dictionaries)
- Handle edge cases gracefully (return 0.0 or empty results)
- Provide convenience functions for simple usage

## File Structure

```
v28.6/backtesting_suite/
├── backtest_suite.py           # Main integration module
├── sharpe_ratio.py             # Sharpe ratio module
├── drawdown_analysis.py        # Drawdown analysis module
├── regime_analysis.py          # Regime analysis module
├── test_sharpe_ratio.py       # Sharpe ratio tests
├── test_drawdown_analysis.py   # Drawdown analysis tests
├── test_regime_analysis.py    # Regime analysis tests
├── test_integration.py        # Integration tests
├── backtest_results.json       # Example output
└── README.md                  # This file
```

## Performance Considerations

- **Sharpe Ratio**: O(n) complexity, suitable for large datasets
- **Drawdown Analysis**: O(n) complexity, tracks rolling peak
- **Regime Analysis**: O(n × m) where m is number of unique regimes

**Disabling unused metrics** via configuration toggles can significantly speed up backtesting for large datasets.

## Troubleshooting

### Import Errors

If you see import errors, ensure all modules are in the same directory as `backtest_suite.py`.

### NaN Values in Returns

All modules handle NaN values by:
- Sharpe: Removing NaN values before calculation
- Drawdown: Treating NaN as zero (or use `np.nan_to_num`)
- Regime: Dropping rows with NaN regimes

### Regime Alignment Issues

Ensure regime labels align with your data:
- **By timestamp**: Pass `pd.Series` with datetime index
- **By position**: Pass `list`, `np.ndarray`, or `pd.Series` without datetime index

## References

- Sharpe Ratio: https://en.wikipedia.org/wiki/Sharpe_ratio
- Maximum Drawdown: https://en.wikipedia.org/wiki/Drawdown_(economics)
- Regime Analysis: https://www.investopedia.com/terms/m/market-regime.asp
