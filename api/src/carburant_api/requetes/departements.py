"""La liste des departements couverts, lue dans les stations elles-memes.

**Pourquoi pas une table de reference ecrite a la main.** Recopier les 101
departements francais serait reecrire une donnee que nous avons deja : le flux
officiel porte le code et le libelle de chaque station. Une liste recopiee
divergerait du jour ou le decoupage changerait, et proposerait un departement sans
donnee derriere -- ou en cacherait un.

Ce que la liste contient est donc exactement ce sur quoi une serie peut porter.
"""

from __future__ import annotations

from typing import Any, Final

from psycopg.rows import dict_row

from carburant_api.requetes.connexion import DELAI_CONNEXION, Pool

_SQL: Final = """
SELECT code_departement AS code,
       min(departement)  AS nom,
       count(*)::int     AS stations
  FROM marts.dim_station
 WHERE active
   AND code_departement IS NOT NULL
   AND departement IS NOT NULL
 GROUP BY code_departement
 -- `2A` et `2B` se classent entre `19` et `21` : c'est l'ordre officiel des codes,
 -- et celui qu'attend quelqu'un qui cherche la Corse.
 ORDER BY code_departement
"""


async def departements(pool: Pool) -> list[dict[str, Any]]:
    """Les departements ayant au moins une station active, par code croissant."""
    async with (
        pool.connection(timeout=DELAI_CONNEXION) as connexion,
        connexion.cursor(row_factory=dict_row) as curseur,
    ):
        await curseur.execute(_SQL)
        return await curseur.fetchall()
