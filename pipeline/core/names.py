"""Matching place names across publishers (ONE's census tables, ONE's boundaries, GeoNames)."""

from __future__ import annotations

import re
import unicodedata

_PREFIX = re.compile(r"^(provincia|municipio)\s+(de\s+)?")  # "Municipio de Santiago" too
_ALIASES = {"baoruco": "bahoruco", "montecristi": "monte cristi", "cambita garavitos": "cambita garabitos"}


def norm(name: str | None) -> str:
    """'  Municipio Los alcarrizos ' → 'los alcarrizos'; accents, case, punctuation and spacing do not count."""
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    s = _PREFIX.sub("", s)
    return _ALIASES.get(s, s)


def is_district(label: str | None) -> bool:
    """A distrito municipal row ('La Peña (D.M.)', 'Tireo (D. M.)'), which is never a municipality's own row."""
    return bool(label) and bool(re.search(r"\(\s*D\.\s*M\.?\s*\)", label, re.I))


def strip_prefix(name: str) -> str:
    """'Provincia Duarte' → 'Duarte', 'Municipio Moca' → 'Moca' (keeps accents and case)."""
    return re.sub(r"^(Provincia|Municipio)\s+", "", name.strip())
