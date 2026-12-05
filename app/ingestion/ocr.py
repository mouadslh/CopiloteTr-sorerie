"""Pont OCR optionnel ; l'application fonctionne sans Tesseract."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path


def statut_ocr() -> tuple[bool, str]:
    """Indique si pytesseract et l'executable Tesseract sont disponibles."""
    module_present = importlib.util.find_spec("pytesseract") is not None
    executable = shutil.which("tesseract")
    if module_present and executable:
        return True, "OCR disponible."
    manquants = []
    if not module_present:
        manquants.append("module Python pytesseract")
    if not executable:
        manquants.append("executable Tesseract")
    return False, f"OCR non installé : {', '.join(manquants)}. L'import de PDF textuels reste disponible."


def extraire_texte_ocr(chemin: str | Path) -> str:
    """Applique pytesseract aux pages rendues par pdfplumber si installe."""
    disponible, message = statut_ocr()
    if not disponible:
        raise RuntimeError(message)
    import pdfplumber
    import pytesseract

    with pdfplumber.open(chemin) as pdf:
        if len(pdf.pages) > 20:
            raise ValueError("Les PDF scannés sont limités à 20 pages par import.")
        textes = []
        for page in pdf.pages:
            image = page.to_image(resolution=200).original
            textes.append(pytesseract.image_to_string(image, lang="fra+eng"))
    return "\n".join(textes).strip()
