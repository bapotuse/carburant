"""Les bouchons des tests MCP ont-ils la forme que l'API rend vraiment ?

**Pourquoi ce fichier existe.** Le 29/11/2026, l'outil `trouver_station_moins_chere`
est tombe en production des qu'une station portait une enseigne connue -- c'est-a-dire
dans 99,4 % des cas. L'API rend `enseigne` sous forme d'**objet** (nom, provenance,
score, identifiant OpenStreetMap) ; le serveur MCP le lisait comme une chaine, et les
bouchons des tests ecrivaient « TotalEnergies » tout court. Vingt-et-un tests au vert,
et un outil cassé.

Une forme devinee se met d'accord avec le code qui la consomme et ne prouve rien. Ce
module compare donc chaque bouchon au **contrat publie** (`web/openapi.json`), qui est
genere depuis l'API elle-meme et verrouille par la CI.

Le controle est volontairement simple -- noms de champs et types de premier niveau --
et sans dependance : `jsonschema` serait une dependance de plus pour attraper une
classe d'erreurs que trente lignes couvrent.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

RACINE = Path(__file__).resolve().parents[2]
CONTRAT = RACINE / "web" / "openapi.json"


@pytest.fixture(scope="module")
def schemas() -> dict[str, Any]:
    charge = json.loads(CONTRAT.read_text(encoding="utf-8"))
    composants: dict[str, Any] = charge["components"]["schemas"]
    return composants


def _resoudre(schema: dict[str, Any], schemas: dict[str, Any]) -> dict[str, Any]:
    """Suit un `$ref`, et traverse les `anyOf` nullables."""
    if "$ref" in schema:
        nom = schema["$ref"].rsplit("/", 1)[-1]
        return _resoudre(schemas[nom], schemas)
    if "anyOf" in schema:
        for branche in schema["anyOf"]:
            if branche.get("type") != "null":
                return _resoudre(branche, schemas)
    return schema


#: Type JSON du contrat -> types Python acceptes.
_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}


def verifier(valeur: Any, nom_schema: str, schemas: dict[str, Any], chemin: str = "") -> list[str]:
    """Les ecarts entre une valeur et un schema du contrat, en clair."""
    schema = _resoudre(schemas[nom_schema], schemas)
    proprietes: dict[str, Any] = schema.get("properties", {})
    ecarts: list[str] = []

    inconnus = set(valeur) - set(proprietes)
    if inconnus:
        ecarts.append(f"{chemin or nom_schema} : champs absents du contrat {sorted(inconnus)}")

    for champ, attendu in proprietes.items():
        if champ not in valeur:
            # Un champ absent du bouchon n'est un probleme que s'il est requis.
            if champ in schema.get("required", []):
                ecarts.append(f"{chemin}{champ} : requis par le contrat, absent du bouchon")
            continue
        reelle = valeur[champ]
        if reelle is None:
            continue
        resolu = _resoudre(attendu, schemas)
        if "$ref" in attendu or resolu.get("type") == "object":
            if not isinstance(reelle, dict):
                ecarts.append(
                    f"{chemin}{champ} : le contrat dit un objet, le bouchon un "
                    f"{type(reelle).__name__} ({reelle!r})"
                )
            continue
        attendus = _TYPES.get(str(resolu.get("type")))
        if attendus and not isinstance(reelle, attendus):
            ecarts.append(
                f"{chemin}{champ} : le contrat dit {resolu['type']}, le bouchon un "
                f"{type(reelle).__name__} ({reelle!r})"
            )
    return ecarts


def _bouchons() -> list[tuple[str, dict[str, Any]]]:
    """Toutes les stations ecrites en dur dans les tests MCP, avec leur origine.

    Elles sont **lues dans la syntaxe** des fichiers de test, pas importees : les
    bouchons vivent a l'interieur des fonctions de test, et les recopier ici en
    ferait une troisieme version qui divergerait a son tour -- exactement le defaut
    qu'on cherche a empecher.

    Un dictionnaire litteral qui porte a la fois `id` et `enseigne` est une station :
    c'est la forme qui a casse la production.
    """
    import ast

    trouvees: list[tuple[str, dict[str, Any]]] = []
    for fichier in sorted(Path(__file__).parent.glob("test_*.py")):
        if fichier.name == Path(__file__).name:
            continue
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        for noeud in ast.walk(arbre):
            if not isinstance(noeud, ast.Dict):
                continue
            clefs = [c.value for c in noeud.keys if isinstance(c, ast.Constant)]
            if "id" not in clefs or "enseigne" not in clefs:
                continue
            try:
                valeur = ast.literal_eval(noeud)
            except ValueError:
                # Un dictionnaire qui contient autre chose que des litteraux ; on
                # ne le juge pas plutot que de deviner.
                continue
            trouvees.append((f"{fichier.name}:{noeud.lineno}", valeur))
    return trouvees


def test_le_contrat_est_lisible(schemas: dict[str, Any]) -> None:
    assert "StationProche" in schemas, "le contrat ne porte plus StationProche"
    enseigne = _resoudre(schemas["StationProche"]["properties"]["enseigne"], schemas)
    # Le champ qui a casse la production : s'il redevenait une chaine, ce test le
    # dirait avant que les bouchons ne soient « corriges » dans le mauvais sens.
    assert enseigne.get("type") == "object" or "properties" in enseigne


def test_les_bouchons_de_station_suivent_le_contrat(schemas: dict[str, Any]) -> None:
    bouchons = _bouchons()
    assert len(bouchons) >= 3, (
        f"seulement {len(bouchons)} station(s) trouvee(s) dans les bouchons : la "
        "lecture de la syntaxe a cesse de fonctionner"
    )
    ecarts: list[str] = []
    for origine, station in bouchons:
        # Une fiche porte des champs que la recherche n'a pas (`horaires`, `prix`
        # detaille) : on ne juge que les champs communs, en comparant au schema le
        # plus large des deux.
        nom = "FicheStation" if "horaires" in station or "services" in station else "StationProche"
        # Pas de `continue` silencieux si le nom n'existe pas : un test qui saute
        # tout ce qu'il devait verifier passe au vert en ne prouvant rien. C'est
        # arrive au premier essai -- le schema s'appelle `FicheStation`, pas
        # `Fiche`, et les trois bouchons etaient ignores.
        assert nom in schemas, f"{origine} : schema « {nom} » absent du contrat"
        ecarts += verifier(station, nom, schemas, chemin=f"{origine} ")
    assert not ecarts, "\n".join(ecarts)


def test_le_verificateur_attrape_le_defaut_du_29_novembre(schemas: dict[str, Any]) -> None:
    """Un test qui n'echoue pas contre le code fautif ne prouve rien.

    On rejoue le bouchon tel qu'il etait : `enseigne` en chaine. Le verificateur doit
    le refuser, sinon il ne sert a rien.
    """
    ecarts = verifier({"id": 1, "enseigne": "TotalEnergies"}, "StationProche", schemas)
    assert any("enseigne" in e and "objet" in e for e in ecarts), ecarts
