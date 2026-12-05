"""Tests de l'export XLSX des projections sans dependance facultative."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

from app.simulation.scenarios import calculer_scenario
from app.simulation.tresorerie import FluxTresorerie
from app.ui.export import exporter_scenarios_xlsx


def test_export_xlsx_valide_et_contient_soldes() -> None:
    scenario = calculer_scenario(
        "median", Decimal(100), date(2026, 1, 1),
        [FluxTresorerie(date(2026, 1, 2), Decimal(-25), "Fournisseur")],
        nombre_jours=2,
    )
    classeur = exporter_scenarios_xlsx({"median": scenario})
    with ZipFile(BytesIO(classeur)) as archive:
        assert set(archive.namelist()) == {
            "[Content_Types].xml", "_rels/.rels", "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels", "xl/worksheets/sheet1.xml",
        }
        for nom in archive.namelist():
            if nom.endswith((".xml", ".rels")):
                ElementTree.fromstring(archive.read(nom))
        racine = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        texte = " ".join(noeud.text or "" for noeud in racine.iter())
        assert "2026-01-02" in texte
        assert "75" in texte
        assert "Fournisseur" not in texte
        ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        cellule_numerique = racine.find(".//x:c[@r='E3']", ns)
        assert cellule_numerique is not None
        assert cellule_numerique.find("x:v", ns).text == "75"
