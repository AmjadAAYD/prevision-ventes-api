# Contrat d'API REST - PrevVentes API (v1)

Toutes les reponses JSON suivent l'enveloppe uniforme recommandee par l'Annexe A.2.

- **Reponse de succes** :
```json
{
  "success": true,
  "data": { "...": "..." },
  "message": "Operation reussie"
}
```

- **Reponse d'erreur** :
```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_DATA",
    "message": "Historique insuffisant (10 jours disponibles, minimum 28 requis).",
    "details": []
  }
}
```

## Liste des endpoints

| Methode | Route | Auth / Roles | Quota | Description |
|---|---|---|---|---|
| `GET` | `/api/v1/health` | Public | - | Etat de l'API, nombre de lignes SQLite, modele actif |
| `POST` | `/api/v1/auth/register` | Public | `20/min` | Creation de compte (`commercial` ou `stock` uniquement) |
| `POST` | `/api/v1/auth/login` | Public | `20/min` | Authentification et emission d'un jeton JWT Bearer |
| `GET` | `/api/v1/auth/me` | Authentifie | - | Profil de l'utilisateur courant |
| `POST` | `/api/v1/donnees/importer` | `commercial`, `admin` | `10/min` | Import et validation stricte d'un CSV de ventes |
| `POST` | `/api/v1/donnees/stocks/importer` | `stock`, `admin` | `10/min` | Mise a jour de l'instantane CSV de stocks |
| `GET` | `/api/v1/donnees/imports` | Tous roles | - | Historique des lots d'import et anomalies |
| `GET` | `/api/v1/produits` | Tous roles | - | Catalogue produits (filtres `categorie`, `magasin`) |
| `GET` | `/api/v1/magasins` | Tous roles | - | Liste des magasins et agregats |
| `POST` | `/api/v1/previsions` | Tous roles | `30/min` | Calcul et persistance d'une prevision (horizon 1-90 j) |
| `POST` | `/api/v1/previsions/scenarios` | Tous roles | `30/min` | Comparaison conservateur (-10%), central, optimiste (+12%) |
| `GET` | `/api/v1/previsions` | Tous roles | - | Historique des previsions enregistrees |
| `GET` | `/api/v1/previsions/{id}` | Tous roles | - | Detail d'une prevision et ses points journaliers |
| `GET` | `/api/v1/previsions/{id}/export` | Tous roles | - | Telechargement CSV de la prevision |
| `GET` | `/api/v1/modeles/evaluation` | Tous roles | - | Metriques chronologiques MAE, RMSE, WAPE, R2 |
| `POST` | `/api/v1/modeles/entrainer` | `admin` | `6/min` | Reentrainement et selection du meilleur modele |
| `GET` | `/api/v1/rapports/ventes` | Tous roles | - | Agregats mensuels, par produit, magasin et categorie |
| `POST` | `/api/v1/alertes/rupture` | Tous roles | - | Extension: detection des risques de rupture de stock |
| `GET` | `/api/v1/admin/users` | `admin` | - | Liste des utilisateurs |
| `PATCH` | `/api/v1/admin/users/{id}/role` | `admin` | - | Changement de role utilisateur |
| `GET` | `/api/v1/admin/audit` | `admin` | - | Consultation du journal d'audit (sans secrets) |

## Codes HTTP geres

- `200 OK` : consultation ou calcul reussi.
- `201 Created` : ressource creee (compte, import insere, prevision enregistree).
- `400 Bad Request` : type de fichier invalide ou encodage incorrect.
- `401 Unauthorized` : jeton JWT absent/invalide/expire ou cle API erronee.
- `403 Forbidden` : role insuffisant pour l'operation demandee.
- `404 Not Found` : prevision, utilisateur ou couple produit/magasin inexistant.
- `409 Conflict` : nom d'utilisateur ou adresse e-mail deja existant.
- `413 Payload Too Large` : fichier CSV depassant `MAX_UPLOAD_MB`.
- `422 Unprocessable Entity` : colonnes manquantes, validation Pydantic, horizon interdit, periode inversee ou historique insuffisant (< 28 jours).
- `429 Too Many Requests` : limite de debit SlowAPI depassee.
- `500 Internal Server Error` : erreur interne capturee sans divulgation de trace.
- `503 Service Unavailable` : modele non entraine ou configuration JWT absente.

La specification OpenAPI complete exportee automatiquement se trouve dans [`docs/openapi.json`](./openapi.json) et de facon interactive sur `http://127.0.0.1:8000/docs`.
