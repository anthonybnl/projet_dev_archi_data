# Indicateurs

## score environnemental (Anthony)

ok :

- arbre (total) : https://opendata.paris.fr/explore/dataset/les-arbres/information
- espaces vert : https://opendata.paris.fr/explore/dataset/espaces_verts/information
- ilots de fraicheurs : https://opendata.paris.fr/explore/dataset/ilots-de-fraicheur-equipements-activites/information
- déchets trilib : https://opendata.paris.fr/explore/dataset/dechets-menagers-points-dapport-volontaire-stations-trilib/information


nok : 
- arbre planté : https://opendata.paris.fr/explore/dataset/arbres-plantes-par-projet/information/

arbres a abattre / arbres abattus

### Formules
Soit pour l’arrondissement

- A = nombre d’arbres
- V = surface cumulée des espaces verts
- F = nombre d’îlots fraîcheur
- T = nombre de stations Tri'Lib
- S = surface de l’arrondissement
- P = population de l’arrondissement

1. Normalisation par la surface ou la population

$$
x_{1,i} = \frac{A_i}{S_i}
\qquad
x_{2,i} = \frac{V_i}{S_i}
\qquad
x_{3,i} = \frac{F_i}{S_i}
\qquad
x_{4,i} = \frac{T_i}{P_i}
$$

2. Normalisation entre 0 et 1

$$
\widetilde{x}_{k,i}
=
\min\!\left(
1,\;
\max\!\left(
0,\;
\frac{x_{k,i} - L_k}{U_k - L_k}
\right)
\right)
$$

avec 

$$
L_k = \max\!\bigl(\min_k,\; Q1_k - 1.5\,(Q3_k - Q1_k)\bigr)
\qquad\text{et}\qquad
U_k = \min\!\bigl(\max_k,\; Q3_k + 1.5\,(Q3_k - Q1_k)\bigr)
$$

3. Score final

$$
\mathrm{ScoreEnv}_i
=
0.30\,\widetilde{x}_{1,i}
+
0.40\,\widetilde{x}_{2,i}
+
0.20\,\widetilde{x}_{3,i}
+
0.10\,\widetilde{x}_{4,i}E
$$

## score mobilité

ok : 

- vélib : nombre station + nombre vélo https://opendata.paris.fr/explore/dataset/velib-emplacement-des-stations/information
- métro : https://www.data.gouv.fr/datasets/lignes-et-stations-de-metro-en-france/
- bus : https://prim.iledefrance-mobilites.fr/fr/jeux-de-donnees/arrets-lignes?tab=carte

- vélib
- arrêt bus
- métro + RER
- pistes cyclables
- place de stationnement ???

ou bien pour métro : https://www.data.gouv.fr/datasets/gares-et-stations-du-reseau-ferre-dile-de-france-par-ligne

### Formule

Soit pour l’arrondissement \(i\) :

- \(VN\) = nombre de stations Vélib
- \(M\) = nombre de stations de métro
- \(B\) = nombre d’arrêts de bus
- \(S\) = surface de l’arrondissement

1. Normalisation par la surface

$$
x_{1,i} = \frac{VN_i}{S_i}
\qquad
x_{2,i} = \frac{M_i}{S_i}
\qquad
x_{3,i} = \frac{B_i}{S_i}
$$

2. Normalisation entre 0 et 1

$$
\widetilde{x}_{k,i}
=
\min\!\left(
1,\;
\max\!\left(
0,\;
\frac{x_{k,i} - L_k}{U_k - L_k}
\right)
\right)
$$

3. Score final

$$
\mathrm{ScoreMob}_i
=
0.20\,\widetilde{x}_{1,i}
+
0.50\,\widetilde{x}_{2,i}
+
0.30\,\widetilde{x}_{3,i}
$$


## accès aux technologies (Steven)

- problème de connexion fibre, ...

## indice sérénité parentale (Younes)

- école maternelle : nombre
- école élémentaire : nombre
- collège : nombre
- espace vert : nombre


- dataset population 2020
- nombre d'école par enfant
- OU nombre de place par enfant
- nombre de médecin généraliste par habitant



# calculs

pondéré par l'inverse de la superficie.

compter le nombre de batiments ?

sinon par habitant ?

## Géométries

https://dashboard.paris/explore/embed/dataset/arrondissements/table/
