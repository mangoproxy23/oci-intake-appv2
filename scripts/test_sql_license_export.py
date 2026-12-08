"""SQL license exports retain the selected edition without a phantom primary SKU."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import oci_catalog as catalog


class SqlLicenseExportTest(unittest.TestCase):
    def test_selected_edition_reconciles_billed_skus_and_formula_totals(self):
        for edition, sku, rate in (
                ("enterprise", "B91372", catalog.SQL_ENT_RATE),
                ("standard", "B91373", catalog.SQL_STD_RATE),
                ("express", "SQL-EXPRESS", 0.0),
                (None, "B91372", catalog.SQL_ENT_RATE)):
            for ocpu, hours in ((1, 730), (4, 100)):
                with self.subTest(edition=edition, ocpu=ocpu, hours=hours):
                    values = {"ocpu": ocpu, "__hours": hours}
                    if edition:
                        values["edition"] = edition
                    services, total = catalog.price_extras([
                        {"catalogId": "sqllic", "values": values}])
                    service = services[0]
                    self.assertEqual(service["sku"], sku)
                    self.assertEqual(service["rate"], rate)
                    self.assertTrue(service["thirdParty"])
                    self.assertEqual(len(service["skus"]), 1)
                    line = service["skus"][0]
                    self.assertEqual((line["sku"], line["rate"], line["qty"], line["hours"]),
                                     (sku, rate, ocpu, hours))
                    expected = round(ocpu * hours * rate, 2)
                    self.assertEqual(total, expected)
                    self.assertEqual(service["monthly"], expected)
                    self.assertEqual(line["monthly"], expected)
                    # Exporters recalculate quantity * hours * rate, even when a
                    # line's supplied monthly amount is zero.
                    self.assertEqual(round(sum(it["qty"] * it["hours"] * it["rate"]
                                               for it in service["skus"]), 2), expected)


if __name__ == "__main__":
    unittest.main()
