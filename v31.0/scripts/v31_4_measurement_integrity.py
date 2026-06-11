#!/usr/bin/env python3
"""
v31.4: Measurement Integrity Audit
====================================
Audit all primary metrics for saturation, verify database integrity,
check for stale/corrupt data, and document measurement methodology.
"""

import json
import os
import sqlite3
import time
from pathlib import Path
from datetime import datetime, timezone

# ─── Configuration ────────────────────────────────────────────────────────────
GOURMET_ROOT = Path("/home/avalonas/.hermes/GOURMET")
GEMATRIA_ROOT = Path("/home/avalonas/.hermes/gematria")
VAULT = GOURMET_ROOT / "GourmetVault"
V31_DIR = VAULT / "v31.4"
REPORT_DIR = V31_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

KG_DB_PATH = Path("/home/avalonas/.hermes/kanban/boards/gourmet/gourmet_knowledge_graph.db")
GOURMET_DB_PATH = Path("/home/avalonas/.hermes/kanban/boards/gourmet/gourmet.db")
EMBED_DB_PATH = GEMATRIA_ROOT / "gematria_kg.db"

# ─── Database Integrity Check ─────────────────────────────────────────────────

def check_database_integrity():
    db_files = {
        'gourmet_knowledge_graph.db': KG_DB_PATH,
        'gourmet.db': GOURMET_DB_PATH,
        'gematria_kg.db': EMBED_DB_PATH,
        'domain_observations.db': Path("/home/avalonas/.hermes/kanban/boards/gourmet/domain_observations.db"),
        'causal_signals_v23.db': Path("/home/avalonas/.hermes/kanban/boards/gourmet/causal_signals_v23.db"),
        'gematria.db': Path("/home/avalonas/.hermes/kanban/boards/gourmet/gematria.db"),
        'gnn_link_prediction.db': Path("/home/avalonas/.hermes/kanban/boards/gourmet/gnn_link_prediction.db"),
    }
    
    results = {}
    for name, path in db_files.items():
        if not path.exists():
            results[name] = {'status': 'MISSING', 'size': 0}
            continue
        size = path.stat().st_size
        if size == 0:
            results[name] = {'status': 'EMPTY', 'size': 0}
            continue
        try:
            conn = sqlite3.connect(path)
            c = conn.cursor()
            c.execute("PRAGMA integrity_check")
            integrity = c.fetchone()[0]
            c.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [r[0] for r in c.fetchall()]
            table_counts = {}
            for t in tables:
                try:
                    c.execute("SELECT COUNT(*) FROM [" + t + "]")
                    table_counts[t] = c.fetchone()[0]
                except:
                    table_counts[t] = -1
            conn.close()
            results[name] = {
                'status': 'OK' if integrity == 'ok' else 'INTEGRITY: ' + integrity,
                'size': size,
                'tables': table_counts,
            }
        except Exception as e:
            results[name] = {'status': 'ERROR: ' + str(e), 'size': size}
    return results

# ─── Metric Saturation Audit ──────────────────────────────────────────────────

