"""Affiche la forme reelle des feuilles « VAT » et « Excise duties » du bulletin.

Le chargement a echoue le 01/12/2026 sur une cellule d'accise vide, et le premier
diagnostic a montre pourquoi : ces feuilles ne sont pas « un pays par ligne ». Ce
sont des **historiques groupes par pays** -- le code du pays n'apparait que sur la
premiere ligne de son bloc, et chaque ligne ne remplit que les produits dont le
tarif a change ce jour-la. On affiche donc le bloc entier de la France, dates
decodees, pour savoir dans quel ordre il est ecrit et quelles colonnes sont quoi.

Lance depuis un runner GitHub : `energy.ec.europa.eu` repond 403 a travers la
politique reseau de l'environnement de developpement.
"""

from __future__ import annotations

import datetime as dt

import httpx
from carburant_etl.sources.bulletin import EPOQUE, PAYS, URL, _feuilles


def jour(brut: str) -> str:
    """Un numero de serie Excel en date lisible, ou le texte tel quel."""
    try:
        return (EPOQUE + dt.timedelta(days=int(float(brut)))).isoformat()
    except TypeError, ValueError:
        return f"{brut!r}"


def bloc_du_pays(lignes: list[list[str]]) -> list[list[str]]:
    """Les lignes du pays : la sienne, puis celles sans code pays qui suivent."""
    dedans = False
    bloc: list[list[str]] = []
    for ligne in lignes:
        tete = ligne[0].strip() if ligne else ""
        if tete in (f"{PAYS}_", PAYS):
            dedans = True
            bloc.append(ligne)
            continue
        if dedans:
            if tete:
                break
            bloc.append(ligne)
    return bloc


def montrer(nom: str, lignes: list[list[str]]) -> None:
    print(f"\n{'=' * 72}\n{nom} : {len(lignes)} lignes\n{'=' * 72}")
    print("  premieres lignes (en-tetes ?) :")
    for i, ligne in enumerate(lignes[:4]):
        print(f"    [{i}] {ligne[:10]}")
    bloc = bloc_du_pays(lignes)
    print(f"\n  bloc de la France : {len(bloc)} lignes")
    for ligne in bloc[:8]:
        print(f"    debut {jour(ligne[1]) if len(ligne) > 1 else '?'} {ligne[2:10]}")
    if len(bloc) > 16:
        print(f"    ... {len(bloc) - 16} lignes ...")
    for ligne in bloc[max(8, len(bloc) - 8) :]:
        print(f"    fin   {jour(ligne[1]) if len(ligne) > 1 else '?'} {ligne[2:10]}")


def main() -> int:
    reponse = httpx.get(URL, timeout=120.0, follow_redirects=True)
    reponse.raise_for_status()
    print(f"classeur : {len(reponse.content) / 1e6:.1f} Mo")
    feuilles = _feuilles(reponse.content)
    for nom in ("VAT", "Excise duties"):
        if nom in feuilles:
            montrer(nom, feuilles[nom])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
