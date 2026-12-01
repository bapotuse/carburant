"""Composition d'un litre, depuis le bulletin petrolier de la Commission europeenne.

**Pourquoi cette source et pas Legifrance.** Il faut quatre chiffres pour decomposer
un litre : le prix TTC, le tarif d'accise, le taux de TVA, et le prix hors taxes.
Legifrance porte le tarif d'accise, mais refuse les robots (403, verifie le
29/11/2026 depuis un runner GitHub, pas seulement depuis l'environnement de
developpement). Le bulletin petrolier hebdomadaire de la Commission porte les
**quatre**, par Etat membre, dans un seul classeur, et il est publie chaque semaine.

Le classeur a sept feuilles ; quatre nous interessent :

- `Prices with taxes` : prix a la consommation, colonnes `FR_price_with_tax_*`
- `Prices wo taxes` : le meme, hors droits et taxes, `FR_price_wo_tax_*`
- `VAT` : le taux de TVA par produit
- `Excise duties` : le tarif d'accise par produit

Les prix et les accises sont **pour 1 000 litres** ; on ramene au litre.

**Les deux feuilles de taxes sont des historiques groupes par pays**, et non « un
pays par ligne ». Le code du pays n'est porte que par la premiere ligne de son bloc,
l'ordre est decroissant, et chaque ligne ne remplit que les produits dont le tarif a
change ce jour-la -- les autres cellules sont vides. Le tarif courant d'un produit
est donc la derniere valeur non vide de **sa colonne**, pas la valeur lue sur la
ligne la plus recente. Lu autrement, le chargement s'arrete sur une cellule vide,
ce qui est arrive le 01/12/2026, au premier passage sur les vraies donnees.

**Trois carburants.** Le bulletin a une colonne pour l'Euro-super 95, le gazole et
le GPL, et les trois sont decomposes -- verifie en production le 01/12/2026 :
0,6902, 0,6075 et 0,1154 EUR/L d'accise, somme des parts exacte au centieme de
centime. Le SP98, le E10 et le E85 n'ont pas de colonne : on ne les devine pas, on
ne les publie pas. Un tarif d'accise devine est un tarif faux.

Si une colonne venait a ne plus etre renseignee pour la France, le carburant sort du
resultat avec un avertissement, plutot que de faire echouer tout le chargement sur
une cellule vide -- ce qui est arrive le 01/12/2026, avant la correction.

**Aucune dependance ajoutee.** Un `.xlsx` est un zip de XML : la bibliotheque
standard suffit, et `openpyxl` ne se justifie pas pour un fichier par semaine.
"""

from __future__ import annotations

import datetime as dt
import io
import logging
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from typing import Final

import httpx

from carburant_etl.carburants import CodeCarburant

journal = logging.getLogger("carburant.bulletin")

URL: Final = (
    "https://energy.ec.europa.eu/document/download/"
    "906e60ca-8b6a-44e7-8589-652854d2fd3f_en"
    "?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx"
)
"""Le classeur d'historique, repere le 29/11/2026 sur la page du bulletin."""

PAGE_SOURCE: Final = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"

PAYS: Final = "FR"

ESPACE: Final = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

#: Produit du bulletin -> notre code de carburant. Les trois seuls publies.
PRODUITS: Final[dict[str, CodeCarburant]] = {
    "euro95": "sp95",
    "diesel": "gazole",
    "LPG": "gplc",
}

#: Position du produit dans les feuilles « VAT » et « Excise duties », qui sont
#: organisees en colonnes fixes et non par nom de colonne.
COLONNE_PRODUIT: Final[dict[str, int]] = {"euro95": 2, "diesel": 3, "LPG": 7}

#: Epoque des numeros de serie d'Excel. 1899-12-30 et non 12-31 : Excel considere
#: 1900 comme bissextile, ce qu'elle n'est pas, et l'usage est de compenser ici.
EPOQUE: Final = dt.date(1899, 12, 30)

#: Au-dela, la somme « hors taxes + accise + TVA » ne retombe plus sur le prix TTC
#: et il se passe quelque chose qu'on n'a pas compris. En centimes par litre.
ECART_TOLERE_CENTIMES: Final = 1.0


class BulletinIllisible(RuntimeError):
    """Le classeur n'a pas la forme attendue. On refuse plutot que de deviner."""


