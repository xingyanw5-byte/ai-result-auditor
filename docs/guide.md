# Installation and field guide

## Install

Extract the complete [release ZIP](https://github.com/xingyanw5-byte/ai-result-auditor/releases/latest/download/ai-result-auditor.zip) into a normal folder. Keep the skills subfolder next to install.py. Use Python 3.11+ and a Codex environment that allows local Python commands. On Windows double-click install.cmd. If Python is available only through the launcher, substitute `py -3.11` for `python` below. On macOS and Linux use `python3`.

| Menu | Command | Effect |
| --- | --- | --- |
| 1 | `python install.py --auto` | Install, enable automatic handoff checks and run a self-test. |
| 2 | `python install.py --manual` | Install with the automatic instruction block off. Codex can still select the skill when relevant. |
| 3 | `python install.py --check` | Compare installed files to this release and verify the demo result. |
| 4 | `python install.py --off` | Remove just the managed block. |
| 5 | `python install.py --demo` | Build a temporary local report from fictional inputs without installing. |

The default destination is `~/.codex/skills/ai-result-auditor`. The installer honors CODEX_HOME. Automatic mode appends a marked section to AGENTS.md in that home. It covers acceptance requests and the delivery of spreadsheets, reports, datasets and file handoffs. It skips casual conversation and drafts. It grants no sharing or editing rights. Start a fresh Codex chat after changing modes.

If the self-test prints a message about an expected failure, look for **Self-test passed**. The example deliberately includes defects. For an unmodified v0.1.0 installation run `python install.py --upgrade` to back up the installed files and keep the current mode. If a previous install differs, back up your edits and move its folder out of the skills directory before installing again. To remove the skill, turn off automatic checks, then remove only the ai-result-auditor directory at the location printed by the installer. Keep any other skills and the rest of AGENTS.md intact.

## A first live conversation

Open the extracted skills/ai-result-auditor/examples directory in Codex. Ask in your preferred language.

> Can I deliver handoff.csv? Use orders.csv as the source. Check exactly one row per order, the owner, and the number of units. Keep the originals unchanged.

Expected findings include duplicate A03 at A4 and A5, missing A04, blank units for A02 at C3 and a different owner for A05 at B6. The file still has six rows. When automatic selection is unavailable, begin with `$ai-result-auditor`.

For a real handoff, supply the original request, location of the actual delivery, trusted reference and any exceptions. State whether you want a read-only review or a corrected copy. Ask to see the requirement list if the scope is complicated. For a shared file, specify the recipient role and requested action. Never send credentials.

## Reproduce the two demos

Run from the extracted project root. Use fresh folder names on each run.

```sh
python -X utf8 skills/ai-result-auditor/scripts/audit.py demo --out reports/first
python -X utf8 skills/ai-result-auditor/scripts/audit.py skills/ai-result-auditor/examples/repair-plan.json --repair-copy orders --out reports/repair
```

The first command produces reports/first/index.html. The second uses a different sample with unique keys. Inspect reports/repair/before/index.html, corrected/partial.csv and after/index.html under reports/repair. The initial comparison fails. The corrected copy passes the order comparison. The original partial.csv remains unchanged. A repair only addresses the listed columns. Other promises still require checks.

## Interpret a report

The report lists failed checks first. Each card names the requirement and the affected artifact. One underlying issue can affect several checks. The HTML view limits each list to 16 findings. Inspect audit.json for all locations, exact hashes and timestamps. Treat every report as private. A passed report covers the listed checks and recorded snapshot only.

| Symptom | What to do |
| --- | --- |
| UNVERIFIED on a workbook | Select the exact worksheet or make a fresh values-only export. Check the time window, units and filters. |
| UNVERIFIED on a claim | Supply the original source and review the claim in context. Recollect quotes after any input changes. |
| UNVERIFIED on sharing | Obtain an authorized readback under the recipient identity. Owner-side access alone is insufficient. |
| Repair refused | Resolve duplicate or unexpected keys, missing columns or ambiguous sources manually. Keep the original intact. |
| No automatic check | Start a new conversation, run the installation check and try the explicit skill name. Confirm the host can execute Python. |
| Setup warns about an edited block | Inspect the ai-result-auditor markers in your personal AGENTS.md. The installer stops to protect local edits. |

For custom plans and exit codes, see [the plan reference](../skills/ai-result-auditor/references/plan.md). For report interpretation and access checks see [the observation guide](../skills/ai-result-auditor/references/review.md).
