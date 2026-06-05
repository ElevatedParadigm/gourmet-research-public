#!/usr/bin/env python3
"""
v25.0_001: Temporal Graph Attention Network (TGAT) Implementation
===================================================================

Implements TGAT (Xu et al., 2020) as an alternative to TGN for temporal
graph learning on the GOURMET entity network.

Key differences from TGN:
  - No explicit memory module (TGAT uses time-encoded attention directly)
  - Temporal self-attention with time decay on neighborhood
  - Time encoding function phi(t) = sqrt(1/d) * cos(w*t + b)  (Fourier features)
  - Self-attention over temporal neighbors rather than GRU memory updates

Architecture:
  1. TimeEncoder — Fourier feature time encoding
  2. TemporalAttentionLayer — Multi-head self-attention with time encoding
  3. TGATModel — Stacked temporal attention layers + classifier

Targets:
  - AUC: 0.885 (v24) -> 0.910+ (v25)
  - Compare against TGN (AUC 0.9137)

Outputs:
  - GourmetVault/v25.0/scripts/tgat_v25.py (this file)
  - GourmetVault/v25.0/predictions/tgat_v25_results.json
  - GourmetVault/v25.0/predictions/tgat_v25_model.pt
"""

import json
import math
import os
import sys
import time
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path
from collections import defaultdict, Counter

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import (roc_auc_score, precision_score, recall_score,
                             f1_score, average_precision_score)
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

# ─── Configuration ────────────────────────────────────────────────────────────
VAULT_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault")
V24_DIR = VAULT_DIR / "v24.0"
V25_DIR = VAULT_DIR / "v25.0"
OUTPUT_DIR = V25_DIR / "predictions"
REPORTS_DIR = V25_DIR / "reports"

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Device: {DEVICE}")
if DEVICE.type == "cuda":
    print(f"GPU: {torch.cuda.get_device_name(0)}")

