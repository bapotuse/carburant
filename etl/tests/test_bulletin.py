"""Lecture du bulletin petrolier de la Commission europeenne.

Le classeur reel pese 4,5 Mo et l'hote n'est pas joignable depuis l'environnement de
developpement. Ces tests construisent donc un classeur **a la forme reelle**, relevee
le 29/11/2026 depuis un runner GitHub : sept feuilles, colonnes nommees
`FR_price_with_tax_euro95`, pays en ligne dans les feuilles de taxes, prix pour
1 000 litres, dates en numeros de serie Excel.

Ce qu'ils verrouillent est ce qui peut changer sans prevenir : l'ordre des colonnes,
l'unite, et la coherence entre les quatre chiffres.
"""

from __future__ import annotations

import datetime as dt
import io
import zipfile
from typing import Any

import pytest
from carburant_etl.sources.bulletin import (
    BulletinIllisible,
    analyser,
)

# --------------------------------------------------------------- fabrication

ESPACE = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _feuille_xml(lignes: list[list[Any]], partagees: list[str]) -> bytes:
    """Une feuille, avec les chaines dans la table partagee.

    C'est la forme du classeur reel : `t="s"` et un index dans
    `xl/sharedStrings.xml`. Ecrire les chaines en ligne ferait passer le test sans
    exercer le chemin que le vrai fichier emprunte.
    """
    morceaux = [f"<?xml version='1.0' encoding='UTF-8'?><worksheet {ESPACE}><sheetData>"]
    for numero, ligne in enumerate(lignes, start=1):
        morceaux.append(f'<row r="{numero}">')
        for valeur in ligne:
            if valeur is None:
                morceaux.append("<c/>")
            elif isinstance(valeur, (int, float)):
                morceaux.append(f"<c><v>{valeur}</v></c>")
            else:
                if valeur not in partagees:
                    partagees.append(valeur)
                morceaux.append(f'<c t="s"><v>{partagees.index(valeur)}</v></c>')
        morceaux.append("</row>")
    morceaux.append("</sheetData></worksheet>")
    return "".join(morceaux).encode()


def _classeur(feuilles: dict[str, list[list[Any]]]) -> bytes:
    """Un `.xlsx` minimal mais valide : workbook.xml plus une feuille par onglet."""
    tampon = io.BytesIO()
    partagees: list[str] = []
    rendues = {nom: _feuille_xml(lignes, partagees) for nom, lignes in feuilles.items()}
    with zipfile.ZipFile(tampon, "w") as archive:
        entrees = "".join(
            f'<sheet name="{nom}" sheetId="{i}" r:id="rId{i}"/>'
            for i, nom in enumerate(feuilles, start=1)
        )
        archive.writestr(
            "xl/workbook.xml",
            f"<?xml version='1.0'?><workbook {ESPACE} "
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{entrees}</sheets></workbook>",
        )
        chaines = "".join(f"<si><t>{c}</t></si>" for c in partagees)
        archive.writestr(
            "xl/sharedStrings.xml",
            f"<?xml version='1.0'?><sst {ESPACE} count=\"{len(partagees)}\" "
            f'uniqueCount="{len(partagees)}">{chaines}</sst>',
        )
        for numero, rendue in enumerate(rendues.values(), start=1):
            archive.writestr(f"xl/worksheets/sheet{numero}.xml", rendue)
    return tampon.getvalue()


# Le 23 novembre 2026, en numero de serie Excel.
SEMAINE = 46349
PRECEDENTE = 46342
# Le 1er janvier 2026.
DEPUIS = 46023


