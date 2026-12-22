# Design notes

A person signing off a handoff needs to know which promise was broken, where to look, and which claims still need evidence. These four projects informed the design. Star counts are a GitHub snapshot from 2026-12-22. Each link points to the source revision reviewed.

| Source | Stars | Mechanism studied | Decision in this skill |
| --- | ---: | --- | --- |
| [obra/superpowers](https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/verification-before-completion/SKILL.md#L10-L35) | 342,054 | Run a fresh verification step before claiming completion. | Read the actual delivery, capture input hashes and recheck any repaired copy. |
| [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/blob/f248b59b641d350a86b1776a40d4e01a9b8ec395/src/assertions/assertionsResult.ts#L218-L310) | 28,717 | Retain individual assertion outcomes during aggregation. | Trace checks to requirements. A failed mandatory check blocks acceptance even if all others pass. |
| [fivetran/great_expectations](https://github.com/fivetran/great_expectations/blob/8af0e83b93a538f6a7e6438efdaa892ad2fb4f00/great_expectations/expectations/core/expect_column_values_to_be_unique.py#L62-L88) | 12,004 | Evaluate uniqueness over a column. | Pair duplicate locations with missing keys and exact field comparisons. Equal row counts can conceal both. |
| [confident-ai/deepeval](https://github.com/confident-ai/deepeval/blob/3b6a94b1a5e84e13b7fe40cf6a3f43b4d97524e7/deepeval/metrics/faithfulness/faithfulness.py#L165-L186) | 20,394 | Extract claims and compare them to supporting material. | The host evaluates meaning. The script checks that excerpts occur in the identified evidence and ties observations to this version. |

The implementation uses the Python standard library and runs independently of these projects.

## Why these boundaries matter

* **Counts can be correct while a handoff is wrong.** The sample has six records but only five distinct orders. The shape check passes while the reconciliation fails.
* **A quote can be real and still mislead.** Ticket T02 in the sample quotes a different ticket. Matching the ticket ID prevents a global text search from accepting it. Whether a broader conclusion is warranted still requires judgment.
* **The owner can open a file that the recipient cannot.** Verify using an authorized check under the requested identity. Without it the result stays open.
* **The evaluator can miss a requirement.** A requirement that lacks a check becomes UNVERIFIED. An obligation omitted from the plan altogether remains a risk. Review the plan against the original request before signing off.
* **Automatic invocation depends on the host.** The installer adds instructions the model can follow. It installs no daemon, scheduled task or background monitor.
