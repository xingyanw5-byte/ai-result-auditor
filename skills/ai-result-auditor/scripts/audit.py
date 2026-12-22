"""Evidence-first acceptance checks for AI-assisted work."""

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from readers import (
    READ_ERRORS,
    Defect,
    Evidence,
    Unknown,
    load_bytes,
    local,
    sha,
    text_lines,
    visible,
)

PASS, FAIL, OPEN = "PASS", "FAIL", "UNVERIFIED"
SPEC = {
    "file": (["file"], ["min_bytes", "contains"]),
    "table": (["file"], ["sheet", "rows", "columns", "nonempty", "unique"]),
    "reconcile": (["file", "source", "key"], ["sheet", "source_sheet", "fields"]),
    "citations": (
        ["file", "source", "key", "quote", "source_text"],
        ["sheet", "source_sheet"],
    ),
    "review": (["files"], ["sources"]),
    "access": (["resource", "actor", "action"], []),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def clean(value):
    return isinstance(value, str) and visible(value)


def strict_object(items):
    result = {}
    for k, v in items:
        require(k not in result, f"Duplicate JSON key: {k}")
        result[k] = v
    return result


def load(path):
    return json.loads(
        load_bytes(path).decode("utf-8-sig"), object_pairs_hook=strict_object
    )


def validate(plan):
    require(
        isinstance(plan, dict) and set(plan) == {"requirements", "checks"},
        "Expected requirements and checks",
    )
    req = plan["requirements"]
    require(
        isinstance(req, dict)
        and req
        and all(clean(k) and clean(v) for k, v in req.items()),
        "List the original requirements by ID",
    )
    require(isinstance(plan["checks"], list), "checks must be a list")
    seen = set()
    paths = []
    for c in plan["checks"]:
        require(
            isinstance(c, dict) and clean(c.get("type")) and c["type"] in SPEC,
            "Unsupported check type",
        )
        needs, opts = SPEC[c["type"]]
        keys = set(needs + ["id", "type", "requirement"])
        require(
            keys <= c.keys() <= keys.union(opts),
            f"Missing or unsupported fields on {c.get('id')}",
        )
        require(
            clean(c["id"])
            and c["id"] not in seen
            and not c["id"].startswith("uncovered/"),
            "Duplicate or invalid check ID",
        )
        seen.add(c["id"])
        require(
            clean(c["requirement"]) and c["requirement"] in req,
            "Unrecognized requirement",
        )
        for k, v in c.items():
            if k in ("rows", "min_bytes"):
                require(type(v) is int and v >= int(k == "min_bytes"), "Invalid limit")
            elif k in (
                "files",
                "sources",
                "fields",
                "columns",
                "nonempty",
                "unique",
                "contains",
            ):
                require(
                    isinstance(v, list)
                    and v
                    and all(map(clean, v))
                    and len(set(v)) == len(v),
                    f"Invalid {k} list",
                )
            else:
                require(clean(v), f"Empty or invalid field {k}")
        if c["type"] == "table":
            require(
                any(k in c for k in ["rows", "columns", "nonempty", "unique"]),
                "Specify a table assertion",
            )
        if "source" in c:
            require(
                c["source"] != c["file"]
                or (
                    c.get("source_sheet")
                    and c.get("sheet")
                    and c["sheet"] != c["source_sheet"]
                ),
                "A deliverable cannot verify itself",
            )
            require(
                c["key"] not in c.get("fields", []),
                "The key cannot also be a compared field",
            )
        paths.extend(c[k] for k in ("file", "source") if k in c)
        if "sources" in c:
            require(
                set(c["files"]).isdisjoint(c["sources"]),
                "Review files and references overlap",
            )
        paths.extend(c.get("files", []) + c.get("sources", []))
    return paths


def index(table, key):
    table.require([key])
    rows = defaultdict(list)
    errors = []
    for n, r in table.rows:
        value = r[key].strip()
        if not visible(value):
            errors.append(f"{table.at(n, key)}: blank key")
        else:
            rows[value].append((n, r))
    for value, group in rows.items():
        if len(group) > 1:
            errors.append(
                f"Duplicate {key}={value} at "
                + ", ".join(table.at(i, key) for i, _ in group)
            )
    return rows, errors


def compare(c, ev):
    actual = ev.table(c["file"], c.get("sheet"))
    reference = ev.table(c["source"], c.get("source_sheet"), True)
    key = c["key"]
    cites = c["type"] == "citations"
    fields = c.get("fields", [])
    actual.require([key] + ([c["quote"]] if cites else fields))
    try:
        reference.require([key] + ([c["source_text"]] if cites else fields))
        expected, problems = index(reference, key)
    except Defect as exc:
        raise Unknown(f"Reference schema: {exc}") from exc
    if problems or not expected:
        raise Unknown(
            "Unusable reference: "
            + ("; ".join(problems[:3]) or "no data rows")
            + ". Reference-dependent mismatches are unverified until the source is resolved. "
            "Report independent delivery defects separately."
        )
    found, errors = index(actual, key)
    if cites:
        errors = [e for e in errors if not e.startswith("Duplicate ")]
        if not actual.rows:
            errors.append("No citations delivered")
    else:
        for k in expected.keys() - found.keys():
            errors.append(
                f"Missing {key}={k} (reference {reference.at(expected[k][0][0], key)})"
            )
    for k, group in found.items():
        for n, row in group:
            if k not in expected:
                errors.append(f"{actual.at(n, key)}: unknown {key}={k}")
                continue
            src, truth = expected[k][0]
            if cites:
                quote = row[c["quote"]]
                if not visible(quote):
                    errors.append(
                        f"{actual.at(n, c['quote'])}: empty or invisible quote for {k}"
                    )
                elif quote not in truth[c["source_text"]]:
                    errors.append(
                        f"{actual.at(n, c['quote'])}: quote for {k} not in {c['source']}!{reference.at(src, c['source_text'])}"
                    )
            for f in fields:
                if row[f] != truth[f]:
                    errors.append(
                        f"{actual.at(n, f)}: {k} / {f} differs from {c['source']}!{reference.at(src, f)}"
                    )
    return (
        sorted(errors),
        f"{len(actual.rows)} records, {len(found)} distinct keys, {len(expected)} reference keys",
    )


def observation(c, ev, obs, run):
    if c["type"] == "review":
        for name in c["files"]:
            ev.get(name)
        for name in c.get("sources", []):
            ev.get(name, True)
    if not obs or obs.get("run_id") != run:
        raise Unknown("Collect a fresh observation for this run")
    item = obs.get("results", {}).get(c["id"])
    if not isinstance(item, dict):
        raise Unknown("No independent observation supplied")
    if c["type"] == "access":
        if (
            any(c[k] != item.get(k) for k in ("actor", "action", "resource"))
            or item.get("method") != "live_readback"
        ):
            raise Unknown(
                "Need a fresh, matching access check for this actor and resource"
            )
        try:
            stamp = datetime.fromisoformat(item["checked_at"])
            age = (datetime.now(UTC) - stamp).total_seconds()
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise Unknown("Missing or invalid observation timestamp") from exc
        if (
            age < -30
            or age > 900
            or not clean(item.get("evidence"))
            or type(item.get("allowed")) is not bool
        ):
            raise Unknown("Access check must be current, explicit and supported")
        return (
            (PASS if item["allowed"] else FAIL),
            item["evidence"],
            [f"{c['action']} as {c['actor']} at {item['checked_at']}"],
        )
    if item.get("verdict") not in (PASS, FAIL) or not clean(item.get("reason")):
        raise Unknown("Supply a reasoned review verdict")
    quotes = item.get("quotes")
    if not isinstance(quotes, dict) or quotes.keys() != set(
        c["files"] + c.get("sources", [])
    ):
        raise Unknown("Supply a supporting excerpt from each requested file")
    locations = []
    for name, quote in quotes.items():
        lines = text_lines(name, ev.get(name))
        n = next(
            (i for i, line in enumerate(lines, 1) if clean(quote) and quote in line),
            None,
        )
        if n is None:
            raise Unknown(f"Review quote not found verbatim in {name}")
        locations.append(
            f"{name} · {'paragraph' if name.lower().endswith('.docx') else 'line'} {n}: {quote}"
        )
    return item["verdict"], item["reason"], locations


def evaluate(c, ev, obs, run):
    kind = c["type"]
    if kind in ("review", "access"):
        return observation(c, ev, obs, run)
    name = c["file"]
    errors = []
    if kind == "file":
        data = ev.get(name)
        summary = f"{name} · {len(data)} bytes"
        if len(data) < c.get("min_bytes", 1):
            errors.append("Below minimum file size")
        if c.get("contains"):
            text = "\n".join(text_lines(name, data))
            errors.extend(
                f"Missing required text: {s}" for s in c["contains"] if s not in text
            )
    elif kind == "table":
        tab = ev.table(name, c.get("sheet"))
        tab.require(c.get("columns", []) + c.get("nonempty", []) + c.get("unique", []))
        summary = f"{name} · {len(tab.rows)} data rows, {len(tab.columns)} columns"
        if "rows" in c and len(tab.rows) != c["rows"]:
            errors.append(f"Expected {c['rows']} rows, found {len(tab.rows)}")
        if not tab.rows and "rows" not in c and (c.get("nonempty") or c.get("unique")):
            errors.append("No data rows to check")
        for n, row in tab.rows:
            for f in c.get("nonempty", []):
                if not visible(row[f]):
                    errors.append(f"{tab.at(n, f)}: missing {f} (empty or invisible)")
        for f in c.get("unique", []):
            errors.extend(index(tab, f)[1])
    else:
        errors, summary = compare(c, ev)
    return FAIL if errors else PASS, summary, errors


def audit(plan, root, obs=None, override=None):
    paths = validate(plan)
    for c in plan["checks"]:
        if "source" in c and not (
            c.get("source_sheet")
            and c.get("sheet")
            and c["sheet"] != c["source_sheet"]
            and c["file"].lower().endswith(".xlsx")
        ):
            actual = local(root, c["file"])
            source = local(root, c["source"])
            require(
                actual != source
                and not (
                    actual.exists() and source.exists() and actual.samefile(source)
                ),
                "Reference and output resolve to the same file",
            )
    if not root.is_dir():
        raise Unknown("Evidence directory unavailable")
    aliases = {}
    for name in set(paths):
        path = local(root, name)
        if path.is_file():
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino) if stat.st_ino else path
            require(identity not in aliases, "Use a single path for each file")
            aliases[identity] = name
    ev = Evidence(root, paths)
    if override:
        name, content = override
        ev.data[name] = content
        ev.manifest[name] = {"sha256": sha(content), "bytes": len(content)}
    run = sha(
        json.dumps([plan, ev.manifest], sort_keys=True, ensure_ascii=False).encode()
    )
    if obs is not None:
        require(
            isinstance(obs, dict) and isinstance(obs.get("results"), dict),
            "Expected observations with results",
        )
    checks = []
    for c in plan["checks"]:
        try:
            status, detail, issues = evaluate(c, ev, obs, run)
        except Defect as exc:
            status, detail, issues = FAIL, str(exc), []
        except (Unknown, *READ_ERRORS) as exc:
            status, detail, issues = OPEN, str(exc) or "Unsupported content", []
        checks.append(
            {
                "id": c["id"],
                "requirement": c["requirement"],
                "type": c["type"],
                "status": status,
                "detail": detail,
                "evidence": issues,
                "target": c.get("file")
                or c.get("resource")
                or ", ".join(c.get("files", [])),
            }
        )
    for key in plan["requirements"]:
        if not any(r["requirement"] == key for r in checks):
            checks.append(
                {
                    "id": "uncovered/" + key,
                    "requirement": key,
                    "type": "coverage",
                    "status": OPEN,
                    "detail": "No check maps to this requirement",
                    "evidence": [],
                    "target": "",
                }
            )
    counts = {
        state: sum(c["status"] == state for c in checks) for state in (PASS, FAIL, OPEN)
    }
    return {
        "status": FAIL if counts[FAIL] else OPEN if counts[OPEN] else PASS,
        "run_id": run,
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "counts": counts,
        "requirements": plan["requirements"],
        "checks": checks,
        "files": ev.manifest,
    }, ev


