"""Catalog exports must preserve the selected SKU and reconcile with service totals."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bom_template
import oci_catalog as catalog


def check(cid, values, sku, rate, qty, monthly):
    extras = [{"catalogId": cid, "values": values}]
    priced, total = catalog.price_extras(extras)
    service = priced[0]
    assert service["sku"] == sku, service
    assert service["rate"] == rate, service
    assert service["monthly"] == total == monthly, service
    assert len(service["skus"]) == 1, service
    line = service["skus"][0]
    assert (line["sku"], line["rate"], line["qty"], line["monthly"]) == (
        sku, rate, qty, monthly), line
    assert sum(item["monthly"] for item in service["skus"]) == monthly
    entries = bom_template._collect_rate_card_entries(
        None, 0, 0, 0, 730, 0, None, None, False, [], [], {}, extras, False)
    assert len(entries) == 1, entries
    assert (entries[0]["sku"], entries[0]["val"], entries[0]["unit"]) == (
        sku, rate, service["unit"]), entries


def main():
    check("oic", {"edition": "enterprise", "packs": 1}, "B89640", 1.2903, 1, 941.92)
    check("oic", {"edition": "standard", "packs": 1}, "B89639", 0.6452, 1, 471.00)
    check("oic", {"edition": "enterprise", "packs": 2, "__hours": 100},
          "B89640", 1.2903, 2, 258.06)
    check("docunderstanding", {"meter": "doc_extraction", "units": 10},
          "B96112", 10, 5, 50)
    check("queue", {"meter": "requests", "units": 10}, "B95697", 0.22, 9, 1.98)

    # Cover every related meter below, at, and above its free allowance, including
    # Speech's hourly multiplier and Language's shared SKU meters.
    for cid in ("docunderstanding", "queue", "vision", "language", "speech"):
        entry = catalog._entry_by_id(cid)
        for key, rate in entry["variantRates"].items():
            free = entry["variantFree"][key]
            for units in (0, max(0, free - 1), free, free + 10):
                qty = max(0, units - free)
                hours = 100 if entry["variantHourly"][key] else 1
                check(cid, {"meter": key, "units": units, "__hours": 100},
                      entry["variantSkus"][key], rate, qty, round(qty * rate * hours, 2))
    print("ok: OIC editions and tier-priced SKU exports reconcile with totals and Rate Card")


if __name__ == "__main__":
    main()
