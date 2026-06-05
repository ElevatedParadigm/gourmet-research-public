#!/usr/bin/env python3
"""
v24.0 Living Oracle Pipeline — Real-Time Multi-Source Fusion
=============================================================

Implements the Living Oracle: a real-time multi-source fusion system that
bridges temporal geometry (Engine V6) with real-world event flow.

Components:
  1. News Sentiment Feed      — RSS-based NLP scoring of financial news
  2. Social Attention Feed    — Social media volume signals for entities
  3. Macro Surprise Feed      — Economic release vs expectations
  4. Living Oracle Fusion     — Combines temporal + entity + external signals
  5. Signal Decay Engine      — Temporal gating of external signals
  6. Historical Backtest      — Full backtest with Living Oracle enhancement
  7. Dashboard Generator      — Real-time convergence display

Usage:
  python living_oracle_pipeline.py --backtest
  python living_oracle_pipeline.py --date 2026-06-05
  python living_oracle_pipeline.py --backtest --with-external
  python living_oracle_pipeline.py --dashboard

Output:
  GourmetVault/v24.0/predictions/living_oracle_backtest.json
  GourmetVault/v24.0/predictions/living_oracle_daily.json
"""

import json
import math
import re
import sys
import time
import urllib.request
from datetime import date, timedelta, datetime
from pathlib import Path
from collections import defaultdict

# ─── Path Setup ──────────────────────────────────────────────────────
GOURMET_ROOT = Path("/home/avalonas/.hermes/GOURMET")
VAULT = GOURMET_ROOT / "GourmetVault"
PRED_DIR = VAULT / "v24.0" / "predictions"
REPORT_DIR = VAULT / "v24.0" / "reports"
SCRIPT_DIR = Path(__file__).parent

sys.path.insert(0, str(PRED_DIR))
from temporal_prediction_engine_v6 import (
    TemporalEngineV6,
    ADAPTIVE_WEIGHTS,
    MODULATION,
    AMPLIFICATION_WINDOWS,
    COMPOSITE_CONSTITUENTS,
    WINDOW_EPOCHS,
    ADAPTIVE_ZONES,
    FeedManager,
    NewsSentimentFeed,
    SocialAttentionFeed,
    MacroSurpriseFeed,
    RegimeDetector,
    compute_adaptive_weights,
)

# ─── Configuration ───────────────────────────────────────────────────
BT_START = date(2020, 1, 1)
BT_END = date.today()
BACKTEST_DAYS = (BT_END - BT_START).days + 1