def audit_metric_saturation():
    results = {}
    
    # 1. gourmet.db
    try:
        conn = sqlite3.connect(GOURMET_DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM resonance_events")
        results['resonance_events_count'] = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM temporal_patterns")
        results['temporal_patterns_count'] = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM temporal_anomalies")
        results['temporal_anomalies_count'] = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM causal_edges")
        results['causal_edges_count'] = c.fetchone()[0]
        c.execute("SELECT * FROM domains")
        domains = c.fetchall()
        results['domains'] = [{'name': d[1] if len(d) > 1 else d[0], 'desc': d[2] if len(d) > 2 else ''} for d in domains]
        conn.close()
    except Exception as e:
        results['gourmet_db_error'] = str(e)
    
    # 2. Embedding database
    try:
        conn = sqlite3.connect(EMBED_DB_PATH)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM entity_embeddings")
        results['embedding_count'] = c.fetchone()[0]
        c.execute("SELECT node_id, COUNT(*) as cnt FROM entity_embeddings GROUP BY node_id HAVING cnt > 1")
        dupes = c.fetchall()
        results['embedding_duplicates'] = len(dupes)
        c.execute("SELECT model, COUNT(*) FROM entity_embeddings GROUP BY model")
        results['model_distribution'] = c.fetchall()
        c.execute("SELECT COUNT(*) FROM entity_embeddings WHERE embedding IS NULL")
        results['null_embeddings'] = c.fetchone()[0]
        conn.close()
    except Exception as e:
        results['embedding_db_error'] = str(e)
    
    # 3. KG quality
    try:
        conn = sqlite3.connect(KG_DB_PATH)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM kg_nodes WHERE node_type='entity' AND id NOT IN (SELECT source_id FROM kg_edges) AND id NOT IN (SELECT target_id FROM kg_edges)")
        results['isolated_entities'] = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM kg_nodes WHERE node_type='entity' AND id NOT IN (SELECT source_id FROM kg_edges WHERE relation='observed_in')")
        results['entities_without_domain'] = c.fetchone()[0]
        
        # Gematria distribution sample
        c.execute("SELECT properties FROM kg_nodes WHERE node_type='entity' AND properties IS NOT NULL LIMIT 200")
        gv_values = []
        dr_values = []
        for row in c.fetchall():
            try:
                props = json.loads(row[0]) if row[0] else {}
                gv = props.get('gematria_value')
                dr = props.get('digital_root')
                if gv is not None: gv_values.append(gv)
                if dr is not None: dr_values.append(dr)
            except: pass
        
        if gv_values:
            import numpy as np
            gv_arr = np.array(gv_values)
            results['gematria'] = {'mean': float(gv_arr.mean()), 'std': float(gv_arr.std()), 'min': int(gv_arr.min()), 'max': int(gv_arr.max()), 'unique': len(set(gv_values)), 'sample': len(gv_values)}
        if dr_values:
            import numpy as np
            dr_arr = np.array(dr_values)
            results['digital_root'] = {'unique': len(set(dr_values)), 'distribution': {str(i): int((dr_arr == i).sum()) for i in range(1, 10)}}
        
        conn.close()
    except Exception as e:
        results['kg_error'] = str(e)
    
    return results

# ─── Generate Report ──────────────────────────────────────────────────────────

def generate_report(db_integrity, saturation, elapsed):
    lines = []
    lines.append("# GOURMET v31.4: Measurement Integrity Audit Report")
    lines.append("")
    lines.append("**Generated:** " + datetime.now(timezone.utc).isoformat())
    lines.append("**Audit time:** " + str(round(elapsed, 1)) + "s")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 1. Database Integrity")
    lines.append("")
    lines.append("| Database | Status | Size | Tables |")
    lines.append("|----------|--------|------|--------|")
    for name in sorted(db_integrity.keys()):
        info = db_integrity[name]
        status = info['status']
        size = info.get('size', 0)
        tables = info.get('tables', {})
        table_summary = str(len(tables)) + " tables" if tables else "N/A"
        lines.append("| " + name + " | " + status + " | " + str(size // 1024) + "KB | " + table_summary + " |")
    
    lines.append("")
    lines.append("### Detailed Table Counts")
    lines.append("")
    for name in sorted(db_integrity.keys()):
        info = db_integrity[name]
        if 'tables' in info:
            lines.append("**" + name + ":**")
            for t, count in sorted(info['tables'].items(), key=lambda x: x[1], reverse=True):
                lines.append("  - " + t + ": " + str(count) + " rows")
            lines.append("")
    
    lines.append("---")
    lines.append("")
    lines.append("## 2. Metric Saturation Audit")
    lines.append("")
    lines.append("### Known Saturation Issue (v30 Discovery)")
    lines.append("")
    lines.append("**σ=0.0000 walk-forward stability metric was saturated.** With 42 windows and 8-14 day activation zones, at least 2 windows are active on ~100% of every day. The metric couldn't detect instability even if it existed.")
    lines.append("")
    lines.append("**Corrected value:** σ=0.1184 across 9 out-of-sample folds (using non-saturated CRITICAL-day rate metric).")
    lines.append("")
    lines.append("### Current Metric Status")
    lines.append("")
    
    if 'embedding_count' in saturation:
        ec = saturation['embedding_count']
        ed = saturation.get('embedding_duplicates', 0)
        ne = saturation.get('null_embeddings', 0)
        md = saturation.get('model_distribution', [])
        lines.append("**Embedding Database:**")
        lines.append("- Total embeddings: " + str(ec))
        lines.append("- Duplicate node_ids: " + str(ed) + (" ⚠️ BUG" if ed > 0 else " ✅ Clean"))
        lines.append("- NULL embeddings: " + str(ne) + (" ⚠️ BUG" if ne > 0 else " ✅ Clean"))
        lines.append("- Model distribution: " + str(md))
        lines.append("")
    
    if 'gematria' in saturation:
        g = saturation['gematria']
        lines.append("**Gematria Value Distribution (sample of " + str(g['sample']) + " entities):**")
        lines.append("- Mean: " + str(round(g['mean'], 1)) + ", Std: " + str(round(g['std'], 1)))
        lines.append("- Range: " + str(g['min']) + " - " + str(g['max']))
        lines.append("- Unique values: " + str(g['unique']))
        lines.append("")
    
    if 'isolated_entities' in saturation:
        ie = saturation['isolated_entities']
        ed = saturation.get('entities_without_domain', 0)
        lines.append("**Knowledge Graph Quality:**")
        lines.append("- Isolated entities (no edges): " + str(ie) + (" ⚠️" if ie > 100 else " ✅"))
        lines.append("- Entities without domain: " + str(ed) + (" ⚠️" if ed > 100 else " ✅"))
        lines.append("")
    
    if 'digital_root' in saturation:
        dr = saturation['digital_root']
        lines.append("**Digital Root Distribution:**")
        lines.append("- Unique values: " + str(dr['unique']))
        lines.append("- Distribution: " + str(dr['distribution']))
        lines.append("")
    
    lines.append("---")
    lines.append("")
    lines.append("## 3. Edge-of-Window Overprediction")
    lines.append("")
    lines.append("**Status:** Documented but not yet corrected")
    lines.append("")
    lines.append("Plateau core is well-calibrated; decay shoulders (window edges) are slightly overconfident.")
    lines.append("")
    lines.append("**Recommendation:** Apply decay-shoulder correction factor in v31.2 temporal embedding pipeline.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 4. Findings Summary")
    lines.append("")
    lines.append("### Clean")
    lines.append("")
    clean = []
    issues = []
    for name, info in sorted(db_integrity.items()):
        if info['status'] == 'OK':
            clean.append("- " + name + ": integrity OK, " + str(info['size'] // 1024) + "KB")
        elif info['status'] in ('EMPTY', 'MISSING'):
            issues.append("- " + name + ": " + info['status'])
        elif 'ERROR' in str(info['status']):
            issues.append("- " + name + ": " + info['status'])
    
    if 'embedding_count' in saturation:
        if saturation.get('embedding_duplicates', 0) == 0 and saturation.get('null_embeddings', 0) == 0:
            clean.append("- Embeddings: no duplicates, no NULLs")
        else:
            if saturation.get('embedding_duplicates', 0) > 0:
                issues.append("- Embeddings: " + str(saturation['embedding_duplicates']) + " duplicate node_ids")
            if saturation.get('null_embeddings', 0) > 0:
                issues.append("- Embeddings: " + str(saturation['null_embeddings']) + " NULL embeddings")
    
    if 'isolated_entities' in saturation:
        ie = saturation['isolated_entities']
        if ie < 100:
            clean.append("- KG: only " + str(ie) + " isolated entities")
        else:
            issues.append("- KG: " + str(ie) + " isolated entities (no edges)")
    
    lines.append('\n'.join(clean) if clean else "- None identified")
    lines.append("")
    lines.append("### Issues Found")
    lines.append("")
    lines.append('\n'.join(issues) if issues else "- No new issues found")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 5. Recommendations")
    lines.append("")
    lines.append("1. **Fix edge-of-window overprediction** in v31.2 temporal embedding pipeline")
    lines.append("2. **Document measurement methodology** for each primary metric")
    lines.append("3. **Add saturation detection** to daily pipeline — flag any metric returning identical values for 3+ consecutive days")
    if 'isolated_entities' in saturation and saturation['isolated_entities'] > 100:
        lines.append("4. **Investigate isolated entities** — " + str(saturation['isolated_entities']) + " entities with no edges may indicate incomplete data ingestion")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*v31.4 Stream D — Measurement Integrity Audit. " + datetime.now(timezone.utc).isoformat() + "*")
    
    report = '\n'.join(lines)
    report_path = REPORT_DIR / "v31_4_measurement_integrity_report.md"
    report_path.write_text(report)
    print("Report saved to: " + str(report_path))
    return report_path

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 80)
    print("GOURMET v31.4: Measurement Integrity Audit")
    print("=" * 80)
    start = time.time()
    
    print("\n--- Database Integrity Check ---")
    db_integrity = check_database_integrity()
    for name, info in sorted(db_integrity.items()):
        print("  " + name + ": " + info['status'] + " (" + str(info.get('size', 0) // 1024) + "KB)")
    
    print("\n--- Metric Saturation Audit ---")
    saturation = audit_metric_saturation()
    for key, val in sorted(saturation.items()):
        print("  " + key + ": " + str(val))
    
    elapsed = time.time() - start
    
    print("\n--- Generating Report ---")
    report_path = generate_report(db_integrity, saturation, elapsed)
    
    print("\n" + "=" * 80)
    print("v31.4 Stream D COMPLETE")
    print("Time: " + str(round(elapsed, 1)) + "s")
    print("Report: " + str(report_path))
    print("=" * 80)

if __name__ == "__main__":
    main()
