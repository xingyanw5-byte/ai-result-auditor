"""Install or try AI Result Auditor with the Python standard library."""

import argparse
import hashlib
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


ORIGINAL = {
    "SKILL.md": "389fd788d23d13be57b8687d8585187b5b0e0a5704881c2501f88d1784b50f7c",
    "agents/openai.yaml": "d15d27ab59d2bdd4150f81f57b18ec198871b113ae0427e2e87f8c88e5efb9be",
    "examples/handoff.csv": "83631dd1e6adbee7486dc0639e2c9998f08ec46c874f0c39272c51486e7f3ded",
    "examples/note.md": "070b08676af8a67105a96b5b323e6c9c4cf1c50f5f7dbd13eb93d25cfc2e2339",
    "examples/orders.csv": "d82c6b2c9840a0916cec0d1d3e864702b1fbb58eaeaf0d35286f57ae886561fd",
    "examples/partial.csv": "ae70b0249a74358ffe241a79bcd28aae585639290d7e1427aa648fd5d35f25ab",
    "examples/plan.json": "e8e5814dcfb1710464c2b28e0a6de10bd3682f29162aba12a3c8b43234ec8acf",
    "examples/quotes.csv": "370a202e38d416ad31b2b4bfd0bbdcb0a8e58064dde83dfc697fca73ee90da34",
    "examples/repair-plan.json": "71eb094c541a6a345454a06748f7771eec0162588451507c28e19107c1e8b919",
    "examples/tickets.csv": "29e11833f2ab87da3814ff0001a453d27eaf105c5403f5d71087ee4ca23c2638",
    "references/plan.md": "463c0e6ef20ce946c170fa3afb95223bea4a3f4617e13ba8bd73f942eeb21c05",
    "references/review.md": "47e6358188472b6bfb947acdb53fa294a40ce72ee8065bcd70429476f97041f1",
    "scripts/audit.py": "31de8591815d7ca561cc704fae2356d1fa03d4dac1644c73e80e7acc2d5276c3",
    "scripts/readers.py": "a847eda799b3c085ea711738f40d084a6ff61bdb217856bdcc6a9a2cd05a689d",
    "scripts/render.py": "ff761fbcb0f0bc6925e201d2e11e19211fd12d3122aca53e3e9f2c3c326c9335",
    "scripts/report.html": "55e97f92d469aaac9fb7e962574b5c07e6c3d10424805d8abff5ba538d50ce8a",
}


def upgrade(target):
    if not target.exists():
        install(target)
        return
    try:
        verify(target)
        return
    except ValueError:
        pass
    if target.is_symlink() or target.resolve() != target.absolute():
        raise ValueError("Linked installation. Review the destination manually.")
    for name in FILES:
        current = target / name
        if (
            current.resolve() != target / name
            or not current.is_file()
            or hashlib.sha256(current.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            != ORIGINAL[name]
        ):
            raise ValueError(
                f"Preserved changed or missing file {name}. Review local edits first."
            )
    backup = target.parent.parent / "ai-result-auditor-backups"
    backup.mkdir(exist_ok=True)
    if backup.is_symlink() or backup.resolve() != backup.absolute():
        raise ValueError("Backup path is linked.")
    previous = Path(tempfile.mkdtemp(prefix="v0.1.0-", dir=backup))
    written = []
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage = Path(folder) / NAME
        install(stage)
        for name in FILES:
            (previous / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(target / name, previous / name)
        try:
            for name in FILES:
                if (target / name).read_bytes() != (previous / name).read_bytes():
                    raise ValueError(
                        "Concurrent edit detected. Review the installation."
                    )
                os.replace(stage / name, target / name)
                written.append(name)
            verify(target)
        except (OSError, ValueError):
            for name in written:
                shutil.copyfile(previous / name, target / name)
            raise
    print("Previous version saved to", previous)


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
        "upgrade": "Back up a stock v0.1.0 installation and preserve the current mode",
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
    if args.upgrade:
        upgrade(target)
    elif not args.check:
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
