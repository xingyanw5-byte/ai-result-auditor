"""Static, self-contained audit report. All evidence is escaped and inert."""

from html import escape


def html_report(report):
    from pathlib import Path
    from string import Template

    e = escape
    rows = []
    for row in sorted(
        report["checks"],
        key=lambda r: ["FAIL", "UNVERIFIED", "PASS"].index(r["status"]),
    ):
        detail = "".join(f"<li>{e(v)}</li>" for v in row["evidence"][:16])
        if len(row["evidence"]) > 16:
            detail += "<li>More findings in audit.json</li>"
        title = report["requirements"][row["requirement"]]
        kind = row["type"]
        status = row["status"]
        rows.append(f"""<article data-status="{status}"><div class="labels"><b class="{status}">{status}</b>
        <code>{e(row["id"])} / {e(kind)}</code></div><div><h2>{e(title)}</h2>
        <p>{e(row["detail"])}</p><ul>{detail}</ul>
        <small>{e(row["target"])}</small></div></article>""")
    files = "".join(
        f"<li>{e(name)} · {e(data.get('sha256', data.get('error', 'unavailable')))}</li>"
        for name, data in report["files"].items()
    )
    counts = report["counts"]
    note = ""
    if "decision" in report:
        item = report["decision"]
        note = f"<aside>Draft {e(item['proposed'])} · Checks {e(item['checks'])}. {e(item['reason'])}</aside>"
    if "repair" in report:
        item = report["repair"]
        note = f"<aside>Recheck of {e(item['copy'])}. The original remains {item['original']}. See before/index.html.</aside>"
    title = {
        "FAIL": "Changes required",
        "UNVERIFIED": "Evidence needed",
        "PASS": "All listed checks passed",
    }[report["status"]]
    return Template(
        Path(__file__).with_name("report.html").read_text(encoding="utf8")
    ).substitute(
        title=title,
        run=report["run_id"][:12],
        date=report["checked_at"][:10],
        files=files,
        note=note,
        total=len(rows),
        passed=counts["PASS"],
        failed=counts["FAIL"],
        open_count=counts["UNVERIFIED"],
        rows="".join(rows),
    )
