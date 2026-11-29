"""Reconnaissance des sources fiscales, depuis un runner GitHub.

**Pourquoi un runner et pas la machine de developpement.** La politique reseau de
l'environnement de developpement n'autorise que les hotes du projet : Legifrance et la
Commission europeenne repondent `403` au proxy sortant. Plutot que d'ecrire une page
de chiffres fiscaux de memoire -- ce que `CLAUDE.md` interdit --, on fait la
reconnaissance la ou le reseau est ouvert, exactement comme pour Overpass au Jalon 2.

Ce script **ne decide rien et n'ecrit aucune page** : il interroge, il affiche, et un
humain (ou l'agent) lit le rapport pour en tirer des chiffres avec leur source et leur
date de consultation. Il est volontairement bavard : une URL qui repond 404 est une
information, et un rapport muet n'en est pas un.

    uv run python infra/scripts/reconnaissance_fiscalite.py
"""

from __future__ import annotations

import json
import re
from typing import Any, Final

import httpx

AGENT: Final = "carburant-reconnaissance/1.0"
DELAI: Final = 40.0

# Le catalogue ouvert de l'Etat. On y cherche le tarif d'accise plutot que de le
# recopier : un tarif change chaque annee, un jeu de donnees se reinterroge.
DATA_GOUV: Final = "https://www.data.gouv.fr/api/1/datasets/"
RECHERCHES: Final = (
    "accise produits energetiques",
    "TICPE tarif",
    "prix carburants taxes",
)

# Le bulletin petrolier hebdomadaire de la Commission : prix avec et sans taxes, par
# Etat membre et par produit. C'est la seule source qui donne les deux cote a cote.
BULLETIN: Final = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"

# La recherche Legifrance, pour retrouver l'article du code des impositions sur les
# biens et services qui porte les tarifs.
LEGIFRANCE: Final = "https://www.legifrance.gouv.fr/search/code"


def titre(texte: str) -> None:
    print(f"\n{'=' * 72}\n{texte}\n{'=' * 72}", flush=True)


def obtenir(client: httpx.Client, url: str, **kwargs: Any) -> httpx.Response | None:
    """Une requete, et ce qu'elle a donne. Un echec est une information, pas une panne."""
    try:
        reponse = client.get(url, **kwargs)
    except httpx.HTTPError as erreur:
        print(f"  ECHEC {url} : {type(erreur).__name__} {erreur}", flush=True)
        return None
    print(f"  {reponse.status_code} {url} ({len(reponse.content)} octets)", flush=True)
    return reponse


def catalogue(client: httpx.Client) -> None:
    """Ce que le catalogue ouvert de l'Etat propose sur la fiscalite des carburants."""
    titre("data.gouv.fr — jeux de donnees candidats")
    for requete in RECHERCHES:
        print(f"\n-- recherche : « {requete} »", flush=True)
        reponse = obtenir(
            client, DATA_GOUV, params={"q": requete, "page_size": 5, "sort": "-followers"}
        )
        if reponse is None or reponse.status_code != 200:
            continue
        for jeu in reponse.json().get("data", []):
            print(f"\n  * {jeu.get('title')}", flush=True)
            print(f"    {jeu.get('page')}", flush=True)
            org = (jeu.get("organization") or {}).get("name")
            print(f"    organisation : {org} | maj : {jeu.get('last_update')}", flush=True)
            for ressource in (jeu.get("resources") or [])[:4]:
                print(
                    f"      - [{ressource.get('format')}] {ressource.get('title')}\n"
                    f"        {ressource.get('url')}",
                    flush=True,
                )


def bulletin(client: httpx.Client) -> None:
    """Les liens de fichiers du bulletin petrolier hebdomadaire."""
    titre("Commission europeenne — bulletin petrolier hebdomadaire")
    reponse = obtenir(client, BULLETIN)
    if reponse is None or reponse.status_code != 200:
        return
    liens = sorted(
        set(re.findall(r'href="([^"]+\.(?:xlsx|xls|csv|pdf))"', reponse.text, re.IGNORECASE))
    )
    for lien in liens[:25]:
        print(f"  - {lien}", flush=True)
    if not liens:
        print("  aucun lien de fichier dans la page : la structure a change.", flush=True)


def legifrance(client: httpx.Client) -> None:
    """Les articles du CIBS qui portent les tarifs d'accise."""
    titre("Legifrance — recherche des tarifs d'accise")
    reponse = obtenir(
        client,
        LEGIFRANCE,
        params={"tab_selection": "code", "searchField": "ALL", "query": "tarif accise energies"},
    )
    if reponse is None:
        return
    # On n'analyse pas le HTML : on signale seulement si la page est servie, et on
    # laisse un humain suivre les liens. Un analyseur ecrit a l'aveugle sur une page
    # qu'on n'a jamais vue est exactement ce qu'on cherche a eviter.
    articles = sorted(set(re.findall(r"(LEGIARTI\d+)", reponse.text)))[:20]
    print(f"  articles cites dans la page : {articles or 'aucun'}", flush=True)


def principal() -> int:
    entetes = {"User-Agent": AGENT, "Accept-Language": "fr"}
    with httpx.Client(timeout=DELAI, follow_redirects=True, headers=entetes) as client:
        catalogue(client)
        bulletin(client)
        legifrance(client)
    titre("fin de la reconnaissance")
    print(
        "Aucun chiffre n'est retenu ici : il faut lire les sources ci-dessus, noter la\n"
        "valeur, son URL et la date de consultation, puis les ecrire dans la page.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    print(json.dumps({"agent": AGENT}), flush=True)
    raise SystemExit(principal())
