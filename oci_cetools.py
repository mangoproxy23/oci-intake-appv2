"""Live Oracle list prices from the cetools API (the feed behind oracle.com/cloud/price-list).

Endpoint: https://apexapps.oracle.com/pls/apex/cetools/api/v1/products/
  ?partNumber=B96112&currencyCode=USD   -> one SKU
  ?currencyCode=USD                     -> whole catalog (~670 rows, ~200 KB)

Scope: VERIFICATION only. Per AGENT_POLICY.md the deterministic engine owns the numbers and
rates come from data/oci_price_list.json + the curated catalog. This module never writes a
rate anywhere; it fetches Oracle's live PAYG figure so a human (or verify_skus) can compare.

Design:
  - stdlib only (urllib), no new dependency.
  - on-disk cache data/cetools_cache.json, 24h TTL, keyed by part number.
  - failure-tolerant: every network/parse failure returns {} / None, never raises into a
    caller. Check `last_error` when you need to know why a lookup came back empty.
  - tiered SKUs are kept as tiers. `payg_rate()` resolves the paid tier by default because
    the free first tier (e.g. B96112 0-5 K transactions = $0) is what garbled the local
    price list in the first place.

CLI:  python3 oci_cetools.py B96112 B89640        (prints a table)
      python3 oci_cetools.py --no-cache B97384
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_URL = "https://apexapps.oracle.com/pls/apex/cetools/api/v1/products/"
DATA = Path(__file__).resolve().parent / "data"
CACHE_PATH = DATA / "cetools_cache.json"
CACHE_TTL_SECONDS = 24 * 3600
PAYG_MODEL = "PAY_AS_YOU_GO"
USER_AGENT = "oci-intake-app/cetools-verify"

last_error = None
last_updated = None  # Oracle's lastUpdated stamp from the most recent successful fetch


# ----------------------------------------------------------------------------- normalisation

def _tiers(item, currency="USD", model=PAYG_MODEL):
    """[(rangeMin, rangeMax, value), ...] for one currency/model. Flat price -> [(None, None, v)]."""
    out = []
    for loc in item.get("currencyCodeLocalizations") or []:
        if loc.get("currencyCode") != currency:
            continue
        for p in loc.get("prices") or []:
            if p.get("model") != model:
                continue
            try:
                value = float(p.get("value"))
            except (TypeError, ValueError):
                continue
            out.append((p.get("rangeMin"), p.get("rangeMax"), value))
    out.sort(key=lambda t: (t[0] is None, t[0] if t[0] is not None else 0))
    return out


def normalize(item, currency="USD"):
    """Flatten one cetools product row to the small dict the app and cache use."""
    tiers = _tiers(item, currency)
    return {
        "sku": item.get("partNumber"),
        "name": item.get("displayName"),
        "metric": item.get("metricName"),
        "category": item.get("serviceCategory"),
        "currency": currency,
        "tiers": [{"min": a, "max": b, "value": v} for a, b, v in tiers],
    }


def paid_tier(tiers):
    """The tier a steady-state workload pays. Last tier by range; skips a $0 first tier."""
    if not tiers:
        return None
    paid = [t for t in tiers if t.get("value")]
    return (paid or tiers)[-1]


def rate_for_qty(tiers, qty):
    """Tier value that applies to `qty` units (cetools ranges are [min, max) in metric units)."""
    for t in tiers:
        lo, hi = t.get("min"), t.get("max")
        if lo is None and hi is None:
            return t.get("value")
        if (lo is None or qty >= lo) and (hi is None or qty < hi):
            return t.get("value")
    return tiers[-1].get("value") if tiers else None


# ----------------------------------------------------------------------------- cache

def _read_cache():
    try:
        raw = json.loads(CACHE_PATH.read_text())
        if isinstance(raw, dict) and isinstance(raw.get("items"), dict):
            return raw
    except (OSError, ValueError):
        pass
    return {"fetchedAt": {}, "items": {}, "lastUpdated": None}


def _write_cache(cache):
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, indent=1, sort_keys=True))
        os.replace(tmp, CACHE_PATH)
    except OSError:
        pass  # a cache that cannot be written is just a cache miss next time


def _fresh(cache, sku, now):
    ts = (cache.get("fetchedAt") or {}).get(sku)
    return isinstance(ts, (int, float)) and (now - ts) < CACHE_TTL_SECONDS


# ----------------------------------------------------------------------------- HTTP

def _http_get_json(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_raw(part_number, currency, timeout):
    """One API call. Returns the parsed JSON body or None (sets last_error)."""
    global last_error
    params = {"currencyCode": currency}
    if part_number:
        params["partNumber"] = part_number
    url = BASE_URL + "?" + urllib.parse.urlencode(params)
    try:
        body = _http_get_json(url, timeout)
        if not isinstance(body, dict):
            last_error = f"{url}: unexpected body type {type(body).__name__}"
            return None
        return body
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError) as exc:
        last_error = f"{url}: {exc}"
        return None


# ----------------------------------------------------------------------------- public API

def fetch_products(part_numbers=None, currency="USD", timeout=20, use_cache=True, _fetch=None):  # noqa: E501
    """{sku: normalized row} for the requested SKUs (all SKUs when part_numbers is None).

    Never raises. Missing SKUs are simply absent from the result; on total network failure
    the result is {} (or whatever the cache still holds). `_fetch` is a test seam that takes
    (part_number_or_None, currency, timeout) and returns a cetools-shaped dict.
    """
    global last_error, last_updated
    last_error = None
    fetch = _fetch or _fetch_raw
    now = time.time()
    cache = _read_cache() if use_cache else {"fetchedAt": {}, "items": {}, "lastUpdated": None}
    out = {}

    if part_numbers is None:
        body = fetch(None, currency, timeout)
        if body is None:
            return {k: v for k, v in cache["items"].items() if v.get("currency") == currency}
        for item in body.get("items") or []:
            row = normalize(item, currency)
            if row["sku"]:
                out[row["sku"]] = row
                cache["items"][row["sku"]] = row
                cache["fetchedAt"][row["sku"]] = now
        cache["lastUpdated"] = body.get("lastUpdated") or cache.get("lastUpdated")
        last_updated = cache["lastUpdated"]
        if use_cache:
            _write_cache(cache)
        return out

    wanted = [str(s).strip().upper() for s in part_numbers if str(s).strip()]
    to_fetch = []
    for sku in wanted:
        cached = cache["items"].get(sku)
        if use_cache and cached and cached.get("currency") == currency and _fresh(cache, sku, now):
            out[sku] = cached
        else:
            to_fetch.append(sku)

    for sku in to_fetch:
        body = fetch(sku, currency, timeout)
        if body is None:
            stale = cache["items"].get(sku)
            if stale:
                out[sku] = stale  # better a stale list price than nothing for a verifier
            continue
        for item in body.get("items") or []:
            row = normalize(item, currency)
            if row["sku"] != sku:
                continue
            out[sku] = row
            cache["items"][sku] = row
            cache["fetchedAt"][sku] = now
        if body.get("lastUpdated"):
            cache["lastUpdated"] = last_updated = body["lastUpdated"]

    if use_cache and to_fetch:
        _write_cache(cache)
    return out


def payg_rate(sku, qty=None, currency="USD", products=None, **kw):
    """USD PAYG unit rate for `sku`. qty=None -> the paid (steady-state) tier.

    `products` lets a caller pass the dict from one fetch_products() call instead of
    re-fetching per SKU. Returns None when the SKU is unknown or unreachable.
    """
    sku = str(sku).strip().upper()
    rows = products if products is not None else fetch_products([sku], currency=currency, **kw)
    row = rows.get(sku)
    if not row or not row.get("tiers"):
        return None
    if qty is None:
        t = paid_tier(row["tiers"])
        return t.get("value") if t else None
    return rate_for_qty(row["tiers"], float(qty))


def catalog_last_updated():
    """Oracle's `lastUpdated` stamp from the most recent fetch (this process, else cache)."""
    return last_updated or _read_cache().get("lastUpdated")