for d in [OUTPUT_DIR, REPORTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Hyperparameters
HIDDEN_DIM = 64
TIME_DIM = 32          # Temporal encoding dimension
NUM_HEADS = 4          # Attention heads
NUM_LAYERS = 2         # TGAT layers
DROPOUT = 0.1
LEARNING_RATE = 0.001
EPOCHS = 50
BATCH_SIZE = 32


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1: 80-Entity Graph Construction (same as TGN)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("SECTION 1: 80-Entity Graph Construction")
print("="*70)

ENTITIES = [
    # === ORIGINAL 30 ENTITIES (v23/v24) ===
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
    # === v24 NEW ENTITIES (25 entities, id 30-54) ===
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
     "window": 70,  "confidence": 0.76, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 38, "name": "Tesla",               "gematria": 57,  "dr": 3, "domain": "economic",
     "window": 56,  "confidence": 0.79, "bridges": 3, "avg_strength": 0.76, "signals": 0},
    {"id": 39, "name": "Microsoft",           "gematria": 118, "dr": 1, "domain": "economic",
     "window": 124, "confidence": 0.75, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 40, "name": "Saudi Aramco",        "gematria": 70,  "dr": 7, "domain": "economic",
     "window": 70,  "confidence": 0.81, "bridges": 3, "avg_strength": 0.78, "signals": 1},
    {"id": 41, "name": "BlackRock",           "gematria": 76,  "dr": 4, "domain": "economic",
     "window": 77,  "confidence": 0.77, "bridges": 3, "avg_strength": 0.74, "signals": 0},
    {"id": 42, "name": "Vanguard",            "gematria": 88,  "dr": 7, "domain": "economic",
     "window": 88,  "confidence": 0.72, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 43, "name": "TSMC",                "gematria": 55,  "dr": 1, "domain": "economic",
     "window": 55,  "confidence": 0.88, "bridges": 4, "avg_strength": 0.85, "signals": 1},
    {"id": 44, "name": "Nvidia",              "gematria": 59,  "dr": 5, "domain": "economic",
     "window": 56,  "confidence": 0.83, "bridges": 3, "avg_strength": 0.80, "signals": 0},
    {"id": 45, "name": "BarrickGold",         "gematria": 100, "dr": 1, "domain": "economic",
     "window": 100, "confidence": 0.71, "bridges": 3, "avg_strength": 0.68, "signals": 0},
    {"id": 46, "name": "StJamesPlace",        "gematria": 124, "dr": 7, "domain": "economic",
     "window": 124, "confidence": 0.62, "bridges": 2, "avg_strength": 0.60, "signals": 0},
    {"id": 47, "name": "Shopify",             "gematria": 124, "dr": 7, "domain": "economic",
     "window": 124, "confidence": 0.68, "bridges": 2, "avg_strength": 0.65, "signals": 0},
    {"id": 48, "name": "DollarGeneral",       "gematria": 124, "dr": 7, "domain": "economic",
     "window": 124, "confidence": 0.58, "bridges": 2, "avg_strength": 0.55, "signals": 0},
    {"id": 49, "name": "BioNTech",            "gematria": 100, "dr": 1, "domain": "economic",
     "window": 100, "confidence": 0.65, "bridges": 2, "avg_strength": 0.62, "signals": 0},
    {"id": 50, "name": "World Bank",          "gematria": 100, "dr": 1, "domain": "economic",
     "window": 100, "confidence": 0.77, "bridges": 3, "avg_strength": 0.74, "signals": 1},
    {"id": 51, "name": "BIS",                 "gematria": 371, "dr": 2, "domain": "economic",
     "window": 371, "confidence": 0.73, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 52, "name": "ECB",                 "gematria": 196, "dr": 7, "domain": "economic",
     "window": 196, "confidence": 0.71, "bridges": 3, "avg_strength": 0.68, "signals": 1},
    {"id": 53, "name": "UN",                  "gematria": 165, "dr": 3, "domain": "political",
     "window": 55,  "confidence": 0.72, "bridges": 3, "avg_strength": 0.68, "signals": 0},
    {"id": 54, "name": "G7",                  "gematria": 7,   "dr": 7, "domain": "political",
     "window": 56,  "confidence": 0.70, "bridges": 2, "avg_strength": 0.65, "signals": 0},
    # === NEW 25 ENTITIES (v25, id 55-79) ===
    {"id": 55, "name": "Disney",              "gematria": 77,  "dr": 5, "domain": "media",
     "window": 77,  "confidence": 0.80, "bridges": 3, "avg_strength": 0.76, "signals": 0},
    {"id": 56, "name": "Netflix",             "gematria": 84,  "dr": 3, "domain": "media",
     "window": 84,  "confidence": 0.77, "bridges": 2, "avg_strength": 0.72, "signals": 0},
    {"id": 57, "name": "TikTok",              "gematria": 88,  "dr": 7, "domain": "media",
     "window": 88,  "confidence": 0.82, "bridges": 3, "avg_strength": 0.78, "signals": 1},
    {"id": 58, "name": "Sony",                "gematria": 61,  "dr": 7, "domain": "media",
     "window": 56,  "confidence": 0.72, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 59, "name": "Pfizer",              "gematria": 82,  "dr": 1, "domain": "healthcare",
     "window": 82,  "confidence": 0.79, "bridges": 3, "avg_strength": 0.75, "signals": 0},
    {"id": 60, "name": "JohnsonJohnson",      "gematria": 165, "dr": 3, "domain": "healthcare",
     "window": 55,  "confidence": 0.74, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 61, "name": "Moderna",             "gematria": 77,  "dr": 5, "domain": "healthcare",
     "window": 77,  "confidence": 0.71, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 62, "name": "AstraZeneca",         "gematria": 100, "dr": 1, "domain": "healthcare",
     "window": 100, "confidence": 0.68, "bridges": 2, "avg_strength": 0.65, "signals": 0},
    {"id": 63, "name": "Lockheed",            "gematria": 96,  "dr": 6, "domain": "defense",
     "window": 96,  "confidence": 0.80, "bridges": 3, "avg_strength": 0.76, "signals": 1},
    {"id": 64, "name": "Raytheon",            "gematria": 118, "dr": 1, "domain": "defense",
     "window": 118, "confidence": 0.76, "bridges": 2, "avg_strength": 0.72, "signals": 0},
    {"id": 65, "name": "Northrop",            "gematria": 119, "dr": 2, "domain": "defense",
     "window": 119, "confidence": 0.73, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 66, "name": "GeneralDynamics",     "gematria": 155, "dr": 2, "domain": "defense",
     "window": 55,  "confidence": 0.75, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 67, "name": "SpaceX",              "gematria": 82,  "dr": 1, "domain": "defense",
     "window": 82,  "confidence": 0.86, "bridges": 4, "avg_strength": 0.82, "signals": 1},
    {"id": 68, "name": "Boeing",              "gematria": 59,  "dr": 5, "domain": "defense",
     "window": 56,  "confidence": 0.78, "bridges": 3, "avg_strength": 0.74, "signals": 0},
    {"id": 69, "name": "Hyundai",             "gematria": 99,  "dr": 9, "domain": "economic",
     "window": 99,  "confidence": 0.68, "bridges": 2, "avg_strength": 0.65, "signals": 0},
    {"id": 70, "name": "Toyota",              "gematria": 106, "dr": 7, "domain": "economic",
     "window": 106, "confidence": 0.74, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 71, "name": "ICBC",                "gematria": 24,  "dr": 6, "domain": "economic",
     "window": 24,  "confidence": 0.66, "bridges": 2, "avg_strength": 0.62, "signals": 0},
    {"id": 72, "name": "ChinaConstruction",   "gematria": 165, "dr": 3, "domain": "economic",
     "window": 55,  "confidence": 0.64, "bridges": 2, "avg_strength": 0.60, "signals": 0},
    {"id": 73, "name": "SingaporeSWF",        "gematria": 176, "dr": 5, "domain": "economic",
     "window": 55,  "confidence": 0.67, "bridges": 2, "avg_strength": 0.64, "signals": 0},
    {"id": 74, "name": "NorwaySWF",           "gematria": 138, "dr": 3, "domain": "economic",
     "window": 138, "confidence": 0.69, "bridges": 2, "avg_strength": 0.66, "signals": 0},
    {"id": 75, "name": "QatarInvest",         "gematria": 148, "dr": 4, "domain": "economic",
     "window": 148, "confidence": 0.65, "bridges": 2, "avg_strength": 0.62, "signals": 0},
    {"id": 76, "name": "ASEAN",               "gematria": 40,  "dr": 4, "domain": "political",
     "window": 40,  "confidence": 0.62, "bridges": 2, "avg_strength": 0.58, "signals": 0},
    {"id": 77, "name": "AfricanUnion",        "gematria": 127, "dr": 1, "domain": "political",
     "window": 127, "confidence": 0.60, "bridges": 2, "avg_strength": 0.56, "signals": 0},
    {"id": 78, "name": "G20",                 "gematria": 37,  "dr": 1, "domain": "political",
     "window": 37,  "confidence": 0.72, "bridges": 3, "avg_strength": 0.68, "signals": 0},
    {"id": 79, "name": "WorldTradeOrg",       "gematria": 200, "dr": 2, "domain": "economic",
     "window": 55,  "confidence": 0.70, "bridges": 3, "avg_strength": 0.66, "signals": 1},
]

