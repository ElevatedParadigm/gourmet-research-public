#!/usr/bin/env python3
"""Validate oracle_signals.json structure and cross-domain references."""
import json
import sys

path = "/home/avalonas/.hermes/GOURMET/GourmetVault/v18.0/oracle_signals.json"
with open(path) as f:
    data = json.load(f)

errors = []
warnings = []
required = ["id", "symbol", "name", "value", "domain_source", "confidence",
            "cross_domain_validation", "signal_type", "interpretation", "tier"]
valid_tiers = {"CRITICAL", "HIGH", "MODERATE", "EMERGING"}

for sig in data["signals"]:
    for field in required:
        if field not in sig:
            errors.append(f"Signal {sig.get('id','?')} missing: {field}")
    ds = sig.get("domain_source", {})
    for d in ["religious", "political", "military"]:
        if d not in ds:
            warnings.append(f"Signal {sig.get('id','?')} missing domain_source.{d}")
    cv = sig.get("cross_domain_validation", {})
    if len(cv) < 2:
        warnings.append(f"Signal {sig.get('id','?')} < 2 cross-domain validations")
    if not (0 <= sig.get("confidence", 0) <= 1):
        errors.append(f"Signal {sig.get('id','?')} confidence out of range")
    if sig.get("tier") not in valid_tiers:
        errors.append(f"Signal {sig.get('id','?')} invalid tier: {sig.get('tier')}")

meta = data.get("metadata", {})
if meta.get("total_signals") != len(data["signals"]):
    errors.append("metadata.total_signals mismatch")

vs = data.get("validation_summary", {})
print(f"Validation: {len(data['signals'])} signals, {len(errors)} errors, {len(warnings)} warnings")
print(f"Tiers: CRITICAL={vs.get('critical_tier')}, HIGH={vs.get('high_tier')}, MODERATE={vs.get('moderate_tier')}, EMERGING={vs.get('emerging_tier')}")
print(f"Avg confidence: {vs.get('avg_confidence')}")
print(f"Cross-domain validated: {vs.get('cross_domain_validated')}/{vs.get('total_signals')}")

if errors:
    print("ERRORS:")
    for e in errors:
        print(f"  - {e}")
if warnings:
    print("WARNINGS:")
    for w in warnings:
        print(f"  - {w}")
if not errors and not warnings:
    print("ALL CHECKS PASSED")

print()
for sig in data["signals"]:
    print(f"  {sig['id']}: {sig['symbol']} ({sig['name']}) conf={sig['confidence']} tier={sig['tier']} type={sig['signal_type']}")

sys.exit(1 if errors else 0)
