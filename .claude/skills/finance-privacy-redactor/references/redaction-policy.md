# Field rules for financial exports

## Select fields by purpose

List the fields to keep. Check the headings, units and cell contents locally for each export. A column labelled `category` can still contain a person's name.

| Source data | Treatment |
|---|---|
| Names, household members, phone numbers, email, postal addresses and precise locations | Omit. If the layout must stay intact, replace the whole value with a label such as `[REDACTED_PERSON_NAME]` or `[REDACTED_PHONE]`. |
| IBANs, domestic account and routing numbers, payment cards, tax and government IDs | Omit or mask the entire value, including any visible suffix. Keep an account type such as `checking` when needed. |
| Merchants, employers, payees and other counterparties | Use a category where possible. If grouping matters, give each distinct counterparty a stable token such as `[COUNTERPARTY_001]` within this export only. Keep the lookup table out of the copy. |
| Dates, amounts, balances, fees, rates, quantities and currencies | Keep the values required for the calculation. Preserve signs, decimal precision and the distinction between missing data and zero. |
| Transaction type, category, recurrence, merchant category codes, tickers and ISINs | Retain only what the task needs after checking for identifying details. |
| Notes, transfer references, filenames and metadata | Exclude by default. If a detail matters, extract just that detail locally. |

## Check the source format

- **CSV and spreadsheets.** Verify the header, delimiter, quoting, decimal separator and date order. Use a parser that respects quoted line breaks. Export selected values into a fresh file to avoid carrying hidden sheets, comments or formulas.
- **JSON.** Select known paths, including inside arrays. Inspect keys for private data. Stop on duplicate keys or ambiguous structure. Do not copy a whole object to retain a single field.
- **PDFs, scans and plain text.** Extract locally. Check row boundaries and uncertain characters against the original. If an identifier and amount cannot be separated reliably, withhold the full disputed span, including the sign and fractional part. Preserve independent confirmed fields.

## Synthetic examples

For spending analysis, reduce this export locally. The `Клієнт` and `Рахунок` columns identify the client and account. The note also contains an identifier.

```csv
Дата;Клієнт;Рахунок;Сума;Валюта;Категорія;Тип;Примітка
2026-01-05;Example Person;123456;-42,18;EUR;groceries;payment;"ref 123456; card"
```

The copy keeps one transaction, its sign and its decimal separator.

```csv
Дата;Сума;Валюта;Категорія;Тип
2026-01-05;-42,18;EUR;groceries;payment
```

When a layout must be preserved, use the field boundary to decide what to mask.

| Input | Result |
|---|---|
| CSV under `phone;amount` with `202 555 01 23;125.00 EUR` | `[REDACTED_PHONE];125.00 EUR` |
| Text `Phone: 202 555 01 23 125.00 EUR` with no confirmed split | `Phone: [NEEDS_REVIEW] EUR` |
| JSON `{"account":{"value":"123456"},"amount":42.00}` | `{"account":"[REDACTED_ACCOUNT_NUMBER]","amount":42.00}` |
