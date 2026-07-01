# Indicateur Gold — Obligatoire (Immobilier & Socio-économique)

## Objectif

Produire trois tables gold par IRIS parisien, couvrant les dimensions **obligatoires** du projet :

1. **Indicateurs DVF** — dynamique du marché immobilier (prix, volumes de transactions)
2. **Indicateurs Logements sociaux** — production de logements sociaux par catégorie de financement
3. **Indicateurs Socio-économiques (IAI)** — accessibilité à l'immobilier en croisant revenus et prix

---

## Sources de données

| Composante | Table silver | Source | Granularité silver |
|---|---|---|---|
| DVF | `silver.dvf` | [DVF – data.gouv.fr](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres/) | 1 ligne par mutation (appartement/maison à Paris) |
| Filosofi | `silver.filosofi` | [Filosofi – INSEE](https://www.insee.fr/fr/statistiques/6036907) | 1 ligne par (IRIS, année) — revenu médian |
| Logements sociaux | `silver.logements_sociaux` | [Logements sociaux financés – Paris Open Data](https://opendata.paris.fr/) | 1 ligne par livraison de programme |

---

## Périmètre géographique

- **Maille** : IRIS
- **Filtre** : département 75 (Paris), code commune commençant par `751`
- **Référentiel spatial** : `data/raw/map/iris.geojson` (jointure spatiale point-in-polygon)
- L'arrondissement est déduit du `code_commune` (DVF, logements sociaux) ou des caractères 4-5 du `code_iris` (Filosofi).

---

## 1. Gold DVF — `gold.indicateurs_dvf_iris`

### Principe

Agréger les transactions immobilières par **(IRIS, année)** pour obtenir des indicateurs de marché.

### Étapes du calcul

1. **Lecture** de `silver.dvf` (toutes les mutations).
2. **Exclusion** des lignes sans `code_iris`, sans surface ou avec valeur foncière nulle.
3. **Calcul du prix au m²** :

$$
\text{prix\_m2} = \frac{\text{valeur\_foncière}}{\text{surface\_réelle\_bâti}}
$$

4. **Extraction de l'année** depuis `date_mutation`.
5. **Agrégation** par `(code_iris, annee, arrondissement)` :

| Indicateur | Formule |
|---|---|
| `nb_transactions` | `COUNT(id_mutation)` |
| `prix_m2_median` | `MEDIAN(prix_m2)` |
| `prix_m2_moyen` | `MEAN(prix_m2)` |
| `nb_appartements` | `COUNT WHERE type_local = 'Appartement'` |
| `nb_maisons` | `COUNT WHERE type_local = 'Maison'` |

6. **Arrondi** des prix à 2 décimales.
7. **Upsert** dans la table gold (conflit sur `(code_iris, annee)`).

### Table de destination

```sql
gold.indicateurs_dvf_iris (
    code_iris          TEXT,
    annee              INTEGER,
    arrondissement     INTEGER,
    nb_transactions    INTEGER,
    prix_m2_median     DOUBLE PRECISION,
    prix_m2_moyen      DOUBLE PRECISION,
    nb_appartements    INTEGER,
    nb_maisons         INTEGER,
    PRIMARY KEY (code_iris, annee)
)
```

---

## 2. Gold Logements sociaux — `gold.indicateurs_logements_sociaux_iris`

### Principe

Agréger les programmes de logements sociaux financés par **(IRIS, année de financement)** et par catégorie.

### Étapes du calcul

1. **Lecture** de `silver.logements_sociaux`.
2. **Exclusion** des lignes sans `code_iris`.
3. **Agrégation** par `(code_iris, annee_financement, arrondissement)` :

| Indicateur | Formule |
|---|---|
| `nb_logements_sociaux_finances` | `SUM(nb_logements_finances)` |
| `nb_plai` | `SUM(nb_plai)` |
| `nb_plus` | `SUM(nb_plus)` |
| `nb_plus_cd` | `SUM(nb_plus_cd)` |
| `nb_pls` | `SUM(nb_pls)` |

> **Catégories de financement** :
> - **PLAI** : Prêt Locatif Aidé d'Intégration (très social)
> - **PLUS** : Prêt Locatif à Usage Social (standard)
> - **PLUS-CD** : PLUS Communes Déficitaires
> - **PLS** : Prêt Locatif Social (intermédiaire)

4. **Upsert** dans la table gold (conflit sur `(code_iris, annee)`).

### Table de destination

```sql
gold.indicateurs_logements_sociaux_iris (
    code_iris                      TEXT,
    annee                          INTEGER,
    arrondissement                 INTEGER,
    nb_logements_sociaux_finances  INTEGER,
    nb_plai                        INTEGER,
    nb_plus                        INTEGER,
    nb_plus_cd                     INTEGER,
    nb_pls                         INTEGER,
    PRIMARY KEY (code_iris, annee)
)
```

---

## 3. Gold Socio-économique (IAI) — `gold.indicateurs_socio_eco_iris`

### Principe

Croiser les prix immobiliers (DVF) avec les revenus (Filosofi) pour calculer un **Indice d'Accessibilité à l'Immobilier (IAI)**.

### Étapes du calcul

1. **Lecture** de `silver.filosofi` et `gold.indicateurs_dvf_iris`.
2. **Jointure** sur `(code_iris, annee)` :
   - Si des correspondances exactes existent → jointure directe.
   - Sinon → **jointure par année la plus proche** : pour chaque ligne DVF, on associe le Filosofi de l'année la plus proche disponible.
3. **Calcul de l'IAI** :

$$
\text{IAI}_i = \frac{\text{prix\_m2\_median}_i}{\text{revenu\_median}_i \;/\; 12}
$$

L'IAI exprime **combien de mois de revenu médian** sont nécessaires pour acheter 1 m².

4. **Arrondi** à 4 décimales.
5. **Upsert** dans la table gold (conflit sur `(code_iris, annee)`).

### Interprétation

| IAI | Signification |
|---|---|
| < 5 | Immobilier très accessible par rapport aux revenus |
| 5 – 10 | Accessibilité modérée |
| 10 – 15 | Immobilier tendu |
| > 15 | Forte tension immobilière |

### Table de destination

```sql
gold.indicateurs_socio_eco_iris (
    code_iris      TEXT,
    annee          INTEGER,
    arrondissement INTEGER,
    revenu_median  DOUBLE PRECISION,
    prix_m2_median DOUBLE PRECISION,
    iai            DOUBLE PRECISION,
    PRIMARY KEY (code_iris, annee)
)
```

---

## Dépendances entre tables gold

```
silver.dvf ──────────────► gold.indicateurs_dvf_iris ──┐
                                                        │
silver.filosofi ────────────────────────────────────────┼──► gold.indicateurs_socio_eco_iris
                                                        │         (IAI = prix / revenu)
                                                        │
silver.logements_sociaux ──► gold.indicateurs_logements_sociaux_iris
```

> **Ordre d'exécution obligatoire** : DVF → Filosofi (IAI) → Logements sociaux (indépendant).
> Le pipeline `main_Obligatoire.py` respecte cet ordre : `logements_sociaux` puis `filosofi` puis `dfv` (logements sociaux est indépendant, mais filosofi dépend de DVF gold étant déjà rempli).

---

## Schéma du pipeline silver → gold

```
data/raw/obligatoire/
├── ValeursFoncieres-*.txt  ──► lire_dvf_paris() → nettoyer → géocoder
│                                → enrichir IRIS (sjoin) → silver.dvf
│                                      │
│                                      ▼
│                               agreger_par_iris()
│                                      │
│                                      ▼
│                           gold.indicateurs_dvf_iris
│                                      │
├── BASE_TD_FILO_DISP_*.csv ──► lire_et_nettoyer() → silver.filosofi
│                                      │              │
│                                      ▼              ▼
│                               calculer_iai() ◄── merge (code_iris, annee)
│                                      │
│                                      ▼
│                           gold.indicateurs_socio_eco_iris
│
└── logements_sociaux.csv ──► lire_et_nettoyer_csv() → enrichir IRIS (sjoin)
                                       │
                                       ▼
                              silver.logements_sociaux
                                       │
                                       ▼
                              agreger_par_iris()
                                       │
                                       ▼
                      gold.indicateurs_logements_sociaux_iris
```

---

## Fichiers sources

| Couche | Fichier |
|---|---|
| Raw | `pipeline/raw/download_obligatoire.py` |
| Silver — DVF | `pipeline/silver/obligatoire/dvf.py` |
| Silver — Filosofi | `pipeline/silver/obligatoire/filosofi.py` |
| Silver — Logements sociaux | `pipeline/silver/obligatoire/logements_sociaux.py` |
| Gold — DVF | `pipeline/gold/obligatoire/dfv.py` |
| Gold — Filosofi (IAI) | `pipeline/gold/obligatoire/filosofi.py` |
| Gold — Logements sociaux | `pipeline/gold/obligatoire/logements_sociaux.py` |
| Gold — Orchestrateur | `pipeline/gold/main_Obligatoire.py` |
| SQL (schéma silver) | `sql/04-silver_obligatoire.sql` |
| SQL (schéma gold) | `sql/10-gold_obligatoire.sql` |