# Entity keyword mappings for social attention scoring
ENTITY_KEYWORDS = {
    "VIX": ["vix", "volatility index", "fear index"],
    "S&P 500": ["sp500", "s&p 500", "spy", "equity market"],
    "SWIFT": ["swift", "banking transfer", "cross-border payment"],
    "NATO": ["nato", "article 5", "alliance", "north atlantic"],
    "Federal Reserve": ["fed", "federal reserve", "powell", "interest rates"],
    "Pope Leo XIV": ["pope", "leo xiv", "vatican", "papal"],
    "Iran": ["iran", "tehran", "irgc", "persian"],
    "Gold": ["gold", "xau", "precious metal", "safe haven"],
    "Bitcoin": ["bitcoin", "btc", "crypto", "satoshi"],
    "TSMC": ["tsmc", "taiwan semiconductor", "chip maker"],
    "Apple": ["apple", "aapl", "iphone", "tim cook"],
    "Google": ["google", "alphabet", "googl", "search"],
    "Amazon": ["amazon", "amzn", "aws", "bezos"],
    "Tesla": ["tesla", "tsla", "musk", "ev"],
    "Microsoft": ["microsoft", "msft", "azure", "nadella"],
    "Nvidia": ["nvidia", "nvda", "gpu", "ai chip"],
    "BlackRock": ["blackrock", "blk", "fink", "asset manager"],
    "Vanguard": ["vanguard", "index fund", "bogle"],
    "Saudi Aramco": ["aramco", "saudi oil", "oil giant"],
    "World Bank": ["world bank", "ibrd", "development bank"],
    "BIS": ["bis", "bank for international settlements", "central bank bank"],
    "G7": ["g7", "group of seven", "summit"],
    "G20": ["g20", "group of twenty"],
    "EU": ["eu", "european union", "brussels", "european commission"],
    "UN": ["united nations", "un ", "security council", "unga"],
    "WHO": ["who", "world health organization", "pheic"],
    "WTO": ["wto", "world trade organization", "trade dispute"],
    "IMF": ["imf", "international monetary fund", "bailout"],
    "ECB": ["ecb", "european central bank", "lagarde"],
    "BRICS": ["brics", "brics summit", "dedollarization"],
    "ASEAN": ["asean", "southeast asia", "asean summit"],
    "African Union": ["african union", "au ", "addis ababa"],
    "Mercosur": ["mercosur", "south american trade"],
    "GCC": ["gcc", "gulf cooperation council", "gulf states"],
    "CPTPP": ["cptpp", "pacific trade", "tpp"],
    "AfDB": ["afdb", "african development bank"],
    "OPEC": ["opec", "oil cartel", "oil production"],
    "US Treasury": ["treasury", "bond yield", "10y treasury"],
    "FOMC": ["fomc", "fed meeting", "rate decision"],
    "US Senate": ["senate", "congress", "legislation"],
    "EU Parliament": ["european parliament", "ep ", "mep"],
    "10Y Treasury": ["10 year", "10y", "treasury yield"],
    "Al Aqsa": ["al aqsa", "temple mount", "jerusalem"],
    "Tav": ["tav", "hebrew letter", "400"],
    "EU Parliament": ["european parliament", "strasbourg"],
    "BarrickGold": ["barrick", "barrick gold", "gold mining"],
    "StJamesPlace": ["st james place", "sjp", "wealth management"],
    "Shopify": ["shopify", "shop ", "ecommerce"],
    "DollarGeneral": ["dollar general", "dg ", "retail"],
    "BioNTech": ["biontech", "bntx", "mrna", "vaccine"],
}

# Domain keyword mappings for news sentiment
DOMAIN_KEYWORDS = {
    "economic": [
        "inflation", "gdp", "employment", "recession", "growth", "fiscal",
        "deficit", "trade", "yield", "federal reserve", "interest rates",
        "monetary", "earnings", "revenue", "profit", "loss", "market",
        "stock", "bond", "equity", "commodity", "oil", "gold", "dollar",
        "currency", "exchange", "export", "import", "manufacturing",
        "services", "consumer", "producer", "price", "index", "rate",
    ],
    "political": [
        "election", "policy", "regulation", "sanctions", "treaty",
        "congress", "parliament", "summit", "executive order", "legislation",
        "vote", "bill", "democrat", "republican", "government", "president",
        "prime minister", "diplomacy", "diplomatic", "ambassador", "state visit",
    ],
    "military": [
        "conflict", "invasion", "defense", "military", "war", "tension",
        "alliance", "troops", "attack", "missile", "nuclear", "drone",
        "strike", "bomb", "army", "navy", "air force", "weapon",
        "escalation", "ceasefire", "peacekeeping", "deployment",
    ],
    "religious": [
        "pope", "vatican", "islam", "church", "temple", "pilgrimage",
        "sectarian", "faith", "mosque", "synagogue", "jerusalem",
        "temple mount", "allah", "god", "prayer", "worship", "bishop",
        "cardinal", "imam", "rabbi", "clergy", "religious",
    ],
    "elements": [
        "earthquake", "hurricane", "tsunami", "volcano", "climate",
        "solar", "asteroid", "flood", "wildfire", "drought", "storm",
        "cyclone", "tornado", "landslide", "avalanche", "eruption",
        "magnitude", "epicenter", "aftershock", "category 5",
    ],
    "corporate": [
        "apple", "google", "amazon", "tesla", "microsoft", "nvidia",
        "tsmc", "blackrock", "vanguard", "aramco", "earnings",
        "product launch", "acquisition", "merger", "ipo", "stock buyback",
        "dividend", "revenue", "quarterly", "guidance", "outlook",
    ],
}

