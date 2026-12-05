"""Tests d'authentification, de CSRF et d'isolation des espaces Tadbir."""

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from reportlab.pdfgen import canvas

from app.web.app import create_app
from app.web.store import RegistreIdentite


@pytest.fixture
def app(tmp_path: Path) -> Any:
    """Construit une application de test avec stockage temporaire."""
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "cle-test-ne-pas-utiliser-en-production",
            "DATA_DIR": tmp_path / "tadbir",
            "SESSION_COOKIE_SECURE": False,
        }
    )


def csrf(client: Any) -> str:
    """Récupère un jeton CSRF pour le cookie de la session de test."""
    return client.get("/api/csrf").get_json()["csrf_token"]


def login(client: Any, email: str, password: str) -> Any:
    """Ouvre une session via la route API avec la protection CSRF active."""
    return client.post(
        "/api/login",
        json={"email": email, "password": password},
        headers={"X-CSRF-Token": csrf(client)},
    )


def changer_mot_de_passe(client: Any, password: str = "MotDePasse-Fort-2030") -> None:
    """Finalise un compte temporaire puis vérifie le succès."""
    resultat = client.post(
        "/api/password",
        json={"new_password": password, "confirm_password": password},
        headers={"X-CSRF-Token": csrf(client)},
    )
    assert resultat.status_code == 200


def creer_pme(client: Any, nom: str, ice: str, email: str) -> dict[str, Any]:
    """Cree un espace client depuis la session d'administration."""
    resultat = client.post(
        "/api/admin/tenants",
        json={
            "nom": nom,
            "ice": ice,
            "ville": "Casablanca",
            "nom_admin": f"Admin {nom}",
            "email_admin": email,
        },
        headers={"X-CSRF-Token": csrf(client)},
    )
    assert resultat.status_code == 201, resultat.get_json()
    return resultat.get_json()


def test_auth_csrf_roles_changement_mot_de_passe_et_isolation(app: Any) -> None:
    registre: RegistreIdentite = app.extensions["tadbir_registre"]
    registre.creer_superadmin("Admin Plateforme", "root@tadbir.test", "MotDePasse-Root-2030")
    client_admin = app.test_client()

    csrf_initial = csrf(client_admin)
    sans_csrf = client_admin.post("/api/login", json={"email": "x", "password": "y"})
    assert sans_csrf.status_code == 400
    assert login(client_admin, "root@tadbir.test", "incorrect").status_code == 401
    assert login(client_admin, "root@tadbir.test", "MotDePasse-Root-2030").status_code == 200
    assert client_admin.get("/api/me").get_json()["user"]["role"] == "superadmin"
    assert client_admin.get("/api/workspace/clients").status_code == 403

    pme_a = creer_pme(client_admin, "Atelier A", "001234567890123", "admin-a@atelier.test")
    pme_b = creer_pme(client_admin, "Atelier B", "002345678901234", "admin-b@atelier.test")
    assert "mot_de_passe_temporaire" in pme_a["acces_initial"]
    assert pme_a["entreprise"]["id"] != pme_b["entreprise"]["id"]
    assert "mot_de_passe_temporaire" not in client_admin.get("/api/admin/tenants").get_data(as_text=True)

    client_a = app.test_client()
    acces_a = pme_a["acces_initial"]
    assert login(client_a, acces_a["email"], acces_a["mot_de_passe_temporaire"]).status_code == 200
    assert client_a.get("/api/workspace/clients").status_code == 423
    assert client_a.get("/api/admin/tenants").status_code == 403
    changer_mot_de_passe(client_a)
    me_a = client_a.get("/api/me").get_json()["user"]
    assert me_a["role"] == "admin_pme"
    assert me_a["entreprise"]["nom"] == "Atelier A"

    ajout_client = client_a.post(
        "/api/workspace/clients",
        json={"nom": "Client A", "ice": "003456789012345", "secteur": "commerce"},
        headers={"X-CSRF-Token": csrf(client_a)},
    )
    assert ajout_client.status_code == 201
    facture = client_a.post(
        "/api/workspace/invoices",
        json={
            "numero": "A-001", "client_ice": "003456789012345",
            "date_facture": "2026-11-01", "montant_ht": "1000.00",
            "montant_tva": "200.00", "montant_ttc": "1200.00",
        },
        headers={"X-CSRF-Token": csrf(client_a)},
    )
    assert facture.status_code == 201, facture.get_json()

    client_b = app.test_client()
    acces_b = pme_b["acces_initial"]
    assert login(client_b, acces_b["email"], acces_b["mot_de_passe_temporaire"]).status_code == 200
    changer_mot_de_passe(client_b, "AutreMotDePasse-2030")
    assert client_b.get("/api/workspace/clients").get_json()["clients"] == []
    assert client_b.get("/api/workspace/invoices").get_json()["factures"] == []

    suspendu = client_admin.post(
        f"/api/admin/tenants/{pme_a['entreprise']['id']}/status",
        headers={"X-CSRF-Token": csrf(client_admin)},
    )
    assert suspendu.status_code == 200
    assert client_a.get("/api/workspace/overview").status_code == 403
    assert csrf_initial


