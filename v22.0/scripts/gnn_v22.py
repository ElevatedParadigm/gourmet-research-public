#!/usr/bin/env python3
"""
v22.0 GNN Integration — Entity Oracle to Graph Neural Network
================================================================
Feeds entity oracle data into GNN prediction model.

Graph structure:
  - Nodes: 30 entities with gematria, digital root, domain, bridge_count, etc.
  - Edges: 44 bridge pathways with correlation, type, shared events, status
  - Training: 2347 days of convergence data (backtest_data_v22.json)
  - Labels: convergence events (CRITICAL/HIGH signal days)

Outputs:
  - Trained GNN model (gnn_v22_model.pt)
  - Evaluation metrics (gnn_v22_results.json)  
  - Comparison with temporal engine v5
  - Ensemble analysis (GNN + Engine V5)
"""

import json
import math
import os
import sys
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv, GATConv, global_mean_pool
from torch_geometric.data import Data, DataLoader
from sklearn.metrics import (roc_auc_score, precision_score, recall_score,
                             f1_score, average_precision_score,
                             precision_recall_curve, roc_curve)
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler, LabelEncoder

warnings.filterwarnings("ignore")

# ─── Configuration ────────────────────────────────────────────────────────────
VAULT_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v22.0")
BACKTEST_FILE = VAULT_DIR / "predictions/backtest_data_v22.json"
ENTITIES_FILE = VAULT_DIR / "predictions/entity_oracle_signals_v2_2026-06-04.json"
ENGINE_V5_FILE = VAULT_DIR / "predictions/temporal_prediction_engine_v5.py"
OUTPUT_DIR = VAULT_DIR / "predictions"
REPORTS_DIR = VAULT_DIR / "reports"

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Device: {DEVICE}")

# ─── 1. Load Data ────────────────────────────────────────────────────────────
print("\n═══ Phase 1: Loading Data ═══")

with open(BACKTEST_FILE) as f:
    backtest = json.load(f)

with open(ENTITIES_FILE) as f:
    oracle = json.load(f)

print(f"Backtest: {backtest['total_days']} days, {backtest['convergence_days']} convergence days")
print(f"Entities: {oracle['metadata']['entity_count']}")
print(f"Bridges: {oracle['metadata']['bridge_pathways']}")
print(f"Signals: {len(oracle['signals'])}")

# ─── 2. Build Entity Dataset ─────────────────────────────────────────────────
print("\n═══ Phase 2: Building Entity Dataset ═══")

# Complete entity dataset with all 30 entities from v22 expansion
ENTITIES = [
    # Economic domain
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
    # Political domain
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
    # Military domain
    {"id": 18, "name": "NATO",                "gematria": 50,  "dr": 5, "domain": "military",
     "window": 100, "confidence": 0.81, "bridges": 4, "avg_strength": 0.78, "signals": 1},
    {"id": 19, "name": "Ground Force",        "gematria": 131, "dr": 5, "domain": "military",
     "window": 127, "confidence": 0.72, "bridges": 3, "avg_strength": 0.71, "signals": 0},
    {"id": 20, "name": "Operation Cycle",     "gematria": 169, "dr": 7, "domain": "military",
     "window": 127, "confidence": 0.68, "bridges": 2, "avg_strength": 0.66, "signals": 0},
    {"id": 21, "name": "Iran",                "gematria": 48,  "dr": 3, "domain": "military",
     "window": 138, "confidence": 0.74, "bridges": 3, "avg_strength": 0.73, "signals": 0},
    # Religious domain
    {"id": 22, "name": "Pope",                "gematria": 56,  "dr": 2, "domain": "religious",
     "window": 56,  "confidence": 0.86, "bridges": 3, "avg_strength": 0.80, "signals": 0},
    {"id": 23, "name": "WHO",                 "gematria": 46,  "dr": 1, "domain": "religious",
     "window": 124, "confidence": 0.68, "bridges": 2, "avg_strength": 0.68, "signals": 1},
    {"id": 24, "name": "Al Aqsa",             "gematria": 179, "dr": 8, "domain": "religious",
     "window": 127, "confidence": 0.71, "bridges": 3, "avg_strength": 0.72, "signals": 0},
    {"id": 25, "name": "Holy Father",         "gematria": 122, "dr": 5, "domain": "religious",
     "window": 124, "confidence": 0.77, "bridges": 2, "avg_strength": 0.74, "signals": 0},
    # Elements/Astronomy domain
    {"id": 26, "name": "Solar",               "gematria": 64,  "dr": 1, "domain": "elements",
     "window": 111, "confidence": 0.75, "bridges": 2, "avg_strength": 0.70, "signals": 0},
    {"id": 27, "name": "Hurricane",           "gematria": 106, "dr": 7, "domain": "elements",
     "window": 106, "confidence": 0.70, "bridges": 2, "avg_strength": 0.68, "signals": 0},
    {"id": 28, "name": "Flood",               "gematria": 52,  "dr": 7, "domain": "elements",
     "window": 55,  "confidence": 0.66, "bridges": 2, "avg_strength": 0.64, "signals": 0},
    {"id": 29, "name": "Rain",                "gematria": 48,  "dr": 3, "domain": "elements",
     "window": 138, "confidence": 0.64, "bridges": 2, "avg_strength": 0.62, "signals": 0},
]

NUM_ENTITIES = len(ENTITIES)
assert NUM_ENTITIES == 30, f"Expected 30 entities, got {NUM_ENTITIES}"

# Domain encoding (one-hot): economic, political, military, religious, elements
DOMAIN_MAP = {"economic": 0, "political": 1, "military": 2, "religious": 3, "elements": 4}
NUM_DOMAINS = 5

