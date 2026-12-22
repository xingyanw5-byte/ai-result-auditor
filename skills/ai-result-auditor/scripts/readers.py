"""Local, read-only evidence readers. No spreadsheet engine or external services."""

import csv
import hashlib
import io
import posixpath
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from xml.etree import ElementTree as ET

MAX_BYTES = 24 * 1024 * 1024


class Unknown(Exception):
    """The supplied material cannot establish the requested fact."""


class Defect(Exception):
    """A required artifact exists in an unacceptable state."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def local(root, name):
    if (
        not isinstance(name, str)
        or not name.strip()
        or PureWindowsPath(name).drive
        or "\\" in name
        or ":" in name
    ):
        raise ValueError("Use relative file paths with forward slashes")
    if any(
        part in ("", ".", "..")
        or part.endswith((" ", "."))
        or PureWindowsPath(part).is_reserved()
        for part in name.split("/")
    ):
        raise ValueError("Path outside the audit folder or ambiguous file name")
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("File resolves outside the audit folder")
    return path


def load_bytes(path):
    if not path.is_file():
        raise Unknown("No regular file at the requested path")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise Unknown("Input exceeds the 24 MiB limit")
    return data


def xml(z, name):
    try:
        info = z.getinfo(name)
    except KeyError as exc:
        raise Unknown(f"Missing OOXML part {name}") from exc
    data = z.read(info)
    if b"<!DOCTYPE" in data.upper() or b"\x00" in data:
        raise Unknown("Unsupported XML declaration or encoding")
    return ET.fromstring(data)


def archive(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    if sum(i.file_size for i in z.infolist()) > 64 * 1024 * 1024 or len(
        z.namelist()
    ) != len(set(z.namelist())):
        z.close()
        raise Unknown("Oversized or ambiguous Office archive")
    return z


def text_lines(name, data):
    ext = Path(name).suffix.lower()
    if ext == ".docx":
        with archive(data) as z:
            root = xml(z, "word/document.xml")
            return [
                "".join(t.text or "" for t in p.findall(".//{*}t"))
                for p in root.findall(".//{*}p")
            ]
    if ext in {".txt", ".md", ".csv", ".tsv", ".json"}:
        return data.decode("utf-8-sig").splitlines()
    raise Unknown(f"Cannot extract text from {ext or 'this file'}")


def letters(n):
    s = ""
    while n:
        n, v = divmod(n - 1, 26)
        s = chr(65 + v) + s
    return s


def xlsx(data, sheet):
    with archive(data) as z:
        book = xml(z, "xl/workbook.xml")
        names = book.findall(".//{*}sheet")
        if not sheet and len(names) != 1:
            raise Unknown("Specify a sheet for a multi-sheet workbook")
        chosen = [n for n in names if not sheet or n.get("name") == sheet]
        if len(chosen) != 1:
            raise Defect(f"Worksheet not found: {sheet}")
        rid = next((v for k, v in chosen[0].attrib.items() if k.endswith("}id")), None)
        links = xml(z, "xl/_rels/workbook.xml.rels")
        targets = [
            n.get("Target", "")
            for n in links
            if rid and n.get("Id") == rid and n.get("TargetMode") != "External"
        ]
        if len(targets) != 1:
            raise Unknown("Could not resolve worksheet")
        target = posixpath.normpath(posixpath.join("xl", targets[0])).lstrip("/")
        if not target.startswith("xl/"):
            raise Unknown("Unexpected worksheet location")
        root = xml(z, target)
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = [
                "".join(t.text or "" for t in si.findall(".//{*}t"))
                for si in xml(z, "xl/sharedStrings.xml")
            ]
        previous = 0
        for row in root.findall(".//{*}sheetData/{*}row"):
            values = {}
            number = int(row.get("r", "0"))
            if number <= previous:
                raise Unknown(
                    "Missing, repeated or out-of-order worksheet row reference"
                )
            previous = number
            for c in row.findall("{*}c"):
                ref = c.get("r", "")
                m = re.fullmatch(r"([A-Z]{1,3})([0-9]+)", ref)
                if not m or int(m[2]) != number:
                    raise Unknown("Invalid worksheet cell reference")
                col = 0
                for char in m[1]:
                    col = col * 26 + ord(char) - 64
                if c.find("{*}f") is not None or c.get("t") == "e":
                    raise Unknown(
                        f"{ref} contains a formula or error. Supply a values-only export."
                    )
                if col in values:
                    raise Unknown("Duplicate cell reference")
                v = c.findtext("{*}v", "")
                if c.get("t") == "inlineStr":
                    v = "".join(t.text or "" for t in c.findall(".//{*}t"))
                elif c.get("t") == "s":
                    if not v.isdigit() or int(v) >= len(strings):
                        raise Unknown(f"Invalid shared string at {ref}")
                    v = strings[int(v)]
                values[col] = v
            values = {k: v for k, v in values.items() if v}
            if values:
                if max(values) > 1024:
                    raise Unknown("Worksheet exceeds 1,024 columns")
                yield number, [values.get(i, "") for i in range(1, max(values) + 1)]


@dataclass
class Table:
    columns: list
    rows: list

    def at(self, row, field):
        return letters(self.columns.index(field) + 1) + str(row)

    def require(self, fields):
        missing = sorted(set(fields) - set(self.columns))
        if missing:
            raise Defect("Missing columns: " + ", ".join(missing))


def visible(value):
    """Require content beyond spaces and Unicode control/format characters."""
    return any(
        not c.isspace() and unicodedata.category(c) not in {"Cc", "Cf"} for c in value
    )


def read_table(name, data, sheet=None):
    ext = Path(name).suffix.lower()
    if ext == ".xlsx":
        records = xlsx(data, sheet)
    elif ext in {".csv", ".tsv"}:
        if sheet:
            raise Unknown("A worksheet name only applies to XLSX")
        records = enumerate(
            csv.reader(
                io.StringIO(data.decode("utf-8-sig"), newline=""),
                delimiter="\t" if ext == ".tsv" else ",",
                strict=True,
            ),
            1,
        )
    else:
        raise Unknown("Use a UTF-8 CSV, TSV or values-only XLSX")
    cols = None
    rows = []
    for i, record in records:
        if not any(v.strip() for v in record):
            continue
        if cols is None:
            cols = [v.strip() for v in record]
            if len(cols) > 1024:
                raise Unknown("Table exceeds 1,024 columns")
            if not all(map(visible, cols)) or len(set(cols)) != len(cols):
                raise Defect("Empty or duplicate column name")
            continue
        if len(record) > len(cols) or (ext != ".xlsx" and len(record) != len(cols)):
            raise Defect(f"Record {i} has an unexpected field count")
        if len(rows) >= 150000 or (len(rows) + 1) * len(cols) > 2000000:
            raise Unknown("Table exceeds the row or cell limit")
        rows.append(
            (i, dict(zip(cols, record + [""] * (len(cols) - len(record)), strict=True)))
        )
    if cols is None:
        raise Defect("Table has no header")
    return Table(cols, rows)


READ_ERRORS = (
    OSError,
    UnicodeError,
    csv.Error,
    ET.ParseError,
    zipfile.BadZipFile,
    RuntimeError,
    LookupError,
    ValueError,
    NotImplementedError,
    OverflowError,
    EOFError,
)


class Evidence:
    """Read inputs once per pass and bind observations to the exact bytes."""

    def __init__(self, root, names):
        self.root = root.resolve()
        self.data = {}
        self.manifest = {}
        self.tables = {}
        for name in sorted(set(names)):
            path = local(self.root, name)
            try:
                data = load_bytes(path)
                self.data[name] = data
                self.manifest[name] = {"sha256": sha(data), "bytes": len(data)}
            except (OSError, Unknown) as exc:
                self.manifest[name] = {
                    "error": str(exc)
                    if isinstance(exc, Unknown)
                    else type(exc).__name__
                }

    def get(self, name, source=False):
        if name not in self.data:
            msg = self.manifest[name]["error"]
            if not source and msg.startswith("No regular"):
                raise Defect("Required file missing: " + name)
            raise Unknown(f"{name}: {msg}")
        if not self.data[name]:
            raise (Unknown if source else Defect)("Empty file: " + name)
        return self.data[name]

    def table(self, name, sheet=None, source=False):
        key = (name, sheet)
        if key not in self.tables:
            try:
                self.tables[key] = read_table(name, self.get(name, source), sheet)
            except Defect as exc:
                if source:
                    raise Unknown(f"Invalid reference {name}: {exc}") from exc
                raise
        return self.tables[key]
