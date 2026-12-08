# Pricing guide for agents

Read this guide when researching OCI prices, checking missing SKUs, interpreting billing
units or reconciling estimates in this application. It is repository documentation, not an
installed skill. It carries the reusable research process into future checkouts without
requiring a particular agent platform, plugin or account connection.

Read `AGENT_POLICY.md` first. The deterministic engine owns rates, shape selection and
totals; research findings are advisory and must not become silent overrides. Do not
change pricing data or run a modifying catalog refresh just because research finds a
discrepancy. Explain the evidence and use the existing review path.

Implementation reviewed November 23, 2026. Recheck the code and live sources when used;
this guide contains no saved rates or actual customer names or records.

## Where to look

| Source | Purpose | Limitation |
| --- | --- | --- |
| [Oracle Cloud Price List](https://www.oracle.com/cloud/price-list/) | Find service names, published list prices and billing metrics | Distinguish comparison prices from billed units; verify current terms |
| [Oracle Cost Estimator](https://www.oracle.com/cloud/costestimator.html) | Cross-check a configuration and its service components | Estimates are not binding quotes; confirm the underlying SKU and assumptions |
| `scripts/refresh_oracle_catalog.py` | Follow the estimator manifest to current dataset URLs | Do not hard-code dataset version parameters or assume the UI exposes every field |
| `oci_cetools.py` | Inspect the app's live CETools lookup, caching and fallback behavior | Check lookup status, response metric, currency and source freshness |
| `data/oci_price_list.json` | Inspect the local public catalog mirror and metadata | Never hand-edit; refresh does not replace every existing non-placeholder rate |
| `oci_catalog.py`, `data/oci_service_prices.json` | Trace curated mappings, rates and calculation behavior | Research alone does not authorize changes to prices or mappings |
| Official service pricing and product documentation | Resolve capacity units, editions, licensing, minimums and deployment constraints | Check the exact product, architecture and region; names alone do not establish equivalence |

For an internal ambiguity, discover available Oracle Central Confluence, Central Jira or
AskOracle tools. Search by exact service, SKU and billing metric, then read the dated source.
Confluence is useful for maintained guidance; Jira records issues and dependencies, not
binding price or release commitments. AskOracle must use its currently permitted collection
and tool routing. Do not assume a tool exists or internal access transfers with the repo.
If access is unavailable, use public evidence and leave the internal question unresolved.
Keep internal content and customer commercial terms out of shared repository files.

## Search and establish the source

1. Search code with `rg` for the exact SKU or service, then trace the rate source and
   quantity calculation. Check explicit exclusions before deciding a component is missing.
2. Search official sources using the part number first, followed by the service name and
   billing metric. For web search, scope to Oracle domains and open the underlying page.
   A search snippet or generated answer is a lead, not rate evidence.
3. Record the source URL, retrieval time, published/effective date if available, dataset
   version, SKU, description, currency, commercial model, metric and conditions. Do not
   substitute the retrieval date for a price's effective date.
4. Compare like-for-like quantities and terms. Resolve disagreements explicitly instead
   of picking the lowest number. A missing price is unknown, not zero.

For CETools verification, inspect the current CLI and `BASE_URL` in `oci_cetools.py`.
Use an exact public part number and currency; check `last_error` and source timestamps.
The lookup is for verification, not for overriding engine prices. It has a local cache;
use the supported `--no-cache` option when live verification is needed. Retain every tier
and its range: a free first tier does not make the service free, and the helper's paid-tier
summary alone does not price a tiered workload. Check allowance scope and quantity units.

Store only generic research about public pricing in shared documentation. Any working
record containing customer inputs belongs in an approved private location, outside the
repository distribution. Never send private terms or identifiers in public search queries.

## Check freshness without confusing refresh with verification

The app exposes `GET /api/catalog-status` for catalog age, version and refresh metadata.
Consult `bootstrap.refresh_catalog_if_stale` for the current startup refresh behavior.
To inspect the refresh result without changing the catalog, run from the repository root:

```sh
python3 scripts/refresh_oracle_catalog.py --dry-run
```

This still uses the network; it reports the merge without writing it. A normal refresh
is a separate data mutation, not a prerequisite for reading this guide:

```sh
python3 scripts/refresh_oracle_catalog.py
```

The current merge adds missing SKUs, fills empty metrics, and corrects selected missing or
placeholder rates. It deliberately preserves other existing rates. Therefore a fresh
timestamp does not establish that every local rate matches today's published rate. Trace
a disputed rate individually and flag it for review. Do not hand-edit the mirror or run
a refresh merely to make a discrepancy disappear. Report fetch or parse failures.

## Lessons that affect an estimate

- **Compute:** Distinguish billed OCPU from displayed comparison vCPU pricing. Verify the
  selected architecture instead of applying one conversion to every shape. Price flex
  CPU and memory separately where required, and verify GPU units and shape constraints.
- **Time and capacity:** State monthly hours and utilization assumptions. Distinguish
  allocated capacity, consumed storage and usable database capacity. Keep GB/GiB and
  hourly/monthly units explicit. Reconcile the app's conventions before comparing totals.
- **Licensing:** Check included licenses versus BYOL, OS charges, database edition and
  minimum capacity. Do not infer entitlement from an existing product or deployment.
- **Storage:** Separate capacity, performance, boot volumes, backups, replicas, retrieval
  and retention. A provisioned volume count does not establish monthly consumption.
- **Networking:** Separate port/connectivity charges, bandwidth, egress, inter-region
  traffic and partner-cloud fees. Validate any allowance at the applicable scope before
  deducting it. Do not turn one interconnect arrangement into a universal free-transfer claim.
- **AI:** Separate input/output tokens or other inference units from dedicated capacity,
  minimum commitments, idle time, model hosting, storage and integration. Include third-party
  fees and operating effort separately. Confirm the endpoint, deployment and availability.
- **Inventories:** Review powered-off machines, templates, duplicate rows, shared resources,
  growth and DR scope. Preserve source units and explain exclusions. Do not assume every
  inventory item runs continuously or needs a separate target resource.
- **Service mapping:** A similarly named cloud service is only a candidate replacement.
  Validate protocol, feature and operational differences, migration work and support.
- **Commercials:** Keep public list estimates separate from private discounts, credits,
  taxes, commitments, implementation and support. Never present budgetary research as a quote.

## Reconcile and hand off

### Preserve useful lessons with dummy data

Customer work can provide valuable reusable lessons. You may turn a useful case into a
shared example or test fixture by replacing actual names and data with dummy content.
Preserve the technical relationship that explains the lesson, such as a unit mismatch,
missing cost component or tier boundary, rather than the customer's specific configuration.

Replace names, domains, contacts, identifiers, dates, locations, private rates, quantities,
workload names and distinctive architecture details. Recalculate any resulting totals so
the dummy example remains internally consistent. Removing a name, rounding values or
applying a uniform scale to the original data is not enough if the customer remains
recognizable. Use a fully invented scenario when the lesson cannot be separated from
identifying details. Label each example as synthetic and make clear that dummy rates are
illustrative, not verified current prices. Never embed original documents, screenshots,
metadata or source records in the shared example.

### Resolve discrepancies

For a disputed line, preserve the original deterministic result and document the conflicting
public evidence, quantity basis and unresolved question. Use the existing review mechanism
for material errors as described in `AGENT_POLICY.md`; do not overwrite rates in an agent
response. If a code or curated-data correction is separately authorized, make it through
the normal implementation path and run the relevant existing checks.

Check that displayed details, component subtotals and exported BOM totals agree for the same
inputs. Explain rounding and excluded services. A matching grand total alone does not prove
the line items are correct. Freeze source versions and assumptions for reproducibility.

Before any commit or push, inspect the explicit file list and staged diff. Exclude actual
customer names and data in bills, inventories, account notes, diagrams, outputs, screenshots,
logs, transcripts and private rates. Customer-derived examples are allowed only after the
dummy-data rewrite and identifying-detail review above. Ignore patterns do
not protect already tracked files, force-added paths, or sensitive text embedded in source.
This guide does not authorize committing, pushing, contacting people or changing estimates.
