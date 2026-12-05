"""Construction et comparaison des scenarios de tresorerie."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.ingestion.champs import FactureEntree, FluxPrevuEntree
from app.legal.moteur import ParametresLegaux, echeance_legale
from app.payeurs.profil import ProfilPayeur
from app.simulation.tresorerie import (
    FluxTresorerie,
    ProjectionTresorerie,
    simuler_tresorerie,
)


@dataclass(frozen=True)
class ResumeScenario:
    """Projection et indicateurs syntheses d'un scenario."""

    nom: str
    projection: ProjectionTresorerie
    premier_jour_negatif: date | None
    solde_au_premier_deficit: Decimal | None
    date_point_bas: date
    point_bas: Decimal


def construire_flux_factures(
    factures: list[FactureEntree],
    parametres: ParametresLegaux,
    retards_jours: dict[str, int],
    *,
    date_debut: date | None = None,
    dates_paiement_forcees: dict[str, date] | None = None,
) -> list[FluxTresorerie]:
    """Projette chaque facture impayee a echeance legale plus retard client."""
    forcees = dates_paiement_forcees or {}
    resultats: list[FluxTresorerie] = []
    for facture in factures:
        if facture.statut == "payee":
            continue
        echeance = echeance_legale(
            facture.date_facture,
            parametres,
            facture.delai_conventionnel_jours,
        ).valeur
        date_encaissement = forcees.get(
            facture.numero,
            echeance + timedelta(days=retards_jours.get(facture.client_ice, 0)),
        )
        if date_debut is not None:
            date_encaissement = max(date_debut, date_encaissement)
        resultats.append(
            FluxTresorerie(
                date_encaissement,
                facture.montant_ttc,
                f"Encaissement facture {facture.numero}",
                ordre=1,
            )
        )
    return resultats


def construire_flux_scenario(
    factures: list[FactureEntree],
    flux_prevus: list[FluxPrevuEntree],
    parametres: ParametresLegaux,
    profils: dict[str, ProfilPayeur],
    *,
    dates_paiement_forcees: dict[str, date] | None = None,
) -> list[FluxTresorerie]:
    """Combine flux connus et encaissements selon les medians de profils."""
    resultats = [
        FluxTresorerie(flux.date_flux, flux.montant, flux.libelle, ordre=0)
        for flux in flux_prevus
    ]
    retards = {
        ice: profil.retard_median_jours
        for ice, profil in profils.items()
    }
    resultats.extend(
        construire_flux_factures(
            factures,
            parametres,
            retards,
            dates_paiement_forcees=dates_paiement_forcees,
        )
    )
    return resultats


def calculer_scenario(
    nom: str,
    solde_initial: Decimal,
    date_debut: date,
    flux: list[FluxTresorerie],
    *,
    nombre_jours: int = 91,
) -> ResumeScenario:
    """Simule un scenario et extrait le premier deficit et le point bas."""
    projection = simuler_tresorerie(
        solde_initial, date_debut, flux, nombre_jours=nombre_jours
    )
    date_bas, montant_bas = projection.point_bas
    return ResumeScenario(
        nom=nom,
        projection=projection,
        premier_jour_negatif=projection.premier_jour_negatif,
        solde_au_premier_deficit=projection.solde_au_premier_deficit,
        date_point_bas=date_bas,
        point_bas=montant_bas,
    )


def construire_scenarios(
    solde_initial: Decimal,
    date_debut: date,
    factures: list[FactureEntree],
    flux_prevus: list[FluxPrevuEntree],
    parametres: ParametresLegaux,
    profils: dict[str, ProfilPayeur],
    *,
    dates_paiement_forcees: dict[str, date] | None = None,
    nombre_jours: int = 91,
) -> dict[str, ResumeScenario]:
    """Construit les scenarios central, pessimiste et optimiste par quantiles."""
    scenarios: dict[str, ResumeScenario] = {}
    for nom, attribut in (
        ("optimiste", "quantile_25_jours"),
        ("median", "retard_median_jours"),
        ("pessimiste", "quantile_75_jours"),
    ):
        retards = {ice: getattr(profil, attribut) for ice, profil in profils.items()}
        mouvements = [
            FluxTresorerie(flux.date_flux, flux.montant, flux.libelle, ordre=0)
            for flux in flux_prevus
            if flux.date_flux >= date_debut
        ]
        mouvements.extend(
            construire_flux_factures(
                factures,
                parametres,
                retards,
                date_debut=date_debut,
                dates_paiement_forcees=(dates_paiement_forcees if nom == "pessimiste" else None),
            )
        )
        scenarios[nom] = calculer_scenario(
            nom, solde_initial, date_debut, mouvements, nombre_jours=nombre_jours
        )
    return scenarios

