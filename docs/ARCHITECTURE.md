# Architecture

```text
Navigateur React ── même origine ──> API Flask
                                      ├── identité centrale (comptes / PME)
                                      └── base SQLite privée par PME
                                                │
                  ingestion ── validation ──────┤
                  legal YAML ── payeurs ── simulation ── actions / courriers
```

Le frontend ne contient pas de secret et ne décide pas seul des droits : Flask vérifie la session et le rôle à chaque requête. Le registre central gère l'administration, tandis que les données d'exploitation sont stockées dans un fichier SQLite séparé par entreprise. Les calculs métier restent locaux et déterministes. En déploiement, servir le bundle React et l'API sous la même origine simplifie les cookies de session et la politique CSRF.

## 2026-11-29 — Tadbir, application web multi-PME

- Contexte : remplacer l'interface de démonstration par une application gérée, nommée Tadbir, où un administrateur provisionne des espaces de PME.
- Choix : React/Vite monopage, API Flask JSON, registre de comptes, mot de passe initial à usage provisoire, sessions HttpOnly, jeton CSRF et base SQLite distincte par PME.
- Limite : le premier parcours relie les écrans d'administration, clients, factures et prévisions. Les paiements, imports, validation PDF, actions et courriers restent à intégrer au frontend. Déploiement HTTPS, sauvegardes et supervision sont aussi à configurer.

## Décisions précédentes

Le moteur légal est composé de fonctions déterministes dont les paramètres sont transmis explicitement et dont les sorties incluent une trace de version. Les imports PDF ne fournissent que des candidats avec niveaux de confiance : un humain corrige et confirme avant l'insertion. L'OCR demeure optionnel. L'export XLSX est produit avec `zipfile` et XML standard, sans moteur Excel requis.

La première interface a été prototypée sous Streamlit pendant la phase 6. Elle est remplacée par le frontend React Tadbir ; la documentation de cette phase est conservée dans le journal historique.