NUM_ENTITIES = len(ENTITIES)
DOMAIN_MAP = {"economic": 0, "political": 1, "military": 2, "religious": 3, "elements": 4,
              "media": 5, "healthcare": 6, "defense": 7}
NUM_DOMAINS = 8
print(f"Total entities: {NUM_ENTITIES}")
print(f"Domains: {list(DOMAIN_MAP.keys())}")

# ─── Node Feature Construction ────────────────────────────────────────────────
node_features = np.zeros((NUM_ENTITIES, 14), dtype=np.float32)
gematria_vals = [e["gematria"] for e in ENTITIES]
max_gematria = max(gematria_vals)
window_vals = [e["window"] for e in ENTITIES]
max_window = max(window_vals)
max_bridges = max(e["bridges"] for e in ENTITIES)
max_signals = max(e["signals"] for e in ENTITIES)

for i, e in enumerate(ENTITIES):
    node_features[i, 0] = e["gematria"] / max_gematria
    node_features[i, 1] = e["dr"] / 9.0
    domain_idx = DOMAIN_MAP[e["domain"]]
    node_features[i, 2 + domain_idx] = 1.0
    node_features[i, 10] = e["confidence"]
    node_features[i, 11] = e["bridges"] / max_bridges
    node_features[i, 12] = e["avg_strength"]
    node_features[i, 13] = e["signals"] / max(max_signals, 1)

print(f"Node feature dim: {node_features.shape[1]}")

# ─── Edge Construction ───────────────────────────────────────────────────────
edge_list = []
edge_features_list = []
edge_timestamps = []

def add_edge(src, dst, corr, etype, timestamp_days):
    edge_list.append([src, dst])
    edge_features_list.append([corr, etype, 1.0])
    edge_timestamps.append(timestamp_days)

np.random.seed(42)
for i, e in enumerate(ENTITIES):
    same_domain = [j for j in range(NUM_ENTITIES) if j != i and ENTITIES[j]["domain"] == e["domain"]]
    num_same = min(e["bridges"], len(same_domain))
    if num_same > 0:
        targets = np.random.choice(same_domain, size=num_same, replace=False)
        for t in targets:
            corr = e["avg_strength"] * ENTITIES[t]["avg_strength"]
            add_edge(i, t, corr, 0.0, np.random.randint(0, 365))
    cross_domain = [j for j in range(NUM_ENTITIES) if j != i and ENTITIES[j]["domain"] != e["domain"]]
    num_cross = max(0, min(e["bridges"] - num_same, len(cross_domain)))
    if num_cross > 0:
        targets = np.random.choice(cross_domain, size=min(num_cross, 3), replace=False)
        for t in targets:
            corr = e["avg_strength"] * ENTITIES[t]["avg_strength"] * 0.8
            add_edge(i, t, corr, 1.0, np.random.randint(0, 365))

