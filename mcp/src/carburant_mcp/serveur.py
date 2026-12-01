"""Serveur MCP : prix des carburants en France.

Deux transports, et deux usages distincts :

- **stdio**, pour une installation locale (`uvx prix-carburant-mcp`). Le client lance
  le processus et lui parle sur son entrée standard.
- **Streamable HTTP**, pour le connecteur distant déployé sur le VPS. Un recruteur
  l'ajoute à son client MCP sans rien installer.

Le serveur n'ouvre jamais la base de données : il appelle l'API publique, comme
n'importe quel visiteur du site. C'est ce qui permet de l'installer sans rien héberger,
et ce qui garantit qu'un assistant voit exactement les mêmes chiffres que le site.

**Le transport HTTP est sans état** (`stateless_http`). Le VPS n'a pas de mémoire
partagée entre requêtes, et une session MCP qui vivrait dans un seul processus
casserait au premier redémarrage. Sans état, chaque requête se suffit à elle-même.

**Les instructions du serveur comptent autant que les descriptions d'outils.** Elles
sont lues avant la première question et portent ce qu'aucun outil ne peut dire seul :
qu'un prix s'énonce toujours avec sa date, et qu'une adresse ambiguë se fait préciser
au lieu de se deviner.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from collections.abc import Sequence
from typing import Any, Final

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from carburant_mcp.client import API_PAR_DEFAUT, ClientCarburant, base_api
from carburant_mcp.outils import analyses, stations

journal = logging.getLogger("carburant.mcp")

NOM: Final = "carburant"
VERSION: Final = "0.1.0"

HOTE_PAR_DEFAUT: Final = "127.0.0.1"
"""On n'écoute pas sur toutes les interfaces sans le demander.

Le conteneur, lui, passe `--hote 0.0.0.0` : il n'est joignable que par Caddy sur le
réseau Docker et ne publie aucun port.
"""

PORT_PAR_DEFAUT: Final = 8001
"""Le port que `infra/docker/mcp.Dockerfile` expose et que Caddy appelle."""

DOMAINE_PRODUCTION: Final = "carburant.144-24-195-97.sslip.io"


def hotes_autorises() -> list[str]:
    """Les valeurs d'en-tête `Host` que le transport HTTP accepte.

    **Sans cette liste, le serveur refuse tout.** Le SDK active la protection contre
    le reliage DNS par défaut et compare l'en-tête `Host` à une liste **vide** : tout
    est rejeté, avec un simple avertissement dans les journaux. Découvert en lisant
    `mcp.server.transport_security`, pas en déployant un serveur muet.

    La protection elle-même est utile et on la garde : elle empêche qu'une page web
    fasse parler le serveur MCP local d'un visiteur en pointant un nom de domaine sur
    `127.0.0.1`.

    Caddy transmet l'en-tête `Host` d'origine, donc c'est le domaine public qu'on
    autorise, plus la boucle locale pour un essai en développement. Surchargeable par
    `CARBURANT_MCP_HOTES`, pour un autre domaine sans reconstruire l'image.
    """
    brut = os.environ.get("CARBURANT_MCP_HOTES")
    if brut:
        return [hote.strip() for hote in brut.split(",") if hote.strip()]
    return [
        DOMAINE_PRODUCTION,
        f"{DOMAINE_PRODUCTION}:*",
        "localhost:*",
        "127.0.0.1:*",
    ]


INSTRUCTIONS: Final = """\
Prix des carburants dans les quelque 9 800 stations-service de France métropolitaine
et de Corse, mis à jour toutes les quinze minutes depuis le flux officiel du
gouvernement. Six carburants : gazole, SP95, SP95-E10, SP98, superéthanol E85, GPL.

Quatre règles pour répondre juste avec ces outils.

1. **Un prix ne s'énoncé jamais sans sa date.** Chaque réponse porte l'âge du prix
   (« il y a 2 heures »). Dis-le. « L'essence est à 1,75 EUR » devient faux en
   silence ; « 1,75 EUR, relevé il y a deux heures » reste vrai.

2. **Une adresse ambiguë se fait préciser, jamais deviner.** L'avenue du Prado existe
   en 13006 et en 13008, à un kilomètre l'une de l'autre, sans aucune station en
   commun. Quand un outil refuse en listant des candidats, demande lequel.

3. **Avec une autonomie limitée, prends `meilleure_station_avec_autonomie`** et non la
   station la moins chère : y aller consomme du carburant, et la moins chère n'est pas
   toujours la moins chère. Les hypothèses du calcul sont dans la réponse ; cite-les si
   on te demande d'ou sort le chiffre.

