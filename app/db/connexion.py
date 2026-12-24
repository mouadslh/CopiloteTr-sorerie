"""Couche de connexion PostgreSQL avec compatibilité minimale SQLite locale."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql


class Ligne(dict[str, Any]):
    """Ligne PostgreSQL accessible par nom de colonne ou index comme sqlite3.Row."""

    def __getitem__(self, cle: str | int) -> Any:
        if isinstance(cle, int):
            return tuple(self.values())[cle]
        return super().__getitem__(cle)


def _fabrique_ligne(cur: Any) -> Any:
    """Construit le convertisseur de lignes attendu par psycopg 3."""
    if cur.description is None:
        return lambda valeurs: valeurs
    noms = tuple(colonne.name for colonne in cur.description)
    return lambda valeurs: Ligne(zip(noms, valeurs))


class CurseurPostgres:
    def __init__(self, curseur: Any) -> None:
        self._curseur = curseur

    def fetchone(self) -> Ligne | None:
        return self._curseur.fetchone()

    def fetchall(self) -> list[Ligne]:
        return self._curseur.fetchall()


class ConnexionPostgres:
    """Expose execute/fetch et les transactions employés par les dépôts Tadbir."""

    def __init__(self, dsn: str, schema: str = "public") -> None:
        self._connexion = psycopg.connect(dsn, row_factory=_fabrique_ligne, connect_timeout=15)
        self.schema = schema
        self._profondeur = 0
        with self._connexion.cursor() as cur:
            cur.execute(sql.SQL("SET search_path TO {}, public").format(sql.Identifier(schema)))
        self._connexion.commit()

    def execute(self, requete: str, parametres: Any = ()) -> CurseurPostgres:
        cur = self._connexion.cursor()
        requete = re.sub(r"SUM\(([A-Za-z_][A-Za-z0-9_]*)\)", r"SUM(CAST(\1 AS NUMERIC))", requete, flags=re.IGNORECASE)
        cur.execute(requete.replace("?", "%s"), parametres)
        return CurseurPostgres(cur)

    def executescript(self, script: str) -> None:
        """Exécute un schéma simple et retire les pragmas propres à SQLite."""
        script = re.sub(r"(?im)^\s*PRAGMA\s+[^;]+;?\s*$", "", script)
        script = script.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
        script = script.replace("ice NOT GLOB '*[^0-9]*'", "ice ~ '^[0-9]+$'")
        for instruction in script.split(";"):
            if instruction.strip():
                self.execute(instruction)

    def commit(self) -> None:
        self._connexion.commit()

    def close(self) -> None:
        self._connexion.close()

    def __enter__(self) -> ConnexionPostgres:
        self._profondeur += 1
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._profondeur = max(0, self._profondeur - 1)
        if self._profondeur == 0:
            if exc_type is None:
                self._connexion.commit()
            else:
                self._connexion.rollback()


def connecter(url_ou_fichier: str | Path, schema: str = "public") -> Any:
    """Choisit PostgreSQL pour une URL postgres et SQLite pour le développement local."""
    valeur = str(url_ou_fichier)
    if valeur.startswith(("postgres://", "postgresql://")):
        return ConnexionPostgres(valeur.replace("postgres://", "postgresql://", 1), schema)
    connexion = sqlite3.connect(valeur, timeout=10)
    connexion.row_factory = sqlite3.Row
    connexion.execute("PRAGMA foreign_keys = ON")
    return connexion