def _prix(motif: str, euro95: float, diesel: float, lpg: float) -> list[list[Any]]:
    """Une feuille de prix, avec les colonnes d'un autre pays avant celles de la France.

    L'Autriche n'a pas de colonne `_exchange_rate`, la Bulgarie si : c'est
    exactement ce decalage qui interdit de retrouver une colonne par sa position.
    """
    entetes = [
        "Consumer prices",
        "CTR",
        f"AT_{motif}_euro95",
        f"AT_{motif}_diesel",
        f"AT_{motif}_LPG",
        "CTR",
        "BG_exchange_rate",
        f"BG_{motif}_euro95",
        f"BG_{motif}_diesel",
        f"BG_{motif}_LPG",
        "CTR",
        f"FR_{motif}_euro95",
        f"FR_{motif}_diesel",
        f"FR_{motif}_LPG",
    ]
    ligne = [
        SEMAINE, "EU_", 1.0, 1.0, 1.0, "BG_", 1.95, 1.0, 1.0, 1.0, "FR_",
        euro95 * 1000, diesel * 1000, lpg * 1000,
    ]  # fmt: skip
    ancienne = list(ligne)
    ancienne[0] = PRECEDENTE
    # La semaine la plus ancienne d'abord : la lecture doit prendre la plus recente,
    # pas la premiere venue.
    return [entetes, ancienne, ligne]


#: Une date de serie Excel anterieure a DEPUIS, pour les lignes plus anciennes.
PLUS_ANCIEN = DEPUIS - 400
#: Une date posterieure a la semaine des prix : un tarif vote d'avance.
PLUS_TARD = DEPUIS + 4000


def _taxes(
    valeur_euro95: float | str,
    valeur_diesel: float | str,
    valeur_lpg: float | str,
    *,
    lignes_france: list[list[Any]] | None = None,
) -> list[list[Any]]:
    """Une feuille « VAT » ou « Excise duties », a la forme reelle.

    **Ce sont des historiques groupes par pays**, releves le 01/12/2026 sur le vrai
    classeur : le code du pays n'est porte que par la **premiere** ligne de son bloc,
    les suivantes commencent par une cellule vide, l'ordre est **decroissant**, et
    chaque ligne ne remplit que les produits dont le tarif a change ce jour-la.

    La premiere version de cette fixture etait « un pays par ligne ». Elle etait
    d'accord avec le code qui la lisait, et ne prouvait rien : le chargement a
    echoue au premier passage sur les vraies donnees.
    """
    bloc = lignes_france or [
        # La ligne la plus recente ne porte qu'un produit qui ne nous interesse pas
        # (le fioul domestique) : lire cette ligne-la donnerait des cellules vides.
        ["FR_", DEPUIS + 10, "", "", 166.6, "", "", ""],
        ["", DEPUIS, valeur_euro95, valeur_diesel, "", "", "", valeur_lpg],
        ["", PLUS_ANCIEN, 1, 1, "", "", "", 1],
    ]
    return [
        ["Titre"],
        ["CTR"],
        ["", "Since:", "Euro-super 95", "Gas oil", "Heating", "Fuel 1", "Fuel 2", "LPG"],
        ["", "", "1000 l", "1000 l", "1000 l", "t", "t", "1000 l"],
        ["AT_", DEPUIS, 20, 20, 20, 20, 20, 20],
        *bloc,
        # Le pays suivant : sa premiere ligne ferme le bloc de la France. Ses valeurs
        # sont volontairement absurdes, pour qu'on les reconnaisse si elles passent.
        ["IT_", DEPUIS + 20, 9999, 9999, 9999, 9999, 9999, 9999],
        ["", DEPUIS + 15, 9999, 9999, 9999, 9999, 9999, 9999],
    ]


def _bulletin(
    ttc: tuple[float, float, float] = (1.820, 1.750, 0.950),
    accise_eur_l: tuple[float, float, float] = (0.6829, 0.6075, 0.2068),
    tva_pourcent: float = 20.0,
    *,
    lignes_accise: list[list[Any]] | None = None,
) -> bytes:
    """Un classeur coherent : le prix hors taxes est calcule, pas invente.

    `lignes_accise` remplace le bloc francais de la feuille des accises, pour les
    tests qui portent sur la **forme** de cet historique. Les prix, eux, restent
    coherents : sans quoi le garde-fou d'ecart se declencherait avant la propriete
    qu'on veut verifier, et le test passerait pour la mauvaise raison.
    """
    ht = tuple(
        prix - accise - prix * tva_pourcent / (100 + tva_pourcent)
        for prix, accise in zip(ttc, accise_eur_l, strict=True)
    )
    return _classeur(
        {
            "Prices with taxes": _prix("price_with_tax", *ttc),
            "Prices wo taxes": _prix("price_wo_tax", *ht),
            "Consumption": [["rien"]],
            "VAT": _taxes(tva_pourcent, tva_pourcent, tva_pourcent),
            "Excise duties": _taxes(*(v * 1000 for v in accise_eur_l), lignes_france=lignes_accise),
            "Excise duties - components": [["rien"]],
            "Other Indirect Taxes": [["rien"]],
        }
    )


