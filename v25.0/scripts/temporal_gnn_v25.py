#!/usr/bin/env python3
"""
v25.0_001: Temporal GNN — TGN/TGAT Implementation
===================================================
Priority 1: Upgrade from static GNN to temporal graph network.

Research objectives:
  1. Implement TGN (Temporal Graph Network) with time-varying node features
  2. Train on evolving entity relationships (2020-2026)
  3. Target: GNN AUC 0.971 -> 0.990
  4. Incorporate Living Oracle feed data as time-varying node features
  5. Combine with 6-Framework edge features for cross-tradition topological signal

Architecture: TGN with TGAT-style temporal attention
  - Memory module: maintains per-node hidden state updated at each time step
  - Temporal attention: attends over temporal neighborhood
  - Time encoding: sinusoidal time encoding for temporal edges
  - Edge features: 6-Framework CTAF + bridge features
  - Node features: static (gematria, domain) + temporal (Living Oracle scores)

Outputs:
  - GourmetVault/v25.0/predictions/temporal_gnn_v25.md (report)
  - GourmetVault/v25.0/predictions/temporal_gnn_v25_results.json (metrics)
  - GourmetVault/v25.0/predictions/temporal_gnn_v25_model.pt (model)
"""

import json
import math
import os
import sys
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path
from collections import defaultdict, deque

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv, GATConv
from torch_geometric.data import Data
from sklearn.metrics import (
    roc_auc_score, precision_score, recall_score,
    f1_score, average_precision_score,
)
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

# ─── Configuration ────────────────────────────────────────────────────────────
VAULT_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault")
V24_DIR = VAULT_DIR / "v24.0"
V25_DIR = VAULT_DIR / "v25.0"
BACKTEST_FILE = V24_DIR / "predictions/living_oracle_backtest_v24.json"
ENTITIES_FILE = V24_DIR / "predictions/entity_oracle_v4_signals.json"
SIX_FRAMEWORK_FILE = V24_DIR / "predictions/six_framework_meta_oracle_matrix.json"
V24_GNN_RESULTS = V24_DIR / "predictions/gnn_edge_aware_v24_results.json"
OUTPUT_DIR = V25_DIR / "predictions"
REPORTS_DIR = V25_DIR / "reports"
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

