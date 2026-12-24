"""Registre d'identite central et bases isolees par entreprise."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from werkzeug.security import check_password_hash, generate_password_hash
from app.db.connexion import connecter

IDENTITY_SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS tenant (
    id TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    ice TEXT NOT NULL UNIQUE CHECK(length(ice)=15 AND ice NOT GLOB '*[^0-9]*'),
    ville TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    cree_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS account (
    id TEXT PRIMARY KEY,
    tenant_id TEXT REFERENCES tenant(id),
    email TEXT NOT NULL UNIQUE,
    nom_complet TEXT NOT NULL,
    mot_de_passe_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('superadmin','admin_pme')),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    doit_changer_mot_de_passe INTEGER NOT NULL DEFAULT 0 CHECK(doit_changer_mot_de_passe IN (0,1)),
    echecs_connexion INTEGER NOT NULL DEFAULT 0,
    verrouille_jusqua TEXT,
    derniere_connexion TEXT,
    cree_le TEXT NOT NULL,
    CHECK((role='superadmin' AND tenant_id IS NULL) OR (role='admin_pme' AND tenant_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_account_tenant ON account(tenant_id);
CREATE TABLE IF NOT EXISTS password_reset (
    token_hash TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES account(id) ON DELETE CASCADE,
    expire_le TEXT NOT NULL,
    utilise_le TEXT
);
CREATE TABLE IF NOT EXISTS registry_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acteur_id TEXT,
    action TEXT NOT NULL,
    cible_id TEXT,
    details TEXT NOT NULL DEFAULT '{}',
    cree_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS demandes_demo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    email TEXT NOT NULL,
    entreprise TEXT NOT NULL,
    telephone TEXT NOT NULL DEFAULT '',
    offre TEXT NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    cree_le TEXT NOT NULL
);
"""