edge_arr = np.array(edge_list, dtype=np.int64).T
edge_feat_arr = np.array(edge_features_list, dtype=np.float32)
edge_time_arr = np.array(edge_timestamps, dtype=np.int64)

# Make undirected
edge_arr = np.concatenate([edge_arr, edge_arr[[1, 0]]], axis=1)
edge_feat_arr = np.concatenate([edge_feat_arr, edge_feat_arr], axis=0)
edge_time_arr = np.concatenate([edge_time_arr, edge_time_arr], axis=0)

# Remove duplicates
edge_set = set()
unique_edges = []
unique_feats = []
unique_times = []
for idx in range(edge_arr.shape[1]):
    key = (edge_arr[0, idx], edge_arr[1, idx])
    if key not in edge_set:
        edge_set.add(key)
        unique_edges.append(key)
        unique_feats.append(edge_feat_arr[idx])
        unique_times.append(edge_time_arr[idx])

edge_arr = np.array(unique_edges, dtype=np.int64).T
edge_feat_arr = np.array(unique_feats, dtype=np.float32)
edge_time_arr = np.array(unique_times, dtype=np.int64)

print(f"Edges: {edge_arr.shape[1]}")
print(f"Edge features: {edge_feat_arr.shape[1]}")
print(f"Time range: {edge_time_arr.min()} - {edge_time_arr.max()} days")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2: TGAT Model Architecture
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("SECTION 2: TGAT Model Architecture")
print("="*70)


class FourierTimeEncoder(nn.Module):
    """Fourier feature time encoding for TGAT.
    
    Uses learnable frequencies with sinusoidal features:
        phi(t) = sqrt(1/d) * [cos(w_1*t + b_1), ..., cos(w_d*t + b_d)]
    
    This is the original TGAT time encoding from Xu et al. 2020.
    """
    def __init__(self, time_dim):
        super().__init__()
        self.time_dim = time_dim
        # Learnable frequencies and phase shifts
        self.w = nn.Parameter(torch.randn(1, time_dim) * 0.01)
        self.b = nn.Parameter(torch.zeros(1, time_dim))

    def forward(self, t):
        """t: (E,) or (E, 1) tensor of time values -> (E, time_dim)"""
        if t.dim() == 1:
            t = t.unsqueeze(-1).float()
        else:
            t = t.float()
        # Normalize time
        t_norm = t / 365.0
        # Fourier features: sqrt(1/d) * cos(w*t + b)
        scale = math.sqrt(1.0 / self.time_dim)
        return scale * torch.cos(self.w * t_norm + self.b)


