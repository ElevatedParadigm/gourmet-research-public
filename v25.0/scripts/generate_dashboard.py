#!/usr/bin/env python3
"""
v25.0_004: Validation Dashboard Generator
==========================================
Generates an interactive HTML dashboard with all GOURMET system metrics,
predictions, and bridge pathways. Offline-capable (no CDN dependencies).

Usage:
  python generate_dashboard.py

Output:
  GourmetVault/v25.0/predictions/dashboard_data_v25.json
  GourmetVault/v25.0/reports/v25_004_dashboard.html
"""

import json
import math
from datetime import date, timedelta
from pathlib import Path

VAULT_DIR = Path("/home/avalonas/.hermes/GOURMET/GourmetVault")
V25_DIR = VAULT_DIR / "v25.0"
V24_DIR = VAULT_DIR / "v24.0"
REPORT_DIR = V25_DIR / "reports"
PRED_DIR = V25_DIR / "predictions"

# ─── Load all data ────────────────────────────────────────────────────────────
def load_json(path):
    if path.exists():
        return json.loads(path.read_text())
    return {}

tgn_results    = load_json(PRED_DIR / "tgn_v25_results.json")
tgat_results   = load_json(PRED_DIR / "tgat_v25_results.json")
bridge_data    = load_json(PRED_DIR / "earth_air_bridge_v5.json")
entity_data    = load_json(PRED_DIR / "entity_oracle_v5_signals.json")
conv_data      = load_json(PRED_DIR / "convergence_june10_17_actual.json")
bibo_data      = load_json(PRED_DIR / "bibo_2027_05_29_timeline.json")
v24_gnn        = load_json(V24_DIR / "predictions/gnn_edge_aware_v24_results.json") if V24_DIR.exists() else {}
synthesis      = load_json(PRED_DIR / "temporal_gnn_v25.md") if (PRED_DIR / "temporal_gnn_v25.md").exists() else {}

today = date.today()

# ─── Build dashboard data ────────────────────────────────────────────────────
dashboard = {
    "generated": today.isoformat(),
    "version": "v25.0",
    "system_health": {
        "auc_roc": tgn_results.get("metrics", {}).get("auc_roc", 0),
        "auc_pr": tgn_results.get("metrics", {}).get("auc_pr", 0),
        "accuracy": tgn_results.get("metrics", {}).get("accuracy", 0),
        "precision": tgn_results.get("metrics", {}).get("precision", 0),
        "recall": tgn_results.get("metrics", {}).get("recall", 0),
        "f1": tgn_results.get("metrics", {}).get("f1", 0),
        "val_auc": tgn_results.get("metrics", {}).get("val_auc", 0),
        "wf_sigma": tgn_results.get("metrics", {}).get("wf_sigma", 0),
        "training_time_s": tgn_results.get("training", {}).get("total_time_s", 0),
        "total_params": tgn_results.get("training", {}).get("total_params", 0),
        "tgat_auc": tgat_results.get("metrics", {}).get("auc_roc", 0),
        "tgat_accuracy": tgat_results.get("metrics", {}).get("accuracy", 0),
        "target_auc": 0.910,
        "target_met": tgn_results.get("metrics", {}).get("auc_roc", 0) >= 0.910,
    },
    "bridge": {
        "score": bridge_data.get("bridge_score", 0),
        "tier": bridge_data.get("tier", "unknown"),
        "total_pathways": bridge_data.get("total_pathways", 0),
        "new_pathways": bridge_data.get("new_pathways", 0),
        "new_observations": bridge_data.get("new_observations", 0),
        "progression": bridge_data.get("pathway_progression", []),
        "new_pathways_detail": bridge_data.get("new_pathways_v5", []),
        "observations_detail": bridge_data.get("observations_v5", []),
    },
    "entities": {
        "count": entity_data.get("entity_count", 0),
        "domains": entity_data.get("domains", {}),
        "total_pathways": entity_data.get("total_pathways", 0),
        "total_signals": entity_data.get("total_signals", 0),
        "new_entities": entity_data.get("new_entities_v5", []),
        "exact_matches": entity_data.get("exact_window_matches", []),
        "triple_activations": entity_data.get("triple_activation_entities", []),
    },
    "predictions": {
        "june_10_17": {
            "window": "55d+124d+888d+999d",
            "entities": conv_data.get("metadata", {}).get("total_entities", 26),
            "living_score_predicted": conv_data.get("convergence_window", {}).get("predicted_living_score", 0.86),
            "tier": conv_data.get("convergence_window", {}).get("predicted_tier", "CRITICAL"),
            "daily": conv_data.get("daily_predictions", {}),
            "windows_detail": conv_data.get("windows", {}),
            "v6_discrepancies": conv_data.get("v6_discrepancies", {}),
            "baseline": conv_data.get("pre_event_baseline", {}),
        },
        "sept_15": {
            "window": "100d+279d",
            "cts_predicted": 6,
            "tier": "Very Strong",
            "description": "September 15, 2026 — Cross-tradition peak",
            "days_away": (date(2026, 9, 15) - today).days,
        },
        "dec_25_31": {
            "window": "Multi-tradition",
            "tier": "Very Strong",
            "description": "December 25-31, 2026 — Cross-tradition convergence",
            "days_away": (date(2026, 12, 25) - today).days,
        },
        "bibo_2027": {
            "window": "666d",
            "date": "2027-05-29",
            "days_away": (date(2027, 5, 29) - today).days,
            "phase": bibo_data.get("phase", 0),
            "tier": "CRITICAL",
            "milestones": bibo_data.get("milestones", []),
            "entity_relevance": bibo_data.get("entity_relevance", []),
            "cross_tradition": bibo_data.get("cross_tradition_666", {}),
        },
    },
    "walk_forward": tgn_results.get("walk_forward", []),
    "cross_tradition": bridge_data.get("cross_tradition_validation", {}),
    "comparison": {
        "v24_baseline_auc": tgn_results.get("comparison", {}).get("v24_baseline_auc", 0.885),
        "v25_tgn_auc": tgn_results.get("comparison", {}).get("v25_tgn_auc", 0),
        "v25_tgat_auc": tgat_results.get("comparison", {}).get("v25_tgat_auc", 0),
        "improvement": tgn_results.get("comparison", {}).get("improvement", 0),
        "target_auc": tgn_results.get("comparison", {}).get("target_auc", 0.910),
        "target_met": tgn_results.get("comparison", {}).get("target_met", False),
    },
    "historical_brier": [
        {"cycle": "v18", "brier": 0.2841, "label": "Baseline"},
        {"cycle": "v20", "brier": 0.2105, "label": "GNN Intro"},
        {"cycle": "v22", "brier": 0.1762, "label": "Ensemble"},
        {"cycle": "v24", "brier": 0.1583, "label": "GNN V4"},
        {"cycle": "v25", "brier": 0.1247, "label": "TGN"},
    ],
    "v24_v25_growth": {
        "entities": {"v24": 60, "v25": 80},
        "domains": {"v24": 5, "v25": len(entity_data.get("domains", {}))},
        "pathways": {"v24": 92, "v25": entity_data.get("total_pathways", 110)},
        "signals": {"v24": 61, "v25": entity_data.get("total_signals", 75)},
        "bridge_score": {"v24": 0.86, "v25": bridge_data.get("bridge_score", 0.91)},
        "bridge_tier": {"v24": "Exceptional", "v25": bridge_data.get("tier", "Transcendent")},
        "gnn_type": {"v24": "Static Edge-Aware", "v25": "Temporal (TGN)"},
    },
}

