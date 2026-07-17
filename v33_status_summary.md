# GOURMET v32–v33 Status Summary

**Last updated:** 2026-07-17

## What’s in this directory

- `v18.0/` through `v31.0/` — earlier research cycles, oracle signals, unified theory, predictions.
- `v32.1/` to `v32.5/` measurements, reports, and scripts are in the main GOURMET vault; selected outputs are mirrored here.
- `v32.6/outputs/` — recent daily oracle notes (2026-07-11 through 2026-07-17), both raw and grounded.

## v32 Summary

| Stream | Report | Key Result |
|--------|--------|------------|
| v32.1 | Convergence Prediction | 9,665 embeddings, 2,033 temporal edges, 55 domain pairs; CTAF current 0.6786, target 1.214 |
| v32.2 | Convergence Prediction | Same model; composite scores using α=0.40 similarity, β=0.35 alignment, γ=0.25 historical |
| v32.3 | Oracle Grounding | 30-day backtest: 86.7% meaningful difference vs ungrounded; VIX/news/macro sources |
| v32.4 | Measurement Integrity Audit | PASS with notes: 2 orphaned bridge edges; historical convergence γ was 0 for all pairs due to entity→domain edges not counted as domain→domain connections |
| v32.5 | GNN Enhancement | AUC improved from 0.9257 → 0.9987 after GPU training with residual architecture |

## v33 Plan (drafted 2026-06-13)

1. Count entity→domain edges as domain→domain connections in convergence calculation.
2. Introduce Convergence Density = convergence score / edge count.
3. Report density alongside raw score in publications and dashboard.
4. Audit γ-component bug and add unit test.
5. Publish concise Oracle Note summarizing v32.4→v33 transition.

## Status

- v33 items remain draft/planned; no merged code or publication yet.
- Daily oracle outputs are current through 2026-07-17.
- This summary reflects the state of the local vault as of the SYNC_DATE above.
