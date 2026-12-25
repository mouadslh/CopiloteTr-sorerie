"""Migre les comptes et bases PME SQLite vers le PostgreSQL Supabase."""

from __future__ import annotations

import argparse
import os
import sqlite3
from getpass import getpass
from pathlib import Path
from typing import Any

from app.db.depot import DepotSQLite
from app.web.store import RegistreIdentite


def _tables(source: sqlite3.Connection) -> set[str]:
    return {
        str(row[0])
        for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }


def _copier_table(source: sqlite3.Connection, cible: Any, table: str) -> int:
    """Copie une table nommée dans cette liste fixe, sans modifier les lignes."""
    colonnes = [str(row[1]) for row in source.execute(f"PRAGMA table_info({table})").fetchall()]
    if not colonnes:
        return 0
    lignes = source.execute(f"SELECT {', '.join(colonnes)} FROM {table}").fetchall()
    if not lignes:
        return 0
    noms = ", ".join(colonnes)
    marqueurs = ", ".join("?" for _ in colonnes)
    for ligne in lignes:
        cible.execute(
            f"INSERT INTO {table} ({noms}) VALUES ({marqueurs})",
            tuple(ligne[colonne] for colonne in colonnes),
        )
    if "id" in colonnes:
        ids = [ligne["id"] for ligne in lignes if ligne["id"] is not None]
        try:
            maximum = max(int(identifiant) for identifiant in ids)
        except (TypeError, ValueError):
            # Les tables tenant/account utilisent des UUID texte, pas des séquences.
            return len(lignes)
        sequence = cible.execute(
            "SELECT pg_get_serial_sequence(?, 'id')",
            (f"{cible.schema}.{table}",),
        ).fetchone()[0]
        if sequence:
            cible.execute("SELECT setval(?::regclass, ?, true)", (sequence, maximum))
    return len(lignes)


def migrer(source_dir: Path, database_url: str) -> None:
    """Copie l'ancien registre et les bases des PME vers une cible vide."""
    fichier_registre = source_dir / "identites.sqlite"
    if not fichier_registre.is_file():
        raise FileNotFoundError(f"Registre SQLite introuvable : {fichier_registre}")
    registre = RegistreIdentite(source_dir, database_url)
    registre.initialiser()
    with registre.connecter() as cible:
        existants = int(cible.execute("SELECT count(*) FROM tenant").fetchone()[0])
        comptes = int(cible.execute("SELECT count(*) FROM account").fetchone()[0])
        if existants or comptes:
            raise RuntimeError("La base Supabase contient déjà des comptes. Migration arrêtée sans modification.")

    with sqlite3.connect(fichier_registre) as source:
        source.row_factory = sqlite3.Row
        tables_source = _tables(source)
        with registre.connecter() as cible:
            for table in ("tenant", "account", "password_reset", "registry_audit", "demandes_demo"):
                if table in tables_source:
                    total = _copier_table(source, cible, table)
                    print(f"Registre : {table} — {total} ligne(s)")

        tenants = [str(row[0]) for row in source.execute("SELECT id FROM tenant ORDER BY cree_le").fetchall()]

    dossier_pme = source_dir / "entreprises"
    for tenant_id in tenants:
        fichier = dossier_pme / f"{tenant_id}.sqlite"
        if not fichier.is_file():
            print(f"Ignoré : aucune base SQLite trouvée pour l’entreprise {tenant_id}.")
            continue
        with sqlite3.connect(fichier) as source:
            source.row_factory = sqlite3.Row
            with DepotSQLite(registre, tenant_id) as cible:
                disponibles = _tables(source)
                for table in (
                    "entreprise", "client", "facture", "paiement", "annulation_paiement",
                    "annulation_facture", "flux_prevu", "annulation_flux",
                    "parametre_legal", "action", "audit",
                ):
                    if table in disponibles:
                        total = _copier_table(source, cible.connexion, table)
                        print(f"Entreprise {tenant_id} : {table} — {total} ligne(s)")

    print(f"Migration terminée : {len(tenants)} entreprise(s) traitée(s).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/tadbir"), help="Dossier contenant identites.sqlite et entreprises/*.sqlite")
    args = parser.parse_args()
    dsn = os.environ.get("TADBIR_DATABASE_URL", "").strip()
    if not dsn:
        dsn = getpass("Nouvelle URI PostgreSQL Supabase (saisie masquée) : ").strip()
    if not dsn.startswith(("postgres://", "postgresql://")):
        raise SystemExit("L’URI Supabase doit commencer par postgresql://")
    migrer(args.source.expanduser().resolve(), dsn)


if __name__ == "__main__":
    main()

