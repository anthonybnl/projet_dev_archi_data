# Indicateur Gold — Score Environnemental

## Objectif

Calculer un **score environnemental** par IRIS parisien (maille infra-communale), reflétant la qualité de l'environnement urbain à travers quatre composantes : arbres, espaces verts, îlots de fraîcheur et points de tri sélectif.

---

## Sources de données

| Composante | Table silver | Source Open Data | Métrique agrégée |
|---|---|---|---|
| Arbres | `silver.arbres` | [Les arbres – Paris Open Data](https://opendata.paris.fr/explore/dataset/les-arbres/information) | Nombre d'arbres par IRIS |
| Espaces verts | `silver.espaces_verts` | [Espaces verts – Paris Open Data](https://opendata.paris.fr/explore/dataset/espaces_verts/information) | Superficie cumulée (m²) par IRIS |
| Îlots de fraîcheur | `silver.ilots_fraicheur` | [Îlots de fraîcheur – Paris Open Data](https://opendata.paris.fr/explore/dataset/ilots-de-fraicheur-equipements-activites/information) | Nombre d'îlots distincts par IRIS |
| Tri'Lib | `silver.trilib` | [Stations Tri'Lib – Paris Open Data](https://opendata.paris.fr/explore/dataset/dechets-menagers-points-dapport-volontaire-stations-trilib/information) | Nombre de stations par IRIS |

---

## Périmètre géographique

- **Maille** : IRIS (Ilots Regroupés pour l'Information Statistique)
- **Filtre** : uniquement les IRIS parisiens (`code_iris` dont le code commune commence par `751`)
- **Référentiel** : fichier `data/raw/map/iris.geojson`
- L'arrondissement est déduit des 2 caractères en positions 4-5 du `code_iris`.

---

## Étapes du calcul

### 1. Agrégation depuis les tables silver

Pour chaque IRIS, on calcule :

| Variable | Requête SQL |
|---|---|
| `nb_arbres` | `COUNT(*)` sur `silver.arbres` groupé par `code_iris` |
| `superficie_ev` | `SUM(superficie)` sur `silver.espaces_verts` groupé par `code_iris` |
| `nb_ilots` | `COUNT(DISTINCT id)` sur `silver.ilots_fraicheur` groupé par `code_iris` |
| `nb_trilib` | `COUNT(*)` sur `silver.trilib` groupé par `code_iris` |

Les IRIS absents d'une table reçoivent la valeur **0** (jointure LEFT + fillna).

### 2. Normalisation par rang percentile

Chaque indicateur brut est transformé en **rang percentile** (entre 0 et 1) via la méthode `rank(method='average', pct=True)` de pandas :

$$
\text{rang}_k(i) = \frac{\text{rang moyen de l'IRIS } i \text{ pour l'indicateur } k}{N}
$$

où $N$ est le nombre total d'IRIS.

Cela produit quatre colonnes normalisées :

| Rang | Indicateur source |
|---|---|
| `rang_arbres` | `nb_arbres` |
| `rang_ev` | `superficie_ev` |
| `rang_ilots` | `nb_ilots` |
| `rang_trilib` | `nb_trilib` |

> **Note** : cette approche par rang est robuste aux valeurs extrêmes (outliers) et ne nécessite pas de bornes min/max arbitraires.

### 3. Score final pondéré

Le score environnemental de chaque IRIS est la somme pondérée des rangs :

$$
\text{ScoreEnv}_i = 0.30 \times \text{rang\_arbres}_i + 0.40 \times \text{rang\_ev}_i + 0.20 \times \text{rang\_ilots}_i + 0.10 \times \text{rang\_trilib}_i
$$

| Composante | Poids |
|---|---|
| Arbres | **0.30** |
| Espaces verts | **0.40** |
| Îlots de fraîcheur | **0.20** |
| Tri'Lib | **0.10** |

Le score est arrondi à **4 décimales**.

---

## Résultat

Le score est inséré (upsert) dans la table :

```
gold.score_environnemental (code_iris TEXT PK, arrondissement INT, score FLOAT)
```

- **Plage** : théoriquement entre 0 et 1 (0 = IRIS le moins bien classé sur toutes les composantes, 1 = le mieux classé).
- **Interprétation** : plus le score est élevé, meilleure est la qualité environnementale de l'IRIS.

---

## Schéma du pipeline

```
iris.geojson ─────────────────────┐
                                  ▼
                          charger_iris_ref()
                                  │
                                  ▼
silver.arbres ──────┐     ┌── df_iris (code_iris, arrondissement)
silver.espaces_verts┤     │
silver.ilots_fraicheur┤   │
silver.trilib ──────┘     │
        │                 │
        ▼                 ▼
    agreger()      normaliser_et_scorer()
        │                 │
        └────► merge ◄────┘
                 │
                 ▼
          rang percentile
                 │
                 ▼
          score pondéré
                 │
                 ▼
         upsert_gold()
                 │
                 ▼
    gold.score_environnemental
```

---

## Fichier source

Pipeline Python : `pipeline/gold/environnement.py`