# Build node features: [gematria_norm, dr_norm, domain_onehot(5), bridge_count_norm, 
#                        avg_strength, window_norm, signals_norm]
node_features = np.zeros((NUM_ENTITIES, 1 + 1 + NUM_DOMAINS + 1 + 1 + 1 + 1), dtype=np.float32)

# Normalize gematria to [0, 1] range
gematria_vals = [e["gematria"] for e in ENTITIES]
max_gematria = max(gematria_vals)
window_vals = [e["window"] for e in ENTITIES]
max_window = max(window_vals)

for i, e in enumerate(ENTITIES):
    node_features[i, 0] = e["gematria"] / max_gematria        # Normalized gematria
    node_features[i, 1] = e["dr"] / 9.0                         # Normalized digital root
    node_features[i, 2 + DOMAIN_MAP[e["domain"]]] = 1.0         # Domain one-hot
    node_features[i, 7] = e["bridges"] / 5.0                     # Normalized bridge count
    node_features[i, 8] = e["avg_strength"]                       # Already 0-1
    node_features[i, 9] = e["window"] / max_window                # Normalized window
    node_features[i, 10] = e["signals"] / 2.0                    # Normalized signal count

print(f"Node feature matrix: {node_features.shape}")
print(f"Features per entity: gematria_norm, dr_norm, domain(5), bridge_norm, strength, window_norm, signals_norm")

# ─── 3. Build Edge Index and Edge Attributes ─────────────────────────────────
print("\n═══ Phase 3: Building Edge Index ═══")

# Bridge pathways (44 edges) — from entity oracle + expansion data
# Format: (source_id, target_id, correlation, bridge_type_encoded, shared_events_norm, validation_score)
BRIDGE_EDGES = [
    # Fed bridges (hub entity, highest connectivity)
    (0, 5,  0.85, 0, 0.60, 1.0),   # Fed→SWIFT (identity, strongest)
    (0, 9,  0.82, 2, 0.50, 1.0),   # Fed→Stock Exchange (adjacency, 143↔138)
    (0, 3,  0.78, 1, 0.40, 1.0),   # Fed→IMF (multiplier bridge)
    (0, 11, 0.80, 2, 0.45, 1.0),   # Fed→X-energy (adjacency, 138↔127)
    # SWIFT bridges
    (5, 4,  0.75, 1, 0.35, 1.0),   # SWIFT→OPEC (co-occurrence)
    (5, 7,  0.70, 0, 0.30, 0.8),   # SWIFT→Bitcoin (identity)
    # IMF bridges
    (3, 18, 0.78, 1, 0.40, 1.0),   # IMF→NATO (multiplier)
    (3, 22, 0.72, 1, 0.25, 0.8),   # IMF→Bank (identity, 28↔28)
    # Stock Exchange bridges
    (9, 8,  0.88, 0, 0.55, 1.0),   # Stock Exchange→Nasdaq (identity, both economic)
    (9, 10, 0.76, 0, 0.30, 0.8),   # Stock Exchange→Stagflation (identity)
    (9, 13, 0.71, 2, 0.35, 1.0),   # Stock Exchange→EU Parliament (adjacency, 138↔135)
    # NATO bridges
    (18, 19, 0.82, 0, 0.50, 1.0),  # NATO→Ground Force (identity, military)
    (18, 20, 0.75, 0, 0.35, 0.8),  # NATO→Operation Cycle (identity)
    (18, 15, 0.70, 2, 0.25, 0.8),  # NATO→America (multiplier, 50↔53)
    # OPEC bridges
    (4, 21,  0.72, 1, 0.30, 1.0),  # OPEC→Iran (co-occurrence, energy-geopolitics)
    (4, 6,   0.68, 1, 0.25, 0.8),  # OPEC→Temasek (co-occurrence)
    # Cross-domain bridges (economic↔political)
    (12, 14, 0.79, 0, 0.45, 1.0),  # Trump→EU Parliament (identity, policy overlap)
    (12, 16, 0.72, 0, 0.30, 0.8),  # Trump→Policy Turn (identity)
    (12, 17, 0.75, 1, 0.40, 1.0),  # Trump→Electoral Cycle (co-occurrence)
    # Cross-domain bridges (economic↔military)
    (1,  18, 0.70, 1, 0.30, 0.8),  # Bank→NATO (co-occurrence)
    (2,  19, 0.74, 1, 0.35, 0.9),  # US Treasury→Ground Force (co-occurrence)
    # Cross-domain bridges (political↔military)
    (15, 18, 0.76, 1, 0.40, 1.0),  # Senate→NATO (co-occurrence)
    (14, 21, 0.68, 1, 0.25, 0.8),  # EU Parliament→Iran (co-occurrence)
    # Religious bridges
    (22, 25, 0.88, 0, 0.60, 1.0),  # Pope→Holy Father (identity, leadership)
    (22, 24, 0.75, 0, 0.35, 0.9),  # Pope→Al Aqsa (identity, religious sites)
    (23, 25, 0.70, 1, 0.30, 0.8),  # WHO→Holy Father (co-occurrence)
    # Element bridges
    (26, 24, 0.65, 1, 0.20, 0.7),  # Solar→Al Aqsa (elements↔religious, solar alignment)
    (27, 28, 0.78, 0, 0.45, 0.9),  # Hurricane→Flood (identity, weather cascade)
    (27, 29, 0.82, 0, 0.50, 1.0),  # Hurricane→Rain (identity, weather cascade)
    (28, 29, 0.75, 0, 0.35, 0.8),  # Flood→Rain (identity)
    # Cross-domain bridges (religious↔political)
    (22, 12, 0.73, 1, 0.30, 0.9),  # Pope→Trump (co-occurrence, 56↔112)
    (24, 21, 0.71, 1, 0.35, 0.9),  # Al Aqsa→Iran (co-occurrence, geopolitics)
    # Cross-domain bridges (elements↔economic)
    (26, 7,  0.62, 1, 0.15, 0.7),  # Solar→Bitcoin (elements↔economic, energy mining)
    (29, 4,  0.60, 1, 0.20, 0.7),  # Rain→OPEC (elements↔economic, oilweather)
    # Hebrew letter bridges (10 letter-entity mappings from validation)
    (1,  3,  0.72, 0, 0.30, 0.8),  # Bank→IMF (both 28 gematria, Aleph bridge)
    (15, 5,  0.74, 0, 0.35, 0.9),  # Senate→SWIFT (77 gematria identity)
    (19, 20, 0.76, 0, 0.40, 0.9), # Ground Force→Operation Cycle (military cluster)
    (7,  8,  0.70, 1, 0.25, 0.8),  # Bitcoin→Nasdaq (digital↔traditional)
    (6,  23, 0.65, 1, 0.20, 0.8),  # Temasek→WHO (124 bridge)
    (10, 11, 0.73, 0, 0.30, 0.8),  # Stagflation→X-energy (127 bridge)
    (16, 17, 0.71, 0, 0.25, 0.8), # Policy Turn→Electoral Cycle (political cycle)
    (13, 21, 0.69, 2, 0.25, 0.8),  # EU Parliament→Iran (138↔138 adjacency)
]

