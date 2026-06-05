---
type: backtest
title: "v22.0 Temporal Prediction Engine V5 - Backtest Results"
date: 2026-06-04
version: v22.0
---

# v22.0 Temporal Prediction Engine V5 - Backtest Results

**Period:** 2020-01-01 to 2026-06-04
**Total Days:** 2347
**Regime Adjusted:** True
**Weights:** W_CSI=0.0 W_ENTITY=0.0 W_CAUSAL=0.1 W_TEMPORAL=0.9

---

## Coverage Metrics

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Active Days | 78.1% | >=70% | PASS |
| Convergence Days | 45.8% | >=30% | PASS |
| CRITICAL Signals | 716 | >=2 | PASS |
| HIGH+CRITICAL Signals | 1054 | >=4 | PASS |
| Avg Active Windows/Day | 1.541 | >=1.5 | PASS |
| Max Simultaneous | 6 | >=3 | PASS |

---

## Per-Window Coverage

| Window | Active Days | Coverage | Target | Status |
|--------|-------------|----------|--------|--------|
| 55d | 695 | 29.6% | ~29% | PASS |
| 56d | 690 | 29.4% | ~29% | PASS |
| 100d | 430 | 18.3% | ~18% | PASS |
| 111d | 389 | 16.6% | ~16% | PASS |
| 124d | 380 | 16.2% | ~16% | PASS |
| 127d | 372 | 15.8% | ~16% | PASS |
| 138d | 356 | 15.2% | ~14% | PASS |
| 279d | 194 | 8.3% | ~9% | PASS |
| 666d | 111 | 4.7% | ~4% | PASS |

---

## Statistical Significance Tests

### 1. Binomial Test
| Metric | Value |
|--------|-------|
| Observed Conv Rate | 45.8% |
| Expected Rate (Null) | 40.3% |
| Z-Score | 5.4354 |
| P-Value | 0.000000 |
| Significant (p<0.05) | YES |
| Significant (p<0.01) | YES |

### 2. Runs Test
| Metric | Value |
|--------|-------|
| Total Runs | 135 |
| Expected Runs | 1166.2 |
| Z-Score | -42.8839 |
| P-Value | 0.000000 |
| Clustered | YES |

### 3. Chi-Square Test
| Metric | Value |
|--------|-------|
| Chi2 Statistic | 271.43 |
| Degrees of Freedom | 71 |
| P-Value | 0.000000 |
| Non-uniform | YES |


---

## Top Convergence Events

# | Date | Windows | Correlation | Zone | Tier |
|---|------|---------|-------------|------|------|
| 1 | 2020-01-10 | 56d+124d | 0.880 | pair | CRITICAL |
| 2 | 2020-01-11 | 56d+124d | 0.880 | pair | CRITICAL |
| 3 | 2020-01-12 | 56d+124d | 0.880 | pair | CRITICAL |
| 4 | 2020-01-13 | 56d+124d | 0.880 | pair | CRITICAL |
| 5 | 2020-01-14 | 56d+124d | 0.880 | pair | CRITICAL |
| 6 | 2020-02-04 | 55d+138d+666d | 0.897 | pair | CRITICAL |
| 7 | 2020-02-05 | 55d+138d+666d | 0.897 | pair | CRITICAL |
| 8 | 2020-02-06 | 55d+138d+666d | 0.780 | pair | HIGH |
| 9 | 2020-02-07 | 55d+138d+666d | 0.780 | pair | HIGH |
| 10 | 2020-02-08 | 55d+138d+666d | 0.780 | pair | HIGH |
| 11 | 2020-02-09 | 55d+138d+666d | 0.780 | pair | HIGH |
| 12 | 2020-02-10 | 55d+138d+666d | 0.780 | pair | HIGH |
| 13 | 2020-02-11 | 55d+138d+666d | 0.936 | pair | CRITICAL |
| 14 | 2020-02-12 | 55d+138d+666d | 0.936 | pair | CRITICAL |
| 15 | 2020-02-13 | 55d+138d+666d | 0.780 | pair | HIGH |
| 16 | 2020-02-14 | 55d+666d | 0.720 | pair | HIGH |
| 17 | 2020-02-15 | 55d+666d | 0.720 | pair | HIGH |
| 18 | 2020-02-16 | 55d+666d | 0.720 | pair | HIGH |
| 19 | 2020-02-17 | 55d+666d | 0.720 | pair | HIGH |
| 20 | 2020-02-18 | 55d+666d | 0.720 | pair | HIGH |

---

## Assessment

**Status:** PRODUCTION_READY (p<0.01)
**P-Value:** 0.000000
**Regime-Adjusted Zones:** Enabled

---

*Generated: 2026-06-04 16:52:32 UTC | v22.0 Temporal Prediction V5*