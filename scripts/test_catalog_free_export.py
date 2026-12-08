"""Free allowances keep sizing metadata without becoming billed export quantities."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import oci_catalog as catalog


class FreeCatalogExportTest(unittest.TestCase):
    def test_free_boundaries_and_other_paid_meters_reconcile(self):
        cases = (
            ("object", {"gb": 10, "requests": 5}),
            ("object", {"gb": 10, "requests": 15}),
            ("object_ia", {"gb": 10, "retrievalGb": 10, "requests": 5}),
            ("object_ia", {"gb": 10, "retrievalGb": 20, "requests": 5}),
            ("archive", {"gb": 10, "requests": 5}),
            ("archive", {"gb": 10, "requests": 15}),
            ("waf", {"instances": 1, "requests": 10}),
            ("waf", {"instances": 1, "requests": 20}),
            ("logging", {"gb": 10}),
            ("egress", {"gb": 10240}),
        )
        for cid, values in cases:
            with self.subTest(cid=cid, values=values):
                entry = catalog._entry_by_id(cid)
                self.assertIsNotNone(entry)
                services, total = catalog.price_extras([
                    {"catalogId": cid, "values": values}])
                service = services[0]
                expected = catalog.line_cost(entry, values)
                self.assertEqual(total, expected)
                self.assertIn(entry["sku"], [it["sku"] for it in service["skus"]])
                self.assertEqual(round(sum(it["monthly"] for it in service["skus"]), 2), expected)
                self.assertEqual(round(sum(it["qty"] * (it["hours"] or 1) * it["rate"]
                                           for it in service["skus"]), 2), expected)
                # Requested capacity stays available for display/editing; only the
                # export's billed quantities account for the free allowance.
                if "gb" in values:
                    self.assertEqual(service["qty"], values["gb"])
                self.assertTrue(service["sizing"])
                for line in service["skus"]:
                    if line["monthly"] == 0 and line["rate"] > 0:
                        self.assertEqual(line["qty"], 0)


if __name__ == "__main__":
    unittest.main()
