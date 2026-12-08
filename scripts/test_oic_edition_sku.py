"""OIC card: the License Edition dropdown must drive the part number as well as the rate.
Standard = B89639 @ 0.6452, Enterprise = B89640 @ 1.2903 (cetools USD PAYG). Before the fix
the Enterprise line exported as B89639 and the service record carried the Standard rate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("OCI_APP_NO_BOOTSTRAP", "1"); os.environ.setdefault("OCI_APP_NO_CATALOG_REFRESH", "1")
import oci_catalog as oc

CASES = {"standard": ("B89639", 0.6452), "enterprise": ("B89640", 1.2903), "": ("B89639", 0.6452)}
entry = oc._entry_by_id("oic")
for edition, (sku, rate) in CASES.items():
    values = {"edition": edition, "packs": 2, "peakday": 0, "monthlymsgs": 0, "__hours": 730}
    assert oc.line_cost(entry, values, 730) == round(2 * rate * 730, 2), edition
    lines = oc.line_breakdown(entry, values, 730)
    assert len(lines) == 1 and lines[0]["sku"] == sku and lines[0]["rate"] == rate, (edition, lines)
    svc, total = oc.price_extras([{"id": "oic", "values": values}], 730)
    assert len(svc) == 1 and svc[0]["sku"] == sku and svc[0]["rate"] == rate, (edition, svc[0])
    assert [l["sku"] for l in svc[0]["skus"]] == [sku], svc[0]["skus"]     # no phantom $0 line
    assert svc[0]["monthly"] == total == round(2 * rate * 730, 2), (edition, total)
print("oic edition sku: all checks passed")