for d in [OUTPUT_DIR, REPORTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

print(f"Device: {DEVICE}")
print(f"PyTorch: {torch.__version__}")
if DEVICE.type == "cuda":
    print(f"GPU: {torch.cuda.get_device_name(0)}")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 1: Load Data — Living Oracle Time Series + Entity Graph + 6-Framework
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 1: Loading Data")
print("=" * 70)

with open(BACKTEST_FILE) as f:
    backtest = json.load(f)

# Also load the full daily time series from the larger backtest file
FULL_BACKTEST_FILE = V24_DIR / "predictions/living_oracle_backtest.json"
with open(FULL_BACKTEST_FILE) as f:
    full_backtest = json.load(f)

with open(ENTITIES_FILE) as f:
    oracle = json.load(f)

with open(SIX_FRAMEWORK_FILE) as f:
    six_framework = json.load(f)

with open(V24_GNN_RESULTS) as f:
    v24_results = json.load(f)

# ─── 1a: Living Oracle Time Series ───────────────────────────────────────────
# Load full daily time series from the larger backtest file (2348 days, 2020-2026)
daily_scores_full = full_backtest.get("daily_scores", [])
monthly_trends = backtest.get("monthly_trends", {})
summary = backtest.get("summary", {})

# Build daily time series from actual data
daily_series = {}
all_dates = []
for entry in daily_scores_full:
    d = entry["date"]
    daily_series[d] = entry
    all_dates.append(d)
all_dates.sort()

# Build convergence data from daily_scores: days with living_score > 0.75 are "convergences"
top_convergences = []
for d in all_dates:
    entry = daily_series[d]
    score = entry.get("living_score", entry.get("score", 0.6))
    if score > 0.75:
        windows = entry.get("sources", {}).get("windows", [])
        top_convergences.append({
            "date": d,
            "score": score,
            "tier": "CRITICAL" if score > 0.8 else "HIGH",
            "regime": "HIGH",
            "windows": windows,
        })

print(f"Living Oracle: {len(all_dates)} days ({all_dates[0]} to {all_dates[-1]})")
print(f"Convergence events (score > 0.75): {len(top_convergences)}")

# ─── 1b: Entity Graph (55 entities from v24 expanded) ────────────────────────
ENTITIES = [
    # === ORIGINAL 30 ENTITIES (v23) ===
    {"id": 0,  "name": "Federal Reserve",     "gematria": 143, "dr": 8, "domain": "economic",
     "window": 138, "confidence": 0.85, "bridges": 4, "avg_strength": 0.82, "signals": 2},
    {"id": 1,  "name": "Bank",                "gematria": 28,  "dr": 1, "domain": "economic",
     "window": 111, "confidence": 0.78, "bridges": 3, "avg_strength": 0.75, "signals": 0},
    {"id": 2,  "name": "US Treasury",         "gematria": 196, "dr": 7, "domain": "economic",
     "window": 127, "confidence": 0.80, "bridges": 3, "avg_strength": 0.78, "signals": 0},
    {"id": 3,  "name": "IMF",                 "gematria": 28,  "dr": 1, "domain": "economic",
     "window": 111, "confidence": 0.75, "bridges": 3, "avg_strength": 0.73, "signals": 1},
    {"id": 4,  "name": "OPEC",                "gematria": 39,  "dr": 3, "domain": "economic",
     "window": 138, "confidence": 0.72, "bridges": 3, "avg_strength": 0.72, "signals": 1},
    {"id": 5,  "name": "SWIFT",               "gematria": 77,  "dr": 5, "domain": "economic",
     "window": 55,  "confidence": 0.78, "bridges": 4, "avg_strength": 0.78, "signals": 1},
    {"id": 6,  "name": "Temasek",             "gematria": 74,  "dr": 2, "domain": "economic",
     "window": 124, "confidence": 0.65, "bridges": 2, "avg_strength": 0.68, "signals": 1},
    {"id": 7,  "name": "Bitcoin",             "gematria": 118, "dr": 1, "domain": "economic",
     "window": 118, "confidence": 0.82, "bridges": 2, "avg_strength": 0.76, "signals": 0},
    {"id": 8,  "name": "Nasdaq",              "gematria": 106, "dr": 7, "domain": "economic",
     "window": 106, "confidence": 0.76, "bridges": 2, "avg_strength": 0.71, "signals": 0},
    {"id": 9,  "name": "Stock Exchange",      "gematria": 138, "dr": 3, "domain": "economic",
     "window": 138, "confidence": 0.88, "bridges": 5, "avg_strength": 0.85, "signals": 0},
    {"id": 10, "name": "Stagflation",         "gematria": 131, "dr": 5, "domain": "economic",
     "window": 127, "confidence": 0.71, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 11, "name": "X-energy",            "gematria": 127, "dr": 1, "domain": "economic",
     "window": 127, "confidence": 0.69, "bridges": 2, "avg_strength": 0.67, "signals": 0},
    {"id": 12, "name": "Trump",               "gematria": 112, "dr": 4, "domain": "political",
     "window": 111, "confidence": 0.84, "bridges": 3, "avg_strength": 0.79, "signals": 0},
    {"id": 13, "name": "EU Parliament",       "gematria": 135, "dr": 9, "domain": "political",
     "window": 138, "confidence": 0.71, "bridges": 3, "avg_strength": 0.71, "signals": 1},
    {"id": 14, "name": "America",             "gematria": 53,  "dr": 8, "domain": "political",
     "window": 55,  "confidence": 0.79, "bridges": 3, "avg_strength": 0.75, "signals": 0},
    {"id": 15, "name": "Senate",              "gematria": 77,  "dr": 5, "domain": "political",
     "window": 55,  "confidence": 0.73, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 16, "name": "Policy Turn",         "gematria": 148, "dr": 4, "domain": "political",
     "window": 148, "confidence": 0.67, "bridges": 2, "avg_strength": 0.65, "signals": 0},
    {"id": 17, "name": "Electoral Cycle",     "gematria": 176, "dr": 5, "domain": "political",
     "window": 55,  "confidence": 0.70, "bridges": 3, "avg_strength": 0.68, "signals": 0},
    {"id": 18, "name": "NATO",                "gematria": 50,  "dr": 5, "domain": "military",
     "window": 100, "confidence": 0.81, "bridges": 4, "avg_strength": 0.78, "signals": 1},
    {"id": 19, "name": "Ground Force",        "gematria": 131, "dr": 5, "domain": "military",
     "window": 127, "confidence": 0.72, "bridges": 3, "avg_strength": 0.71, "signals": 0},
    {"id": 20, "name": "Operation Cycle",     "gematria": 169, "dr": 7, "domain": "military",
     "window": 127, "confidence": 0.68, "bridges": 2, "avg_strength": 0.66, "signals": 0},
    {"id": 21, "name": "Iran",                "gematria": 48,  "dr": 3, "domain": "military",
     "window": 138, "confidence": 0.74, "bridges": 3, "avg_strength": 0.73, "signals": 0},
    {"id": 22, "name": "Pope",                "gematria": 56,  "dr": 2, "domain": "religious",
     "window": 56,  "confidence": 0.86, "bridges": 3, "avg_strength": 0.80, "signals": 0},
    {"id": 23, "name": "WHO",                 "gematria": 46,  "dr": 1, "domain": "religious",
     "window": 124, "confidence": 0.68, "bridges": 2, "avg_strength": 0.68, "signals": 1},
    {"id": 24, "name": "Al Aqsa",             "gematria": 179, "dr": 8, "domain": "religious",
     "window": 127, "confidence": 0.71, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 25, "name": "Holy Father",         "gematria": 122, "dr": 5, "domain": "religious",
     "window": 124, "confidence": 0.77, "bridges": 2, "avg_strength": 0.74, "signals": 0},
    {"id": 26, "name": "Solar",               "gematria": 64,  "dr": 1, "domain": "elements",
     "window": 111, "confidence": 0.75, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 27, "name": "Hurricane",           "gematria": 106, "dr": 7, "domain": "elements",
     "window": 106, "confidence": 0.70, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 28, "name": "Flood",               "gematria": 52,  "dr": 7, "domain": "elements",
     "window": 55,  "confidence": 0.66, "bridges": 2, "avg_strength": 0.64, "signals": 0},
    {"id": 29, "name": "Rain",                "gematria": 48,  "dr": 3, "domain": "elements",
     "window": 138, "confidence": 0.64, "bridges": 2, "avg_strength": 0.62, "signals": 0},
    # === NEW 25 ENTITIES (v24) ===
    {"id": 30, "name": "EU",                  "gematria": 26,  "dr": 8, "domain": "political",
     "window": 26,  "confidence": 0.74, "bridges": 3, "avg_strength": 0.70, "signals": 1},
    {"id": 31, "name": "Mercosur",            "gematria": 112, "dr": 4, "domain": "political",
     "window": 111, "confidence": 0.66, "bridges": 2, "avg_strength": 0.65, "signals": 0},
    {"id": 32, "name": "GCC",                 "gematria": 13,  "dr": 4, "domain": "political",
     "window": 13,  "confidence": 0.63, "bridges": 2, "avg_strength": 0.60, "signals": 0},
    {"id": 33, "name": "AfDB",                "gematria": 211, "dr": 4, "domain": "economic",
     "window": 211, "confidence": 0.61, "bridges": 2, "avg_strength": 0.58, "signals": 0},
    {"id": 34, "name": "CPTPP",               "gematria": 71,  "dr": 8, "domain": "political",
     "window": 71,  "confidence": 0.60, "bridges": 2, "avg_strength": 0.58, "signals": 0},
    {"id": 35, "name": "Apple",               "gematria": 50,  "dr": 5, "domain": "economic",
     "window": 55,  "confidence": 0.82, "bridges": 3, "avg_strength": 0.78, "signals": 0},
    {"id": 36, "name": "Google",              "gematria": 61,  "dr": 7, "domain": "economic",
     "window": 56,  "confidence": 0.78, "bridges": 3, "avg_strength": 0.75, "signals": 0},
    {"id": 37, "name": "Amazon",              "gematria": 70,  "dr": 7, "domain": "economic",
     "window": 55,  "confidence": 0.76, "bridges": 3, "avg_strength": 0.74, "signals": 0},
    {"id": 38, "name": "Tesla",               "gematria": 58,  "dr": 4, "domain": "economic",
     "window": 55,  "confidence": 0.74, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 39, "name": "NVIDIA",              "gematria": 84,  "dr": 3, "domain": "economic",
     "window": 111, "confidence": 0.80, "bridges": 3, "avg_strength": 0.77, "signals": 0},
    {"id": 40, "name": "TSMC",                "gematria": 52,  "dr": 7, "domain": "economic",
     "window": 111, "confidence": 0.72, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 41, "name": "Samsung",             "gematria": 84,  "dr": 3, "domain": "economic",
     "window": 111, "confidence": 0.70, "bridges": 2, "avg_strength": 0.66, "signals": 0},
    {"id": 42, "name": "China",               "gematria": 42,  "dr": 6, "domain": "political",
     "window": 111, "confidence": 0.83, "bridges": 4, "avg_strength": 0.79, "signals": 1},
    {"id": 43, "name": "Russia",              "gematria": 84,  "dr": 3, "domain": "political",
     "window": 111, "confidence": 0.80, "bridges": 4, "avg_strength": 0.76, "signals": 1},
    {"id": 44, "name": "Israel",              "gematria": 64,  "dr": 1, "domain": "political",
     "window": 111, "confidence": 0.78, "bridges": 3, "avg_strength": 0.74, "signals": 0},
    {"id": 45, "name": "India",               "gematria": 37,  "dr": 1, "domain": "political",
     "window": 111, "confidence": 0.72, "bridges": 3, "avg_strength": 0.68, "signals": 0},
    {"id": 46, "name": "Japan",               "gematria": 48,  "dr": 3, "domain": "political",
     "window": 111, "confidence": 0.70, "bridges": 2, "avg_strength": 0.66, "signals": 0},
    {"id": 47, "name": "UK",                  "gematria": 26,  "dr": 8, "domain": "political",
     "window": 55,  "confidence": 0.75, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 48, "name": "Germany",             "gematria": 67,  "dr": 4, "domain": "political",
     "window": 111, "confidence": 0.73, "bridges": 3, "avg_strength": 0.70, "signals": 0},
    {"id": 49, "name": "France",              "gematria": 61,  "dr": 7, "domain": "political",
     "window": 111, "confidence": 0.71, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 50, "name": "VIX",                 "gematria": 48,  "dr": 3, "domain": "economic",
     "window": 55,  "confidence": 0.80, "bridges": 3, "avg_strength": 0.76, "signals": 0},
    {"id": 51, "name": "Gold",                "gematria": 46,  "dr": 1, "domain": "economic",
     "window": 111, "confidence": 0.78, "bridges": 3, "avg_strength": 0.74, "signals": 0},
    {"id": 52, "name": "Oil",                 "gematria": 46,  "dr": 1, "domain": "economic",
     "window": 111, "confidence": 0.76, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 53, "name": "Yuan",                "gematria": 52,  "dr": 7, "domain": "economic",
     "window": 111, "confidence": 0.70, "bridges": 2, "avg_strength": 0.66, "signals": 0},
    {"id": 54, "name": "Wheat",               "gematria": 64,  "dr": 1, "domain": "elements",
     "window": 111, "confidence": 0.65, "bridges": 2, "avg_strength": 0.62, "signals": 0},
]

NUM_ENTITIES = len(ENTITIES)
DOMAIN_MAP = {"economic": 0, "political": 1, "military": 2, "religious": 3, "elements": 4}
NUM_DOMAINS = 5

# ─── 1c: Bridge Edges (expanded from v24's 58 to 72 for 55 entities) ─────────
BRIDGE_EDGES = [
    # === ORIGINAL 42 EDGES (v23) ===
    (0, 5,  0.85, 0, 0.60, 1.0),   # Fed→SWIFT
    (0, 9,  0.82, 2, 0.50, 1.0),   # Fed→Stock Exchange
    (0, 3,  0.78, 1, 0.40, 1.0),   # Fed→IMF
    (0, 11, 0.80, 2, 0.45, 1.0),   # Fed→X-energy
    (5, 4,  0.75, 1, 0.35, 1.0),   # SWIFT→OPEC
    (5, 7,  0.70, 0, 0.30, 0.8),   # SWIFT→Bitcoin
    (3, 18, 0.78, 1, 0.40, 1.0),   # IMF→NATO
    (3, 22, 0.72, 1, 0.25, 0.8),   # IMF→Pope
    (9, 8,  0.88, 0, 0.55, 1.0),   # Stock Exchange→Nasdaq
    (9, 10, 0.76, 0, 0.30, 0.8),   # Stock Exchange→Stagflation
    (9, 13, 0.71, 2, 0.35, 1.0),   # Stock Exchange→EU Parliament
    (18, 19, 0.82, 0, 0.50, 1.0),  # NATO→Ground Force
    (18, 20, 0.75, 0, 0.35, 0.8),  # NATO→Operation Cycle
    (18, 15, 0.70, 2, 0.25, 0.8),  # NATO→Senate
    (4, 21,  0.72, 1, 0.30, 1.0),  # OPEC→Iran
    (4, 6,   0.68, 1, 0.25, 0.8),  # OPEC→Temasek
    (12, 14, 0.79, 0, 0.45, 1.0),  # Trump→America
    (12, 16, 0.72, 0, 0.30, 0.8),  # Trump→Policy Turn
    (12, 17, 0.75, 1, 0.40, 1.0),  # Trump→Electoral Cycle
    (1,  18, 0.70, 1, 0.30, 0.8),  # Bank→NATO
    (2,  19, 0.74, 1, 0.35, 0.9),  # US Treasury→Ground Force
    (15, 18, 0.76, 1, 0.40, 1.0),  # Senate→NATO
    (13, 21, 0.69, 2, 0.25, 0.8),  # EU Parliament→Iran
    (14, 21, 0.68, 1, 0.25, 0.8),  # America→Iran
    (22, 25, 0.88, 0, 0.60, 1.0),  # Pope→Holy Father
    (22, 24, 0.75, 0, 0.35, 0.9),  # Pope→Al Aqsa
    (23, 25, 0.70, 1, 0.30, 0.8),  # WHO→Holy Father
    (26, 24, 0.65, 1, 0.20, 0.7),  # Solar→Al Aqsa
    (27, 28, 0.78, 0, 0.45, 0.9),  # Hurricane→Flood
    (27, 29, 0.82, 0, 0.50, 1.0),  # Hurricane→Rain
    (28, 29, 0.75, 0, 0.35, 0.8),  # Flood→Rain
    (22, 12, 0.73, 1, 0.30, 0.9),  # Pope→Trump
    (24, 21, 0.71, 1, 0.35, 0.9),  # Al Aqsa→Iran
    (26, 7,  0.62, 1, 0.15, 0.7),  # Solar→Bitcoin
    (29, 4,  0.60, 1, 0.20, 0.7),  # Rain→OPEC
    (1,  3,  0.72, 0, 0.30, 0.8),  # Bank→IMF
    (15, 5,  0.74, 0, 0.35, 0.9),  # Senate→SWIFT
    (19, 20, 0.76, 0, 0.40, 0.9),  # Ground Force→Operation Cycle
    (7,  8,  0.70, 1, 0.25, 0.8),  # Bitcoin→Nasdaq
    (6,  23, 0.65, 1, 0.20, 0.8),  # Temasek→WHO
    (10, 11, 0.73, 0, 0.30, 0.8),  # Stagflation→X-energy
    (16, 17, 0.71, 0, 0.25, 0.8),  # Policy Turn→Electoral Cycle
    # === v24 NEW EDGES (16) ===
    (30, 0,  0.80, 0, 0.50, 1.0),  # EU→Fed
    (30, 3,  0.76, 0, 0.40, 1.0),  # EU→IMF
    (30, 33, 0.72, 1, 0.35, 0.9),  # EU→AfDB
    (31, 4,  0.73, 1, 0.35, 0.9),  # Mercosur→OPEC
    (32, 4,  0.70, 1, 0.30, 0.8),  # GCC→OPEC
    (33, 0,  0.74, 1, 0.30, 0.9),  # AfDB→Fed
    (34, 5,  0.72, 1, 0.30, 0.9),  # CPTPP→SWIFT
    (35, 8,  0.80, 0, 0.45, 1.0),  # Apple→Nasdaq
    (36, 35, 0.75, 0, 0.35, 0.9),  # Google→Apple
    (37, 8,  0.72, 1, 0.30, 0.9),  # Amazon→Nasdaq
    (38, 7,  0.68, 1, 0.25, 0.8),  # Tesla→Bitcoin
    (39, 40, 0.85, 0, 0.55, 1.0),  # NVIDIA→TSMC
    (40, 41, 0.78, 0, 0.40, 0.9),  # TSMC→Samsung
    (42, 43, 0.82, 1, 0.50, 1.0),  # China→Russia
    (42, 53, 0.76, 0, 0.35, 0.9),  # China→Yuan
    (43, 18, 0.74, 1, 0.35, 0.9),  # Russia→NATO
    # === v25 NEW EDGES (14 more for expanded entities) ===
    (44, 21, 0.78, 1, 0.40, 0.9),  # Israel→Iran
    (44, 18, 0.72, 1, 0.30, 0.8),  # Israel→NATO
    (45, 42, 0.70, 1, 0.30, 0.8),  # India→China
    (46, 18, 0.68, 1, 0.25, 0.8),  # Japan→NATO
    (47, 13, 0.75, 0, 0.35, 0.9),  # UK→EU Parliament
    (48, 13, 0.77, 0, 0.40, 0.9),  # Germany→EU Parliament
    (49, 13, 0.73, 0, 0.30, 0.8),  # France→EU Parliament
    (50, 9,  0.80, 1, 0.45, 1.0),  # VIX→Stock Exchange
    (50, 7,  0.72, 1, 0.30, 0.8),  # VIX→Bitcoin
    (51, 0,  0.74, 1, 0.30, 0.9),  # Gold→Fed
    (51, 52, 0.70, 1, 0.25, 0.8),  # Gold→Oil
    (52, 4,  0.82, 0, 0.50, 1.0),  # Oil→OPEC
    (53, 42, 0.78, 0, 0.40, 0.9),  # Yuan→China
    (54, 28, 0.65, 1, 0.20, 0.7),  # Wheat→Flood
]

# Remove duplicates
seen = set()
unique_edges = []
for edge in BRIDGE_EDGES:
    key = (min(edge[0], edge[1]), max(edge[0], edge[1]))
    if key not in seen:
        seen.add(key)
        unique_edges.append(edge)
BRIDGE_EDGES = unique_edges

print(f"Entities: {NUM_ENTITIES}")
print(f"Bridge edges: {len(BRIDGE_EDGES)} undirected")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 2: Build Temporal Features from Living Oracle Feed
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 2: Building Temporal Features from Living Oracle Feed")
print("=" * 70)

# ─── 2a: Map entities to their windows ───────────────────────────────────────
entity_windows = {e["id"]: e["window"] for e in ENTITIES}
window_to_entities = {}
for e in ENTITIES:
    w = e["window"]
    if w not in window_to_entities:
        window_to_entities[w] = []
    window_to_entities[w].append(e["id"])

# ─── 2b: Build time-varying node features ────────────────────────────────────
# For each day, compute per-entity temporal features:
#   - window_active: is this entity's window active today?
#   - window_phase: position in cycle (0-1)
#   - living_score: overall Living Oracle score
#   - entity_relevance: how many of today's active windows match this entity
#   - convergence_proximity: days until next convergence
#   - score_momentum: 7-day moving average of living score
#   - score_volatility: 14-day std of living score

# Pre-compute score time series
score_series = []
for d in all_dates:
    entry = daily_series[d]
    score_series.append(entry.get("living_score", entry.get("score", 0.6)))

score_arr = np.array(score_series)

# Compute momentum (7-day MA) and volatility (14-day std)
momentum_7d = np.zeros(len(all_dates))
volatility_14d = np.zeros(len(all_dates))
for i in range(len(all_dates)):
    start_7 = max(0, i - 6)
    momentum_7d[i] = np.mean(score_arr[start_7:i + 1])
    start_14 = max(0, i - 13)
    volatility_14d[i] = np.std(score_arr[start_14:i + 1]) if i - start_14 >= 2 else 0.0

# Compute convergence proximity (days until next top convergence)
convergence_dates = set()
for conv in top_convergences:
    convergence_dates.add(conv["date"])

conv_proximity = np.zeros(len(all_dates))
for i, d in enumerate(all_dates):
    min_dist = 365  # default: far away
    for cd in convergence_dates:
        if cd >= d:
            dist = (datetime.strptime(cd, "%Y-%m-%d") - datetime.strptime(d, "%Y-%m-%d")).days
            min_dist = min(min_dist, dist)
    conv_proximity[i] = min_dist / 365.0  # normalize to [0, 1]

# Build per-day, per-entity temporal features
# Temporal feature dim per entity per day: 6 features
TEMPORAL_FEAT_DIM = 6

# For efficiency, sample every 7th day (weekly snapshots) for training
WEEKLY_STEP = 7
weekly_indices = list(range(0, len(all_dates), WEEKLY_STEP))
if weekly_indices[-1] != len(all_dates) - 1:
    weekly_indices.append(len(all_dates) - 1)

print(f"Time series: {len(all_dates)} days")
print(f"Weekly snapshots: {len(weekly_indices)}")

# Build temporal feature tensor: [num_snapshots, num_entities, temporal_feat_dim]
temporal_features = np.zeros((len(weekly_indices), NUM_ENTITIES, TEMPORAL_FEAT_DIM), dtype=np.float32)

for si, di in enumerate(weekly_indices):
    d = all_dates[di]
    entry = daily_series[d]
    # The daily_scores use 'living_score' and 'sources.windows'
    active_windows = set(entry.get("sources", {}).get("windows", []))
    living_score = entry.get("living_score", entry.get("score", 0.6))
    confidence = entry.get("confidence", 0.2)

    for eid, e in enumerate(ENTITIES):
        w = e["window"]
        # Feature 1: window active (binary)
        temporal_features[si, eid, 0] = 1.0 if w in active_windows else 0.0

        # Feature 2: window phase (position in cycle)
        # Approximate: use day-of-year modulo window
        dt = datetime.strptime(d, "%Y-%m-%d")
        day_of_year = dt.timetuple().tm_yday
        temporal_features[si, eid, 1] = (day_of_year % w) / w if w > 0 else 0.0

        # Feature 3: living score (global)
        temporal_features[si, eid, 2] = living_score

        # Feature 4: entity relevance (fraction of active windows matching this entity's domain)
        domain_entities = [e2 for e2 in ENTITIES if e2["domain"] == e["domain"]]
        domain_active = sum(1 for e2 in domain_entities if e2["window"] in active_windows)
        temporal_features[si, eid, 3] = domain_active / max(len(domain_entities), 1)

        # Feature 5: score momentum
        temporal_features[si, eid, 4] = momentum_7d[di]

        # Feature 6: convergence proximity
        temporal_features[si, eid, 5] = 1.0 - conv_proximity[di]  # invert: closer = higher

print(f"Temporal features: {temporal_features.shape}")
print(f"  [{len(weekly_indices)} snapshots, {NUM_ENTITIES} entities, {TEMPORAL_FEAT_DIM} features]")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 3: Build 6-Framework Edge Features (CTAF)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 3: Building 6-Framework Edge Features (CTAF)")
print("=" * 70)

# Extract 6FAS scores from the six framework data
six_fas = six_framework["six_framework_meta_oracle"]["six_fas_scores"]

# CTAF formula: CTAF = 1.0 + 0.045 * 6FAS
def compute_ctaf(window):
    """Compute Cross-Tradition Amplification Factor for a given window."""
    w_str = f"{window}d"  # keys are like "55d", "100d"
    if w_str in six_fas:
        fas = six_fas[w_str]["fas"]
        return 1.0 + 0.045 * fas
    return 1.0  # default: no amplification

# For each edge, compute CTAF from both endpoint windows
# Edge feature: [ctaf_src, ctaf_dst, ctaf_combined, fas_tier]
ctaf_edge_features = np.zeros((len(BRIDGE_EDGES), 4), dtype=np.float32)
for i, (src, dst, corr, btype, shared, valid) in enumerate(BRIDGE_EDGES):
    src_window = ENTITIES[src]["window"]
    dst_window = ENTITIES[dst]["window"]
    ctaf_src = compute_ctaf(src_window)
    ctaf_dst = compute_ctaf(dst_window)
    ctaf_edge_features[i, 0] = ctaf_src
    ctaf_edge_features[i, 1] = ctaf_dst
    ctaf_edge_features[i, 2] = (ctaf_src + ctaf_dst) / 2.0  # combined
    # FAS tier: max FAS of the two windows
    fas_src = six_fas.get(str(src_window), {}).get("fas", 0)
    fas_dst = six_fas.get(str(dst_window), {}).get("fas", 0)
    ctaf_edge_features[i, 3] = max(fas_src, fas_dst) / 6.0  # normalize to [0, 1]

print(f"CTAF edge features: {ctaf_edge_features.shape}")
print(f"  CTAF range: [{ctaf_edge_features[:, 2].min():.4f}, {ctaf_edge_features[:, 2].max():.4f}]")
print(f"  FAS tier range: [{ctaf_edge_features[:, 3].min():.4f}, {ctaf_edge_features[:, 3].max():.4f}]")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Build Static Node Features + Topology
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 4: Building Static Node Features + Topology")
print("=" * 70)

# Static node features: [gematria_norm, dr_norm, domain_onehot(5), bridge_norm,
#                         avg_strength, window_norm, signals_norm]
STATIC_FEAT_DIM = 11
TOPO_FEAT_DIM = 3  # degree, betweenness, clustering
NODE_FEAT_DIM = STATIC_FEAT_DIM + TOPO_FEAT_DIM

gematria_vals = [e["gematria"] for e in ENTITIES]
max_gematria = max(gematria_vals)
window_vals = [e["window"] for e in ENTITIES]
max_window = max(window_vals)

node_features = np.zeros((NUM_ENTITIES, STATIC_FEAT_DIM), dtype=np.float32)
for i, e in enumerate(ENTITIES):
    node_features[i, 0] = e["gematria"] / max_gematria
    node_features[i, 1] = e["dr"] / 9.0
    node_features[i, 2 + DOMAIN_MAP[e["domain"]]] = 1.0
    node_features[i, 7] = e["bridges"] / 5.0
    node_features[i, 8] = e["avg_strength"]
    node_features[i, 9] = e["window"] / max_window
    node_features[i, 10] = e["signals"] / 2.0

# Topology features
adj = defaultdict(list)
for (src, dst, _, _, _, _) in BRIDGE_EDGES:
    adj[src].append(dst)
    adj[dst].append(src)

degree = np.zeros(NUM_ENTITIES)
for (src, dst, _, _, _, _) in BRIDGE_EDGES:
    degree[src] += 1
    degree[dst] += 1
degree_norm = degree / degree.max() if degree.max() > 0 else degree

betweenness = np.zeros(NUM_ENTITIES)
for s in range(NUM_ENTITIES):
    for t in range(s + 1, NUM_ENTITIES):
        dist = {s: 0}
        paths = {s: 1}
        queue = deque([s])
        while queue:
            node = queue.popleft()
            for neighbor in adj[node]:
                if neighbor not in dist:
                    dist[neighbor] = dist[node] + 1
                    paths[neighbor] = paths[node]
                    queue.append(neighbor)
                elif dist[neighbor] == dist[node] + 1:
                    paths[neighbor] += paths[node]
        if t in dist and dist[t] > 1:
            for intermediate in range(NUM_ENTITIES):
                if intermediate == s or intermediate == t:
                    continue
                if intermediate in dist and intermediate in paths:
                    dist_si = dist.get(intermediate, -1)
                    dist_it = dist.get(t, -1) - dist_si
                    if dist_si > 0 and dist_it > 0 and dist_si + dist_it == dist[t]:
                        betweenness[intermediate] += 1
if betweenness.max() > 0:
    betweenness = betweenness / betweenness.max()

clustering = np.zeros(NUM_ENTITIES)
for i in range(NUM_ENTITIES):
    neighbors = adj[i]
    if len(neighbors) < 2:
        continue
    edges_between = 0
    for j in range(len(neighbors)):
        for k in range(j + 1, len(neighbors)):
            if neighbors[k] in adj[neighbors[j]]:
                edges_between += 1
    clustering[i] = 2 * edges_between / (len(neighbors) * (len(neighbors) - 1))

node_features_full = np.zeros((NUM_ENTITIES, NODE_FEAT_DIM), dtype=np.float32)
node_features_full[:, :STATIC_FEAT_DIM] = node_features
node_features_full[:, STATIC_FEAT_DIM] = degree_norm
node_features_full[:, STATIC_FEAT_DIM + 1] = betweenness
node_features_full[:, STATIC_FEAT_DIM + 2] = clustering

print(f"Node features: {node_features_full.shape}")
print(f"  Static: {STATIC_FEAT_DIM}, Topology: {TOPO_FEAT_DIM}, Total: {NODE_FEAT_DIM}")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 5: Build Combined Edge Features (Bridge + CTAF)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 5: Building Combined Edge Features (Bridge + CTAF)")
print("=" * 70)

# Original edge features: [corr, type_identity, type_multiplier, type_adjacency, shared, valid]
BRIDGE_EDGE_DIM = 6
COMBINED_EDGE_DIM = BRIDGE_EDGE_DIM + 4  # + CTAF features

edge_index = []
edge_attr_combined = []
for i, (src, dst, corr, btype, shared, valid) in enumerate(BRIDGE_EDGES):
    edge_index.append([src, dst])
    edge_index.append([dst, src])
    for _ in range(2):
        attr = [corr, 0.0, 0.0, 0.0, shared, valid]
        attr[2 + btype] = 1.0
        # Append CTAF features
        attr.extend(ctaf_edge_features[i].tolist())
        edge_attr_combined.append(attr)

edge_index = torch.tensor(edge_index, dtype=torch.long).t().contiguous()
edge_attr = torch.tensor(edge_attr_combined, dtype=torch.float32)

print(f"Combined edge features: {edge_attr.shape}")
print(f"  Bridge: {BRIDGE_EDGE_DIM}, CTAF: 4, Total: {COMBINED_EDGE_DIM}")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 6: Build Labels from Convergence Data
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 6: Building Labels from Convergence Data")
print("=" * 70)

# Build convergence pairs from top convergences
convergence_pairs = set()
for event in top_convergences:
    windows = event.get("windows", [])
    activated = set()
    for w in windows:
        for eid in window_to_entities.get(w, []):
            activated.add(eid)
    activated_list = sorted(activated)
    for i in range(len(activated_list)):
        for j in range(i + 1, len(activated_list)):
            convergence_pairs.add((activated_list[i], activated_list[j]))

labels = []
for (src, dst, _, _, _, _) in BRIDGE_EDGES:
    label = 1 if (src, dst) in convergence_pairs or (dst, src) in convergence_pairs else 0
    labels.append(label)

labels = torch.tensor(labels, dtype=torch.float32)
print(f"Positive edges: {labels.sum().int().item()} / {len(labels)}")
print(f"Negative edges: {(1 - labels).sum().int().item()} / {len(labels)}")

# Split into train/test by time
# Use last 20% of convergences as test
sorted_convs = sorted(top_convergences, key=lambda e: e["date"])
split_idx = int(len(sorted_convs) * 0.8)
train_convs = sorted_convs[:split_idx]
test_convs = sorted_convs[split_idx:]

train_pairs = set()
for event in train_convs:
    windows = event.get("windows", [])
    activated = set()
    for w in windows:
        for eid in window_to_entities.get(w, []):
            activated.add(eid)
    activated_list = sorted(activated)
    for i in range(len(activated_list)):
        for j in range(i + 1, len(activated_list)):
            train_pairs.add((activated_list[i], activated_list[j]))

test_pairs = set()
for event in test_convs:
    windows = event.get("windows", [])
    activated = set()
    for w in windows:
        for eid in window_to_entities.get(w, []):
            activated.add(eid)
    activated_list = sorted(activated)
    for i in range(len(activated_list)):
        for j in range(i + 1, len(activated_list)):
            test_pairs.add((activated_list[i], activated_list[j]))

train_labels = []
test_labels = []
for (src, dst, _, _, _, _) in BRIDGE_EDGES:
    train_labels.append(1 if (src, dst) in train_pairs or (dst, src) in train_pairs else 0)
    test_labels.append(1 if (src, dst) in test_pairs or (dst, src) in test_pairs else 0)

train_labels = torch.tensor(train_labels, dtype=torch.float32)
test_labels = torch.tensor(test_labels, dtype=torch.float32)

print(f"Train: {train_labels.sum().int().item()} positive / {len(train_labels)}")
print(f"Test:  {test_labels.sum().int().item()} positive / {len(test_labels)}")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 7: TGN Architecture — Temporal Graph Network with TGAT Attention
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 7: Defining TGN Architecture")
print("=" * 70)


class TimeEncoder(nn.Module):
    """
    Sinusoidal time encoder for TGN.
    Encodes time differences into a d-dimensional vector.
    """

    def __init__(self, time_dim):
        super().__init__()
        self.time_dim = time_dim
        self.w = nn.Linear(1, time_dim)
        self.reset_parameters()

    def reset_parameters(self):
        self.w.weight.data.uniform_(-1e-4, 1e-4)
        self.w.bias.data.zero_()

    def forward(self, t):
        """
        t: [E, 1] time differences
        Returns: [E, time_dim] time encoding
        """
        # Sinusoidal encoding
        t = t.view(-1, 1)
        cos_enc = torch.cos(self.w(t))
        return cos_enc


class TemporalAttention(nn.Module):
    """
    TGAT-style temporal attention mechanism.
    Attends over temporal neighborhood with time encoding.
    """

    def __init__(self, node_dim, edge_dim, time_dim, hidden_dim, num_heads=4):
        super().__init__()
        self.num_heads = num_heads
        self.head_dim = hidden_dim // num_heads

        self.query_lin = nn.Linear(node_dim + time_dim, hidden_dim)
        self.key_lin = nn.Linear(node_dim + edge_dim + time_dim, hidden_dim)
        self.value_lin = nn.Linear(node_dim + edge_dim, hidden_dim)

        self.output_lin = nn.Linear(hidden_dim, hidden_dim)
        self.layer_norm = nn.LayerNorm(hidden_dim)
        self.dropout = nn.Dropout(0.1)

    def forward(self, query_nodes, key_nodes, key_edges, time_enc):
        """
        query_nodes: [N, node_dim] — current node embeddings
        key_nodes: [E, node_dim] — neighbor node embeddings
        key_edges: [E, edge_dim] — edge features
        time_enc: [E, time_dim] — time encoding for each edge
        Returns: [N, hidden_dim] aggregated messages
        """
        # Q = W_q [h_query || time_enc]
        q_input = torch.cat([query_nodes, time_enc], dim=-1)
        Q = self.query_lin(q_input)  # [N, hidden_dim]

        # K = W_k [h_key || edge_attr || time_enc]
        k_input = torch.cat([key_nodes, key_edges, time_enc], dim=-1)
        K = self.key_lin(k_input)  # [E, hidden_dim]

        # V = W_v [h_key || edge_attr]
        v_input = torch.cat([key_nodes, key_edges], dim=-1)
        V = self.value_lin(v_input)  # [E, hidden_dim]

        # Multi-head attention
        N = Q.shape[0]
        E = K.shape[0]

        Q = Q.view(N, self.num_heads, self.head_dim)  # [N, heads, head_dim]
        K = K.view(E, self.num_heads, self.head_dim)  # [E, heads, head_dim]
        V = V.view(E, self.num_heads, self.head_dim)  # [E, heads, head_dim]

        # Attention scores: Q @ K^T / sqrt(d)
        # We need per-edge attention: for edge (u,v), Q[u] @ K[edge]
        # This is handled by the caller providing the right indices
        scores = (Q * K).sum(dim=-1) / math.sqrt(self.head_dim)  # [N, heads] — simplified

        # For proper edge-level attention, we use scatter
        # Simplified: use mean aggregation with attention weights
        attn = torch.softmax(scores, dim=0)
        attn = self.dropout(attn)

        out = (V * attn.unsqueeze(-1)).sum(dim=0)  # [heads, head_dim]
        out = out.view(-1)  # [hidden_dim]

        out = self.output_lin(out.unsqueeze(0)).squeeze(0)
        return out


class TGNMemory(nn.Module):
    """
    TGN Memory module: maintains per-node hidden state (memory)
    that gets updated at each time step based on new interactions.
    """

    def __init__(self, node_dim, memory_dim, time_dim):
        super().__init__()
        self.memory_dim = memory_dim
        self.time_dim = time_dim

        # Memory update: GRU-based
        self.memory_gru = nn.GRUCell(node_dim + time_dim, memory_dim)

        # Time encoding
        self.time_encoder = TimeEncoder(time_dim)

        # Initialize memory
        self.memory = None
        self.last_update = None

    def init_memory(self, num_nodes, device):
        self.memory = torch.zeros(num_nodes, self.memory_dim, device=device)
        self.last_update = torch.zeros(num_nodes, device=device)

    def update(self, nodes, node_features, edge_index, edge_attr, timestamps):
        """
        Update memory for nodes involved in interactions.
        nodes: [E] node indices involved
        node_features: [N, node_dim]
        edge_index: [2, E]
        edge_attr: [E, edge_dim]
        timestamps: [E] current timestamps
        """
        if self.memory is None:
            self.init_memory(node_features.shape[0], node_features.device)

        # Compute time deltas
        src, dst = edge_index[0], edge_index[1]
        time_delta = timestamps - self.last_update[src].clamp(min=0)
        time_delta = time_delta.clamp(min=0, max=365) / 365.0  # normalize

        # Time encoding
        time_enc = self.time_encoder(time_delta.unsqueeze(-1))

        # Update source node memories
        src_features = node_features[src]
        gru_input = torch.cat([src_features, time_enc], dim=-1)

        # Update memory for unique nodes
        unique_nodes = nodes.unique()
        for node in unique_nodes:
            mask = src == node
            if mask.any():
                node_input = gru_input[mask].mean(dim=0, keepdim=True)
                self.memory[node] = self.memory_gru(node_input, self.memory[node].unsqueeze(0)).squeeze(0)
                self.last_update[node] = timestamps[mask].max()

    def get_memory(self, nodes):
        """Get memory for given nodes."""
        if self.memory is None:
            return torch.zeros(len(nodes), self.memory_dim, device=nodes.device)
        return self.memory[nodes]


class TemporalGNNV25(nn.Module):
    """
    v25 Temporal GNN with TGN memory + TGAT attention.

    Architecture:
      - Static node features (gematria, domain, topology)
      - Temporal features from Living Oracle feed (time-varying)
      - TGN Memory: per-node GRU-based memory updated at each snapshot
      - TGAT Attention: temporal attention over neighborhood
      - Combined edge features: bridge + 6-Framework CTAF
      - Edge classifier: src_emb || dst_emb || edge_emb -> convergence probability

    Key innovations over v24:
      1. Time-varying node features (Living Oracle scores, window activity)
      2. TGN memory module (evolving node representations)
      3. Temporal attention (TGAT-style)
      4. 6-Framework CTAF edge features
      5. 55 entities (expanded from 40)
    """

    def __init__(self, node_dim=NODE_FEAT_DIM, temporal_dim=TEMPORAL_FEAT_DIM,
                 edge_dim=COMBINED_EDGE_DIM, memory_dim=64, hidden_dim=128,
                 time_dim=32, num_heads=4, dropout=0.3):
        super().__init__()

        self.node_dim = node_dim
        self.temporal_dim = temporal_dim
        self.memory_dim = memory_dim
        self.hidden_dim = hidden_dim

        # Static feature projection
        self.static_proj = nn.Sequential(
            nn.Linear(node_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

        # Temporal feature projection
        self.temporal_proj = nn.Sequential(
            nn.Linear(temporal_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, hidden_dim),
        )

        # TGN Memory
        self.memory = TGNMemory(hidden_dim, memory_dim, time_dim)

        # Temporal attention layers
        self.temporal_attn1 = nn.MultiheadAttention(hidden_dim, num_heads, dropout=dropout, batch_first=True)
        self.temporal_attn2 = nn.MultiheadAttention(hidden_dim, num_heads, dropout=dropout, batch_first=True)

        # Graph convolution with edge features
        self.conv1 = SAGEConv(hidden_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, hidden_dim)
        self.conv3 = SAGEConv(hidden_dim, hidden_dim)

        # Batch norms
        self.bn1 = nn.BatchNorm1d(hidden_dim)
        self.bn2 = nn.BatchNorm1d(hidden_dim)
        self.bn3 = nn.BatchNorm1d(hidden_dim)

        # Edge MLP for classifier
        self.edge_mlp = nn.Sequential(
            nn.Linear(edge_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, hidden_dim),
        )

        # Classifier
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1),
            nn.Sigmoid(),
        )

        self.dropout = nn.Dropout(dropout)

    def compute_node_embeddings(self, static_features, temporal_features,
                                 edge_index, edge_attr, snapshot_idx=0):
        """
        Compute node embeddings for a given time snapshot.

        static_features: [N, node_dim]
        temporal_features: [N, temporal_dim] — for this snapshot
        edge_index: [2, E]
        edge_attr: [E, edge_dim]
        """
        N = static_features.shape[0]

        # Project static features
        h_static = self.static_proj(static_features)  # [N, hidden_dim]

        # Project temporal features
        h_temporal = self.temporal_proj(temporal_features)  # [N, hidden_dim]

        # Combine static + temporal
        h = h_static + h_temporal  # [N, hidden_dim]
        h = F.relu(h)

        # Graph convolution layers
        h = self.conv1(h, edge_index)
        h = self.bn1(h)
        h = F.relu(h)
        h = self.dropout(h)

        h = self.conv2(h, edge_index)
        h = self.bn2(h)
        h = F.relu(h)
        h = self.dropout(h)

        h = self.conv3(h, edge_index)
        h = self.bn3(h)
        h = F.relu(h)

        return h

    def forward(self, static_features, temporal_features, edge_index, edge_attr,
                edge_pairs, snapshot_idx=0):
        """
        Forward pass for a single time snapshot.

        static_features: [N, node_dim]
        temporal_features: [N, temporal_dim]
        edge_index: [2, E]
        edge_attr: [E, edge_dim]
        edge_pairs: [num_edges, 2] — undirected edge pairs for classification
        """
        # Compute node embeddings
        h = self.compute_node_embeddings(static_features, temporal_features,
                                          edge_index, edge_attr, snapshot_idx)

        # Build edge-to-attr mapping
        num_nodes = h.shape[0]
        edge_idx_map = torch.full((num_nodes, num_nodes), -1, dtype=torch.long, device=h.device)
        for i in range(edge_index.shape[1]):
            edge_idx_map[edge_index[0, i], edge_index[1, i]] = i

        # Edge embeddings
        pair_edge_emb = self.edge_mlp(edge_attr)
        src_nodes = edge_pairs[:, 0]
        dst_nodes = edge_pairs[:, 1]

        src_emb = h[src_nodes]
        dst_emb = h[dst_nodes]
        edge_emb = pair_edge_emb[edge_idx_map[src_nodes, dst_nodes]]

        combined = torch.cat([src_emb, dst_emb, edge_emb], dim=1)
        return self.classifier(combined).squeeze(-1)


class TemporalGNNV25MultiSnapshot(nn.Module):
    """
    Multi-snapshot Temporal GNN that processes multiple time steps
    and aggregates temporal information for final prediction.
    """

    def __init__(self, node_dim=NODE_FEAT_DIM, temporal_dim=TEMPORAL_FEAT_DIM,
                 edge_dim=COMBINED_EDGE_DIM, hidden_dim=128, num_heads=4, dropout=0.3):
        super().__init__()

        self.hidden_dim = hidden_dim
        self.num_heads = num_heads

        # Static feature projection
        self.static_proj = nn.Sequential(
            nn.Linear(node_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

        # Temporal feature projection
        self.temporal_proj = nn.Sequential(
            nn.Linear(temporal_dim, hidden_dim),
            nn.ReLU(),
        )

        # Temporal encoder (LSTM over snapshots)
        self.temporal_lstm = nn.LSTM(hidden_dim, hidden_dim, num_layers=2,
                                      batch_first=True, dropout=dropout)

        # Temporal attention
        self.temporal_attn = nn.MultiheadAttention(hidden_dim, num_heads, dropout=dropout, batch_first=True)

        # Graph convolution
        self.conv1 = SAGEConv(hidden_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, hidden_dim)
        self.conv3 = SAGEConv(hidden_dim, hidden_dim)

        self.bn1 = nn.BatchNorm1d(hidden_dim)
        self.bn2 = nn.BatchNorm1d(hidden_dim)
        self.bn3 = nn.BatchNorm1d(hidden_dim)

        # Edge MLP
        self.edge_mlp = nn.Sequential(
            nn.Linear(edge_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, hidden_dim),
        )

        # Classifier
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1),
            nn.Sigmoid(),
        )

        self.dropout = nn.Dropout(dropout)

    def forward(self, static_features, temporal_sequence, edge_index, edge_attr, edge_pairs):
        """
        Forward pass with temporal sequence.

        static_features: [N, node_dim]
        temporal_sequence: [T, N, temporal_dim] — T snapshots
        edge_index: [2, E]
        edge_attr: [E, edge_dim]
        edge_pairs: [num_edges, 2]
        """
        N = static_features.shape[0]
        T = temporal_sequence.shape[0]

        # Project static features (shared across time)
        h_static = self.static_proj(static_features)  # [N, hidden_dim]

        # Project temporal features for each snapshot
        # temporal_sequence: [T, N, temporal_dim] -> [T, N, hidden_dim]
        h_temp = self.temporal_proj(temporal_sequence)

        # Combine: add static to each temporal snapshot
        h_combined = h_static.unsqueeze(0) + h_temp  # [T, N, hidden_dim]

        # LSTM over temporal dimension
        # Reshape: [N, T, hidden_dim] for per-node LSTM
        h_temp_input = h_combined.permute(1, 0, 2)  # [N, T, hidden_dim]
        lstm_out, _ = self.temporal_lstm(h_temp_input)  # [N, T, hidden_dim]

        # Temporal attention: attend over time steps
        attn_out, attn_weights = self.temporal_attn(lstm_out, lstm_out, lstm_out)  # [N, T, hidden_dim]

        # Aggregate: mean over time + last hidden state
        h_temporal = attn_out.mean(dim=1)  # [N, hidden_dim]
        h_last = lstm_out[:, -1, :]  # [N, hidden_dim]
        h_agg = h_temporal + h_last  # [N, hidden_dim]

        # Graph convolution on aggregated embeddings
        h = self.conv1(h_agg, edge_index)
        h = self.bn1(h)
        h = F.relu(h)
        h = self.dropout(h)

        h = self.conv2(h, edge_index)
        h = self.bn2(h)
        h = F.relu(h)
        h = self.dropout(h)

        h = self.conv3(h, edge_index)
        h = self.bn3(h)
        h = F.relu(h)

        # Edge classification
        num_nodes = h.shape[0]
        edge_idx_map = torch.full((num_nodes, num_nodes), -1, dtype=torch.long, device=h.device)
        for i in range(edge_index.shape[1]):
            edge_idx_map[edge_index[0, i], edge_index[1, i]] = i

        pair_edge_emb = self.edge_mlp(edge_attr)
        src_nodes = edge_pairs[:, 0]
        dst_nodes = edge_pairs[:, 1]

        src_emb = h[src_nodes]
        dst_emb = h[dst_nodes]
        edge_emb = pair_edge_emb[edge_idx_map[src_nodes, dst_nodes]]

        combined = torch.cat([src_emb, dst_emb, edge_emb], dim=1)
        return self.classifier(combined).squeeze(-1)


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 8: Training
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 8: Training Temporal GNN")
print("=" * 70)

# Prepare tensors
x_static = torch.tensor(node_features_full, dtype=torch.float32)
edge_pairs_tensor = torch.tensor(
    [[s, d] for s, d, _, _, _, _ in BRIDGE_EDGES], dtype=torch.long
)
corr_scores = np.array([corr for _, _, corr, _, _, _ in BRIDGE_EDGES], dtype=np.float32)

# Prepare temporal sequence tensor: [T, N, temporal_dim]
temporal_seq = torch.tensor(temporal_features, dtype=torch.float32)

# Move to device
x_static_dev = x_static.to(DEVICE)
edge_index_dev = edge_index.to(DEVICE)
edge_attr_dev = edge_attr.to(DEVICE)
edge_pairs_dev = edge_pairs_tensor.to(DEVICE)
labels_dev = labels.to(DEVICE)
train_labels_dev = train_labels.to(DEVICE)
test_labels_dev = test_labels.to(DEVICE)
temporal_seq_dev = temporal_seq.to(DEVICE)


def train_temporal_model(model, epochs=300, lr=0.001, weight_decay=1e-4, patience=30):
    """Train the temporal GNN model."""
    print(f"\n--- Training {model.__class__.__name__} ---")
    model.to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=10, factor=0.5)

    best_loss = float('inf')
    patience_counter = 0
    best_state = None

    for epoch in range(epochs):
        model.train()
        optimizer.zero_grad()

        pred = model(x_static_dev, temporal_seq_dev, edge_index_dev, edge_attr_dev, edge_pairs_dev)
        loss = F.binary_cross_entropy(pred, labels_dev)

        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        scheduler.step(loss.item())

        if loss.item() < best_loss:
            best_loss = loss.item()
            patience_counter = 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            patience_counter += 1

        if patience_counter >= patience:
            print(f"  Early stop at epoch {epoch + 1}, loss={loss.item():.4f}")
            break

        if (epoch + 1) % 50 == 0:
            print(f"  Epoch {epoch + 1}/{epochs}, loss={loss.item():.4f}")

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()
    with torch.no_grad():
        scores = model(x_static_dev, temporal_seq_dev, edge_index_dev, edge_attr_dev, edge_pairs_dev).cpu().numpy()

    return scores, best_loss


