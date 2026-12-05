"""API JSON de Tadbir et service de l'application React."""

from __future__ import annotations

import hmac
import hashlib
import os
import secrets
import sqlite3
import smtplib
import tempfile
import json
import csv
import calendar
import zipfile
import re
import urllib.error
import urllib.request
from email.message import EmailMessage
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import wraps
from io import BytesIO
from pathlib import Path
from typing import Any, TypeVar
from zipfile import BadZipFile
from zoneinfo import ZoneInfo

from flask import (
    Flask,
    abort,
    g,
    jsonify,
    request,
    send_file,
    send_from_directory,
    session,
)
from lxml.etree import XMLSyntaxError
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect, PDFTypeError
from pdfminer.pdfparser import PDFSyntaxError
from pydantic import ValidationError
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename

from app.actions.regles import generer_actions
from app.courriers.rendu import rendre_pdf, rendre_texte
from app.db.depot import DepotSQLite
from app.ingestion.champs import FactureEntree, FluxPrevuEntree, PaiementEntree
from app.ingestion.excel import importer_factures, importer_flux, importer_paiements
from app.ingestion.ubl import importer_ubl
from app.legal.moteur import (
    amende,
    charger_parametres,
    echeance_legale,
    mois_de_retard,
    selectionner_parametres,
)
from app.payeurs.profil import HistoriquePaiement, calculer_profil
from app.simulation.scenarios import construire_scenarios
from app.web.store import RegistreIdentite, verifier_mot_de_passe

F = TypeVar("F", bound=Callable[..., Any])
DUMMY_HASH = generate_password_hash("identifiant-inconnu", method="scrypt")


def _cle_locale(dossier_donnees: Path) -> str:
    """Charge une cle locale privee ou en genere une pour le premier lancement."""
    chemin = dossier_donnees / ".cle_session"
    if chemin.exists():
        return chemin.read_text(encoding="utf-8").strip()
    cle = secrets.token_hex(32)
    chemin.write_text(cle, encoding="utf-8")
    chemin.chmod(0o600)
    return cle


def _mot_de_passe_valide(mot_de_passe: str) -> bool:
    """Impose une longueur minimale raisonnable aux nouveaux secrets."""
    return 12 <= len(mot_de_passe) <= 256


def _envoyer_courriel(destinataire: str, sujet: str, texte: str) -> bool:
    """Envoie un courriel si un relais SMTP a été configuré pour Tadbir."""
    hote = os.environ.get("TADBIR_SMTP_HOST")
    expediteur = os.environ.get("TADBIR_SMTP_FROM")
    if not hote or not expediteur:
        return False
    message = EmailMessage()
    message["From"] = expediteur
    message["To"] = destinataire
    message["Subject"] = sujet
    message.set_content(texte)
    port = int(os.environ.get("TADBIR_SMTP_PORT", "587"))
    utilisateur = os.environ.get("TADBIR_SMTP_USER")
    mot_de_passe = os.environ.get("TADBIR_SMTP_PASSWORD")
    if port == 465:
        with smtplib.SMTP_SSL(hote, port, timeout=15) as smtp:
            if utilisateur and mot_de_passe:
                smtp.login(utilisateur, mot_de_passe)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(hote, port, timeout=15) as smtp:
            smtp.starttls()
            if utilisateur and mot_de_passe:
                smtp.login(utilisateur, mot_de_passe)
            smtp.send_message(message)
    return True


def _erreur(message: str, statut: int, code: str) -> tuple[Any, int]:
    """Construit une erreur JSON stable pour le frontend."""
    return jsonify(error=message, code=code), statut