@dataclass(frozen=True, slots=True)
class Composition:
    """La composition d'un litre, pour un carburant et une semaine."""

    carburant: CodeCarburant
    semaine: dt.date
    """Date du releve hebdomadaire."""
    prix_ttc_eur_l: float
    prix_ht_eur_l: float
    """Prix hors droits et taxes, tel que publie par la Commission."""
    accise_eur_l: float
    accise_depuis: dt.date | None
    """Date d'entree en vigueur du tarif d'accise, telle que publiee."""
    tva_taux: float
    """0.20 pour 20 %."""

    @property
    def tva_eur_l(self) -> float:
        """La TVA porte sur le prix **accise comprise** : elle se deduit du TTC."""
        return self.prix_ttc_eur_l * self.tva_taux / (1 + self.tva_taux)

    @property
    def produit_eur_l(self) -> float:
        """Produit, raffinage et distribution : ce qui reste une fois les taxes otees.

        Obtenu **par difference** et non repris du prix hors taxes publie, pour que
        les quatre parts retombent exactement sur le prix affiche. L'ecart avec le
        prix hors taxes publie est mesure par `ecart_centimes`.
        """
        return self.prix_ttc_eur_l - self.accise_eur_l - self.tva_eur_l

    @property
    def ecart_centimes(self) -> float:
        """Ecart entre notre part « produit » et le prix hors taxes publie."""
        return abs(self.produit_eur_l - self.prix_ht_eur_l) * 100


def _cellules(feuille: ET.Element, partagees: list[str]) -> list[list[str]]:
    """Les lignes d'une feuille, en texte."""
    lignes: list[list[str]] = []
    for ligne in feuille.iter(f"{ESPACE}row"):
        cellules: list[str] = []
        for cellule in ligne.findall(f"{ESPACE}c"):
            valeur = cellule.find(f"{ESPACE}v")
            texte = (valeur.text or "") if valeur is not None else ""
            if cellule.get("t") == "s" and texte.isdigit():
                texte = partagees[int(texte)]
            cellules.append(texte)
        lignes.append(cellules)
    return lignes


def _feuilles(contenu: bytes) -> dict[str, list[list[str]]]:
    """Le classeur, feuille par feuille, en texte brut."""
    with zipfile.ZipFile(io.BytesIO(contenu)) as archive:
        partagees: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            racine = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            partagees = ["".join(n.itertext()) for n in racine.findall(f"{ESPACE}si")]
        classeur = ET.fromstring(archive.read("xl/workbook.xml"))
        noms = [f.get("name") or "?" for f in classeur.iter(f"{ESPACE}sheet")]
        fichiers = sorted(n for n in archive.namelist() if n.startswith("xl/worksheets/sheet"))
        if len(fichiers) < len(noms):
            raise BulletinIllisible(
                f"{len(noms)} feuilles declarees, {len(fichiers)} trouvees dans l'archive"
            )
        return {
            nom: _cellules(ET.fromstring(archive.read(fichier)), partagees)
            for nom, fichier in zip(noms, fichiers, strict=False)
        }


def _date(serie: str) -> dt.date:
    """Un numero de serie Excel, en date."""
    return EPOQUE + dt.timedelta(days=int(float(serie)))


def _prix_par_produit(lignes: list[list[str]], motif: str) -> tuple[dt.date, dict[str, float]]:
    """La derniere semaine publiee, et le prix de chaque produit francais.

    Les colonnes sont retrouvees **par leur nom** et non par leur position : certains
    pays ont une colonne `_exchange_rate` de plus, qui decale tout ce qui suit.
    """
    if not lignes:
        raise BulletinIllisible(f"feuille vide pour « {motif} »")
    entetes = lignes[0]
    indices: dict[str, int] = {}
    for produit in PRODUITS:
        nom = f"{PAYS}_{motif}_{produit}"
        if nom not in entetes:
            raise BulletinIllisible(f"colonne « {nom} » absente du bulletin")
        indices[produit] = entetes.index(nom)

    meilleure: tuple[dt.date, dict[str, float]] | None = None
    for ligne in lignes[1:]:
        if not ligne or not ligne[0] or not ligne[0].replace(".", "", 1).isdigit():
            continue
        valeurs: dict[str, float] = {}
        for produit, indice in indices.items():
            if indice >= len(ligne) or not ligne[indice]:
                break
            valeurs[produit] = float(ligne[indice]) / 1000.0
        if len(valeurs) != len(indices):
            continue
        jour = _date(ligne[0])
        if meilleure is None or jour > meilleure[0]:
            meilleure = (jour, valeurs)
    if meilleure is None:
        raise BulletinIllisible(f"aucune semaine complete pour « {motif} »")
    return meilleure