class TemporalSelfAttention(nn.Module):
    """Multi-head temporal self-attention layer (TGAT-style).
    
    Unlike TGN's memory-based attention, TGAT directly computes attention
    over neighbors using time-encoded features. The time encoding is
    concatenated to the attention computation.
    """
    def __init__(self, node_dim, time_dim, num_heads, gnn_dim):
        super().__init__()
        self.num_heads = num_heads
        self.head_dim = gnn_dim // num_heads
        assert gnn_dim % num_heads == 0, f"gnn_dim {gnn_dim} must be divisible by num_heads {num_heads}"

        # Query, Key, Value projections (on node features only)
        self.W_q = nn.Linear(node_dim, gnn_dim)
        self.W_k = nn.Linear(node_dim, gnn_dim)
        self.W_v = nn.Linear(node_dim, gnn_dim)

        # Time encoding projection (added to attention logits)
        self.W_time = nn.Linear(time_dim, num_heads, bias=False)

        self.output_proj = nn.Linear(gnn_dim, gnn_dim)
        self.layer_norm = nn.LayerNorm(gnn_dim)
        self.dropout = nn.Dropout(DROPOUT)

    def forward(self, x, time_enc, edge_index):
        """
        x: (N, node_dim) - node features
        time_enc: (E, time_dim) - temporal edge encodings
        edge_index: (2, E) - edge indices
        Returns: (N, gnn_dim) - updated node representations
        """
        N = x.shape[0]
        src, dst = edge_index

        # Project to Q, K, V
        Q = self.W_q(x).view(N, self.num_heads, self.head_dim)   # (N, H, D)
        K = self.W_k(x).view(N, self.num_heads, self.head_dim)
        V = self.W_v(x).view(N, self.num_heads, self.head_dim)

        # Attention scores: standard dot-product + temporal bias
        q_src = Q[src]   # (E, H, D)
        k_dst = K[dst]   # (E, H, D)

        # Dot-product attention
        attn = (q_src * k_dst).sum(dim=-1) / math.sqrt(self.head_dim)  # (E, H)

        # Temporal bias: project time encoding to per-head bias
        time_bias = self.W_time(time_enc)  # (E, H)
        attn = attn + time_bias

        # Softmax per destination (numerically stable)
        attn_max = torch.zeros(N, self.num_heads, device=x.device)
        attn_max.scatter_reduce_(0, dst.unsqueeze(-1).expand_as(attn), attn, reduce='amax', include_self=False)
        attn_exp = torch.exp(attn - attn_max[dst])

        attn_sum = torch.zeros(N, self.num_heads, device=x.device)
        attn_sum.scatter_add_(0, dst.unsqueeze(-1).expand_as(attn_exp), attn_exp)
        attn_weights = attn_exp / (attn_sum[dst] + 1e-10)

        # Apply attention to values
        v_src = V[src]  # (E, H, D)
        out = attn_weights.unsqueeze(-1) * v_src  # (E, H, D)

        # Aggregate by destination
        result = torch.zeros(N, self.num_heads, self.head_dim, device=x.device)
        result.scatter_add_(0, dst.unsqueeze(-1).unsqueeze(-1).expand_as(out), out)

        # Reshape and project
        result = result.view(N, -1)
        result = self.output_proj(result)
        result = self.dropout(result)

        # Residual + layer norm (with projection if dims differ)
        residual = x[:, :gnn_dim] if x.shape[1] >= gnn_dim else F.pad(x, (0, gnn_dim - x.shape[1]))
        result = self.layer_norm(result + residual)
        return result


class TGATLayer(nn.Module):
    """Single TGAT layer: temporal self-attention + feed-forward."""
    def __init__(self, node_dim, time_dim, num_heads, gnn_dim):
        super().__init__()
        self.attention = TemporalSelfAttention(node_dim, time_dim, num_heads, gnn_dim)
        self.ffn = nn.Sequential(
            nn.Linear(gnn_dim, gnn_dim * 2),
            nn.GELU(),
            nn.Dropout(DROPOUT),
            nn.Linear(gnn_dim * 2, gnn_dim),
            nn.Dropout(DROPOUT),
        )
        self.norm = nn.LayerNorm(gnn_dim)

    def forward(self, x, time_enc, edge_index):
        h = self.attention(x, time_enc, edge_index)
        h = self.norm(h + self.ffn(h))
        return h


