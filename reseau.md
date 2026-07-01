# Indicateur Réseau Télécom — Documentation complète

## 1. Sources de données

### 1.1 Couverture mobile théorique (ARCEP)

- **Source** : [data.arcep.fr](https://data.arcep.fr) — Observatoire du déploiement des réseaux mobiles
- **Format** : GeoPackage (`.gpkg`) — polygones de couverture en Lambert-93 (EPSG:2154)
- **Granularité** : nationale (France métropolitaine), filtrée sur Paris (dep=75)
- **Fréquence** : trimestrielle
- **Millésime utilisé** : 2025 T4
- **Fichiers** :

| Fichier | Opérateur | Technologie |
|---|---|---|
| `2025_T4_couv_Metropole_BOUY_4G_data.gpkg` | Bouygues | 4G |
| `2025_T4_couv_Metropole_BOUY_5G_data.gpkg` | Bouygues | 5G |
| `2025_T4_couv_Metropole_FREE_4G_data.gpkg` | Free | 4G |
| `2025_T4_couv_Metropole_FREE_5G_data.gpkg` | Free | 5G |
| `2025_T4_couv_Metropole_OF_4G_data.gpkg` | Orange | 4G |
| `2025_T4_couv_Metropole_OF_5G_data.gpkg` | Orange | 5G |
| `2025_T4_couv_Metropole_SFR0_4G_data.gpkg` | SFR | 4G |
| `2025_T4_couv_Metropole_SFR0_5G_data.gpkg` | SFR | 5G |

- **Niveaux de couverture** :
  - `TBC` : Très Bonne Couverture → score 100
  - `BC` : Bonne Couverture → score 60
  - `CL` : Couverture Limitée → score 30

### 1.2 Qualité de service mobile (ARCEP)

- **Source** : [data.arcep.fr](https://data.arcep.fr) — Enquête QoS habitations
- **Format** : CSV (séparateur `;`, encodage latin-1)
- **Contenu** : mesures réelles de débit descendant (`bitrate_dl`) et résultat de test (`Result`) géolocalisées (lat/lon WGS84)
- **Filtre** : `insee_com = 75056` (Paris)
- **Champ clé** : `operator` → normalisé vers Bouygues / Free / Orange / SFR

### 1.3 Déploiement fibre (ARCEP)

- **Source** : [data.arcep.fr](https://data.arcep.fr) — Observatoire du déploiement FttH
- **Format** : CSV volumineux, lu par chunks de 100 000 lignes
- **Filtre** : `code_poste` correspondant à Paris (`750XX`)
- **Colonnes utilisées** : `x`, `y`, `code_poste`, `imb_etat`, `pm_etat`, `code_l331`
- **Identification opérateur** via `code_l331` :
  - `FRTE` → Orange
  - `SFR0` → SFR
  - `FREE` → Free
  - `NURC` → Bouygues

### 1.4 Densité d'antennes (OpenData Paris)

- **Source** : opendata.paris.fr — Antennes relais sur le territoire parisien
- **Format** : CSV (séparateur `;`, encodage Windows-1252 / cp1252)
- **Contenu** : localisation des antennes par arrondissement et opérateur
- **Usage** : calcul du nombre d'antennes par IRIS, puis densité (antennes/km²)

---

## 2. Couche Silver — Traitement et tables produites

### 2.1 `silver.reseau_mobile`

**Script** : `pipeline/silver/reseau/mobile.py`

**Étapes** :

1. **Chargement des IRIS Paris** depuis le GeoJSON de référence (filtré `dep=75`), reprojetés en Lambert-93 (EPSG:2154) pour correspondre aux fichiers ARCEP.

2. **Couverture théorique par IRIS** (fonction `compute_couverture`) :
   - Intersection spatiale vectorisée (`gpd.overlay`) entre chaque fichier `.gpkg` et les 992 IRIS parisiens
   - `taux_couverture` = surface couverte dans l'IRIS / surface totale de l'IRIS × 100, clipé à [0, 100]
   - `niveau_dominant` = niveau (`TBC`/`BC`/`CL`) du plus grand fragment d'intersection
   - `score_niveau` = correspondance NIVEAU_SCORE : TBC→100, BC→60, CL→30

3. **Densité d'antennes par IRIS** (fonction `compute_densite_antennes`) :
   - Comptage des antennes par (arrondissement, opérateur)
   - Distribution uniforme sur les IRIS de chaque arrondissement (`nb_antennes_arrd / nb_iris`)
   - `densite_antennes_km2` = nb_antennes / surface de l'IRIS en km²
   - `score_densite` = normalisation min-max sur tous les IRIS Paris × 100

4. **Calcul du score mobile** (fonction `build_result`) :

$$S_{Mobile} = 0{,}10 \times C_{4G} + 0{,}25 \times C_{5G} + 0{,}25 \times N_{Couv} + 0{,}40 \times D_{Ant}$$

| Variable | Description | Poids |
|---|---|---|
| $C_{4G}$ | Taux de couverture 4G (0-100) | 10% |
| $C_{5G}$ | Taux de couverture 5G (0-100) | 25% |
| $N_{Couv}$ | Score niveau dominant (TBC/BC/CL) | 25% |
| $D_{Ant}$ | Score densité antennes normalisé (0-100) | 40% |

> La couverture théorique 4G atteint quasi 100% partout à Paris → peu discriminante. La densité d'antennes est le facteur réellement différenciant entre les IRIS.

**Colonnes produites** : `code_iris`, `arrondissement`, `operateur`, `couv_4g`, `couv_5g`, `score_niveau`, `nb_antennes`, `densite_antennes_km2`, `score_densite`, `score_mobile`

---

### 2.2 `silver.reseau_qualite`

**Script** : `pipeline/silver/reseau/qualite.py`

**Étapes** :

1. Chargement du fichier QoS ARCEP, filtre `insee_com = 75056`
2. Géolocalisation de chaque mesure dans son IRIS via `sjoin` (points dans polygone)
3. Par (code_iris, opérateur) :
   - `score_debit` = médiane(`bitrate_dl`) / 100 Mbps × 100, clipé à [0, 100]
   - `score_fiabilite` = taux de succès (`Result == "Success"`) × 100

$$S_{Qualit\acute{e}} = 0{,}50 \times S_{D\acute{e}bit} + 0{,}50 \times S_{Fiabilit\acute{e}}$$

| Variable | Description | Poids |
|---|---|---|
| $S_{D\acute{e}bit}$ | Débit DL médian normalisé sur 100 Mbps | 50% |
| $S_{Fiabilit\acute{e}}$ | Taux de réussite des tests (0-100) | 50% |

> La latence est absente du fichier ARCEP pour Paris — colonne `score_latence` réservée pour évolution future.

**Colonnes produites** : `code_iris`, `arrondissement`, `operateur`, `score_debit`, `score_fiabilite`, `score_qualite`, `score_latence`

---

### 2.3 `silver.reseau_fibre`

**Script** : `pipeline/silver/reseau/fibre.py`

**Étapes** :

1. Lecture par chunks (100k lignes) du fichier ARCEP FttH, filtre sur `code_poste` Paris (`750XX`)
2. Spatial join : chaque immeuble (coordonnées x/y WGS84) → associé à son IRIS
3. Par `code_iris` :
   - `taux_deploiement` = immeubles avec `imb_etat = "deploye"` / total × 100
   - `taux_pm_actif` = Points de Mutualisation avec `pm_etat = "deploye"` / total × 100
4. `meilleur_operateur_fibre` = opérateur avec le plus d'immeubles pleinement opérationnels (imb ET PM déployés)

$$S_{Fibre} = 0{,}60 \times T_{D\acute{e}pl} + 0{,}40 \times T_{PM}$$

| Variable | Description | Poids |
|---|---|---|
| $T_{D\acute{e}pl}$ | Taux d'immeubles raccordables (0-100) | 60% |
| $T_{PM}$ | Taux de Points de Mutualisation actifs (0-100) | 40% |

**Colonnes produites** : `code_iris`, `arrondissement`, `operateur`, `total_imb`, `imb_deployes`, `pm_actifs`, `taux_deploiement`, `taux_pm_actif`, `score_fibre`, `meilleur_operateur_fibre`

---

## 3. Couche Gold — Agrégation et score final

**Script** : `pipeline/gold/reseau.py`

### 3.1 Agrégation par IRIS

| Pilier | Agrégation |
|---|---|
| Mobile | `MAX` du `score_mobile` par IRIS (l'habitant choisit le meilleur opérateur) |
| Qualité | `MAX` du `score_qualite` par IRIS + interpolation spatiale si IRIS sans mesure |
| Fibre | Jointure directe sur `code_iris` |

**Interpolation spatiale QoS** : les IRIS sans mesure reçoivent la moyenne des IRIS voisins (géométries qui se touchent ou s'intersectent). Jusqu'à 3 passes. Les IRIS encore sans valeur reçoivent la médiane globale.

### 3.2 Score final

$$Score_{Final} = \frac{0{,}45 \times S_{Mobile} + 0{,}35 \times S_{Qualit\acute{e}} + 0{,}20 \times S_{Fibre}}{100}$$

| Pilier | Poids |
|---|---|
| Score Mobile | 45% |
| Score Qualité | 35% |
| Score Fibre | 20% |

> Le résultat est divisé par 100 pour être normalisé en [0, 1], cohérent avec les autres indicateurs du projet (score_mobilite, score_environnemental).

### 3.3 Table produite : `gold.score_reseau`

| Colonne | Description |
|---|---|
| `code_iris` | Code IRIS (9 chiffres) |
| `arrondissement` | Numéro d'arrondissement (1-20) |
| `rang_reseau` | Classement de l'IRIS (1 = meilleur réseau) |
| `score_final` | Score composite normalisé [0, 1] |
| `score_mobile` | Score mobile brut [0-100] |
| `score_qualite` | Score qualité brut [0-100] |
| `score_fibre` | Score fibre brut [0-100] |
| `couv_4g_max` | Taux de couverture 4G max (%) |
| `couv_5g_max` | Taux de couverture 5G max (%) |
| `taux_deploiement_fibre` | Taux d'immeubles raccordables (%) |
| `taux_pm_actif` | Taux de PM actifs (%) |
| `meilleur_operateur_mobile` | Opérateur mobile dominant |
| `meilleur_operateur_fibre` | Opérateur fibre dominant |

### 3.4 Exposition API

L'API renomme `score_final` en `score_reseau` et l'expose dans :
- `GET /api/indicateurs/iris?annee=YYYY`
- `GET /api/indicateurs/arrondissement?annee=YYYY` (moyenne des IRIS de l'arrondissement)

---

## 4. Vue d'ensemble de la chaîne

```
ARCEP .gpkg (couverture)  ─┐
ARCEP QoS CSV             ─┤─► silver.reseau_mobile   ─┐
ARCEP FttH CSV            ─┤─► silver.reseau_qualite  ─┼─► gold.score_reseau ─► API ─► Frontend
OpenData Paris antennes   ─┘─► silver.reseau_fibre    ─┘
```