def _bloc_du_pays(lignes: list[list[str]], feuille: str) -> list[list[str]]:
    """Les lignes de la France dans une feuille « VAT » ou « Excise duties ».

    **Ces feuilles ne sont pas « un pays par ligne ».** Ce sont des historiques
    groupes par pays : le code du pays n'apparait que sur la **premiere** ligne de
    son bloc, et les suivantes commencent par une cellule vide. Lu autrement, on
    prend une ligne au hasard dans l'histoire d'un tarif.
    """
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
    if not bloc:
        raise BulletinIllisible(f"la France est absente de la feuille « {feuille} »")
    return bloc


def _en_vigueur(
    lignes: list[list[str]], feuille: str, colonne: int, au: dt.date
) -> tuple[float, dt.date] | None:
    """Le tarif en vigueur a une date, pour une colonne, et depuis quand.

    **Chaque ligne ne porte que les produits dont le tarif a change ce jour-la** :
    les autres cellules sont vides. Le tarif courant d'un produit est donc la
    derniere valeur non vide de sa colonne, et non la valeur lue sur la ligne la
    plus recente -- qui est presque toujours vide pour lui.

    Les lignes posterieures a `au` sont ecartees : un tarif vote d'avance ne
    s'applique pas a la semaine qu'on decompose.

    Renvoie `None` si la colonne n'a jamais ete renseignee pour ce pays. C'est le
    cas du GPL en France, et on prefere ne rien publier a deviner un tarif.
    """
    meilleure: tuple[float, dt.date] | None = None
    for ligne in _bloc_du_pays(lignes, feuille):
        if len(ligne) <= max(1, colonne) or not ligne[1] or not ligne[colonne]:
            continue
        try:
            depuis = _date(ligne[1])
        except ValueError:
            continue
        if depuis > au:
            continue
        if meilleure is None or depuis > meilleure[1]:
            meilleure = (float(ligne[colonne]), depuis)
    return meilleure


def analyser(contenu: bytes) -> list[Composition]:
    """Les compositions du dernier releve, pour les trois carburants publies."""
    feuilles = _feuilles(contenu)
    for attendue in ("Prices with taxes", "Prices wo taxes", "VAT", "Excise duties"):
        if attendue not in feuilles:
            raise BulletinIllisible(
                f"feuille « {attendue} » absente ; feuilles presentes : {sorted(feuilles)}"
            )

    semaine, ttc = _prix_par_produit(feuilles["Prices with taxes"], "price_with_tax")
    _, ht = _prix_par_produit(feuilles["Prices wo taxes"], "price_wo_tax")

    compositions: list[Composition] = []
    for produit, carburant in PRODUITS.items():
        colonne = COLONNE_PRODUIT[produit]
        tva = _en_vigueur(feuilles["VAT"], "VAT", colonne, semaine)
        droit = _en_vigueur(feuilles["Excise duties"], "Excise duties", colonne, semaine)
        if tva is None or droit is None:
            # Le bulletin ne publie pas le tarif d'accise du GPL pour la France. On
            # le dit et on passe : une part de taxe devinee est une part fausse, et
            # la page affiche les carburants qu'elle sait decomposer.
            journal.warning(
                "%s : pas de %s publie pour la France, carburant non decompose",
                carburant,
                "TVA" if tva is None else "tarif d'accise",
            )
            continue
        taux = tva[0] / 100.0
        accise, depuis = droit[0] / 1000.0, droit[1]
        composition = Composition(
            carburant=carburant,
            semaine=semaine,
            prix_ttc_eur_l=ttc[produit],
            prix_ht_eur_l=ht[produit],
            accise_eur_l=accise,
            accise_depuis=depuis,
            tva_taux=taux,
        )
        if composition.ecart_centimes > ECART_TOLERE_CENTIMES:
            raise BulletinIllisible(
                f"{carburant} : la somme des parts s'ecarte de "
                f"{composition.ecart_centimes:.2f} centime(s) du prix hors taxes publie "
                f"({composition.produit_eur_l:.4f} contre {composition.prix_ht_eur_l:.4f}). "
                "Le classeur a change de forme ou d'unite."
            )
        compositions.append(composition)
    if not compositions:
        # Aucun carburant decomposable : le classeur a change de forme. On refuse,
        # plutot que de vider la page en silence a la prochaine execution.
        raise BulletinIllisible(
            "aucun carburant n'a pu etre decompose : ni TVA ni accise trouvees pour "
            f"{', '.join(PRODUITS)}"
        )
    return compositions


def recuperer(user_agent: str, url: str = URL) -> list[Composition]:
    """Telecharge le classeur et en tire les compositions."""
    journal.info("telechargement du bulletin petrolier")
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        reponse = client.get(url, headers={"User-Agent": user_agent})
        reponse.raise_for_status()
    journal.info("bulletin : %.1f Mo", len(reponse.content) / 1_048_576)
    return analyser(reponse.content)