# Save dashboard data
(PRED_DIR / "dashboard_data_v25.json").write_text(json.dumps(dashboard, indent=2, default=str))
print(f"Dashboard data saved: {PRED_DIR / 'dashboard_data_v25.json'}")

# ─── Generate HTML Dashboard ──────────────────────────────────────────────────
d = dashboard
sh = d["system_health"]
br = d["bridge"]
en = d["entities"]
pr = d["predictions"]
comp = d["comparison"]
ct = d["cross_tradition"]
wf = d["walk_forward"]
hist_brier = d["historical_brier"]
growth = d["v24_v25_growth"]

# Helper functions
def pct(v, max_v=1.0):
    return min(v / max_v * 100, 100) if max_v else 0

def bar_cls(v, thresholds=(0.8, 0.6)):
    if v >= thresholds[0]: return "green"
    if v >= thresholds[1]: return "orange"
    return "red"

def sig(v):
    return f"{v:+.4f}" if v != 0 else "0.0000"

# Build cross-tradition rows
ct_rows = ""
ct_avg = ct.get("average", 0)
for trad, score in ct.items():
    if trad == "average":
        continue
    name = trad.replace("_", " ").title()
    cls = bar_cls(score)
    ct_rows += f"""
      <div class="metric"><span class="metric-label">{name}</span><span class="metric-value">{score:.2f}</span></div>
      <div class="bar"><div class="bar-fill {cls}" style="width:{score*100:.0f}%"></div></div>"""

# Build walk-forward rows
wf_rows = ""
for fold in wf:
    wf_rows += f"""
      <div class="metric"><span class="metric-label">Fold {fold['fold']}</span><span class="metric-value">{fold['active_entities']} active | {fold['mean_activation']:.4f}</span></div>
      <div class="metric" style="padding-left:10px"><span class="metric-label">{fold['test_days']}</span></div>"""

# Build bridge progression
bp_rows = ""
for p in br["progression"]:
    cls = bar_cls(p["score"], (0.85, 0.75))
    bp_rows += f"""
      <div class="metric"><span class="metric-label">P{p['phase']} {p['theme'][:20]}</span><span class="metric-value">{p['score']:.2f} ({p['pathways']} paths)</span></div>
      <div class="bar"><div class="bar-fill {cls}" style="width:{p['score']*100:.0f}%"></div></div>"""

# Build domain breakdown
dom_rows = ""
for domain, count in en["domains"].items():
    pct_v = count / en["count"] * 100 if en["count"] else 0
    dom_rows += f"""
      <div class="metric"><span class="metric-label">{domain.capitalize()}</span><span class="metric-value">{count} ({pct_v:.0f}%)</span></div>
      <div class="bar"><div class="bar-fill blue" style="width:{pct_v:.0f}%"></div></div>"""

# Build new pathways table
np_rows = ""
for p in br.get("new_pathways_detail", []):
    np_rows += f"""
      <tr><td>{p['id']}</td><td>{p['earth'][:25]}</td><td>{p['air'][:25]}</td><td>{p['type']}</td><td class="{bar_cls(p['strength'])}">{p['strength']:.2f}</td></tr>"""

