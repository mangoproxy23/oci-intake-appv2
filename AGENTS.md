# Project guidance

Follow `AGENT_POLICY.md` for work on the OCI intake application and its estimates.

For pricing source research, SKU verification, catalog freshness, unit interpretation,
or estimate reconciliation, read `docs/AGENT_PRICING_GUIDE.md`.
This guidance supports research; it does not override the deterministic pricing engine.

Never commit, push, or package actual customer names or data, including bills, inventories,
private rates, architectures, account notes, exports, screenshots, and transcripts.
Useful customer-derived lessons and examples are allowed when rewritten with dummy names
and data. Replace identifying details and all customer-specific values; changing only a
name is insufficient. Preserve the general lesson, label examples as synthetic, and check
that remaining details cannot identify the customer. Inspect explicitly selected files
before staging; do not use broad
staging commands in a workspace containing customer material. Ignore rules are a backstop,
not a substitute for reviewing content, tracked files, or the staged diff.

For Oracle / OCI business strategy, customer account planning, opportunity ideas,
competitive positioning, cloud adoption, or AI use-case discovery in this project,
read `skills/oci-business-insights/SKILL.md` and the references relevant to the request.
This skill applies across output formats. Ordinary code maintenance does not require it.

Customer account plans use one shared workbook at `outputs/account_plans/Customer_Account_Plans.xlsx`. Give each customer a main engagement worksheet for the short summary, current work, next steps and dependencies, plus a secondary background worksheet for account research, architecture context and sources. Add future customers to this workbook instead of creating separate customer workbooks. Preserve existing customer sheets during additions; the initial builder recreates PCP only and must be adapted to import/preserve the workbook before adding other customers.
