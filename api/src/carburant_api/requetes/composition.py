"""Lecture de la composition d'un litre, calculee par l'ETL.

L'API ne recalcule rien : elle lit la derniere semaine publiee par le bulletin
petrolier de la Commission, chargee par `etl fiscalite`. Une decomposition fiscale
ne doit pas dependre de qui la demande ni de quand.
"""

from __future__ import annotations

from typing import Any, Final

from psycopg.rows import dict_row

from carburant_api.requetes.connexion import DELAI_CONNEXION, Pool

_SQL: Final = """
SELECT carburant, semaine, prix_ttc_eur_l, prix_ht_eur_l, accise_eur_l,
       accise_depuis, tva_taux, ecart_centimes, source_url
  FROM marts.composition_prix_courante
 ORDER BY carburant
"""


async def composition(pool: Pool) -> list[dict[str, Any]]:
    """La derniere composition connue de chaque carburant couvert."""
    async with (
        pool.connection(timeout=DELAI_CONNEXION) as connexion,
        connexion.cursor(row_factory=dict_row) as curseur,
    ):
        await curseur.execute(_SQL)
        return await curseur.fetchall()
