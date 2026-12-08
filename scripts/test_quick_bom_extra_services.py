#!/usr/bin/env python3
"""Quick BOM add-ins count once; only OCI charges take the OCI discount.

Run with --recalculate for independent LibreOffice evaluation of the exported
workbooks, including annual/projection formulas and editable licensing quantities.
The default checks the formula graph and compares its line inputs to catalog costs.
"""
import argparse
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bom_export
import oci_catalog


SHAPE = {"key": "e6-standard", "label": "Test shape", "shortLabel": "Test shape",
         "computeSku": "TEST-CPU", "memorySku": "TEST-RAM",
         "computeRate": 0.03, "memoryRate": 0.002}
SERVERS = [{"name": "Linux", "ocpus": 2, "memory": 8, "disk": 100, "os": "linux"},
           {"name": "Windows", "ocpus": 4, "memory": 16, "disk": 200, "os": "windows"}]
SERVICES = [
    ("block", {"gb": 128, "vpus": 10}),
    ("object", {"gb": 10400, "requests": 20}),
    ("fastconnect", {"speed": "10G", "ports": 2}),
    ("waf", {"instances": 2, "requests": 15}),
    ("basedb", {}),
    ("fsdr", {"p_compute": 4, "s_compute": 4}),
    ("logging", {"gb": 100}),
    ("oic", {"packs": 2, "edition": "enterprise", "__hours": 100}),
    ("queue", {"meter": "requests", "units": 20}),
    ("winlic", {"ocpu": 2}),
    ("sqllic", {"ocpu": 1, "edition": "standard"}),
    ("sqllic", {"ocpu": 1, "edition": "express"}),
]


def extras(items):
    return [{"catalogId": cid, "values": values} for cid, values in items]


def check_case(services, discount, servers=SERVERS, hide_windows=False):
    priced, extra_total = oci_catalog.price_extras(services)
    content = bom_export.build_workbook_bytes(
        servers, shape=SHAPE, oci_discount=discount, extra_services=services,
        hide_windows=hide_windows)
    wb = load_workbook(BytesIO(content))
    shape, overview = wb["Shape"], wb["Overview"]
    assert wb.sheetnames == ["Overview", "Shape"]
    assert shape["J15"].value == "=SUM(G:G)"
    assert shape["J16"].value == "=J15*12"
    licensing = "SUMIF('Shape'!K:K,1,'Shape'!G:G)"
    assert overview["B5"].value == f"=('Shape'!J15-{licensing})*(1-$G$5)+{licensing}"
    assert overview["E5"].value == f"=('Shape'!J16-{licensing}*12)*(1-$G$5)+{licensing}*12"
    assert shape.column_dimensions["K"].hidden

    # Independent expected baseline from the fixture's resources and rates.
    native = sum((s["ocpus"] * 0.03 + s["memory"] * 0.002) * 730
                 + s["disk"] * (0.0255 + 10 * 0.0017) for s in servers)
    windows = (0 if hide_windows else sum(s["ocpus"] for s in servers
                                        if s["os"] == "windows") * 730 * 0.092)
    third = windows + sum(p["monthly"] for p in priced if p["thirdParty"])
    expected_list = native + windows + extra_total
    expected_net = (expected_list - third) * (1 - discount) + third
    tolerance = max(1, len(priced)) * 0.005 + 1e-7

    # Follow every G line once, checking the exported formula and hidden marker.
    list_total = third_total = 0.0
    line_rows = []
    for row in range(1, shape.max_row + 1):
        value = shape.cell(row, 7).value
        if isinstance(value, str) and value.startswith("="):
            assert value == f"=C{row}*D{row}*E{row}*F{row}", value
            amount = 1.0
            for col in (3, 4, 5, 6):
                amount *= float(shape.cell(row, col).value or 0)
            list_total += amount
            if shape.cell(row, 11).value == 1:
                third_total += amount
            line_rows.append(row)
    assert len(line_rows) == 2 + len(servers) * 4 + sum(len(p["skus"]) for p in priced)
    assert abs(list_total - expected_list) <= tolerance, (list_total, expected_list, services)
    assert abs(third_total - third) <= tolerance, (third_total, third, services)
    assert abs((list_total - third_total) * (1 - discount) + third_total - expected_net) <= tolerance
    return content, expected_list, expected_net, tolerance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalculate", action="store_true")
    args = parser.parse_args()
    cases = [([], 0), ([], 0.2), ([], 1)]
    cases += [(extras([item]), 0) for item in SERVICES]
    cases += [(extras(SERVICES), discount) for discount in (0, 0.2, 1)]
    cases += [(extras([SERVICES[2], SERVICES[2]]), 0.2),
              (extras([("object", {"gb": 10, "requests": 5})]), 0.2)]
    results = [check_case(services, discount) for services, discount in cases]
    results.append(check_case(extras(SERVICES), 0.2, servers=[]))
    results.append(check_case(extras(SERVICES), 0.2, hide_windows=True))

    if args.recalculate:
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        assert soffice, "--recalculate requires LibreOffice's soffice executable"
        with tempfile.TemporaryDirectory(prefix="quick-bom-recalc-") as directory:
            root = Path(directory)
            output = root / "recalculated"
            output.mkdir()
            paths = []
            for index, (content, *_expected) in enumerate(results):
                path = root / f"case-{index:02d}.xlsx"
                path.write_bytes(content)
                paths.append(path)
            # Also prove editing a native license quantity keeps it out of discount.
            edited = load_workbook(BytesIO(results[1][0]))
            edited["Shape"]["C20"] = 8
            edit_path = root / "edited-license.xlsx"
            edited.save(edit_path)
            run = subprocess.run(
                [soffice, "--headless", "--convert-to", "xlsx", "--outdir", str(output),
                 *(str(path) for path in paths), str(edit_path)],
                capture_output=True, text=True, timeout=120)
            assert run.returncode == 0, run.stdout + run.stderr
            for path, (_, expected_list, expected_net, tolerance) in zip(paths, results):
                assert (output / path.name).exists(), run.stdout + run.stderr
                calculated = load_workbook(output / path.name, data_only=True)
                assert abs(calculated["Shape"]["J15"].value - expected_list) <= tolerance
                assert abs(calculated["Overview"]["B5"].value - expected_net) <= tolerance
                assert abs(calculated["Overview"]["E5"].value - expected_net * 12) <= tolerance * 12
                assert abs(calculated["Overview"]["C15"].value - expected_net * 60) <= tolerance * 60
            calculated = load_workbook(output / edit_path.name, data_only=True)
            expected = results[1][2] + 4 * 730 * 0.092
            assert abs(calculated["Overview"]["B5"].value - expected) < 1e-7
    print(f"ok: {len(results)} Quick BOM cases count add-ins once and exclude licensing from discount"
          + ("; LibreOffice totals/projections and licensing edit verified" if args.recalculate else ""))


if __name__ == "__main__":
    main()