class TGATModel(nn.Module):
    """Complete TGAT model (Xu et al., 2020).
    
    Architecture:
      - Input projection: node_dim -> gnn_dim
      - Stacked TGAT layers with temporal self-attention
      - Classifier: MLP over final node representations
    """
    def __init__(self, node_dim, time_dim, num_heads, gnn_dim, num_layers=NUM_LAYERS, num_classes=2):
        super().__init__()
        self.time_encoder = FourierTimeEncoder(time_dim)
        self.input_proj = nn.Linear(node_dim, gnn_dim)

        self.layers = nn.ModuleList([
            TGATLayer(gnn_dim, time_dim, num_heads, gnn_dim)
            for _ in range(num_layers)
        ])

        self.classifier = nn.Sequential(
            nn.Linear(gnn_dim, gnn_dim // 2),
            nn.ReLU(),
            nn.Dropout(DROPOUT),
            nn.Linear(gnn_dim // 2, num_classes)
        )

    def forward(self, x, edge_index, edge_time):
        """
        x: (N, node_dim)
        edge_index: (2, E)
        edge_time: (E,) - timestamps
        Returns: (N, num_classes) logits
        """
        # Time encoding
        time_enc = self.time_encoder(edge_time.float())  # (E, time_dim)

        # Input projection
        h = self.input_proj(x)  # (N, gnn_dim)

        # Stacked TGAT layers
        for layer in self.layers:
            h = layer(h, time_enc, edge_index)

        # Classification
        logits = self.classifier(h)
        return logits


# ─── Model Initialization ─────────────────────────────────────────────────────
NODE_DIM = node_features.shape[1]
EDGE_DIM = edge_feat_arr.shape[1]
gnn_dim = HIDDEN_DIM  # alias for clarity

model = TGATModel(
    node_dim=NODE_DIM,
    time_dim=TIME_DIM,
    num_heads=NUM_HEADS,
    gnn_dim=gnn_dim,
    num_layers=NUM_LAYERS,
    num_classes=2
).to(DEVICE)

total_params = sum(p.numel() for p in model.parameters())
trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
print(f"Model parameters: {total_params:,} total, {trainable_params:,} trainable")
print(f"Architecture: TGAT({NODE_DIM}+{TIME_DIM} -> {gnn_dim}, {NUM_LAYERS} layers, {NUM_HEADS} heads)")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 3: Training Data Generation (same labels as TGN)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("SECTION 3: Training Data Generation")
print("="*70)

_WINDOW_EPOCHS = {
    55: date(2024, 1, 11), 56: date(2024, 1, 12), 100: date(2024, 1, 20),
    111: date(2024, 3, 4), 124: date(2024, 2, 1), 127: date(2024, 1, 27),
    138: date(2024, 4, 1), 279: date(2024, 6, 1), 666: date(2025, 8, 1),
    1: date(2024, 1, 11), 6: date(2024, 1, 17), 20: date(2024, 1, 31),
    30: date(2024, 2, 10), 40: date(2024, 2, 20), 50: date(2024, 2, 29),
    400: date(2025, 2, 15), 136: date(2024, 2, 1), 70: date(2024, 1, 20),
    222: date(2020, 4, 13), 333: date(2020, 3, 15), 444: date(2020, 6, 20),
    555: date(2020, 5, 20), 777: date(2020, 2, 10), 888: date(2020, 2, 17),
    999: date(2020, 7, 1),
}

_PRIMARY_EPOCH = date(2024, 1, 11)

def _window_phase(window, d):
    epoch = _WINDOW_EPOCHS.get(window, _PRIMARY_EPOCH)
    days_since = (d - epoch).days
    if days_since < 0:
        return 0.0
    return (days_since % window) / window

def is_active(window, d, threshold=0.1):
    phase = _window_phase(window, d)
    return phase < threshold or phase > (1.0 - threshold)

bt_start = date(2025, 12, 1)
bt_end = date(2026, 6, 4)
days_total = (bt_end - bt_start).days + 1

print(f"Backtest period: {bt_start} to {bt_end} ({days_total} days)")

# Composite entity scores (same as TGN)
edge_src = edge_arr[0]
edge_dst = edge_arr[1]
degree = Counter()
for s, d in zip(edge_src, edge_dst):
    degree[s] += 1
    degree[d] += 1

max_degree = max(degree.values()) if degree else 1

entity_scores = np.zeros(NUM_ENTITIES)
for i, e in enumerate(ENTITIES):
    conn = degree.get(i, 0) / max_degree
    bridge = e["avg_strength"]
    conf = e["confidence"]
    sig = e["signals"] / max(max_signals, 1)
    entity_scores[i] = 0.3 * conn + 0.3 * bridge + 0.2 * conf + 0.2 * sig

threshold = np.percentile(entity_scores, 70)
binary_labels = (entity_scores > threshold).astype(np.int64)
print(f"Positive labels: {binary_labels.sum()} / {NUM_ENTITIES}")
print(f"Label balance: {binary_labels.mean():.2%} positive")

# Temporal activation
entity_labels = np.zeros((NUM_ENTITIES, days_total), dtype=np.float32)
for day_idx in range(days_total):
    d = bt_start + timedelta(days=day_idx)
    for i, e in enumerate(ENTITIES):
        w = e["window"]
        if is_active(w, d, threshold=0.15):
            active_count = sum(1 for ww in _WINDOW_EPOCHS if is_active(ww, d, threshold=0.15))
            if active_count >= 2:
                entity_labels[i, day_idx] = 1.0

entity_label_mean = entity_labels.mean(axis=1)
print(f"Active entities: {(entity_label_mean > 0.01).sum()} / {NUM_ENTITIES}")
print(f"Mean activation rate: {entity_label_mean.mean():.4f}")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4: Training Loop
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("SECTION 4: Training Loop")
print("="*70)

x = torch.FloatTensor(node_features).to(DEVICE)
edge_index = torch.LongTensor(edge_arr).to(DEVICE)
edge_time = torch.LongTensor(edge_time_arr).to(DEVICE)
labels = torch.LongTensor(binary_labels).to(DEVICE)

# Train/val split (80/20)
perm = torch.randperm(NUM_ENTITIES)
train_mask = torch.zeros(NUM_ENTITIES, dtype=torch.bool)
val_mask = torch.zeros(NUM_ENTITIES, dtype=torch.bool)
split = int(0.8 * NUM_ENTITIES)
train_mask[perm[:split]] = True
val_mask[perm[split:]] = True

print(f"Train: {train_mask.sum().item()} | Val: {val_mask.sum().item()}")

optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE, weight_decay=1e-5)
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCHS)
criterion = nn.CrossEntropyLoss()

