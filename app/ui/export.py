"""Export XLSX minimaliste genere avec la bibliotheque standard."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from app.simulation.scenarios import ResumeScenario


def exporter_scenarios_xlsx(scenarios: dict[str, ResumeScenario]) -> bytes:
    """Construit un classeur XLSX sans moteur de tableur additionnel."""
    entetes = ["Date", "Scenario", "Solde ouverture MAD", "Minimum intrajournalier MAD", "Solde cloture MAD"]
    lignes: list[list[str | Decimal]] = [entetes]
    for nom, scenario in scenarios.items():
        for jour in scenario.projection.jours:
            lignes.append(
                [
                    jour.date.isoformat(),
                    nom,
                    jour.solde_ouverture,
                    jour.solde_minimum,
                    jour.solde_cloture,
                ]
            )
    lettres = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    rangs = []
    for numero_ligne, valeurs in enumerate(lignes, start=1):
        cellules = []
        for index, valeur in enumerate(valeurs):
            reference = f"{lettres[index]}{numero_ligne}"
            if isinstance(valeur, Decimal):
                cellules.append(f'<c r="{reference}"><v>{valeur}</v></c>')
            else:
                cellules.append(
                    f'<c r="{reference}" t="inlineStr"><is><t>{escape(valeur)}</t></is></c>'
                )
        rangs.append(f'<row r="{numero_ligne}">{"".join(cellules)}</row>')
    feuille = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(rangs)}</sheetData></worksheet>'
    )
    contenu = BytesIO()
    with ZipFile(contenu, "w", ZIP_DEFLATED) as classeur:
        classeur.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>',
        )
        classeur.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        )
        classeur.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Projections" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        classeur.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>',
        )
        classeur.writestr("xl/worksheets/sheet1.xml", feuille)
    return contenu.getvalue()
