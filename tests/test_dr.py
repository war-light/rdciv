"""The Dominican-specific helpers: name matching, the xlsx reader, and census municipalities on boundary polygons."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from pipeline.build.dr import municipal_counts, polygon_key, share
from pipeline.core.names import is_district, norm, strip_prefix
from pipeline.core.xlsx import read_sheet, sheet_names


class NamesTest(unittest.TestCase):
    def test_norm_ignores_accents_case_prefix_and_spacing(self):
        self.assertEqual(norm("  Municipio Los alcarrizos "), "los alcarrizos")
        self.assertEqual(norm("San José de Las Matas"), norm("San Jose de las Matas"))
        self.assertEqual(norm("Provincia María Trinidad Sánchez"), "maria trinidad sanchez")
        self.assertEqual(norm("Municipio de Santiago"), "santiago")  # the water table's label for the total
        self.assertEqual(norm(None), "")

    def test_norm_aliases(self):
        self.assertEqual(norm("Baoruco"), norm("Bahoruco"))
        self.assertEqual(norm("Montecristi"), norm("Monte Cristi"))

    def test_is_district(self):
        self.assertTrue(is_district("La Peña (D.M.)"))
        self.assertTrue(is_district("Tireo (D. M.)"))
        self.assertFalse(is_district("Constanza"))
        self.assertFalse(is_district(None))

    def test_strip_prefix_keeps_accents(self):
        self.assertEqual(strip_prefix("Provincia Monseñor Nouel"), "Monseñor Nouel")
        self.assertEqual(strip_prefix("Municipio Moca"), "Moca")


def _xlsx(path: Path) -> None:
    """A two-sheet workbook with a shared string, an inline string, a number and a gap in a row."""
    m = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{m}" xmlns:r="{r}"><sheets>'
                   '<sheet name="Cuadro 1" sheetId="1" r:id="rId1"/><sheet name="Cuadro 2" sheetId="2" r:id="rId2"/>'
                   "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
                   '<Relationship Id="rId2" Target="/xl/worksheets/sheet2.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{m}"><si><t>Provincia</t></si><si><r><t>Mo</t></r><r><t>ca</t></r></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{m}"><sheetData>'
                   '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>Total</t></is></c></row>'
                   '<row r="2"><c r="A2" t="s"><v>1</v></c><c r="C2"><v>202716</v></c></row>'
                   "</sheetData></worksheet>")
        z.writestr("xl/worksheets/sheet2.xml", f'<worksheet xmlns="{m}"><sheetData><row r="1"><c r="B1"><v>1.5</v></c></row></sheetData></worksheet>')


class XlsxTest(unittest.TestCase):
    def test_read(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.xlsx"
            _xlsx(p)
            self.assertEqual(sheet_names(p), ["Cuadro 1", "Cuadro 2"])
            self.assertEqual(read_sheet(p), [["Provincia", None, "Total"], ["Moca", None, "202716"]])
            self.assertEqual(read_sheet(p, "Cuadro 2"), [[None, "1.5"]])


def _muni(province, name, population, **kw):
    return {"province": province, "name": name, "population": population, "men": population // 2,
            "women": population - population // 2, **kw}


class MunicipalCountsTest(unittest.TestCase):
    boundaries = {"counties": [
        {"geoid": "DO1", "name": "Moca", "state_fips": "09", "area_km2": 300.0},
        {"geoid": "DO2", "name": "La Mata", "state_fips": "24", "area_km2": 200.0},
        {"geoid": "DO3", "name": "Gaspar Hernández", "state_fips": "09", "area_km2": 400.0},
    ]}

    def test_new_and_renamed_municipalities_fold_into_their_polygon(self):
        self.assertEqual(polygon_key({"province": "09", "name": "San Víctor"}), ("09", "moca"))
        self.assertEqual(polygon_key({"province": "24", "name": "Villa La Mata"}), ("24", "la mata"))
        census = {"municipalities": [
            _muni("09", "Moca", 180000), _muni("09", "San Víctor", 22000),
            _muni("24", "Villa La Mata", 41000), _muni("09", "Gaspar Hernández", 41000),
        ]}
        out = municipal_counts(census, self.boundaries, ["DO1", "DO2", "DO3"])
        self.assertEqual([r["geoid"] for r in out], ["DO1", "DO2", "DO3"])  # world order
        self.assertEqual(out[0]["includes"], ["Moca", "San Víctor"])
        self.assertEqual(out[0]["population"], 202000)
        self.assertEqual(out[1]["includes"], ["Villa La Mata"])
        self.assertEqual(sum(r["population"] for r in out), 284000)  # nobody lost or counted twice

    def test_unmatched_municipality_or_empty_polygon_raises(self):
        census = {"municipalities": [_muni("09", "Moca", 1), _muni("24", "Villa La Mata", 1), _muni("09", "Nowhere", 1)]}
        with self.assertRaisesRegex(ValueError, "without a polygon"):
            municipal_counts(census, self.boundaries, ["DO1", "DO2", "DO3"])
        census = {"municipalities": [_muni("09", "Moca", 1), _muni("24", "Villa La Mata", 1)]}
        with self.assertRaisesRegex(ValueError, "without census figures"):
            municipal_counts(census, self.boundaries, ["DO1", "DO2", "DO3"])

    def test_share(self):
        self.assertEqual(share(1, 3), 0.3333)
        self.assertIsNone(share(1, 0))


if __name__ == "__main__":
    unittest.main()
