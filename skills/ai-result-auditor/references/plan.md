# Plan format

Use Python 3.11 or later. Pass a JSON file with exactly two top-level fields. Use the user's language for requirements. Here is a minimal plan.

```json
{
  "requirements": {
    "R1": "Deliver all order IDs with exact quantities.",
    "R2": "Confirm the recipient has read access."
  },
  "checks": [
    {"id":"match","requirement":"R1","type":"reconcile","file":"result.csv","source":"orders.csv","key":"id","fields":["quantity"]},
    {"id":"open","requirement":"R2","type":"access","resource":"orders-folder","actor":"recipient","action":"read"}
  ]
}
```

Every check has a unique id, one requirement ID and a type. Multiple checks can share a requirement. Unmapped requirements generate UNVERIFIED. Use distinct IDs for distinct promises. The check engine cannot detect an omitted requirement that never entered the plan.

| Type | Required fields | Optional fields and behavior |
| --- | --- | --- |
| file | file | min_bytes defaults to 1. contains is a list of exact text fragments. Use a review check for meaning. |
| table | file | At least one of rows (exact count), columns (required names), nonempty (required values), unique (each named column separately unique and nonblank). Lists contain column names. |
| reconcile | file, source, key | Checks exact key coverage and uniqueness on both sides. fields lists other columns to compare as exact strings. |
| citations | file, source, key, quote, source_text | Each quote column value must occur verbatim in the source_text column of the same key. Multiple citations of a key are allowed. Check coverage separately. |
| review | files | List delivered text files. Optional sources lists reference text files. See review.md. |
| access | resource, actor, action | Use safe aliases and a current observation. See review.md. |

Paths use forward slashes relative to --root (defaults to the plan directory). Use one path per file. Use sheet and source_sheet for named XLSX worksheets. Tables accept UTF-8 CSV, TSV, and simple values-only XLSX. Formulas and error cells need a values export. Compare stored values, including dates and leading zeros, with awareness of formatting. Explicitly set the worksheet for multi-sheet books. Completely blank rows are skipped. Header and key edges are trimmed. Other field values are literal. Zero and blank differ. Table coordinates are spreadsheet cells or CSV record positions, including the header. References must be authoritative, scoped and nonempty with unique keys. Duplicate source keys make reconciliation UNVERIFIED.

Use UTF-8 TXT, MD, JSON, CSV, TSV or DOCX main-document paragraphs for text. File existence alone cannot verify layout, charts, image content or slide quality. Leave unsupported assertions uncovered unless actual inspection provides adequate evidence. File limit is 24 MiB, expanded Office archive limit 64 MiB, table limit 1,024 columns, 150,000 rows and 2 million data cells. Split large exports carefully and check for duplicates across parts.

## Commands

Run scripts/audit.py with a plan. Add --out NEW_DIR to write audit.json and index.html. Reports include IDs, excerpts and evidence hashes. Keep them local. Exit codes are 0 PASS, 2 FAIL, 3 UNVERIFIED and 1 for an invalid run. The special demo command exits 0 when it finds the intentional failure. See [sample plan](../examples/plan.json).

With explicit permission add --repair-copy match --out NEW_DIR where match is the reconcile check ID. Only use when the intended CSV is an exact projection of the reference. List every non-key column in fields. Existing order is retained and missing keys appended in reference order. Reference values replace the compared values. Extra keys, duplicate or blank keys and formula-like or signed data block automatic repair. Inspect corrected/, before/ and after/. The new report refers to the corrected copy under the original logical file name. Reassemble a separate evidence folder with the corrected file in place of the original to repeat observations. Never edit the source.

## Invisible text and ambiguous sources

Whitespace or Unicode control and format characters alone cannot satisfy a key, required value, header or quote. Legitimate embedded formatting in visible text is retained for exact comparison. A duplicate source key makes the reference unreliable. Separate errors evident from the delivery alone (such as duplicate delivery IDs or blank required cells) from mismatches that depend on a broken source. Use an independent table check for each delivery constraint.

## Reconcile a draft decision

Use --proposed PASS, FAIL or UNVERIFIED on a fresh audit of the original inputs. Confirmed failures take priority. Unresolved checks remain UNVERIFIED. If checks all pass but the draft raises a concern, the report holds acceptance until a new check addresses that concern. The JSON decision field preserves both inputs. Use a separate audit for a repaired copy.