# ------------------------------------------------------------------- lecture


def test_les_trois_carburants_publies_sont_lus() -> None:
    par_code = {c.carburant: c for c in analyser(_bulletin())}
    # Ni SP98, ni E10, ni E85 : le bulletin ne les publie pas, on ne les devine pas.
    assert set(par_code) == {"sp95", "gazole", "gplc"}
    assert par_code["gazole"].prix_ttc_eur_l == pytest.approx(1.750)
    assert par_code["gazole"].accise_eur_l == pytest.approx(0.6075)
    assert par_code["gazole"].tva_taux == pytest.approx(0.20)


def test_la_semaine_retenue_est_la_plus_recente() -> None:
    # Le classeur contient deux semaines ; la lecture doit prendre la derniere, pas
    # la premiere ligne venue.
    composition = analyser(_bulletin())[0]
    assert composition.semaine == dt.date(2026, 11, 23)
    assert composition.accise_depuis == dt.date(2026, 1, 1)


def test_les_prix_sont_ramenes_au_litre() -> None:
    # Le bulletin publie pour 1 000 litres. Un oubli de division donnerait un
    # gazole a 1 750 euros le litre, ce qu'aucun test de forme ne verrait.
    composition = next(c for c in analyser(_bulletin()) if c.carburant == "gazole")
    assert 0.5 < composition.prix_ttc_eur_l < 5
    assert 0.1 < composition.accise_eur_l < 1


def test_les_quatre_parts_retombent_sur_le_prix_affiche() -> None:
    for composition in analyser(_bulletin()):
        somme = composition.produit_eur_l + composition.accise_eur_l + composition.tva_eur_l
        assert somme == pytest.approx(composition.prix_ttc_eur_l, abs=1e-9)
        # Et la part « produit » colle au prix hors taxes publie.
        assert composition.ecart_centimes < 0.01


def test_la_tva_porte_sur_le_prix_accise_comprise() -> None:
    # Erreur classique : appliquer 20 % au prix hors taxes seul. Sur un gazole a
    # 1,750 EUR, cela donnerait 0,2135 au lieu de 0,2917 -- huit centimes d'ecart.
    composition = next(c for c in analyser(_bulletin()) if c.carburant == "gazole")
    assert composition.tva_eur_l == pytest.approx(1.750 * 0.2 / 1.2)
    assert composition.tva_eur_l != pytest.approx(composition.prix_ht_eur_l * 0.2)


def test_une_colonne_de_la_france_absente_est_refusee() -> None:
    feuilles = {
        "Prices with taxes": _prix("price_with_tax", 1.8, 1.7, 0.9),
        "Prices wo taxes": _prix("price_wo_tax", 1.0, 1.0, 0.5),
        "VAT": _taxes(20, 20, 20),
        "Excise duties": _taxes(682.9, 607.5, 206.8),
    }
    feuilles["Prices with taxes"][0][11] = "FR_price_with_tax_autre_chose"
    with pytest.raises(BulletinIllisible, match="FR_price_with_tax_euro95"):
        analyser(_classeur(feuilles))


def test_une_feuille_manquante_est_refusee() -> None:
    with pytest.raises(BulletinIllisible, match="Excise duties"):
        analyser(
            _classeur(
                {
                    "Prices with taxes": _prix("price_with_tax", 1.8, 1.7, 0.9),
                    "Prices wo taxes": _prix("price_wo_tax", 1.0, 1.0, 0.5),
                    "VAT": _taxes(20, 20, 20),
                }
            )
        )