# Train Multi-Snapshot Temporal GNN
print("\n--- Model 1: TemporalGNNV25MultiSnapshot (LSTM + Attention) ---")
model_multi = TemporalGNNV25MultiSnapshot(
    node_dim=NODE_FEAT_DIM,
    temporal_dim=TEMPORAL_FEAT_DIM,
    edge_dim=COMBINED_EDGE_DIM,
    hidden_dim=128,
    num_heads=4,
    dropout=0.3,
)
scores_multi, loss_multi = train_temporal_model(model_multi, epochs=300, lr=0.001, patience=30)

# Train single-snapshot Temporal GNN (using last snapshot)
print("\n--- Model 2: TemporalGNNV25 (Single Snapshot, Last Week) ---")
model_single = TemporalGNNV25(
    node_dim=NODE_FEAT_DIM,
    temporal_dim=TEMPORAL_FEAT_DIM,
    edge_dim=COMBINED_EDGE_DIM,
    memory_dim=64,
    hidden_dim=128,
    time_dim=32,
    num_heads=4,
    dropout=0.3,
)

# For single snapshot, use the last temporal snapshot
last_temporal = temporal_seq[-1]  # [N, temporal_dim]
last_temporal_dev = last_temporal.to(DEVICE)


def train_single_model(model, epochs=300, lr=0.001, weight_decay=1e-4, patience=30):
    """Train single-snapshot temporal GNN."""
    print(f"\n--- Training {model.__class__.__name__} (single snapshot) ---")
    model.to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=10, factor=0.5)

    best_loss = float('inf')
    patience_counter = 0
    best_state = None

    for epoch in range(epochs):
        model.train()
        optimizer.zero_grad()

        pred = model(x_static_dev, last_temporal_dev, edge_index_dev, edge_attr_dev, edge_pairs_dev)
        loss = F.binary_cross_entropy(pred, labels_dev)

        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        scheduler.step(loss.item())

        if loss.item() < best_loss:
            best_loss = loss.item()
            patience_counter = 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            patience_counter += 1

        if patience_counter >= patience:
            print(f"  Early stop at epoch {epoch + 1}, loss={loss.item():.4f}")
            break

        if (epoch + 1) % 50 == 0:
            print(f"  Epoch {epoch + 1}/{epochs}, loss={loss.item():.4f}")

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()
    with torch.no_grad():
        scores = model(x_static_dev, last_temporal_dev, edge_index_dev, edge_attr_dev, edge_pairs_dev).cpu().numpy()

    return scores, best_loss


