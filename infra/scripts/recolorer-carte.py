"""Recolore le style de carte OpenFreeMap à la palette du projet, clair et sombre.

**Pourquoi un script plutôt qu'un style écrit à la main.** Le style amont
(`positron`) compte 55 couches ; le réécrire condamnerait à refaire tout le travail
à chaque évolution de l'amont. Le script, lui, part du style publié et n'y remplace
que les **couleurs**, une par une, selon une table explicite.

**Pourquoi une table explicite et non une transformation teinte-saturation.** Une
formule appliquée en bloc donne un résultat qu'on ne peut ni prévoir ni corriger
point par point : l'eau et les bâtiments ont presque la même clarté chez Positron, et
une rotation de teinte les rendrait indiscernables. La table dit, couleur par
couleur, ce que devient chacune — et le script **échoue** si l'amont en introduit une
qu'elle ne connaît pas, plutôt que de la laisser passer en gris.

**Les etiquettes passent en francais.** Le style amont affiche
`coalesce(name_en, name)` : sur une carte de Marseille, cela donnait « 2ND
ARRONDISSEMENT », « 6TH ARRONDISSEMENT ». On remplace par `coalesce(name:fr, name)`.
La correction vit ici et non dans le JSON produit : celui-ci est **regenere** a
chaque passage, et une retouche a la main disparaitrait au premier `--amont` suivant.

**Deux styles, pas un.** Une carte crème dans une page en thème sombre fait une
lampe-torche au milieu de la nuit — c'est la première chose que montrait la capture
en thème sombre. Les deux styles sortent de la **même** table, paramétrée par une
palette : rien ne peut être recoloré d'un côté et oublié de l'autre, puisque c'est le
même code qui parcourt le même style deux fois.

Le résultat est versionné dans le dépôt : le site ne dépend pas de la disponibilité
de l'amont au moment du rendu, et une modification du style se lit dans un diff.

    uv run python infra/scripts/recolorer-carte.py
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import httpx

AMONT: Final = "https://tiles.openfreemap.org/styles/positron"
DOSSIER: Final = Path("web/public/carte")


@dataclass(frozen=True)
class Palette:
    """Les couleurs d'un thème, telles que la carte les emploie.

    Les valeurs sont recopiées de `web/app/styles/tokens.css` ou dérivées de la même
    famille. `web/tests/unitaires/style-carte.test.ts` relit les deux fichiers et
    échoue s'ils divergent : une palette ne doit pas pouvoir être changée d'un côté
    seulement.
    """

    nom: str
    fond: str
    """Fond de carte, le terrain nu."""
    zone: str
    """Zones bâties, aérodromes : à peine détachées du fond."""
    batiment: str
    chaussee_mineure: str
    chaussee_majeure: str
    halo: str
    """Halo des étiquettes, en rgba : elles se lisent par-dessus n'importe quoi."""
    parc: str
    eau: str
    eau_contour: str
    eau_texte: str
    ligne: str
    """Contours et casings. Décoratif : jamais porteur de sens à lui seul."""
    ligne_rvb: str
    """Les trois composantes de `ligne`, pour les variantes translucides."""
    bordure: str
    """Limites administratives, plus marquées que `ligne`."""
    encre: str
    encre_2: str


CLAIR: Final = Palette(
    nom="clair",
    fond="#f6f1e8",
    zone="#f1ebdf",
    batiment="#ece3d3",
    chaussee_mineure="#fbf7f0",
    chaussee_majeure="#fbf7f0",
    halo="rgba(251,247,240,0.7)",
    parc="#e6e7d8",
    eau="#b9c6cf",
    eau_contour="#c8d2d9",
    eau_texte="#4a5d6e",
    ligne="#ddd2bf",
    ligne_rvb="221,210,191",
    bordure="#878075",
    encre="#2a2420",
    encre_2="#6b6158",
)

SOMBRE: Final = Palette(
    nom="sombre",
    fond="#1c1714",
    zone="#221c18",
    batiment="#26201b",
    # En thème sombre les deux niveaux de voirie sont **distingués** : sur fond clair
    # une route se lit par son casing, sur fond sombre elle se lit par sa clarté, et
    # une chaussée unique rendait les grands axes invisibles au milieu des rues.
    chaussee_mineure="#2b2420",
    chaussee_majeure="#3a312a",
    halo="rgba(28,23,20,0.7)",
    parc="#23271d",
    eau="#1f2a33",
    eau_contour="#2a3641",
    eau_texte="#7d8a97",
    ligne="#3a322c",
    ligne_rvb="58,50,44",
    bordure="#726a64",
    encre="#f2eadf",
    encre_2="#aca69e",
)


