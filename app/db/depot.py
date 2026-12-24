"""Depot SQLite local avec requetes parametrees et audit."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Self

from app.ingestion.champs import FactureEntree, FluxPrevuEntree, PaiementEntree
from app.legal.moteur import ParametresLegaux
from app.db.connexion import connecter

if TYPE_CHECKING:
    from app.web.store import RegistreIdentite


class DepotSQLite:
    """Acces simple et transactionnel a la base locale."""

    def __init__(self, chemin: str | Path | RegistreIdentite, tenant_id: str | None = None) -> None:
        if hasattr(chemin, "connecter") and tenant_id is not None:
            registre = chemin
            if registre.postgres:
                self.chemin = Path(":postgres:")
                self.connexion = registre.connecter(registre.schema_tenant(tenant_id))
            else:
                self.chemin = registre.chemin_base_tenant(tenant_id)
                self.connexion = connecter(self.chemin)
        else:
            self.chemin = Path(chemin)
            if str(self.chemin) != ":memory:":
                self.chemin.parent.mkdir(parents=True, exist_ok=True)
            self.connexion = connecter(self.chemin)
        self.creer_schema()

    def fermer(self) -> None:
        """Ferme la connexion SQLite."""
        self.connexion.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.fermer()

    def creer_schema(self) -> None:
        """Cree les tables definies dans schema.sql."""
        chemin_schema = Path(__file__).with_name("schema.sql")
        self.connexion.executescript(chemin_schema.read_text(encoding="utf-8"))
        self.connexion.commit()

    def _audit(self, objet: str, identifiant: str, operation: str, details: dict[str, Any]) -> None:
        self.connexion.execute(
            "INSERT INTO audit(type_objet, identifiant_objet, operation, details) VALUES (?, ?, ?, ?)",
            (objet, identifiant, operation, json.dumps(details, ensure_ascii=False, sort_keys=True, default=str)),
        )

    def ajouter_entreprise(self, nom: str, ville: str, date_reference: date, solde_initial: Decimal) -> None:
        """Ajoute le contexte de tresorerie de l'entreprise."""
        self.connexion.execute(
            "INSERT INTO entreprise(id, nom, ville, date_reference, solde_initial) VALUES (1, ?, ?, ?, ?)",
            (nom, ville, date_reference.isoformat(), str(solde_initial)),
        )
        self.connexion.commit()

    def modifier_solde_initial(self, montant: Decimal, date_reference: date) -> None:
        """Met a jour le solde de depart utilise pour la projection et trace le changement."""
        with self.connexion:
            ligne = self.connexion.execute(
                "SELECT solde_initial FROM entreprise WHERE id=1"
            ).fetchone()
            if ligne is None:
                raise ValueError("Entreprise non initialisée.")
            precedent = ligne["solde_initial"]
            self.connexion.execute(
                "UPDATE entreprise SET solde_initial=?, date_reference=? WHERE id=1",
                (str(montant), date_reference.isoformat()),
            )
            self._audit(
                "entreprise", "1", "modification_solde_initial",
                {"precedent": precedent, "nouveau": str(montant), "date_reference": date_reference},
            )

    def ajouter_client(self, ice: str, nom: str, secteur: str = "inconnu") -> None:
        """Ajoute un client sans remplacer silencieusement un ICE existant."""
        with self.connexion:
            self.connexion.execute(
                "INSERT INTO client(ice, nom, secteur) VALUES (?, ?, ?)", (ice, nom, secteur)
            )
            self._audit("client", ice, "creation", {"ice": ice, "nom": nom, "secteur": secteur})

    def ajouter_facture(self, facture: FactureEntree) -> None:
        """Insere facture et client associe, puis trace la creation."""
        with self.connexion:
            self.connexion.execute(
                "INSERT INTO client(ice, nom, secteur) VALUES (?, ?, ?) "
                "ON CONFLICT(ice) DO UPDATE SET nom=excluded.nom, secteur=excluded.secteur",
                (facture.client_ice, facture.client_nom, facture.secteur),
            )
            self.connexion.execute(
                """INSERT INTO facture(numero, client_ice, date_facture, montant_ht, montant_tva,
                   montant_ttc, delai_conventionnel_jours, statut) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    facture.numero,
                    facture.client_ice,
                    facture.date_facture.isoformat(),
                    str(facture.montant_ht),
                    str(facture.montant_tva),
                    str(facture.montant_ttc),
                    facture.delai_conventionnel_jours,
                    facture.statut,
                ),
            )
            self._audit("facture", facture.numero, "creation", facture.model_dump(mode="json"))

    def modifier_facture(self, numero: str, changements: dict[str, Any]) -> None:
        """Met a jour des champs autorises et ecrit une trace d'audit."""
        autorises = {
            "client_nom", "client_ice", "secteur", "date_facture", "montant_ht",
            "montant_tva", "montant_ttc", "delai_conventionnel_jours", "statut",
        }
        inconnus = set(changements) - autorises
        if inconnus:
            raise ValueError(f"Champs de modification non autorises : {', '.join(sorted(inconnus))}")
        ligne = self.connexion.execute(
            """SELECT f.numero, c.nom AS client_nom, f.client_ice, c.secteur, f.date_facture,
               f.montant_ht, f.montant_tva, f.montant_ttc, f.delai_conventionnel_jours, f.statut
               FROM facture f JOIN client c ON c.ice=f.client_ice WHERE f.numero=?""",
            (numero,),
        ).fetchone()
        if ligne is None:
            raise ValueError(f"Facture introuvable : {numero}")
        donnees = dict(ligne)
        donnees.update(changements)
        validee = FactureEntree.model_validate(donnees)
        regle = self.connexion.execute(
            "SELECT COALESCE(SUM(montant), '0') FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
            (numero,),
        ).fetchone()[0]
        if Decimal(regle) > validee.montant_ttc:
            raise ValueError("Le nouveau montant TTC serait inférieur aux paiements déjà enregistrés.")
        statut = "payee" if Decimal(regle) == validee.montant_ttc else ("partiellement_payee" if Decimal(regle) > 0 else "impayee")
        with self.connexion:
            self.connexion.execute(
                "INSERT INTO client(ice, nom, secteur) VALUES (?, ?, ?) "
                "ON CONFLICT(ice) DO UPDATE SET nom=excluded.nom, secteur=excluded.secteur",
                (validee.client_ice, validee.client_nom, validee.secteur),
            )
            self.connexion.execute(
                """UPDATE facture SET client_ice=?, date_facture=?, montant_ht=?, montant_tva=?,
                   montant_ttc=?, delai_conventionnel_jours=?, statut=? WHERE numero=?""",
                (
                    validee.client_ice, validee.date_facture.isoformat(), str(validee.montant_ht),
                    str(validee.montant_tva), str(validee.montant_ttc),
                    validee.delai_conventionnel_jours, statut, numero,
                ),
            )
            self._audit("facture", numero, "modification", changements)

    def ajouter_paiement(self, paiement: PaiementEntree) -> None:
        """Ajoute un paiement valide associe a une facture."""
        facture = self.connexion.execute(
            "SELECT date_facture, montant_ttc FROM facture WHERE numero=?", (paiement.numero_facture,)
        ).fetchone()
        if facture is None:
            raise ValueError(f"Facture introuvable : {paiement.numero_facture}")
        if paiement.date_paiement < date.fromisoformat(facture["date_facture"]):
            raise ValueError("La date de paiement ne peut pas preceder celle de la facture.")
        with self.connexion:
            deja_paye = self.connexion.execute(
                "SELECT montant FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
                (paiement.numero_facture,),
            ).fetchall()
            cumul = sum((Decimal(ligne["montant"]) for ligne in deja_paye), Decimal(0)) + paiement.montant
            total = Decimal(facture["montant_ttc"])
            if cumul > total:
                raise ValueError("Le paiement cumulé dépasserait le montant TTC de la facture.")
            self.connexion.execute(
                "INSERT INTO paiement(facture_numero, date_paiement, montant) VALUES (?, ?, ?)",
                (paiement.numero_facture, paiement.date_paiement.isoformat(), str(paiement.montant)),
            )
            statut = "payee" if cumul == total else "partiellement_payee"
            self.connexion.execute(
                "UPDATE facture SET statut=? WHERE numero=?",
                (statut, paiement.numero_facture),
            )
            self._audit("paiement", paiement.numero_facture, "creation", paiement.model_dump(mode="json"))

    def importer_lignes(self, type_import: str, lignes: list[Any]) -> None:
        """Enregistre un lot valide dans une transaction unique."""
        with self.connexion:
            if type_import == "factures":
                numeros = [ligne.numero for ligne in lignes]
                if len(numeros) != len(set(numeros)):
                    raise ValueError("Le lot contient des numéros de facture en double.")
                if numeros:
                    existants = self.connexion.execute(
                        f"SELECT numero FROM facture WHERE numero IN ({','.join('?' for _ in numeros)})",
                        numeros,
                    ).fetchall()
                    if existants:
                        raise ValueError(f"La facture {existants[0]['numero']} existe déjà.")
                for facture in lignes:
                    self.connexion.execute(
                        "INSERT INTO client(ice, nom, secteur) VALUES (?, ?, ?) "
                        "ON CONFLICT(ice) DO UPDATE SET nom=excluded.nom, secteur=excluded.secteur",
                        (facture.client_ice, facture.client_nom, facture.secteur),
                    )
                    self.connexion.execute(
                        """INSERT INTO facture(numero, client_ice, date_facture, montant_ht,
                           montant_tva, montant_ttc, delai_conventionnel_jours, statut)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (facture.numero, facture.client_ice, facture.date_facture.isoformat(),
                         str(facture.montant_ht), str(facture.montant_tva), str(facture.montant_ttc),
                         facture.delai_conventionnel_jours, facture.statut),
                    )
                    self._audit("facture", facture.numero, "creation_import", facture.model_dump(mode="json"))
            elif type_import == "paiements":
                cumuls: dict[str, Decimal] = {}
                factures: dict[str, Any] = {}
                for paiement in lignes:
                    facture = factures.get(paiement.numero_facture)
                    if facture is None:
                        facture = self.connexion.execute(
                            "SELECT date_facture, montant_ttc FROM facture WHERE numero=?",
                            (paiement.numero_facture,),
                        ).fetchone()
                        if facture is None:
                            raise ValueError(f"Facture introuvable : {paiement.numero_facture}")
                        factures[paiement.numero_facture] = facture
                        precedents = self.connexion.execute(
                    "SELECT montant FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
                            (paiement.numero_facture,),
                        ).fetchall()
                        cumuls[paiement.numero_facture] = sum(
                            (Decimal(ligne["montant"]) for ligne in precedents), Decimal(0)
                        )
                    if paiement.date_paiement < date.fromisoformat(facture["date_facture"]):
                        raise ValueError(f"Le paiement de {paiement.numero_facture} précède la facture.")
                    cumuls[paiement.numero_facture] += paiement.montant
                    if cumuls[paiement.numero_facture] > Decimal(facture["montant_ttc"]):
                        raise ValueError(f"Le cumul dépasse le total TTC de {paiement.numero_facture}.")
                for paiement in lignes:
                    self.connexion.execute(
                        "INSERT INTO paiement(facture_numero, date_paiement, montant) VALUES (?, ?, ?)",
                        (paiement.numero_facture, paiement.date_paiement.isoformat(), str(paiement.montant)),
                    )
                    statut = "payee" if cumuls[paiement.numero_facture] == Decimal(factures[paiement.numero_facture]["montant_ttc"]) else "partiellement_payee"
                    self.connexion.execute(
                        "UPDATE facture SET statut=? WHERE numero=?", (statut, paiement.numero_facture)
                    )
                    self._audit("paiement", paiement.numero_facture, "creation_import", paiement.model_dump(mode="json"))
            elif type_import == "flux":
                for flux in lignes:
                    curseur = self.connexion.execute(
                        "INSERT INTO flux_prevu(libelle, date_flux, montant) VALUES (?, ?, ?) RETURNING id",
                        (flux.libelle, flux.date_flux.isoformat(), str(flux.montant)),
                    )
                    self._audit("flux_prevu", str(curseur.fetchone()["id"]), "creation_import", flux.model_dump(mode="json"))
            else:
                raise ValueError("Type d'import inconnu.")

    def ajouter_flux(self, flux: FluxPrevuEntree) -> None:
        """Ajoute un flux prevu date."""
        with self.connexion:
            curseur = self.connexion.execute(
                "INSERT INTO flux_prevu(libelle, date_flux, montant) VALUES (?, ?, ?) RETURNING id",
                (flux.libelle, flux.date_flux.isoformat(), str(flux.montant)),
            )
            self._audit("flux_prevu", str(curseur.fetchone()["id"]), "creation", flux.model_dump(mode="json"))

    def annuler_paiement(self, paiement_id: int, motif: str) -> None:
        """Annule sans effacer un paiement et recalcule le statut de la facture."""
        with self.connexion:
            ligne = self.connexion.execute(
                "SELECT facture_numero FROM paiement WHERE id=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
                (paiement_id,),
            ).fetchone()
            if ligne is None:
                raise ValueError("Paiement introuvable ou déjà annulé.")
            numero = ligne["facture_numero"]
            self.connexion.execute(
                "INSERT INTO annulation_paiement(paiement_id, motif) VALUES (?, ?)",
                (paiement_id, motif),
            )
            facture = self.connexion.execute(
                "SELECT montant_ttc FROM facture WHERE numero=?", (numero,)
            ).fetchone()
            total = self.connexion.execute(
                "SELECT COALESCE(SUM(montant), '0') FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
                (numero,),
            ).fetchone()[0]
            statut = "payee" if Decimal(total) == Decimal(facture["montant_ttc"]) else ("partiellement_payee" if Decimal(total) else "impayee")
            self.connexion.execute("UPDATE facture SET statut=? WHERE numero=?", (statut, numero))
            self._audit("paiement", str(paiement_id), "annulation", {"facture": numero, "motif": motif})

    def corriger_paiement(self, paiement_id: int, remplacement: PaiementEntree) -> None:
        """Annule le mouvement erroné et crée son remplacement dans une transaction."""
        with self.connexion:
            ancien = self.connexion.execute(
                "SELECT facture_numero FROM paiement WHERE id=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
                (paiement_id,),
            ).fetchone()
            if ancien is None:
                raise ValueError("Paiement introuvable ou déjà annulé.")
            numero = ancien["facture_numero"]
            if remplacement.numero_facture != numero:
                raise ValueError("La correction conserve la facture d’origine.")
            facture = self.connexion.execute("SELECT date_facture, montant_ttc FROM facture WHERE numero=?", (numero,)).fetchone()
            if remplacement.date_paiement < date.fromisoformat(facture["date_facture"]):
                raise ValueError("La date de paiement ne peut pas précéder celle de la facture.")
            deja = self.connexion.execute(
                "SELECT COALESCE(SUM(montant), '0') FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement) AND id<>?",
                (numero, paiement_id),
            ).fetchone()[0]
            cumul = Decimal(deja) + remplacement.montant
            if cumul > Decimal(facture["montant_ttc"]):
                raise ValueError("Le remplacement dépasserait le montant TTC de la facture.")
            self.connexion.execute("INSERT INTO annulation_paiement(paiement_id, motif) VALUES (?, ?)", (paiement_id, "Correction par remplacement"))
            nouveau = self.connexion.execute(
                "INSERT INTO paiement(facture_numero, date_paiement, montant) VALUES (?, ?, ?) RETURNING id",
                (numero, remplacement.date_paiement.isoformat(), str(remplacement.montant)),
            ).fetchone()["id"]
            statut = "payee" if cumul == Decimal(facture["montant_ttc"]) else ("partiellement_payee" if cumul else "impayee")
            self.connexion.execute("UPDATE facture SET statut=? WHERE numero=?", (statut, numero))
            self._audit("paiement", str(paiement_id), "correction", {"remplacement_id": nouveau, "avant": "annulé", "apres": remplacement.model_dump(mode="json")})

    def annuler_facture(self, numero: str, motif: str) -> None:
        """Annule une facture sans suppression physique ; les paiements restent audités."""
        with self.connexion:
            existe = self.connexion.execute(
                "SELECT 1 FROM facture WHERE numero=? AND numero NOT IN (SELECT facture_numero FROM annulation_facture)",
                (numero,),
            ).fetchone()
            if existe is None:
                raise ValueError("Facture introuvable ou déjà annulée.")
            paiements_actifs = self.connexion.execute(
                "SELECT COUNT(*) FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)",
                (numero,),
            ).fetchone()[0]
            if paiements_actifs:
                raise ValueError("Annulez ou corrigez d’abord les paiements liés à cette facture.")
            self.connexion.execute("INSERT INTO annulation_facture(facture_numero, motif) VALUES (?, ?)", (numero, motif))
            self._audit("facture", numero, "annulation", {"motif": motif})

    def modifier_flux(self, flux_id: int, flux: FluxPrevuEntree) -> None:
        """Corrige un flux planifié et conserve les valeurs précédentes dans l'audit."""
        with self.connexion:
            ancien = self.connexion.execute("SELECT libelle, date_flux, montant FROM flux_prevu WHERE id=? AND id NOT IN (SELECT flux_id FROM annulation_flux)", (flux_id,)).fetchone()
            if ancien is None:
                raise ValueError("Flux introuvable ou déjà annulé.")
            self.connexion.execute("UPDATE flux_prevu SET libelle=?, date_flux=?, montant=? WHERE id=?", (flux.libelle, flux.date_flux.isoformat(), str(flux.montant), flux_id))
            self._audit("flux_prevu", str(flux_id), "modification", {"avant": dict(ancien), "apres": flux.model_dump(mode="json")})

    def annuler_flux(self, flux_id: int, motif: str) -> None:
        """Annule logiquement un flux tout en le gardant dans la base et l'audit."""
        with self.connexion:
            ancien = self.connexion.execute("SELECT libelle FROM flux_prevu WHERE id=? AND id NOT IN (SELECT flux_id FROM annulation_flux)", (flux_id,)).fetchone()
            if ancien is None:
                raise ValueError("Flux introuvable ou déjà annulé.")
            self.connexion.execute("INSERT INTO annulation_flux(flux_id, motif) VALUES (?, ?)", (flux_id, motif))
            self._audit("flux_prevu", str(flux_id), "annulation", {"libelle": ancien["libelle"], "motif": motif})

    def lister_factures(self) -> list[FactureEntree]:
        """Retourne les factures locales avec les champs client associes."""
        lignes = self.connexion.execute(
            """SELECT f.numero, c.nom AS client_nom, f.client_ice, c.secteur, f.date_facture,
               f.montant_ht, f.montant_tva, f.montant_ttc,
               f.delai_conventionnel_jours, f.statut
               FROM facture f JOIN client c ON c.ice=f.client_ice
               WHERE f.numero NOT IN (SELECT facture_numero FROM annulation_facture)
               ORDER BY f.date_facture, f.numero"""
        ).fetchall()
        return [FactureEntree.model_validate(dict(ligne)) for ligne in lignes]

    def lister_paiements(self) -> list[PaiementEntree]:
        """Retourne les paiements locaux sous forme de modeles valides."""
        lignes = self.connexion.execute(
            """SELECT facture_numero AS numero_facture, date_paiement, montant
               FROM paiement WHERE id NOT IN (SELECT paiement_id FROM annulation_paiement)
               ORDER BY date_paiement, id"""
        ).fetchall()
        return [PaiementEntree.model_validate(dict(ligne)) for ligne in lignes]

    def lister_flux(self) -> list[FluxPrevuEntree]:
        """Retourne les flux previs locaux dates."""
        lignes = self.connexion.execute(
            "SELECT libelle, date_flux, montant FROM flux_prevu WHERE id NOT IN (SELECT flux_id FROM annulation_flux) ORDER BY date_flux, id"
        ).fetchall()
        return [FluxPrevuEntree.model_validate(dict(ligne)) for ligne in lignes]

    def ajouter_parametre(self, parametres: ParametresLegaux) -> None:
        """Ajoute ou remplace une version legale et journalise le changement."""
        donnees = {
            "effet_a_partir_du": parametres.effet_a_partir_du.isoformat(),
            "delai_defaut_jours": parametres.delai_defaut_jours,
            "plafond_conventionnel_jours": parametres.plafond_conventionnel_jours,
            "plafond_sectoriel_jours": parametres.plafond_sectoriel_jours,
            "taux_directeur": str(parametres.taux_directeur),
            "majoration_par_mois_sup": str(parametres.majoration_par_mois_sup),
        }
        existant = self.connexion.execute(
            "SELECT 1 FROM parametre_legal WHERE effet_a_partir_du=?",
            (donnees["effet_a_partir_du"],),
        ).fetchone()
        operation = "modification" if existant else "creation"
        with self.connexion:
            self.connexion.execute(
                """INSERT INTO parametre_legal(effet_a_partir_du, delai_defaut_jours,
                   plafond_conventionnel_jours, plafond_sectoriel_jours, taux_directeur,
                   majoration_par_mois_sup) VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(effet_a_partir_du) DO UPDATE SET
                   delai_defaut_jours=excluded.delai_defaut_jours,
                   plafond_conventionnel_jours=excluded.plafond_conventionnel_jours,
                   plafond_sectoriel_jours=excluded.plafond_sectoriel_jours,
                   taux_directeur=excluded.taux_directeur,
                   majoration_par_mois_sup=excluded.majoration_par_mois_sup""",
                tuple(donnees.values()),
            )
            self._audit("parametre_legal", donnees["effet_a_partir_du"], operation, donnees)
