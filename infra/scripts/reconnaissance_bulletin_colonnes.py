"""Affiche la forme reelle des feuilles « VAT » et « Excise duties » du bulletin.

Le chargement a echoue le 01/12/2026 sur une cellule d'accise vide. Ces deux
feuilles sont lues par **position de colonne** et non par nom, faute d'en-tetes
exploitables : il faut donc voir le classeur pour savoir si une colonne a bouge, si
le GPL n'est plus publie, ou si c'est la ligne de la France qui a change.

Lance depuis un runner GitHub : `energy.ec.europa.eu` repond 403 a travers la
politique reseau de l'environnement de developpement.
"""

from __future__ import annotations

import httpx
from carburant_etl.sources.bulletin import PAYS, URL, _feuilles


def montrer(nom: str, lignes: list[list[str]], combien: int = 6) -> None:
    print(f"\n{'=' * 70}\n{nom} : {len(lignes)} lignes\n{'=' * 70}")
    for i, ligne in enumerate(lignes[:combien]):
        print(f"  [{i}] {ligne[:12]}")
    for ligne in lignes:
        if ligne and ligne[0].strip() in (f"{PAYS}_", PAYS):
            print(f"\n  France ({len(ligne)} colonnes) :")
            for j, valeur in enumerate(ligne):
                print(f"    colonne {j:>2} = {valeur!r}")
            break
    else:
        print(f"\n  !! aucune ligne ne commence par « {PAYS}_ »")


def main() -> int:
    reponse = httpx.get(URL, timeout=120.0, follow_redirects=True)
    reponse.raise_for_status()
    print(f"classeur : {len(reponse.content) / 1e6:.1f} Mo")
    feuilles = _feuilles(reponse.content)
    print(f"feuilles : {sorted(feuilles)}")
    for nom in ("VAT", "Excise duties"):
        if nom in feuilles:
            montrer(nom, feuilles[nom])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
