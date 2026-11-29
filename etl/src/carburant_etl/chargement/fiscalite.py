"""Historisation de la composition d'un litre dans `marts.ref_composition_prix`.

Jamais de mise a jour en place : une nouvelle semaine du bulletin donne une nouvelle
ligne. Recharger la meme semaine n'en cree aucune. C'est la meme regle que pour les
facteurs d'emission de l'ADEME, et pour la meme raison : on doit pouvoir dire d'ou
venait un chiffre affiche il y a six mois.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass

import psycopg

from carburant_etl.sources.bulletin import Composition

journal = logging.getLogger("carburant.fiscalite")


@dataclass(frozen=True, slots=True)
class ResultatFiscalite:
    """Ce qu'un chargement a ajoute."""

    nouvelles: int
    deja_connues: int
    semaine: str


_INSERER = """
INSERT INTO marts.ref_composition_prix
    (carburant, semaine, prix_ttc_eur_l, prix_ht_eur_l, accise_eur_l,
     accise_depuis, tva_taux, ecart_centimes, source_url)
VALUES (%(carburant)s, %(semaine)s, %(prix_ttc)s, %(prix_ht)s, %(accise)s,
        %(accise_depuis)s, %(tva_taux)s, %(ecart)s, %(source_url)s)
ON CONFLICT (carburant, semaine) DO NOTHING
"""


def charger(
    connexion: psycopg.Connection[tuple[object, ...]],
    compositions: Sequence[Composition],
    source_url: str,
) -> ResultatFiscalite:
    """Insere les semaines absentes. Idempotent pour une semaine donnee."""
    if not compositions:
        raise ValueError("aucune composition a charger")
    nouvelles = 0
    with connexion.transaction(), connexion.cursor() as curseur:
        for composition in compositions:
            curseur.execute(
                _INSERER,
                {
                    "carburant": composition.carburant,
                    "semaine": composition.semaine,
                    "prix_ttc": round(composition.prix_ttc_eur_l, 4),
                    "prix_ht": round(composition.prix_ht_eur_l, 4),
                    "accise": round(composition.accise_eur_l, 4),
                    "accise_depuis": composition.accise_depuis,
                    "tva_taux": round(composition.tva_taux, 4),
                    "ecart": round(composition.ecart_centimes, 3),
                    "source_url": source_url,
                },
            )
            nouvelles += curseur.rowcount
    semaine = compositions[0].semaine.isoformat()
    journal.info(
        "composition du prix, semaine %s : %d nouvelle(s), %d deja connue(s)",
        semaine,
        nouvelles,
        len(compositions) - nouvelles,
    )
    return ResultatFiscalite(
        nouvelles=nouvelles,
        deja_connues=len(compositions) - nouvelles,
        semaine=semaine,
    )
