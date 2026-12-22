"""Exercise the public package with fictional data only."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "skills" / "ai-result-auditor"
SCRIPTS = BASE / "scripts"
sys.path.insert(0, str(SCRIPTS))
import audit
from render import html_report


def plan(kind="reconcile", **opts):
    return {
        "requirements": {"R": "Match the brief"},
        "checks": [{"requirement": "R", "id": "c", "type": kind, **opts}],
    }


def match():
    return plan(file="final.csv", source="ref.csv", key="id", fields=["units"])


class Acceptance(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = "id,units\nA,0\nB,7\n"
        self.put("ref.csv", self.data)
        self.put("final.csv", self.data)

    def put(self, name, data):
        (self.root / name).write_bytes(data.encode())

    def check(self, p, expected, obs=None):
        report = audit.run(p, self.root, obs)
        self.assertEqual(report["status"], expected, report)
        return report

    def test_demo(self):
        demo = BASE / "examples"
        report = audit.run(audit.load(demo / "plan.json"), demo)
        self.assertEqual(report["counts"], {"PASS": 2, "FAIL": 2, "UNVERIFIED": 1})
        for finding in ["A03", "Missing order_id=A04", "C3", "B6", "T02"]:
            self.assertIn(finding, str(report["checks"]))

    def test_equal_count_wrong_set(self):
        self.put("final.csv", "id,units\nA,0\nA,0\n")
        self.check(plan("table", file="final.csv", rows=2), "PASS")
        r = self.check(match(), "FAIL")
        self.assertIn("Duplicate id=A at A2, A3", str(r))
        self.assertIn("Missing id=B", str(r))

    def test_blank_is_not_zero(self):
        self.put("final.csv", "id,units\nA,\nB,7\n")
        self.assertIn("B2", str(self.check(match(), "FAIL")))
        self.check(plan("table", file="final.csv", nonempty=["units"]), "FAIL")

    def test_exact_value_whitespace(self):
        self.put("final.csv", "id,units\n A ,0\nB,7 \n")
        self.check(match(), "FAIL")

    def test_wrong_headers_and_ragged_rows(self):
        for text in ("id,id\nA,9", "id,units\nA,9,extra", "id,weight\nA,1"):
            self.put("final.csv", text)
            self.check(match(), "FAIL")

    def test_unicode_and_tsv(self):
        self.put("out.tsv", "\ufeff编号\t数量\n甲\t0\n乙\t7\n\n")
        self.check(
            plan(
                "table",
                file="out.tsv",
                columns=["编号"],
                unique=["编号"],
                rows=2,
                nonempty=["数量"],
            ),
            "PASS",
        )

    def test_missing_reference_vs_missing_delivery(self):
        (self.root / "ref.csv").unlink()
        self.check(match(), "UNVERIFIED")
        (self.root / "final.csv").unlink()
        self.check(match(), "FAIL")

    def test_bad_reference(self):
        for s in ("id,units\n", "id,units\nA,0\nA,1", "id,units\n,1", "id,miss\nA,5"):
            self.put("ref.csv", s)
            self.check(match(), "UNVERIFIED")

    def test_uncovered_blocks_pass(self):
        p = match()
        p["requirements"]["unseen"] = "Styles"
        self.check(p, "UNVERIFIED")
        self.put("final.csv", "")
        self.assertEqual(self.check(p, "FAIL")["counts"]["UNVERIFIED"], 1)

    def test_wrong_citation(self):
        self.put("source.csv", "id,text\nA,Ice blue\nB,Dark red")
        p = plan(
            "citations",
            file="q.csv",
            source="source.csv",
            key="id",
            quote="q",
            source_text="text",
        )
        for line in ["A,red", "B,", "C,blue", ""]:
            self.put("q.csv", "id,q\n" + line)
            self.check(p, "FAIL")
        self.put("q.csv", "id,q\nA,Ice\nA,blue")
        self.check(p, "PASS")

    def test_review_bound_to_content_and_plan(self):
        self.put("note.md", "Sales increased.")
        self.put("facts.txt", "Sales dropped.")
        p = plan("review", files=["note.md"], sources=["facts.txt"])
        r = self.check(p, "UNVERIFIED")
        item = {
            "verdict": "FAIL",
            "reason": "Direction reversed",
            "quotes": {"note.md": "increased", "facts.txt": "dropped"},
        }
        obs = {"run_id": r["run_id"], "results": {"c": item}}
        self.check(p, "FAIL", obs)
        item["quotes"]["facts.txt"] = "rose"
        self.check(p, "UNVERIFIED", obs)
        item["quotes"]["facts.txt"] = "dropped"
        p["requirements"]["R"] = "New request"
        self.check(p, "UNVERIFIED", obs)
        p["requirements"]["R"] = "Match the brief"
        self.put("note.md", "Sales increased. Revised")
        self.check(p, "UNVERIFIED", obs)
        (self.root / "facts.txt").unlink()
        self.check(p, "UNVERIFIED")

    def test_access(self):
        meta = {"actor": "reader", "resource": "folder", "action": "read"}
        p = plan("access", **meta)
        r = self.check(p, "UNVERIFIED")
        now = datetime.now(UTC)
        item = {
            **meta,
            "method": "live_readback",
            "allowed": True,
            "checked_at": now.isoformat(),
            "evidence": "Read first record",
        }
        obs = {"run_id": r["run_id"], "results": {"c": item}}
        self.check(p, "PASS", obs)
        for key, value in [
            ("actor", "owner"),
            ("resource", "other"),
            ("action", "edit"),
            ("method", "link"),
            ("checked_at", (now - timedelta(minutes=16)).isoformat()),
            ("checked_at", (now + timedelta(days=1)).isoformat()),
            ("allowed", "true"),
            ("evidence", ""),
        ]:
            obs["results"]["c"] = {**item, key: value}
            self.check(p, "UNVERIFIED", obs)
        obs["results"]["c"] = {
            **item,
            "allowed": False,
            "evidence": "Permission denied",
        }
        self.check(p, "FAIL", obs)

    def test_unsafe_paths(self):
        for name in ["../x", "C:/a", "/x", "folder//bad", "a:stream", r"file\name"]:
            with self.assertRaises(ValueError):
                audit.run(plan("file", file=name), self.root)

    def test_bad_plan(self):
        for p in [
            plan("ghost"),
            plan("table", file="final.csv", rows=True),
            plan("file", file="x", typo="a"),
            plan("reconcile", file="final.csv", source="final.csv", key="id"),
        ]:
            with self.assertRaises(ValueError):
                audit.run(p, self.root)
        self.put("dup.json", '{"key":"a","key":"b"}')
        with self.assertRaises(ValueError):
            audit.load(self.root / "dup.json")

    def test_html_escape(self):
        p = match()
        p["requirements"]["R"] = "<script>alert(1)</script>"
        html = html_report(self.check(p, "PASS"))
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

    def test_repair_copy(self):
        self.put("final.csv", "id,units\nB,1\n")
        out = self.root / "report"
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        r = audit.run(match(), self.root, out=out, repair_id="c")
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(audit.load(out / "before/audit.json")["status"], "FAIL")
        self.assertEqual(audit.load(out / "after/audit.json")["status"], "PASS")
        self.assertEqual(
            (out / "corrected/final.csv").read_text(encoding="utf-8-sig"),
            "id,units\nB,7\nA,0\n",
        )
        for k, v in before.items():
            self.assertEqual((self.root / k).read_bytes(), v)
        with self.assertRaises(FileExistsError):
            audit.run(match(), self.root, out=out)

    def test_repair_refuses_ambiguity(self):
        for body in [
            "id,units\nA,0\nA,1",
            "id,units\nC,0",
            "id,units\n,0",
            "id,units,extra\nB,0,x",
        ]:
            self.put("final.csv", body)
            with self.assertRaises(ValueError):
                audit.run(match(), self.root, out=self.root / "r", repair_id="c")
        self.put("final.csv", self.data)
        self.put("ref.csv", "id,units\nA,=1\nB,3")
        with self.assertRaises(ValueError):
            audit.run(match(), self.root, out=self.root / "r", repair_id="c")
        self.assertFalse((self.root / "r").exists())

    def test_repair_invalidates_semantic_pass(self):
        p = match()
        p["checks"].append(
            dict(plan("review", files=["final.csv"])["checks"][0], id="judge")
        )
        self.put("final.csv", "id,units\nA,0\n")
        old = self.check(p, "FAIL")
        obs = {
            "run_id": old["run_id"],
            "results": {
                "judge": {
                    "reason": "first value correct",
                    "verdict": "PASS",
                    "quotes": {"final.csv": "A,0"},
                }
            },
        }
        new = audit.run(p, self.root, obs, self.root / "report", "c")
        self.assertEqual(new["status"], "UNVERIFIED")
        self.assertEqual(new["repair"]["original_counts"]["PASS"], 1)

    def test_office_text(self):
        with zipfile.ZipFile(self.root / "doc.docx", "w") as z:
            z.writestr(
                "word/document.xml",
                "<document><body><p><r><t>Unit</t><t>s</t></r></p></body></document>",
            )
        self.check(plan("file", file="doc.docx", contains=["Units"]), "PASS")
        self.check(plan("file", file="doc.docx", contains=["Price"]), "FAIL")

    def test_xlsx(self):
        p = plan(
            "reconcile", file="file.xlsx", source="ref.csv", key="id", fields=["units"]
        )
        for formula in ["", "<f>0+0</f>"]:
            with zipfile.ZipFile(self.root / "file.xlsx", "w") as z:
                z.writestr(
                    "xl/workbook.xml",
                    '<book xmlns:r="urn:r"><sheet name="Data" r:id="s"/><sheet name="Cover" r:id="a"/></book>',
                )
                z.writestr(
                    "xl/_rels/workbook.xml.rels",
                    '<rels><rel Id="s" Target="/xl/worksheets/s.xml"/></rels>',
                )
                z.writestr("xl/sharedStrings.xml", "<sst><si><t>units</t></si></sst>")
                z.writestr(
                    "xl/worksheets/s.xml",
                    f"""<sheet><sheetData>
                <row r="1"><c r="A1" t="inlineStr"><is><t>id</t></is></c><c r="B1" t="s"><v>0</v></c></row>
                <row r="2"><c r="A2"><v>A</v></c><c r="B2">{formula}<v>0</v></c></row>
                <row r="3"><c r="A3"><v>B</v></c><c r="B3"><v>7</v></c></row>
                </sheetData></sheet>""",
                )
            p["checks"][0].pop("sheet", None)
            self.check(p, "UNVERIFIED")
            p["checks"][0]["sheet"] = "Data"
            self.check(p, "UNVERIFIED" if formula else "PASS")

    def test_cli(self):
        for p, code in [
            (match(), 0),
            (plan("file", file="missing"), 2),
            ({"requirements": {"R": "x"}, "checks": []}, 3),
            ({}, 1),
        ]:
            self.put("p.json", json.dumps(p))
            run = subprocess.run(
                [sys.executable, str(SCRIPTS / "audit.py"), str(self.root / "p.json")],
                capture_output=True,
                check=False,
            )
            self.assertEqual(run.returncode, code, run.stderr)
            self.assertIn("status", json.loads(run.stdout))

    def test_isolated_setup(self):
        config = self.root / "AGENTS.md"
        original = b"# Local preferences\r\n"
        config.write_bytes(original)

        def call(arg, ok=True):
            cmd = subprocess.run(
                [sys.executable, str(ROOT / "install.py"), arg],
                env={**os.environ, "CODEX_HOME": str(self.root)},
                capture_output=True,
                check=False,
            )
            self.assertEqual(cmd.returncode == 0, ok, cmd.stderr)

        call("--auto")
        call("--auto")
        self.assertEqual(config.read_bytes().count(b"ai-result-auditor:begin"), 1)
        call("--check")
        call("--off")
        self.assertEqual(config.read_bytes(), original)
        call("--manual")
        installed = self.root / "skills/ai-result-auditor/SKILL.md"
        installed.write_bytes(b"custom")
        call("--auto", False)
        self.assertEqual(installed.read_bytes(), b"custom")
        self.assertEqual(config.read_bytes(), original)

    def test_nonprinting_content(self):
        for invisible in [
            "\u200b",
            "\u2060",
            "\ufeff",
            "\u200c",
            "\u200d",
            "\u202e",
            "\x00",
            "\t \u200b",
        ]:
            self.put("final.csv", f"id,units\nA,{invisible}\nB,1")
            self.check(plan("table", file="final.csv", nonempty=["units"]), "FAIL")
            self.put("ref.csv", f"id,units\nA,1{invisible}2\nB,1")
            self.check(
                plan(
                    "citations",
                    file="final.csv",
                    source="ref.csv",
                    key="id",
                    quote="units",
                    source_text="units",
                ),
                "FAIL",
            )
            self.put("final.csv", f"id,units\n{invisible},3")
            self.check(plan("table", file="final.csv", unique=["id"]), "FAIL")

    def test_visible_formatted_values_survive(self):
        data = "id,units\nA,0\nB,👩‍💻"
        self.put("final.csv", data)
        self.put("ref.csv", data)
        self.check(plan("table", file="final.csv", nonempty=["units"]), "PASS")
        self.check(match(), "PASS")
        self.put("final.csv", "id,units\nA,0\nB,👩💻")
        self.check(match(), "FAIL")

    def test_draft_cannot_promote_unsupported_claims(self):
        for actual in ["FAIL", "UNVERIFIED", "PASS"]:
            for draft in ["FAIL", "UNVERIFIED", "PASS"]:
                expected = (
                    "FAIL"
                    if actual == "FAIL"
                    else "PASS"
                    if actual == draft == "PASS"
                    else "UNVERIFIED"
                )
                self.assertEqual(
                    audit.compare_verdict({"status": actual}, draft)["status"], expected
                )

    def test_bad_reference_and_independent_defect(self):
        self.put("ref.csv", "id,units\nA,0\nA,3")
        self.assertEqual(
            audit.run(match(), self.root, proposed="FAIL")["status"], "UNVERIFIED"
        )
        self.put("final.csv", "id,units\nB,1\nB,2")
        p = match()
        p["checks"].append(
            {**plan("table", file="final.csv", unique=["id"])["checks"][0], "id": "dup"}
        )
        self.assertEqual(audit.run(p, self.root, proposed="PASS")["status"], "FAIL")

    def test_questioned_pass_needs_more_checks(self):
        p = match()
        result = audit.run(p, self.root, proposed="FAIL")
        self.assertEqual(result["counts"]["UNVERIFIED"], 1)
        self.assertEqual(result["status"], "UNVERIFIED")
        self.assertIn("Draft FAIL", html_report(result))
        self.assertEqual(audit.run(p, self.root)["status"], "PASS")