def test_validation_ice_doublon_et_entetes_session(app: Any) -> None:
    registre: RegistreIdentite = app.extensions["tadbir_registre"]
    registre.creer_superadmin("Admin", "root@tadbir.test", "MotDePasse-Root-2030")
    client = app.test_client()
    assert login(client, "root@tadbir.test", "MotDePasse-Root-2030").status_code == 200
    jeton = csrf(client)
    invalide = client.post(
        "/api/admin/tenants",
        json={"nom": "PME", "ice": "123", "ville": "Rabat", "nom_admin": "N", "email_admin": "n@pme.test"},
        headers={"X-CSRF-Token": jeton},
    )
    assert invalide.status_code == 400
    assert invalide.get_json()["code"] == "validation_error"
    valide = creer_pme(client, "PME", "004567890123456", "n@pme.test")
    doublon = client.post(
        "/api/admin/tenants",
        json={"nom": "PME autre", "ice": "004567890123456", "ville": "Rabat", "nom_admin": "M", "email_admin": "m@pme.test"},
        headers={"X-CSRF-Token": csrf(client)},
    )
    assert doublon.status_code == 409
    assert valide["entreprise"]["active"] is True
    entetes = client.get("/api/me").headers
    assert entetes["X-Frame-Options"] == "DENY"
    assert "no-store" in entetes["Cache-Control"]


