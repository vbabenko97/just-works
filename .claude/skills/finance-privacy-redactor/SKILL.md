---
name: finance-privacy-redactor
description: Guides local removal of personal data from bank statements, transaction exports, payroll, tax documents, invoices and brokerage reports. Use when asked to redact financial records, mask account details or prepare a private copy for analysis or sharing.
---

# Finance Privacy Redactor

Prepare a separate copy containing only the data the task needs. Keep the original on the local machine. This skill provides instructions only.

## Before opening the source

Start from sanitized headings or a synthetic example. Keep raw records, screenshots and tool output containing personal data out of model context, logs and external services. If local processing is unavailable, request a sanitized schema and give steps to run locally. Do not request the original document.

## Prepare the copy locally

1. Prefer the original table or structured export. Map fields by meaning in the source language. For spending totals, date, signed amount, currency, category and transaction type often suffice. Exclude unknown fields and free-text notes by default.
2. Use the exporter's column selection when possible. For a recurring or large export, write a small local script only if needed. Bind it to that format, test it on synthetic rows and stop if required columns are missing or ambiguous. Write to a separate file and print only counts or non-sensitive errors.
3. Use the [field rules and examples](references/redaction-policy.md) to check sensitive fields, nested data and ambiguous text. If the layout must stay intact, mask whole identifiers. Use local tokens to group transactions without exposing names.
4. Mark an unresolved value as `[NEEDS_REVIEW]`. Reconcile a disputed amount against the original before calculating totals. Never substitute zero or silently omit a transaction. Identify any exclusions from a partial report. A pending note does not invalidate a separate confirmed amount.

## Verify before sharing

Compare record counts, dates, signed amounts, currencies and any required balances against the source locally. Check totals per currency for confirmed amounts. Inspect retained fields, headers and metadata for identifiers or fragments. Withhold the copy if a check fails or privacy is uncertain.

Use a neutral output filename. Report which fields were removed or masked, checks performed and unresolved items without quoting private values. Share only the verified copy when requested.
