"""Offline tests for oci_cetools: tier resolution, cache, failure tolerance, verify_skus.

No network. The cetools fetch is stubbed via the `_fetch` seam with the real response shape
(one row per SKU, currencyCodeLocalizations -> prices -> model/rangeMin/rangeMax/value).

Run: python3 scripts/test_oci_cetools.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import oci_cetools  # noqa: E402


def _row(sku, name, metric, prices, category="x"):
    return {
        "partNumber": sku, "displayName": name, "metricName": metric, "serviceCategory": category,
        "currencyCodeLocalizations": [
            {"currencyCode": "USD", "prices": [dict(model="PAY_AS_YOU_GO", **p) for p in prices]},
            # a non-USD localization that must be ignored
            {"currencyCode": "EUR", "prices": [{"model": "PAY_AS_YOU_GO", "value": 99.0}]},
        ],
    }


FEED = {
    "B96112": _row("B96112", "OCI - Document Understanding - Document Extraction", "1,000 Transactions",
                   [{"rangeMin": 0, "rangeMax": 5, "value": 0}, {"rangeMin": 5, "rangeMax": 999999999999999, "value": 10}]),
    "B93030": _row("B93030", "Load Balancer Base", "Load Balancer",
                   [{"rangeMin": 0, "rangeMax": 744, "value": 0}, {"rangeMin": 744, "rangeMax": 999999999, "value": 0.0113}]),
    "B89640": _row("B89640", "Oracle Integration Cloud Service - Enterprise", "5K Messages Per Hour", [{"value": 1.2903}]),
    "B97384": _row("B97384", "Compute - Standard - E5 - OCPU", "OCPU Per Hour", [{"value": 0.03}]),
}
CALLS = []


def stub_fetch(part_number, currency, timeout):
    CALLS.append(part_number)
    if part_number is None:
        return {"items": list(FEED.values()), "lastUpdated": "2026-10-08T14:38:16.165Z"}
    if part_number == "BOOM":
        return None  # network failure path
    item = FEED.get(part_number)
    return {"items": [item] if item else [], "lastUpdated": "2026-10-08T14:38:16.165Z"}


def main():
    tmp = Path(tempfile.mkdtemp())
    oci_cetools.CACHE_PATH = tmp / "cetools_cache.json"

    # tier maths
    tiers = oci_cetools.normalize(FEED["B96112"])["tiers"]
    assert oci_cetools.paid_tier(tiers)["value"] == 10
    assert oci_cetools.rate_for_qty(tiers, 2) == 0          # inside the free tier
    assert oci_cetools.rate_for_qty(tiers, 5) == 10         # boundary is paid ([min, max))
    assert oci_cetools.rate_for_qty(tiers, 1700) == 10
    flat = oci_cetools.normalize(FEED["B89640"])["tiers"]
    assert flat == [{"min": None, "max": None, "value": 1.2903}]
    assert oci_cetools.rate_for_qty(flat, 12345) == 1.2903

    # fetch + normalize, USD only
    rows = oci_cetools.fetch_products(["B96112", "b89640", "B97384"], _fetch=stub_fetch)
    assert set(rows) == {"B96112", "B89640", "B97384"}, rows.keys()
    assert rows["B89640"]["tiers"][0]["value"] == 1.2903
    assert all(r["currency"] == "USD" for r in rows.values())

    # cache: second call hits disk, not the stub
    n = len(CALLS)
    rows2 = oci_cetools.fetch_products(["B96112"], _fetch=stub_fetch)
    assert len(CALLS) == n and rows2["B96112"]["tiers"][1]["value"] == 10
    assert oci_cetools.catalog_last_updated() == "2026-10-08T14:38:16.165Z"
    cached = json.loads(oci_cetools.CACHE_PATH.read_text())
    assert "B96112" in cached["items"] and "B96112" in cached["fetchedAt"]

    # expired cache entry is refetched
    cached["fetchedAt"]["B96112"] = 0
    oci_cetools.CACHE_PATH.write_text(json.dumps(cached))
    oci_cetools.fetch_products(["B96112"], _fetch=stub_fetch)
    assert CALLS[-1] == "B96112"

    # payg_rate
    assert oci_cetools.payg_rate("B96112", _fetch=stub_fetch) == 10
    assert oci_cetools.payg_rate("B96112", qty=3, _fetch=stub_fetch) == 0
    assert oci_cetools.payg_rate("B93030", qty=744, _fetch=stub_fetch) == 0.0113
    assert oci_cetools.payg_rate("B93030", qty=2 * 744, products=rows | oci_cetools.fetch_products(["B93030"], _fetch=stub_fetch)) == 0.0113
    assert oci_cetools.payg_rate("NOPE", _fetch=stub_fetch) is None

    # failure tolerance: network down, nothing cached -> {} and last_error set, no raise
    oci_cetools.CACHE_PATH = tmp / "empty.json"
    assert oci_cetools.fetch_products(["BOOM"], _fetch=stub_fetch) == {}
    assert oci_cetools.payg_rate("BOOM", _fetch=stub_fetch) is None
    # network down but a stale cache row exists -> stale row returned
    stale = {"fetchedAt": {"BOOM": 0}, "items": {"BOOM": {"sku": "BOOM", "currency": "USD",
             "tiers": [{"min": None, "max": None, "value": 7.0}]}}, "lastUpdated": None}
    oci_cetools.CACHE_PATH.write_text(json.dumps(stale))
    assert oci_cetools.payg_rate("BOOM", _fetch=stub_fetch) == 7.0
    # whole-catalog fetch
    oci_cetools.CACHE_PATH = tmp / "all.json"
    everything = oci_cetools.fetch_products(None, _fetch=stub_fetch)
    assert set(everything) == set(FEED)

    # verify_skus against a synthetic local price list mirroring the known garbles
    local = {
        "B96112": {"sku": "B96112", "payg": 0, "metric": "1,000 Transactions", "desc": "DU extraction"},
        "B93030": {"sku": "B93030", "payg": 13.0, "metric": "", "desc": "LB"},
        "B89640": {"sku": "B89640", "payg": 0.6452, "metric": "", "desc": "OIC"},
        "B97384": {"sku": "B97384", "payg": 0.03, "metric": "", "desc": "E5"},
    }
    diffs = {d["sku"]: d for d in oci_cetools.verify_skus(
        ["B96112", "B93030", "B89640", "B97384", "B99999"], local=local, products=everything)}
    assert set(diffs) == {"B96112", "B93030", "B89640", "B99999"}, diffs.keys()
    assert diffs["B96112"]["status"] == "zero_local" and diffs["B96112"]["live"] == 10
    assert diffs["B93030"]["status"] == "bundle_factor"
    assert diffs["B89640"]["status"] == "mismatch" and diffs["B89640"]["local"] == 0.6452
    assert diffs["B99999"]["status"] == "missing_live"

    # CLI table renders
    out = oci_cetools.format_table(everything)
    assert "B96112" in out and "0-5: 0; 5-inf: 10" in out

    print("oci_cetools: all checks passed")


if __name__ == "__main__":
    main()