def test_paiements_flux_imports_recommandations_et_courrier(app: Any) -> None:
    registre: RegistreIdentite = app.extensions["tadbir_registre"]
    registre.creer_superadmin("Admin", "root@tadbir.test", "MotDePasse-Root-2030")
    admin = app.test_client()
    assert login(admin, "root@tadbir.test", "MotDePasse-Root-2030").status_code == 200
    pme = creer_pme(admin, "Atelier", "005678901234567", "pme@atelier.test")
    espace = app.test_client()
    acces = pme["acces_initial"]
    assert login(espace, acces["email"], acces["mot_de_passe_temporaire"]).status_code == 200
    changer_mot_de_passe(espace)

    headers = {"X-CSRF-Token": csrf(espace)}
    assert espace.post(
        "/api/workspace/clients",
        json={"nom": "Client Démo", "ice": "006789012345678", "secteur": "commerce"},
        headers=headers,
    ).status_code == 201
    facture = {
        "numero": "PAY-001", "client_ice": "006789012345678", "date_facture": "2020-01-01",
        "montant_ht": "1000", "montant_tva": "200", "montant_ttc": "1200",
    }
    assert espace.post("/api/workspace/invoices", json=facture, headers={"X-CSRF-Token": csrf(espace)}).status_code == 201
    paiement = {"numero_facture": "PAY-001", "date_paiement": "2026-11-29", "montant": "300"}
    assert espace.post("/api/workspace/payments", json=paiement, headers={"X-CSRF-Token": csrf(espace)}).status_code == 201
    assert espace.get("/api/workspace/invoices").get_json()["factures"][0]["statut"] == "partiellement_payee"
    apercu_partiel = espace.get("/api/workspace/overview").get_json()
    assert apercu_partiel["montant_a_encaisser"] == "900.00"
    assert apercu_partiel["scenarios"]["median"]["jours"][-1]["solde"] == "900.00"
    assert espace.put(
        "/api/workspace/opening-balance", json={"montant": "10000.00"},
        headers={"X-CSRF-Token": csrf(espace)},
    ).status_code == 200
    assert espace.get("/api/workspace/overview").get_json()["entreprise"]["solde_initial"] == "10000.00"
    trop_paye = {**paiement, "montant": "901"}
    rejet_paiement = espace.post("/api/workspace/payments", json=trop_paye, headers={"X-CSRF-Token": csrf(espace)})
    assert rejet_paiement.status_code == 400

    paiement_csv = b"numero_facture,date_paiement,montant\nPAY-001,2026-11-29,900\n"
    apercu_paiement = espace.post(
        "/api/workspace/imports/preview",
        data={"type": "paiements", "fichier": (BytesIO(paiement_csv), "paiements.csv")},
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert apercu_paiement.status_code == 200, apercu_paiement.get_json()
    import_paiement = espace.post(
        "/api/workspace/imports/confirm", json=apercu_paiement.get_json(),
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert import_paiement.status_code == 201, import_paiement.get_json()
    assert espace.get("/api/workspace/invoices").get_json()["factures"][0]["statut"] == "payee"

    facture_csv = (
        b"numero,client_nom,client_ice,secteur,date_facture,montant_ht,montant_tva,montant_ttc,"
        b"delai_conventionnel_jours,statut\nIMP-001,Client Demo,006789012345678,commerce,"
        b"2020-01-01,500,100,600,0,impayee\n"
    )
    apercu_facture = espace.post(
        "/api/workspace/imports/preview",
        data={"type": "factures", "fichier": (BytesIO(facture_csv), "factures.csv")},
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert apercu_facture.status_code == 200, apercu_facture.get_json()
    assert espace.post(
        "/api/workspace/imports/confirm", json=apercu_facture.get_json(),
        headers={"X-CSRF-Token": csrf(espace)},
    ).status_code == 201

    flux_csv = b"libelle,date_flux,montant\nLoyer,2026-12-02,-5000\n"
    apercu_flux = espace.post(
        "/api/workspace/imports/preview",
        data={"type": "flux", "fichier": (BytesIO(flux_csv), "flux.csv")},
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert apercu_flux.status_code == 200
    assert espace.post(
        "/api/workspace/imports/confirm", json=apercu_flux.get_json(),
        headers={"X-CSRF-Token": csrf(espace)},
    ).status_code == 201
    assert espace.get("/api/workspace/cashflows").get_json()["flux"][0]["libelle"] == "Loyer"

    lot_non_atomique = {
        "type": "factures",
        "enregistrements": [
            {"numero": "NE-PAS-AJOUTER", "client_nom": "Client Demo", "client_ice": "006789012345678", "secteur": "commerce", "date_facture": "2026-11-01", "montant_ht": "10", "montant_tva": "2", "montant_ttc": "12", "statut": "impayee"},
            {"numero": "PAY-001", "client_nom": "Client Demo", "client_ice": "006789012345678", "secteur": "commerce", "date_facture": "2026-11-01", "montant_ht": "10", "montant_tva": "2", "montant_ttc": "12", "statut": "impayee"},
        ],
    }
    conflit_lot = espace.post(
        "/api/workspace/imports/confirm", json=lot_non_atomique,
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert conflit_lot.status_code == 409
    numeros = {facture["numero"] for facture in espace.get("/api/workspace/invoices").get_json()["factures"]}
    assert "NE-PAS-AJOUTER" not in numeros

    chemin_ubl = Path(__file__).parents[1] / "data" / "demo" / "exemple_ubl.xml"
    with chemin_ubl.open("rb") as document_ubl:
        apercu_ubl = espace.post(
            "/api/workspace/imports/preview",
            data={"type": "factures", "fichier": (document_ubl, "exemple.xml")},
            headers={"X-CSRF-Token": csrf(espace)},
        )
    assert apercu_ubl.status_code == 200, apercu_ubl.get_json()
    assert apercu_ubl.get_json()["enregistrements"][0]["numero"] == "UBL-AT-001"
    assert espace.post(
        "/api/workspace/imports/confirm", json=apercu_ubl.get_json(),
        headers={"X-CSRF-Token": csrf(espace)},
    ).status_code == 201
    recommandations = espace.get("/api/workspace/actions")
    assert recommandations.status_code == 200
    assert recommandations.get_json()["actions"]
    courrier = espace.get("/api/workspace/letters/IMP-001?modele=rappel_amiable")
    assert courrier.status_code == 200
    assert courrier.mimetype == "application/pdf"
    assert courrier.data.startswith(b"%PDF")

    pdf_buffer = BytesIO()
    document = canvas.Canvas(pdf_buffer)
    for index, ligne in enumerate((
        "Facture N° PDF-002", "Date facture: 2020-02-01", "Client: Client Démo",
        "ICE: 006789012345678", "Total HT: 250,00", "Total TVA: 50,00", "Total TTC: 300,00",
    )):
        document.drawString(40, 790 - index * 18, ligne)
    document.save()
    pdf_buffer.seek(0)
    apercu_pdf = espace.post(
        "/api/workspace/imports/pdf/preview",
        data={"fichier": (pdf_buffer, "facture.pdf")},
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert apercu_pdf.status_code == 200, apercu_pdf.get_json()
    champs_pdf = apercu_pdf.get_json()["champs"]
    assert champs_pdf["numero"]["valeur"] == "PDF-002"
    confirme_pdf = espace.post(
        "/api/workspace/imports/pdf/confirm",
        json={
            "numero": champs_pdf["numero"]["valeur"],
            "client_nom": champs_pdf["client_nom"]["valeur"],
            "client_ice": champs_pdf["client_ice"]["valeur"],
            "date_facture": champs_pdf["date_facture"]["valeur"],
            "montant_ht": "250", "montant_tva": "50", "montant_ttc": "300",
            "secteur": "commerce", "delai_conventionnel_jours": 0, "statut": "impayee",
        },
        headers={"X-CSRF-Token": csrf(espace)},
    )
    assert confirme_pdf.status_code == 201, confirme_pdf.get_json()
