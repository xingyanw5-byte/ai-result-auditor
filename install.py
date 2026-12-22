"""Install or try AI Result Auditor with the Python standard library."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NAME = "ai-result-auditor"
SOURCE = Path(__file__).resolve().parent / "skills" / NAME
FILES = [
    "SKILL.md",
    "agents/openai.yaml",
    "references/plan.md",
    "references/review.md",
    "scripts/audit.py",
    "scripts/readers.py",
    "scripts/render.py",
    "scripts/report.html",
    "examples/plan.json",
    "examples/repair-plan.json",
    "examples/orders.csv",
    "examples/handoff.csv",
    "examples/partial.csv",
    "examples/quotes.csv",
    "examples/tickets.csv",
    "examples/note.md",
]
START = "<!-- ai-result-auditor:begin -->"
END = "<!-- ai-result-auditor:end -->"


def instructions(target):
    return f"""
{START}
## AI Result Auditor

Use the ai-result-auditor skill at {target.as_posix()}/SKILL.md when asked to accept or verify delivered work, and before declaring a spreadsheet, report, exported dataset or file handoff complete. Skip casual conversation, drafts, unrelated changes and explicit opt-outs. Check the original requirements against fresh evidence. Run the bundled local checks for supported artifacts and report confirmed defects and unverified items separately in the user's language. Keep private evidence local and use only authorized sources. This instruction grants no permission to change deliverables, sharing or external systems. Repair a separate copy only on request.
{END}
"""


def configure(home, target, enabled):
    path = home / "AGENTS.md"
    if path.is_symlink():
        raise ValueError(
            "Review the AGENTS.md symlink before configuring automatic mode."
        )
    original = path.read_bytes() if path.exists() else b""
    text = original.decode("utf8")
    block = instructions(target)
    if START in text or END in text:
        if text.count(START) != 1 or text.count(END) != 1 or block not in text:
            raise ValueError(
                "Edited or ambiguous automatic instructions. Review AGENTS.md manually."
            )
        text = text.replace(block, "")
    if enabled:
        text += block
    if original == text.encode():
        return
    home.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=home, delete=False) as fh:
        fh.write(text.encode())
    tmp = Path(fh.name)
    try:
        if path.exists():
            shutil.copymode(path, tmp)
        if (path.read_bytes() if path.exists() else b"") != original:
            raise ValueError("Instructions changed during setup. Retry.")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def install(target):
    if target.exists() or target.is_symlink():
        verify(target)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / NAME
        for name in FILES:
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / name, dest)
        stage.rename(target)


def verify(target):
    if target.is_symlink():
        raise ValueError("Refusing a linked skill directory.")
    for name in FILES:
        file = target / name
        if (
            not file.is_file()
            or file.resolve() != target.resolve() / name
            or file.read_bytes().replace(b"\r\n", b"\n")
            != (SOURCE / name).read_bytes().replace(b"\r\n", b"\n")
        ):
            raise ValueError(
                f"Missing or changed {name}. Back up local edits and move the existing installation before reinstalling."
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for name, help_text in {
        "auto": "Install and enable automatic checks",
        "manual": "Install with automatic instructions off",
        "off": "Remove the automatic instruction block",
        "check": "Verify installed files and run a self-test",
        "demo": "Try the offline example without installing",
    }.items():
        modes.add_argument("--" + name, action="store_true", help=help_text)
    args = parser.parse_args()
    home = (
        Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        .expanduser()
        .resolve()
    )
    target = home / "skills" / NAME
    if args.demo:
        out = Path(tempfile.mkdtemp(prefix="auditor-demo-")) / "report"
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(SOURCE / "scripts" / "audit.py"),
                "demo",
                "--out",
                str(out),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        print("Open this offline report in your browser:", out / "index.html")
        return
    if args.off:
        configure(home, target, False)
        print("Automatic instructions removed. The skill remains available.")
        return
    if not args.check:
        install(target)
        configure(home, target, args.auto)
    verify(target)
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(target / "scripts" / "audit.py"),
            "demo",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    config = home / "AGENTS.md"
    automatic = config.is_file() and instructions(target) in config.read_bytes().decode(
        "utf8"
    )
    print(f"Self-test passed | {target}")
    print("Automatic instructions:", "ON" if automatic else "OFF")
    if not args.check:
        print("Start a new Codex conversation to load the skill.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Setup failed: {exc}")
