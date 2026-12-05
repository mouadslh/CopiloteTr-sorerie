"""Tests des regles d'action et courriers fixes."""

from datetime import date
from decimal import Decimal

from app.actions.regles import generer_actions
from app.courriers.rendu import rendre_pdf, rendre_texte
from app.ingestion.champs import FactureEntree
from app.legal.moteur import charger_parametres, selectionner_parametres
from app.simulation.scenarios import calculer_scenario
from app.simulation.tresorerie import FluxTresorerie


def test_relance_b_et_priorite_du_creux() -> None:
    params = selectionner_parametres(date(2026, 11, 9), charger_parametres())
    facture = FactureEntree.model_validate(
        {
            "numero": "AT-B-2026-09", "client_nom": "Hotel Atlas", "client_ice": "002345678901234",
            "date_facture": "2026-09-01", "montant_ht": "50000", "montant_tva": "10000",
            "montant_ttc": "60000", "statut": "impayee",
        }
    )
    scenario = calculer_scenario(
        "median", Decimal(40000), date(2026, 11, 9),
        [FluxTresorerie(date(2026, 11, 20), Decimal(-70000), "Bois")],
    )
    actions = generer_actions(
        [facture], [], params, date(2026, 11, 9), scenario,
        {facture.numero: date(2026, 11, 20)},
    )
    assert actions[0].priorite == 1
    assert actions[0].impact_estime == Decimal(70000)
    assert any(action.type_action == "appel client" for action in actions)
    relance = next(action for action in actions if action.type_action == "rappel amiable")
    assert "9 jours" in relance.description
    assert "1350.00" in relance.description


def test_brouillon_pdf_rappel_amiable() -> None:
    texte = rendre_texte(
        "rappel_amiable", client="Hotel Atlas", numero="AT-B-2026-09",
        montant=Decimal(60000), echeance=date(2026, 10, 31), jours_retard=9,
        amende_estimee=Decimal(1350),
    )
    assert "31/10/2026" in texte
    assert "1 350.00 MAD" in texte
    assert "pas un conseil juridique ou fiscal" in texte
    assert len(rendre_pdf(texte)) > 500


def test_affacturage_requiert_un_trou_negatif_consecutif() -> None:
    params = selectionner_parametres(date(2026, 11, 9), charger_parametres())
    scenario = calculer_scenario(
        "median", Decimal(100), date(2026, 11, 9),
        [
            FluxTresorerie(date(2026, 11, 10), Decimal(-150), "Sortie 1"),
            FluxTresorerie(date(2026, 11, 10), Decimal(200), "Entrée 1"),
            FluxTresorerie(date(2026, 11, 12), Decimal(-200), "Sortie 2"),
            FluxTresorerie(date(2026, 11, 12), Decimal(200), "Entrée 2"),
        ],
    )
    actions = generer_actions(
        [], [], params, date(2026, 11, 9), scenario, jours_trou_persistant=2
    )
    assert not any(action.type_action == "information affacturage" for action in actions)
