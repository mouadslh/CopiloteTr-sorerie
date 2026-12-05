"""Regles deterministes de priorisation des actions de tresorerie."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.ingestion.champs import FactureEntree, FluxPrevuEntree
from app.legal.moteur import (
    ParametresLegaux,
    amende,
    clause_hors_plafond,
    echeance_legale,
    mois_de_retard,
)
from app.simulation.scenarios import ResumeScenario


@dataclass(frozen=True)
class ActionTresorerie:
    """Action proposee avec impact estime et contexte lisible."""

    type_action: str
    priorite: int
    impact_estime: Decimal
    titre: str
    description: str
    facture_numero: str | None = None


def generer_actions(
    factures: list[FactureEntree],
    flux_prevus: list[FluxPrevuEntree],
    parametres: ParametresLegaux,
    date_reference: date,
    scenario: ResumeScenario,
    dates_encaissement_prevues: dict[str, date] | None = None,
    *,
    jours_trou_persistant: int = 7,
) -> list[ActionTresorerie]:
    """Propose relances, appels, reports negociables et alertes de risque."""
    encaissements = dates_encaissement_prevues or {}
    actions: list[ActionTresorerie] = []
    for facture in factures:
        if facture.statut == "payee":
            continue
        echeance = echeance_legale(
            facture.date_facture, parametres, facture.delai_conventionnel_jours
        ).valeur
        if date_reference > echeance:
            retard = (date_reference - echeance).days
            type_action = "rappel amiable" if retard <= 15 else "relance ferme" if retard <= 30 else "mise en demeure a preparer"
            mois = mois_de_retard(echeance, date_reference, parametres).valeur
            estimation = amende(facture.montant_ttc, mois, parametres).valeur
            actions.append(
                ActionTresorerie(
                    type_action,
                    1,
                    facture.montant_ttc,
                    f"Relancer {facture.client_nom} — facture {facture.numero}",
                    f"Retard estimé : {retard} jours ; échéance estimée : {echeance.isoformat()} ; amende estimée : {estimation} MAD.",
                    facture.numero,
                )
            )
        date_prevue = encaissements.get(facture.numero)
        if (
            scenario.premier_jour_negatif is not None
            and date_prevue is not None
            and date_prevue >= scenario.premier_jour_negatif
        ):
            actions.append(
                ActionTresorerie(
                    "appel client",
                    1,
                    facture.montant_ttc,
                    f"Appeler {facture.client_nom} avant le creux de trésorerie",
                    f"Encaissement attendu le {date_prevue.isoformat()}, après ou le jour du premier déficit ({scenario.premier_jour_negatif.isoformat()}).",
                    facture.numero,
                )
            )
        if facture.delai_conventionnel_jours is not None:
            clause = clause_hors_plafond(facture.delai_conventionnel_jours, parametres).valeur
            if clause:
                actions.append(
                    ActionTresorerie(
                        "alerte clause",
                        2,
                        facture.montant_ttc,
                        f"Vérifier la clause de délai — facture {facture.numero}",
                        clause,
                        facture.numero,
                    )
                )

    if scenario.premier_jour_negatif is not None:
        jour_trou = next(
            j for j in scenario.projection.jours if j.date == scenario.premier_jour_negatif
        )
        for flux in jour_trou.flux:
            if flux.montant < 0:
                actions.append(
                    ActionTresorerie(
                        "report négocié",
                        1,
                        abs(flux.montant),
                        f"Négocier le report de {flux.libelle}",
                        f"Ce décaissement tombe le premier jour de déficit ({jour_trou.date.isoformat()}). Confirmer s'il peut être reporté avec le fournisseur.",
                    )
                )

    suite_negatifs = 0
    suite_maximale = 0
    for jour in scenario.projection.jours:
        suite_negatifs = suite_negatifs + 1 if jour.solde_minimum < 0 else 0
        suite_maximale = max(suite_maximale, suite_negatifs)
    if suite_maximale >= jours_trou_persistant:
        actions.append(
            ActionTresorerie(
                "information affacturage",
                3,
                abs(scenario.point_bas),
                "Étudier une solution de financement du besoin",
                f"Le solde projeté est négatif pendant au moins {jours_trou_persistant} jours. L'affacturage est une piste d'information à étudier, pas un conseil financier.",
            )
        )
    return sorted(actions, key=lambda action: (action.priorite, -action.impact_estime, action.titre))
