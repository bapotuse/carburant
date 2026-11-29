"""`/v1/tendances` et `/v1/empreinte`, contre une vraie base.

Ces deux endpoints lisent des tables calculees par l'ETL. Les tester contre des
bouchons ne dirait rien de ce qui compte : que les agregats existent, que les
facteurs d'emission portent leur provenance, et qu'un endpoint sans donnee le dit
au lieu de rendre un chiffre faux.
"""

from __future__ import annotations

import datetime as dt
import os
import uuid
from collections.abc import AsyncIterator, Iterator

import httpx
import psycopg
import pytest
from carburant_api.app import creer_app
from carburant_etl.fuseau import PARIS

pytestmark = pytest.mark.integration

URL = os.environ.get("DATABASE_URL")
sans_base = pytest.mark.skipif(not URL, reason="DATABASE_URL absente")


def _jeu(aujourdhui: dt.date) -> str:
    """Trois jours d'agregats et les six facteurs d'emission."""
    lignes = []
    for n, mediane in enumerate((1.879, 1.869, 1.859)):
        jour = aujourdhui - dt.timedelta(days=n)
        lignes.append(
            f"('{jour}', 'gazole', 'france', '', 8700, 106, "
            f"{mediane - 0.25}, {mediane}, {mediane + 0.005}, {mediane + 0.44}, now())"
        )
        lignes.append(
            f"('{jour}', 'gazole', 'departement', '13', 420, 7, "
            f"{mediane - 0.20}, {mediane + 0.01}, {mediane + 0.015}, {mediane + 0.30}, now())"
        )
    valeurs = ",\n      ".join(lignes)
    return f"""
    INSERT INTO marts.agregat_prix_jour
        (jour, carburant, dimension, valeur, stations, exclus,
         prix_min, prix_median, prix_moyen, prix_max, calcule_le)
    VALUES
      {valeurs};

    INSERT INTO marts.ref_facteur_emission
        (carburant, element_ademe, nom_base, nom_attribut, valeur, unite,
         localisation, statut, periode_validite, version_base, url)
    VALUES
      ('gazole', '25775', 'Gazole routier', 'B7', 3.1, 'kgCO2e/litre',
       'France continentale', 'Valide générique', 'déc-20',
       '2026-06-30T10:17:08.470Z', 'https://data.ademe.fr/...'),
      ('e85', '25766', 'Essence', 'E85', 1.11, 'kgCO2e/litre',
       'France continentale', 'Valide générique', 'déc-20',
       '2026-06-30T10:17:08.470Z', 'https://data.ademe.fr/...');

    -- Deux semaines de composition du prix, pour verifier que l'API sert bien la
    -- plus recente et non la premiere venue.
    INSERT INTO marts.ref_composition_prix
        (carburant, semaine, prix_ttc_eur_l, prix_ht_eur_l, accise_eur_l,
         accise_depuis, tva_taux, ecart_centimes, source_url)
    VALUES
      ('gazole', DATE '2026-11-16', 1.7000, 0.8092, 0.6075, DATE '2026-01-01',
       0.2000, 0.004, 'https://energy.ec.europa.eu/...'),
      ('gazole', DATE '2026-11-23', 1.7500, 0.8508, 0.6075, DATE '2026-01-01',
       0.2000, 0.004, 'https://energy.ec.europa.eu/...'),
      ('sp95', DATE '2026-11-23', 1.8200, 0.8338, 0.6829, DATE '2026-01-01',
       0.2000, 0.002, 'https://energy.ec.europa.eu/...');

    -- Quatre stations pour `/v1/departements` : deux actives dans le 13, une
    -- active en Corse-du-Sud, et une **inactive** dans le 13 qui ne doit pas
    -- etre comptee.
    INSERT INTO marts.dim_station
        (id, geom, cp, adresse, ville, departement, code_departement,
         region, code_region, autoroute, premiere_vue, derniere_vue, active)
    VALUES
      (1, ST_Point(5.38, 43.27)::geography, '13008', 'A', 'Marseille',
       'Bouches-du-Rhône', '13', 'Provence', '93', false, now(), now(), true),
      (2, ST_Point(5.39, 43.28)::geography, '13006', 'B', 'Marseille',
       'Bouches-du-Rhône', '13', 'Provence', '93', false, now(), now(), true),
      (3, ST_Point(5.40, 43.29)::geography, '13001', 'C', 'Marseille',
       'Bouches-du-Rhône', '13', 'Provence', '93', false, now(), now(), false),
      (4, ST_Point(8.74, 41.92)::geography, '20000', 'D', 'Ajaccio',
       'Corse-du-Sud', '2A', 'Corse', '94', false, now(), now(), true);
    """


