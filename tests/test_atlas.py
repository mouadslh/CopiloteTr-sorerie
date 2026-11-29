"""Tests d'acceptation des seules lignes pertinentes a la phase 1."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd

from app.ingestion.excel import importer_factures, importer_flux
from app.legal.moteur import (
    amende,
    charger_parametres,
    clause_hors_plafond,
    echeance_legale,
    selectionner_parametres,
)
from app.payeurs.profil import HistoriquePaiement, calculer_profil
from app.simulation.scenarios import construire_scenarios

P = selectionner_parametres(date(2026, 11, 9), charger_parametres())


def test_atlas_echeances_et_clause() -> None:
    assert echeance_legale(date(2026, 8, 15), P, 90).valeur == date(2026, 11, 13)
    assert echeance_legale(date(2026, 9, 1), P).valeur == date(2026, 10, 31)
    clause = clause_hors_plafond(150, P).valeur
    assert clause is not None and "sauf secteur à 180 j, à vérifier" in clause


def test_atlas_amendes_b() -> None:
    assert amende(Decimal(60000), 1, P).valeur == Decimal("1350.00")
    assert amende(Decimal(60000), 2, P).valeur == Decimal("1860.00")
    assert amende(Decimal(60000), 3, P).valeur == Decimal("2370.00")


def test_atlas_scenarios_tresorerie() -> None:
    dossier = Path(__file__).parents[1] / "data" / "demo"
    factures = importer_factures(dossier / "factures.csv")
    flux = importer_flux(dossier / "flux_prevus.csv")
    paiements = pd.read_csv(dossier / "paiements.csv", dtype=str).to_dict(orient="records")
    index_factures = {facture.numero: facture for facture in factures}
    historique_par_client: dict[str, list[HistoriquePaiement]] = {}
    for paiement in paiements:
        facture = index_factures[paiement["numero_facture"]]
        historique_par_client.setdefault(facture.client_ice, []).append(
            HistoriquePaiement(
                date_facture=facture.date_facture,
                date_paiement=paiement["date_paiement"],
                delai_conventionnel_jours=facture.delai_conventionnel_jours,
            )
        )
    profils = {
        ice: calculer_profil(historique, P)
        for ice, historique in historique_par_client.items()
    }
    resultats = construire_scenarios(
        Decimal(40000), date(2026, 11, 9), factures, flux, P, profils,
        dates_paiement_forcees={"AT-B-2026-09": date(2026, 12, 15)},
    )
    median = resultats["median"]
    pessimiste = resultats["pessimiste"]
    assert median.premier_jour_negatif == date(2026, 11, 20)
    assert median.solde_au_premier_deficit == Decimal("-30000.00")
    assert pessimiste.point_bas == Decimal("-85000.00")
    assert pessimiste.date_point_bas == date(2026, 11, 30)
