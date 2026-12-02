"""Le signal de vie de la collecte, envoye a healthchecks.io.

**Pourquoi un signal pousse plutot qu'une sonde tiree.** Un surveillant qui interroge
le site ne voit que le site. Ici c'est l'inverse : la collecte annonce qu'elle a
reussi, et c'est **l'absence** d'annonce qui alerte. Une machine eteinte, un conteneur
mort, une base qui refuse d'ecrire, un reseau coupe : rien de tout cela ne peut
envoyer un signal, donc tout cela declenche l'alerte. C'est le « dead man's switch »
que `docs/specs/infra.md` demandait depuis le cadrage.

**Pourquoi il a fallu ca, apres avoir essaye autre chose.** Le 01/12, un workflow
GitHub interrogeait le site toutes les demi-heures pour eviter a Baptiste la creation
d'un compte. Mesure du 02/12 : il n'avait **jamais** tourne de lui-meme en dix-sept
heures, et le depot entier comptait un seul evenement planifie depuis sa creation,
parti vingt heures apres son heure. Les evenements `schedule` de GitHub sont « au
mieux ». Le workflow reste en filet -- il verifie le certificat et le contenu de la
page, ce qu'un signal pousse ne peut pas dire -- mais il n'est plus le surveillant.

**Trois regles tenues ici, dans cet ordre.**

1. **Ne jamais faire echouer la collecte.** Un surveillant qui casse ce qu'il surveille
   est pire que pas de surveillant. Toute erreur reseau est avalee et journalisee en
   avertissement ; le code de sortie de l'ETL ne depend jamais d'un ping.
2. **Ne jamais journaliser l'URL.** C'est une capacite : qui la detient peut
   **faire taire** l'alerte en envoyant de faux signaux. On n'en journalise que
   l'hote. Elle vit dans le `.env` du VPS, jamais dans le depot.
3. **Dire ce qui s'est passe.** healthchecks.io accepte un corps de requete (100 000
   octets, lu dans son en-tete `ping-body-limit`) et le montre dans son interface et
   dans ses alertes. Le resume de l'execution y est donc envoye : l'alerte porte la
   derniere sortie reelle, au lieu de « aucun signal recu ».

Verifie par de vraies requetes avant d'ecrire une ligne de ce module, comme
`CLAUDE.md` l'exige : `/start`, le succes, `/fail` et `/0` repondent tous **200 OK**,
et un identifiant inexistant repond **400** -- une URL fausse se remarque donc au lieu
d'etre avalee en silence.
"""

from __future__ import annotations

import logging
from types import TracebackType
from typing import Final, Self
from urllib.parse import urlsplit

import httpx

_journal = logging.getLogger("carburant.surveillance")

TIMEOUT: Final = httpx.Timeout(connect=5.0, read=10.0, write=5.0, pool=5.0)
"""Court, et c'est voulu : la collecte n'attend pas son surveillant."""

LIMITE_CORPS: Final = 10_000
"""Le resume envoye avec le signal. healthchecks.io accepte dix fois plus ; on se
limite a ce qui reste lisible dans une alerte."""


def _hote(url: str) -> str:
    """L'hote de l'URL, seul element qu'on accepte de journaliser."""
    return urlsplit(url).hostname or "?"


class Surveillance:
    """Les signaux d'une execution. Sans URL configuree, tout est sans effet.

    S'utilise en gestionnaire de contexte : l'entree annonce le demarrage, la sortie
    annonce la reussite ou l'echec selon qu'une exception est passee.

    >>> with Surveillance(None) as s:     # aucune URL : rien n'est envoye
    ...     s.ajouter("deux lignes")
    """

    def __init__(self, url: str | None) -> None:
        self._url = url
        self._resume: list[str] = []
        self._echec = False

    def ajouter(self, ligne: str) -> None:
        """Ajoute une ligne au resume envoye avec le signal final."""
        self._resume.append(ligne)

    def _envoyer(self, suffixe: str) -> None:
        if not self._url:
            return
        url = self._url.rstrip("/") + suffixe
        # **Le succes est journalise, et ce n'est pas du bavardage.** Sans cette
        # ligne, « aucun avertissement » ne distingue pas « signal transmis » de
        # « aucune URL configuree » -- et c'est le second cas qui est dangereux : une
        # surveillance silencieusement inerte est pire que pas de surveillance, parce
        # qu'on croit etre couvert. Le niveau INFO suffit : la collecte journalise
        # deja une ligne par controle qualite.
        corps = "\n".join(self._resume)[:LIMITE_CORPS]
        try:
            reponse = httpx.post(url, content=corps.encode(), timeout=TIMEOUT)
            # On lit le code sans lever : un 400 veut dire « cet identifiant n'existe
            # pas », et c'est une information utile -- mais pas au prix de la collecte.
            if reponse.status_code >= 400:
                _journal.warning(
                    "signal de surveillance refuse par %s : HTTP %s. "
                    "L'identifiant de la verification est probablement faux.",
                    _hote(url),
                    reponse.status_code,
                )
            else:
                _journal.info(
                    "signal %s transmis a %s (HTTP %s)",
                    suffixe.lstrip("/") or "fin",
                    _hote(url),
                    reponse.status_code,
                )
        except httpx.HTTPError as erreur:
            # Volontairement avale. Voir la regle 1 du docstring du module.
            _journal.warning("signal de surveillance non transmis a %s : %s", _hote(url), erreur)

    def __enter__(self) -> Self:
        if not self._url:
            # Dit une fois, a l'entree : une surveillance absente doit se voir dans
            # les journaux, pas se deviner a l'absence de lignes.
            _journal.info("aucune URL de surveillance : la collecte n'annoncera rien.")
        self._envoyer("/start")
        return self

    def __exit__(
        self,
        type_erreur: type[BaseException] | None,
        erreur: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if type_erreur is not None:
            self.ajouter(f"exception : {type_erreur.__name__}: {erreur}")
        self._envoyer("/fail" if type_erreur is not None or self._echec else "/0")

    def marquer_echec(self) -> None:
        """Annonce un echec a la sortie, sans exception.

        L'ETL sort en 1 sans lever quand un controle qualite bloquant echoue : les
        donnees sont chargees et l'execution est deja journalisee. Le surveillant doit
        le savoir quand meme, sinon une collecte qui charge des donnees fausses passe
        pour une reussite.
        """
        self._echec = True
