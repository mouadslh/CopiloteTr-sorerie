"""Tests d'extraction de factures PDF textuelles et de statut OCR."""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.ingestion.ocr import statut_ocr
from app.ingestion.pdf_text import extraire_champs, extraire_texte_pdf


def test_extraire_champs_et_coherence() -> None:
    texte = """Facture N° AT-2026-09
Date facture: 2026-09-01
Client: Hotel Atlas
ICE: 002345678901234
Total HT: 50 000,00
Total TVA: 10 000,00
Total TTC: 60 000,00
"""
    brouillon = extraire_champs(texte)
    assert brouillon.numero.valeur == "AT-2026-09"
    assert brouillon.date_facture.valeur == "2026-09-01"
    assert brouillon.client_ice.valeur == "002345678901234"
    assert brouillon.montant_ttc.valeur == "60 000,00"
    assert brouillon.montant_ttc.confiance == 1.0


def test_incoherence_baisse_score_et_ocr_informe() -> None:
    brouillon = extraire_champs(
        "Total HT: 100,00\nTotal TVA: 20,00\nTotal TTC: 119,00"
    )
    assert brouillon.montant_ht.confiance == 0.35
    disponible, message = statut_ocr()
    if not disponible:
        assert "OCR non installé" in message


def test_extraire_texte_pdf_local(tmp_path: Path) -> None:
    chemin = tmp_path / "facture.pdf"
    pdf = canvas.Canvas(str(chemin), pagesize=A4)
    pdf.drawString(50, 800, "Facture N° AT-PDF-001")
    pdf.drawString(50, 780, "ICE: 001234567890123")
    pdf.save()
    texte = extraire_texte_pdf(chemin)
    assert "AT-PDF-001" in texte
    assert "001234567890123" in texte
