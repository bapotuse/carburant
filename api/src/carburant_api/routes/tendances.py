"""`/v1/tendances` et `/v1/empreinte` : les séries et l'empreinte carbone.

Les deux lisent des tables calculées par l'ETL plutôt que de recalculer à la volée.
Une moyenne ne doit pas dépendre de qui la demande ni de quand.
"""

from __future__ import annotations

import os
from typing import Annotated, Final

from fastapi import APIRouter, Query, Request, Response, status

from carburant_api.cache import poser_entetes
from carburant_api.erreurs import BASE_TYPE, ProblemeAPI
from carburant_api.requetes.composition import composition as lire_composition
from carburant_api.requetes.departements import departements as lire_departements
from carburant_api.requetes.tendances import (
    JOURS_MAX,
    RechercheTendance,
    facteurs_emission,
    serie,
)
from carburant_api.schemas.tendances import (
    CompositionCarburant,
    Departement,
    Empreinte,
    FacteurEmission,
    PartPrix,
    PointSerie,
    ReponseComparaison,
    ReponseComposition,
    ReponseDepartements,
    ReponseEmpreinte,
    ReponseTendance,
)

routeur = APIRouter(tags=["tendances"])

CARBURANTS: Final = ("gazole", "sp95", "e10", "sp98", "e85", "gplc")

DIMENSIONS: Final = ("france", "departement", "reseau")

LITRES_MAX: Final = 500.0


def _duree_cache_tendances() -> int:
    """Une heure : les agrégats ne bougent qu'une fois par jour."""
    return int(os.environ.get("API_CACHE_TENDANCES_SECONDES", "3600"))


def _verifier_carburant(carburant: str) -> None:
    if carburant not in CARBURANTS:
        raise ProblemeAPI(
            statut=status.HTTP_422_UNPROCESSABLE_CONTENT,
            titre="Carburant inconnu",
            detail=f"« {carburant} » n'existe pas. Valeurs acceptées : {', '.join(CARBURANTS)}.",
            type_=f"{BASE_TYPE}#carburant-inconnu",
        )


@routeur.get(
    "/tendances",
    summary="Évolution du prix d'un carburant",
    description=(
        "Série journalière du prix d'un carburant, en France, dans un département ou "
        "sur un reseau.\n\n"
        "**Ces moyennes portent sur les prix en vigueur chaque jour, pas sur les seuls "
        "prix modifiés ce jour-la.** La distinction n'est pas un détail : le flux ne "
        "publie que les changements, et moyenner les changements reviendrait à ne "
        "compter que les stations qui bougent souvent leurs prix.\n\n"
        "Sont écartés du calcul les prix atypiques, les prix périmés et les carburants "
        "en rupture. Le champ `exclus` compte les prix atypiques écartés : un agrégat "
        "doit dire sur quoi il ne porte pas.\n\n"
        "Les premiers jours d'une période amorcée reposent sur un historique encore "
        "incomplet : leur champ `stations` est nettement plus bas, c'est à cela qu'on "
        "les reconnait."
    ),
    response_model=ReponseTendance,
)
async def tendances(
    requete: Request,
    reponse: Response,
    carburant: Annotated[
        str, Query(description=f"Un des {', '.join(CARBURANTS)}.", examples=["gazole"])
    ],
    departement: Annotated[
        str | None,
        Query(
            description="Code département (`13`, `2A`). Absent : la France entière.",
            examples=["13"],
        ),
    ] = None,
    reseau: Annotated[
        str | None,
        Query(
            description="`autoroute` ou `route`. Incompatible avec `departement`.",
            examples=["autoroute"],
        ),
    ] = None,
    jours: Annotated[
        int, Query(ge=1, le=JOURS_MAX, description="Profondeur de la série.", examples=[90])
    ] = 90,
) -> ReponseTendance:
    """La série journalière demandée."""
    _verifier_carburant(carburant)
    if departement is not None and reseau is not None:
        raise ProblemeAPI(
            statut=status.HTTP_422_UNPROCESSABLE_CONTENT,
            titre="Deux découpages demandés",
            detail=(
                "`departement` et `reseau` s'excluent : une série porte sur un seul "
                "découpage à la fois."
            ),
            type_=f"{BASE_TYPE}#decoupages-incompatibles",
        )
    if reseau is not None and reseau not in ("autoroute", "route"):
        raise ProblemeAPI(
            statut=status.HTTP_422_UNPROCESSABLE_CONTENT,
            titre="Réseau inconnu",
            detail="`reseau` accepte « autoroute » ou « route ».",
            type_=f"{BASE_TYPE}#reseau-inconnu",
        )

    if departement is not None:
        dimension, valeur = "departement", departement.upper()
    elif reseau is not None:
        dimension, valeur = "reseau", reseau
    else:
        dimension, valeur = "france", ""

    lignes = await serie(
        requete.app.state.pool,
        RechercheTendance(carburant=carburant, dimension=dimension, valeur=valeur, jours=jours),
    )
    corps = ReponseTendance(
        carburant=carburant,
        dimension=dimension,
        valeur=valeur,
        jours=jours,
        points=[
            PointSerie(
                jour=ligne["jour"],
                stations=ligne["stations"],
                exclus=ligne["exclus"],
                prix_min_eur_l=float(ligne["prix_min"]),
                prix_median_eur_l=float(ligne["prix_median"]),
                prix_moyen_eur_l=float(ligne["prix_moyen"]),
                prix_max_eur_l=float(ligne["prix_max"]),
            )
            for ligne in lignes
        ],
    )
    poser_entetes(reponse, corps, max_age=_duree_cache_tendances())
    return corps


