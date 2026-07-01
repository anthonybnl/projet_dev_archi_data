"""
Lancement : uvicorn api.main:app --reload-dir api --reload --port 8000
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if not str(ROOT) in sys.path:
    sys.path.insert(0, str(ROOT))


from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
from sqlalchemy import text
from pipeline.db import get_engine
from api.geo import get_arrondissements_geojson, get_iris_geojson
from api.indicateurs import get_indicateurs_iris, get_indicateurs_arrondissement
from api.couches import get_couche, COUCHES_DISPO
from api.securite import middleware_securite

app = FastAPI(
    title="Urban Data Explorer — API indicateurs",
    description="Expose les données gold (DVF, Filosofi, RPLS) au front",
)

# authentification par clé (injectée par Nginx) + limitation de débit par IP
app.middleware("http")(middleware_securite)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# endpoints GeoJSON depuis MongoDB

@app.get("/api/geo/arrondissements")
def get_arrondissements_geo():
    """Retourne le GeoJSON des 20 arrondissements de Paris depuis MongoDB."""
    return get_arrondissements_geojson()


@app.get("/api/geo/iris")
def get_iris_geo():
    """Retourne le GeoJSON des zones IRIS de Paris depuis MongoDB."""
    return get_iris_geojson()


# endpoints indicateurs depuis PostgreSQL

@app.get("/api/indicateurs/iris")
def indicateurs_iris(annee: int = Query(2025)):
    return get_indicateurs_iris(annee)


@app.get("/api/indicateurs/arrondissement")
def indicateurs_arrondissement(annee: int = Query(2025)):
    return get_indicateurs_arrondissement(annee)


# endpoint couches géographiques

@app.get("/api/couches/{nom}")
def couche(nom: str):
    if nom not in COUCHES_DISPO:
        raise HTTPException(404, f"Couche '{nom}' inconnue. Disponibles : {', '.join(COUCHES_DISPO)}")
    return get_couche(get_engine(), nom)