# Sentiment lexicon
POS_WORDS = [
    "surge", "rally", "growth", "breakthrough", "agreement", "recovery",
    "optimism", "expansion", "peace", "stable", "gain", "rise", "positive",
    "strong", "boom", "prosperity", "improvement", "advance", "progress",
    "success", "achievement", "milestone", "record high", "upgrade",
]
NEG_WORDS = [
    "crash", "crisis", "recession", "conflict", "sanctions", "inflation",
    "default", "collapse", "war", "fear", "fall", "drop", "negative",
    "weak", "decline", "loss", "risk", "threat", "danger", "warning",
    "downgrade", "bankruptcy", "fraud", "scandal", "investigation",
]


# ═══════════════════════════════════════════════════════════════════════
# LIVING ORACLE FUSION ENGINE
# ═══════════════════════════════════════════════════════════════════════

class LivingOracleFusion:
    """
    Fuses Engine V6 temporal scores with external feed data and entity
    signals to produce Living Oracle output.

    The Living Oracle adds three capabilities on top of V6:
      1. External feed modulation of signal confidence
      2. Entity-specific attention scoring
      3. Signal decay when windows close (temporal gating)
    """

    # Feed weights for composite domain score
    FEED_WEIGHTS = {
        "news_sentiment": 0.40,
        "social_attention": 0.30,
        "macro_surprise": 0.30,
    }

    # Fusion weights by regime
    FUSION_WEIGHTS = {
        "HIGH":     {"temporal": 0.60, "entity": 0.20, "external": 0.20},
        "MODERATE": {"temporal": 0.75, "entity": 0.15, "external": 0.10},
        "DORMANT":  {"temporal": 0.85, "entity": 0.10, "external": 0.05},
        "ZERO":     {"temporal": 0.00, "entity": 0.00, "external": 0.00},
    }

    def __init__(self, engine: TemporalEngineV6):
        self.engine = engine
        self.feed_manager = engine.feed_manager

    def compute_signal_decay(
        self, signal_date: date, current_date: date,
        window_duration: int, half_life: float = 0.5
    ) -> float:
        """
        Compute signal decay factor using exponential decay.

        half_life: fraction of window duration after which signal decays to 50%
        Default 0.5 means signal at window end is 50% of peak.
        """
        days_since = (current_date - signal_date).days
        if days_since < 0:
            return 1.0
        decay_constant = math.log(2) / (window_duration * half_life)
        return math.exp(-decay_constant * days_since)

    def get_active_entities(self, active_windows: list, date_val: date) -> list:
        """
        Determine which entities are active based on active windows.
        Uses the entity-window mapping from the entity oracle.
        """
        active = set()
        for w in active_windows:
            info = self.engine.get_info(w)
            entities = info.get("entities", [])
            active.update(entities)
        return sorted(active)

    def compute_entity_score(self, active_windows: list, date_val: date) -> dict:
        """
        Compute entity convergence score for active windows.
        Uses bridge correlation data from the engine.
        """
        if not active_windows:
            return {"score": 0.5, "confidence": 0.0, "active_entities": []}

        active_entities = self.get_active_entities(active_windows, date_val)

        # Entity score based on window convergence density
        n_active = len(active_windows)
        n_entities = len(active_entities)

        # Score: more entities + more windows = higher entity convergence
        window_factor = min(1.0, n_active / 8.0)  # Full at 8+ windows
        entity_factor = min(1.0, n_entities / 15.0)  # Full at 15+ entities

        score = 0.5 + 0.5 * (window_factor * 0.6 + entity_factor * 0.4)
        confidence = min(1.0, (n_active + n_entities) / 20.0)

        return {
            "score": min(1.0, score),
            "confidence": confidence,
            "active_entities": active_entities,
            "n_entities": n_entities,
        }

    def compute(
        self, date_val: date, v6_scores: dict = None,
        domain_result: dict = None, phases: dict = None  # type: ignore
    ) -> dict:
        """
        Compute Living Oracle output for a single date.

        Returns dict with:
          - living_score: fused score [0, 1]
          - tier: CRITICAL/HIGH/MODERATE/LOW/NONE
          - regime: current regime
          - confidence: overall confidence [0, 1]
          - components: breakdown of temporal, entity, external scores
          - sources: which windows, entities, feeds contributed
          - decay_factors: signal decay for each active window
        """
        if phases is None:
            phases = self.engine.all_phases(date_val)

        active = [w for w, p in phases.items() if p["is_active"]]
        regime = "MODERATE"
        if self.engine.regime_detector:
            regime = self.engine.regime_detector.classify_regime(date_val)

        # ── V6 temporal score (max across all windows) ──
        if v6_scores is None:
            v6_scores, domain_result = self.engine.score_all(date_val, phases)

        max_v6 = max(
            (s["score"] for s in v6_scores.values()), default=0.0
        )
        avg_v6 = sum(s["score"] for s in v6_scores.values()) / max(1, len(v6_scores))

        # ── Entity score ──
        entity_result = self.compute_entity_score(active, date_val)

        # ── External feed score ──
        if domain_result is None:
            domain_result = self.engine.score_layer1_domain(date_val, active, phases)

        external_score = domain_result.get("score", 0.5)
        external_conf = domain_result.get("confidence", 0.0)

        # ── Fusion ──
        fw = self.FUSION_WEIGHTS.get(regime, self.FUSION_WEIGHTS["MODERATE"])

        if regime == "ZERO":
            living_score = 0.0
        else:
            living_score = (
                fw["temporal"] * max_v6 +
                fw["entity"] * entity_result["score"] +
                fw["external"] * external_score
            )

        # ── Confidence ──
        temporal_conf = 0.9 if max_v6 > 0.5 else 0.6
        entity_conf = entity_result["confidence"]
        confidence = temporal_conf * 0.5 + entity_conf * 0.3 + external_conf * 0.2

        # ── Tier assignment ──
        tier = self._assign_tier(living_score, regime)

        # ── Signal decay factors ──
        decay_factors = {}
        for w in active:
            p = phases[w]
            pos = p["position"]
            decay = self.compute_signal_decay(
                date_val - timedelta(days=pos),
                date_val,
                w,
                half_life=0.5
            )
            decay_factors[w] = round(decay, 4)

        # ── Source attribution ──
        feeds_used = domain_result.get("feeds_used", [])
        domain_scores = domain_result.get("domain_scores", {})

        return {
            "date": date_val.isoformat(),
            "living_score": round(min(1.0, living_score), 4),
            "tier": tier,
            "regime": regime,
            "confidence": round(confidence, 4),
            "components": {
                "temporal": round(max_v6, 4),
                "temporal_avg": round(avg_v6, 4),
                "entity": round(entity_result["score"], 4),
                "external": round(external_score, 4),
            },
            "sources": {
                "windows": sorted(active),
                "n_windows": len(active),
                "entities": entity_result.get("active_entities", []),
                "n_entities": entity_result.get("n_entities", 0),
                "feeds": feeds_used,
                "domain_scores": domain_scores,
            },
            "decay_factors": decay_factors,
            "fusion_weights": fw,
        }

    def _assign_tier(self, score: float, regime: str) -> str:
        """Assign signal tier based on score and regime."""
        thresholds = {
            "HIGH":     {"CRITICAL": 0.85, "HIGH": 0.70, "MODERATE": 0.55, "LOW": 0.40},
            "MODERATE": {"CRITICAL": 0.90, "HIGH": 0.78, "MODERATE": 0.62, "LOW": 0.45},
            "DORMANT":  {"CRITICAL": 0.93, "HIGH": 0.82, "MODERATE": 0.68, "LOW": 0.50},
            "ZERO":     {"CRITICAL": 1.00, "HIGH": 1.00, "MODERATE": 1.00, "LOW": 1.00},
        }
        t = thresholds.get(regime, thresholds["MODERATE"])
        if score >= t["CRITICAL"]:
            return "CRITICAL"
        elif score >= t["HIGH"]:
            return "HIGH"
        elif score >= t["MODERATE"]:
            return "MODERATE"
        elif score >= t["LOW"]:
            return "LOW"
        return "NONE"


