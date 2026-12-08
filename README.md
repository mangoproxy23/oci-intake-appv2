# OCI Intake Application

OCI Intake helps teams turn infrastructure inventories and cloud bills into an Oracle Cloud Infrastructure (OCI) migration estimate and bill of materials.

## What it does

- Imports on-premises server and application inventories from spreadsheets.
- Imports AWS, Azure, and GCP bills from PDF, CSV, TSV, XLSX, or XLS files.
- Normalizes source data into an editable review table.
- Maps workloads and services to OCI shapes, services, and rate-card SKUs.
- Supports sizing, licensing, storage, and pricing review before approval.
- Produces OCI estimates, comparison views, downloadable BOM workbooks, and architecture deliverables.

Optional OpenAI assistance can help identify and normalize spreadsheet data and create architecture plans. Core pricing, SKU mapping, and BOM calculations remain deterministic.

## Get started

Follow the local installation and run instructions in [SETUP.md](SETUP.md).

## Pricing research guidance

The [pricing guide for agents](docs/AGENT_PRICING_GUIDE.md)
covers source selection, SKU and unit checks, catalog refresh limits, and estimate
reconciliation. [AGENT_POLICY.md](AGENT_POLICY.md) remains the pricing authority.

Keep actual customer names and data out of commits, pushes, documentation, fixtures, and
release packages. Customer-derived lessons and examples are welcome when rewritten with
dummy names and data, labeled synthetic, and checked for identifying details.
Generated outputs and local scratch are ignored; review individual files before staging.

## Repository

This project is maintained on the [`main` branch](https://github.com/mangoproxy23/oci-intake-appv2/tree/main).
