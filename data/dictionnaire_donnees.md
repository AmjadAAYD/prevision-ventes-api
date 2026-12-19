# Dictionnaire des données

Les jeux de données de démonstration sont **100 % synthétiques** (générés par `data/generate_dataset.py`, graine fixe `20261219`). Aucune donnée commerciale, personnelle ou financière réelle n'est utilisée.

## 1. `ventes_demo.csv` (historique propre sur 24 mois)

- **Période** : `2024-12-01` à `2026-11-30` (730 jours consécutifs).
- **Volume** : 6 produits x 3 magasins fictifs x 730 jours = **13 140 lignes**.
- **Modélisation synthétique** : tendance haussière légère (+8 % à +16 % sur 2 ans), saisonnalité annuelle sinusoïdale adaptée par catégorie, effet fin de semaine (vendredi-dimanche), effet début/fin de mois (paie), 8 fenêtres promotionnelles de 10 à 13 jours (remise -10 % sur le prix, hausse +28 % à +40 % des volumes) et bruit stochastique de Poisson.

| Colonne | Type | Obligatoire | Contraintes | Description |
|---|---|---|---|---|
| `date` | `YYYY-MM-DD` | Oui | Date valide, non future (hors test) | Jour de la vente |
| `produit` | `string` | Oui | 2 à 32 caractères | Code article (ex. `PRD-001`) |
| `nom_produit` | `string` | Non | Max 120 caractères | Libellé lisible du produit |
| `categorie` | `string` | Non | Défaut : `General` | Famille (`Alimentation`, `Boissons`, `Entretien`, `Hygiene`) |
| `quantite` | `integer` | Oui | `>= 0` (et `<= 100000`) | Unités vendues sur la journée |
| `prix` | `float` | Oui | `> 0` (en MAD) | Prix unitaire moyen de vente en dirhams (MAD) |
| `magasin` | `string` | Non | Défaut : `Magasin-Principal` | Point de vente fictif (`Magasin-Nord`, `Magasin-Centre`, `Magasin-Sud`) |
| `promotion` | `0 / 1` | Non | Défaut : `0` | Indicateur de promotion active ce jour |

## 2. `stocks_demo.csv` (instantané de stock pour alertes de rupture)

| Colonne | Type | Description |
|---|---|---|
| `produit` | `string` | Code article |
| `nom_produit` | `string` | Libellé produit |
| `magasin` | `string` | Point de vente |
| `stock_actuel` | `integer` | Quantité fictive disponible en rayon/réserve |
| `delai_reappro_jours` | `integer` | Délai fournisseur estimé en jours (5 ou 7) |

## 3. Jeux de test de validation et de limite

- **`ventes_invalide.csv`** (12 lignes) : inclut volontairement une date invalide (`2026-13-45`), une quantité négative (`-8`), un prix non numérique (`abc`), un code produit vide, un prix négatif (`-15.5`), une ligne dupliquée et une date vide. Permet de démontrer le rejet explicite côté serveur.
- **`ventes_court.csv`** (10 lignes) : historique insuffisant (< 28 jours) pour illustrer le garde-fou `INSUFFICIENT_DATA` lors d'une demande de prévision.

## Limites connues des données synthétiques

Les résultats de prévision reflètent un comportement simulé stationnaire autour d'une tendance et de saisons régulières. Sur des ventes réelles, des ruptures d'approvisionnement, jours fériés mobiles (ex. Ramadan, Aïd), lancements concurrents ou événements macroéconomiques augmentent fortement l'erreur hors échantillon.