# ----------------------------------------------------------------------------- verification

def _local_price_list():
    try:
        items = json.loads((DATA / "oci_price_list.json").read_text()).get("items", [])
    except (OSError, ValueError):
        return {}
    return {it["sku"]: it for it in items if it.get("sku")}


def verify_skus(skus, currency="USD", tolerance=1e-9, local=None, products=None, **kw):
    """Compare data/oci_price_list.json `payg` against the live cetools paid tier.

    Returns a list of dicts, one per mismatch or lookup gap:
      {sku, name, metric, local, live, tiers, status}
    status: "mismatch" | "missing_local" | "missing_live" | "zero_local" (local captured the
    free tier) | "bundle_factor" (local value is a quantity, not a rate).
    Equal rates are not reported. Never raises.
    """
    local = local if local is not None else _local_price_list()
    rows = products if products is not None else fetch_products(skus, currency=currency, **kw)
    out = []
    for sku in [str(s).strip().upper() for s in skus]:
        live_row = rows.get(sku)
        loc = local.get(sku)
        live = None
        if live_row and live_row.get("tiers"):
            t = paid_tier(live_row["tiers"])
            live = t.get("value") if t else None
        entry = {
            "sku": sku,
            "name": (live_row or {}).get("name") or (loc or {}).get("desc"),
            "metric": (live_row or {}).get("metric") or (loc or {}).get("metric"),
            "local": (loc or {}).get("payg"),
            "live": live,
            "tiers": (live_row or {}).get("tiers") or [],
        }
        if live is None:
            entry["status"] = "missing_live"
        elif loc is None:
            entry["status"] = "missing_local"
        else:
            lv = loc.get("payg")
            if isinstance(lv, str):
                try:
                    lv = float(lv)
                except ValueError:
                    lv = None
            entry["local"] = lv
            if not isinstance(lv, (int, float)):
                entry["status"] = "missing_local"
            elif abs(float(lv) - float(live)) <= tolerance:
                continue
            elif lv == 0:
                entry["status"] = "zero_local"
            elif live and float(lv) / float(live) > 100:
                entry["status"] = "bundle_factor"
            else:
                entry["status"] = "mismatch"
        out.append(entry)
    return out


