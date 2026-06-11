#!/usr/bin/env python3
"""
v31.1: Full KG Embedding Generation & Convergence Analysis
============================================================
Extract ALL entities from gourmet_knowledge_graph.db (10,467 nodes),
generate 384-dim embeddings, store in gematria_kg.db, and run
cross-domain convergence analysis at scale.

This replaces the v30.2 pipeline which only embedded 402 entities
from the wrong data sources.
"""

import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from datetime import datetime, timezone

import numpy as np

# ─── Configuration ────────────────────────────────────────────────────────────
GOURMET_ROOT = Path("/home/avalonas/.hermes/GOURMET")
GEMATRIA_ROOT = Path("/home/avalonas/.hermes/gematria")
VAULT = GOURMET_ROOT / "GourmetVault"
V31_DIR = VAULT / "v31.1"
REPORT_DIR = V31_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# Source database (the REAL KG)
KG_DB_PATH = Path("/home/avalonas/.hermes/kanban/boards/gourmet/gourmet_knowledge_graph.db")

# Target database (embeddings)
EMBED_DB_PATH = GEMATRIA_ROOT / "gematria_kg.db"

EMBEDDING_MODEL = "all-MiniLM-L6-v2"  # 384-dim

# ─── Step 1: Extract All Nodes from KG ────────────────────────────────────────

