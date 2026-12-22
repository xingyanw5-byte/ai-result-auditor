# AI Result Auditor

**Can I hand this work over?** A Codex skill for checking AI-generated spreadsheets, reports and file handoffs against the original request.

A six-row handoff can pass a row-count check while dropping an order, duplicating another and turning zero into a blank. The bundled example also includes a real quote attributed to the wrong support ticket and a folder whose recipient access is unknown.

[Download the latest ZIP](https://github.com/xingyanw5-byte/ai-result-auditor/releases/latest/download/ai-result-auditor.zip) · [Installation and examples](docs/guide.md) · [Design decisions](docs/research.md) · [Check format](skills/ai-result-auditor/references/plan.md)

![Offline example showing duplicate and missing orders, a misattributed quote and an unverified recipient](docs/demo.png)

## Try it in a minute

Use Python 3.11 or newer. The offline demo works without Codex, a model key or third-party Python packages.

1. Download and extract the ZIP. On Windows, open **install.cmd** and select **5** for the demo.
2. Open the printed **index.html** path. Expect **2 passed, 2 failed, 1 unverified**. Click a status to filter the report.
3. To use with Codex, open the menu again and choose **1** for automatic checks or **2** for on-demand use. Start a new conversation in a folder with your files.

On macOS or Linux, run `python3 install.py --demo` or `python3 install.py --auto` inside the extracted folder. Windows users can run the same commands with `python`.

## Ask in ordinary language

> Check whether handoff.csv is ready to send. Every order in orders.csv must appear exactly once with the right owner and units. Tell me where the errors are. Leave both files untouched.

> Check each claim in the weekly memo against the interview notes. Flag any conclusion that overstates what respondents actually said.

> Save a corrected copy of partial.csv using orders.csv as the source of truth. Recheck the copy and tell me what changed.

The host model translates the original brief into a checklist, reads the evidence and judges meaning. Python checks file contents, exact records, quotes and evidence consistency. The script produces an offline HTML report and machine-readable JSON. Conversational use requires a host with access to the relevant files and permission to run Python.

| Decision | Meaning |
| --- | --- |
| **PASS** | Every listed check passed for this input snapshot. |
| **FAIL** | At least one requirement failed. Other evidence gaps stay visible. |
| **UNVERIFIED** | No confirmed failure, but some required evidence or checks are missing. |

## Scope and privacy

* Tables support UTF-8 CSV, TSV and values-only XLSX. Text checks support TXT, Markdown, JSON, CSV, TSV and DOCX body paragraphs. Use exact ticket IDs to validate quotations.
* Access requires an authorized live check as the intended recipient. The engine validates host-supplied observations and cannot authenticate the observer. A link alone leaves access unverified.
* The optional repair command only writes a separate CSV copy for an unambiguous projection of a trusted source. It refuses duplicate or unexpected keys. Both versions get reports.
* The local scripts make no network requests. Your AI host may process the evidence it reads. Keep private files, plans, quotes and reports outside public repositories. Bundled examples use fictional data.
* Automatic mode adds removable instructions to your Codex profile. Invocation depends on the host. Explicitly mention `$ai-result-auditor` if needed.

See the [usage guide](docs/guide.md) for a reproducible repair, troubleshooting and removal. See [review evidence](skills/ai-result-auditor/references/review.md) for how model judgments and access observations are handled.

## Test locally

```sh
python -X utf8 -m unittest discover -s tests -v
```

Tests run on temporary fixtures, including isolated installer checks, changed evidence, failed access, wrong quotes, unsupported formulas and readback of repaired copies.

## What's new in v0.1.1

Invisible formatting alone can no longer satisfy required fields, keys or citations. If a draft decision conflicts with the evidence, rerun the audit with `--proposed PASS`, `--proposed FAIL` or `--proposed UNVERIFIED`. Confirmed defects still block acceptance. Missing reference evidence requires investigation. Use `python install.py --upgrade` to back up and update an unmodified v0.1.0 installation while preserving automatic selection.
