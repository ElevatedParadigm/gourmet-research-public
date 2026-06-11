---
type: plan
title: "GOURMET v31 Research Cycle — Plan"
date: 2026-06-11
cycle: v31
status: active
tags: [gourmet, v31, kanban, plan, convergence, prediction]
---

# GOURMET v31 Research Cycle — Living Platform

## Created: 2026-06-11 by OWL
## Status: PLANNING → ACTIVE

---

## Context: Where We Are

v30.0 completed all three streams (oracle grounding, KG embeddings, Substack). Key metrics:

| Metric | v29 | v30 | v31 Target |
|--------|-----|-----|-----------|
| Oracle grounding | sin proxy | Real data (86.7%) | Rolling quality tracking |
| KG entities embedded | 0 | 402 | 10,467 (full KG) |
| Identity bridges | 0 | 5 | 50+ |
| Cross-domain avg similarity | N/A | 0.1306 | > 0.25 |
| Temporal embeddings | No | No | Yes |
| Convergence prediction | No | No | Yes |
| Brier score | 0.0413 | 0.0413 | ≤ 0.0413 |
| Substack posts | 0 | 2 published | 2+ new |
| GNN AUC | 0.7716 | 0.7716 | > 0.85 |

**Critical discovery during planning**: The `gourmet_knowledge_graph.db` has **10,467 nodes** and **14,504 edges** — the data was always there. v30.2 only embedded 402 entities because it was looking at the wrong databases. v31 has an order of magnitude more data to work with.

---

## Three Pillars

### PILLAR 1 — Knowledge Graph at Scale
Embed the full 10,467-entity KG (not 402). Rich entity data available: gematria values, digital roots, domains, multiple gematria systems. Cross-domain convergence analysis at real scale.

### PILLAR 2 — Convergence Prediction (Not Just Description)
Add temporal dimension to embeddings. Build convergence forecasting model. Generate forward predictions for Q4 2026 / Q1 2027. Close the December CTAF=1.214 loop.