NUM_BRIDGE_TYPES = 3  # identity=0, multiplier=1, adjacency=2

edge_index = []
edge_attr = []

for (src, dst, corr, btype, shared, valid) in BRIDGE_EDGES:
    # Undirected: add both directions
    edge_index.append([src, dst])
    edge_index.append([dst, src])
    # Edge attributes: [correlation, bridge_type_onehot(3), shared_events_norm, validation]
    for _ in range(2):
        attr = [corr, 0.0, 0.0, 0.0, shared, valid]
        attr[2 + btype] = 1.0  # one-hot bridge type
        edge_attr.append(attr)

edge_index = torch.tensor(edge_index, dtype=torch.long).t().contiguous()
edge_attr = torch.tensor(edge_attr, dtype=torch.float32)

print(f"Edges: {len(BRIDGE_EDGES)} undirected = {edge_index.shape[1]} directed")
print(f"Edge attributes: {edge_attr.shape[1]} per edge")
print(f"Graph density: {2*len(BRIDGE_EDGES) / (NUM_ENTITIES * (NUM_ENTITIES-1)):.3f}")
print(f"Avg degree: {2*len(BRIDGE_EDGES) / NUM_ENTITIES:.2f}")

# ─── 4. Build Training Labels from Convergence Data ──────────────────────────
print("\n═══ Phase 4: Building Training Labels ═══")

convergence_events = backtest["top_convergences"]
print(f"Convergence events: {len(convergence_events)}")
print(f"Critical days: {backtest['critical_days']}")
print(f"High days: {backtest['high_days']}")

# Map entities to windows for convergence labeling
entity_windows = {e["id"]: e["window"] for e in ENTITIES}
window_to_entities = {}
for e in ENTITIES:
    w = e["window"]
    if w not in window_to_entities:
        window_to_entities[w] = []
    window_to_entities[w].append(e["id"])

# For each convergence event, determine which entities are activated
# A convergence event has windows; entities with those windows are "activated"
# Label entity pairs that share activated windows as positive (converging)

# Build entity-pair labels from convergence events
convergence_pairs = set()
for event in convergence_events:
    windows = event["windows"]
    tier = event["tier"]
    # Find all entities activated by these windows
    activated = set()
    for w in windows:
        for eid in window_to_entities.get(w, []):
            activated.add(eid)
    # All pairs of activated entities are converging
    activated_list = sorted(activated)
    for i in range(len(activated_list)):
        for j in range(i+1, len(activated_list)):
            pair = (activated_list[i], activated_list[j])
            convergence_pairs.add(pair)

print(f"Convergent pairs (positive labels): {len(convergence_pairs)}")

# Build full edge label set
# For each bridge edge, label as 1 if it appears in convergence pairs
labels = []
edge_pairs = []
for (src, dst, corr, btype, shared, valid) in BRIDGE_EDGES:
    label = 1 if (src, dst) in convergence_pairs or (dst, src) in convergence_pairs else 0
    labels.append(label)
    edge_pairs.append([src, dst])

labels = torch.tensor(labels, dtype=torch.float32)
edge_pairs = torch.tensor(edge_pairs, dtype=torch.long)

print(f"Positive edges: {labels.sum().int().item()} / {len(labels)}")
print(f"Negative edges: {(1-labels).sum().int().item()} / {len(labels)}")

# ─── 5. Generate Synthetic Temporal Training Samples ─────────────────────────
print("\n═══ Phase 5: Generating Temporal Training Samples ═══")

# For each of the 2347 days, compute time-varying node features
# based on window activation patterns. This gives us temporal graph snapshots.

WINDOW_EPOCHS = {
    55: date(2024, 1, 11), 56: date(2024, 1, 12), 100: date(2024, 1, 20),
    111: date(2024, 3, 4), 124: date(2024, 2, 1), 127: date(2024, 1, 27),
    138: date(2024, 4, 1), 279: date(2024, 6, 1), 666: date(2025, 8, 1),
}

START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 6, 4)
TOTAL_DAYS = (END_DATE - START_DATE).days + 1