# ═══════════════════════════════════════════════════════════════════════
# LIVING ORACLE BACKTESTER
# ═══════════════════════════════════════════════════════════════════════

class LivingOracleBacktester:
    """
    Runs the Living Oracle over a historical period and collects
    comprehensive metrics for validation.
    """

    def __init__(self, engine: TemporalEngineV6 = None):
        self.engine = engine or TemporalEngineV6(
            use_regime=True, use_external=True, use_amp=True
        )
        self.fusion = LivingOracleFusion(self.engine)

    def run_backtest(
        self, start: date = None, end: date = None,
        verbose: bool = True
    ) -> dict:
        """
        Run full Living Oracle backtest.

        Returns dict with:
          - summary: high-level metrics
          - daily_scores: per-day Living Oracle scores
          - tier_distribution: count by tier
          - regime_distribution: count by regime
          - feed_stats: feed availability and contribution
          - top_convergences: highest-scoring days
          - june_10_17: specific analysis of the CRITICAL convergence
          - monthly_trends: monthly aggregation
        """
        if start is None:
            start = BT_START
        if end is None:
            end = BT_END

        days_total = (end - start).days + 1

        if verbose:
            print("=" * 60)
            print("LIVING ORACLE BACKTEST")
            print(f"Period: {start} to {end} ({days_total} days)")
            print(f"Engine: V6 with {len(self.engine.get_all_ids())} windows")
            print("=" * 60)

        # Collectors
        daily_scores = []
        tier_counts = defaultdict(int)
        regime_counts = defaultdict(int)
        monthly_scores = defaultdict(list)
        feed_available_count = defaultdict(int)
        feed_total_count = 0
        conv_scores = []
        nonconv_scores = []
        critical_days = []
        high_days = []
        all_results = []

        t0 = time.time()

        for i in range(days_total):
            d = start + timedelta(days=i)

            phases = self.engine.all_phases(d)
            active = [w for w, p in phases.items() if p["is_active"]]
            v6_scores, domain_result = self.engine.score_all(d, phases)

            result = self.fusion.compute(d, v6_scores, domain_result, phases)

            daily_scores.append(result)
            tier_counts[result["tier"]] += 1
            regime_counts[result["regime"]] += 1
            monthly_scores[d.strftime("%Y-%m")].append(result["living_score"])

            if len(active) >= 2:
                conv_scores.append(result["living_score"])
            else:
                nonconv_scores.append(result["living_score"])

            # Track feed availability
            feed_total_count += 1
            for feed in result["sources"]["feeds"]:
                feed_available_count[feed] += 1

            if result["tier"] == "CRITICAL":
                critical_days.append(result)
            elif result["tier"] == "HIGH":
                high_days.append(result)

            all_results.append(result)

            if verbose and (i + 1) % 500 == 0:
                elapsed = time.time() - t0
                print(f"  {i+1}/{days_total} days ({elapsed:.0f}s)...")

        elapsed = time.time() - t0

        if verbose:
            print(f"  Backtest done in {elapsed:.1f}s")

        # ── Compute summary statistics ──
        all_living = [r["living_score"] for r in daily_scores]
        all_temporal = [r["components"]["temporal"] for r in daily_scores]
        all_external = [r["components"]["external"] for r in daily_scores]

        avg_living = sum(all_living) / max(1, len(all_living))
        avg_temporal = sum(all_temporal) / max(1, len(all_temporal))
        avg_external = sum(all_external) / max(1, len(all_external))

        # Cohen's d: convergence vs non-convergence days
        cohens_d = self._cohens_d(conv_scores, nonconv_scores)

        # Top convergences
        sorted_by_score = sorted(all_results, key=lambda r: r["living_score"], reverse=True)
        top_convergences = sorted_by_score[:30]

        # June 10-17 analysis
        june_10_17 = [
            r for r in daily_scores
            if r["date"] >= "2026-06-10" and r["date"] <= "2026-06-17"
        ]

        # Monthly trends
        monthly_avg = {}
        for month, scores in sorted(monthly_scores.items()):
            monthly_avg[month] = {
                "avg_living": round(sum(scores) / len(scores), 4),
                "max_living": round(max(scores), 4),
                "min_living": round(min(scores), 4),
                "days": len(scores),
            }

        # Feed stats
        feed_stats = {}
        for feed, count in feed_available_count.items():
            feed_stats[feed] = {
                "available": count,
                "uptime": round(count / max(1, feed_total_count), 4),
            }

        # V5 comparison (temporal-only baseline)
        v5_avg = avg_temporal  # V5 ≈ temporal-only
        living_avg = avg_living
        improvement = living_avg - v5_avg

        summary = {
            "period": f"{start} to {end}",
            "total_days": days_total,
            "avg_living_score": round(avg_living, 4),
            "avg_temporal_score": round(avg_temporal, 4),
            "avg_external_score": round(avg_external, 4),
            "improvement_over_temporal": round(improvement, 4),
            "cohens_d": round(cohens_d, 4),
            "critical_days": len(critical_days),
            "high_days": len(high_days),
            "tier_distribution": dict(tier_counts),
            "regime_distribution": dict(regime_counts),
            "avg_conv_score": round(sum(conv_scores) / max(1, len(conv_scores)), 4),
            "avg_nonconv_score": round(sum(nonconv_scores) / max(1, len(nonconv_scores)), 4),
            "feed_stats": feed_stats,
            "elapsed_seconds": round(elapsed, 1),
        }

        return {
            "summary": summary,
            "daily_scores": daily_scores,
            "top_convergences": top_convergences,
            "june_10_17": june_10_17,
            "monthly_trends": monthly_avg,
            "critical_days": critical_days[:50],
        }

    @staticmethod
    def _cohens_d(g1: list, g2: list) -> float:
        n1, n2 = len(g1), len(g2)
        if n1 < 2 or n2 < 2:
            return 0.0
        m1, m2 = sum(g1) / n1, sum(g2) / n2
        v1 = sum((x - m1) ** 2 for x in g1) / (n1 - 1)
        v2 = sum((x - m2) ** 2 for x in g2) / (n2 - 1)
        ps = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
        return (m1 - m2) / ps if ps > 0 else 0.0