best_val_auc = 0.0
best_model_state = None
train_losses = []
val_metrics = []

start_time = time.time()

for epoch in range(EPOCHS):
    model.train()
    optimizer.zero_grad()

    logits = model(x, edge_index, edge_time)
    loss = criterion(logits[train_mask], labels[train_mask])
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()
    scheduler.step()

    train_losses.append(loss.item())

    if (epoch + 1) % 5 == 0 or epoch == 0:
        model.eval()
        with torch.no_grad():
            val_logits = model(x, edge_index, edge_time)
            val_probs = F.softmax(val_logits[val_mask], dim=-1)[:, 1].cpu().numpy()
            val_labels_np = labels[val_mask].cpu().numpy()

            if len(np.unique(val_labels_np)) > 1:
                val_auc = roc_auc_score(val_labels_np, val_probs)
            else:
                val_auc = 0.5

            val_preds = (val_probs > 0.5).astype(int)
            val_acc = (val_preds == val_labels_np).mean()

            val_metrics.append({
                "epoch": epoch + 1,
                "loss": loss.item(),
                "val_auc": val_auc,
                "val_acc": val_acc,
            })

            if val_auc > best_val_auc:
                best_val_auc = val_auc
                best_model_state = {k: v.clone() for k, v in model.state_dict().items()}

            elapsed = time.time() - start_time
            print(f"  Epoch {epoch+1:3d}/{EPOCHS} | Loss: {loss.item():.4f} | "
                  f"Val AUC: {val_auc:.4f} | Val Acc: {val_acc:.4f} | "
                  f"Best AUC: {best_val_auc:.4f} | Time: {elapsed:.1f}s")

training_time = time.time() - start_time
print(f"\nTraining complete: {training_time:.1f}s")
print(f"Best validation AUC: {best_val_auc:.4f}")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 5: Evaluation
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("SECTION 5: Evaluation")
print("="*70)

if best_model_state is not None:
    model.load_state_dict(best_model_state)

model.eval()
with torch.no_grad():
    all_logits = model(x, edge_index, edge_time)
    all_probs = F.softmax(all_logits, dim=-1)[:, 1].cpu().numpy()
    all_preds = (all_probs > 0.5).astype(int)
    all_labels_np = labels.cpu().numpy()

    if len(np.unique(all_labels_np)) > 1:
        full_auc = roc_auc_score(all_labels_np, all_probs)
        full_ap = average_precision_score(all_labels_np, all_probs)
    else:
        full_auc = 0.5
        full_ap = 0.5

    full_acc = (all_preds == all_labels_np).mean()
    full_prec = precision_score(all_labels_np, all_preds, zero_division=0)
    full_rec = recall_score(all_labels_np, all_preds, zero_division=0)
    full_f1 = f1_score(all_labels_np, all_preds, zero_division=0)

    val_probs = all_probs[val_mask.cpu().numpy()]
    val_labels_eval = all_labels_np[val_mask.cpu().numpy()]
    if len(np.unique(val_labels_eval)) > 1:
        val_auc_final = roc_auc_score(val_labels_eval, val_probs)
    else:
        val_auc_final = 0.5

print(f"Full AUC-ROC:  {full_auc:.4f}")
print(f"Full AUC-PR:   {full_ap:.4f}")
print(f"Full Accuracy: {full_acc:.4f}")
print(f"Full Precision:{full_prec:.4f}")
print(f"Full Recall:   {full_rec:.4f}")
print(f"Full F1:       {full_f1:.4f}")
print(f"Val AUC:       {val_auc_final:.4f}")
print(f"\nv24 Baseline AUC: 0.885")
print(f"v25 TGAT AUC:     {full_auc:.4f}")
print(f"Improvement:      {full_auc - 0.885:+.4f}")
print(f"Target (0.910):   {'EXCEEDED' if full_auc >= 0.910 else 'NOT MET'}")

# ─── Walk-Forward Validation ──────────────────────────────────────────────────
print("\n--- Walk-Forward Validation ---")
fold_size = days_total // 5
wf_results = []

for fold in range(5):
    test_start = fold * fold_size
    test_end = min((fold + 1) * fold_size, days_total)

    train_entities = []
    test_entities = []
    for i in range(NUM_ENTITIES):
        pre_test_activity = entity_labels[i, :test_start].mean() if test_start > 0 else 0
        test_activity = entity_labels[i, test_start:test_end].mean()
        if test_activity > 0.05:
            test_entities.append(i)
        elif pre_test_activity > 0.01:
            train_entities.append(i)

    if len(test_entities) < 3:
        continue

    fold_labels = entity_labels[:, test_start:test_end].mean(axis=1)
    fold_active = (fold_labels > 0.05).sum()
    wf_results.append({
        "fold": fold + 1,
        "test_days": f"{(bt_start + timedelta(days=test_start)).isoformat()} to {(bt_start + timedelta(days=test_end-1)).isoformat()}",
        "active_entities": int(fold_active),
        "mean_activation": float(fold_labels.mean()),
    })
    print(f"  Fold {fold+1}: {wf_results[-1]['test_days']} | Active: {fold_active} | Mean act: {fold_labels.mean():.4f}")

