# ingestion

## But
Préparer l’import local de factures depuis différents formats.

## Contenu
| Fichier | Rôle |
|---|---|
| excel.py | Import CSV et XLSX avec mappage de colonnes configurable |
| ubl.py | Lecture d'une facture UBL avec analyse XML sans réseau |
| pdf_text.py | Extraction PDF et scores de confiance par champ |
| ocr.py | Détection et appel OCR optionnel via pytesseract/Tesseract |
| champs.py | Modèles Pydantic pour factures, paiements et flux |

## Entrées / Sorties
CSV/XLSX locaux (factures, paiements et flux), UBL ou PDF vers candidats structurés ; les cellules numériques sont lues comme texte puis converties en `Decimal`. Le mappage tabulaire est configurable.

## Règles et décisions
Les ICE doivent avoir 15 chiffres, les montants sont validés et HT + TVA doit égaler TTC. Toute facture lue depuis un document doit passer par l'écran de validation humaine avant stockage. Les PDF scannés utilisent OCR quand Python `pytesseract`, Tesseract et les données de langue française sont installés. CSV/XLSX/UBL et PDF textuels sont couverts ; `.xls` n'est pas pris en charge.

## Comment tester
`pytest -q tests/test_extraction.py tests/test_pdf_ingestion.py`

## État d’avancement
- [x] Import CSV/XLSX/UBL, extraction PDF et validation humaine — 2026-11-29

## Limites connues et prochaines étapes
Les imports CSV/XLSX/UBL sont accessibles dans l'écran Importer avec prévisualisation et confirmation. Les champs extraits des PDF textuels ou scannés sont modifiables avant enregistrement. Les regex d'extraction sont adaptées aux libellés connus ; l'OCR est local et limité à 20 pages par fichier.
