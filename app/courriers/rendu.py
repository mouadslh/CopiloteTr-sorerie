"""Rendu deterministe de modeles de relance et export PDF."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

DOSSIER_MODELES = Path(__file__).with_name("modeles")
MENTION = "Estimation / brouillon, pas un conseil juridique ou fiscal. À faire relire par un juriste ou un expert-comptable avant production."


def rendre_texte(
    modele: str,
    *,
    client: str,
    numero: str,
    montant: Decimal,
    echeance: date,
    jours_retard: int,
    amende_estimee: Decimal,
) -> str:
    """Rend un des trois modèles Jinja2 autorises."""
    autorises = {"rappel_amiable", "relance_ferme", "mise_en_demeure"}
    if modele not in autorises:
        raise ValueError("Modèle de courrier non reconnu.")
    environnement = Environment(
        loader=FileSystemLoader(DOSSIER_MODELES),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    contexte = {
        "client": client,
        "numero": numero,
        "montant": f"{montant:,.2f}".replace(",", " "),
        "echeance": echeance.strftime("%d/%m/%Y"),
        "jours_retard": jours_retard,
        "amende_estimee": f"{amende_estimee:,.2f}".replace(",", " "),
        "mention": MENTION,
    }
    return environnement.get_template(f"{modele}.j2").render(**contexte).strip()


def rendre_pdf(texte: str) -> bytes:
    """Produit un PDF local a partir du texte de courrier rendu."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=22 * mm,
        leftMargin=22 * mm,
        topMargin=24 * mm,
        bottomMargin=24 * mm,
        title="Brouillon de relance",
        author="Copilote de trésorerie",
    )
    styles = getSampleStyleSheet()
    paragraphs = [Paragraph(escape(ligne) or "&nbsp;", styles["BodyText"]) for ligne in texte.splitlines()]
    document.build([item for paragraphe in paragraphs for item in (paragraphe, Spacer(1, 4 * mm))])
    return buffer.getvalue()


def enregistrer_pdf(texte: str, chemin: str | Path) -> Path:
    """Enregistre un brouillon PDF dans le dossier de sorties fourni."""
    destination = Path(chemin)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(rendre_pdf(texte))
    return destination
