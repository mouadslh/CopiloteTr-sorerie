"""Tests de projection de tresorerie et de scenarios."""

from datetime import date
from decimal import Decimal

import pytest

from app.simulation.scenarios import calculer_scenario
from app.simulation.tresorerie import FluxTresorerie, simuler_tresorerie


def test_cumul_quotidien_et_point_bas_intrajournalier() -> None:
    projection = simuler_tresorerie(
        Decimal(40000),
        date(2026, 11, 9),
        [
            FluxTresorerie(date(2026, 11, 20), Decimal(-70000), "Fournisseur", 0),
            FluxTresorerie(date(2026, 11, 20), Decimal(60000), "Client", 1),
        ],
        nombre_jours=91,
    )
    jour = projection.jours[11]
    assert jour.date == date(2026, 11, 20)
    assert jour.solde_minimum == Decimal(-30000)
    assert jour.solde_cloture == Decimal(30000)
    assert projection.premier_jour_negatif == date(2026, 11, 20)
    assert projection.point_bas == (date(2026, 11, 20), Decimal(-30000))
    assert len(projection.jours) == 91
    assert projection.jours[-1].date == date(2027, 2, 7)


def test_horizon_exclut_flux_apres_91_jours() -> None:
    projection = simuler_tresorerie(
        Decimal(100), date(2026, 1, 1),
        [FluxTresorerie(date(2026, 4, 2), Decimal(-200), "hors horizon")],
    )
    assert projection.jours[-1].solde_cloture == Decimal(100)


def test_refuse_horizon_vide_et_flux_anterieur() -> None:
    with pytest.raises(ValueError, match="au moins un jour"):
        simuler_tresorerie(Decimal(0), date(2026, 1, 1), [], nombre_jours=0)
    with pytest.raises(ValueError, match="anterieur"):
        simuler_tresorerie(
            Decimal(0), date(2026, 1, 1),
            [FluxTresorerie(date(2025, 12, 31), Decimal(1), "ancien")],
        )


def test_scenario_sans_flux_garde_le_solde() -> None:
    resultat = calculer_scenario("median", Decimal(250), date(2026, 1, 1), [])
    assert resultat.premier_jour_negatif is None
    assert resultat.solde_au_premier_deficit is None
    assert resultat.point_bas == Decimal(250)
    assert resultat.date_point_bas == date(2026, 1, 1)
