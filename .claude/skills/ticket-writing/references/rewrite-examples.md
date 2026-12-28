# Rewrite examples — Bug, PBI and Spike

These examples assume that the extra details in each rewrite were confirmed before filing. Enter the fields shown above each body in the tracker.

## Bug — before

Title: **Login bug**

Body:

> Login doesn't work. Please fix ASAP.

## Bug — after

Title: **Fix silent login failure on Chrome 125 / Windows 11**

Body:

**Summary**
Users on Chrome 125 / Windows 11 see no error when login credentials are rejected. The page reloads with the form cleared.

**Steps to reproduce:**
1. Open https://app.example.com/login in Chrome 125 on Windows 11.
2. Enter a valid email and an incorrect password.
3. Click Sign in.

**Actual result**
The page reloads and clears the form without showing an error banner. The console shows `POST https://app.example.com/api/auth 401 (Unauthorized)`. The response body is empty.

**Expected result**
An error banner appears above the form: "Invalid email or password." Form fields remain populated so the user can correct them.

**Environment**
Chrome 125.0.6422.76, Windows 11 23H2, Stage, web client v2.18.0. Reproduced on two accounts.

**Severity:**
Major. Failed logins give no feedback on the affected platform; the workaround is retrying credentials or the password-reset flow.

**Attachments**
`login-failure.mp4`, a screen recording of the failure.

## PBI — before

Title: Add that export thing we discussed

## PBI — after

Title: **Export transaction history to CSV from account settings**
Parent field: ACCT-410, Self-service reporting epic.

Body:

**Problem**
Finance users spend about 15 minutes per account each month copying transactions from the web table. The ops team reported this in Slack on 18 Apr. Two support tickets describe the same problem.

**Proposed change**
Add a Download CSV button in Settings → Account → Transactions. The file covers the currently selected date range and includes date, amount, merchant, category, and status.

**Acceptance criteria:**
- A Download CSV button appears in Settings → Account → Transactions for signed-in users.
- Clicking the button downloads a CSV with header row: `date, amount, merchant, category, status`.
- The CSV covers the currently selected date range.
- An empty range produces a CSV with header row only.
- Download starts within 2 seconds for ranges up to 10,000 rows.
- For more than 10,000 rows, the user must narrow the range before downloading.

## PBI acceptance criteria in Given-When-Then

The same export has two outcomes at the row limit.

```
- Given a signed-in user on the Transactions page with a date range selected
  When the user clicks Download CSV and the range contains at most 10,000 rows
  Then a CSV downloads within 2 seconds with columns: date, amount, merchant, category, status.
- Given a signed-in user with a date range selected
  When the user clicks Download CSV and the range contains more than 10,000 rows
  Then the user is prompted to narrow the range before download proceeds.
```

## Spike — before

Title: Look at PDF libraries

Body:

> We need PDFs. See what's out there.

## Spike — after

Title: **Pick a PDF generation library for invoice exports**
Estimate field: 1 day.

Body:

**Goal**
Recommend one PDF library to generate styled invoice PDFs from our existing HTML templates. Decision criteria: render fidelity vs the current Chrome reference, bundle size, license compatibility (commercial distribution), active maintenance.

**Method:**
1. Compare Puppeteer (headless Chrome), Playwright print-to-PDF and WeasyPrint.
2. Render the current invoice template through each and diff against the Chrome reference.
3. Record output fidelity, render time on a representative sample of 100 invoices, bundle impact, and license terms.
4. Write a one-page recommendation with the tradeoffs.

**Expected output**
A comparison table, a recommendation with reasoning, and three sample PDFs (one per library) attached to this ticket.

**Open questions:**
1. Are we constrained to run this in-process, or can it run as a side-car service?