def extract_all_nodes():
    """Extract all nodes from gourmet_knowledge_graph.db with full properties."""
    conn = sqlite3.connect(KG_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    # Get all nodes with their properties
    c.execute("SELECT id, node_type, label, properties FROM kg_nodes")
    rows = c.fetchall()
    
    nodes = {}
    for row in rows:
        node_id = row['id']
        node_type = row['node_type']
        label = row['label']
        props = json.loads(row['properties']) if row['properties'] else {}
        
        nodes[node_id] = {
            'id': node_id,
            'type': node_type,
            'label': label,
            'properties': props,
        }
    
    # Get all edges
    c.execute("SELECT source_id, target_id, relation, weight, properties FROM kg_edges")
    edges = []
    for row in c.fetchall():
        edges.append({
            'source': row['source_id'],
            'target': row['target_id'],
            'relation': row['relation'],
            'weight': row['weight'] or 1.0,
            'properties': json.loads(row['properties']) if row['properties'] else {},
        })
    
    # Get domain info for entities
    c.execute("SELECT id, label, properties FROM kg_nodes WHERE node_type='domain'")
    domains = {}
    for row in c.fetchall():
        props = json.loads(row['properties']) if row['properties'] else {}
        domains[row['id']] = {
            'id': row['id'],
            'label': row['label'],
            'description': props.get('description', ''),
        }
    
    # Get symbol info
    c.execute("SELECT id, label FROM kg_nodes WHERE node_type='symbol'")
    symbols = {}
    for row in c.fetchall():
        symbols[row['id']] = row['label']
    
    conn.close()
    
    print(f"Extracted {len(nodes)} nodes ({sum(1 for n in nodes.values() if n['type']=='entity')} entities, "
          f"{sum(1 for n in nodes.values() if n['type']=='domain')} domains, "
          f"{sum(1 for n in nodes.values() if n['type']=='symbol')} symbols, "
          f"{sum(1 for n in nodes.values() if n['type']=='observation')} observations)")
    print(f"Extracted {len(edges)} edges")
    
    return nodes, edges, domains, symbols


def get_entity_domains(node_id, edges, domains):
    """Get the domains an entity belongs to via observed_in edges."""
    entity_domains = []
    for edge in edges:
        if edge['source'] == node_id and edge['relation'] == 'observed_in':
            target = edge['target']
            if target in domains:
                entity_domains.append(domains[target]['label'])
            elif target.startswith('domain:'):
                # Domain reference by ID
                domain_id = target
                if domain_id in domains:
                    entity_domains.append(domains[domain_id]['label'])
    return entity_domains


def build_entity_text(node, edges, domains):
    """Build a rich text representation of an entity for embedding."""
    label = node['label']
    props = node['properties']
    
    parts = [label]
    
    # Add entity type
    entity_type = props.get('entity_type', '')
    if entity_type:
        parts.append(f"type: {entity_type}")
    
    # Add domains
    entity_domains = get_entity_domains(node['id'], edges, domains)
    if entity_domains:
        parts.append(f"domains: {', '.join(entity_domains)}")
    
    # Add gematria info
    gematria_value = props.get('gematria_value')
    if gematria_value:
        parts.append(f"gematria: {gematria_value}")
    
    digital_root = props.get('digital_root')
    if digital_root:
        parts.append(f"digital root: {digital_root}")
    
    # Add high_value flag
    if props.get('high_value'):
        parts.append("high value symbol")
    
    return ". ".join(parts)


# ─── Step 2: Generate Embeddings ──────────────────────────────────────────────

def generate_embeddings(nodes, edges, domains):
    """Generate embeddings for all nodes using sentence-transformers."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("ERROR: sentence-transformers not installed. Run: pip install sentence-transformers")
        sys.exit(1)
    
    print(f"Loading embedding model: {EMBEDDING_MODEL}")
    model = SentenceTransformer(EMBEDDING_MODEL)
    
    # Build text representations
    texts = []
    node_ids = []
    node_types = []
    
    for node_id, node in sorted(nodes.items()):
        if node['type'] == 'entity':
            text = build_entity_text(node, edges, domains)
        elif node['type'] == 'domain':
            desc = node['properties'].get('description', '')
            text = f"{node['label']} domain. {desc}" if desc else f"{node['label']} domain"
        elif node['type'] == 'symbol':
            text = f"Symbol {node['label']}"
        elif node['type'] == 'observation':
            text = node['label']
        else:
            text = node['label']
        
        texts.append(text)
        node_ids.append(node_id)
        node_types.append(node['type'])
    
    print(f"Generating embeddings for {len(texts)} nodes...")
    start = time.time()
    
    # Generate in batches to manage memory
    batch_size = 500
    all_embeddings = []
    
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        embeddings = model.encode(batch, show_progress_bar=True, normalize_embeddings=True)
        all_embeddings.append(embeddings)
        print(f"  Batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1}: {len(batch)} embeddings")
    
    all_embeddings = np.vstack(all_embeddings)
    
    elapsed = time.time() - start
    print(f"Generated {len(all_embeddings)} embeddings ({all_embeddings.shape[1]}-dim) in {elapsed:.1f}s")
    
    return all_embeddings, node_ids, node_types, texts


# ─── Step 3: Store Embeddings ─────────────────────────────────────────────────

def store_embeddings(nodes, embeddings, node_ids, node_types, texts, edges, domains):
    """Store embeddings in gematria_kg.db with full metadata."""
    conn = sqlite3.connect(EMBED_DB_PATH)
    c = conn.cursor()
    
    # Create new schema (drop old entity_embeddings table)
    c.execute("DROP TABLE IF EXISTS entity_embeddings")
    c.execute("""
        CREATE TABLE entity_embeddings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id TEXT NOT NULL,
            node_type TEXT NOT NULL,
            label TEXT NOT NULL,
            embedding BLOB NOT NULL,
            embedding_text TEXT,
            model TEXT NOT NULL,
            dimensions INTEGER NOT NULL,
            domains TEXT,
            gematria_value INTEGER,
            digital_root INTEGER,
            generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Create index on node_id
    c.execute("CREATE INDEX IF NOT EXISTS idx_emb_node_id ON entity_embeddings(node_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_emb_type ON entity_embeddings(node_type)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_emb_dr ON entity_embeddings(digital_root)")
    
    # Store edges table for graph analysis
    c.execute("DROP TABLE IF EXISTS kg_edges_cache")
    c.execute("""
        CREATE TABLE kg_edges_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            relation TEXT NOT NULL,
            weight REAL DEFAULT 1.0
        )
    """)
    
    # Insert embeddings
    for i, (node_id, node_type, text) in enumerate(zip(node_ids, node_types, texts)):
        node = nodes[node_id]
        props = node['properties']
        entity_domains = get_entity_domains(node_id, edges, domains) if node_type == 'entity' else []
        
        embedding_blob = embeddings[i].tobytes()
        
        c.execute("""
            INSERT INTO entity_embeddings 
            (node_id, node_type, label, embedding, embedding_text, model, dimensions, domains, gematria_value, digital_root)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            node_id,
            node_type,
            node['label'],
            embedding_blob,
            text,
            EMBEDDING_MODEL,
            embeddings.shape[1],
            json.dumps(entity_domains) if entity_domains else None,
            props.get('gematria_value'),
            props.get('digital_root'),
        ))
    
    # Insert edges
    for edge in edges:
        c.execute("""
            INSERT INTO kg_edges_cache (source_id, target_id, relation, weight)
            VALUES (?, ?, ?, ?)
        """, (edge['source'], edge['target'], edge['relation'], edge['weight']))
    
    conn.commit()
    
    # Verify
    c.execute("SELECT COUNT(*) FROM entity_embeddings")
    emb_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM kg_edges_cache")
    edge_count = c.fetchone()[0]
    c.execute("SELECT node_type, COUNT(*) FROM entity_embeddings GROUP BY node_type")
    type_counts = c.fetchall()
    
    print(f"\nStored {emb_count} embeddings, {edge_count} edges")
    print("Type distribution:")
    for nt, count in type_counts:
        print(f"  {nt}: {count}")
    
    conn.close()
    return emb_count


# ─── Step 4: Cross-Domain Convergence Analysis ────────────────────────────────

def run_convergence_analysis(nodes, edges, domains):
    """Run cross-domain convergence analysis at scale."""
    from sklearn.metrics.pairwise import cosine_similarity
    
    conn = sqlite3.connect(EMBED_DB_PATH)
    c = conn.cursor()
    
    # Load all entity embeddings
    c.execute("""
        SELECT node_id, label, embedding, domains, gematria_value, digital_root
        FROM entity_embeddings WHERE node_type='entity'
    """)
    
    entities = []
    embeddings_list = []
    
    for row in c.fetchall():
        node_id, label, emb_blob, domains_json, gv, dr = row
        emb = np.frombuffer(emb_blob, dtype=np.float32)
        entity_domains = json.loads(domains_json) if domains_json else []
        entities.append({
            'id': node_id,
            'label': label,
            'domains': entity_domains,
            'gematria_value': gv,
            'digital_root': dr,
        })
        embeddings_list.append(emb)
    
    embeddings = np.array(embeddings_list)
    print(f"\nLoaded {len(entities)} entity embeddings for convergence analysis")
    
    # ─── Identity Bridges (same gematria value, different names) ───
    print("\n=== Identity Bridges ===")
    gematria_groups = {}
    for e in entities:
        gv = e['gematria_value']
        if gv and gv > 0:
            if gv not in gematria_groups:
                gematria_groups[gv] = []
            gematria_groups[gv].append(e)
    
    bridges = []
    for gv, group in gematria_groups.items():
        if len(group) >= 2:
            # Check if they're actually different entities (different labels)
            labels = set(e['label'] for e in group)
            if len(labels) >= 2:
                bridges.append({
                    'gematria_value': gv,
                    'entities': [{'id': e['id'], 'label': e['label'], 'domains': e['domains']} for e in group],
                    'count': len(group),
                })
    
    bridges.sort(key=lambda x: x['count'], reverse=True)
    print(f"Found {len(bridges)} identity bridges (entities sharing gematria values)")
    for b in bridges[:20]:
        labels = [e['label'] for e in b['entities']]
        print(f"  GV={b['gematria_value']}: {', '.join(labels[:5])}{'...' if len(labels) > 5 else ''}")
    
    # ─── Cross-Domain Similarity ───
    print("\n=== Cross-Domain Similarity ===")
    
    # Compute pairwise similarities (sample if too many)
    max_pairs = 50000
    n = len(entities)
    total_pairs = n * (n - 1) // 2
    
    if total_pairs > max_pairs:
        print(f"Too many pairs ({total_pairs}), sampling {max_pairs}")
        # Sample random pairs
        np.random.seed(42)
        pairs_sampled = 0
        cross_domain_sims = []
        same_domain_sims = []
        
        while pairs_sampled < max_pairs:
            i, j = np.random.randint(0, n, 2)
            if i == j:
                continue
            sim = cosine_similarity(embeddings[i:i+1], embeddings[j:j+1])[0][0]
            
            domains_i = set(entities[i]['domains'])
            domains_j = set(entities[j]['domains'])
            
            if domains_i and domains_j:
                if domains_i.intersection(domains_j):
                    same_domain_sims.append(sim)
                else:
                    cross_domain_sims.append(sim)
            
            pairs_sampled += 1
    else:
        # Compute full similarity matrix
        sim_matrix = cosine_similarity(embeddings)
        
        cross_domain_sims = []
        same_domain_sims = []
        
        for i in range(n):
            for j in range(i+1, n):
                domains_i = set(entities[i]['domains'])
                domains_j = set(entities[j]['domains'])
                
                if domains_i and domains_j:
                    if domains_i.intersection(domains_j):
                        same_domain_sims.append(sim_matrix[i][j])
                    else:
                        cross_domain_sims.append(sim_matrix[i][j])
    
    if cross_domain_sims:
        cross_arr = np.array(cross_domain_sims)
        print(f"Cross-domain pairs: {len(cross_domain_sims)}")
        print(f"  Mean similarity: {cross_arr.mean():.4f}")
        print(f"  Max similarity: {cross_arr.max():.4f}")
        print(f"  Std: {cross_arr.std():.4f}")
    else:
        print("No cross-domain pairs found")
    
    if same_domain_sims:
        same_arr = np.array(same_domain_sims)
        print(f"Same-domain pairs: {len(same_domain_sims)}")
        print(f"  Mean similarity: {same_arr.mean():.4f}")
        print(f"  Max similarity: {same_arr.max():.4f}")
    
    # ─── Top Cross-Domain Pairs ───
    print("\n=== Top Cross-Domain Pairs ===")
    
    # Find highest cross-domain similarities
    cross_domain_pairs = []
    
    # Use the sampled approach for top pairs
    if total_pairs > max_pairs:
        # Already sampled above, find top from sample
        # Re-do with tracking
        np.random.seed(42)
        pairs_sampled = 0
        pair_data = []
        
        while pairs_sampled < max_pairs:
            i, j = np.random.randint(0, n, 2)
            if i == j:
                continue
            sim = cosine_similarity(embeddings[i:i+1], embeddings[j:j+1])[0][0]
            
            domains_i = set(entities[i]['domains'])
            domains_j = set(entities[j]['domains'])
            
            if domains_i and domains_j and not domains_i.intersection(domains_j):
                pair_data.append({
                    'entity_a': entities[i]['label'],
                    'domain_a': list(domains_i)[0] if domains_i else '',
                    'entity_b': entities[j]['label'],
                    'domain_b': list(domains_j)[0] if domains_j else '',
                    'similarity': float(sim),
                })
            
            pairs_sampled += 1
        
        pair_data.sort(key=lambda x: x['similarity'], reverse=True)
        top_pairs = pair_data[:20]
    else:
        top_pairs = []
        for i in range(n):
            for j in range(i+1, n):
                domains_i = set(entities[i]['domains'])
                domains_j = set(entities[j]['domains'])
                
                if domains_i and domains_j and not domains_i.intersection(domains_j):
                    top_pairs.append({
                        'entity_a': entities[i]['label'],
                        'domain_a': list(domains_i)[0] if domains_i else '',
                        'entity_b': entities[j]['label'],
                        'domain_b': list(domains_j)[0] if domains_j else '',
                        'similarity': float(sim_matrix[i][j]),
                    })
        
        top_pairs.sort(key=lambda x: x['similarity'], reverse=True)
        top_pairs = top_pairs[:20]
    
    for p in top_pairs[:10]:
        print(f"  {p['entity_a']} ({p['domain_a']}) <-> {p['entity_b']} ({p['domain_b']}): {p['similarity']:.4f}")
    
    # ─── Domain-Level Analysis ───
    print("\n=== Domain-Level Analysis ===")
    domain_entities = {}
    for e in entities:
        for d in e['domains']:
            if d not in domain_entities:
                domain_entities[d] = []
            domain_entities[d].append(e['label'])
    
    for domain, labels in sorted(domain_entities.items(), key=lambda x: len(x[1]), reverse=True):
        print(f"  {domain}: {len(labels)} entities")
    
    conn.close()
    
    return {
        'bridges': bridges,
        'cross_domain_mean': float(np.array(cross_domain_sims).mean()) if cross_domain_sims else 0,
        'cross_domain_max': float(np.array(cross_domain_sims).max()) if cross_domain_sims else 0,
        'same_domain_mean': float(np.array(same_domain_sims).mean()) if same_domain_sims else 0,
        'top_pairs': top_pairs[:20],
        'domain_counts': {d: len(e) for d, e in domain_entities.items()},
    }


# ─── Step 5: Generate Report ──────────────────────────────────────────────────

def generate_report(nodes, edges, domains, analysis, elapsed_total):
    """Generate convergence analysis report."""
    report = f"""# GOURMET v31.1: Full KG Embedding & Convergence Analysis Report

**Generated:** {datetime.now(timezone.utc).isoformat()}
**Source:** gourmet_knowledge_graph.db ({KG_DB_PATH})
**Model:** {EMBEDDING_MODEL}
**Total time:** {elapsed_total:.1f}s

---

## Data Summary

| Node Type | Count |
|-----------|-------|
| Entities | {sum(1 for n in nodes.values() if n['type']=='entity'):,} |
| Domains | {sum(1 for n in nodes.values() if n['type']=='domain')} |
| Symbols | {sum(1 for n in nodes.values() if n['type']=='symbol')} |
| Observations | {sum(1 for n in nodes.values() if n['type']=='observation'):,} |
| **Total Nodes** | **{len(nodes):,}** |
| **Total Edges** | **{len(edges):,}** |

### Edge Types

| Relation | Count |
|----------|-------|
| hierarchical | {sum(1 for e in edges if e['relation']=='hierarchical'):,} |
| temporal | {sum(1 for e in edges if e['relation']=='temporal'):,} |
| observed_in | {sum(1 for e in edges if e['relation']=='observed_in'):,} |
| bridge | {sum(1 for e in edges if e['relation']=='bridge')} |
| causal | {sum(1 for e in edges if e['relation']=='causal')} |
| correlational | {sum(1 for e in edges if e['relation']=='correlational')} |

---

## Identity Bridges

**Found: {len(analysis['bridges'])} bridges** (entities sharing gematria values)

| Gematria | Count | Entities |
|----------|-------|----------|
"""
    
    for b in analysis['bridges'][:30]:
        labels = [e['label'] for e in b['entities']]
        report += f"| {b['gematria_value']} | {b['count']} | {', '.join(labels[:4])}{'...' if len(labels) > 4 else ''} |\n"
    
    report += f"""
---

## Cross-Domain Convergence

| Metric | Value |
|--------|-------|
| Cross-domain mean similarity | {analysis['cross_domain_mean']:.4f} |
| Cross-domain max similarity | {analysis['cross_domain_max']:.4f} |
| Same-domain mean similarity | {analysis['same_domain_mean']:.4f} |
| v30.2 baseline (402 entities) | 0.1306 |
| **Improvement target** | **> 0.25** |

### Top Cross-Domain Pairs

| Rank | Entity A | Domain A | Entity B | Domain B | Similarity |
|------|----------|----------|----------|----------|------------|
"""
    
    for i, p in enumerate(analysis['top_pairs'][:20], 1):
        report += f"| {i} | {p['entity_a']} | {p['domain_a']} | {p['entity_b']} | {p['domain_b']} | {p['similarity']:.4f} |\n"
    
    report += f"""
---

## Domain Distribution

| Domain | Entity Count |
|--------|-------------|
"""
    
    for domain, count in sorted(analysis['domain_counts'].items(), key=lambda x: x[1], reverse=True):
        report += f"| {domain} | {count:,} |\n"
    
    report += f"""

---

## Assessment

**Scale-up factor:** {len(nodes) // 402}x (from v30.2's 402 entities to {len(nodes):,} nodes)

**Identity bridges:** {len(analysis['bridges'])} (v30.2 had 5 — {len(analysis['bridges']) // 5}x increase expected)

**Cross-domain convergence:** {analysis['cross_domain_mean']:.4f} mean similarity
- {'✅ ABOVE' if analysis['cross_domain_mean'] > 0.25 else '⚠️ BELOW'} v31 target of 0.25
- {'✅ ABOVE' if analysis['cross_domain_mean'] > 0.1306 else '⚠️ BELOW'} v30.2 baseline of 0.1306

---

*v31.1 Stream A — KG Scale-Up. {datetime.now(timezone.utc).isoformat()}*
"""
    
    report_path = REPORT_DIR / "v31_1_convergence_report.md"
    report_path.write_text(report)
    print(f"\nReport saved to: {report_path}")
    
    # Also save analysis data as JSON
    json_path = REPORT_DIR / "v31_1_analysis_data.json"
    json_path.write_text(json.dumps(analysis, indent=2, default=str))
    print(f"Analysis data saved to: {json_path}")
    
    return report_path


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 80)
    print("GOURMET v31.1: Full KG Embedding & Convergence Analysis")
    print("=" * 80)
    
    start_total = time.time()
    
    # Step 1: Extract
    print("\n─── Step 1: Extracting nodes from KG ───")
    nodes, edges, domains, symbols = extract_all_nodes()
    
    # Step 2: Generate embeddings
    print("\n─── Step 2: Generating embeddings ───")
    embeddings, node_ids, node_types, texts = generate_embeddings(nodes, edges, domains)
    
    # Step 3: Store
    print("\n─── Step 3: Storing embeddings ───")
    emb_count = store_embeddings(nodes, embeddings, node_ids, node_types, texts, edges, domains)
    
    # Step 4: Convergence analysis
    print("\n─── Step 4: Cross-domain convergence analysis ───")
    analysis = run_convergence_analysis(nodes, edges, domains)
    
    # Step 5: Report
    print("\n─── Step 5: Generating report ───")
    elapsed_total = time.time() - start_total
    report_path = generate_report(nodes, edges, domains, analysis, elapsed_total)
    
    print(f"\n{'=' * 80}")
    print(f"v31.1 Stream A COMPLETE")
    print(f"Total time: {elapsed_total:.1f}s")
    print(f"Embeddings: {emb_count}")
    print(f"Identity bridges: {len(analysis['bridges'])}")
    print(f"Cross-domain mean: {analysis['cross_domain_mean']:.4f}")
    print(f"Report: {report_path}")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    main()