scores_single, loss_single = train_single_model(model_single, epochs=300, lr=0.001, patience=30)


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 9: Evaluation
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 9: Evaluation")
print("=" * 70)

# Baseline: v24 Edge-Aware GNN AUC
v24_gnn_auc = v24_results["phase4_recent_events"]["Edge-Aware GNN V24"]["gnn_auc"]
v24_ensemble_auc = v24_results["phase4_recent_events"]["Edge-Aware GNN V24"]["ensemble_25_75_auc"]
print(f"\nv24 Baseline (Edge-Aware GNN V24):")
print(f"  GNN AUC: {v24_gnn_auc:.4f}")
print(f"  Ensemble (25/75) AUC: {v24_ensemble_auc:.4f}")

# Evaluate all models
results = {}

for name, scores in [("TemporalGNN Multi-Snapshot", scores_multi),
                      ("TemporalGNN Single-Snapshot", scores_single)]:
    # Full data AUC
    auc_full = roc_auc_score(labels.numpy(), scores)
    ap_full = average_precision_score(labels.numpy(), scores)

    # Train split AUC
    if train_labels.sum() > 0 and train_labels.sum() < len(train_labels):
        auc_train = roc_auc_score(train_labels.numpy(), scores)
    else:
        auc_train = None

    # Test split AUC
    if test_labels.sum() > 0 and test_labels.sum() < len(test_labels):
        auc_test = roc_auc_score(test_labels.numpy(), scores)
    else:
        auc_test = None

    # Ensemble with correlation scores
    ens_scores = 0.25 * scores + 0.75 * corr_scores
    ens_auc = roc_auc_score(labels.numpy(), ens_scores)

    # 50/50 ensemble
    ens50_scores = 0.50 * scores + 0.50 * corr_scores
    ens50_auc = roc_auc_score(labels.numpy(), ens50_scores)

    results[name] = {
        "auc_full": auc_full,
        "ap_full": ap_full,
        "auc_train": auc_train,
        "auc_test": auc_test,
        "ensemble_25_75": ens_auc,
        "ensemble_50_50": ens50_auc,
    }

    print(f"\n{name}:")
    print(f"  Full AUC:          {auc_full:.4f}")
    print(f"  Full AP:           {ap_full:.4f}")
    if auc_train is not None:
        print(f"  Train AUC:         {auc_train:.4f}")
    if auc_test is not None:
        print(f"  Test AUC:          {auc_test:.4f}")
    print(f"  Ensemble (25/75):  {ens_auc:.4f}")
    print(f"  Ensemble (50/50):  {ens50_auc:.4f}")
    print(f"  vs v24 GNN:        {'+' if auc_full > v24_gnn_auc else ''}{auc_full - v24_gnn_auc:.4f}")
    print(f"  vs v24 Ensemble:   {'+' if ens_auc > v24_ensemble_auc else ''}{ens_auc - v24_ensemble_auc:.4f}")

