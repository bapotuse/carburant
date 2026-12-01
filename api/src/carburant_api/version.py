"""Version et métadonnées exposées par l'OpenAPI."""

from __future__ import annotations

from typing import Final

VERSION: Final = "0.1.0"
PREFIXE: Final = "/v1"

TITRE: Final = "API Carburant"
DESCRIPTION: Final = """\
Prix des carburants en France, collectés toutes les 15 minutes depuis le flux ouvert
de la DGCCRF, nettoyés et historisés.

**Toutes les unités sont dans les noms de champs** : `prix_eur_l`, `distance_km`,
`co2_kg`. Un prix est toujours accompagné de sa date de mise à jour et de sa classe de
fraîcheur : la source publie la date du dernier *changement* de prix, pas celle du
dernier contrôle.

Sources et licences : prix DGCCRF (Licence Ouverte 2.0), facteurs d'émission Base
Carbone ADEME (Licence Ouverte), géocodage Géoplateforme IGN.
"""
