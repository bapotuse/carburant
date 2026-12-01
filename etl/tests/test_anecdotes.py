"""Les anecdotes editoriales : leur regle, et le module genere.

**La regle est dans `CLAUDE.md`** : aucun fait editorial sans sa source. Ces tests
la font tenir au lieu de compter sur la vigilance -- une anecdote sans source, sans
extrait ou avec une date de consultation dans le futur ne peut pas etre publiee.

Le second groupe verrouille le fichier genere : il doit etre exactement ce que le
script produit a partir du YAML, comme `web/openapi.json` et le client TypeScript.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "anecdotes.yaml"
CIBLE = RACINE / "web" / "app" / "donnees" / "anecdotes.ts"
SCRIPT = RACINE / "infra" / "scripts" / "generer_anecdotes.py"


def _module() -> Any:
    """Le script de generation, importe comme un module."""
    spec = importlib.util.spec_from_file_location("generer_anecdotes", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["generer_anecdotes"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def generateur() -> Any:
    return _module()


@pytest.fixture(scope="module")
def anecdotes() -> list[dict[str, Any]]:
    brutes = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    assert isinstance(brutes, list)
    return brutes


# ------------------------------------------------------------------- la regle
def test_chaque_anecdote_porte_sa_source_et_son_extrait(anecdotes: list[dict[str, Any]]) -> None:
    """Texte, source complete, extrait : les quatre, pour chacune."""
    assert anecdotes, "le fichier ne doit pas etre vide"
    for anecdote in anecdotes:
        nom = anecdote.get("id", "?")
        assert anecdote.get("texte"), f"{nom} : pas de texte"
        assert anecdote.get("extrait"), f"{nom} : pas d'extrait de la source"
        source = anecdote.get("source") or {}
        assert source.get("titre"), f"{nom} : source sans titre"
        assert str(source.get("url", "")).startswith("https://"), (
            f"{nom} : URL absente ou non https"
        )
        assert isinstance(source.get("consulte_le"), dt.date), f"{nom} : date de consultation"


def test_aucune_consultation_dans_le_futur(anecdotes: list[dict[str, Any]]) -> None:
    """Une date de consultation a venir veut dire qu'on ne l'a pas consultee."""
    aujourd_hui = dt.datetime.now(tz=dt.UTC).date()
    for anecdote in anecdotes:
        consulte = anecdote["source"]["consulte_le"]
        assert consulte <= aujourd_hui, f"{anecdote['id']} : consultee le {consulte}"


def test_les_identifiants_sont_uniques_et_sans_accent(anecdotes: list[dict[str, Any]]) -> None:
    """L'identifiant sert a choisir l'anecdote du jour : il doit etre stable."""
    identifiants = [a["id"] for a in anecdotes]
    assert len(set(identifiants)) == len(identifiants)
    for identifiant in identifiants:
        assert identifiant.isascii(), f"« {identifiant} » : pas d'accent dans un identifiant"


def test_une_anecdote_sans_source_est_refusee(generateur: Any) -> None:
    """Le script refuse de publier, il ne se contente pas d'omettre le lien.

    Verifie sur chacun des champs obligatoires, un par un : un test qui n'en
    enleverait qu'un laisserait les autres sans filet.
    """
    source: dict[str, Any] = {
        "titre": "Une page",
        "url": "https://example.org/page",
        "consulte_le": dt.date(2026, 1, 1),
    }
    complete: dict[str, Any] = {
        "id": "essai",
        "texte": "Un texte.",
        "extrait": "Un extrait.",
        "source": source,
    }
    assert generateur.valider(dict(complete), 1)["id"] == "essai"

    for champ in ("texte", "extrait", "source"):
        ampute = dict(complete)
        del ampute[champ]
        with pytest.raises(generateur.AnecdoteInvalide, match=champ):
            generateur.valider(ampute, 1)

    for champ in ("titre", "url", "consulte_le"):
        ampute = dict(complete)
        ampute["source"] = {cle: val for cle, val in source.items() if cle != champ}
        with pytest.raises(generateur.AnecdoteInvalide, match=champ):
            generateur.valider(ampute, 1)


def test_une_source_en_clair_est_refusee(generateur: Any) -> None:
    """`http://` sur une source publique : le lien peut etre altere en chemin."""
    anecdote: dict[str, Any] = {
        "id": "essai",
        "texte": "Un texte.",
        "extrait": "Un extrait.",
        "source": {
            "titre": "Une page",
            "url": "http://example.org/page",
            "consulte_le": dt.date(2026, 1, 1),
        },
    }
    with pytest.raises(generateur.AnecdoteInvalide, match="https"):
        generateur.valider(anecdote, 1)


# ------------------------------------------------------------- le fichier genere
def test_le_module_genere_est_a_jour(generateur: Any) -> None:
    """Le YAML est la source ; le module TypeScript doit en etre la sortie exacte.

    Sans ce test, modifier une anecdote sans relancer `make anecdotes` laisserait le
    site afficher l'ancien texte, et personne ne le verrait.
    """
    assert CIBLE.exists(), f"{CIBLE} manque : lancer `make anecdotes`"
    assert CIBLE.read_text(encoding="utf-8") == generateur.generer(), (
        f"{CIBLE.relative_to(RACINE)} n'est plus a jour : lancer `make anecdotes`"
    )


def test_le_module_genere_ne_contient_pas_les_extraits(anecdotes: list[dict[str, Any]]) -> None:
    """L'extrait reste dans le depot, pas dans le lot JavaScript du visiteur.

    Il sert a verifier le fait en revue, pas a etre telecharge par tout le monde :
    huit paragraphes de citation pesent plus que les huit anecdotes elles-memes.
    """
    genere = CIBLE.read_text(encoding="utf-8")
    assert '"extrait"' not in genere and "extrait:" not in genere, (
        "le champ « extrait » ne doit pas figurer dans le module genere"
    )
    for anecdote in anecdotes:
        # L'extrait **entier**, et non son debut : une anecdote qui cite sa source
        # partage forcement des mots avec elle, et le premier essai de ce test
        # echouait sur « Une ordonnance du 22 decembre 2021 a renomme », present dans
        # les deux a bon droit.
        entier = " ".join(str(anecdote["extrait"]).split())
        assert entier not in genere, f"{anecdote['id']} : l'extrait a fui dans le module genere"