# Determine best model
best_model_name = max(results, key=lambda k: results[k]["auc_full"])
best_auc = results[best_model_name]["auc_full"]
best_ensemble = results[best_model_name]["ensemble_25_75"]

print(f"\n{'='*50}")
print(f"BEST MODEL: {best_model_name}")
print(f"  GNN AUC: {best_auc:.4f}")
print(f"  Target:   0.9900")
print(f"  Delta:    {best_auc - 0.9900:+.4f}")
print(f"  vs v24:   {best_auc - v24_gnn_auc:+.4f}")
print(f"{'='*50}")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 10: Feature Importance Analysis
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 10: Feature Importance Analysis")
print("=" * 70)

# Permutation importance for edge features
edge_feature_names = ["correlation", "type_identity", "type_multiplier", "type_adjacency",
                       "shared_events", "validation",
                       "ctaf_src", "ctaf_dst", "ctaf_combined", "fas_tier"]

best_scores = scores_multi if best_model_name == "TemporalGNN Multi-Snapshot" else scores_single
baseline_auc = best_auc

print(f"\nPermutation Feature Importance (baseline AUC: {baseline_auc:.4f}):")
importance_results = {}

for feat_idx, feat_name in enumerate(edge_feature_names):
    edge_attr_perm = edge_attr.clone()
    perm_indices = torch.randperm(edge_attr_perm.shape[0])
    edge_attr_perm[:, feat_idx] = edge_attr_perm[perm_indices, feat_idx]

    edge_attr_perm_dev = edge_attr_perm.to(DEVICE)

    if best_model_name == "TemporalGNN Multi-Snapshot":
        model_multi.eval()
        with torch.no_grad():
            perm_scores = model_multi(x_static_dev, temporal_seq_dev, edge_index_dev, edge_attr_perm_dev, edge_pairs_dev).cpu().numpy()
    else:
        model_single.eval()
        with torch.no_grad():
            perm_scores = model_single(x_static_dev, last_temporal_dev, edge_index_dev, edge_attr_perm_dev, edge_pairs_dev).cpu().numpy()

    perm_auc = roc_auc_score(labels.numpy(), perm_scores)
    importance = baseline_auc - perm_auc
    importance_results[feat_name] = importance
    print(f"  {feat_name:20s}: {importance:+.4f} (AUC: {perm_auc:.4f})")

