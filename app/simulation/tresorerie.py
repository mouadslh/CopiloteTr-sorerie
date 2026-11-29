"""Projection deterministe des flux et soldes jour par jour."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class FluxTresorerie:
    """Mouvement date, positif pour une entree, negatif pour une sortie."""

    date_flux: date
    montant: Decimal
    libelle: str
    ordre: int = 0


@dataclass(frozen=True)
class SoldeJournalier:
    """Soldes d'ouverture, point bas intrajournalier et cloture."""

    date: date
    solde_ouverture: Decimal
    solde_minimum: Decimal
    solde_cloture: Decimal
    flux: tuple[FluxTresorerie, ...]


@dataclass(frozen=True)
class ProjectionTresorerie:
    """Serie quotidienne sur l'horizon demande."""

    date_debut: date
    jours: tuple[SoldeJournalier, ...]

    @property
    def premier_jour_negatif(self) -> date | None:
        """Premier jour ou le solde touche une valeur negative intrajournaliere."""
        return next((jour.date for jour in self.jours if jour.solde_minimum < 0), None)

    @property
    def solde_au_premier_deficit(self) -> Decimal | None:
        """Point bas de la journee du premier deficit."""
        for jour in self.jours:
            if jour.solde_minimum < 0:
                return jour.solde_minimum
        return None

    @property
    def point_bas(self) -> tuple[date, Decimal]:
        """Date et valeur du point bas quotidien de la projection."""
        jour = min(self.jours, key=lambda item: item.solde_minimum)
        return jour.date, jour.solde_minimum


def simuler_tresorerie(
    solde_initial: Decimal,
    date_debut: date,
    flux: list[FluxTresorerie] | tuple[FluxTresorerie, ...],
    *,
    nombre_jours: int = 91,
) -> ProjectionTresorerie:
    """Cumule les flux, sorties d'abord puis encaissements a chaque date."""
    if nombre_jours < 1:
        raise ValueError("L'horizon doit contenir au moins un jour.")
    date_fin = date_debut + timedelta(days=nombre_jours - 1)
    par_date: dict[date, list[FluxTresorerie]] = {}
    for mouvement in flux:
        if mouvement.date_flux < date_debut:
            raise ValueError(f"Flux anterieur au debut de simulation : {mouvement.libelle}")
        if mouvement.date_flux <= date_fin:
            par_date.setdefault(mouvement.date_flux, []).append(mouvement)

    solde = solde_initial
    serie: list[SoldeJournalier] = []
    for decalage in range(nombre_jours):
        jour_date = date_debut + timedelta(days=decalage)
        ouverture = solde
        minimum = solde
        mouvements = tuple(
            sorted(
                par_date.get(jour_date, []),
                key=lambda item: (item.ordre, item.montant >= 0, item.libelle),
            )
        )
        for mouvement in mouvements:
            solde += mouvement.montant
            minimum = min(minimum, solde)
        serie.append(SoldeJournalier(jour_date, ouverture, minimum, solde, mouvements))
    return ProjectionTresorerie(date_debut, tuple(serie))

