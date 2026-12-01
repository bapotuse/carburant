"""Genere `web/app/donnees/anecdotes.ts` depuis `data/anecdotes.yaml`.

**Pourquoi un fichier genere plutot qu'une lecture a l'execution.** Le YAML est la
source -- c'est lui qu'on relit, lui qui porte les extraits de source -- mais le
front n'a pas a embarquer un analyseur YAML pour huit paragraphes qui ne changent
que quand on les ecrit. Le module genere est commite, et un test rejoue la
generation et exige que rien ne bouge : les deux ne peuvent pas diverger en silence.

C'est le meme arrangement que `web/openapi.json` et le client TypeScript.

    uv run python infra/scripts/generer_anecdotes.py
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "data" / "anecdotes.yaml"
CIBLE = RACINE / "web" / "app" / "donnees" / "anecdotes.ts"

ENTETE = """/**
 * Les anecdotes editoriales du site.
 *
 * **Fichier genere. Ne pas le modifier a la main.** La source est
 * `data/anecdotes.yaml`, qui porte pour chaque anecdote l'extrait de la page qui la
 * justifie ; `make anecdotes` regenere ce module, et un test echoue si les deux
 * divergent.
 */

export type Anecdote = {
  id: string
  texte: string
  source: { titre: string; url: string; consulteLe: string }
}

export const ANECDOTES: readonly Anecdote[] = """


class AnecdoteInvalide(ValueError):
    """Une anecdote ne respecte pas la regle : pas de source, pas de publication."""


def valider(brute: dict[str, Any], rang: int) -> dict[str, Any]:
    """Refuse tout ce qui ne porte pas sa source et son extrait."""
    for champ in ("id", "texte", "source", "extrait"):
        if not brute.get(champ):
            raise AnecdoteInvalide(f"anecdote {rang} : champ « {champ} » absent ou vide")
    source = brute["source"]
    for champ in ("titre", "url", "consulte_le"):
        if not source.get(champ):
            raise AnecdoteInvalide(f"anecdote {brute['id']} : source sans « {champ} »")
    if not str(source["url"]).startswith("https://"):
        raise AnecdoteInvalide(f"anecdote {brute['id']} : l'URL de la source n'est pas en https")
    consulte = source["consulte_le"]
    if not isinstance(consulte, dt.date):
        raise AnecdoteInvalide(
            f"anecdote {brute['id']} : « consulte_le » doit etre une date, pas {consulte!r}"
        )
    if consulte > dt.datetime.now(tz=dt.UTC).date():
        raise AnecdoteInvalide(f"anecdote {brute['id']} : consultee dans le futur ({consulte})")
    return {
        "id": brute["id"],
        "texte": " ".join(str(brute["texte"]).split()),
        "source": {
            "titre": source["titre"],
            "url": source["url"],
            "consulteLe": consulte.isoformat(),
        },
    }


def generer() -> str:
    brutes = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    if not isinstance(brutes, list) or not brutes:
        raise AnecdoteInvalide(f"{SOURCE} ne contient aucune anecdote")
    anecdotes = [valider(brute, rang) for rang, brute in enumerate(brutes, start=1)]
    identifiants = [a["id"] for a in anecdotes]
    if len(set(identifiants)) != len(identifiants):
        raise AnecdoteInvalide("deux anecdotes portent le meme identifiant")
    corps = json.dumps(anecdotes, ensure_ascii=False, indent=2)
    return f"{ENTETE}{corps}\n"


def main(argv: list[str]) -> int:
    contenu = generer()
    if "--verifier" in argv:
        actuel = CIBLE.read_text(encoding="utf-8") if CIBLE.exists() else ""
        if actuel != contenu:
            print(f"{CIBLE} n'est plus a jour. Lancer : make anecdotes", file=sys.stderr)
            return 1
        print(f"{CIBLE.name} est a jour.")
        return 0
    CIBLE.parent.mkdir(parents=True, exist_ok=True)
    CIBLE.write_text(contenu, encoding="utf-8")
    print(f"{CIBLE.relative_to(RACINE)} ecrit : {contenu.count('"id"')} anecdotes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