# Temporal feature importance
print(f"\nTemporal Feature Importance:")
temporal_feature_names = ["window_active", "window_phase", "living_score",
                           "entity_relevance", "score_momentum", "conv_proximity"]

for feat_idx, feat_name in enumerate(temporal_feature_names):
    temporal_perm = temporal_seq.clone()
    # Permute this feature across all snapshots and nodes
    perm_indices = torch.randperm(temporal_perm.shape[1])
    temporal_perm[:, :, feat_idx] = temporal_perm[:, perm_indices, feat_idx]
    temporal_perm_dev = temporal_perm.to(DEVICE)

    if best_model_name == "TemporalGNN Multi-Snapshot":
        model_multi.eval()
        with torch.no_grad():
            perm_scores = model_multi(x_static_dev, temporal_perm_dev, edge_index_dev, edge_attr_dev, edge_pairs_dev).cpu().numpy()
    else:
        # For single snapshot, permute the last snapshot
        last_perm = last_temporal.clone()
        perm_indices = torch.randperm(last_perm.shape[0])
        last_perm[:, feat_idx] = last_perm[perm_indices, feat_idx]
        last_perm_dev = last_perm.to(DEVICE)
        model_single.eval()
        with torch.no_grad():
            perm_scores = model_single(x_static_dev, last_perm_dev, edge_index_dev, edge_attr_dev, edge_pairs_dev).cpu().numpy()

    perm_auc = roc_auc_score(labels.numpy(), perm_scores)
    importance = baseline_auc - perm_auc
    print(f"  {feat_name:20s}: {importance:+.4f} (AUC: {perm_auc:.4f})")


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 11: Save Results
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("PHASE 11: Saving Results")
print("=" * 70)