def _en_facteur(ligne: dict[str, object]) -> FacteurEmission:
    libelle = str(ligne["nom_base"])
    if ligne["nom_attribut"]:
        libelle = f"{libelle} / {ligne['nom_attribut']}"
    return FacteurEmission(
        carburant=str(ligne["carburant"]),
        valeur_kg_co2e_par_litre=float(ligne["valeur"]),  # type: ignore[arg-type]
        unite=str(ligne["unite"]),
        libelle_ademe=libelle,
        localisation=str(ligne["localisation"]) if ligne["localisation"] else None,
        statut=str(ligne["statut"]) if ligne["statut"] else None,
        periode_validite=str(ligne["periode_validite"]) if ligne["periode_validite"] else None,
        version_base=str(ligne["version_base"]),
        url=str(ligne["url"]),
    )


@routeur.get(
    "/empreinte",
    summary="Empreinte carbone d'un plein",
    description=(
        "Multiplie un volume par le facteur d'émission du carburant, tel que publié "
        "par la Base Carbone de l'ADEME.\n\n"
        "**Le facteur est rendu avec sa provenance complète** : libellé exact de "
        "l'ADEME, périmètre, période de validité, version du jeu et URL. Un chiffre "
        "d'empreinte carbone sans sa source ne vaut rien."
    ),
    response_model=ReponseEmpreinte,
    responses={
        422: {"description": "Carburant inconnu, ou volume hors bornés."},
        503: {
            "description": (
                "Aucun facteur d'émission n'est charge pour ce carburant. On refuse "
                "plutôt que d'inventer un chiffre d'empreinte carbone."
            )
        },
    },
)
async def empreinte(
    requete: Request,
    reponse: Response,
    carburant: Annotated[
        str, Query(description=f"Un des {', '.join(CARBURANTS)}.", examples=["gazole"])
    ],
    litres: Annotated[
        float, Query(gt=0, le=LITRES_MAX, description="Volume du plein.", examples=[40.0])
    ] = 40.0,
) -> ReponseEmpreinte:
    """L'empreinte d'un plein, et d'ou vient le facteur."""
    _verifier_carburant(carburant)
    lignes = await facteurs_emission(requete.app.state.pool, carburant)
    if not lignes:
        raise ProblemeAPI(
            statut=status.HTTP_503_SERVICE_UNAVAILABLE,
            titre="Facteur d'émission indisponible",
            detail=(
                "Aucun facteur d'émission n'est chargé pour ce carburant. "
                "La commande `etl facteurs` n'a pas encore tourné."
            ),
            type_=f"{BASE_TYPE}#facteur-absent",
        )
    facteur = _en_facteur(lignes[0])
    corps = ReponseEmpreinte(
        carburant=carburant,
        litres=litres,
        co2_kg=round(facteur.valeur_kg_co2e_par_litre * litres, 2),
        facteur=facteur,
    )
    poser_entetes(reponse, corps, max_age=_duree_cache_tendances())
    return corps


@routeur.get(
    "/empreinte/comparaison",
    summary="Empreinte comparée des six carburants",
    description=(
        "Le même volume, dans les six carburants, pour voir ce que change le choix du "
        "carburant. Attention : comparer litre pour litre n'est pas comparer kilomètre "
        "pour kilomètre -- un véhicule ne consomme pas le même volume d'E85 que de "
        "gazole. Le champ `avertissement` le rappelle."
    ),
    response_model=ReponseComparaison,
    responses={
        422: {"description": "Volume hors bornés."},
        503: {
            "description": (
                "Aucun facteur d'émission n'est charge. On refuse plutôt que "
                "d'inventer un chiffre d'empreinte carbone."
            )
        },
    },
)
async def comparaison(
    requete: Request,
    reponse: Response,
    litres: Annotated[
        float, Query(gt=0, le=LITRES_MAX, description="Volume compare.", examples=[40.0])
    ] = 40.0,
) -> ReponseComparaison:
    """Les six carburants, au même volume."""
    lignes = await facteurs_emission(requete.app.state.pool)
    if not lignes:
        raise ProblemeAPI(
            statut=status.HTTP_503_SERVICE_UNAVAILABLE,
            titre="Facteurs d'émission indisponibles",
            detail="Aucun facteur n'est chargé. La commande `etl facteurs` n'a pas tourné.",
            type_=f"{BASE_TYPE}#facteur-absent",
        )
    empreintes = [
        Empreinte(
            carburant=str(ligne["carburant"]),
            co2_kg=round(float(ligne["valeur"]) * litres, 2),
            facteur_kg_co2e_par_litre=float(ligne["valeur"]),
        )
        for ligne in lignes
    ]
    corps = ReponseComparaison(
        litres=litres,
        empreintes=sorted(empreintes, key=lambda e: e.co2_kg),
        source=_en_facteur(lignes[0]).version_base,
        # Pas de chiffre ici tant qu'il n'est pas source : la surconsommation de
        # l'E85 est réelle et connue, mais l'annoncer en pourcentage demanderait une
        # référence. Voir docs/a-verifier.md.
        avertissement=(
            "Comparaison à volume égal, pas à distance égale : pour parcourir la même "
            "distance, un véhicule ne consomme pas le même volume d'E85 que d'essence."
        ),
    )
    poser_entetes(reponse, corps, max_age=_duree_cache_tendances())
    return corps


