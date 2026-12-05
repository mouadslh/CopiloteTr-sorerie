"""Extraction locale de texte et de champs depuis un PDF de facture."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import BinaryIO

import pdfplumber


@dataclass(frozen=True)
class ChampExtrait:
    """Valeur candidate accompagnee de son score de confiance."""

    valeur: str | None
    confiance: float


@dataclass(frozen=True)
class BrouillonExtraction:
    """Champs candidats extraits du texte, avant validation humaine."""

    numero: ChampExtrait
    date_facture: ChampExtrait
    client_nom: ChampExtrait
    client_ice: ChampExtrait
    montant_ht: ChampExtrait
    montant_tva: ChampExtrait
    montant_ttc: ChampExtrait
    texte_source: str


_MONTANT = r"([-+]?\d[\d\s\u00a0]*(?:[,.]\d{1,2})?)"


def extraire_texte_pdf(chemin: str | BinaryIO) -> str:
    """Extrait le texte embarque dans toutes les pages d'un PDF."""
    with pdfplumber.open(chemin) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages).strip()


def _champ(patterns: tuple[str, ...], texte: str, *, flags: int = re.IGNORECASE) -> ChampExtrait:
    """Retourne la premiere capture trouvee et son score de correspondance."""
    for index, pattern in enumerate(patterns):
        correspondance = re.search(pattern, texte, flags)
        if correspondance:
            return ChampExtrait(correspondance.group(1).strip(), 0.95 if index == 0 else 0.78)
    return ChampExtrait(None, 0.0)


def _decimal_texte(valeur: str | None) -> Decimal | None:
    """Parse un nombre francais ou international en Decimal."""
    if valeur is None:
        return None
    normalise = valeur.replace("\u00a0", "").replace(" ", "")
    if "," in normalise and "." in normalise:
        if normalise.rfind(",") > normalise.rfind("."):
            normalise = normalise.replace(".", "").replace(",", ".")
        else:
            normalise = normalise.replace(",", "")
    else:
        normalise = normalise.replace(",", ".")
    try:
        return Decimal(normalise)
    except InvalidOperation:
        return None


def extraire_champs(texte: str) -> BrouillonExtraction:
    """Repere numero, date, ICE, client et montants avec regex explicites."""
    numero = _champ(
        (r"(?:facture\s*(?:n[°o.]\s*)?|invoice\s*(?:no\.?\s*)?)[#:\- ]*([A-Z0-9][A-Z0-9/_-]{2,})",),
        texte,
    )
    date_brute = _champ(
        (r"(?:date\s*(?:de\s*)?facture|date\s*d['’]émission|date)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/.\-]\d{2}[/.\-]\d{4})",),
        texte,
    )
    if date_brute.valeur:
        try:
            date_parsee = (
                date.fromisoformat(date_brute.valeur)
                if re.match(r"\d{4}-", date_brute.valeur)
                else date.fromisoformat("-".join(reversed(re.split(r"[/.\-]", date_brute.valeur))))
            )
            date_brute = ChampExtrait(date_parsee.isoformat(), date_brute.confiance)
        except ValueError:
            date_brute = ChampExtrait(None, 0.0)
    ice = _champ((r"(?:ICE|identifiant\s+commun\s+de\s+l['’]entreprise)\s*[:\-]?\s*(\d{15})",), texte)
    client = _champ((r"(?:client|facturé\s+à)\s*[:\-]\s*([^\n]{2,100})", r"client\s*\n\s*([^\n]{2,100})"), texte)
    ht = _champ((rf"(?:total\s+HT|montant\s+HT|hors\s+taxes)\s*[:\-]?\s*{_MONTANT}",), texte)
    tva = _champ((rf"(?:total\s+TVA|montant\s+TVA|TVA(?:\s*\([^\n)]*\))?)\s*[:\-]?\s*{_MONTANT}",), texte)
    ttc = _champ((rf"(?:total\s+TTC|montant\s+TTC|net\s+à\s+payer)\s*[:\-]?\s*{_MONTANT}",), texte)
    montant_ht, montant_tva, montant_ttc = map(
        _decimal_texte, (ht.valeur, tva.valeur, ttc.valeur)
    )
    if None not in (montant_ht, montant_tva, montant_ttc):
        coh = montant_ht + montant_tva == montant_ttc  # type: ignore[operator]
        if coh:
            ht = ChampExtrait(ht.valeur, min(1.0, ht.confiance + 0.05))
            tva = ChampExtrait(tva.valeur, min(1.0, tva.confiance + 0.05))
            ttc = ChampExtrait(ttc.valeur, min(1.0, ttc.confiance + 0.05))
        else:
            ht = ChampExtrait(ht.valeur, min(ht.confiance, 0.35))
            tva = ChampExtrait(tva.valeur, min(tva.confiance, 0.35))
            ttc = ChampExtrait(ttc.valeur, min(ttc.confiance, 0.35))
    return BrouillonExtraction(numero, date_brute, client, ice, ht, tva, ttc, texte)