4. **Les chiffres de CO2 viennent de la Base Carbone de l'ADEME** et sortent avec leur
   source complète. Cite-la. Si un facteur manque, l'outil refuse : n'estime pas à la
   place.

Ce que ces données ne contiennent pas : aucune station d'outre-mer, et pas de nom de
station dans le flux officiel — les enseignes viennent d'OpenStreetMap, qui en couvre
99,4 %. Une station sans enseigne connue s'identifie par son adresse.
"""


def creer_serveur(client: ClientCarburant) -> MCPServer[Any]:
    """Assemble le serveur et ses six outils.

    Le client est injecté plutôt que créé ici : les tests en mémoire en fournissent un
    qui parle à une API simulée, sans réseau.
    """
    serveur: MCPServer[Any] = MCPServer(
        name=NOM,
        title="Prix des carburants en France",
        instructions=INSTRUCTIONS,
        version=VERSION,
        website_url="https://github.com/bapotuse/carburant",
    )
    stations.enregistrer(serveur, client)
    analyses.enregistrer(serveur, client)
    return serveur


async def _servir(transport: str, hote: str, port: int) -> None:
    """Ouvre le client HTTP pour toute la durée de vie du serveur, puis sert."""
    async with ClientCarburant() as client:
        serveur = creer_serveur(client)
        if transport == "stdio":
            await serveur.run_stdio_async()
        else:
            # Sans état : le VPS n'a pas de mémoire partagée entre requêtes, et une
            # session qui vivrait dans un seul processus casserait au redémarrage.
            await serveur.run_streamable_http_async(
                host=hote,
                port=port,
                streamable_http_path="/mcp",
                stateless_http=True,
                transport_security=TransportSecuritySettings(
                    allowed_hosts=hotes_autorises(),
                    # Pas d'origine autorisée : un client MCP n'est pas un navigateur
                    # et n'envoie pas d'`Origin`. Le SDK laisse passer les requêtes
                    # sans cet en-tête ; en déclarer une n'ajouterait rien et
                    # ouvrirait la porte à une page web.
                    allowed_origins=[],
                ),
            )


def main(argv: Sequence[str] | None = None) -> int:
    """Point d'entrée de la commande `prix-carburant-mcp`."""
    parseur = argparse.ArgumentParser(
        prog="prix-carburant-mcp",
        description="Serveur MCP des prix des carburants en France.",
    )
    parseur.add_argument(
        "--transport",
        choices=("stdio", "http"),
        default="stdio",
        help="stdio pour un client local, http pour le connecteur distant",
    )
    parseur.add_argument(
        "--hote", default=HOTE_PAR_DEFAUT, help="adresse d'écoute du transport http"
    )
    parseur.add_argument(
        "--port", type=int, default=PORT_PAR_DEFAUT, help="port d'écoute du transport http"
    )
    parseur.add_argument(
        "--verifier",
        action="store_true",
        help="assemble le serveur, liste ses outils et sort : sert au smoke test",
    )
    args = parseur.parse_args(argv)

    # Les journaux partent sur la sortie d'erreur : en stdio, la sortie standard est
    # le canal du protocole, et y écrire une ligne de log casse la session.
    logging.basicConfig(
        level=os.environ.get("CARBURANT_MCP_LOG", "INFO"),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)-7s %(name)s %(message)s",
    )

    if args.verifier:
        serveur = creer_serveur(ClientCarburant())
        noms = sorted(outil.name for outil in asyncio.run(serveur.list_tools()))
        # Sur la sortie standard et non dans le journal : c'est le **résultat** de
        # la commande, ce que le smoke test lit. Les journaux, eux, vont sur la
        # sortie d'erreur, parce qu'en stdio la sortie standard porte le protocole.
        sys.stdout.write(f"{len(noms)} outils : {', '.join(noms)}\n")
        sys.stdout.write(f"API : {base_api()}\n")
        return 0

    journal.info(
        "serveur MCP « %s » v%s, transport %s, API %s", NOM, VERSION, args.transport, base_api()
    )
    try:
        asyncio.run(_servir(args.transport, args.hote, args.port))
    except KeyboardInterrupt:  # pragma: no cover - interruption manuelle
        return 130
    return 0


__all__ = [
    "API_PAR_DEFAUT",
    "INSTRUCTIONS",
    "base_api",
    "creer_serveur",
    "hotes_autorises",
    "main",
]


if __name__ == "__main__":
    raise SystemExit(main())
