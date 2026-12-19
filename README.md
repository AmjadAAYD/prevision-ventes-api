# PrevVentes API - Prevision intelligente des ventes commerciales

Application de bout en bout pour le **Mini-Projet 04** du module **Developpement d'applications intelligentes** (5IIR - IADATA1, EMSI Rabat, Pr. Yassine Rhazali, 2026-2027), realisee par **Amjad AAYD**.

L'application expose une API REST **FastAPI** securisee (JWT HS256, hachage Argon2, controle RBAC, quotas SlowAPI, journal d'audit sans secrets), un moteur de prevision **scikit-learn** evalue sur decoupage strictement chronologique et une interface interactive **Streamlit + Plotly**.

## Fonctionnalites principales

- **Import et validation CSV stricte** (`POST /api/v1/donnees/importer`) : verification extension, encodage, taille, colonnes obligatoires (`date`, `produit`, `quantite`, `prix`), dates invalides, valeurs negatives, deduplication intra-fichier et base de donnees.
- **Previsions journalieres multi-horizon (1 a 90 jours)** (`POST /api/v1/previsions`) : previsons recursives causales avec **intervalles empiriques 80 % et 95 %**, garde-fou d'historique insuffisant (`< 28 jours`), historique persiste en SQLite et export CSV.
- **Comparaison de scenarios** (`POST /api/v1/previsions/scenarios`) : `conservateur` (-10 %), `central`, `optimiste` (+12 %) et simulation de promotion active sur 7, 14 et 30 jours.
- **Extension metier : alertes de rupture de stock** (`POST /api/v1/alertes/rupture`) : croisement de la demande prevue avec un instantane de stock (`critique`, `attention`, `ok`), calcul des jours de couverture, date estimee de rupture et commande suggeree.
- **Evaluation chronologique sans fuite de donnees** (`GET /api/v1/modeles/evaluation`) : comparaison de 2 baselines (`naive_s7`, `moving_avg_7`) et 3 modeles ML (`Ridge`, `RandomForestRegressor`, `HistGradientBoostingRegressor`) sur MAE, RMSE, WAPE et R2.
- **Securite & audit** : comptes `commercial`, `stock` et `admin`, mots de passe haches Argon2, secrets uniquement dans `.env` (non versionne), limitation de debit (`429`) et journal d'audit structure sans jetons ni mots de passe.

## Structure du projet

```text
prevision-ventes-api/
├── backend/
│   ├── app/             # FastAPI, securite, limiter, audit, services, routers
│   ├── ai/              # Features causales, modeles, evaluation, intervalles
│   ├── schemas/         # Schemas Pydantic v2
│   ├── repositories/    # Acces SQLAlchemy 2.x (SQLite / PostgreSQL)
│   └── tests/           # Suite pytest (unitaire, integration, securite, perf)
├── frontend/            # Client HTTP et interface Streamlit multi-pages
├── data/                # Generateur et CSV 100 % synthetiques + dictionnaire
├── scripts/             # init_demo.py, start/stop_demo.ps1, benchmark.py
├── docs/                # Architecture, contrat API, openapi.json, rapport, slides
├── .vscode/             # Configurations debug et taches VS Code
├── .env.example         # Noms de variables uniquement (aucun secret)
└── requirements.txt
```

## Demarrage rapide (Windows PowerShell)

```powershell
# 1. Environnement virtuel (Python 3.12)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Generer .env local, importer ventes_demo.csv et entrainer les modeles
python scripts/init_demo.py

# 3. Lancer FastAPI (:8000) et Streamlit (:8501)
powershell -ExecutionPolicy Bypass -File scripts/start_demo.ps1
```

Acces locaux :
- Documentation Swagger / OpenAPI : `http://127.0.0.1:8000/docs`
- Verification de sante : `http://127.0.0.1:8000/api/v1/health`
- Interface Streamlit : `http://127.0.0.1:8501`

Les mots de passe des comptes locaux (`admin`, `commercial`, `stock`) sont generes aleatoirement lors de `scripts/init_demo.py` et stockes uniquement dans votre `.env` local (ignore par Git).

Arret propre :
```powershell
powershell -ExecutionPolicy Bypass -File scripts/stop_demo.ps1
```

## Verification et tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts/benchmark.py
```

## Donnees et limites

- Toutes les donnees de `data/` sont **100 % synthetiques** (6 produits fictifs x 3 magasins fictifs sur 730 jours, `2024-12-01` a `2026-11-30`, montants en MAD). Aucune donnee commerciale ou personnelle reelle n'est utilisee.
- Les previsions et intervalles 80 % / 95 % sont **indicatifs** et ne remplacent pas la validation metier en cas d'evenement exceptionnel, rupture fournisseur ou jour ferie mobile.
- Voir [`docs/architecture.md`](./docs/architecture.md), [`docs/api_contract.md`](./docs/api_contract.md), [`docs/guide_utilisateur.md`](./docs/guide_utilisateur.md) et [`data/dictionnaire_donnees.md`](./data/dictionnaire_donnees.md).