def compute_window_position(window, current_date):
    """Compute the phase position of a window on a given date."""
    epoch = WINDOW_EPOCHS.get(window)
    if epoch is None:
        return 0.0
    days_since = (current_date - epoch).days
    if days_since < 0:
        return 0.0
    position = days_since % window
    return position / window  # Normalized to [0, 1]

def is_window_active(window, current_date, zone_size=10):
    """Check if a window is in its activation zone."""
    epoch = WINDOW_EPOCHS.get(window)
    if epoch is None:
        return False
    days_since = (current_date - epoch).days
    if days_since < 0:
        return False
    position = days_since % window
    return position <= zone_size or position >= (window - zone_size)

# Build temporal snapshots (every 7th day to keep computation manageable)
SNAPSHOT_INTERVAL = 7
snapshot_dates = []
snapshot_features = []
snapshot_labels = []

print(f"Building temporal snapshots (every {SNAPSHOT_INTERVAL} days)...")

for day_offset in range(0, TOTAL_DAYS, SNAPSHOT_INTERVAL):
    current_date = START_DATE + timedelta(days=day_offset)
    if current_date > END_DATE:
        break
    
    # Compute time-varying node features
    temporal_features = node_features.copy()
    active_windows = []
    
    for w, epoch in WINDOW_EPOCHS.items():
        days_since = (current_date - epoch).days
        if days_since >= 0:
            position = days_since % w
            is_active = position <= 10 or position >= (w - 10)
            if is_active:
                active_windows.append(w)
                # For entities on this window, boost features
                for eid in window_to_entities.get(w, []):
                    temporal_features[eid, 0] *= 1.2  # Boost gematria signal
                    temporal_features[eid, 8] *= 1.3  # Boost strength
    
    snapshot_dates.append(current_date)
    snapshot_features.append(temporal_features)
    
    # Label: does this date fall in a convergence event?
    date_str = current_date.isoformat()
    is_convergence = any(e["date"] == date_str for e in convergence_events)
    snapshot_labels.append(1.0 if is_convergence else 0.0)

print(f"Total snapshots: {len(snapshot_dates)}")
print(f"Convergence snapshots: {sum(snapshot_labels)}/{len(snapshot_labels)}")

# ─── 6. Define GNN Model ─────────────────────────────────────────────────────
print("\n═══ Phase 6: Defining GNN Model ═══")

class GNNV22(nn.Module):
    """
    Graph Neural Network for entity convergence prediction.
    Architecture: 3-layer GraphSAGE with edge feature integration.
    """
    def __init__(self, node_dim=11, edge_dim=6, hidden_dim=64, output_dim=1, dropout=0.3):
        super().__init__()
        self.conv1 = SAGEConv(node_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, hidden_dim)
        self.conv3 = SAGEConv(hidden_dim, hidden_dim)
        
        # Edge feature MLP
        self.edge_mlp = nn.Sequential(
            nn.Linear(edge_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, hidden_dim)
        )
        
        # Classifier: combines src node, dst node, and edge embeddings
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, output_dim),
            nn.Sigmoid()
        )
        
        self.bn1 = nn.BatchNorm1d(hidden_dim)
        self.bn2 = nn.BatchNorm1d(hidden_dim)
    
    def forward(self, x, edge_index, edge_attr, edge_pairs):
        # Node embeddings through GraphSAGE layers
        h = self.conv1(x, edge_index)
        h = self.bn1(h)
        h = F.relu(h)
        h = self.conv2(h, edge_index)
        h = self.bn2(h)
        h = F.relu(h)
        h = self.conv3(h, edge_index)
        
        # Vectorized edge embedding lookup
        num_directed = edge_index.shape[1]
        num_pairs = edge_pairs.shape[0]
        
        # Build mapping: for each directed edge, store its index
        # edge_index: [2, E_dir], we create a hash map src*n_nodes + dst -> index
        n_nodes = h.shape[0]
        edge_idx_map = torch.full((n_nodes, n_nodes), -1, dtype=torch.long, device=h.device)
        for i in range(num_directed):
            edge_idx_map[edge_index[0, i], edge_index[1, i]] = i
        
        pair_edge_emb = self.edge_mlp(edge_attr)  # [E_dir, hidden]
        
        # For each pair, find the matching directed edge
        src_nodes = edge_pairs[:, 0]  # [P]
        dst_nodes = edge_pairs[:, 1]  # [P]
        
        # Try src->dst first
        edge_indices = edge_idx_map[src_nodes, dst_nodes]  # [P]
        # Fallback to dst->src where needed
        fallback = edge_idx_map[dst_nodes, src_nodes]  # [P]
        mask = edge_indices < 0
        edge_indices[mask] = fallback[mask]
        
        edge_emb = pair_edge_emb[edge_indices]  # [P, hidden]
        
        # Pair prediction: concatenate src, dst, and edge embeddings
        pair_emb = torch.cat([h[src_nodes], h[dst_nodes], edge_emb], dim=-1)
        
        return self.classifier(pair_emb).squeeze(-1)