def test_le_tarif_courant_est_la_derniere_valeur_non_vide_de_sa_colonne() -> None:
    """Chaque ligne ne porte que les produits qui ont change ce jour-la.

    La ligne la plus recente du bloc francais ne remplit que le fioul domestique :
    lire **cette ligne** donnerait des cellules vides pour nos trois carburants.
    C'est exactement ce qui a fait echouer le chargement du 01/12/2026.
    """
    par_code = {c.carburant: c for c in analyser(_bulletin())}
    assert par_code["gazole"].accise_eur_l == pytest.approx(0.6075)
    assert par_code["sp95"].accise_eur_l == pytest.approx(0.6829)
    # Et c'est bien la valeur de DEPUIS, pas celle de la ligne plus ancienne.
    assert par_code["gazole"].accise_depuis == dt.date(2026, 1, 1)


def test_un_tarif_vote_a_l_avance_ne_s_applique_pas() -> None:
    """Un tarif qui entre en vigueur apres la semaine des prix ne la decompose pas."""
    classeur = _bulletin(
        lignes_accise=[
            # Vote d'avance : 900 EUR/1000 L a partir d'une date lointaine. S'il
            # etait retenu, l'ecart avec le prix hors taxes ferait echouer la lecture.
            ["FR_", PLUS_TARD, 900, 900, "", "", "", 900],
            ["", DEPUIS, 682.9, 607.5, "", "", "", 206.8],
        ]
    )
    par_code = {c.carburant: c for c in analyser(classeur)}
    assert par_code["gazole"].accise_eur_l == pytest.approx(0.6075)
    assert par_code["gazole"].accise_depuis == dt.date(2026, 1, 1)


def test_l_ordre_des_lignes_de_l_historique_n_importe_pas() -> None:
    """Le classeur ecrit l'histoire du plus recent au plus ancien. Rien ne le garantit.

    Le code retient la date la plus **grande**, pas la premiere ligne rencontree. Ce
    test retourne le bloc : la reponse doit etre la meme. Sans lui, « prendre la
    premiere ligne non vide » passerait -- les deux coincident dans l'autre sens.
    """
    descendant = [
        ["FR_", DEPUIS, 682.9, 607.5, "", "", "", 206.8],
        ["", PLUS_ANCIEN, 1, 1, "", "", "", 1],
    ]
    montant = [
        ["FR_", PLUS_ANCIEN, 1, 1, "", "", "", 1],
        ["", DEPUIS, 682.9, 607.5, "", "", "", 206.8],
    ]
    attendu = {c.carburant: c.accise_eur_l for c in analyser(_bulletin(lignes_accise=descendant))}
    obtenu = {c.carburant: c.accise_eur_l for c in analyser(_bulletin(lignes_accise=montant))}
    assert obtenu == attendu
    assert obtenu["gazole"] == pytest.approx(0.6075)


def test_un_produit_sans_accise_publiee_n_est_pas_devine() -> None:
    """Le bulletin ne publie aucun tarif d'accise GPL pour la France.

    La page affiche alors les carburants qu'elle sait decomposer, et se tait sur
    l'autre. Une part de taxe devinee est une part fausse.
    """
    classeur = _bulletin(
        lignes_accise=[
            # Colonne du GPL (indice 7) vide sur toutes les lignes, comme en vrai.
            ["FR_", DEPUIS, 682.9, 607.5, "", "", "", ""],
        ]
    )
    codes = {c.carburant for c in analyser(classeur)}
    assert codes == {"sp95", "gazole"}


def test_le_bloc_d_un_pays_s_arrete_au_pays_suivant() -> None:
    """Les lignes du pays suivant ne doivent jamais etre lues comme les notres.

    La fixture met 9 999 chez le pays d'apres : si le bloc debordait, l'ecart entre
    les parts et le prix hors taxes ferait echouer la lecture -- et sinon, on le
    verrait ici.
    """
    for composition in analyser(_bulletin()):
        assert composition.accise_eur_l < 1


