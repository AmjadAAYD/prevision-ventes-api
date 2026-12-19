# Guide utilisateur et script de demonstration (10 min)

## 1. Installation rapide (Windows PowerShell / VS Code)

```powershell
# 1. Creer et activer l'environnement virtuel
uv venv .venv --python 3.12
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt

# 2. Generer .env (secrets aleatoires), importer ventes_demo.csv et entrainer les modeles
python scripts/init_demo.py

# 3. Demarrer FastAPI (8000) et Streamlit (8501)
powershell -ExecutionPolicy Bypass -File scripts/start_demo.ps1
```

Les mots de passe locaux generes pour les comptes de demonstration (`admin`, `commercial`, `stock`) sont stockes uniquement dans votre fichier `.env` local (ignore par Git).

Pour arreter proprement les deux services :

```powershell
powershell -ExecutionPolicy Bypass -File scripts/stop_demo.ps1
```

Vous pouvez aussi utiliser `F5` dans VS Code grace a la configuration composee **PrevVentes (API + Streamlit)** (`.vscode/launch.json`) et aux taches `.vscode/tasks.json`.

## 2. Verification rapide avant la soutenance

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts/benchmark.py
```

## 3. Plan de passage chronometre (10 minutes au total)

| Minute | Phase | Action concrete |
|---|---|---|
| 0:00 - 0:45 | Introduction | Probleme metier, objectif et stack FastAPI / scikit-learn / Streamlit |
| 0:45 - 2:00 | Architecture & Securite | Schema en couches, enveloppe JSON Annexe A.2, Argon2 + JWT + RBAC + audit sans secrets |
| 2:00 - 3:30 | Demarche ML | Donnees synthetiques 24 mois, decoupage chronologique 90j sans fuite, comparaison 5 modeles (HistGB vs baselines) |
| 3:30 - 5:00 | Demo VS Code #1 (Code + Swagger) | Ouvrir `backend/app/main.py` et `http://127.0.0.1:8000/docs`, montrer `/api/v1/health` et `/api/v1/auth/login` |
| 5:00 - 7:30 | Demo VS Code #2 (Streamlit) | Connexion, tableau de bord CA, import de `ventes_invalide.csv` (rejets explicites), prevision 30j avec bandes 80%/95% + comparaison scenarios + export CSV |
| 7:30 - 8:45 | Extension & Admin | Onglet Alertes de rupture de stock, page Evaluation des modeles, journal d'audit admin |
| 8:45 - 10:00 | Tests, limites & conclusion | Lancer `pytest` (22 tests), rappeler les limites (donnees synthetiques, intervalles indicatifs) et conclure |
