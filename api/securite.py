"""
Sécurité de l'API : authentification par clé et limitation de débit (quotas).

L'application reste "ouverte" pour l'utilisateur final : c'est le reverse proxy
Nginx qui injecte la clé d'API côté serveur (header X-API-Key), le navigateur ne
la voit jamais. Le rate limiting protège l'API des abus sans compte utilisateur.
"""

import os
import time
from collections import defaultdict, deque

from starlette.requests import Request
from starlette.responses import JSONResponse

# Clé attendue dans le header X-API-Key. Si vide, l'authentification est
# désactivée (pratique en développement local sans proxy).
API_KEY = os.getenv("API_KEY", "")

# Nombre maximal de requêtes autorisées par IP et par fenêtre de 60 secondes.
RATE_LIMIT_PAR_MINUTE = int(os.getenv("RATE_LIMIT_PAR_MINUTE", "60"))

# Historique des appels par IP (en mémoire, suffisant pour une instance unique).
_appels: dict[str, deque] = defaultdict(deque)


def _ip_client(request: Request) -> str:
    """IP réelle de l'appelant, en tenant compte du proxy Nginx.

    Derrière le proxy, request.client.host vaut l'IP du conteneur Nginx :
    on lit donc en priorité X-Forwarded-For pour distinguer les utilisateurs.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "inconnu"


def _quota_depasse(ip: str) -> bool:
    """Fenêtre glissante de 60 s : renvoie True si l'IP a dépassé son quota."""
    maintenant = time.time()
    appels = _appels[ip]

    # on retire les appels de plus de 60 secondes
    while appels and maintenant - appels[0] > 60:
        appels.popleft()

    if len(appels) >= RATE_LIMIT_PAR_MINUTE:
        return True

    appels.append(maintenant)
    return False


async def middleware_securite(request: Request, call_next):
    """Applique quota puis authentification, uniquement sur les routes /api/.

    Les routes hors /api/ (dont la documentation Swagger /docs et /openapi.json)
    restent librement accessibles.
    """
    if request.url.path.startswith("/api/"):
        ip = _ip_client(request)

        if _quota_depasse(ip):
            return JSONResponse(
                {"detail": "Trop de requêtes, merci de réessayer dans un instant."},
                status_code=429,
            )

        if API_KEY and request.headers.get("x-api-key") != API_KEY:
            return JSONResponse(
                {"detail": "Clé d'API invalide ou manquante."},
                status_code=401,
            )

    return await call_next(request)
