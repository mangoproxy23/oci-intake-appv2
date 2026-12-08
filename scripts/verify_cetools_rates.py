"""Diff data/oci_price_list.json against Oracle's live cetools PAYG feed for the SKUs the
document-intelligence (Denso) estimate uses.

Run: python3 scripts/verify_cetools_rates.py            (uses data/cetools_cache.json, 24h)
     python3 scripts/verify_cetools_rates.py --no-cache
     python3 scripts/verify_cetools_rates.py B96112 B89640   (any SKU list)

Exit 0 = every SKU's local payg equals the live paid tier.
Exit 1 = at least one mismatch / gap printed below. This is a DRIFT DETECTOR: the local
price list is a mirror of the Cost Estimator catalog and must not be hand-edited
(AGENT_POLICY.md) - a persistent mismatch means the refresh parser captured the wrong
tier or a bundle factor, so fix the parser or the curated rate in oci_catalog.py.
Exit 2 = cetools unreachable and no cache.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import oci_cetools  # noqa: E402

# Denso document-intelligence template rate card (Unit rates sheet) + the E4 pair the app
# currently labels as E5 so both generations are checked side by side.
DENSO_SKUS = [
    "B89640",  # OIC Enterprise, 5K msg pack-hr
    "B97384", "B97385",  # Compute E5 OCPU / memory
    "B93113", "B93114",  # Compute E4 OCPU / memory (app's current local label for the E5 pair)
    "B91961", "B91962",  # Block volume storage / VPU
    "B93030", "B93031",  # Flexible LB base / bandwidth
    "B95702", "B95706",  # ATP ECPU / storage
    "B99060", "B99062",  # PostgreSQL OCPU / storage
    "B98217",  # Cache with Redis
    "B91628", "B91627",  # Object storage / requests
    "B95697",  # Queue
    "B96110", "B96112", "B97194",  # Document Understanding OCR / extraction / custom
    "B111851", "B111853",  # Gemini 2.5 Flash in / out
    "B89631",  # OAC Enterprise OCPU
    "B92593",  # Logging storage
    "B88327",  # Outbound data transfer
]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    use_cache = "--no-cache" not in argv
    skus = [a for a in argv if not a.startswith("--")] or DENSO_SKUS

    products = oci_cetools.fetch_products(skus, use_cache=use_cache)
    if not products:
        print(f"cetools unreachable and no cache: {oci_cetools.last_error}")
        return 2

    diffs = oci_cetools.verify_skus(skus, products=products)
    stamp = oci_cetools.catalog_last_updated()
    print(f"checked {len(skus)} SKUs against cetools USD PAYG (Oracle lastUpdated {stamp})")
    if not diffs:
        print("all local payg values equal the live paid tier")
        return 0

    print(f"{'SKU':<8} {'status':<14} {'local':>10} {'live':>10}  {'tiers':<30} name")
    for d in diffs:
        local = "-" if d["local"] is None else f"{d['local']:g}"
        live = "-" if d["live"] is None else f"{d['live']:g}"
        print(f"{d['sku']:<8} {d['status']:<14} {local:>10} {live:>10}  "
              f"{oci_cetools._fmt_tiers(d['tiers'])[:30]:<30} {d['name'] or ''}")
    print(f"\n{len(diffs)} of {len(skus)} differ")
    return 1


if __name__ == "__main__":
    sys.exit(main())
