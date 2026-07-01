# Indicateur Gold — Score Réseau

## Objectif

Calculer un **score de connectivité réseau** par IRIS parisien, reflétant la qualité de l'infrastructure numérique à travers trois piliers : couverture mobile, qualité de service (QoS) et déploiement fibre optique.

---

## Sources de données

| Composante | Table silver | Source | Métrique agrégée |
|---|---|---|---|
| Mobile (4G/5G) | `silver.reseau_mobile` | ARCEP — couverture `.gpkg` + fichier antennes | Taux de couverture 4G/5G, niveau de signal, densité d'antennes par IRIS et opérateur |
| Qualité de service | `silver.reseau_qualite` | ARCEP — mesures QoS habitations | Débit DL médian, fiabilité par IRIS et opérateur |
| Fibre optique | `silver.reseau_fibre` | ARCEP — fichier immeubles fibre (CSV) | Taux de déploiement, taux de PM actifs par IRIS |

### Opérateurs suivis

| Code ARCEP | Opérateur |
|---|---|
| `BOUY` | Bouygues |
| `FREE` | Free |
| `OF` | Orange |
| `SFR0` | SFR |

---

## Périmètre géographique

- **Maille** : IRIS (Ilots Regroupés pour l'Information Statistique)
- **Filtre** : département 75 (Paris)
- **Référentiel** : fichier `data/raw/map/iris.geojson`
- **Projection** : EPSG:2154 (Lambert-93) pour les calculs spatiaux
- L'arrondissement est déduit du code commune INSEE (`insee_com - 75100`).

---

## Architecture du score

```text
Score_final (100%)
├── Score_Mobile (45%)
│   ├── Couverture 4G (10%)
│   ├── Couverture 5G (25%)
│   ├── Niveau de couverture (25%)
│   └── Densité antennes/km² (40%)
├── Score_Qualité (35%)
│   ├── Débit DL médian (50%)
│   └── Fiabilité (50%)
└── Score_Fibre (20%)
    ├── Taux déploiement (60%)
    └── Taux PM actif (40%)
```

---

## Étapes du calcul

### 1. Score Mobile (`silver.reseau_mobile`)

Pour chaque couple (IRIS, opérateur) :

1. **Couverture 4G/5G** : overlay spatial entre les polygones de couverture ARCEP et les contours IRIS → pourcentage de surface couverte (0–100 %).
2. **Niveau de couverture** : score basé sur le niveau ARCEP (`TBC` = 100, `BC` = 60, `CL` = 30).
3. **Densité d'antennes** : nombre d'antennes dans l'IRIS / surface en km².

$$
S_{\text{Mobile}} = 0.10 \times C_{4G} + 0.25 \times C_{5G} + 0.25 \times N_{\text{couv}} + 0.40 \times D_{\text{ant}}
$$

Au niveau gold, on retient le **meilleur opérateur** (max `score_mobile`) pour chaque IRIS.

---

### 2. Score Qualité (`silver.reseau_qualite`)

Pour chaque couple (IRIS, opérateur), à partir des mesures QoS ARCEP :

1. **Score débit** : débit descendant médian normalisé par un plafond de référence (100 Mbps = score 100).

$$
\text{score\_debit} = \min\!\left(100,\; \frac{\text{débit\_DL\_médian}}{100\,\text{Mbps}} \times 100\right)
$$

2. **Score fiabilité** : taux de réussite des tests × 100.

$$
\text{score\_fiabilité} = \overline{\text{result\_ok}} \times 100
$$

3. **Score qualité combiné** :

$$
S_{\text{Qualité}} = 0.50 \times \text{score\_debit} + 0.50 \times \text{score\_fiabilité}
$$

> **Note** : la latence n'est pas disponible dans les données ARCEP pour Paris ; le poids est redistribué entre débit et fiabilité.

#### Interpolation spatiale

Les IRIS sans mesure QoS reçoivent un score interpolé depuis leurs **voisins géographiques** (IRIS dont la géométrie touche ou intersecte la frontière). L'algorithme effectue **jusqu'à 3 passes** pour propager les valeurs. Les IRIS encore sans valeur après interpolation reçoivent la **médiane globale**.

---

### 3. Score Fibre (`silver.reseau_fibre`)

Pour chaque IRIS, à partir du fichier national des immeubles fibrés (filtré sur Paris) :

1. **Taux de déploiement** :

$$
T_{\text{dépl}} = \frac{\text{immeubles déployés}}{\text{total immeubles}} \times 100
$$

2. **Taux de PM actif** :

$$
T_{\text{PM}} = \frac{\text{PM actifs}}{\text{total immeubles}} \times 100
$$

3. **Score fibre** :

$$
S_{\text{Fibre}} = 0.60 \times T_{\text{dépl}} + 0.40 \times T_{\text{PM}}
$$

Le **meilleur opérateur fibre** est celui qui a le plus d'immeubles opérationnels (déployés + PM actif) dans l'IRIS.

---

### 4. Score final (gold)

Assemblage des trois piliers :

$$
\text{ScoreFinal}_i = \frac{0.45 \times S_{\text{Mobile},i} + 0.35 \times S_{\text{Qualité},i} + 0.20 \times S_{\text{Fibre},i}}{100}
$$

| Pilier | Poids |
|---|---|
| Mobile | **0.45** |
| Qualité | **0.35** |
| Fibre | **0.20** |

Le score final est compris entre **0 et 1** (arrondi à 4 décimales).

Un **rang** (`rang_reseau`) est ensuite attribué par ordre décroissant de score (rang 1 = meilleur IRIS).

> Les IRIS sans données sur un pilier reçoivent **0** sur ce pilier (pénalisation sans exclusion).

---

## Résultat

Le score est inséré dans la table :

```sql
gold.score_reseau (
    code_iris                 VARCHAR(9)   PRIMARY KEY,
    arrondissement            SMALLINT,
    rang_reseau               SMALLINT,
    score_final               NUMERIC(5,2),
    score_mobile              NUMERIC(5,2),
    score_qualite             NUMERIC(5,2),
    score_fibre               NUMERIC(5,2),
    couv_4g_max               NUMERIC(5,2),
    couv_5g_max               NUMERIC(5,2),
    taux_deploiement_fibre    NUMERIC(5,2),
    taux_pm_actif             NUMERIC(5,2),
    meilleur_operateur_mobile VARCHAR(20),
    meilleur_operateur_fibre  VARCHAR(20),
    created_at                TIMESTAMP
)
```

- **Plage** : 0 à 1 (score_final normalisé).
- **Interprétation** : plus le score est élevé, meilleure est la connectivité réseau de l'IRIS.
- **Colonnes de détail** : permettent d'analyser quel pilier tire le score vers le haut ou le bas.

---

## Schéma du pipeline

```
                         ARCEP couverture (.gpkg)
                         ARCEP antennes
                                │
                                ▼
                    ┌── silver.reseau_mobile ──┐
                    │     (par opérateur)      │
                    │                          │
ARCEP QoS ─────────┼── silver.reseau_qualite ─┼──► gold.score_reseau
                    │     (par opérateur)      │        (par IRIS)
                    │                          │
ARCEP fibre CSV ───┼── silver.reseau_fibre ───┘
                    │     (par IRIS)
                    │
iris.geojson ───────┘  (référentiel spatial)
```

### Détail du traitement gold

```
silver.reseau_mobile ───► max(score_mobile) par IRIS
                                    │
silver.reseau_qualite ──► max(score_qualite) par IRIS
        │                           │
        ▼                           │
  interpolation spatiale            │
  (voisins géographiques)           │
        │                           │
        ▼                           ▼
silver.reseau_fibre ───► score_fibre par IRIS
                                    │
                                    ▼
                        score_final = pondération
                                    │
                                    ▼
                           rang_reseau (classement)
                                    │
                                    ▼
                         gold.score_reseau (upsert)
```

---

## Fichiers sources

| Couche | Fichier |
|---|---|
| Raw | `pipeline/raw/download_reseau.py` |
| Silver — Mobile | `pipeline/silver/reseau/mobile.py` |
| Silver — Qualité | `pipeline/silver/reseau/qualite.py` |
| Silver — Fibre | `pipeline/silver/reseau/fibre.py` |
| Gold | `pipeline/gold/reseau.py` |
| SQL (schéma) | `sql/05-silver_reseau.sql`, `sql/14-gold_reseau.sql` |
