#!/usr/bin/env python3
"""Offline full-bill comparisons across committed application revisions.

Each revision parses the same complete input using its own deterministic parser.
Current local rate snapshots are pinned across revisions to isolate mapping changes.
No server, API calls, checkout changes, or baseline updates are required.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
RATE_FILES = ("oci_price_list.json", "oci_service_prices.json", "oci_shapes.json",
              "oci_gpu_shapes.json", "estimator_services.json", "source_cloud_rates.json")


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def worker(args):
    sys.path.insert(0, args.tree)
    import app
    started = time.monotonic()
    parsed = app.parse_cloud_bill(Path(args.input), args.provider)
    print(f"parsed {len(parsed['rows'])} rows in {time.monotonic()-started:.1f}s", flush=True)
    pricing = app.calculate_pricing(
        parsed["fields"], parsed["rows"], full_service_beta=True,
        intake_mode=app.INTAKE_MODE_CLOUD_BILL, source_provider=args.provider,
    )
    rows = []
    for row in pricing["rows"]:
        items = row.get("lineItems") or []
        rows.append({
            "rowId": row.get("rowId"),
            "key": [row.get("sourceService"), row.get("sourceProduct"),
                    row.get("sourceUsageQty"), row.get("sourceMonthlyCost")],
            "ociProduct": row.get("ociProduct"),
            "monthly": round(sum(float(item.get("monthly") or 0) for item in items), 6),
            "carried": any(item.get("carriedOver") for item in items),
            "skus": [item.get("sku") for item in items],
        })
    result = {
        "metadata": parsed.get("metadata"), "totals": pricing.get("totals"),
        "parsedSourceMonthly": sum(float(row.get("source_monthly_cost") or 0) for row in parsed["rows"]),
        "parsedUsageQuantity": sum(float(row.get("usage_quantity") or 0) for row in parsed["rows"]),
        "rows": rows, "seconds": round(time.monotonic() - started, 2),
    }
    Path(args.result).write_text(json.dumps(result, indent=2, default=str) + "\n")
    print(f"priced {len(rows)} rows in {result['seconds']}s: {result['totals']}", flush=True)


def compare(before, after):
    # Preserve duplicate source signatures; never reduce them to a single dict entry.
    a = Counter(json.dumps(row, sort_keys=True) for row in before["rows"])
    b = Counter(json.dumps(row, sort_keys=True) for row in after["rows"])
    removed = [json.loads(row) for row, count in (a-b).items() for _ in range(count)]
    added = [json.loads(row) for row, count in (b-a).items() for _ in range(count)]
    return {"beforeTotals": before["totals"], "afterTotals": after["totals"],
            "beforeRowCount": len(before["rows"]), "afterRowCount": len(after["rows"]),
            "beforeSourceMonthly": before["parsedSourceMonthly"],
            "afterSourceMonthly": after["parsedSourceMonthly"],
            "removed": removed, "added": added}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--provider", default="azure", choices=["azure", "aws", "gcp"])
    parser.add_argument("--revision", action="append", default=[])
    parser.add_argument("--output-dir", default="outputs/full_bill_ab")
    parser.add_argument("--tree", help=argparse.SUPPRESS)
    parser.add_argument("--result", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.tree:
        worker(args)
        return
    if len(args.revision) < 2:
        parser.error("provide at least two --revision arguments")
    source = Path(args.input).resolve()
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = {"input": str(source), "inputSha256": digest(source), "provider": args.provider,
                "rateDataSha256": {name: digest(ROOT/"data"/name) for name in RATE_FILES},
                "revisions": []}
    results = []
    for revision in args.revision:
        commit = subprocess.check_output(["git", "rev-parse", "--verify", revision+"^{commit}"], cwd=ROOT, text=True).strip()
        result_path = output / f"{commit[:7]}.json"
        with tempfile.TemporaryDirectory(prefix="oci-full-bill-") as directory:
            archive = subprocess.check_output(["git", "archive", commit], cwd=ROOT)
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                tar.extractall(directory, filter="data")
            for name in RATE_FILES:
                shutil.copy2(ROOT/"data"/name, Path(directory)/"data"/name)
            env = {**os.environ, "OCI_APP_NO_BOOTSTRAP": "1", "OCI_APP_NO_CATALOG_REFRESH": "1",
                   "OPENAI_API_ENABLED": "0", "AWS_PRICING_API": "0", "AWS_EC2_METADATA_DISABLED": "true"}
            print(f"Running {revision} ({commit[:7]})", flush=True)
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--input", str(source),
                            "--provider", args.provider, "--tree", directory, "--result", str(result_path)],
                           cwd=directory, env=env, check=True, timeout=1800)
        results.append(json.loads(result_path.read_text()))
        manifest["revisions"].append({"revision": revision, "commit": commit, "result": str(result_path)})
    for index in range(1, len(results)):
        left, right = manifest["revisions"][index-1:index+1]
        delta = compare(results[index-1], results[index])
        filename = f"{left['commit'][:7]}_to_{right['commit'][:7]}.json"
        (output/filename).write_text(json.dumps(delta, indent=2) + "\n")
        print(f"{filename}: {len(delta['removed'])} before / {len(delta['added'])} after changed rows", flush=True)
    (output/"manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