# ----------------------------------------------------------------------------- CLI

def _fmt_tiers(tiers):
    if not tiers:
        return "-"
    if len(tiers) == 1 and tiers[0].get("min") is None:
        return f"{tiers[0]['value']:g}"
    return "; ".join(
        f"{t.get('min', 0):g}-{'inf' if t.get('max') in (None, 999999999, 999999999999999) else format(t['max'], 'g')}: {t['value']:g}"
        for t in tiers
    )


def format_table(rows):
    lines = [f"{'SKU':<8} {'PAYG':>10}  {'metric':<42} {'tiers':<34} name"]
    for sku in sorted(rows):
        r = rows[sku]
        t = paid_tier(r.get("tiers") or [])
        paid = f"{t['value']:g}" if t else "-"
        lines.append(f"{sku:<8} {paid:>10}  {(r.get('metric') or '')[:42]:<42} {_fmt_tiers(r.get('tiers'))[:34]:<34} {r.get('name') or ''}")
    return "\n".join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    use_cache = True
    if "--no-cache" in argv:
        use_cache = False
        argv.remove("--no-cache")
    if not argv:
        print(__doc__)
        return 2
    rows = fetch_products(argv, use_cache=use_cache)
    print(format_table(rows))
    missing = [s.upper() for s in argv if s.upper() not in rows]
    if missing:
        print(f"\nnot returned: {', '.join(missing)}" + (f"  ({last_error})" if last_error else ""))
    stamp = catalog_last_updated()
    if stamp:
        print(f"\nOracle lastUpdated: {stamp}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