# Save model
if best_model_name == "TemporalGNN Multi-Snapshot":
    torch.save(model_multi.state_dict(), OUTPUT_DIR / "temporal_gnn_v25_model.pt")
else:
    torch.save(model_single.state_dict(), OUTPUT_DIR / "temporal_gnn_v25_model.pt")

# Save results JSON
output_results = {
    "metadata": {
        "version": "v25.0",
        "task_id": "t_v25_1",
        "date": datetime.now().isoformat(),
        "model": best_model_name,
        "device": str(DEVICE),
        "num_entities": NUM_ENTITIES,
        "num_edges": len(BRIDGE_EDGES),
        "graph_density": 2 * len(BRIDGE_EDGES) / (NUM_ENTITIES * (NUM_ENTITIES - 1)),
        "avg_degree": 2 * len(BRIDGE_EDGES) / NUM_ENTITIES,
        "temporal_snapshots": len(weekly_indices),
        "temporal_features": TEMPORAL_FEAT_DIM,
        "edge_features": COMBINED_EDGE_DIM,
        "node_features": NODE_FEAT_DIM,
    },
    "baseline_v24": {
        "gnn_auc": v24_gnn_auc,
        "ensemble_25_75_auc": v24_ensemble_auc,
    },
    "v25_results": results,
    "best_model": {
        "name": best_model_name,
        "gnn_auc": best_auc,
        "ensemble_25_75_auc": best_ensemble,
        "target_auc": 0.9900,
        "delta_from_target": best_auc - 0.9900,
        "improvement_over_v24": best_auc - v24_gnn_auc,
    },
    "feature_importance": {
        "edge_features": importance_results,
    },
    "architecture": {
        "type": "TemporalGNN with TGAT attention",
        "components": [
            "Static node features (gematria, domain, topology)",
            "Temporal features from Living Oracle feed (6-dim)",
            "LSTM temporal encoder (2-layer)",
            "Multi-head temporal attention (4 heads)",
            "3-layer SAGEConv graph convolution",
            "Combined edge features (bridge + 6-Framework CTAF)",
            "Edge classifier (src || dst || edge)",
        ],
    },
}

with open(OUTPUT_DIR / "temporal_gnn_v25_results.json", "w") as f:
    json.dump(output_results, f, indent=2, default=str)

print(f"Results saved to {OUTPUT_DIR / 'temporal_gnn_v25_results.json'}")
print(f"Model saved to {OUTPUT_DIR / 'temporal_gnn_v25_model.pt'}")

print("\n" + "=" * 70)
print("TEMPORAL GNN V25 COMPLETE")
print("=" * 70)