def table(p: Palette) -> dict[str, str]:
    """Chaque couleur de l'amont, et ce qu'elle devient dans cette palette.

    Les commentaires disent de quoi il s'agit chez Positron : c'est ce qui permet de
    relire la table.
    """
    return {
        # Fonds et surfaces claires
        "rgb(242,243,240)": p.fond,  # fond de carte
        "rgb(234, 234, 230)": p.zone,  # zones résidentielles
        "rgb(234,234,234)": p.zone,  # zones diverses
        "rgb(234, 234, 234)": p.zone,  # la meme, ecrite avec des espaces chez l amont
        "rgb(234, 234, 229)": p.batiment,  # bâtiments
        "#f8f4f0": p.zone,  # aérodromes
        "#fafafa": p.chaussee_mineure,  # routes mineures
        "hsl(0,0%,98%)": p.chaussee_mineure,  # routes mineures, variante
        "#fff": p.chaussee_majeure,  # chaussée des grands axes
        "#ffffff": p.chaussee_majeure,
        "rgba(255, 255, 255, 1)": p.chaussee_majeure,
        "rgba(255,255,255,0.7)": p.halo,  # halo des étiquettes
        # Verts : parcs et bois. L'olive de la palette, très désaturée.
        "rgb(230, 233, 229)": p.parc,  # parcs
        # Eau : la seule tache franchement colorée de la carte, en ardoise.
        "rgb(194, 200, 202)": p.eau,
        "hsl(195,17%,78%)": p.eau_contour,  # contour de l'eau
        "#495e91": p.eau_texte,  # étiquettes d'eau
        # Lignes : contours, limites, casings de route.
        "rgb(213, 213, 213)": p.ligne,  # casing des autoroutes
        "#dddddd": p.ligne,
        "hsl(0,0%,88%)": p.ligne,
        "hsla(0,0%,85%,0.53)": f"rgba({p.ligne_rvb},0.53)",
        "hsla(0,0%,85%,0.69)": f"rgba({p.ligne_rvb},0.69)",
        "rgb(219, 219, 218)": p.ligne,  # contour des bâtiments
        "rgb(220,224,220)": p.ligne,
        # Gris moyens : limites administratives, contours d'étiquettes.
        "hsl(0,0%,70%)": p.bordure,
        "hsl(0,0%,66%)": p.bordure,
        "hsl(30,0%,62%)": p.bordure,
        # Textes
        "#666": p.encre_2,  # étiquettes secondaires
        "#333": p.encre,  # étiquettes principales
        "#000": p.encre,  # villes
    }


MOTIF_COULEUR: Final = re.compile(r"^(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|hsla?\([^)]*\))$")

#: Ce que l'amont ecrit pour choisir un libelle, et ce qu'on veut a la place.
ETIQUETTE_AMONT: Final = ["coalesce", ["get", "name_en"], ["get", "name"]]
ETIQUETTE_FR: Final = ["coalesce", ["get", "name:fr"], ["get", "name"]]


def franciser(valeur: Any, remplacees: list[int]) -> Any:
    """Remplace le choix de libelle anglais par son equivalent francais.

    On compare l'expression **entiere** plutot que de remplacer la chaine
    « name_en » partout : une substitution textuelle toucherait aussi un champ qui
    s'appellerait `name_entrance`, et laisserait passer une expression de forme
    differente sans le dire. Ici, ce qu'on n'a pas reconnu se compte.
    """
    if valeur == ETIQUETTE_AMONT:
        remplacees.append(1)
        return list(ETIQUETTE_FR)
    if isinstance(valeur, dict):
        return {cle: franciser(sous, remplacees) for cle, sous in valeur.items()}
    if isinstance(valeur, list):
        return [franciser(sous, remplacees) for sous in valeur]
    return valeur


def recolorer(valeur: Any, couleurs: dict[str, str], inconnues: set[str]) -> Any:
    """Remplace récursivement les couleurs, en notant celles qu'on ne connaît pas."""
    if isinstance(valeur, str):
        nu = valeur.strip().lower()
        if MOTIF_COULEUR.match(nu):
            if nu in couleurs:
                return couleurs[nu]
            inconnues.add(nu)
        return valeur
    if isinstance(valeur, dict):
        return {cle: recolorer(sous, couleurs, inconnues) for cle, sous in valeur.items()}
    if isinstance(valeur, list):
        return [recolorer(sous, couleurs, inconnues) for sous in valeur]
    return valeur


def ecrire(style: dict[str, Any], palette: Palette, amont: str, chemin: Path) -> int:
    """Écrit une variante. Renvoie le nombre de couleurs inconnues rencontrées."""
    inconnues: set[str] = set()
    remplacees: list[int] = []
    recolore = dict(style)
    couches = franciser(style["layers"], remplacees)
    if not remplacees:
        print(
            f"[{palette.nom}] aucune etiquette anglaise trouvee : l'amont a change de "
            "forme, les libelles resteraient en anglais.",
            file=sys.stderr,
        )
        return 1
    recolore["layers"] = recolorer(couches, table(palette), inconnues)
    if inconnues:
        # On refuse plutôt que de laisser une couleur de l'amont traverser : une
        # seule suffit à poser un gris froid au milieu d'une carte crème.
        print(
            f"[{palette.nom}] couleurs inconnues de la table, style non ecrit :\n  "
            + "\n  ".join(sorted(inconnues)),
            file=sys.stderr,
        )
        return len(inconnues)

    recolore["name"] = f"Carburant ({palette.nom})"
    recolore["metadata"] = {
        **style.get("metadata", {}),
        "carburant:amont": amont,
        "carburant:palette": palette.nom,
        "carburant:recolore_le": dt.datetime.now(tz=dt.UTC).date().isoformat(),
        "carburant:licence": "OpenFreeMap, données OpenStreetMap sous ODbL",
    }

    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        json.dumps(recolore, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"{chemin} ecrit : {len(recolore['layers'])} couches recolorees, "
        f"{len(remplacees)} etiquettes passees en francais."
    )
    return 0


def principal() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--amont", default=AMONT)
    analyseur.add_argument("--dossier", type=Path, default=DOSSIER)
    arguments = analyseur.parse_args()

    reponse = httpx.get(arguments.amont, timeout=30.0)
    reponse.raise_for_status()
    style: dict[str, Any] = reponse.json()

    manques = 0
    for palette, fichier in ((CLAIR, "carburant.json"), (SOMBRE, "carburant-sombre.json")):
        manques += ecrire(style, palette, arguments.amont, arguments.dossier / fichier)
    return 1 if manques else 0


if __name__ == "__main__":
    raise SystemExit(principal())