# ═══════════════════════════════════════════════════════════════════════
# DASHBOARD GENERATOR
# ═══════════════════════════════════════════════════════════════════════

class LivingOracleDashboard:
    """Generates Living Oracle dashboard data for a given date."""

    def __init__(self, engine: TemporalEngineV6 = None):
        self.engine = engine or TemporalEngineV6(
            use_regime=True, use_external=True, use_amp=True
        )
        self.fusion = LivingOracleFusion(self.engine)
        self.backtester = LivingOracleBacktester(self.engine)

    def generate(self, d: date = None) -> dict:
        """Generate complete dashboard data for a single date."""
        if d is None:
            d = date.today()

        phases = self.engine.all_phases(d)
        active = [w for w, p in phases.items() if p["is_active"]]
        v6_scores, domain_result = self.engine.score_all(d, phases)
        living = self.fusion.compute(d, v6_scores, domain_result, phases)

        # Forward calendar (next 30 days)
        forward = []
        for i in range(1, 31):
            fd = d + timedelta(days=i)
            fph = self.engine.all_phases(fd)
            fa = [w for w, p in fph.items() if p["is_active"]]
            fv6, fdr = self.engine.score_all(fd, fph)
            fl = self.fusion.compute(fd, fv6, fdr, fph)
            forward.append({
                "date": fd.isoformat(),
                "living_score": fl["living_score"],
                "tier": fl["tier"],
                "n_active": len(fa),
            })

        # Entity mobilization
        entity_mobilization = []
        for entity in living["sources"]["entities"]:
            entity_mobilization.append({
                "entity": entity,
                "signal_strength": round(living["components"]["entity"], 4),
            })

        # Feed health
        feed_health = {}
        for feed in ["news_sentiment", "social_attention", "macro_surprise"]:
            is_available = feed in living["sources"]["feeds"]
            feed_health[feed] = {
                "status": "online" if is_available else "offline",
                "latency_seconds": 120 if is_available else None,
            }

        return {
            "date": d.isoformat(),
            "living_score": living["living_score"],
            "tier": living["tier"],
            "regime": living["regime"],
            "confidence": living["confidence"],
            "components": living["components"],
            "active_windows": sorted(active),
            "n_active_windows": len(active),
            "entity_mobilization": entity_mobilization,
            "feed_health": feed_health,
            "forward_calendar": forward,
            "decay_factors": living["decay_factors"],
        }