def repair(plan, ev, check_id):
    """Rebuild a narrow CSV copy. Do not infer the intended value of ambiguous cells."""
    c = next((x for x in plan["checks"] if x["id"] == check_id), None)
    require(
        c and c["type"] == "reconcile" and c["file"].lower().endswith(".csv"),
        "Copy repair requires a CSV reconcile check",
    )
    require(
        all(
            x.get("source") != c["file"] and c["file"] not in x.get("sources", [])
            for x in plan["checks"]
        ),
        "Never repair a reference file",
    )
    a = ev.table(c["file"])
    b = ev.table(c["source"], c.get("source_sheet"), True)
    key = c["key"]
    fields = c.get("fields", [])
    require(
        set(a.columns) == {key, *fields},
        "Repair requires every non-key column to be explicitly compared",
    )
    b.require(a.columns)
    src, err = index(b, key)
    dest, err2 = index(a, key)
    require(
        src and not err and not err2,
        "Ambiguous, blank or duplicate keys prevent repair",
    )
    require(
        not (dest.keys() - src.keys()),
        "Unexpected keys require a decision. No rows dropped.",
    )
    order = list(dest) + [k for k in src if k not in dest]
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=a.columns)
    require(
        not any(v.lstrip().startswith(("=", "+", "-", "@")) for v in a.columns),
        "Unsafe column name",
    )
    writer.writeheader()
    for k in order:
        record = {f: src[k][0][1][f] for f in a.columns}
        for v in record.values():
            require(
                not v.lstrip().startswith(("=", "+", "-", "@"))
                and not v.startswith(("\t", "\r", "\n")),
                "Formula-like or signed text requires manual review",
            )
        writer.writerow(record)
    return c["file"], out.getvalue().encode("utf-8-sig")