TENANT_SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS entreprise (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    ville TEXT NOT NULL,
    date_reference TEXT NOT NULL,
    solde_initial TEXT NOT NULL
);
"""


def _maintenant() -> str:
    """Retourne une date UTC stable au format ISO."""
    return datetime.now(UTC).isoformat(timespec="seconds")


class RegistreIdentite:
    """Stocke comptes, entreprises clientes et chemins de bases isolees."""

    def __init__(self, dossier: str | Path, database_url: str | None = None) -> None:
        self.dossier = Path(dossier).expanduser().resolve()
        self.bases_entreprises = self.dossier / "entreprises"
        self.dossier.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.database_url = database_url or ""
        self.postgres = self.database_url.startswith(("postgres://", "postgresql://"))
        if not self.postgres:
            self.bases_entreprises.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.bases_entreprises.chmod(0o700)
        self.chemin = self.dossier / "identites.sqlite"

    def connecter(self, schema: str = "public") -> Any:
        """Ouvre une connexion courte au registre."""
        return connecter(self.database_url if self.postgres else self.chemin, schema)

    def initialiser(self) -> None:
        """Cree le registre et restreint les permissions du fichier."""
        with self.connecter() as connexion:
            connexion.executescript(IDENTITY_SCHEMA)
        if not self.postgres:
            self.chemin.chmod(0o600)

    def nombre_superadmins(self) -> int:
        """Compte les administrateurs de plateforme actifs."""
        with self.connecter() as connexion:
            return int(
                connexion.execute(
                    "SELECT count(*) FROM account WHERE role='superadmin'"
                ).fetchone()[0]
            )

    def creer_superadmin(self, nom: str, email: str, mot_de_passe: str) -> str:
        """Cree un premier compte administrateur, uniquement sans tenant."""
        identifiant = str(uuid4())
        with self.connecter() as connexion:
            if connexion.execute(
                "SELECT 1 FROM account WHERE role='superadmin' LIMIT 1"
            ).fetchone():
                raise ValueError("Un administrateur de plateforme existe déjà.")
            connexion.execute(
                """INSERT INTO account(id, tenant_id, email, nom_complet, mot_de_passe_hash,
                   role, cree_le) VALUES (?, NULL, ?, ?, ?, 'superadmin', ?)""",
                (identifiant, email.casefold().strip(), nom.strip(), generate_password_hash(mot_de_passe, method="scrypt"), _maintenant()),
            )
            self._audit(connexion, identifiant, "creation_superadmin", identifiant, {})
        return identifiant

    def creer_entreprise_et_admin(
        self,
        *,
        nom: str,
        ice: str,
        ville: str,
        nom_admin: str,
        email_admin: str,
        mot_de_passe_temporaire: str,
        acteur_id: str,
    ) -> str:
        """Cree une PME, son premier compte et une base de donnees privee."""
        tenant_id = str(uuid4())
        compte_id = str(uuid4())
        schema_tenant = self.schema_tenant(tenant_id)
        base_tenant = self.chemin_base_tenant(tenant_id) if not self.postgres else None
        maintenant = _maintenant()
        try:
            if self.postgres:
                with self.connecter() as connexion:
                    connexion.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema_tenant}"')
                entreprise_db = self.connecter(schema_tenant)
            else:
                assert base_tenant is not None
                base_tenant.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                entreprise_db = connecter(base_tenant)
            with entreprise_db:
                entreprise_db.executescript(TENANT_SCHEMA)
                with (Path(__file__).parents[1] / "db" / "schema.sql").open(encoding="utf-8") as schema:
                    entreprise_db.executescript(schema.read())
                entreprise_db.execute(
                    "INSERT INTO entreprise(id, nom, ville, date_reference, solde_initial) VALUES (1, ?, ?, ?, '0.00')",
                    (nom.strip(), ville.strip(), datetime.now(UTC).date().isoformat()),
                )
            if base_tenant is not None:
                base_tenant.chmod(0o600)
            with self.connecter() as connexion:
                connexion.execute(
                    "INSERT INTO tenant(id, nom, ice, ville, cree_le) VALUES (?, ?, ?, ?, ?)",
                    (tenant_id, nom.strip(), ice, ville.strip(), maintenant),
                )
                connexion.execute(
                    """INSERT INTO account(id, tenant_id, email, nom_complet, mot_de_passe_hash,
                       role, doit_changer_mot_de_passe, cree_le)
                       VALUES (?, ?, ?, ?, ?, 'admin_pme', 1, ?)""",
                    (
                        compte_id,
                        tenant_id,
                        email_admin.casefold().strip(),
                        nom_admin.strip(),
                        generate_password_hash(mot_de_passe_temporaire, method="scrypt"),
                        maintenant,
                    ),
                )
                self._audit(
                    connexion,
                    acteur_id,
                    "creation_entreprise",
                    tenant_id,
                    {"nom": nom.strip(), "ice": ice, "compte_admin": email_admin.casefold()},
                )
        except Exception:
            if base_tenant is not None:
                base_tenant.unlink(missing_ok=True)
            raise
        return tenant_id

    def chemin_base_tenant(self, tenant_id: str) -> Path:
        """Resout un identifiant UUID vers son fichier, sans chemin arbitraire."""
        identifiant = str(UUID(tenant_id))
        chemin = (self.bases_entreprises / f"{identifiant}.sqlite").resolve()
        if chemin.parent != self.bases_entreprises.resolve():
            raise ValueError("Identifiant d'entreprise invalide.")
        return chemin

    @staticmethod
    def schema_tenant(tenant_id: str) -> str:
        """Construit un nom de schéma sûr à partir d'un UUID validé."""
        identifiant = UUID(tenant_id).hex
        return f"tadbir_{identifiant}"

    def obtenir_compte(self, identifiant: str) -> dict[str, Any] | None:
        """Retourne un compte par son identifiant interne."""
        with self.connecter() as connexion:
            ligne = connexion.execute(
                "SELECT * FROM account WHERE id=?", (identifiant,)
            ).fetchone()
            return dict(ligne) if ligne else None

    def obtenir_compte_email(self, email: str) -> dict[str, Any] | None:
        """Recherche un compte par adresse normalisee."""
        with self.connecter() as connexion:
            ligne = connexion.execute(
                "SELECT * FROM account WHERE email=?", (email.casefold().strip(),)
            ).fetchone()
            return dict(ligne) if ligne else None

    def connexion_reussie(self, compte_id: str) -> None:
        """Reinitialise les echecs et date la connexion reussie."""
        with self.connecter() as connexion:
            connexion.execute(
                """UPDATE account SET echecs_connexion=0, verrouille_jusqua=NULL,
                   derniere_connexion=? WHERE id=?""",
                (_maintenant(), compte_id),
            )

    def connexion_echouee(self, compte_id: str) -> None:
        """Compte les echecs et applique un verrouillage temporaire."""
        maintenant = datetime.now(UTC)
        with self.connecter() as connexion:
            ligne = connexion.execute(
                "SELECT echecs_connexion FROM account WHERE id=?", (compte_id,)
            ).fetchone()
            if ligne is None:
                return
            echecs = int(ligne["echecs_connexion"]) + 1
            verrou = (
                (maintenant + timedelta(minutes=15)).isoformat(timespec="seconds")
                if echecs >= 5
                else None
            )
            connexion.execute(
                "UPDATE account SET echecs_connexion=?, verrouille_jusqua=? WHERE id=?",
                (echecs, verrou, compte_id),
            )

    def changer_mot_de_passe(self, compte_id: str, mot_de_passe: str) -> None:
        """Remplace le mot de passe et retire l'obligation de changement."""
        with self.connecter() as connexion:
            connexion.execute(
                """UPDATE account SET mot_de_passe_hash=?, doit_changer_mot_de_passe=0,
                   echecs_connexion=0, verrouille_jusqua=NULL WHERE id=?""",
                (generate_password_hash(mot_de_passe, method="scrypt"), compte_id),
            )

    def creer_jeton_reinitialisation(self, compte_id: str, empreinte: str, expiration: str) -> None:
        """Enregistre uniquement l'empreinte d'un jeton temporaire."""
        with self.connecter() as connexion:
            connexion.execute("DELETE FROM password_reset WHERE expire_le < ? OR utilise_le IS NOT NULL", (_maintenant(),))
            connexion.execute("INSERT INTO password_reset(token_hash, account_id, expire_le) VALUES (?, ?, ?)", (empreinte, compte_id, expiration))

    def consommer_jeton_reinitialisation(self, empreinte: str) -> str | None:
        """Consomme atomiquement un jeton encore valide et renvoie le compte associé."""
        maintenant = _maintenant()
        with self.connecter() as connexion:
            with connexion:
                ligne = connexion.execute(
                    "SELECT account_id FROM password_reset WHERE token_hash=? AND expire_le>? AND utilise_le IS NULL",
                    (empreinte, maintenant),
                ).fetchone()
                if ligne is None:
                    return None
                connexion.execute("UPDATE password_reset SET utilise_le=? WHERE token_hash=?", (maintenant, empreinte))
                return str(ligne["account_id"])

    def lister_entreprises(self) -> list[dict[str, Any]]:
        """Retourne le registre des PME, sans informations de connexion."""
        with self.connecter() as connexion:
            lignes = connexion.execute(
                """SELECT t.*, a.email AS email_admin FROM tenant t
                   LEFT JOIN account a ON a.tenant_id=t.id AND a.role='admin_pme'
                   ORDER BY t.cree_le DESC"""
            ).fetchall()
            entreprises = [dict(ligne) for ligne in lignes]
            for entreprise in entreprises:
                entreprise["active"] = bool(entreprise["active"])
            return entreprises

    def obtenir_entreprise(self, tenant_id: str) -> dict[str, Any] | None:
        """Retourne le statut d'un tenant du registre."""
        with self.connecter() as connexion:
            ligne = connexion.execute(
                "SELECT * FROM tenant WHERE id=?", (tenant_id,)
            ).fetchone()
            if ligne is None:
                return None
            entreprise = dict(ligne)
            entreprise["active"] = bool(entreprise["active"])
            return entreprise

    def definir_entreprise_active(
        self, tenant_id: str, active: bool, acteur_id: str
    ) -> None:
        """Suspend ou reactive une PME et journalise la decision."""
        with self.connecter() as connexion:
            connexion.execute(
                "UPDATE tenant SET active=? WHERE id=?", (int(active), tenant_id)
            )
            self._audit(
                connexion,
                acteur_id,
                "activation_entreprise" if active else "suspension_entreprise",
                tenant_id,
                {"active": active},
            )

    def enregistrer_demande_demo(
        self, *, nom: str, email: str, entreprise: str, telephone: str,
        offre: str, message: str, cree_le: str,
    ) -> None:
        """Enregistre une demande de démonstration dans le registre central."""
        with self.connecter() as connexion:
            connexion.execute(
                "INSERT INTO demandes_demo(nom,email,entreprise,telephone,offre,message,cree_le) VALUES (?,?,?,?,?,?,?)",
                (nom, email, entreprise, telephone, offre, message, cree_le),
            )

    @staticmethod
    def _audit(
        connexion: Any,
        acteur_id: str | None,
        action: str,
        cible_id: str | None,
        details: dict[str, Any],
    ) -> None:
        """Enregistre une action de gestion sans secret d'authentification."""
        connexion.execute(
            """INSERT INTO registry_audit(acteur_id, action, cible_id, details, cree_le)
               VALUES (?, ?, ?, ?, ?)""",
            (acteur_id, action, cible_id, json.dumps(details, ensure_ascii=False), _maintenant()),
        )


def verifier_mot_de_passe(mot_de_passe: str, empreinte: str) -> bool:
    """Compare un mot de passe au hash scrypt stocke."""
    return check_password_hash(empreinte, mot_de_passe)