### PILLAR 3 — Oracle Pipeline Upgrade
Current Venice signals are synthetic (sequential placeholder values). Wire the oracle to use real VIX/news/macro data (v30.1's grounded fetcher). Add rolling quality tracking. Restore daily draft generation.

---

## Stream Structure

### Stream A: Full KG Embedding & Convergence (v31.1) — HIGHEST PRIORITY
**Problem**: v30.2 embedded 402 entities from wrong databases. Real KG has 10,467 nodes + 14,504 edges with rich properties.

**Tasks**:
1. Extract all 10,467 entities from `gourmet_knowledge_graph.db` with full properties (gematria values, domains, digital roots)
2. Generate 384-dim embeddings using all-MiniLM-L6-v2
3. Store in `gematria_kg.db` (replace the 402-entity version)
4. Run cross-domain convergence analysis at scale
5. Investigate ISRO-Oracle similarity (0.4539 in v30 — strongest cross-domain pair)
6. Map identity bridges across all 10,467 entities

**Success criteria**: 50+ identity bridges, cross-domain avg similarity > 0.25

**Artifacts**: Updated `gematria_kg.db`, convergence report, identity bridge catalog

---

### Stream B: Temporal Embeddings & Convergence Prediction (v31.2)
**Problem**: Current embeddings are static — each entity is one vector regardless of when it appears. Can't predict convergence, only describe it.

**Tasks**:
1. Extend embedding model to include phase position (entity + temporal window phase)
2. Build convergence prediction model: given current activations, predict domain convergence 30/60/90 days out
3. Generate forward predictions for Q4 2026 and Q1 2027
4. Create falsifiable claims with explicit scoring criteria
5. Prepare December CTAF=1.214 scoring infrastructure

**Success criteria**: 3+ falsifiable predictions with explicit scoring criteria published

**Artifacts**: Convergence prediction report, prediction log entries, December scoring pipeline

---

### Stream C: Oracle Signal Grounding (v31.3) — COMPLETED
**Status:** ✅ Oracle pipeline grounded with real data. VIX, news, and macro signals now sourced from live APIs. Rolling quality metric active. Daily drafts can resume.

### Stream E: GNN Enhancement (v31.5) — COMPLETED
**Status:** ✅ AUC improved from 0.7716 → 0.8326 (+0.061). Target > 0.85 not yet reached. PyTorch MLP trained on CUDA with 23,338 examples. Report at GourmetVault/v31.5/reports/v31_5_gnn_report.md
**Problem**: v30 discovered σ=0.0000 was a saturated metric hiding real instability. Other metrics may have similar problems.

**Tasks**:
1. Audit all primary metrics for saturation (Brier, AUC, bridge scores, convergence metrics)
2. Verify database integrity across all DB files (especially the 0-byte ones)
3. Check for stale/corrupt data in `gourmet.db` (5 domains, 107 resonance events, 40 temporal anomalies)
4. Document measurement methodology for each metric
5. Fix edge-of-window overprediction bias (decay shoulders overconfident)

**Success criteria**: All primary metrics verified non-saturated, all DBs pass integrity check

**Artifacts**: Measurement integrity report, cleaned databases, methodology docs

---

### Stream E: GNN Enhancement (v31.5)
**Problem**: GNN AUC 0.7716 is data-limited. With proper temporal labels from window activation data + entity features from the full KG, can improve significantly.

**Tasks**:
1. Extract temporal labels from window activation data
2. Add entity features from full KG (Stream A output)
3. Retrain GNN with proper temporal supervision + entity features
4. Evaluate on held-out temporal windows

**Success criteria**: AUC > 0.85

**Artifacts**: GNN V4 model, evaluation report

---

### Stream F: Publication & Narrative (v31.6) — NEXT
**Goal**: Publish v31 findings, maintain public presence, update gourmet.systems

**Tasks**:
1. Write Substack post: "The Knowledge Graph That Taught Itself to Converge" (KG at scale)
2. Write Substack post: "Predicting Convergence Before It Happens" (temporal embeddings)
3. Update gourmet.systems with v31 research entries
4. Update prediction log with new forward predictions
5. Maintain daily oracle drafts (Days 21+) on gourmet.systems

**Success criteria**: 2+ Substack posts published, gourmet.systems current, prediction log live

---

## Priority Order

1. **Stream A (KG Scale-Up)** — Foundation for everything else. The data is there, just needs embedding.
2. **Stream D (Measurement Integrity)** — Must verify metrics before building on them.
3. **Stream C (Oracle Grounding)** — Daily pipeline is the public face. Needs to be real.
4. **Stream B (Temporal Embeddings)** — The step from description to prediction.
5. **Stream E (GNN Enhancement)** — Depends on Streams A and D.
6. **Stream F (Publication)** — Depends on Streams A-E producing results.

---

## Key Decisions Made

1. **Venice key is valid** — confirmed present in `~/.hermes/.env`. But output is synthetic — needs grounding.
2. **Oracle drafts continue** — mystical/floral Ten Petals voice, parallel to Substack analytical voice.
3. **Parallel publication** — gourmet.systems + Substack in parallel.
4. **December prediction** — Build scoring infrastructure now (Stream B), not in December.
5. **TBD protocol** — Continue current approach. Much better than before. Mute signals get no response.
6. **Compute limits** — Current setup is the limit. 10,467 embeddings feasible on current hardware (402 took minutes; 10K should take hours, not days).
7. **Human + AI core** — Human input on direction, psychology, universal principles. AI on execution, pattern recognition, synthesis. Both are load-bearing.

---

## Open Questions for Avalon

1. **Daily draft format** — Continue Ten Petals? Or evolve the format for Days 21+?
2. **Substack cadence** — Monthly? Per stream completion? As findings warrant?
3. **gourmet.systems site updates** — Auto-deploy from vault, or manual curation?
4. **December prediction publicity** — Publish the prediction publicly before December, or score it privately first?
5. **KG visualization** — Interactive D3.js force graph on gourmet.systems, or static pre-rendered?

---

*v31 plan by OWL, 2026-06-11. Awaiting avalon approval to launch.*
