# Indicateur Gold — Score AES (Accès à l'Éducation et à la Santé)

## Objectif

Calculer un **score d'accès à l'éducation et à la santé** par arrondissement parisien, combinant la couverture scolaire (primaire + collège) et l'offre de soins (médecins, infirmiers, hôpitaux, pharmacies).

---

## Sources de données

### Éducation

| Composante | Table silver | Source | Métrique |
|---|---|---|---|
| Écoles (maternelles + élémentaires) | `silver.elementaires_maternelles_effectifs` | [Effectifs par école – data.gouv.fr](https://www.data.gouv.fr/fr/datasets/fr-en-ecoles-effectifs-nb_classes/) | Nombre d'élèves par arrondissement |
| Collèges | `silver.colleges_paris` | [Collèges – Paris Open Data](https://opendata.paris.fr/explore/dataset/etablissements-scolaires-colleges/) | Nombre de collèges par arrondissement |
| Population enfants | `silver.population_enfants_paris` | [INSEE — Populations par âge](https://www.insee.fr/) | Pop. 3-10 ans, Pop. 11-17 ans par arrondissement |

### Santé

| Composante | Table silver | Source | Métrique |
|---|---|---|---|
| Professionnels de santé | `silver.sante_paris` | [BPE – INSEE](https://www.insee.fr/fr/statistiques/3568638) | Nb médecins, infirmiers, pharmacies par arrondissement |
| Centres hospitaliers | `silver.map_sante` | [Établissements hospitaliers franciliens](https://opendata.paris.fr/) | Nombre d'établissements par arrondissement |
| Population totale | `silver.population_totale_paris` | [Population Paris – Open Data](https://opendata.paris.fr/) | Population totale par arrondissement |

---

## Périmètre géographique

- **Maille** : Arrondissement (1 à 20)
- **Filtre** : Paris uniquement (codes commune 75101 à 75120)
- Les tables silver de localisation (`map_sante`, `colleges_paris`, `map_scolaire`) sont enrichies au code IRIS par jointure spatiale, mais le gold agrège au niveau arrondissement.

---

## Architecture du score

```text
Score AES (100%)
├── Score Éducation (50%)
│   ├── e1 – Taux de scolarisation primaire (poids ×2)
│   └── e2 – Couverture collège (poids ×1)
└── Score Santé (50%)
    ├── s1 – Médecins pour 10 000 hab (25%)
    ├── s2 – Infirmiers pour 10 000 hab (25%)
    ├── s3 – Centres hospitaliers pour 10 000 hab (25%)
    └── s4 – Pharmacies pour 10 000 hab (25%)
```

---

## Étapes du calcul

### 1. Calcul des indicateurs bruts

#### Éducation

| Indicateur | Formule | Interprétation |
|---|---|---|
| `e1_scolarisation` | $\dfrac{\text{nb\_elèves\_primaire}}{\text{pop\_3\_10}}$ | Taux d'encadrement scolaire (primaire) |
| `e2_couverture_college` | $\dfrac{\text{nb\_collèges}}{\text{pop\_11\_17}}$ | Nombre de collèges par enfant en âge d'y aller |

#### Santé

Chaque indicateur santé est un ratio **pour 10 000 habitants** :

| Indicateur | Formule |
|---|---|
| `s1_medecins` | $\dfrac{\text{nb\_médecins}}{\text{population\_totale}} \times 10\,000$ |
| `s2_infirmiers` | $\dfrac{\text{nb\_infirmiers}}{\text{population\_totale}} \times 10\,000$ |
| `s3_centres_hospitaliers` | $\dfrac{\text{nb\_centres\_hospitaliers}}{\text{population\_totale}} \times 10\,000$ |
| `s4_pharmacies` | $\dfrac{\text{nb\_pharmacies}}{\text{population\_totale}} \times 10\,000$ |

---

### 2. Normalisation min-max

Chaque indicateur brut est normalisé entre 0 et 1 sur les 20 arrondissements :

$$
\widetilde{x}_i = \frac{x_i - \min(x)}{\max(x) - \min(x)}
$$

Si $\max = \min$ (cas dégénéré), tous les arrondissements reçoivent 0.

Cela produit 6 colonnes normalisées : `norm_e1`, `norm_e2`, `norm_s1`, `norm_s2`, `norm_s3`, `norm_s4`.

---

### 3. Scores composites

#### Score Éducation

$$
\text{ScoreÉducation}_i = \frac{2 \times \widetilde{e1}_i + \widetilde{e2}_i}{3}
$$

> Le taux de scolarisation primaire (e1) a un poids double car il concerne un plus grand nombre d'enfants et reflète mieux la couverture éducative globale.

#### Score Santé

$$
\text{ScoreSanté}_i = \frac{\widetilde{s1}_i + \widetilde{s2}_i + \widetilde{s3}_i + \widetilde{s4}_i}{4}
$$

> Les quatre composantes santé sont pondérées équitablement.

#### Score AES final

$$
\text{ScoreAES}_i = \frac{\text{ScoreÉducation}_i + \text{ScoreSanté}_i}{2}
$$

| Pilier | Poids |
|---|---|
| Éducation | **50%** |
| Santé | **50%** |

---

## Résultat

Le score est inséré (upsert) dans la table :

```sql
gold.indicateurs_aes_arrondissement (
    arrondissement              SMALLINT PRIMARY KEY,
    -- Éducation (bruts)
    e1_scolarisation            DOUBLE PRECISION,
    e2_couverture_college       DOUBLE PRECISION,
    -- Santé (bruts, pour 10 000 hab)
    s1_medecins                 DOUBLE PRECISION,
    s2_infirmiers               DOUBLE PRECISION,
    s3_centres_hospitaliers     DOUBLE PRECISION,
    s4_pharmacies               DOUBLE PRECISION,
    -- Scores normalisés [0, 1]
    score_education             DOUBLE PRECISION,
    score_sante                 DOUBLE PRECISION,
    score_aes                   DOUBLE PRECISION
)
```

- **Plage** : 0 à 1 pour chaque score normalisé.
- **Interprétation** : plus le score est élevé, meilleur est l'accès à l'éducation et/ou à la santé dans l'arrondissement.
- **Granularité** : 20 lignes (une par arrondissement).

---

## Schéma du pipeline

```
data/raw/AES/
├── fr-en-ecoles-effectifs-nb_classes.csv ──► ecoles.run()
│                                               → silver.elementaires_maternelles_effectifs
│
├── etablissements-scolaires-colleges.csv ──► colleges.run()
│                                               → silver.colleges_paris
│
├── etablissements-scolaires-*.csv ─────────► map_scolaire.run()
│                                               → silver.map_scolaire
│
├── les_etablissements_hospitaliers_*.csv ──► map_sante.run()
│                                               → silver.map_sante
│
├── BPE (Excel) ────────────────────────────► sante.run()
│                                               → silver.sante_paris
│
├── INSEE populations par âge ──────────────► population.run()
│                                               → silver.population_enfants_paris
│                                               → silver.population_totale_paris
│
└── base-ic-evol-struct-pop-2022.CSV ───────► population_iris.run()
                                                → silver.population_iris
```

### Gold

```
silver.elementaires_maternelles_effectifs ──┐
silver.population_enfants_paris ────────────┤
silver.colleges_paris ──────────────────────┤
                                            ▼
                                   calculer_arrondissement()
                                            │
silver.population_totale_paris ─────────────┤
silver.sante_paris ─────────────────────────┤
silver.map_sante ───────────────────────────┘
        │
        ▼
   indicateurs bruts (e1, e2, s1–s4)
        │
        ▼
   normalisation min-max [0,1]
        │
        ▼
   score_education + score_sante → score_aes
        │
        ▼
   upsert_gold()
        │
        ▼
   gold.indicateurs_aes_arrondissement
```

---

## Fichiers sources

| Couche | Fichier |
|---|---|
| Raw | `pipeline/raw/download_AES.py` |
| Silver — Écoles | `pipeline/silver/AES/ecoles.py` |
| Silver — Collèges | `pipeline/silver/AES/colleges.py` |
| Silver — Population | `pipeline/silver/AES/population.py` |
| Silver — Population IRIS | `pipeline/silver/AES/population_iris.py` |
| Silver — Santé (BPE) | `pipeline/silver/AES/sante.py` |
| Silver — Map santé | `pipeline/silver/AES/map_sante.py` |
| Silver — Map scolaire | `pipeline/silver/AES/map_scolaire.py` |
| Silver — Orchestrateur | `pipeline/silver/main_AES.py` |
| Gold — Calcul | `pipeline/gold/AES/arrondissement.py` |
| Gold — Orchestrateur | `pipeline/gold/main_AES.py` |
| SQL (schéma silver) | `sql/02-silver_education_sante.sql` |
| SQL (schéma gold) | `sql/12-gold_education_sante.sql` |
