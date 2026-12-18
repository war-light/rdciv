"""A tiny xlsx reader (standard library only): every sheet as a list of rows of strings or None."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def sheet_names(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.find(f"{_M}sheets")]


def read_sheet(path: Path, name: str | None = None) -> list[list[str | None]]:
    """Rows of the sheet called `name` (the first sheet if None). Cells are strings (numbers as written) or None."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{_M}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{_M}t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        sheets = list(wb.find(f"{_M}sheets"))
        sheet = sheets[0] if name is None else next(s for s in sheets if s.get("name") == name)
        target = rels[sheet.get(_R)].lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        root = ET.fromstring(z.read(target))
    rows = []
    for row in root.iter(f"{_M}row"):
        out: list[str | None] = []
        for c in row.findall(f"{_M}c"):
            i = _col(c.get("r"))
            out.extend([None] * (i - len(out)))
            t, v = c.get("t"), c.find(f"{_M}v")
            if t == "s":
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{_M}t"))
            else:
                val = v.text if v is not None else None
            out.append(val)
        rows.append(out)
    return rows