# ═══════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════

def main():
    import argparse
    parser = argparse.ArgumentParser(description="v24.0 Living Oracle Pipeline")
    parser.add_argument("--backtest", action="store_true", help="Run full backtest")
    parser.add_argument("--date", default=None, help="Date for daily report (YYYY-MM-DD)")
    parser.add_argument("--dashboard", action="store_true", help="Generate dashboard data")
    parser.add_argument("--output-dir", default=None, help="Output directory")
    parser.add_argument("--json", action="store_true", help="Output JSON to stdout")
    parser.add_argument("--no-external", action="store_true", help="Disable external feeds")
    args = parser.parse_args()

    out = Path(args.output_dir) if args.output_dir else PRED_DIR
    out.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    engine = TemporalEngineV6(
        use_regime=True,
        use_external=not args.no_external,
        use_amp=True,
    )

    if args.backtest:
        backtester = LivingOracleBacktester(engine)
        results = backtester.run_backtest(verbose=True)

        # Save full results
        output_path = out / "living_oracle_backtest.json"
        with open(output_path, "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\nBacktest saved to {output_path}")

        # Print summary
        s = results["summary"]
        print("\n" + "=" * 60)
        print("LIVING ORACLE BACKTEST SUMMARY")
        print("=" * 60)
        print(f"  Period:             {s['period']}")
        print(f"  Total days:         {s['total_days']}")
        print(f"  Avg Living Score:   {s['avg_living_score']:.4f}")
        print(f"  Avg Temporal Score: {s['avg_temporal_score']:.4f}")
        print(f"  Avg External Score: {s['avg_external_score']:.4f}")
        print(f"  Improvement:        {s['improvement_over_temporal']:+.4f}")
        print(f"  Cohen's d:          {s['cohens_d']:.4f}")
        print(f"  CRITICAL days:      {s['critical_days']}")
        print(f"  HIGH days:          {s['high_days']}")
        print(f"  Tier distribution:  {s['tier_distribution']}")
        print(f"  Regime distribution:{s['regime_distribution']}")
        print(f"  Feed stats:         {s['feed_stats']}")
        print(f"  Elapsed:            {s['elapsed_seconds']:.1f}s")

        # June 10-17
        if results["june_10_17"]:
            print("\n  June 10-17 CRITICAL Convergence:")
            for r in results["june_10_17"]:
                print(f"    {r['date']}: {r['living_score']:.4f} ({r['tier']}) conf={r['confidence']:.2f}")

        # Top 5 convergences
        print("\n  Top 5 Convergences:")
        for r in results["top_convergences"][:5]:
            print(f"    {r['date']}: {r['living_score']:.4f} ({r['tier']}) windows={r['sources']['windows']}")

        if args.json:
            print(json.dumps(s, indent=2))
        return

    if args.date:
        target = datetime.strptime(args.date, "%Y-%m-%d").date()
    else:
        target = date.today()

    if args.dashboard:
        dashboard = LivingOracleDashboard(engine)
        data = dashboard.generate(target)
        output_path = out / "living_oracle_daily.json"
        with open(output_path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        print(f"Dashboard saved to {output_path}")
        if args.json:
            print(json.dumps(data, indent=2))
        return

    # Default: compute single date
    fusion = LivingOracleFusion(engine)
    phases = engine.all_phases(target)
    active = [w for w, p in phases.items() if p["is_active"]]
    v6_scores, domain_result = engine.score_all(target, phases)
    result = fusion.compute(target, v6_scores, domain_result, phases)

    print(f"Living Oracle — {target}")
    print(f"  Score:     {result['living_score']:.4f}")
    print(f"  Tier:      {result['tier']}")
    print(f"  Regime:    {result['regime']}")
    print(f"  Confidence:{result['confidence']:.4f}")
    print(f"  Temporal:  {result['components']['temporal']:.4f}")
    print(f"  Entity:    {result['components']['entity']:.4f}")
    print(f"  External:  {result['components']['external']:.4f}")
    print(f"  Windows:   {sorted(active)}")
    print(f"  Entities:  {result['sources']['entities']}")
    print(f"  Feeds:     {result['sources']['feeds']}")

    if args.json:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