def write_report(directory, report):
    from render import html_report

    directory.mkdir(parents=True, exist_ok=False)
    for name, data in [
        ("audit.json", json.dumps(report, ensure_ascii=False, indent=2)),
        ("index.html", html_report(report)),
    ]:
        (directory / name).write_text(data, encoding="utf8")


def compare_verdict(report, proposed):
    """Reconcile a draft verdict with fresh checks. Never promote an unresolved claim."""
    require(proposed in (PASS, FAIL, OPEN), "Invalid proposed verdict")
    actual = report["status"]
    status = (
        FAIL if actual == FAIL else OPEN if actual == OPEN or proposed != PASS else PASS
    )
    if actual == proposed:
        reason = "Draft and evidence agree."
    elif actual == FAIL:
        reason = "Confirmed defects block acceptance. Inspect failing checks."
    elif actual == OPEN:
        reason = "Resolve missing evidence before assigning blame or accepting. Add checks for any independent defects."
    else:
        reason = "The draft identifies an unresolved concern. Extend the plan and recheck before acceptance."
    return {"proposed": proposed, "checks": actual, "status": status, "reason": reason}


def run(plan, root, obs=None, out=None, repair_id=None, proposed=None):
    report, ev = audit(plan, root, obs)
    if proposed is not None:
        require(not repair_id, "Reconcile a draft against one snapshot at a time")
        decision = compare_verdict(report, proposed)
        report["decision"] = decision
        if decision["status"] != report["status"]:
            key = "review/draft"
            while key in report["requirements"] or any(
                c["id"] == key for c in report["checks"]
            ):
                key += "-extra"
            report["requirements"] = {
                **report["requirements"],
                key: "Resolve the discrepancy with the draft verdict",
            }
            report["checks"].append(
                {
                    "id": key,
                    "requirement": key,
                    "type": "review",
                    "status": OPEN,
                    "detail": decision["reason"],
                    "target": "Draft verdict",
                    "evidence": [],
                }
            )
            report["counts"][OPEN] += 1
            report["status"] = OPEN
    if repair_id:
        require(out is not None, "Specify a new --out directory for copy repair")
        require(
            any(
                r["id"] == repair_id
                and r["type"] == "reconcile"
                and r["status"] == FAIL
                for r in report["checks"]
            ),
            "Select a failed reconciliation check",
        )
        name, data = repair(plan, ev, repair_id)
        before = report
        after, second = audit(plan, root, obs, (name, data))
        require(
            ev.manifest == {**second.manifest, name: ev.manifest[name]}
            and ev.get(name) == load_bytes(local(root, name)),
            "Inputs changed during repair. Audit again.",
        )
        out.mkdir(parents=True, exist_ok=False)
        copy = out / "corrected" / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(data)
        report, _ = audit(plan, root, obs, (name, load_bytes(copy)))
        require(
            report["run_id"] == after["run_id"],
            "Recheck failed. Discard the copy and rerun.",
        )
        report["repair"] = {
            "copy": "corrected/" + name,
            "original": before["status"],
            "original_counts": before["counts"],
            "original_run": before["run_id"],
        }
        write_report(out / "before", before)
        write_report(out / "after", report)
    elif out:
        write_report(out, report)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Audit delivered work against a requirement checklist."
    )
    parser.add_argument("plan", help="Plan JSON, or demo to run the bundled example")
    parser.add_argument(
        "--root", type=Path, help="Evidence directory. Defaults to the plan directory."
    )
    parser.add_argument(
        "--observations",
        type=Path,
        help="Reviewed evidence for access and semantic checks",
    )
    parser.add_argument(
        "--out", type=Path, help="Create a new directory for audit.json and index.html"
    )
    parser.add_argument(
        "--repair-copy",
        metavar="CHECK",
        help="With permission, correct a complete CSV projection into a separate copy",
    )
    parser.add_argument(
        "--proposed",
        choices=[PASS, FAIL, OPEN],
        help="Check a draft verdict against this snapshot",
    )
    args = parser.parse_args()
    demo = args.plan == "demo"
    if demo:
        require(
            not (args.root or args.observations or args.repair_copy or args.proposed),
            "Demo uses only bundled fixtures",
        )
    path = (
        Path(__file__).resolve().parents[1] / "examples" / "plan.json"
        if demo
        else Path(args.plan)
    )
    plan = load(path)
    observations = load(args.observations) if args.observations else None
    report = run(
        plan,
        args.root or path.resolve().parent,
        observations,
        args.out,
        args.repair_copy,
        args.proposed,
    )
    if demo:
        print(
            "DEMO | Fictional handoff. A failed audit is the expected result.",
            file=sys.stderr,
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if demo:
        return 0 if report["counts"] == {PASS: 2, FAIL: 2, OPEN: 1} else 1
    return {PASS: 0, FAIL: 2, OPEN: 3}[report["status"]]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (Unknown, Defect, *READ_ERRORS) as exc:
        print(json.dumps({"status": OPEN, "error": str(exc)}, ensure_ascii=False))
        sys.exit(1)