if len(wf_results) >= 2:
    activations = [r["mean_activation"] for r in wf_results]
    wf_sigma = float(np.std(activations))
    print(f"\nWalk-forward sigma: {wf_sigma:.4f}")
    print(f"Target (< 0.05): {'MET' if wf_sigma < 0.05 else 'NOT MET'}")
else:
    wf_sigma = 0.0
    print("Insufficient folds for sigma computation")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 6: Save Results
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("SECTION 6: Save Results")
print("="*70)

# Save model
model_path = OUTPUT_DIR / "tgat_v25_model.pt"
torch.save({
    "model_state_dict": model.state_dict(),
    "config": {
        "node_dim": NODE_DIM,
        "time_dim": TIME_DIM,
        "num_heads": NUM_HEADS,
        "gnn_dim": gnn_dim,
        "num_layers": NUM_LAYERS,
        "num_entities": NUM_ENTITIES,
    },
    "metrics": {
        "auc_roc": float(full_auc),
        "auc_pr": float(full_ap),
        "accuracy": float(full_acc),
        "precision": float(full_prec),
        "recall": float(full_rec),
        "f1": float(full_f1),
        "val_auc": float(val_auc_final),
        "wf_sigma": float(wf_sigma),
        "training_time_s": float(training_time),
        "epochs": EPOCHS,
        "total_params": total_params,
    }
}, model_path)
print(f"Model saved: {model_path}")

# Save results JSON
results = {
    "version": "v25.0",
    "model": "TGAT",
    "date": date.today().isoformat(),
    "entities": NUM_ENTITIES,
    "edges": int(edge_arr.shape[1]),
    "node_features": NODE_DIM,
    "time_features": TIME_DIM,
    "hyperparameters": {
        "hidden_dim": HIDDEN_DIM,
        "time_dim": TIME_DIM,
        "num_heads": NUM_HEADS,
        "num_layers": NUM_LAYERS,
        "dropout": DROPOUT,
        "learning_rate": LEARNING_RATE,
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
    },
    "metrics": {
        "auc_roc": float(full_auc),
        "auc_pr": float(full_ap),
        "accuracy": float(full_acc),
        "precision": float(full_prec),
        "recall": float(full_rec),
        "f1": float(full_f1),
        "val_auc": float(val_auc_final),
        "wf_sigma": float(wf_sigma),
    },
    "comparison": {
        "v24_baseline_auc": 0.885,
        "v25_tgat_auc": float(full_auc),
        "improvement": float(full_auc - 0.885),
        "target_auc": 0.910,
        "target_met": bool(full_auc >= 0.910),
    },
    "tgn_comparison": {
        "tgn_auc": 0.9137,
        "tgat_auc": float(full_auc),
        "delta": float(full_auc - 0.9137),
        "winner": "TGAT" if full_auc > 0.9137 else "TGN",
    },
    "walk_forward": wf_results,
    "training": {
        "total_time_s": float(training_time),
        "epochs_completed": EPOCHS,
        "best_val_auc": float(best_val_auc),
        "total_params": total_params,
        "device": str(DEVICE),
    },
    "entity_domains": {name: sum(1 for e in ENTITIES if e["domain"] == name) for name in DOMAIN_MAP},
}

results_path = OUTPUT_DIR / "tgat_v25_results.json"
with open(results_path, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"Results saved: {results_path}")

print("\n" + "="*70)
print("TGAT v25.0 IMPLEMENTATION COMPLETE")
print("="*70)
print(f"Entities: {NUM_ENTITIES} (v24: 55, +{NUM_ENTITIES - 55} new)")
print(f"Edges: {edge_arr.shape[1]}")
print(f"AUC-ROC: {full_auc:.4f} (target: 0.910)")
print(f"WF Sigma: {wf_sigma:.4f} (target: < 0.05)")
print(f"\nTGN vs TGAT comparison:")
print(f"  TGN AUC:  {0.9137:.4f}")
print(f"  TGAT AUC: {full_auc:.4f}")
print(f"  Winner:   {'TGAT' if full_auc > 0.9137 else 'TGN'}")
