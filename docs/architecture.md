# Architecture et conception - PrevVentes API

## 1. Diagramme de cas d'utilisation

```mermaid
flowchart LR
    Commercial["Responsable commercial"]
    Stock["Gestionnaire de stock"]
    Admin["Administrateur"]

    subgraph System["PrevVentes API (FastAPI + Streamlit)"]
        UC1["S'authentifier (JWT)"]
        UC2["Importer et valider un CSV de ventes"]
        UC3["Consulter catalogue et rapports CA"]
        UC4["Calculer une prevision + intervalles"]
        UC5["Comparer scenarios (7/14/30j)"]
        UC6["Exporter une prevision en CSV"]
        UC7["Consulter alertes de rupture de stock"]
        UC8["Importer instantane de stock"]
        UC9["Consulter evaluation des modeles"]
        UC10["Reentrainer les modeles"]
        UC11["Gerer roles et journal d'audit"]
    end

    Commercial --> UC1
    Commercial --> UC2
    Commercial --> UC3
    Commercial --> UC4
    Commercial --> UC5
    Commercial --> UC6
    Commercial --> UC9

    Stock --> UC1
    Stock --> UC3
    Stock --> UC4
    Stock --> UC5
    Stock --> UC7
    Stock --> UC8

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC7
    Admin --> UC8
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11
```

## 2. Architecture en couches

```mermaid
flowchart TD
    UI["Interface Web Streamlit (port 8501)<br/>Plotly, formulaires, apercu CSV, export"]
    API["Couche REST FastAPI (port 8000)<br/>Validation Pydantic, JWT/RBAC, API Key, SlowAPI, Middleware Audit"]
    SVC["Services metier<br/>ingestion.py | forecasting.py | reporting.py"]
    AI["Service IA (scikit-learn)<br/>features.py | models.py | evaluator.py | intervals.py"]
    REPO["Repositories SQLAlchemy 2.x<br/>sales_repo.py"]
    DB[("SQLite (prevventes.db)<br/>Compatible PostgreSQL")]
    ART[("Artefacts modele (.joblib)<br/>& JSON d'evaluation")]

    UI -->|"HTTP JSON / Multipart + Bearer JWT"| API
    API --> SVC
    SVC --> AI
    SVC --> REPO
    REPO --> DB
    AI --> ART
```

## 3. Modele de donnees (schema relationnel)

```mermaid
erDiagram
    USERS ||--o{ AUDIT_LOGS : trace
    IMPORT_BATCHES ||--o{ SALES : alimente
    PRODUCTS ||--o{ SALES : vendu_dans
    STORES ||--o{ SALES : realise_dans
    PRODUCTS ||--o{ STOCK_LEVELS : stocke
    STORES ||--o{ STOCK_LEVELS : detient

    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash
        string role
        bool is_active
    }
    PRODUCTS {
        int id PK
        string code UK
        string name
        string category
    }
    STORES {
        int id PK
        string name UK
    }
    SALES {
        int id PK
        date sale_date
        int product_id FK
        int store_id FK
        int quantity
        float unit_price
        float revenue
        int promotion
    }
    STOCK_LEVELS {
        int id PK
        int product_id FK
        int store_id FK
        int current_stock
        int lead_time_days
    }
    IMPORT_BATCHES {
        int id PK
        string filename
        string uploaded_by
        int rows_total
        int rows_inserted
        int rows_duplicates
        int rows_rejected
        string status
    }
    MODEL_RUNS {
        int id PK
        string model_name
        bool is_selected
        string train_start
        string test_end
        float mae
        float rmse
        float wape
        float r2
    }
    FORECASTS {
        string id PK
        string product_code
        string store_name
        string model_name
        int horizon_days
        string scenario
        float predicted_total_qty
        float predicted_total_revenue
    }
    AUDIT_LOGS {
        int id PK
        datetime timestamp
        string username
        string role
        string method
        string path
        int status_code
        float latency_ms
    }
```

## 4. Matrice des roles et permissions (RBAC)

| Operation / Endpoint | `commercial` | `stock` | `admin` |
|---|:---:|:---:|:---:|
| `GET /api/v1/health` | Public | Public | Public |
| `GET /api/v1/produits`, `/magasins` | Oui | Oui | Oui |
| `POST /api/v1/donnees/importer` | Oui | Non (403) | Oui |
| `POST /api/v1/donnees/stocks/importer` | Non (403) | Oui | Oui |
| `POST /api/v1/previsions` & `/scenarios` | Oui | Oui | Oui |
| `GET /api/v1/previsions/{id}/export` | Oui | Oui | Oui |
| `GET /api/v1/rapports/ventes` | Oui | Oui | Oui |
| `POST /api/v1/alertes/rupture` | Oui | Oui | Oui |
| `GET /api/v1/modeles/evaluation` | Oui | Oui | Oui |
| `POST /api/v1/modeles/entrainer` | Non (403) | Non (403) | Oui |
| `GET /api/v1/admin/users`, `/audit` | Non (403) | Non (403) | Oui |

## 5. Choix techniques justifies

- **FastAPI** : typage strict Pydantic v2, generation native OpenAPI / Swagger UI (`/docs`), performance Starlette/Uvicorn et gestion propre des uploads multipart.
- **SQLAlchemy 2.x + SQLite** : prototypage zero-infrastructure pour la soutenance tout en restant compatible PostgreSQL par simple changement de `DATABASE_URL`.
- **Argon2 (`argon2-cffi`) + JWT HS256** : hachage resistant au brute-force sans limitation de 72 octets, jetons signes avec expiration configurable et secret lu exclusivement depuis `.env`.
- **HistGradientBoostingRegressor (selectionne)** : comparaison honnete contre deux baselines (`naive_s7`, `moving_avg_7`), Ridge et Random Forest sur decoupage strictement chronologique sans fuite de donnees.
- **Streamlit + Plotly** : interface analytique claire permettant l'import guide, la visualisation des intervalles empiriques 80 % / 95 % et le export CSV sans ecrire de code frontend separe.