def _exiger_role(*roles: str) -> Callable[[F], F]:
    """Protege un endpoint API par authentification et role."""
    def decorateur(fonction: F) -> F:
        @wraps(fonction)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            compte = g.get("account")
            if compte is None:
                return _erreur("Connexion requise.", 401, "authentication_required")
            if compte["role"] not in roles:
                return _erreur("Accès non autorisé.", 403, "forbidden")
            if compte["doit_changer_mot_de_passe"] and request.endpoint not in {
                "api_me", "api_changer_mot_de_passe", "api_deconnexion", "static", "spa"
            }:
                return _erreur("Changez votre mot de passe provisoire avant de continuer.", 423, "password_change_required")
            return fonction(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorateur


def _aujourd_hui() -> date:
    """Utilise le calendrier de l'entreprise, regle sur Casablanca."""
    return datetime.now(ZoneInfo("Africa/Casablanca")).date()


def _json_facture(facture: FactureEntree) -> dict[str, Any]:
    """Serialize une facture sans convertir les montants en float."""
    return {
        "numero": facture.numero,
        "client_nom": facture.client_nom,
        "client_ice": facture.client_ice,
        "secteur": facture.secteur,
        "date_facture": facture.date_facture.isoformat(),
        "montant_ht": str(facture.montant_ht),
        "montant_tva": str(facture.montant_tva),
        "montant_ttc": str(facture.montant_ttc),
        "delai_conventionnel_jours": facture.delai_conventionnel_jours,
        "statut": facture.statut,
    }


def _factures_restant_a_encaisser(
    factures: list[FactureEntree], paiements: list[PaiementEntree]
) -> list[FactureEntree]:
    """Construit des montants residuels pour les projections et recommandations."""
    regles: dict[str, Decimal] = {}
    for paiement in paiements:
        regles[paiement.numero_facture] = (
            regles.get(paiement.numero_facture, Decimal(0)) + paiement.montant
        )
    restantes: list[FactureEntree] = []
    for facture in factures:
        if facture.statut == "payee":
            continue
        reste = facture.montant_ttc - regles.get(facture.numero, Decimal(0))
        if reste <= 0:
            continue
        if reste == facture.montant_ttc:
            restantes.append(facture)
            continue
        montant_ht = (reste * facture.montant_ht / facture.montant_ttc).quantize(Decimal("0.01"))
        restantes.append(
            facture.model_copy(
                update={
                    "montant_ht": montant_ht,
                    "montant_tva": reste - montant_ht,
                    "montant_ttc": reste,
                    "statut": "impayee",
                }
            )
        )
    return restantes


def _profils_depuis_paiements(
    factures: list[FactureEntree],
    paiements: list[PaiementEntree],
    parametres: Any,
) -> dict[str, Any]:
    """Calcule les profils sur les factures réellement soldées uniquement."""
    index = {facture.numero: facture for facture in factures}
    cumul: dict[str, Decimal] = {}
    dernier_reglement: dict[str, date] = {}
    for paiement in paiements:
        cumul[paiement.numero_facture] = cumul.get(paiement.numero_facture, Decimal(0)) + paiement.montant
        dernier_reglement[paiement.numero_facture] = max(
            dernier_reglement.get(paiement.numero_facture, paiement.date_paiement),
            paiement.date_paiement,
        )
    historiques: dict[str, list[HistoriquePaiement]] = {}
    for numero, total in cumul.items():
        facture = index.get(numero)
        if facture is None or total < facture.montant_ttc:
            continue
        historiques.setdefault(facture.client_ice, []).append(
            HistoriquePaiement(
                date_facture=facture.date_facture,
                date_paiement=dernier_reglement[numero],
                delai_conventionnel_jours=facture.delai_conventionnel_jours,
            )
        )
    return {ice: calculer_profil(historique, parametres) for ice, historique in historiques.items()}


def _apercu_entreprise(depot: DepotSQLite) -> dict[str, Any]:
    """Calcule indicateurs, profils et projections de l'entreprise courante."""
    entreprise = depot.connexion.execute("SELECT * FROM entreprise WHERE id=1").fetchone()
    factures = depot.lister_factures()
    paiements = depot.lister_paiements()
    flux = depot.lister_flux()
    paye = Decimal("0.00")
    paiements_par_facture: dict[str, Decimal] = {}
    for paiement in paiements:
        paye += paiement.montant
        paiements_par_facture[paiement.numero_facture] = (
            paiements_par_facture.get(paiement.numero_facture, Decimal("0.00"))
            + paiement.montant
        )
    aujourdhui = _aujourd_hui()
    parametres = selectionner_parametres(aujourdhui, charger_parametres())
    profils = _profils_depuis_paiements(factures, paiements, parametres)
    factures_restantes = _factures_restant_a_encaisser(factures, paiements)
    scenarios = construire_scenarios(
        Decimal(entreprise["solde_initial"]),
        aujourdhui,
        factures_restantes,
        flux,
        parametres,
        profils,
        nombre_jours=91,
    )
    ouvertes = [facture for facture in factures if facture.statut != "payee"]
    solde_du = sum(
        (
            max(Decimal(0), facture.montant_ttc - paiements_par_facture.get(facture.numero, Decimal(0)))
            for facture in ouvertes
        ),
        Decimal("0.00"),
    )
    projection = {}
    for nom in ("optimiste", "median", "pessimiste"):
        resultat = scenarios[nom]
        projection[nom] = {
            "premier_jour_negatif": resultat.premier_jour_negatif.isoformat() if resultat.premier_jour_negatif else None,
            "solde_au_premier_deficit": str(resultat.solde_au_premier_deficit) if resultat.solde_au_premier_deficit is not None else None,
            "point_bas": str(resultat.point_bas),
            "date_point_bas": resultat.date_point_bas.isoformat(),
            "jours": [
                {"date": jour.date.isoformat(), "solde": str(jour.solde_cloture)}
                for jour in resultat.projection.jours
            ],
        }
    return {
        "entreprise": {
            "nom": entreprise["nom"], "ville": entreprise["ville"],
            "solde_initial": str(entreprise["solde_initial"]),
        },
        "date_reference": aujourdhui.isoformat(),
        "nombre_clients": int(depot.connexion.execute("SELECT count(*) FROM client").fetchone()[0]),
        "nombre_factures_ouvertes": len(ouvertes),
        "montant_a_encaisser": str(solde_du),
        "total_paiements_enregistres": str(paye),
        "profils": [
            {
                "ice": ice,
                "retard_median_jours": profil.retard_median_jours,
                "quantile_25_jours": profil.quantile_25_jours,
                "quantile_75_jours": profil.quantile_75_jours,
                "historique_insuffisant": profil.historique_insuffisant,
            }
            for ice, profil in profils.items()
        ],
        "scenarios": projection,
        "factures": [_json_facture(facture) for facture in factures],
    }


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Construit l'API JSON, le registre et le serveur des fichiers React."""
    frontend = Path(__file__).parents[2] / "frontend" / "dist"
    assets = frontend / "assets"
    app = Flask(
        __name__,
        static_folder=str(assets),
        static_url_path="/assets",
    )
    dossier_donnees = Path(
        os.environ.get("TADBIR_DATA_DIR", Path(__file__).parents[2] / "data" / "tadbir")
    ).expanduser().resolve()
    dossier_donnees.mkdir(parents=True, exist_ok=True, mode=0o700)
    dossier_donnees.chmod(0o700)
    app.config.update(
        SECRET_KEY=os.environ.get("TADBIR_SECRET_KEY") or _cle_locale(dossier_donnees),
        DATA_DIR=dossier_donnees,
        FRONTEND_DIST=frontend,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("TADBIR_COOKIE_SECURE", "0") == "1",
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    registre = RegistreIdentite(app.config["DATA_DIR"])
    registre.initialiser()
    app.extensions["tadbir_registre"] = registre

    @app.before_request
    def proteger_api_et_charger_compte() -> Any:
        """Valide le jeton CSRF puis recharge le compte et ses droits."""
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            recu = request.headers.get("X-CSRF-Token", "")
            attendu = session.get("csrf_token", "")
            if not attendu or not hmac.compare_digest(recu, attendu):
                return _erreur("Jeton de formulaire invalide. Rechargez la page.", 400, "csrf_invalid")
        g.account = None
        g.tenant = None
        compte_id = session.get("account_id")
        if not compte_id:
            return None
        compte = registre.obtenir_compte(compte_id)
        if compte is None or not compte["active"]:
            session.clear()
            return None
        if compte["role"] == "admin_pme":
            entreprise = registre.obtenir_entreprise(compte["tenant_id"])
            if entreprise is None or not entreprise["active"]:
                session.clear()
                return _erreur("L'accès à cette entreprise est suspendu.", 403, "tenant_suspended")
            g.tenant = entreprise
        g.account = compte
        return None

    @app.after_request
    def entetes_securite(reponse: Any) -> Any:
        """Ajoute des en-tetes de securite et empeche le cache des reponses API."""
        reponse.headers.setdefault("X-Content-Type-Options", "nosniff")
        reponse.headers.setdefault("X-Frame-Options", "DENY")
        reponse.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        reponse.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        reponse.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
        )
        if request.path.startswith("/api/"):
            reponse.headers["Cache-Control"] = "no-store"
        if request.is_secure:
            reponse.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return reponse

    @app.cli.command("init-admin")
    def init_admin() -> None:
        """Cree interactivement le premier administrateur de la plateforme."""
        if registre.nombre_superadmins():
            raise SystemExit("Un administrateur existe déjà ; commande refusée.")
        from getpass import getpass

        nom = input("Nom de l'administrateur : ").strip()
        email = input("Adresse e-mail : ").strip().casefold()
        mot_de_passe = getpass("Mot de passe (12 caractères minimum) : ")
        confirmation = getpass("Confirmer le mot de passe : ")
        if not nom or "@" not in email or mot_de_passe != confirmation or not (12 <= len(mot_de_passe) <= 256):
            raise SystemExit("Informations invalides ou mots de passe différents.")
        registre.creer_superadmin(nom, email, mot_de_passe)
        print("Administrateur Tadbir créé.")

    @app.cli.command("seed-pme-marocaine")
    def seed_pme_marocaine() -> None:
        """Ajoute un tenant d'exemple isolé pour parcourir les écrans Tadbir."""
        email = "gestion@atlas-menuiserie.ma"
        if registre.obtenir_compte_email(email):
            raise SystemExit(f"Le compte {email} existe déjà ; aucune donnée modifiée.")
        mot_de_passe = secrets.token_urlsafe(18)
        acteur = "seed-demo"
        tenant_id = registre.creer_entreprise_et_admin(
            nom="Atlas Menuiserie SARL", ice="009876543210987", ville="Casablanca",
            nom_admin="Yassine El Amrani", email_admin=email,
            mot_de_passe_temporaire=mot_de_passe, acteur_id=acteur,
        )
        from datetime import date as date_type
        from app.ingestion.champs import PaiementEntree

        with DepotSQLite(registre.chemin_base_tenant(tenant_id)) as depot:
            depot.modifier_solde_initial(Decimal("185000.00"), _aujourd_hui())
            clients = [
                ("008123456789012", "Maroc Bâtiment Conseil", "BTP"),
                ("007654321098765", "Riad Al Andalous", "Hôtellerie"),
                ("006543210987654", "CasaPro Équipements", "Commerce"),
            ]
            for ice, nom, secteur in clients:
                depot.ajouter_client(ice, nom, secteur)
            factures = [
                FactureEntree(numero="FAC-2026-033", client_nom=clients[0][1], client_ice=clients[0][0], secteur=clients[0][2], date_facture=date_type(2026, 7, 1), montant_ht=Decimal("14000"), montant_tva=Decimal("2800"), montant_ttc=Decimal("16800"), delai_conventionnel_jours=60),
                FactureEntree(numero="FAC-2026-041", client_nom=clients[0][1], client_ice=clients[0][0], secteur=clients[0][2], date_facture=date_type(2026, 8, 15), montant_ht=Decimal("15000"), montant_tva=Decimal("3000"), montant_ttc=Decimal("18000"), delai_conventionnel_jours=60),
                FactureEntree(numero="FAC-2026-057", client_nom=clients[1][1], client_ice=clients[1][0], secteur=clients[1][2], date_facture=date_type(2026, 9, 1), montant_ht=Decimal("10000"), montant_tva=Decimal("2000"), montant_ttc=Decimal("12000"), delai_conventionnel_jours=30),
                FactureEntree(numero="FAC-2026-061", client_nom=clients[2][1], client_ice=clients[2][0], secteur=clients[2][2], date_facture=date_type(2026, 10, 15), montant_ht=Decimal("22000"), montant_tva=Decimal("4400"), montant_ttc=Decimal("26400"), delai_conventionnel_jours=60),
                FactureEntree(numero="FAC-2026-064", client_nom=clients[1][1], client_ice=clients[1][0], secteur=clients[1][2], date_facture=date_type(2026, 10, 28), montant_ht=Decimal("7500"), montant_tva=Decimal("1500"), montant_ttc=Decimal("9000"), delai_conventionnel_jours=30),
            ]
            for facture in factures:
                depot.ajouter_facture(facture)
            paiements = [
                ("FAC-2026-041", "2026-09-30", "9000"),
                ("FAC-2026-041", "2026-10-28", "9000"),
                ("FAC-2026-057", "2026-10-20", "8000"),
                ("FAC-2026-064", "2026-11-18", "4000"),
            ]
            for numero, jour, montant in paiements:
                depot.ajouter_paiement(PaiementEntree(numero_facture=numero, date_paiement=date_type.fromisoformat(jour), montant=Decimal(montant)))
            for libelle, jour, montant in [
                ("Salaires équipe", "2026-12-05", "-42000"),
                ("Loyer atelier", "2026-12-01", "-12000"),
                ("Commande panneaux MDF", "2026-12-10", "-28500"),
                ("Acompte chantier résidence", "2026-12-08", "38000"),
                ("Cotisations sociales", "2026-12-15", "-9600"),
            ]:
                depot.ajouter_flux(FluxPrevuEntree(libelle=libelle, date_flux=date_type.fromisoformat(jour), montant=Decimal(montant)))
        print(json.dumps({"entreprise": "Atlas Menuiserie SARL", "ville": "Casablanca", "email": email, "mot_de_passe_temporaire": mot_de_passe, "tenant_id": tenant_id}, ensure_ascii=False))

    @app.get("/api/csrf")
    def csrf() -> Any:
        jeton = session.get("csrf_token")
        if not jeton:
            jeton = secrets.token_urlsafe(32)
            session["csrf_token"] = jeton
        return jsonify(csrf_token=jeton)

    @app.post("/api/demo-request")
    def api_demande_demo() -> Any:
        """Enregistre une demande de démonstration depuis la page publique."""
        donnees = request.get_json(silent=True) or {}
        # Le champ piège permet d’écarter les robots sans pénaliser le visiteur.
        if str(donnees.get("site_web", "")).strip():
            return jsonify(ok=True, message="Merci, votre demande a bien été enregistrée.")
        nom = str(donnees.get("nom", "")).strip()
        email = str(donnees.get("email", "")).strip().casefold()
        entreprise = str(donnees.get("entreprise", "")).strip()
        telephone = str(donnees.get("telephone", "")).strip()
        offre = str(donnees.get("offre", "")).strip()
        message = str(donnees.get("message", "")).strip()
        offres_valides = {"Clarté", "Pilotage", "Accompagnement"}
        if (
            not nom or len(nom) > 120
            or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254
            or not entreprise or len(entreprise) > 160
            or len(telephone) > 30
            or offre not in offres_valides
            or len(message) > 1200
        ):
            return _erreur("Vérifiez les champs du formulaire et réessayez.", 400, "demo_request_invalid")

        chemin = Path(app.config["DATA_DIR"]) / "demo_requests.sqlite3"
        with sqlite3.connect(chemin, timeout=10) as connexion:
            connexion.execute(
                """CREATE TABLE IF NOT EXISTS demandes_demo (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nom TEXT NOT NULL,
                    email TEXT NOT NULL,
                    entreprise TEXT NOT NULL,
                    telephone TEXT NOT NULL DEFAULT '',
                    offre TEXT NOT NULL,
                    message TEXT NOT NULL DEFAULT '',
                    cree_le TEXT NOT NULL
                )"""
            )
            connexion.execute(
                "INSERT INTO demandes_demo (nom,email,entreprise,telephone,offre,message,cree_le) VALUES (?,?,?,?,?,?,?)",
                (nom, email, entreprise, telephone, offre, message, datetime.now(UTC).isoformat()),
            )
        chemin.chmod(0o600)

        destinataire = os.environ.get("TADBIR_DEMO_EMAIL", "").strip()
        if destinataire:
            corps = (
                f"Nouvelle demande de démonstration Tadbir\n\nNom : {nom}\nE-mail : {email}\n"
                f"Entreprise : {entreprise}\nTéléphone : {telephone or 'Non renseigné'}\n"
                f"Offre : {offre}\n\nMessage :\n{message or 'Aucun message'}\n"
            )
            try:
                _envoyer_courriel(destinataire, f"Demande de démo Tadbir — {entreprise}", corps)
            except Exception:
                app.logger.exception("La demande de démonstration est enregistrée, mais sa notification e-mail a échoué.")
        return jsonify(ok=True, message="Merci, votre demande a bien été enregistrée. Nous vous recontacterons rapidement.")

    @app.post("/api/login")
    def api_login() -> Any:
        donnees = request.get_json(silent=True) or {}
        email = str(donnees.get("email", "")).strip().casefold()
        mot_de_passe = str(donnees.get("password", ""))
        compte = registre.obtenir_compte_email(email)
        empreinte = compte["mot_de_passe_hash"] if compte else DUMMY_HASH
        valide = verifier_mot_de_passe(mot_de_passe, empreinte)
        verrou = compte.get("verrouille_jusqua") if compte else None
        verrou_actif = bool(verrou and datetime.fromisoformat(verrou) > datetime.now(UTC))
        if compte and compte["active"] and valide and not verrou_actif:
            registre.connexion_reussie(compte["id"])
            session.clear()
            session["account_id"] = compte["id"]
            session.permanent = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            return jsonify(ok=True, csrf_token=session["csrf_token"])
        if compte and compte["active"] and not verrou_actif:
            registre.connexion_echouee(compte["id"])
        return _erreur("Adresse e-mail ou mot de passe invalide.", 401, "authentication_failed")

    @app.get("/api/me")
    def api_me() -> Any:
        compte = g.get("account")
        if compte is None:
            return _erreur("Connexion requise.", 401, "authentication_required")
        return jsonify(
            user={
                "id": compte["id"],
                "nom": compte["nom_complet"],
                "email": compte["email"],
                "role": compte["role"],
                "doit_changer_mot_de_passe": bool(compte["doit_changer_mot_de_passe"]),
                "entreprise": (
                    {"id": g.tenant["id"], "nom": g.tenant["nom"], "ville": g.tenant["ville"]}
                    if g.tenant
                    else None
                ),
            }
        )

    @app.post("/api/logout")
    def api_deconnexion() -> Any:
        session.clear()
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify(ok=True, csrf_token=session["csrf_token"])

    @app.post("/api/password")
    def api_changer_mot_de_passe() -> Any:
        compte = g.get("account")
        if compte is None:
            return _erreur("Connexion requise.", 401, "authentication_required")
        donnees = request.get_json(silent=True) or {}
        nouveau = str(donnees.get("new_password", ""))
        confirmation = str(donnees.get("confirm_password", ""))
        if not (12 <= len(nouveau) <= 256):
            return _erreur("Choisissez un mot de passe d'au moins 12 caractères.", 400, "password_too_short")
        if nouveau != confirmation:
            return _erreur("Les deux mots de passe ne correspondent pas.", 400, "password_mismatch")
        registre.changer_mot_de_passe(compte["id"], nouveau)
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify(ok=True, csrf_token=session["csrf_token"])

    @app.post("/api/password/forgot")
    def api_mot_de_passe_oublie() -> Any:
        """Envoie un lien de réinitialisation à durée limitée sans révéler l'existence du compte."""
        email = str((request.get_json(silent=True) or {}).get("email", "")).strip().casefold()
        compte = registre.obtenir_compte_email(email) if "@" in email and len(email) <= 254 else None
        if compte and compte["active"]:
            jeton = secrets.token_urlsafe(32)
            registre.creer_jeton_reinitialisation(
                compte["id"], hashlib.sha256(jeton.encode()).hexdigest(),
                (datetime.now(UTC) + timedelta(minutes=30)).isoformat(timespec="seconds"),
            )
            base = os.environ.get("TADBIR_PUBLIC_URL", request.url_root.rstrip("/"))
            lien = f"{base}/?reset={jeton}"
            try:
                _envoyer_courriel(email, "Réinitialiser votre mot de passe Tadbir", f"Bonjour {compte['nom_complet']},\n\nUtilisez ce lien valable 30 minutes pour choisir un nouveau mot de passe :\n{lien}\n\nSi vous n'avez pas demandé cette réinitialisation, ignorez ce message.")
            except (OSError, smtplib.SMTPException):
                app.logger.exception("Échec d'envoi du lien de réinitialisation")
        return jsonify(message="Si cette adresse est associée à un compte, un lien valide 30 minutes sera envoyé si le service e-mail est configuré."), 202

    @app.post("/api/password/reset")
    def api_reinitialiser_mot_de_passe() -> Any:
        donnees = request.get_json(silent=True) or {}
        jeton = str(donnees.get("token", ""))
        nouveau = str(donnees.get("new_password", ""))
        confirmation = str(donnees.get("confirm_password", ""))
        if not _mot_de_passe_valide(nouveau):
            return _erreur("Choisissez un mot de passe d'au moins 12 caractères.", 400, "password_too_short")
        if nouveau != confirmation:
            return _erreur("Les deux mots de passe ne correspondent pas.", 400, "password_mismatch")
        compte_id = registre.consommer_jeton_reinitialisation(hashlib.sha256(jeton.encode()).hexdigest())
        if not compte_id:
            return _erreur("Ce lien est invalide, expiré ou déjà utilisé.", 400, "reset_token_invalid")
        registre.changer_mot_de_passe(compte_id, nouveau)
        session.clear()
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify(ok=True, message="Mot de passe mis à jour. Vous pouvez vous connecter.", csrf_token=session["csrf_token"])

    @app.get("/api/admin/tenants")
    @_exiger_role("superadmin")
    def api_lister_entreprises() -> Any:
        return jsonify(entreprises=registre.lister_entreprises())

    @app.post("/api/admin/tenants")
    @_exiger_role("superadmin")
    def api_creer_entreprise() -> Any:
        donnees = request.get_json(silent=True) or {}
        nom = str(donnees.get("nom", "")).strip()
        ice = str(donnees.get("ice", "")).strip()
        ville = str(donnees.get("ville", "")).strip()
        nom_admin = str(donnees.get("nom_admin", "")).strip()
        email_admin = str(donnees.get("email_admin", "")).strip().casefold()
        erreurs = []
        if not nom or len(nom) > 200:
            erreurs.append("Le nom de l'entreprise est obligatoire (200 caractères maximum).")
        if not ice.isdigit() or len(ice) != 15:
            erreurs.append("L'ICE doit contenir exactement 15 chiffres.")
        if not ville or len(ville) > 100:
            erreurs.append("La ville est obligatoire (100 caractères maximum).")
        if not nom_admin or len(nom_admin) > 160:
            erreurs.append("Le nom de l'administrateur PME est obligatoire.")
        if "@" not in email_admin or len(email_admin) > 254:
            erreurs.append("L'adresse e-mail de l'administrateur PME n'est pas valide.")
        if erreurs:
            return jsonify(error=erreurs[0], errors=erreurs, code="validation_error"), 400
        temporaire = secrets.token_urlsafe(15)
        try:
            tenant_id = registre.creer_entreprise_et_admin(
                nom=nom,
                ice=ice,
                ville=ville,
                nom_admin=nom_admin,
                email_admin=email_admin,
                mot_de_passe_temporaire=temporaire,
                acteur_id=g.account["id"],
            )
        except sqlite3.IntegrityError:
            return _erreur("Cet ICE ou cette adresse e-mail est déjà utilisé.", 409, "duplicate_tenant_or_email")
        entreprise = registre.obtenir_entreprise(tenant_id)
        invitation_envoyee = False
        try:
            base = os.environ.get("TADBIR_PUBLIC_URL", request.url_root.rstrip("/"))
            jeton_invitation = secrets.token_urlsafe(32)
            registre.creer_jeton_reinitialisation(
                registre.obtenir_compte_email(email_admin)["id"],
                hashlib.sha256(jeton_invitation.encode()).hexdigest(),
                (datetime.now(UTC) + timedelta(hours=48)).isoformat(timespec="seconds"),
            )
            invitation_envoyee = _envoyer_courriel(
                email_admin, "Finalisez votre invitation à Tadbir",
                f"Bonjour {nom_admin},\n\nVotre espace Tadbir pour {nom} est prêt. Finalisez votre accès en choisissant un mot de passe personnel avec ce lien valable 48 heures :\n{base}/?reset={jeton_invitation}\n\nSi vous n'avez pas demandé cet accès, ignorez ce message.",
            )
        except (OSError, smtplib.SMTPException):
            app.logger.exception("Échec d'envoi de l'invitation Tadbir")
        return jsonify(
            entreprise=entreprise,
            acces_initial=None if invitation_envoyee else {"email": email_admin, "mot_de_passe_temporaire": temporaire},
            invitation_envoyee=invitation_envoyee,
            message="Invitation envoyée par e-mail." if invitation_envoyee else "Configurez le SMTP pour inviter par e-mail ; les accès temporaires sont affichés une seule fois pour transmission manuelle.",
        ), 201

    @app.post("/api/admin/tenants/<tenant_id>/status")
    @_exiger_role("superadmin")
    def api_changer_statut_entreprise(tenant_id: str) -> Any:
        entreprise = registre.obtenir_entreprise(tenant_id)
        if entreprise is None:
            return _erreur("Entreprise introuvable.", 404, "tenant_not_found")
        active = not bool(entreprise["active"])
        registre.definir_entreprise_active(tenant_id, active, g.account["id"])
        return jsonify(active=active)

    @app.get("/api/workspace/overview")
    @_exiger_role("admin_pme")
    def api_apercu_entreprise() -> Any:
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            return jsonify(_apercu_entreprise(depot))

    @app.get("/api/workspace/history")
    @_exiger_role("admin_pme")
    def api_historique_espace() -> Any:
        """Retourne les opérations récentes de la seule base PME connectée."""
        type_objet = request.args.get("type", "tout")
        autorises = {"tout", "entreprise", "client", "facture", "paiement", "flux_prevu", "parametre_legal"}
        if type_objet not in autorises:
            return _erreur("Type d’historique non reconnu.", 400, "invalid_history_type")
        try:
            limite = min(30, max(1, int(request.args.get("limit", "8"))))
        except ValueError:
            limite = 8
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            if type_objet == "tout":
                lignes = depot.connexion.execute(
                    "SELECT type_objet, identifiant_objet, operation, date_operation, details "
                    "FROM audit ORDER BY id DESC LIMIT ?", (limite,),
                ).fetchall()
            else:
                lignes = depot.connexion.execute(
                    "SELECT type_objet, identifiant_objet, operation, date_operation, details "
                    "FROM audit WHERE type_objet=? ORDER BY id DESC LIMIT ?", (type_objet, limite),
                ).fetchall()
        return jsonify(historique=[dict(ligne) for ligne in lignes])

    @app.get("/api/workspace/export")
    @_exiger_role("admin_pme")
    def api_export_donnees() -> Any:
        """Exporte les données métier d'un seul tenant au format JSON ou CSV."""
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            tables = {}
            for nom, requete in {
                "entreprise": "SELECT * FROM entreprise",
                "clients": "SELECT * FROM client ORDER BY nom",
                "factures": "SELECT * FROM facture ORDER BY date_facture, numero",
                "paiements": "SELECT * FROM paiement ORDER BY date_paiement, id",
                "flux_previsionnels": "SELECT * FROM flux_prevu ORDER BY date_flux, id",
                "historique": "SELECT type_objet, identifiant_objet, operation, date_operation, details FROM audit ORDER BY id",
            }.items():
                tables[nom] = [dict(row) for row in depot.connexion.execute(requete).fetchall()]
        if request.args.get("format", "json") == "csv":
            sortie = BytesIO()
            lignes = tables["factures"]
            import io
            buffer = io.StringIO(newline="")
            colonnes = list(lignes[0]) if lignes else ["numero", "client_ice", "date_facture", "montant_ttc", "statut"]
            writer = csv.DictWriter(buffer, fieldnames=colonnes, extrasaction="ignore")
            writer.writeheader(); writer.writerows(lignes)
            sortie.write(buffer.getvalue().encode("utf-8-sig")); sortie.seek(0)
            return send_file(sortie, mimetype="text/csv; charset=utf-8", as_attachment=True, download_name="tadbir-factures.csv")
        donnees = BytesIO(json.dumps(tables, ensure_ascii=False, indent=2).encode("utf-8"))
        return send_file(donnees, mimetype="application/json", as_attachment=True, download_name="tadbir-export.json")

    @app.get("/api/workspace/backup")
    @_exiger_role("admin_pme")
    def api_sauvegarder_espace() -> Any:
        """Produit une archive restaurable de la base SQLite de la PME active."""
        chemin = registre.chemin_base_tenant(g.account["tenant_id"])
        archive = BytesIO()
        with tempfile.NamedTemporaryFile(dir=app.config["DATA_DIR"], suffix=".sqlite", delete=False) as temporaire:
            chemin_copie = Path(temporaire.name)
        try:
            with sqlite3.connect(chemin) as source, sqlite3.connect(chemin_copie) as copie:
                source.backup(copie)
            base = chemin_copie.read_bytes()
        finally:
            chemin_copie.unlink(missing_ok=True)
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zipf:
            zipf.writestr("tadbir-entreprise.sqlite", base)
            zipf.writestr("LISEZ-MOI.txt", "Sauvegarde des données de l'espace PME Tadbir. Conservez cette archive dans un emplacement privé.\nRestauration : remplacer la base de l'entreprise après avoir arrêté l'application.\n")
        archive.seek(0)
        return send_file(archive, mimetype="application/zip", as_attachment=True, download_name=f"tadbir-sauvegarde-{_aujourd_hui().isoformat()}.zip")

    @app.post("/api/workspace/assistant")
    @_exiger_role("admin_pme")
    def api_assistant_qwen() -> Any:
        """Interroge l'API SambaNova avec un résumé limité, sans accès en écriture."""
        donnees = request.get_json(silent=True) or {}
        question = str(donnees.get("question", "")).strip()
        if not question or len(question) > 1200:
            return _erreur("Saisissez une question de 1 à 1 200 caractères.", 400, "invalid_question")
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                apercu = _apercu_entreprise(depot)
                factures = depot.lister_factures()
                paiements = depot.lister_paiements()
                flux = depot.lister_flux()
                solde = depot.connexion.execute("SELECT solde_initial FROM entreprise WHERE id=1").fetchone()["solde_initial"]
            parametres = selectionner_parametres(_aujourd_hui(), charger_parametres())
            factures_restantes = _factures_restant_a_encaisser(factures, paiements)
            profils = _profils_depuis_paiements(factures, paiements, parametres)
            scenario_median = construire_scenarios(Decimal(solde), _aujourd_hui(), factures_restantes, flux, parametres, profils)["median"]
            dates_encaissement: dict[str, date] = {}
            for jour in scenario_median.projection.jours:
                for mouvement in jour.flux:
                    if mouvement.libelle.startswith("Encaissement facture "):
                        dates_encaissement[mouvement.libelle.removeprefix("Encaissement facture ")] = jour.date
            recommandations = generer_actions(factures_restantes, flux, parametres, _aujourd_hui(), scenario_median, dates_encaissement)
            ouverts = [f for f in apercu["factures"] if f["statut"] != "payee"]
            contexte = {
                "date_reference": apercu["date_reference"],
                "entreprise": apercu["entreprise"],
                "indicateurs": {k: apercu[k] for k in ("nombre_clients", "nombre_factures_ouvertes", "montant_a_encaisser", "total_paiements_enregistres")},
                "factures_ouvertes": ouverts[:12],
                "recommandations_de_relance": [{"type": a.type_action, "titre": a.titre, "description": a.description, "facture": a.facture_numero} for a in recommandations[:12]],
                "paiements_recents": [{"numero_facture": p.numero_facture, "date": p.date_paiement.isoformat(), "montant_mad": str(p.montant)} for p in paiements[-12:]],
                "flux_previsionnels": [{"libelle": f.libelle, "date": f.date_flux.isoformat(), "montant_mad": str(f.montant)} for f in flux[:20]],
                "projection_13_semaines": {nom: {"point_bas_mad": valeur["point_bas"], "date_point_bas": valeur["date_point_bas"], "premier_jour_negatif": valeur["premier_jour_negatif"]} for nom, valeur in apercu["scenarios"].items()},
            }
            fournisseur = os.environ.get("TADBIR_AI_PROVIDER", "openrouter").strip().lower()
            if fournisseur == "openrouter":
                nom_fournisseur = "OpenRouter"
                api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
                fichier_cle = ".openrouter_api_key"
                url_defaut = "https://openrouter.ai/api/v1"
                modele_defaut = "liquid/lfm-3-1.7b:free"
            elif fournisseur == "sambanova":
                nom_fournisseur = "SambaNova"
                api_key = os.environ.get("SAMBANOVA_API_KEY", "").strip()
                fichier_cle = ".sambanova_api_key"
                url_defaut = "https://api.sambanova.ai/v1"
                modele_defaut = "MiniMax-M3.1-Flash"
            else:
                return _erreur("Fournisseur IA inconnu. Choisissez OpenRouter ou SambaNova.", 503, "ai_provider_invalid")
            if not api_key:
                chemin_cle = Path(app.config["DATA_DIR"]) / fichier_cle
                try:
                    api_key = chemin_cle.read_text(encoding="utf-8").strip()
                except OSError:
                    api_key = ""
            if not api_key:
                variable = "OPENROUTER_API_KEY" if fournisseur == "openrouter" else "SAMBANOVA_API_KEY"
                return _erreur(f"Clé API {nom_fournisseur} absente. Configurez {variable} ou le fichier local prévu à cet effet.", 503, "ai_api_key_missing")
            base_url = os.environ.get("TADBIR_AI_BASE_URL", url_defaut).rstrip("/")
            modele = os.environ.get("TADBIR_AI_MODEL", modele_defaut)
            payload = {"model": modele, "stream": False, "max_tokens": 8192, "reasoning": {"effort": "low"}, "temperature": 0.2, "messages": [
                {"role": "system", "content": "Tu es l'assistant financier de Tadbir. Réponds en français, clairement et brièvement. Utilise uniquement le contexte chiffré fourni. Ne modifie aucune donnée, ne prétends pas envoyer de relance, ne calcule pas une pénalité juridique et ne présente pas une projection comme une certitude. Si le contexte ne suffit pas, dis-le. Distingue les chiffres calculés par les règles de Tadbir de tes explications."},
                {"role": "user", "content": f"Contexte Tadbir en lecture seule (JSON):\n{json.dumps(contexte, ensure_ascii=False)}\n\nQuestion: {question}"},
            ]}
            entetes = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
            if fournisseur == "openrouter":
                entetes.update({"HTTP-Referer": "http://localhost:5000", "X-Title": "Tadbir"})
            requete = urllib.request.Request(f"{base_url}/chat/completions", data=json.dumps(payload).encode(), headers=entetes, method="POST")
            with urllib.request.urlopen(requete, timeout=90) as reponse:
                resultat = json.loads(reponse.read().decode())
            choix = (resultat.get("choices") or [{}])[0] or {}
            message_modele = choix.get("message") or {}
            contenu = message_modele.get("content")
            if isinstance(contenu, str):
                texte = contenu.strip()
            elif isinstance(contenu, list):
                texte = "".join(
                    partie.get("text", "")
                    for partie in contenu
                    if isinstance(partie, dict) and isinstance(partie.get("text"), str)
                ).strip()
            else:
                texte = ""
            if not texte:
                raison = choix.get("finish_reason") or "inconnue"
                app.logger.warning(
                    "Réponse vide du modèle %s (finish_reason=%s)", modele, raison
                )
                return _erreur(
                    f"Le modèle {modele} a renvoyé une réponse vide (raison : {raison}). Réessayez ou choisissez un autre modèle OpenRouter.",
                    502,
                    "ai_empty_response",
                )
            return jsonify(reponse=texte, modele=modele, fournisseur=nom_fournisseur, source=f"{fournisseur}_api")
        except urllib.error.HTTPError as erreur:
            fournisseur = os.environ.get("TADBIR_AI_PROVIDER", "openrouter").strip().lower()
            nom_fournisseur = "OpenRouter" if fournisseur == "openrouter" else "SambaNova"
            if erreur.code == 401:
                message = f"La clé API {nom_fournisseur} est invalide ou révoquée. Vérifiez la clé configurée."
            elif erreur.code == 402 and fournisseur == "openrouter":
                message = "OpenRouter a refusé l’appel. Vérifiez le modèle choisi et l’accès gratuit de votre compte."
            elif erreur.code == 402:
                message = "Le compte SambaNova n’a plus de crédits disponibles pour cet appel. Vérifiez le solde et les limites du plan."
            elif erreur.code == 403:
                message = f"{nom_fournisseur} a refusé l’appel. Vérifiez que le modèle est disponible pour votre compte."
            elif erreur.code == 404 and fournisseur == "openrouter":
                message = "Le modèle OpenRouter choisi est introuvable ou indisponible. Vérifiez TADBIR_AI_MODEL."
            elif erreur.code == 429 and fournisseur == "openrouter":
                message = "Le fournisseur OpenRouter a temporairement refusé le modèle gratuit (HTTP 429). Réessayez dans quelques minutes ; le service gratuit peut être momentanément saturé."
            elif erreur.code == 429:
                message = "Limite de requêtes SambaNova atteinte. Réessayez dans quelques instants."
            else:
                message = f"L’API {nom_fournisseur} a répondu avec le code HTTP {erreur.code}."
            return _erreur(message, 502, "ai_api_error")
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as erreur:
            fournisseur = os.environ.get("TADBIR_AI_PROVIDER", "openrouter").strip().lower()
            nom_fournisseur = "OpenRouter" if fournisseur == "openrouter" else "SambaNova"
            return _erreur(f"API {nom_fournisseur} indisponible : {erreur}.", 503, "ai_api_unavailable")
        except Exception as erreur:
            app.logger.exception("Erreur interne pendant l’appel à l’assistant Tadbir")
            return _erreur(
                f"L’assistant a rencontré une erreur interne ({type(erreur).__name__}). Consultez le terminal Flask.",
                500,
                "ai_internal_error",
            )

    @app.get("/api/workspace/clients")
    @_exiger_role("admin_pme")
    def api_lister_clients() -> Any:
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            clients = depot.connexion.execute(
                "SELECT ice, nom, secteur FROM client ORDER BY nom"
            ).fetchall()
        return jsonify(clients=[dict(client) for client in clients])

    @app.post("/api/workspace/clients")
    @_exiger_role("admin_pme")
    def api_creer_client() -> Any:
        donnees = request.get_json(silent=True) or {}
        nom = str(donnees.get("nom", "")).strip()
        ice = str(donnees.get("ice", "")).strip()
        secteur = str(donnees.get("secteur", "inconnu")).strip() or "inconnu"
        if not nom or len(nom) > 200 or not ice.isdigit() or len(ice) != 15:
            return _erreur("Renseignez un nom valide et un ICE de 15 chiffres.", 400, "validation_error")
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.ajouter_client(ice, nom, secteur)
        except sqlite3.IntegrityError:
            return _erreur("Cet ICE figure déjà dans vos clients.", 409, "duplicate_client")
        return jsonify(client={"ice": ice, "nom": nom, "secteur": secteur}), 201

    @app.get("/api/workspace/invoices")
    @_exiger_role("admin_pme")
    def api_lister_factures() -> Any:
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            factures = depot.lister_factures()
        return jsonify(factures=[_json_facture(facture) for facture in factures])

    @app.put("/api/workspace/invoices/<numero>")
    @_exiger_role("admin_pme")
    def api_corriger_facture(numero: str) -> Any:
        changements = request.get_json(silent=True) or {}
        autorises = {"client_nom", "client_ice", "secteur", "date_facture", "montant_ht", "montant_tva", "montant_ttc", "delai_conventionnel_jours"}
        changements = {cle: valeur for cle, valeur in changements.items() if cle in autorises}
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.modifier_facture(numero, changements)
        except (ValueError, ValidationError) as erreur:
            return _erreur(str(erreur), 400, "invoice_correction_invalid")
        return jsonify(ok=True, message="Facture corrigée et modification inscrite dans l’historique.")

    @app.post("/api/workspace/invoices/<numero>/cancel")
    @_exiger_role("admin_pme")
    def api_annuler_facture(numero: str) -> Any:
        motif = str((request.get_json(silent=True) or {}).get("motif", "")).strip()
        if len(motif) < 5 or len(motif) > 500:
            return _erreur("Indiquez un motif d’annulation (5 à 500 caractères).", 400, "cancellation_reason_required")
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.annuler_facture(numero, motif)
        except ValueError as erreur:
            return _erreur(str(erreur), 404, "invoice_not_found")
        return jsonify(ok=True, message="Facture annulée. Elle reste conservée dans la piste d’audit.")

    @app.post("/api/workspace/invoices")
    @_exiger_role("admin_pme")
    def api_creer_facture() -> Any:
        donnees = request.get_json(silent=True) or {}
        ice = str(donnees.get("client_ice", ""))
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                client = depot.connexion.execute(
                    "SELECT ice, nom, secteur FROM client WHERE ice=?", (ice,)
                ).fetchone()
                if client is None:
                    return _erreur("Sélectionnez un client de votre entreprise.", 400, "client_not_found")
                facture = FactureEntree.model_validate(
                    {
                        "numero": str(donnees.get("numero", "")).strip(),
                        "client_nom": client["nom"],
                        "client_ice": client["ice"],
                        "secteur": client["secteur"],
                        "date_facture": donnees.get("date_facture"),
                        "montant_ht": donnees.get("montant_ht"),
                        "montant_tva": donnees.get("montant_tva"),
                        "montant_ttc": donnees.get("montant_ttc"),
                        "delai_conventionnel_jours": donnees.get("delai_conventionnel_jours"),
                        "statut": "impayee",
                    }
                )
                depot.ajouter_facture(facture)
        except sqlite3.IntegrityError:
            return _erreur("Ce numéro de facture existe déjà dans votre espace.", 409, "duplicate_invoice")
        except ValidationError as erreur:
            return _erreur(str(erreur), 400, "validation_error")
        return jsonify(facture=_json_facture(facture)), 201

    @app.get("/api/workspace/payments")
    @_exiger_role("admin_pme")
    def api_lister_paiements() -> Any:
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            lignes = depot.connexion.execute(
                """SELECT p.id, p.facture_numero, p.date_paiement, p.montant, c.nom AS client_nom
                   FROM paiement p JOIN facture f ON f.numero=p.facture_numero
                   JOIN client c ON c.ice=f.client_ice
                   WHERE p.id NOT IN (SELECT paiement_id FROM annulation_paiement)
                   ORDER BY p.date_paiement DESC, p.id DESC"""
            ).fetchall()
        return jsonify(paiements=[dict(ligne) for ligne in lignes])

    @app.post("/api/workspace/payments")
    @_exiger_role("admin_pme")
    def api_creer_paiement() -> Any:
        try:
            paiement = PaiementEntree.model_validate(request.get_json(silent=True) or {})
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.ajouter_paiement(paiement)
        except ValidationError as erreur:
            return _erreur(str(erreur), 400, "validation_error")
        except ValueError as erreur:
            return _erreur(str(erreur), 400, "payment_invalid")
        return jsonify(ok=True), 201

    @app.put("/api/workspace/payments/<int:paiement_id>")
    @_exiger_role("admin_pme")
    def api_corriger_paiement(paiement_id: int) -> Any:
        try:
            remplacement = PaiementEntree.model_validate(request.get_json(silent=True) or {})
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.corriger_paiement(paiement_id, remplacement)
        except (ValidationError, ValueError) as erreur:
            return _erreur(str(erreur), 400, "payment_correction_invalid")
        return jsonify(ok=True, message="Le paiement erroné est annulé et son remplacement est journalisé.")

    @app.post("/api/workspace/payments/<int:paiement_id>/cancel")
    @_exiger_role("admin_pme")
    def api_annuler_paiement(paiement_id: int) -> Any:
        motif = str((request.get_json(silent=True) or {}).get("motif", "")).strip()
        if len(motif) < 5 or len(motif) > 500:
            return _erreur("Indiquez un motif d’annulation (5 à 500 caractères).", 400, "cancellation_reason_required")
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.annuler_paiement(paiement_id, motif)
        except ValueError as erreur:
            return _erreur(str(erreur), 404, "payment_not_found")
        return jsonify(ok=True, message="Paiement annulé et conservé dans la piste d’audit.")

    @app.get("/api/workspace/cashflows")
    @_exiger_role("admin_pme")
    def api_lister_flux() -> Any:
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            lignes = depot.connexion.execute(
                "SELECT id, libelle, date_flux, montant FROM flux_prevu WHERE id NOT IN (SELECT flux_id FROM annulation_flux) ORDER BY date_flux, id"
            ).fetchall()
        return jsonify(flux=[dict(ligne) for ligne in lignes])

    @app.put("/api/workspace/opening-balance")
    @_exiger_role("admin_pme")
    def api_modifier_solde_initial() -> Any:
        donnees = request.get_json(silent=True) or {}
        try:
            montant = Decimal(str(donnees.get("montant", "")))
            if not montant.is_finite():
                raise ValueError("Le solde doit être un nombre fini.")
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.modifier_solde_initial(montant, _aujourd_hui())
        except (ArithmeticError, ValueError) as erreur:
            return _erreur(str(erreur) or "Saisissez un montant valide.", 400, "balance_invalid")
        return jsonify(solde_initial=str(montant)), 200

    @app.post("/api/workspace/cashflows")
    @_exiger_role("admin_pme")
    def api_creer_flux() -> Any:
        try:
            donnees = request.get_json(silent=True) or {}
            flux = FluxPrevuEntree.model_validate({cle: donnees.get(cle) for cle in ("libelle", "date_flux", "montant")})
            recurrence = str(donnees.get("recurrence", "aucune"))
            repetitions = int(donnees.get("occurrences", 1))
            if recurrence not in {"aucune", "hebdomadaire", "mensuelle", "annuelle"} or not 1 <= repetitions <= 36:
                raise ValueError("Choisissez une fréquence valide et entre 1 et 36 occurrences.")
            dates = [flux.date_flux]
            for index in range(1, repetitions if recurrence != "aucune" else 1):
                if recurrence == "hebdomadaire":
                    jour = flux.date_flux + timedelta(days=7 * index)
                else:
                    mois_delta = (12 if recurrence == "annuelle" else 1) * index
                    mois_absolu = flux.date_flux.month - 1 + mois_delta
                    annee = flux.date_flux.year + mois_absolu // 12
                    mois = mois_absolu % 12 + 1
                    jour = flux.date_flux.replace(year=annee, month=mois, day=min(flux.date_flux.day, calendar.monthrange(annee, mois)[1]))
                dates.append(jour)
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                for jour in dates:
                    depot.ajouter_flux(flux.model_copy(update={"date_flux": jour}))
        except (ValidationError, ValueError, OverflowError) as erreur:
            return _erreur(str(erreur), 400, "validation_error")
        return jsonify(ok=True, occurrences=len(dates)), 201

    @app.put("/api/workspace/cashflows/<int:flux_id>")
    @_exiger_role("admin_pme")
    def api_corriger_flux(flux_id: int) -> Any:
        try:
            flux = FluxPrevuEntree.model_validate(request.get_json(silent=True) or {})
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.modifier_flux(flux_id, flux)
        except (ValidationError, ValueError) as erreur:
            return _erreur(str(erreur), 400, "cashflow_correction_invalid")
        return jsonify(ok=True, message="Flux corrigé et ajouté à l’historique.")

    @app.post("/api/workspace/cashflows/<int:flux_id>/cancel")
    @_exiger_role("admin_pme")
    def api_annuler_flux(flux_id: int) -> Any:
        motif = str((request.get_json(silent=True) or {}).get("motif", "")).strip()
        if len(motif) < 5 or len(motif) > 500:
            return _erreur("Indiquez un motif d’annulation (5 à 500 caractères).", 400, "cancellation_reason_required")
        try:
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.annuler_flux(flux_id, motif)
        except ValueError as erreur:
            return _erreur(str(erreur), 404, "cashflow_not_found")
        return jsonify(ok=True, message="Flux annulé et conservé dans la piste d’audit.")

    @app.get("/api/workspace/actions")
    @_exiger_role("admin_pme")
    def api_actions_prioritaires() -> Any:
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            entreprise = depot.connexion.execute("SELECT solde_initial FROM entreprise WHERE id=1").fetchone()
            factures = depot.lister_factures()
            flux = depot.lister_flux()
            paiements = depot.lister_paiements()
        aujourd_hui = _aujourd_hui()
        parametres = selectionner_parametres(aujourd_hui, charger_parametres())
        profils = _profils_depuis_paiements(factures, paiements, parametres)
        factures_restantes = _factures_restant_a_encaisser(factures, paiements)
        scenarios = construire_scenarios(
            Decimal(entreprise["solde_initial"]), aujourd_hui, factures_restantes,
            flux, parametres, profils,
        )
        scenario = scenarios["median"]
        dates_encaissement: dict[str, date] = {}
        for jour in scenario.projection.jours:
            for mouvement in jour.flux:
                if mouvement.libelle.startswith("Encaissement facture "):
                    dates_encaissement[mouvement.libelle.removeprefix("Encaissement facture ")] = jour.date
        actions = generer_actions(
            factures_restantes, flux, parametres, aujourd_hui, scenario, dates_encaissement
        )
        return jsonify(actions=[
            {
                "type": action.type_action,
                "priorite": action.priorite,
                "impact_estime": str(action.impact_estime),
                "titre": action.titre,
                "description": action.description,
                "facture_numero": action.facture_numero,
            }
            for action in actions
        ])

    @app.get("/api/workspace/letters/<numero>")
    @_exiger_role("admin_pme")
    def api_courrier_pdf(numero: str) -> Any:
        modele = request.args.get("modele", "rappel_amiable")
        with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
            factures = {facture.numero: facture for facture in depot.lister_factures()}
            facture = factures.get(numero)
            paiements = depot.connexion.execute(
                "SELECT montant FROM paiement WHERE facture_numero=? AND id NOT IN (SELECT paiement_id FROM annulation_paiement)", (numero,)
            ).fetchall()
        if facture is None:
            return _erreur("Facture introuvable dans votre espace.", 404, "invoice_not_found")
        montant_restant = facture.montant_ttc - sum(
            (Decimal(ligne["montant"]) for ligne in paiements), Decimal(0)
        )
        if facture.statut == "payee" or montant_restant <= 0:
            return _erreur("Cette facture est réglée ; aucun courrier de relance n'est proposé.", 409, "invoice_paid")
        aujourd_hui = _aujourd_hui()
        parametres = selectionner_parametres(aujourd_hui, charger_parametres())
        echeance = echeance_legale(
            facture.date_facture, parametres, facture.delai_conventionnel_jours
        ).valeur
        retard = max(0, (aujourd_hui - echeance).days)
        mois = mois_de_retard(echeance, aujourd_hui, parametres).valeur if retard else 0
        montant_amende = amende(facture.montant_ttc, mois, parametres).valeur if retard else Decimal(0)
        try:
            texte = rendre_texte(
                modele,
                client=facture.client_nom,
                numero=facture.numero,
                montant=montant_restant,
                echeance=echeance,
                jours_retard=retard,
                amende_estimee=montant_amende,
            )
        except ValueError as erreur:
            return _erreur(str(erreur), 400, "letter_template_invalid")
        return send_file(
            BytesIO(rendre_pdf(texte)), mimetype="application/pdf", as_attachment=True,
            download_name=secure_filename(f"brouillon_{modele}_{numero}.pdf"),
            max_age=0,
        )

    @app.post("/api/workspace/imports/preview")
    @_exiger_role("admin_pme")
    def api_previsualiser_import() -> Any:
        fichier = request.files.get("fichier")
        type_import = request.form.get("type", "")
        if fichier is None or not fichier.filename:
            return _erreur("Sélectionnez un fichier à importer.", 400, "file_required")
        extension = Path(secure_filename(fichier.filename)).suffix.lower()
        if type_import not in {"factures", "paiements", "flux"}:
            return _erreur(
                "Type de données absent ou invalide. Sélectionnez Factures, Paiements ou Flux prévus, puis réessayez.",
                400,
                "import_type_invalid",
            )
        if extension not in {".csv", ".xlsx", ".xml"}:
            return _erreur("Formats acceptés : CSV, XLSX et UBL XML.", 400, "file_type_invalid")
        if extension == ".xml" and type_import != "factures":
            return _erreur("Le format UBL XML sert à importer des factures.", 400, "file_type_invalid")
        repertoire = Path(app.config["DATA_DIR"]) / "imports_temporaires"
        repertoire.mkdir(parents=True, exist_ok=True, mode=0o700)
        chemin_temporaire: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=repertoire, suffix=extension, delete=False) as temporaire:
                chemin_temporaire = Path(temporaire.name)
                fichier.save(temporaire)
            if extension == ".xml":
                lignes = [importer_ubl(chemin_temporaire)]
            else:
                importateurs = {
                    "factures": importer_factures,
                    "paiements": importer_paiements,
                    "flux": importer_flux,
                }
                lignes = importateurs[type_import](chemin_temporaire)
            enregistrements = [ligne.model_dump(mode="json") for ligne in lignes]
            if not enregistrements:
                return _erreur("Le fichier ne contient aucune ligne à importer.", 400, "import_empty")
            return jsonify(type=type_import, fichier=secure_filename(fichier.filename), nombre=len(enregistrements), enregistrements=enregistrements)
        except (BadZipFile, KeyError, OSError, ValueError, ValidationError, XMLSyntaxError, sqlite3.Error) as erreur:
            return _erreur(str(erreur), 400, "import_invalid")
        finally:
            if chemin_temporaire:
                chemin_temporaire.unlink(missing_ok=True)

    @app.post("/api/workspace/imports/confirm")
    @_exiger_role("admin_pme")
    def api_confirmer_import() -> Any:
        donnees = request.get_json(silent=True) or {}
        type_import = donnees.get("type")
        enregistrements = donnees.get("enregistrements")
        if type_import not in {"factures", "paiements", "flux"} or not isinstance(enregistrements, list) or not enregistrements or len(enregistrements) > 1000:
            return _erreur("Aperçu d'import invalide ou incomplet.", 400, "import_preview_invalid")
        try:
            modele = {"factures": FactureEntree, "paiements": PaiementEntree, "flux": FluxPrevuEntree}[type_import]
            lignes = [modele.model_validate(ligne) for ligne in enregistrements]
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.importer_lignes(type_import, lignes)
        except ValidationError as erreur:
            return _erreur(str(erreur), 400, "import_invalid")
        except (sqlite3.IntegrityError, ValueError) as erreur:
            return _erreur(str(erreur), 409, "import_conflict")
        return jsonify(importes=len(lignes), type=type_import), 201

    @app.post("/api/workspace/imports/pdf/preview")
    @_exiger_role("admin_pme")
    def api_previsualiser_pdf() -> Any:
        from app.ingestion.pdf_text import extraire_champs, extraire_texte_pdf
        from app.ingestion.ocr import extraire_texte_ocr

        fichier = request.files.get("fichier")
        if fichier is None or not fichier.filename or Path(secure_filename(fichier.filename)).suffix.lower() != ".pdf":
            return _erreur("Sélectionnez une facture au format PDF.", 400, "pdf_required")
        repertoire = Path(app.config["DATA_DIR"]) / "imports_temporaires"
        repertoire.mkdir(parents=True, exist_ok=True, mode=0o700)
        chemin_temporaire: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=repertoire, suffix=".pdf", delete=False) as temporaire:
                chemin_temporaire = Path(temporaire.name)
                fichier.save(temporaire)
            texte = extraire_texte_pdf(chemin_temporaire)
            methode = "texte intégré"
            if not texte:
                texte = extraire_texte_ocr(chemin_temporaire)
                methode = "OCR de document scanné"
            if not texte:
                return _erreur("Aucun texte lisible n’a été détecté dans ce PDF.", 422, "pdf_no_readable_text")
            extraction = extraire_champs(texte)
            champs = {
                nom: {"valeur": champ.valeur, "confiance": champ.confiance}
                for nom, champ in (
                    ("numero", extraction.numero), ("date_facture", extraction.date_facture),
                    ("client_nom", extraction.client_nom), ("client_ice", extraction.client_ice),
                    ("montant_ht", extraction.montant_ht), ("montant_tva", extraction.montant_tva),
                    ("montant_ttc", extraction.montant_ttc),
                )
            }
            return jsonify(champs=champs, confirmation_requise=True, methode=methode)
        except (PDFEncryptionError, PDFPasswordIncorrect, PDFSyntaxError, PDFTypeError, OSError, ValueError, RuntimeError) as erreur:
            return _erreur(f"Le PDF n'a pas pu être lu : {erreur}", 400, "pdf_extraction_failed")
        finally:
            if chemin_temporaire:
                chemin_temporaire.unlink(missing_ok=True)

    @app.post("/api/workspace/imports/pdf/confirm")
    @_exiger_role("admin_pme")
    def api_confirmer_pdf() -> Any:
        try:
            facture = FactureEntree.model_validate(request.get_json(silent=True) or {})
            with DepotSQLite(registre.chemin_base_tenant(g.account["tenant_id"])) as depot:
                depot.ajouter_facture(facture)
        except ValidationError as erreur:
            return _erreur(str(erreur), 400, "invoice_validation_failed")
        except sqlite3.IntegrityError:
            return _erreur("Ce numéro de facture existe déjà dans votre espace.", 409, "duplicate_invoice")
        return jsonify(facture=_json_facture(facture), confirmation_humaine=True), 201

    @app.get("/api/health")
    def health() -> Any:
        return jsonify(status="ok", application="Tadbir")

    @app.get("/")
    @app.get("/<path:chemin>")
    def spa(chemin: str = "") -> Any:
        """Sert le bundle React et gere le routage client."""
        if chemin.startswith("api/"):
            abort(404)
        index = app.config["FRONTEND_DIST"] / "index.html"
        if not index.is_file():
            return _erreur(
                "L'interface React n'est pas construite. Lancez npm run build.",
                503,
                "frontend_not_built",
            )
        reponse = send_from_directory(app.config["FRONTEND_DIST"], "index.html")
        # The HTML points to content-hashed JS/CSS files. Always fetch the latest
        # HTML after a rebuild so a browser cannot keep referencing old bundles.
        reponse.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return reponse

    return app