def test_une_decomposition_incoherente_est_refusee() -> None:
    """Si le classeur change d'unite ou de forme, on refuse au lieu de publier faux.

    Ici le prix hors taxes publie ne correspond plus a la difference : c'est ce qui
    arriverait si la Commission passait les accises a l'hectolitre.
    """
    feuilles = {
        "Prices with taxes": _prix("price_with_tax", 1.820, 1.750, 0.950),
        "Prices wo taxes": _prix("price_wo_tax", 1.0, 1.0, 0.5),
        "VAT": _taxes(20, 20, 20),
        "Excise duties": _taxes(682.9, 607.5, 206.8),
    }
    with pytest.raises(BulletinIllisible, match="s'ecarte de"):
        analyser(_classeur(feuilles))


# ------------------------------------------------------------- l'historisation
import os  # noqa: E402
import uuid  # noqa: E402
from collections.abc import Iterator  # noqa: E402

import psycopg  # noqa: E402
from carburant_etl.chargement.fiscalite import charger  # noqa: E402
from carburant_etl.chargement.migrations import appliquer  # noqa: E402
from carburant_etl.chargement.staging import ouvrir  # noqa: E402
from carburant_etl.sources.bulletin import Composition  # noqa: E402

URL = os.environ.get("DATABASE_URL")
sans_base = pytest.mark.skipif(not URL, reason="DATABASE_URL absente")


@pytest.fixture
def base() -> Iterator[str]:
    assert URL
    nom = f"carburant_bull_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(URL, autocommit=True) as administration:
        administration.execute(f'CREATE DATABASE "{nom}"')
    url_test = URL.rsplit("/", 1)[0] + f"/{nom}"
    try:
        appliquer(url_test)
        yield url_test
    finally:
        with psycopg.connect(URL, autocommit=True) as administration:
            administration.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (nom,),
            )
            administration.execute(f'DROP DATABASE IF EXISTS "{nom}"')


def _composition(semaine: dt.date = dt.date(2026, 11, 23)) -> Composition:
    return Composition(
        carburant="gazole",
        semaine=semaine,
        prix_ttc_eur_l=1.75,
        prix_ht_eur_l=0.8508,
        accise_eur_l=0.6075,
        accise_depuis=dt.date(2026, 1, 1),
        tva_taux=0.20,
    )


@pytest.mark.integration
@sans_base
def test_recharger_la_meme_semaine_ne_cree_pas_de_doublon(base: str) -> None:
    connexion = ouvrir(base)
    try:
        premier = charger(connexion, [_composition()], "https://energy.ec.europa.eu/...")
        second = charger(connexion, [_composition()], "https://energy.ec.europa.eu/...")
        with connexion.cursor() as curseur:
            curseur.execute("SELECT count(*) FROM marts.ref_composition_prix")
            total = curseur.fetchone()
    finally:
        connexion.close()
    assert premier.nouvelles == 1
    assert second.nouvelles == 0 and second.deja_connues == 1
    assert total is not None and total[0] == 1


@pytest.mark.integration
@sans_base
def test_une_nouvelle_semaine_n_efface_pas_la_precedente(base: str) -> None:
    """Un chiffre publie la semaine derniere doit rester explicable."""
    connexion = ouvrir(base)
    try:
        charger(connexion, [_composition(dt.date(2026, 11, 16))], "https://ec.europa.eu/...")
        charger(connexion, [_composition(dt.date(2026, 11, 23))], "https://ec.europa.eu/...")
        with connexion.cursor() as curseur:
            curseur.execute("SELECT count(*) FROM marts.ref_composition_prix")
            total = curseur.fetchone()
            # La vue ne rend que la derniere.
            curseur.execute("SELECT semaine FROM marts.composition_prix_courante")
            courante = curseur.fetchone()
    finally:
        connexion.close()
    assert total is not None and total[0] == 2
    assert courante is not None and courante[0] == dt.date(2026, 11, 23)
