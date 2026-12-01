"""`/v1/sante` : l'état du service, lisible par un humain comme par une sonde.

La règle est simple : cet endpoint ne ment pas. Si la base ne répond pas, il renvoie
503, même si le processus web, lui, va parfaitement bien.
"""

from __future__ import annotations

import os
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, Field

from carburant_api.requetes.connexion import lire_etat
from carburant_api.temps import maintenant
from carburant_api.version import VERSION

routeur = APIRouter(tags=["service"])


def age_max_minutes() -> int:
    """Âge maximal de la dernière collecte réussie avant de passer en dégradé."""
    return int(os.environ.get("API_SANTE_AGE_MAX_MINUTES", "60"))


class Sante(BaseModel):
    """État de santé du service."""

    statut: Literal["ok", "degrade"] = Field(
        description=(
            "`ok` si la base répond **et** que la dernière collecte réussie est plus "
            "récente que le seuil configuré. `degrade` sinon, avec un code 503."
        ),
        examples=["ok"],
    )
    base_joignable: bool = Field(description="La base de données répond-elle ?")
    schema_pret: bool = Field(
        description=(
            "Les migrations ont-elles été appliquées ? Une base qui répond avec un "
            "schéma absent n'est pas la même panne qu'une base injoignable : la "
            "réparation est `make migrate`, pas un redémarrage."
        )
    )
    age_derniere_collecte_minutes: Annotated[int, Field(ge=0)] | None = Field(
        default=None,
        description=(
            "Âge de la dernière collecte **réussie**, en minutes. `null` si aucune "
            "collecte n'a encore abouti."
        ),
        examples=[7],
    )
    age_max_minutes: int = Field(
        description="Seuil au delà duquel le service se declare dégradé.",
        examples=[60],
    )
    version: str = Field(description="Version de l'API.", examples=[VERSION])


@routeur.get(
    "/sante",
    summary="État de santé du service",
    description=(
        "Renvoie 200 si la base répond et que la dernière collecte réussie est plus "
        "récente que le seuil configuré, 503 sinon. Destiné aux sondes de "
        "surveillance : la réponse n'est jamais mise en cache."
    ),
    responses={
        status.HTTP_200_OK: {"description": "Le service est opérationnel."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "Base injoignable, ou données trop vieilles."
        },
    },
)
async def sante(requete: Request, reponse: Response) -> Sante:
    """État de santé, vérifie pour de vrai contre la base."""
    reponse.headers["Cache-Control"] = "no-store"

    etat = await lire_etat(requete.app.state.pool)
    seuil = age_max_minutes()

    age: int | None = None
    if etat.derniere_collecte_reussie is not None:
        ecart = maintenant() - etat.derniere_collecte_reussie
        age = max(0, int(ecart.total_seconds() // 60))

    # Au Jalon 0 aucune collecte n'a encore eu lieu : une base joignable suffit à dire
    # que le service est en état. Des que la première collecte aura abouti, un âge
    # au-delà du seuil fera basculer en dégradé.
    frais = age is None or age <= seuil
    bon = etat.joignable and etat.schema_pret and frais

    if not bon:
        reponse.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return Sante(
        statut="ok" if bon else "degrade",
        base_joignable=etat.joignable,
        schema_pret=etat.schema_pret,
        age_derniere_collecte_minutes=age,
        age_max_minutes=seuil,
        version=VERSION,
    )