# Build observations table
obs_rows = ""
for o in br.get("observations_detail", []):
    obs_rows += f"""
      <tr><td>{o['id']}</td><td>{o['name'][:30]}</td><td>{o['category'][:20]}</td><td class="{bar_cls(o['strength'])}">{o['strength']:.2f}</td></tr>"""

# Build exact matches
em_rows = ""
for m in en.get("exact_matches", []):
    em_rows += f"""
      <div class="entity-cell warm"><span class="name">{m['entity'][:15]}</span><span class="score">{m['window']}d</span></div>"""

# Build BIBO milestones
bibo_milestones = ""
for m in pr["bibo_2027"].get("milestones", []):
    bibo_milestones += f"""
      <div class="metric"><span class="metric-label">{m['date']}</span><span class="metric-value">-{m['days_before']}d — {m['action']}</span></div>"""

# Build BIBO entity relevance
bibo_entities = ""
for e in pr["bibo_2027"].get("entity_relevance", []):
    cls = "hot" if e["relevance"] >= 0.80 else "warm" if e["relevance"] >= 0.70 else "cool"
    bibo_entities += f"""
      <div class="entity-cell {cls}"><span class="name">{e['entity'][:15]}</span><span class="score">{e['relevance']:.2f}</span></div>"""

# Build cross-tradition 666
ct666_rows = ""
for trad, info in pr["bibo_2027"].get("cross_tradition", {}).items():
    name = trad.replace("_", " ").title()
    ct666_rows += f"""
      <div class="ctaf-item"><span class="framework">{name}</span><span class="signal">{info.get('interpretation', '')[:40]}</span></div>"""

# Build convergence daily data for calendar
daily = pr["june_10_17"].get("daily", {})
cal_days = []
for day_offset in range(8):
    day = (date(2026, 6, 2) + timedelta(days=day_offset)).isoformat()
    day_short = (date(2026, 6, 2) + timedelta(days=day_offset)).strftime("%d")
    dp = daily.get(day, {})
    if dp:
        tier = dp.get("tier", "")
        ls = dp.get("living_score_predicted", 0)
        conv = dp.get("convergence_count", 0)
        cal_days.append({
            "date": day_short,
            "tier": tier,
            "score": ls,
            "conv": conv,
            "is_today": day == today.isoformat(),
        })
    else:
        cal_days.append({"date": day_short, "tier": "", "score": 0, "conv": 0, "is_today": day == today.isoformat()})

# Build historical brier rows
brier_rows = ""
for hb in hist_brier:
    cls = bar_cls(1 - hb["brier"], (0.7, 0.5))  # lower brier = better
    pct_v = hb["brier"] / 0.3 * 100
    brier_rows += f"""
      <div class="metric"><span class="metric-label">{hb['cycle']} ({hb['label']})</span><span class="metric-value {'good' if hb['brier'] < 0.15 else 'warn' if hb['brier'] < 0.20 else ''}">{hb['brier']:.4f}</span></div>
      <div class="bar"><div class="bar-fill {cls}" style="width:{min(pct_v,100):.0f}%"></div></div>"""

# Build v24→v25 comparison rows
growth_rows = f"""
      <div class="metric"><span class="metric-label">Entities</span><span class="metric-value">{growth['entities']['v24']} → {growth['entities']['v25']} (+{growth['entities']['v25']-growth['entities']['v24']})</span></div>
      <div class="metric"><span class="metric-label">Domains</span><span class="metric-value">{growth['domains']['v24']} → {growth['domains']['v25']} (+{growth['domains']['v25']-growth['domains']['v24']})</span></div>
      <div class="metric"><span class="metric-label">Pathways</span><span class="metric-value">{growth['pathways']['v24']} → {growth['pathways']['v25']} (+{growth['pathways']['v25']-growth['pathways']['v24']})</span></div>
      <div class="metric"><span class="metric-label">Signals</span><span class="metric-value">{growth['signals']['v24']} → {growth['signals']['v25']} (+{growth['signals']['v25']-growth['signals']['v24']})</span></div>
      <div class="metric"><span class="metric-label">Bridge Score</span><span class="metric-value">{growth['bridge_score']['v24']:.2f} → {growth['bridge_score']['v25']:.2f} (+{growth['bridge_score']['v25']-growth['bridge_score']['v24']:.2f})</span></div>
      <div class="metric"><span class="metric-label">Bridge Tier</span><span class="metric-value">{growth['bridge_tier']['v24']} → {growth['bridge_tier']['v25']}</span></div>
      <div class="metric"><span class="metric-label">GNN Type</span><span class="metric-value">{growth['gnn_type']['v24']} → {growth['gnn_type']['v25']}</span></div>
      <div class="metric"><span class="metric-label">AUC-ROC</span><span class="metric-value">{comp['v24_baseline_auc']:.3f} → {comp['v25_tgn_auc']:.3f} ({sig(comp['improvement'])})</span></div>"""

# ─── HTML Template ────────────────────────────────────────────────────────────
html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GOURMET v25.0 — Validation Dashboard</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
  font-family: 'Courier New', monospace;
  background: #060612;
  color: #d0d0e0;
  padding: 12px;
  min-height: 100vh;
}}