@pytest.fixture
def base() -> Iterator[str]:
    from carburant_etl.chargement.migrations import appliquer

    assert URL
    nom = f"carburant_tend_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(URL, autocommit=True) as administration:
        administration.execute(f'CREATE DATABASE "{nom}"')
    url_test = URL.rsplit("/", 1)[0] + f"/{nom}"
    try:
        appliquer(url_test)
        with psycopg.connect(url_test, autocommit=True) as connexion:
            # Les journees du projet sont des journees francaises, comme les
            # agregats que cet endpoint sert.
            connexion.execute(_jeu(dt.datetime.now(tz=PARIS).date()).encode())
        yield url_test
    finally:
        with psycopg.connect(URL, autocommit=True) as administration:
            administration.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (nom,),
            )
            administration.execute(f'DROP DATABASE IF EXISTS "{nom}"')


@pytest.fixture
async def client(base: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    monkeypatch.setenv("DATABASE_URL", base)
    app = creer_app()
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as cliente,
    ):
        yield cliente


# ------------------------------------------------------------------ tendances
@sans_base
async def test_la_serie_nationale_sort_dans_l_ordre(client: httpx.AsyncClient) -> None:
    corps = (await client.get("/v1/tendances", params={"carburant": "gazole"})).json()
    assert corps["dimension"] == "france"
    jours = [p["jour"] for p in corps["points"]]
    assert jours == sorted(jours), "la serie doit etre chronologique"
    assert len(jours) == 3


@sans_base
async def test_la_serie_departementale_est_distincte(client: httpx.AsyncClient) -> None:
    nationale = (await client.get("/v1/tendances", params={"carburant": "gazole"})).json()
    locale = (
        await client.get("/v1/tendances", params={"carburant": "gazole", "departement": "13"})
    ).json()
    assert locale["dimension"] == "departement"
    assert locale["valeur"] == "13"
    assert locale["points"][0]["prix_median_eur_l"] != nationale["points"][0]["prix_median_eur_l"]


@sans_base
async def test_la_serie_porte_le_nombre_de_prix_ecartes(client: httpx.AsyncClient) -> None:
    """Un agregat doit dire sur quoi il ne porte pas."""
    corps = (await client.get("/v1/tendances", params={"carburant": "gazole"})).json()
    assert all(p["exclus"] >= 0 for p in corps["points"])
    assert corps["points"][0]["stations"] > 0


@sans_base
async def test_demander_deux_decoupages_est_refuse(client: httpx.AsyncClient) -> None:
    reponse = await client.get(
        "/v1/tendances",
        params={"carburant": "gazole", "departement": "13", "reseau": "autoroute"},
    )
    assert reponse.status_code == 422
    assert "découpage" in reponse.json()["detail"]


@sans_base
async def test_un_departement_sans_donnee_rend_une_serie_vide(
    client: httpx.AsyncClient,
) -> None:
    """Pas une erreur : une absence de donnee n'est pas une panne."""
    corps = (
        await client.get("/v1/tendances", params={"carburant": "gazole", "departement": "99"})
    ).json()
    assert corps["points"] == []


# ------------------------------------------------------------------ empreinte
@sans_base
async def test_l_empreinte_multiplie_et_cite_sa_source(client: httpx.AsyncClient) -> None:
    corps = (await client.get("/v1/empreinte", params={"carburant": "gazole", "litres": 40})).json()
    assert corps["co2_kg"] == pytest.approx(124.0)
    facteur = corps["facteur"]
    assert facteur["valeur_kg_co2e_par_litre"] == 3.1
    assert facteur["unite"] == "kgCO2e/litre"
    assert facteur["libelle_ademe"] == "Gazole routier / B7"
    assert facteur["version_base"] == "2026-06-30T10:17:08.470Z"
    assert facteur["url"].startswith("https://data.ademe.fr")


@sans_base
async def test_la_comparaison_classe_du_moins_emetteur_au_plus(
    client: httpx.AsyncClient,
) -> None:
    corps = (await client.get("/v1/empreinte/comparaison", params={"litres": 40})).json()
    emissions = [e["co2_kg"] for e in corps["empreintes"]]
    assert emissions == sorted(emissions)
    assert corps["empreintes"][0]["carburant"] == "e85"


@sans_base
async def test_la_comparaison_dit_ce_qu_elle_ne_dit_pas(client: httpx.AsyncClient) -> None:
    """Comparer a volume egal n'est pas comparer a distance egale."""
    corps = (await client.get("/v1/empreinte/comparaison")).json()
    assert "distance égale" in corps["avertissement"]


@sans_base
async def test_un_carburant_sans_facteur_le_dit_au_lieu_d_inventer(
    client: httpx.AsyncClient,
) -> None:
    """Le jeu ne charge que gazole et e85 : le sp98 n'a pas de facteur.

    Mieux vaut un 503 explicite qu'un chiffre d'empreinte carbone invente.
    """
    reponse = await client.get("/v1/empreinte", params={"carburant": "sp98"})
    assert reponse.status_code == 503
    assert "etl facteurs" in reponse.json()["detail"]


