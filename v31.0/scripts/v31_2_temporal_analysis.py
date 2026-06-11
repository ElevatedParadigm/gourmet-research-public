#!/usr/bin/env python3
"""
v31.2: Temporal Embeddings & Convergence Prediction — Phase 1
===============================================================
Phase 1: Analyze temporal edge structure and domain assignment gaps.
Phase 2 (after domain fix): Add temporal position to embeddings.
Phase 3: Build convergence prediction model.

This script focuses on Phase 1: understanding the temporal dimension
of the KG so we can encode it into embeddings.
"""

import json
import sqlite3
import time
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

import numpy as np

KG_DB_PATH = Path("/home/avalonas/.hermes/kanban/boards/gourmet/gourmet_knowledge_graph.db")
EMBED_DB_PATH = Path("/home/avalonas/.hermes/gematria/gematria_kg.db")

def analyze_temporal_structure():
    """Analyze the temporal edge structure in the KG."""
    conn = sqlite3.connect(KG_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    # Temporal edges
    c.execute("SELECT source_id, target_id, weight FROM kg_edges WHERE relation='temporal'")
    temporal_edges = c.fetchall()
    
    # Get entity details for temporal connections
    entity_temporal = defaultdict(list)
    for edge in temporal_edges:
        src = edge['source_id']
        tgt = edge['target_id']
        w = edge['weight']
        entity_temporal[src].append({'target': tgt, 'weight': w})
        entity_temporal[tgt].append({'source': src, 'weight': w})
    
    # Get node details
    c.execute("SELECT id, label, node_type, properties FROM kg_nodes")
    nodes = {}
    for row in c.fetchall():
        props = json.loads(row['properties']) if row['properties'] else {}
        nodes[row['id']] = {
            'label': row['label'],
            'type': row['node_type'],
            'properties': props,
        }
    
    conn.close()
    
    return temporal_edges, entity_temporal, nodes


def analyze_domain_gaps(nodes, edges):
    """Analyze which entities lack domain assignments."""
    # Get all domain assignments
    domain_assignments = set()
    for edge in edges:
        if edge['relation'] == 'observed_in' and edge['target'].startswith('domain:'):
            domain_assignments.add(edge['source'])
    
    # Count entities with and without domains
    entities_with_domain = set()
    entities_without_domain = set()
    
    for node_id, node in nodes.items():
        if node['type'] == 'entity':
            if node_id in domain_assignments:
                entities_with_domain.add(node_id)
            else:
                entities_without_domain.add(node_id)
    
    return entities_with_domain, entities_without_domain


def suggest_domain_assignments(nodes, edges, embeddings_conn):
    """Suggest domain assignments for entities without domains based on:
    1. Hierarchical edges (entity -> domain)
    2. Observed_in edges to observations that connect to domains
    3. Gematria value patterns
    """
    suggestions = {}
    
    # Get hierarchical edges to domains
    hierarchical_targets = defaultdict(set)
    for edge in edges:
        if edge['relation'] == 'hierarchical' and edge['target'].startswith('domain:'):
            hierarchical_targets[edge['source']].add(edge['target'])
    
    # Get observation -> domain connections
    obs_to_domain = {}
    for edge in edges:
        if edge['relation'] == 'observed_in' and edge['source'].startswith('obs:'):
            obs_id = edge['source']
            # Find what domain this observation connects to
            for e2 in edges:
                if e2['source'] == obs_id and e2['target'].startswith('domain:'):
                    obs_to_domain[obs_id] = e2['target']
    
    # For each entity without domain, try to infer
    domain_names = {
        'domain:1': 'politics', 'domain:2': 'military', 'domain:3': 'religion',
        'domain:4': 'finance', 'domain:5': 'elements', 'domain:6': 'astronomy',
        'domain:7': 'biology', 'domain:8': 'ancient_texts', 'domain:9': 'technology',
        'domain:10': 'health', 'domain:11': 'sports',
    }
    
    for node_id, node in nodes.items():
        if node['type'] != 'entity':
            continue
        
        suggested_domains = set()
        
        # Check hierarchical edges
        if node_id in hierarchical_targets:
            for d in hierarchical_targets[node_id]:
                if d in domain_names:
                    suggested_domains.add(domain_names[d])
        
        # Check observation connections
        for edge in edges:
            if edge['source'] == node_id and edge['target'].startswith('obs:'):
                obs_id = edge['target']
                if obs_id in obs_to_domain:
                    d = obs_to_domain[obs_id]
                    if d in domain_names:
                        suggested_domains.add(domain_names[d])
        
        if suggested_domains:
            suggestions[node_id] = {
                'label': node['label'],
                'suggested_domains': list(suggested_domains),
                'gematria_value': node['properties'].get('gematria_value'),
                'digital_root': node['properties'].get('digital_root'),
            }
    
    return suggestions


def main():
    print("=" * 80)
    print("GOURMET v31.2: Temporal Embeddings — Phase 1 Analysis")
    print("=" * 80)
    start = time.time()
    
    # Load KG
    print("\n─── Loading KG ───")
    temporal_edges, entity_temporal, nodes = analyze_temporal_structure()
    print(f"Temporal edges: {len(temporal_edges)}")
    print(f"Entities with temporal connections: {len(entity_temporal)}")
    
    # Load all edges
    conn = sqlite3.connect(KG_DB_PATH)
    c = conn.cursor()
    c.execute("SELECT source_id, target_id, relation FROM kg_edges")
    all_edges = [{'source': r[0], 'target': r[1], 'relation': r[2]} for r in c.fetchall()]
    conn.close()
    
    # Domain gap analysis
    print("\n─── Domain Gap Analysis ───")
    with_domain, without_domain = analyze_domain_gaps(nodes, all_edges)
    print(f"Entities WITH domain: {len(with_domain)}")
    print(f"Entities WITHOUT domain: {len(without_domain)}")
    
    # Suggest domain assignments
    print("\n─── Suggesting Domain Assignments ───")
    suggestions = suggest_domain_assignments(nodes, all_edges, None)
    print(f"Entities with suggested domains: {len(suggestions)}")
    
    # Temporal statistics
    print("\n─── Temporal Statistics ───")
    temporal_weights = [e['weight'] for e in temporal_edges if e['weight'] is not None]
    if temporal_weights:
        w_arr = np.array(temporal_weights)
        print(f"Temporal weight distribution:")
        print(f"  Mean: {w_arr.mean():.4f}")
        print(f"  Std: {w_arr.std():.4f}")
        print(f"  Min: {w_arr.min():.4f}")
        print(f"  Max: {w_arr.max():.4f}")
        print(f"  Median: {np.median(w_arr):.4f}")
    
    # Most connected entities
    print("\n─── Most Temporally Connected Entities ───")
    sorted_entities = sorted(entity_temporal.items(), key=lambda x: len(x[1]), reverse=True)
    for entity_id, connections in sorted_entities[:20]:
        node = nodes.get(entity_id, {'label': entity_id})
        print(f"  {node['label']}: {len(connections)} temporal connections")
    
    # Save analysis
    analysis = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'temporal_edges': len(temporal_edges),
        'entities_with_temporal': len(entity_temporal),
        'entities_with_domain': len(with_domain),
        'entities_without_domain': len(without_domain),
        'domain_suggestions': len(suggestions),
        'temporal_weight_stats': {
            'mean': float(np.mean(temporal_weights)) if temporal_weights else 0,
            'std': float(np.std(temporal_weights)) if temporal_weights else 0,
            'min': float(np.min(temporal_weights)) if temporal_weights else 0,
            'max': float(np.max(temporal_weights)) if temporal_weights else 0,
        },
        'top_temporally_connected': [
            {'entity': nodes.get(eid, {'label': eid})['label'], 'connections': len(conns)}
            for eid, conns in sorted_entities[:20]
        ],
    }
    
    report_path = Path("/home/avalonas/.hermes/GOURMET/GourmetVault/v31.2/reports")
    report_path.mkdir(parents=True, exist_ok=True)
    
    json_file = report_path / "v31_2_temporal_analysis.json"
    with open(json_file, 'w') as f:
        json.dump(analysis, f, indent=2, default=str)
    
    # Save domain suggestions
    sugg_file = report_path / "v31_2_domain_suggestions.json"
    with open(sugg_file, 'w') as f:
        json.dump(suggestions, f, indent=2, default=str)
    
    elapsed = time.time() - start
    print(f"\n{'=' * 80}")
    print(f"v31.2 Phase 1 COMPLETE")
    print(f"Time: {elapsed:.1f}s")
    print(f"Analysis: {json_file}")
    print(f"Suggestions: {sugg_file}")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    main()