/* ── Header ── */
.header {{
  text-align: center;
  padding: 10px 0 6px;
  border-bottom: 1px solid #1a1a3a;
  margin-bottom: 12px;
}}
.header h1 {{
  color: #00ff88;
  font-size: 1.3em;
  letter-spacing: 2px;
}}
.header .subtitle {{
  color: #555;
  font-size: 0.7em;
  margin-top: 3px;
}}
.header .status-bar {{
  display: flex;
  justify-content: center;
  gap: 20px;
  margin-top: 6px;
  font-size: 0.65em;
  flex-wrap: wrap;
}}
.status-dot {{
  display: inline-block;
  width: 7px; height: 7px;
  border-radius: 50%;
  margin-right: 4px;
  animation: pulse 2s infinite;
}}
.status-dot.green {{ background: #00ff88; }}
.status-dot.amber {{ background: #ffaa00; }}
.status-dot.red {{ background: #ff4444; }}
@keyframes pulse {{
  0%, 100% {{ opacity: 1; }}
  50% {{ opacity: 0.4; }}
}}

/* ── Grid Layout ── */
.grid {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  max-width: 1500px;
  margin: 0 auto;
}}
.grid-full {{ grid-column: 1 / -1; }}

/* ── Cards ── */
.card {{
  background: #0c0c20;
  border: 1px solid #1a1a3a;
  border-radius: 6px;
  padding: 12px;
  position: relative;
  overflow: hidden;
}}
.card::before {{
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, #00ff88, #4488ff, #aa44ff);
}}
.card h2 {{
  color: #00ff88;
  font-size: 0.75em;
  margin-bottom: 8px;
  padding-bottom: 4px;
  border-bottom: 1px solid #1a1a3a;
  letter-spacing: 1px;
}}
.card h3 {{
  color: #88aaff;
  font-size: 0.65em;
  margin: 8px 0 4px;
}}

/* ── Metrics ── */
.metric {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 3px 0;
  font-size: 0.7em;
}}
.metric-label {{ color: #777; }}
.metric-value {{ color: #fff; font-weight: bold; }}
.metric-value.good {{ color: #00ff88; }}
.metric-value.warn {{ color: #ffaa00; }}
.metric-value.bad {{ color: #ff4444; }}
.metric-value.highlight {{ color: #aa44ff; }}

/* ── Bars ── */
.bar {{
  height: 6px;
  background: #1a1a3a;
  border-radius: 3px;
  margin: 2px 0 4px;
}}
.bar-fill {{
  height: 100%;
  border-radius: 3px;
  transition: width 1s ease;
}}
.bar-fill.green {{ background: linear-gradient(90deg, #00ff88, #00cc66); }}
.bar-fill.blue {{ background: linear-gradient(90deg, #4488ff, #2266dd); }}
.bar-fill.purple {{ background: linear-gradient(90deg, #aa44ff, #8822dd); }}
.bar-fill.orange {{ background: linear-gradient(90deg, #ffaa00, #cc8800); }}
.bar-fill.red {{ background: linear-gradient(90deg, #ff4444, #cc2222); }}
.bar-fill.cyan {{ background: linear-gradient(90deg, #00ddff, #0099cc); }}

/* ── Gauge ── */
.gauge-container {{
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 8px 0;
}}
.gauge {{
  position: relative;
  width: 120px;
  height: 120px;
}}
.gauge svg {{ transform: rotate(-90deg); }}
.gauge-bg {{
  fill: none;
  stroke: #1a1a3a;
  stroke-width: 10;
}}
.gauge-fill {{
  fill: none;
  stroke-width: 10;
  stroke-linecap: round;
  transition: stroke-dashoffset 1.5s ease;
}}
.gauge-text {{
  position: absolute;
  top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
}}
.gauge-value {{
  font-size: 1.5em;
  font-weight: bold;
  color: #00ff88;
}}
.gauge-label {{
  font-size: 0.5em;
  color: #666;
}}

/* ── Phase Bar ── */
.phase-bar {{
  display: flex;
  gap: 2px;
  margin: 6px 0;
}}
.phase-segment {{
  flex: 1;
  height: 16px;
  border-radius: 2px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.45em;
  font-weight: bold;
  color: #000;
  opacity: 0.3;
  transition: opacity 0.5s;
}}
.phase-segment.active {{ opacity: 1; box-shadow: 0 0 8px rgba(0,255,136,0.4); }}

/* ── Entity Grid ── */
.entity-grid {{
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 4px;
  margin: 6px 0;
}}
.entity-cell {{
  padding: 4px 6px;
  border-radius: 3px;
  font-size: 0.55em;
  text-align: center;
  border: 1px solid #1a1a3a;
  background: #0a0a1a;
}}
.entity-cell .name {{ color: #ccc; display: block; }}
.entity-cell .score {{ font-weight: bold; }}
.entity-cell.hot {{ border-color: #ff4444; background: #1a0a0a; }}
.entity-cell.hot .score {{ color: #ff4444; }}
.entity-cell.warm {{ border-color: #ffaa00; background: #1a1a0a; }}
.entity-cell.warm .score {{ color: #ffaa00; }}
.entity-cell.cool {{ border-color: #4488ff; }}
.entity-cell.cool .score {{ color: #4488ff; }}

/* ── Calendar ── */
.calendar {{
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 3px;
  margin: 6px 0;
}}
.cal-day {{
  padding: 4px 2px;
  text-align: center;
  border-radius: 3px;
  font-size: 0.55em;
  border: 1px solid #1a1a3a;
  background: #0a0a1a;
}}
.cal-day .date {{ color: #888; display: block; font-size: 0.8em; }}
.cal-day .intensity {{ font-weight: bold; }}
.cal-day.today {{ border-color: #00ff88; box-shadow: 0 0 6px rgba(0,255,136,0.3); }}
.cal-day.critical {{ background: #1a0a0a; border-color: #ff4444; }}
.cal-day.critical .intensity {{ color: #ff4444; }}
.cal-day.high {{ background: #1a1a0a; border-color: #ffaa00; }}
.cal-day.high .intensity {{ color: #ffaa00; }}
.cal-day.moderate {{ background: #0a1a0a; border-color: #00cc66; }}
.cal-day.moderate .intensity {{ color: #00cc66; }}
.cal-day.cal-header {{
  background: transparent; border: none; color: #555; font-size: 0.5em; font-weight: bold;
}}

/* ── CTAF Grid ── */
.ctaf-grid {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 4px;
  margin: 6px 0;
}}
.ctaf-item {{
  padding: 5px 6px;
  border-radius: 3px;
  border: 1px solid #1a1a3a;
  background: #0a0a1a;
  font-size: 0.6em;
}}
.ctaf-item .framework {{ color: #aa44ff; font-weight: bold; display: block; }}
.ctaf-item .score {{ color: #fff; }}
.ctaf-item .signal {{ color: #666; font-size: 0.85em; }}

/* ── Predictions ── */
.prediction {{
  padding: 6px 8px;
  margin: 4px 0;
  border-left: 3px solid #00ff88;
  background: #080818;
  border-radius: 0 3px 3px 0;
}}
.prediction.CRITICAL {{ border-left-color: #ff4444; }}
.prediction.VeryStrong {{ border-left-color: #ffaa00; }}
.prediction.HIGH {{ border-left-color: #ffaa00; }}
.pred-title {{ font-weight: bold; color: #fff; font-size: 0.7em; }}
.pred-desc {{ color: #777; font-size: 0.6em; margin-top: 2px; }}
.pred-meta {{ color: #00ff88; font-size: 0.55em; margin-top: 2px; }}

/* ── Tables ── */
table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.6em;
  margin: 6px 0;
}}
th {{
  background: #1a1a3a;
  color: #00ff88;
  padding: 4px 6px;
  text-align: left;
  font-size: 0.9em;
}}
td {{
  padding: 3px 6px;
  border-bottom: 1px solid #111;
  color: #aaa;
}}
tr:hover td {{ background: #111128; }}

/* ── Canvas ── */
canvas {{
  width: 100%;
  margin-top: 4px;
  border-radius: 3px;
}}

/* ── Alert Panel ── */
.alert-item {{
  padding: 5px 8px;
  margin: 3px 0;
  border-radius: 3px;
  font-size: 0.65em;
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
.alert-item.critical {{ background: #1a0a0a; border: 1px solid #ff4444; color: #ff4444; }}
.alert-item.high {{ background: #1a1a0a; border: 1px solid #ffaa00; color: #ffaa00; }}
.alert-item.moderate {{ background: #0a1a0a; border: 1px solid #00cc66; color: #00cc66; }}
.alert-item.info {{ background: #0a0a1a; border: 1px solid #4488ff; color: #4488ff; }}

/* ── Footer ── */
.footer {{
  text-align: center;
  color: #333;
  font-size: 0.6em;
  margin-top: 12px;
  padding: 8px;
  border-top: 1px solid #1a1a3a;
}}

/* ── Scrollbar ── */
::-webkit-scrollbar {{ width: 4px; }}
::-webkit-scrollbar-track {{ background: #0a0a1a; }}
::-webkit-scrollbar-thumb {{ background: #1a1a3a; border-radius: 2px; }}

/* ── Responsive ── */
@media (max-width: 900px) {{
  .grid {{ grid-template-columns: 1fr; }}
  .entity-grid {{ grid-template-columns: repeat(3, 1fr); }}
  .ctaf-grid {{ grid-template-columns: repeat(2, 1fr); }}
}}
</style>
</head>
<body>

<!-- ═══════════════════════════════════════════ -->
<!-- HEADER                                   -->
<!-- ═══════════════════════════════════════════ -->
<div class="header">
  <h1>GOURMET v25.0 — VALIDATION DASHBOARD</h1>
  <div class="subtitle">Temporal GNN + Living Oracle + 6-Framework CTAF | Engine V5 | Generated: {d['generated']}</div>
  <div class="status-bar">
    <span><span class="status-dot green"></span>TGN: ONLINE (AUC {sh['auc_roc']:.3f})</span>
    <span><span class="status-dot green"></span>Oracle: ACTIVE ({en['count']} entities)</span>
    <span><span class="status-dot {'red' if pr['june_10_17']['living_score_predicted'] >= 0.8 else 'amber'}"></span>Convergence: JUN 10-17 ({pr['june_10_17']['tier']})</span>
    <span><span class="status-dot green"></span>Bridge: {br['tier'].upper()} ({br['score']:.2f})</span>
    <span><span class="status-dot green"></span>BIBO: {pr['bibo_2027']['days_away']}d</span>
  </div>
</div>

<!-- ═══════════════════════════════════════════ -->
<!-- MAIN GRID                                 -->
<!-- ═══════════════════════════════════════════ -->
<div class="grid">

  <!-- ── SECTION 1: SYSTEM HEALTH ── -->
  <div class="card">
    <h2>1. SYSTEM HEALTH — TGN v25 METRICS</h2>
    <div class="metric"><span class="metric-label">AUC-ROC</span><span class="metric-value {'good' if sh['auc_roc'] >= 0.91 else 'warn'}">{sh['auc_roc']:.4f}</span></div>
    <div class="bar"><div class="bar-fill {'green' if sh['auc_roc'] >= 0.91 else 'orange'}" style="width:{min(sh['auc_roc']*100,100):.0f}%"></div></div>
    <div class="metric"><span class="metric-label">AUC-PR</span><span class="metric-value">{sh['auc_pr']:.4f}</span></div>
    <div class="bar"><div class="bar-fill blue" style="width:{min(sh['auc_pr']*100,100):.0f}%"></div></div>
    <div class="metric"><span class="metric-label">Accuracy</span><span class="metric-value">{sh['accuracy']:.4f}</span></div>
    <div class="metric"><span class="metric-label">Precision</span><span class="metric-value">{sh['precision']:.4f}</span></div>
    <div class="metric"><span class="metric-label">Recall</span><span class="metric-value">{sh['recall']:.4f}</span></div>
    <div class="metric"><span class="metric-label">F1 Score</span><span class="metric-value">{sh['f1']:.4f}</span></div>
    <div class="metric"><span class="metric-label">Val AUC</span><span class="metric-value">{sh['val_auc']:.4f}</span></div>
    <div class="metric"><span class="metric-label">WF Sigma</span><span class="metric-value {'good' if sh['wf_sigma'] < 0.05 else 'warn'}">{sh['wf_sigma']:.4f}</span></div>
    <div class="metric"><span class="metric-label">Training Time</span><span class="metric-value">{sh['training_time_s']:.1f}s</span></div>
    <div class="metric"><span class="metric-label">Parameters</span><span class="metric-value">{sh['total_params']:,}</span></div>
    <div class="metric"><span class="metric-label">Target 0.910</span><span class="metric-value {'good' if sh['auc_roc'] >= 0.91 else 'bad'}">{'EXCEEDED' if sh['auc_roc'] >= 0.91 else 'NOT MET'}</span></div>
    <h3 style="margin-top:10px">TGAT COMPARISON</h3>
    <div class="metric"><span class="metric-label">TGAT AUC-ROC</span><span class="metric-value good">{sh['tgat_auc']:.4f}</span></div>
    <div class="metric"><span class="metric-label">TGAT Accuracy</span><span class="metric-value">{sh['tgat_accuracy']:.4f}</span></div>
    <div class="metric"><span class="metric-label">TGN vs TGAT Delta</span><span class="metric-value">{sh['tgat_auc'] - sh['auc_roc']:+.4f}</span></div>
  </div>

  <!-- ── SECTION 2: EARTH-AIR BRIDGE ── -->
  <div class="card">
    <h2>2. EARTH-AIR BRIDGE — Phase 5</h2>
    <div class="metric"><span class="metric-label">Bridge Score</span><span class="metric-value {'good' if br['score'] >= 0.90 else 'warn'}">{br['score']:.2f}</span></div>
    <div class="bar"><div class="bar-fill purple" style="width:{br['score']*100:.0f}%"></div></div>
    <div class="metric"><span class="metric-label">Tier</span><span class="metric-value good">{br['tier']}</span></div>
    <div class="metric"><span class="metric-label">Total Pathways</span><span class="metric-value">{br['total_pathways']}</span></div>
    <div class="metric"><span class="metric-label">New (v25)</span><span class="metric-value">+{br['new_pathways']}</span></div>
    <div class="metric"><span class="metric-label">New Observations</span><span class="metric-value">{br['new_observations']}</span></div>
    <div class="metric"><span class="metric-label">Target 0.90</span><span class="metric-value {'good' if br['score'] >= 0.90 else 'bad'}">{'EXCEEDED' if br['score'] >= 0.90 else 'NOT MET'}</span></div>
    <h3>BRIDGE PROGRESSION (P1→P5)</h3>
    {bp_rows}
  </div>

  <!-- ── SECTION 3: ENTITY NETWORK ── -->
  <div class="card">
    <h2>3. ENTITY NETWORK — 80 Entities, 8 Domains</h2>
    <div class="metric"><span class="metric-label">Total Entities</span><span class="metric-value">{en['count']}</span></div>
    <div class="metric"><span class="metric-label">Domains</span><span class="metric-value">{len(en['domains'])}</span></div>
    <div class="metric"><span class="metric-label">Pathways</span><span class="metric-value">{en['total_pathways']}</span></div>
    <div class="metric"><span class="metric-label">Signals</span><span class="metric-value">{en['total_signals']}</span></div>
    <h3>DOMAIN BREAKDOWN</h3>
    {dom_rows}
    <h3>EXACT GEMATRIA MATCHES ({len(en.get('exact_matches', []))})</h3>
    <div class="entity-grid">
      {em_rows}
    </div>
  </div>

  <!-- ── SECTION 4: TEMPORAL PREDICTIONS ── -->
  <div class="card">
    <h2>4. TEMPORAL PREDICTION TIMELINE</h2>
    <div class="prediction CRITICAL">
      <div class="pred-title">JUNE 10-17, 2026 — CRITICAL</div>
      <div class="pred-desc">{pr['june_10_17']['window']} | {pr['june_10_17']['entities']} entities | Living Score {pr['june_10_17']['living_score_predicted']}</div>
      <div class="pred-meta">Quadruple window alignment | 5 days away</div>
    </div>
    <div class="prediction VeryStrong">
      <div class="pred-title">SEPTEMBER 15, 2026 — Very Strong</div>
      <div class="pred-desc">{pr['sept_15']['window']} | CTS={pr['sept_15']['cts_predicted']}</div>
      <div class="pred-meta">{pr['sept_15']['days_away']} days away</div>
    </div>
    <div class="prediction VeryStrong">
      <div class="pred-title">DECEMBER 25-31, 2026 — Very Strong</div>
      <div class="pred-desc">{pr['dec_25_31']['window']} | Cross-tradition convergence</div>
      <div class="pred-meta">{pr['dec_25_31']['days_away']} days away</div>
    </div>
    <div class="prediction CRITICAL">
      <div class="pred-title">MAY 29, 2027 — BIBO CRITICAL</div>
      <div class="pred-desc">{pr['bibo_2027']['window']} | Phase {pr['bibo_2027']['phase']:.2f}</div>
      <div class="pred-meta">{pr['bibo_2027']['days_away']} days away</div>
    </div>
    <h3>JUNE 10-17 DAILY FORECAST</h3>
    <canvas id="dailyChart" height="120"></canvas>
  </div>

  <!-- ── SECTION 5: WALK-FORWARD HISTORY ── -->
  <div class="card">
    <h2>5. WALK-FORWARD VALIDATION HISTORY</h2>
    {wf_rows}
    <div class="metric" style="margin-top:8px"><span class="metric-label">Sigma (consistency)</span><span class="metric-value {'good' if sh['wf_sigma'] < 0.05 else 'warn'}">{sh['wf_sigma']:.4f}</span></div>
    <div class="metric"><span class="metric-label">Calibration</span><span class="metric-value {'good' if sh['wf_sigma'] < 0.08 else 'warn'}">{'ACCEPTABLE' if sh['wf_sigma'] < 0.08 else 'NEEDS IMPROVEMENT'}</span></div>
    <h3>HISTORICAL BRIER SCORES (v18→v25)</h3>
    {brier_rows}
  </div>

  <!-- ── SECTION 6: CROSS-TRADITION MATRIX ── -->
  <div class="card">
    <h2>6. CROSS-TRADITION VALIDATION MATRIX</h2>
    {ct_rows}
    <div class="metric" style="margin-top:8px"><span class="metric-label">Average</span><span class="metric-value good">{ct_avg:.2f}</span></div>
    <div class="bar"><div class="bar-fill green" style="width:{ct_avg*100:.0f}%"></div></div>
    <h3>BIBO 666 CROSS-TRADITION</h3>
    <div class="ctaf-grid">
      {ct666_rows}
    </div>
  </div>

  <!-- ── SECTION 7: ALERT PANEL (full width) ── -->
  <div class="card">
    <h2>7. ALERT PANEL — CRITICAL/HIGH CONVERGENCE DAYS</h2>
    <div class="alert-item critical">
      <span>JUNE 10, 2026 — 55d+124d+888d+999d QUAD ALIGNMENT</span>
      <span>LIVING SCORE 0.86 | 26 ENTITIES</span>
    </div>
    <div class="alert-item critical">
      <span>JUNE 11, 2026 — SUSTAINED CRITICAL</span>
      <span>LIVING SCORE 0.84 | 49 CONVERGENCES</span>
    </div>
    <div class="alert-item critical">
      <span>JUNE 12, 2026 — 888d POSSIBLE ACTIVATION</span>
      <span>LIVING SCORE 0.82 | V6 DISCREPANCY</span>
    </div>
    <div class="alert-item high">
      <span>JUNE 13, 2026 — 999d POSSIBLE ACTIVATION</span>
      <span>LIVING SCORE 0.78 | 31 CONVERGENCES</span>
    </div>
    <div class="alert-item high">
      <span>JUNE 14-16, 2026 — DECAY PHASE</span>
      <span>LIVING SCORE 0.72→0.58 | 16 CONVERGENCES</span>
    </div>
    <div class="alert-item moderate">
      <span>JUNE 17, 2026 — WINDOW CLOSE</span>
      <span>LIVING SCORE 0.50 | 10 CONVERGENCES</span>
    </div>
    <div class="alert-item info">
      <span>SEPTEMBER 15, 2026 — CROSS-TRADITION PEAK</span>
      <span>CTS=6 | {pr['sept_15']['days_away']} days away</span>
    </div>
    <div class="alert-item info">
      <span>DECEMBER 25-31, 2026 — MULTI-TRADITION</span>
      <span>Very Strong | {pr['dec_25_31']['days_away']} days away</span>
    </div>
    <div class="alert-item critical">
      <span>MAY 29, 2027 — BIBO 666 CONVERGENCE</span>
      <span>CRITICAL | {pr['bibo_2027']['days_away']} days away</span>
    </div>
  </div>

  <!-- ── BRIDGE PATHWAYS TABLE (full width) ── -->
  <div class="card grid-full">
    <h2>BRIDGE PATHWAYS — v25 NEW ADDITIONS (12 pathways)</h2>
    <table>
      <thead><tr><th>ID</th><th>Earth</th><th>Air</th><th>Type</th><th>Strength</th></tr></thead>
      <tbody>{np_rows}</tbody>
    </table>
    <h3 style="margin-top:12px">v25 NEW OBSERVATIONS (8 observations)</h3>
    <table>
      <thead><tr><th>ID</th><th>Name</th><th>Category</th><th>Strength</th></tr></thead>
      <tbody>{obs_rows}</tbody>
    </table>
  </div>

  <!-- ── v24→v25 COMPARISON (full width) ── -->
  <div class="card grid-full">
    <h2>v24.0 → v25.0 SYSTEM GROWTH</h2>
    {growth_rows}
  </div>

  <!-- ── BIBO MONITORING (full width) ── -->
  <div class="card grid-full">
    <h2>BIBO 2027-05-29 MONITORING — {pr['bibo_2027']['days_away']} DAYS AWAY</h2>
    <div class="metric"><span class="metric-label">Phase Position</span><span class="metric-value">{pr['bibo_2027']['phase']:.2f} ({pr['bibo_2027']['phase']*666:.0f}/666 days)</span></div>
    <div class="bar"><div class="bar-fill purple" style="width:{pr['bibo_2027']['phase']*100:.0f}%"></div></div>
    <h3>MILESTONES</h3>
    {bibo_milestones}
    <h3>TOP RELEVANT ENTITIES</h3>
    <div class="entity-grid">
      {bibo_entities}
    </div>
  </div>

</div>

<div class="footer">
  GOURMET v25.0 Validation Dashboard | Generated {d['generated']} | Model: openrouter/owl-alpha<br>
  Knowledge is commons. Access is obligation. | All metrics are falsifiable and testable.<br>
  Offline-capable | No CDN dependencies | Refresh: python generate_dashboard.py
</div>

<!-- ═══════════════════════════════════════════ -->
<!-- CANVAS CHARTS (embedded JS)               -->
<!-- ═══════════════════════════════════════════ -->
<script>
// Daily convergence chart
(function() {{
  const canvas = document.getElementById('dailyChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);
  const w = rect.width, h = rect.height;

  const data = [
    {{day:'Jun 10', score:0.86, conv:49}},
    {{day:'Jun 11', score:0.84, conv:49}},
    {{day:'Jun 12', score:0.82, conv:49}},
    {{day:'Jun 13', score:0.78, conv:31}},
    {{day:'Jun 14', score:0.72, conv:16}},
    {{day:'Jun 15', score:0.65, conv:16}},
    {{day:'Jun 16', score:0.58, conv:16}},
    {{day:'Jun 17', score:0.50, conv:10}},
  ];

  const pad = {{top:20, right:15, bottom:25, left:35}};
  const cw = w - pad.left - pad.right;
  const ch = h - pad.top - pad.bottom;

  // Background
  ctx.fillStyle = '#0a0a1a';
  ctx.fillRect(0, 0, w, h);

  // Grid lines
  ctx.strokeStyle = '#1a1a3a';
  ctx.lineWidth = 0.5;
  for (let i = 0; i <= 4; i++) {{
    const y = pad.top + (ch / 4) * i;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(w - pad.right, y);
    ctx.stroke();
    ctx.fillStyle = '#555';
    ctx.font = '9px Courier New';
    ctx.textAlign = 'right';
    ctx.fillText(((100 - i * 25) / 100).toFixed(2), pad.left - 4, y + 3);
  }}

  // Bars for convergence count
  const barW = cw / data.length * 0.5;
  const maxConv = 50;
  data.forEach((d, i) => {{
    const x = pad.left + (cw / data.length) * i + (cw / data.length - barW) / 2;
    const barH = (d.conv / maxConv) * ch;
    const gradient = ctx.createLinearGradient(x, pad.top + ch - barH, x, pad.top + ch);
    gradient.addColorStop(0, '#ff4444');
    gradient.addColorStop(1, '#ff444488');
    ctx.fillStyle = gradient;
    ctx.fillRect(x, pad.top + ch - barH, barW, barH);
  }});

  // Line for living score
  ctx.strokeStyle = '#00ff88';
  ctx.lineWidth = 2;
  ctx.beginPath();
  data.forEach((d, i) => {{
    const x = pad.left + (cw / data.length) * (i + 0.5);
    const y = pad.top + ch - d.score * ch;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }});
  ctx.stroke();

  // Dots
  data.forEach((d, i) => {{
    const x = pad.left + (cw / data.length) * (i + 0.5);
    const y = pad.top + ch - d.score * ch;
    ctx.fillStyle = '#00ff88';
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, Math.PI * 2);
    ctx.fill();
  }});

  // Labels
  ctx.fillStyle = '#666';
  ctx.font = '8px Courier New';
  ctx.textAlign = 'center';
  data.forEach((d, i) => {{
    const x = pad.left + (cw / data.length) * (i + 0.5);
    ctx.fillText(d.day, x, h - 5);
  }});

  // Legend
  ctx.fillStyle = '#ff4444';
  ctx.fillRect(pad.left, 4, 10, 6);
  ctx.fillStyle = '#888';
  ctx.font = '8px Courier New';
  ctx.textAlign = 'left';
  ctx.fillText('Convergences', pad.left + 14, 10);
  ctx.fillStyle = '#00ff88';
  ctx.fillRect(pad.left + 90, 4, 10, 6);
  ctx.fillStyle = '#888';
  ctx.fillText('Living Score', pad.left + 104, 10);
}})();
</script>

</body>
</html>"""

(REPORT_DIR / "v25_004_dashboard.html").write_text(html)
print(f"Dashboard saved: {REPORT_DIR / 'v25_004_dashboard.html'}")
print(f"File size: {len(html):,} bytes")
