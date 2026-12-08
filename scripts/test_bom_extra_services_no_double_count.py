#!/usr/bin/env python3
"""Add-in services must hit the Pricing Overview exactly once.

Storage/Networking/Security/DR add-ins are itemized on tabs whose B5 the Overview line
references; Database/Other add-ins have no such tab link and roll in by formula append.
"""
import io
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bom_template
import oci_catalog


def build(extra_services):
    fields = [{"key": "server", "sourceHeader": "Server Name"}]
    rows = [{"__id": "row-1", "server": "APP-01"}]
    pricing = {"rows": [{"rowId": "row-1", "name": "APP-01", "monthly": 10.0, "annual": 120.0,
                         "specs": {"ocpus": 1, "memoryGb": 2, "blockStorageGb": 50, "fileStorageGb": 0},
                         "shapeUsed": {"key": "e6-standard", "shortLabel": "VM.Standard.E6.Flex"},
                         "lineItems": [], "windowsLicenseMonthly": 0.0}],
               "totals": {"monthly": 10.0, "annual": 120.0}}
    data = bom_template.build_full_bom_bytes(
        pricing, rows=rows, fields=fields, ramp=None, bom_name="T",
        shape={"key": "e6-standard", "shortLabel": "VM.Standard.E6.Flex", "computeSku": "X",
               "memorySku": "Y", "computeRate": 0.03, "memoryRate": 0.002},
        hours=730, block_rate=0.0255, vpu_rate=0.0017, default_vpus=10, file_rate=0.0255,
        windows_rate=0.092, windows_sku="W", include_diagram=False,
        extra_services=extra_services)
    return load_workbook(io.BytesIO(data), data_only=False)


def main():
    extras = [
        {"catalogId": "object", "values": {"gb": 10400, "requests": 0}},
        {"catalogId": "fastconnect", "values": {"speed": "1G"}},
    ]
    priced, _ = oci_catalog.price_extras(extras, 730)
    by_group = {p["group"]: p["monthly"] for p in priced}
    wb = build(extras)
    po = wb["Pricing Overview"]
    labels = {str(po.cell(r, 1).value or "").strip(): po.cell(r, 2).value for r in range(5, 25)}

    storage = labels["Storage (Object/File):"]
    networking = labels["Networking:"]
    # Overview lines must be bare references to the tab totals - no "+amount" appended.
    assert storage == "=Storage!$B$5", storage
    assert networking == "=Networking!$B$5", networking
    # ...and those tabs must actually carry the add-ins.
    st = wb["Storage"]
    assert any(st.cell(r, 1).value == "Object Storage - Standard" for r in range(10, 30))
    nw = wb["Networking"]
    assert any(str(nw.cell(r, 1).value or "").startswith("FastConnect") for r in range(10, 30))
    assert by_group["Storage"] > 0 and by_group["Networking"] > 0
    print("ok: Storage/Networking add-ins reach the Pricing Overview once")


if __name__ == "__main__":
    main()