@sans_base
async def test_un_carburant_inconnu_liste_les_valeurs(client: httpx.AsyncClient) -> None:
    reponse = await client.get("/v1/empreinte", params={"carburant": "kerosene"})
    assert reponse.status_code == 422
    assert "gazole" in reponse.json()["detail"]


# --------------------------------------------------------------- departements
@sans_base
async def test_les_departements_viennent_des_stations(client: httpx.AsyncClient) -> None:
    corps = (await client.get("/v1/departements")).json()
    par_code = {d["code"]: d for d in corps["departements"]}
    assert par_code["13"]["nom"] == "Bouches-du-Rhône"
    # Trois stations dans le 13, dont une inactive : une liste tiree des stations
    # ne doit compter que ce qui est encore servi.
    assert par_code["13"]["stations"] == 2
    assert par_code["2A"]["nom"] == "Corse-du-Sud"


@sans_base
async def test_les_departements_sortent_dans_l_ordre_officiel(client: httpx.AsyncClient) -> None:
    # `2A` se classe apres `13` et avant `21` : c'est l'ordre des codes, et celui
    # qu'attend quelqu'un qui cherche la Corse.
    codes = [d["code"] for d in (await client.get("/v1/departements")).json()["departements"]]
    assert codes == sorted(codes)
    assert codes == ["13", "2A"]


@sans_base
async def test_un_departement_sans_station_active_n_est_pas_propose(
    client: httpx.AsyncClient, base: str
) -> None:
    # Le decoupage propose doit avoir de la donnee derriere. On desactive tout le
    # 13 : il disparait de la liste, au lieu d'y rester a zero station.
    with psycopg.connect(base, autocommit=True) as connexion:
        connexion.execute(
            "UPDATE marts.dim_station SET active = false WHERE code_departement = '13'"
        )
    codes = [d["code"] for d in (await client.get("/v1/departements")).json()["departements"]]
    assert codes == ["2A"]


# ----------------------------------------------------------- composition du prix
@sans_base
async def test_la_composition_sert_la_derniere_semaine(client: httpx.AsyncClient) -> None:
    corps = (await client.get("/v1/composition-prix")).json()
    par_code = {c["carburant"]: c for c in corps["compositions"]}
    # Deux semaines sont chargees pour le gazole : c'est la plus recente qui sort.
    assert par_code["gazole"]["semaine"] == "2026-11-23"
    assert par_code["gazole"]["prix_ttc_eur_l"] == pytest.approx(1.75)
    assert set(par_code) == {"gazole", "sp95"}


@sans_base
async def test_les_trois_parts_retombent_sur_le_prix(client: httpx.AsyncClient) -> None:
    for composition in (await client.get("/v1/composition-prix")).json()["compositions"]:
        somme = (
            composition["produit"]["eur_l"]
            + composition["accise"]["eur_l"]
            + composition["tva"]["eur_l"]
        )
        assert somme == pytest.approx(composition["prix_ttc_eur_l"], abs=0.0002)
        parts = sum(composition[c]["part"] for c in ("produit", "accise", "tva"))
        assert parts == pytest.approx(1.0, abs=0.0005)


@sans_base
async def test_la_tva_porte_sur_le_prix_accise_comprise(client: httpx.AsyncClient) -> None:
    # 1,75 x 0,20 / 1,20 = 0,2917. L'erreur classique -- appliquer 20 % au prix hors
    # taxes -- donnerait 0,1702, soit douze centimes d'ecart.
    gazole = next(
        c
        for c in (await client.get("/v1/composition-prix")).json()["compositions"]
        if c["carburant"] == "gazole"
    )
    assert gazole["tva"]["eur_l"] == pytest.approx(1.75 * 0.2 / 1.2, abs=0.0001)


@sans_base
async def test_sans_composition_chargee_l_api_le_dit(client: httpx.AsyncClient, base: str) -> None:
    # On refuse plutot que d'inventer une fiscalite : un 503 explicite, pas une
    # reponse vide qu'un front afficherait comme « 0 euro de taxes ».
    with psycopg.connect(base, autocommit=True) as connexion:
        connexion.execute("DELETE FROM marts.ref_composition_prix")
    reponse = await client.get("/v1/composition-prix")
    assert reponse.status_code == 503
    assert "etl fiscalite" in reponse.json()["detail"]


@sans_base
async def test_la_couverture_dit_ce_qui_manque(client: httpx.AsyncClient) -> None:
    corps = (await client.get("/v1/composition-prix")).json()
    # Le SP98, le E10 et le E85 ne sont pas publies par la source : la reponse doit
    # le dire, sinon leur absence passe pour un oubli.
    assert "E85" in corps["couverture"]
    assert corps["source"].startswith("https://energy.ec.europa.eu/")