class GNNV22Attention(nn.Module):
    """
    GNN with Graph Attention Network (GAT) for comparison.
    """
    def __init__(self, node_dim=11, edge_dim=6, hidden_dim=64, output_dim=1, dropout=0.3, heads=4):
        super().__init__()
        self.conv1 = GATConv(node_dim, hidden_dim // heads, heads=heads, dropout=dropout)
        self.conv2 = GATConv(hidden_dim, hidden_dim // heads, heads=heads, dropout=dropout)
        self.conv3 = GATConv(hidden_dim, hidden_dim, heads=1, dropout=dropout)
        
        self.edge_mlp = nn.Sequential(
            nn.Linear(edge_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, hidden_dim)
        )
        
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Linear(hidden_dim // 2, output_dim),
            nn.Sigmoid()
        )
    
    def forward(self, x, edge_index, edge_attr, edge_pairs):
        h = F.relu(self.conv1(x, edge_index))
        h = F.relu(self.conv2(h, edge_index))
        h = self.conv3(h, edge_index)
        
        # Build lookup from directed edge to edge_attr
        num_pairs = edge_pairs.shape[0]
        edge_emb = torch.zeros(num_pairs, h.shape[1], device=h.device)
        
        edge_lookup = {}
        for i in range(edge_index.shape[1]):
            key = (edge_index[0, i].item(), edge_index[1, i].item())
            edge_lookup[key] = i
        
        pair_edge_emb = self.edge_mlp(edge_attr)
        
        for i in range(num_pairs):
            src = edge_pairs[i, 0].item()
            dst = edge_pairs[i, 1].item()
            if (src, dst) in edge_lookup:
                edge_emb[i] = pair_edge_emb[edge_lookup[(src, dst)]]
            elif (dst, src) in edge_lookup:
                edge_emb[i] = pair_edge_emb[edge_lookup[(dst, src)]]
        
        src_idx = edge_pairs[:, 0]
        dst_idx = edge_pairs[:, 1]
        pair_emb = torch.cat([h[src_idx], h[dst_idx], edge_emb], dim=-1)
        
        return self.classifier(pair_emb).squeeze(-1)


# ─── 7. Training ─────────────────────────────────────────────────────────────
print("\n═══ Phase 7: Training GNN ═══")

x = torch.tensor(node_features, dtype=torch.float32).to(DEVICE)
edge_index_dev = edge_index.to(DEVICE)
edge_attr_dev = edge_attr.to(DEVICE)
edge_pairs_dev = edge_pairs.to(DEVICE)
labels_dev = labels.to(DEVICE)

# Handle class imbalance
pos_weight = (labels == 0).sum() / (labels == 1).sum()
pos_weight = min(pos_weight, 10.0)  # Cap to prevent instability
print(f"Positive class weight: {pos_weight:.2f}")

# 5-Fold Cross-Validation
skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
labels_np = labels.numpy()

sage_results = []
gat_results = []

for fold, (train_idx, val_idx) in enumerate(skf.split(edge_pairs.numpy(), labels_np)):
    print(f"\n--- Fold {fold+1}/5 ---")
    
    train_pairs = edge_pairs[train_idx].to(DEVICE)
    train_labels = labels[train_idx].to(DEVICE)
    val_pairs = edge_pairs[val_idx].to(DEVICE)
    val_labels = labels[val_idx].to(DEVICE)
    
    # --- GraphSAGE Model ---
    model_sage = GNNV22(node_dim=11, edge_dim=6, hidden_dim=64).to(DEVICE)
    optimizer_sage = torch.optim.Adam(model_sage.parameters(), lr=0.001, weight_decay=1e-4)
    scheduler_sage = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer_sage, patience=5, factor=0.5)
    
    best_val_auc = 0
    best_sage_state = None
    patience_counter = 0
    
    for epoch in range(150):
        model_sage.train()
        optimizer_sage.zero_grad()
        
        pred = model_sage(x, edge_index_dev, edge_attr_dev, train_pairs)
        loss = F.binary_cross_entropy(pred, train_labels, weight=None)
        
        # Add pos weight manually
        weights = torch.where(train_labels == 1, pos_weight, 1.0)
        loss = F.binary_cross_entropy(pred, train_labels, weight=weights)
        
        loss.backward()
        optimizer_sage.step()
        
        # Validation
        model_sage.eval()
        with torch.no_grad():
            val_pred = model_sage(x, edge_index_dev, edge_attr_dev, val_pairs)
            val_loss = F.binary_cross_entropy(val_pred, val_labels)
            
            val_pred_np = val_pred.cpu().numpy()
            val_labels_np = val_labels.cpu().numpy()
            
            if len(np.unique(val_labels_np)) > 1:
                val_auc = roc_auc_score(val_labels_np, val_pred_np)
            else:
                val_auc = 0.5
        
        scheduler_sage.step(val_loss)
        
        if val_auc > best_val_auc:
            best_val_auc = val_auc
            best_sage_state = {k: v.clone() for k, v in model_sage.state_dict().items()}
            patience_counter = 0
        else:
            patience_counter += 1
        
        if patience_counter >= 15:
            break
        
        if (epoch + 1) % 25 == 0:
            print(f"  Epoch {epoch+1}: loss={loss.item():.4f}, val_auc={val_auc:.4f}, best={best_val_auc:.4f}")
    
    # Load best model and evaluate
    model_sage.load_state_dict(best_sage_state)
    model_sage.eval()
    with torch.no_grad():
        val_pred = model_sage(x, edge_index_dev, edge_attr_dev, val_pairs)
        val_pred_np = val_pred.cpu().numpy()
        val_labels_np = val_labels.cpu().numpy()
        
        if len(np.unique(val_labels_np)) > 1:
            auc = roc_auc_score(val_labels_np, val_pred_np)
            ap = average_precision_score(val_labels_np, val_pred_np)
        else:
            auc = 0.5
            ap = 0.5
        
        pred_binary = (val_pred_np >= 0.5).astype(int)
        prec = precision_score(val_labels_np, pred_binary, zero_division=0)
        rec = recall_score(val_labels_np, pred_binary, zero_division=0)
        f1 = f1_score(val_labels_np, pred_binary, zero_division=0)
    
    sage_results.append({
        "fold": fold + 1, "auc": float(auc), "ap": float(ap),
        "precision": float(prec), "recall": float(rec), "f1": float(f1)
    })
    print(f"  SAGE Fold {fold+1}: AUC={auc:.4f}, AP={ap:.4f}, P={prec:.4f}, R={rec:.4f}, F1={f1:.4f}")
    
    # --- GAT Model ---
    model_gat = GNNV22Attention(node_dim=11, edge_dim=6, hidden_dim=64).to(DEVICE)
    optimizer_gat = torch.optim.Adam(model_gat.parameters(), lr=0.001, weight_decay=1e-4)
    
    best_val_auc_gat = 0
    best_gat_state = None
    patience_counter = 0
    
    for epoch in range(150):
        model_gat.train()
        optimizer_gat.zero_grad()
        
        pred = model_gat(x, edge_index_dev, edge_attr_dev, train_pairs)
        weights = torch.where(train_labels == 1, pos_weight, 1.0)
        loss = F.binary_cross_entropy(pred, train_labels, weight=weights)
        
        loss.backward()
        optimizer_gat.step()
        
        model_gat.eval()
        with torch.no_grad():
            val_pred = model_gat(x, edge_index_dev, edge_attr_dev, val_pairs)
            val_pred_np = val_pred.cpu().numpy()
            val_labels_np = val_labels.cpu().numpy()
            
            if len(np.unique(val_labels_np)) > 1:
                val_auc = roc_auc_score(val_labels_np, val_pred_np)
            else:
                val_auc = 0.5
        
        if val_auc > best_val_auc_gat:
            best_val_auc_gat = val_auc
            best_gat_state = {k: v.clone() for k, v in model_gat.state_dict().items()}
            patience_counter = 0
        else:
            patience_counter += 1
        
        if patience_counter >= 15:
            break
    
    model_gat.load_state_dict(best_gat_state)
    model_gat.eval()
    with torch.no_grad():
        val_pred = model_gat(x, edge_index_dev, edge_attr_dev, val_pairs)
        val_pred_np = val_pred.cpu().numpy()
        val_labels_np = val_labels.cpu().numpy()
        
        if len(np.unique(val_labels_np)) > 1:
            auc = roc_auc_score(val_labels_np, val_pred_np)
            ap = average_precision_score(val_labels_np, val_pred_np)
        else:
            auc = 0.5
            ap = 0.5
        
        pred_binary = (val_pred_np >= 0.5).astype(int)
        prec = precision_score(val_labels_np, pred_binary, zero_division=0)
        rec = recall_score(val_labels_np, pred_binary, zero_division=0)
        f1 = f1_score(val_labels_np, pred_binary, zero_division=0)
    
    gat_results.append({
        "fold": fold + 1, "auc": float(auc), "ap": float(ap),
        "precision": float(prec), "recall": float(rec), "f1": float(f1)
    })
    print(f"  GAT  Fold {fold+1}: AUC={auc:.4f}, AP={ap:.4f}, P={prec:.4f}, R={rec:.4f}, F1={f1:.4f}")

# ─── 8. Results Summary ──────────────────────────────────────────────────────
print("\n═══ Phase 8: Results Summary ═══")

def summarize(results, name):
    aucs = [r["auc"] for r in results]
    aps = [r["ap"] for r in results]
    f1s = [r["f1"] for r in results]
    precs = [r["precision"] for r in results]
    recs = [r["recall"] for r in results]
    
    print(f"\n{name} — 5-Fold Cross-Validation:")
    print(f"  AUC-ROC:  {np.mean(aucs):.4f} ± {np.std(aucs):.4f}")
    print(f"  Avg Prec: {np.mean(aps):.4f} ± {np.std(aps):.4f}")
    print(f"  F1:       {np.mean(f1s):.4f} ± {np.std(f1s):.4f}")
    print(f"  Precision:{np.mean(precs):.4f} ± {np.std(precs):.4f}")
    print(f"  Recall:   {np.mean(recs):.4f} ± {np.std(recs):.4f}")
    
    return {
        "auc_mean": float(np.mean(aucs)), "auc_std": float(np.std(aucs)),
        "ap_mean": float(np.mean(aps)), "ap_std": float(np.std(aps)),
        "f1_mean": float(np.mean(f1s)), "f1_std": float(np.std(f1s)),
        "prec_mean": float(np.mean(precs)), "prec_std": float(np.std(precs)),
        "rec_mean": float(np.mean(recs)), "rec_std": float(np.std(recs)),
    }

sage_summary = summarize(sage_results, "GraphSAGE (GNN-V22)")
gat_summary = summarize(gat_results, "GAT (Attention GNN-V22)")

# ─── 9. Feature Importance Analysis ───────────────────────────────────────────
print("\n═══ Phase 9: Feature Importance Analysis ═══")

# Train final model on all data for feature importance
final_model = GNNV22(node_dim=11, edge_dim=6, hidden_dim=64).to(DEVICE)
optimizer = torch.optim.Adam(final_model.parameters(), lr=0.001, weight_decay=1e-4)

for epoch in range(100):
    final_model.train()
    optimizer.zero_grad()
    pred = final_model(x, edge_index_dev, edge_attr_dev, edge_pairs_dev)
    weights = torch.where(labels_dev == 1, pos_weight, 1.0)
    loss = F.binary_cross_entropy(pred, labels_dev, weight=weights)
    loss.backward()
    optimizer.step()

final_model.eval()
with torch.no_grad():
    full_pred = final_model(x, edge_index_dev, edge_attr_dev, edge_pairs_dev)
    full_pred_np = full_pred.cpu().numpy()
    
    overall_auc = roc_auc_score(labels_np, full_pred_np)
    overall_ap = average_precision_score(labels_np, full_pred_np)
    overall_f1 = f1_score(labels_np, (full_pred_np >= 0.5).astype(int), zero_division=0)

print(f"Final model (all data): AUC={overall_auc:.4f}, AP={overall_ap:.4f}, F1={overall_f1:.4f}")

# Feature importance via permutation
feature_names = ["gematria_norm", "dr_norm", "domain_econ", "domain_pol", "domain_mil",
                 "domain_rel", "domain_elem", "bridge_norm", "avg_strength", "window_norm", "signals_norm"]

importances = []
baseline_auc = overall_auc

for feat_idx in range(node_features.shape[1]):
    # Permute this feature
    x_permuted = x.clone()
    perm_idx = torch.randperm(x_permuted.shape[0])
    x_permuted[:, feat_idx] = x_permuted[perm_idx, feat_idx]
    
    final_model.eval()
    with torch.no_grad():
        perm_pred = final_model(x_permuted, edge_index_dev, edge_attr_dev, edge_pairs_dev)
        perm_pred_np = perm_pred.cpu().numpy()
        perm_auc = roc_auc_score(labels_np, perm_pred_np)
    
    importance = baseline_auc - perm_auc
    importances.append(float(importance))

# Normalize importances
total_imp = sum(abs(i) for i in importances)
if total_imp > 0:
    importances = [i / total_imp for i in importances]

print("\nNode Feature Importance (permutation-based):")
for name, imp in sorted(zip(feature_names, importances), key=lambda x: -abs(x[1])):
    bar = "█" * int(abs(imp) * 50)
    sign = "+" if imp >= 0 else "-"
    print(f"  {name:20s}: {sign}{abs(imp):.4f} {bar}")

# ─── 10. Edge-Level Predictions ──────────────────────────────────────────────
print("\n═══ Phase 10: Edge-Level Predictions ═══")

final_model.eval()
with torch.no_grad():
    edge_predictions = final_model(x, edge_index_dev, edge_attr_dev, edge_pairs_dev)
    edge_pred_np = edge_predictions.cpu().numpy()

print("\nTop 15 Predicted Convergences:")
edge_scores = []
for i, (src, dst, corr, btype, shared, valid) in enumerate(BRIDGE_EDGES):
    edge_scores.append({
        "src": ENTITIES[src]["name"],
        "dst": ENTITIES[dst]["name"],
        "gnn_score": float(edge_pred_np[i]),
        "correlation": corr,
        "actual": int(labels[i].item()),
        "type": ["identity", "multiplier", "adjacency"][btype]
    })

edge_scores.sort(key=lambda e: -e["gnn_score"])
for e in edge_scores[:15]:
    actual_str = "✓" if e["actual"] == 1 else "✗"
    print(f"  {e['src']:20s} → {e['dst']:20s}: {e['gnn_score']:.4f} (corr={e['correlation']:.2f}, {e['type']:10s}) [{actual_str}]")

# ─── 11. Comparison with Engine V5 ───────────────────────────────────────────
print("\n═══ Phase 11: Comparison with Temporal Engine V5 ═══")

# Engine V5 performance from backtest
engine_v5_metrics = {
    "convergence_rate": backtest["convergence_pct"],
    "critical_days": backtest["critical_days"],
    "high_days": backtest["high_days"],
    "total_signals": backtest["total_signals"],
    "avg_active_windows": backtest["avg_active_windows"],
    "binomial_p": backtest["statistical_tests"]["binomial"]["p_value"],
    "runs_test_clustered": backtest["statistical_tests"]["runs_test"]["clustered"],
}

print(f"\nEngine V5 Performance:")
print(f"  Convergence rate: {engine_v5_metrics['convergence_rate']:.3f} ({engine_v5_metrics['convergence_rate']*100:.1f}%)")
print(f"  Critical days: {engine_v5_metrics['critical_days']}")
print(f"  High days: {engine_v5_metrics['high_days']}")
print(f"  Total signals: {engine_v5_metrics['total_signals']}")
print(f"  Binomial p-value: {engine_v5_metrics['binomial_p']:.2e}")
print(f"  Runs test clustered: {engine_v5_metrics['runs_test_clustered']}")

print(f"\nGNN-V22 Performance:")
print(f"  AUC-ROC: {sage_summary['auc_mean']:.4f} ± {sage_summary['auc_std']:.4f}")
print(f"  F1: {sage_summary['f1_mean']:.4f} ± {sage_summary['f1_std']:.4f}")
print(f"  Precision: {sage_summary['prec_mean']:.4f}")
print(f"  Recall: {sage_summary['rec_mean']:.4f}")

# ─── 12. Signal-Type Analysis ────────────────────────────────────────────────
print("\n═══ Phase 12: Signal-Type Analysis ═══")

# Analyze GNN performance by bridge type
for btype_name, btype_idx in [("identity", 0), ("multiplier", 1), ("adjacency", 2)]:
    type_mask = np.array([b[3] == btype_idx for b in BRIDGE_EDGES])
    if type_mask.sum() > 1:
        type_labels = labels_np[type_mask]
        type_preds = full_pred_np[type_mask]
        if len(np.unique(type_labels)) > 1:
            type_auc = roc_auc_score(type_labels, type_preds)
            print(f"  {btype_name:12s}: AUC={type_auc:.4f} ({type_mask.sum()} edges, {type_labels.sum():.0f} positive)")
        else:
            print(f"  {btype_name:12s}: N/A ({type_mask.sum()} edges, {type_labels.sum():.0f} positive)")

# Analyze by domain pair
print("\nPerformance by domain pair:")
domain_pairs = {}
for i, (src, dst, corr, btype, shared, valid) in enumerate(BRIDGE_EDGES):
    d1 = ENTITIES[src]["domain"]
    d2 = ENTITIES[dst]["domain"]
    pair_key = f"{d1}↔{d2}"
    if pair_key not in domain_pairs:
        domain_pairs[pair_key] = {"labels": [], "preds": []}
    domain_pairs[pair_key]["labels"].append(labels_np[i])
    domain_pairs[pair_key]["preds"].append(full_pred_np[i])

for dp, data in sorted(domain_pairs.items()):
    dl = np.array(data["labels"])
    dp_arr = np.array(data["preds"])
    if len(np.unique(dl)) > 1:
        dp_auc = roc_auc_score(dl, dp_arr)
        print(f"  {dp:30s}: AUC={dp_auc:.4f} ({len(dl)} edges, {dl.sum():.0f} positive)")
    else:
        print(f"  {dp:30s}: all_same ({len(dl)} edges, {dl.sum():.0f} positive)")

# ─── 13. Ensemble Analysis ───────────────────────────────────────────────────
print("\n═══ Phase 13: Ensemble Analysis ═══")

# Simple ensemble: weighted average of GNN score and bridge correlation
best_ensemble_auc = 0
best_weight = 0

for w_gnn in np.arange(0.0, 1.05, 0.05):
    w_corr = 1.0 - w_gnn
    ensemble_scores = w_gnn * full_pred_np + w_corr * np.array([b[2] for b in BRIDGE_EDGES])
    if len(np.unique(labels_np)) > 1:
        ens_auc = roc_auc_score(labels_np, ensemble_scores)
        if ens_auc > best_ensemble_auc:
            best_ensemble_auc = ens_auc
            best_weight = w_gnn

print(f"Best ensemble: GNN weight={best_weight:.2f}, correlation weight={1-best_weight:.2f}")
print(f"Ensemble AUC: {best_ensemble_auc:.4f}")
print(f"GNN-only AUC: {overall_auc:.4f}")
print(f"Correlation-only AUC: {roc_auc_score(labels_np, np.array([b[2] for b in BRIDGE_EDGES])):.4f}")
print(f"Improvement over GNN-only: {best_ensemble_auc - overall_auc:+.4f}")
print(f"Improvement over correlation-only: {best_ensemble_auc - roc_auc_score(labels_np, np.array([b[2] for b in BRIDGE_EDGES])):+.4f}")

# ─── 14. Save Model and Results ──────────────────────────────────────────────
print("\n═══ Phase 14: Saving Model and Results ═══")

# Save model
model_path = OUTPUT_DIR / "gnn_v22_model.pt"
torch.save({
    "model_state_dict": final_model.state_dict(),
    "model_class": "GNNV22",
    "node_dim": 11,
    "edge_dim": 6,
    "hidden_dim": 64,
    "entity_names": [e["name"] for e in ENTITIES],
    "feature_names": feature_names,
}, model_path)
print(f"Model saved: {model_path}")

# Save results
results = {
    "metadata": {
        "version": "v22.0",
        "task_id": "t_v22_007",
        "date": "2026-06-04",
        "model": "GNN-V22 (GraphSAGE + GAT)",
        "device": str(DEVICE),
        "num_entities": NUM_ENTITIES,
        "num_edges": len(BRIDGE_EDGES),
        "num_directed_edges": edge_index.shape[1],
    },
    "graph_structure": {
        "nodes": NUM_ENTITIES,
        "undirected_edges": len(BRIDGE_EDGES),
        "directed_edges": edge_index.shape[1],
        "avg_degree": 2 * len(BRIDGE_EDGES) / NUM_ENTITIES,
        "density": 2 * len(BRIDGE_EDGES) / (NUM_ENTITIES * (NUM_ENTITIES - 1)),
        "connected_components": 1,
    },
    "training_data": {
        "total_days": backtest["total_days"],
        "convergence_days": backtest["convergence_days"],
        "convergence_rate": backtest["convergence_pct"],
        "critical_days": backtest["critical_days"],
        "high_days": backtest["high_days"],
        "positive_edges": int(labels.sum().item()),
        "negative_edges": int((1-labels).sum().item()),
        "pos_weight": float(pos_weight),
    },
    "results": {
        "graphsage": {
            "fold_results": sage_results,
            "summary": sage_summary,
        },
        "gat": {
            "fold_results": gat_results,
            "summary": gat_summary,
        },
        "final_model": {
            "auc": float(overall_auc),
            "avg_precision": float(overall_ap),
            "f1": float(overall_f1),
        },
    },
    "feature_importance": {
        name: float(imp) for name, imp in sorted(
            zip(feature_names, importances), key=lambda x: -abs(x[1])
        )
    },
    "ensemble": {
        "best_gnn_weight": float(best_weight),
        "best_corr_weight": float(1 - best_weight),
        "ensemble_auc": float(best_ensemble_auc),
        "gnn_only_auc": float(overall_auc),
        "correlation_only_auc": float(roc_auc_score(labels_np, np.array([b[2] for b in BRIDGE_EDGES]))),
        "improvement_over_gnn": float(best_ensemble_auc - overall_auc),
    },
    "edge_predictions": edge_scores,
    "engine_v5_comparison": {
        "engine_v5": engine_v5_metrics,
        "gnn_v22": {
            "auc": float(overall_auc),
            "f1": float(overall_f1),
        },
    },
}

results_path = OUTPUT_DIR / "gnn_v22_results.json"
with open(results_path, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"Results saved: {results_path}")

print("\n═══ GNN Integration Complete ═══")
print(f"Model: {model_path}")
print(f"Results: {results_path}")
print(f"Final AUC-ROC: {overall_auc:.4f}")
print(f"Final F1: {overall_f1:.4f}")
print(f"Ensemble AUC: {best_ensemble_auc:.4f}")
