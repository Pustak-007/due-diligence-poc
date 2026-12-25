# Solution guide

For compliance, audit and commercial teams deciding whether to pilot this. It is a proof of concept on fictional documents, not a product and not legal advice.

## The problem
An officer opening a business account or credit line reads an application form, a set of accounts and an audit report. Then they check that the numbers add up, that the form agrees with the accounts, and that owners and directors are declared. The checks are simple, but the facts sit in PDFs that all look different.

## What the tool does
1. Reads the PDF and splits it into form, statements and notes.
2. Asks a language model to copy out 39 facts, exactly as printed.
3. Rejects any value that is not in the PDF text and asks once more. If it is still not found, the value is left blank.
4. Runs 20 fixed checks in Python.
5. Routes the file to a person and stores every fact and result in SQLite.

## Why the work is split this way
| Task | Done by | Reason |
|---|---|---|
| Match "Turnover" to "Revenue", read notes | Language model | Wording varies, so fixed rules break |
| Arithmetic, dates, thresholds | Python | Same answer every time, and easy to audit |
| Accept, decline, ask questions | A person | The tool has no authority to decide |

## The checks
- **Accounts (F1 to F9):** subtotals, balance sheet, cash and retained earnings.
- **Form against accounts:** revenue (V1), directors (V4), related parties (V10).
- **Identity and ownership:** holdings total 100% (V2), every holder above 25% declared (V3), registration details given (V5). V3 and V5 follow paragraphs 4.4.6, 4.4.9 and 4.3.6 of the [HKMA AML/CFT Guideline, May 2023](https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20230525-4-EN/AML-2.pdf).
- **Warning signs:** audit opinion (V6), going concern (V7), old accounts (V8), expired registration (V9), current ratio (V11).

Checks marked "house rule" are examples. Each firm must set its own thresholds.

## Routing
| Route | When |
|---|---|
| Ready for officer review | All checks passed |
| Manual completion needed | Nothing failed, but a fact was missing |
| Query applicant | A minor check failed |
| Escalate to senior reviewer | A serious check failed (F6, V1, V3, V6, V7, V10) |

## What it does not do
- No identity verification, sanctions screening or company registry lookup.
- No detection of a forged but consistent PDF.
- No scanned documents. There is no OCR step.
- V3 looks at direct holdings only. It does not trace ownership through other companies or trusts.

## Working out the value
No time or cost saving has been measured, so none is claimed. To estimate it for your team, fill this in during a pilot:

| Input | Your figure |
|---|---|
| A. Applications per month | |
| B. Minutes per file today | |
| C. Minutes per file with the tool, including checking its output | |
| D. Cost per officer hour | |
| E. Monthly running cost (model, hosting, support) | |

Monthly value = A x (B - C) / 60 x D - E. Also track missed defects. A faster process that misses more is a loss.
