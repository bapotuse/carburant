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
- `VAT` : le taux de TVA par produit, une ligne par pays
- `Excise duties` : le tarif d'accise par produit, une ligne par pays

Les prix et les accises sont **pour 1 000 litres** ; on ramene au litre.

**Trois carburants seulement.** Le bulletin publie l'Euro-super 95, le gazole et le
GPL. Ni le SP98, ni le E10, ni le E85 n'y figurent : on ne les deduit pas, on ne les
publie pas. Un tarif d'accise devine est un tarif faux.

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


def _ligne_du_pays(lignes: list[list[str]], feuille: str) -> list[str]:
    """La ligne de la France dans une feuille « un pays par ligne »."""
    for ligne in lignes:
        if ligne and ligne[0].strip() == f"{PAYS}_":
            return ligne
    raise BulletinIllisible(f"la France est absente de la feuille « {feuille} »")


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

    tva_ligne = _ligne_du_pays(feuilles["VAT"], "VAT")
    accise_ligne = _ligne_du_pays(feuilles["Excise duties"], "Excise duties")
    depuis: dt.date | None = None
    if len(accise_ligne) > 1 and accise_ligne[1].replace(".", "", 1).isdigit():
        depuis = _date(accise_ligne[1])

    compositions: list[Composition] = []
    for produit, carburant in PRODUITS.items():
        colonne = COLONNE_PRODUIT[produit]
        if colonne >= len(tva_ligne) or colonne >= len(accise_ligne):
            raise BulletinIllisible(f"colonne {colonne} absente pour « {produit} »")
        taux = float(tva_ligne[colonne]) / 100.0
        accise = float(accise_ligne[colonne]) / 1000.0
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
    return compositions


def recuperer(user_agent: str, url: str = URL) -> list[Composition]:
    """Telecharge le classeur et en tire les compositions."""
    journal.info("telechargement du bulletin petrolier")
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        reponse = client.get(url, headers={"User-Agent": user_agent})
        reponse.raise_for_status()
    journal.info("bulletin : %.1f Mo", len(reponse.content) / 1_048_576)
    return analyser(reponse.content)
