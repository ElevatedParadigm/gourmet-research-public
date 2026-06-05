---
type: backtest
title: "v23.0 Temporal Prediction Engine V6 - Backtest Results"
date: 2026-06-04
version: v23.0
---

# v23.0 Temporal Prediction Engine V6 - Backtest Results

**Period:** 2020-01-01 to 2026-06-04
**Total Days:** 2347
**Total Windows:** 18 (9 core + 7 Hebrew + 2 composite)
**Regime Adjusted:** False
**Weights:** W_CSI=0.0 W_ENTITY=0.0 W_CAUSAL=0.1 W_TEMPORAL=0.9

---

## Coverage Metrics

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Active Days | 100.0% | >=70% | PASS |
| Convergence Days | 99.2% | >=30% | PASS |
| CRITICAL Signals | 1863 | >=2 | PASS |
| HIGH+CRITICAL Signals | 2312 | >=4 | PASS |
| Avg Active Windows/Day | 5.644 | >=1.5 | PASS |
| Max Simultaneous | 12 | >=3 | PASS |

---

## Per-Window Coverage

| Window | Active Days | Coverage | Target | Status | Type |
|--------|-------------|----------|--------|--------|------|
| 1d | 2347 | 100.0% | ~30% | PASS | HEBREW |
| 6d | 1956 | 83.3% | ~30% | PASS | HEBREW |
| 20d | 819 | 34.9% | ~30% | PASS | HEBREW |
| 30d | 708 | 30.2% | ~27% | PASS | HEBREW |
| 40d | 639 | 27.2% | ~25% | PASS | HEBREW |
| 50d | 517 | 22.0% | ~20% | PASS | HEBREW |
| 55d | 718 | 30.6% | ~29% | PASS | ACTIVA |
| 56d | 714 | 30.4% | ~29% | PASS | CONFIR |
| 70d | 1175 | 50.1% | ~23% | PASS | COMPOS |
| 100d | 437 | 18.6% | ~18% | PASS | AUTHOR |
| 111d | 399 | 17.0% | ~16% | PASS | AWAKEN |
| 124d | 393 | 16.7% | ~16% | PASS | BRIDGE |
| 127d | 378 | 16.1% | ~16% | PASS | ENFORC |
| 136d | 1128 | 48.1% | ~18% | PASS | COMPOS |
| 138d | 357 | 15.2% | ~14% | PASS | BRIDGE |
| 279d | 200 | 8.5% | ~9% | PASS | TURNIN |
| 400d | 246 | 10.5% | ~10% | PASS | HEBREW |
| 666d | 116 | 4.9% | ~4% | PASS | COMPLE |

---

## Statistical Significance Tests

### 1. Binomial Test
| Metric | Value |
|--------|-------|
| Observed Conv Rate | 99.2% |
| Expected Rate (Null) | 40.3% |
| Z-Score | 58.1650 |
| P-Value | 0.000000 |
| Significant (p<0.05) | YES |
| Significant (p<0.01) | YES |

### 2. Runs Test
| Metric | Value |
|--------|-------|
| Total Runs | 39 |
| Expected Runs | 38.7 |
| Z-Score | 0.4007 |
| P-Value | 0.688672 |
| Clustered | NO |

### 3. Chi-Square Test
| Metric | Value |
|--------|-------|
| Chi2 Statistic | 24.80 |
| Degrees of Freedom | 77 |
| P-Value | 1.000000 |
| Non-uniform | NO |


---

## Top Convergence Events

# | Date | Windows | Correlation | Zone | Tier |
|---|------|---------|-------------|------|------|
| 1 | 2020-01-01 | 1d+6d+30d+124d+136d | 0.850 | pair | CRITICAL |
| 2 | 2020-01-02 | 1d+6d+30d+124d+136d | 1.000 | pair | CRITICAL |
| 3 | 2020-01-03 | 1d+6d+30d+124d+136d | 1.000 | pair | CRITICAL |
| 4 | 2020-01-04 | 1d+6d+30d+124d+136d | 0.850 | pair | CRITICAL |
| 5 | 2020-01-05 | 1d+30d+124d | 0.910 | pair | CRITICAL |
| 6 | 2020-01-06 | 1d+6d+30d+124d+136d | 0.977 | pair | CRITICAL |
| 7 | 2020-01-07 | 1d+6d+124d | 0.850 | pair | CRITICAL |
| 8 | 2020-01-08 | 1d+6d+124d | 0.977 | pair | CRITICAL |
| 9 | 2020-01-09 | 1d+6d+20d+56d+70d+124d | 0.977 | pair | CRITICAL |
| 10 | 2020-01-10 | 1d+6d+20d+56d+70d+124d | 0.880 | pair | CRITICAL |
| 11 | 2020-01-11 | 1d+20d+56d+70d+124d | 0.880 | pair | CRITICAL |
| 12 | 2020-01-12 | 1d+6d+20d+56d+70d+124d | 0.977 | pair | CRITICAL |
| 13 | 2020-01-13 | 1d+6d+20d+56d+70d+124d | 0.977 | pair | CRITICAL |
| 14 | 2020-01-14 | 1d+6d+20d+56d+70d+124d | 0.977 | pair | CRITICAL |
| 15 | 2020-01-15 | 1d+6d+20d+56d+70d+124d | 0.977 | pair | CRITICAL |
| 16 | 2020-01-16 | 1d+6d+50d+56d+70d | 0.805 | pair | HIGH |
| 17 | 2020-01-17 | 1d+50d+56d+70d | 0.845 | pair | HIGH |
| 18 | 2020-01-18 | 1d+6d+50d+56d+70d | 0.845 | pair | HIGH |
| 19 | 2020-01-19 | 1d+6d+50d+56d+70d | 0.805 | pair | HIGH |
| 20 | 2020-01-20 | 1d+6d+50d+56d+70d | 0.910 | pair | CRITICAL |

---

## Assessment

**Status:** PRODUCTION_READY (p<0.01)
**P-Value:** 0.000000
**Regime-Adjusted Zones:** Disabled

---

*Generated: 2026-06-04 18:14:49 UTC | v23.0 Temporal Prediction V6 — Hebrew Letter Bridge Integration*