@routeur.get(
    "/departements",
    summary="Départements couverts",
    description=(
        "Les départements sur lesquels une série peut porter, avec le nombre de "
        "stations actives de chacun.\n\n"
        "**La liste est lue dans les stations, pas recopiée.** Une table de référence "
        "écrite à la main divergerait du jour où le flux changerait, et proposerait un "
        "découpage sans donnée derrière -- ou en cacherait un."
    ),
    response_model=ReponseDepartements,
)
async def departements(requete: Request, reponse: Response) -> ReponseDepartements:
    """Les départements ayant au moins une station active."""
    lignes = await lire_departements(requete.app.state.pool)
    corps = ReponseDepartements(
        departements=[
            Departement(
                code=str(ligne["code"]),
                nom=str(ligne["nom"]),
                stations=int(ligne["stations"]),
            )
            for ligne in lignes
        ]
    )
    # Les départements ne bougent pas d'une collecte à l'autre : un jour de cache.
    poser_entetes(reponse, corps, max_age=86_400)
    return corps


COUVERTURE_BULLETIN: Final = (
    "Le bulletin pétrolier de la Commission publie l'Euro-super 95, le gazole et le "
    "GPL. Le SP98, le E10 et le E85 n'y figurent pas : leur accise n'est pas déduite."
)

PAGE_BULLETIN: Final = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"


@routeur.get(
    "/composition-prix",
    summary="Composition d'un litre : produit, accise, TVA",
    description=(
        "Décompose le prix d'un litre en trois parts, pour les carburants que le "
        "bulletin pétrolier hebdomadaire de la Commission européenne publie.\n\n"
        "**La TVA porte sur le prix accise comprise** : elle vaut le prix TTC "
        "multiplie par t / (1 + t), et non le prix hors taxes multiplie par t. "
        "L'erreur représente huit centimes sur un gazole à 1,75 EUR.\n\n"
        "**La part « produit » est obtenue par différence**, pour que les trois parts "
        "retombent exactement sur le prix affiche. `ecart_centimes` mesure la "
        "distance avec le prix hors taxes publie : au-delà d'un centime, la "
        "décomposition ne tient plus et l'ETL refuse de charger.\n\n"
        "Les prix sont des **moyennes nationales hebdomadaires** relevées par la "
        "Commission, pas les prix de nos stations."
    ),
    response_model=ReponseComposition,
    responses={
        503: {
            "description": (
                "Aucune composition chargée. La commande `etl fiscalite` n'a pas "
                "encore tourne. On refuse plutôt que d'inventer une fiscalité."
            )
        }
    },
)
async def composition_prix(requete: Request, reponse: Response) -> ReponseComposition:
    """La dernière composition connue de chaque carburant couvert."""
    lignes = await lire_composition(requete.app.state.pool)
    if not lignes:
        raise ProblemeAPI(
            statut=status.HTTP_503_SERVICE_UNAVAILABLE,
            titre="Composition du prix indisponible",
            detail=(
                "Aucune décomposition n'est chargée. La commande `etl fiscalite` "
                "n'a pas encore tourné."
            ),
            type_=f"{BASE_TYPE}#composition-absente",
        )

    compositions: list[CompositionCarburant] = []
    for ligne in lignes:
        ttc = float(ligne["prix_ttc_eur_l"])
        taux = float(ligne["tva_taux"])
        tva = ttc * taux / (1 + taux)
        accise = float(ligne["accise_eur_l"])
        produit = ttc - accise - tva
        compositions.append(
            CompositionCarburant(
                carburant=str(ligne["carburant"]),
                semaine=ligne["semaine"],
                prix_ttc_eur_l=round(ttc, 4),
                produit=PartPrix(eur_l=round(produit, 4), part=round(produit / ttc, 4)),
                accise=PartPrix(eur_l=round(accise, 4), part=round(accise / ttc, 4)),
                tva=PartPrix(eur_l=round(tva, 4), part=round(tva / ttc, 4)),
                tva_taux=taux,
                accise_depuis=ligne["accise_depuis"],
                ecart_centimes=float(ligne["ecart_centimes"]),
            )
        )

    corps = ReponseComposition(
        compositions=compositions,
        source=PAGE_BULLETIN,
        couverture=COUVERTURE_BULLETIN,
    )
    # Le bulletin est hebdomadaire : un jour de cache ne fait rien manquer.
    poser_entetes(reponse, corps, max_age=86_400)
    return corps
