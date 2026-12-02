"""Le signal de vie de la collecte.

Les trois proprietes verifiees ici sont les trois regles du module, dans l'ordre :
ne jamais faire echouer la collecte, ne jamais journaliser l'URL, dire ce qui s'est
passe. Les deux premieres sont des garde-fous : sans test, elles se perdent au premier
remaniement, et leur absence ne se verrait qu'en production -- une collecte tuee par
son surveillant, ou une URL de capacite dans les journaux.
"""

from __future__ import annotations

import logging

import httpx
import pytest
from carburant_etl.surveillance import Surveillance

URL = "https://hc-ping.example/11111111-2222-3333-4444-555555555555"


def _transport(enregistre: list[httpx.Request], **reponse: object) -> httpx.MockTransport:
    def repondre(requete: httpx.Request) -> httpx.Response:
        enregistre.append(requete)
        return httpx.Response(**reponse)  # type: ignore[arg-type]

    return httpx.MockTransport(repondre)


@pytest.fixture
def envois(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    """Capture les requetes envoyees, sans reseau."""
    enregistre: list[httpx.Request] = []
    vrai_post = httpx.post

    def post(url: str, **kwargs: object) -> httpx.Response:
        with httpx.Client(transport=_transport(enregistre, status_code=200, text="OK")) as c:
            return c.post(url, content=kwargs.get("content"))  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "post", post)
    assert httpx.post is not vrai_post
    return enregistre


def test_sans_url_rien_n_est_envoye(envois: list[httpx.Request]) -> None:
    """Le developpement et la CI ne doivent pas changer de comportement."""
    with Surveillance(None) as veille:
        veille.ajouter("deux lignes")
    assert envois == []


def test_une_execution_reussie_envoie_demarrage_puis_zero(
    envois: list[httpx.Request],
) -> None:
    with Surveillance(URL) as veille:
        veille.ajouter("collecte #1 : 9 830 stations")

    chemins = [r.url.path.rsplit("/", 1)[-1] for r in envois]
    assert chemins == ["start", "0"], chemins
    # Le resume voyage avec le signal final, pas avec le demarrage.
    assert envois[1].content.decode() == "collecte #1 : 9 830 stations"


def test_un_echec_qualite_annonce_fail_sans_exception(
    envois: list[httpx.Request],
) -> None:
    """L'ETL sort en 1 sans lever quand un controle bloquant echoue.

    Sans `marquer_echec`, le gestionnaire de contexte annoncerait une **reussite** :
    une collecte qui charge des donnees fausses passerait pour bonne. C'est le defaut
    que ce test verrouille.
    """
    with Surveillance(URL) as veille:
        veille.marquer_echec()
        veille.ajouter("qualite [ECHEC] prix_suspects : 12,4 %")

    assert envois[-1].url.path.endswith("/fail")
    assert "prix_suspects" in envois[-1].content.decode()


def test_une_exception_annonce_fail_et_la_laisse_passer(
    envois: list[httpx.Request],
) -> None:
    """Un plantage doit alerter autant qu'un controle rouge -- et ne pas etre avale."""
    with pytest.raises(ValueError, match="base injoignable"), Surveillance(URL):
        raise ValueError("base injoignable")

    assert envois[-1].url.path.endswith("/fail")
    # Le type et le message de l'exception partent dans l'alerte : « aucun signal »
    # ne dit pas pourquoi, « ValueError: base injoignable » si.
    corps = envois[-1].content.decode()
    assert "ValueError" in corps
    assert "base injoignable" in corps


def test_une_panne_reseau_ne_fait_pas_echouer_la_collecte(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """**Regle 1.** Un surveillant qui casse ce qu'il surveille est pire que rien.

    Verifie en remettant le defaut : sans le `try/except` du module, ce test leve.
    """

    def post_qui_echoue(url: str, **kwargs: object) -> httpx.Response:
        raise httpx.ConnectError("name resolution failed")

    monkeypatch.setattr(httpx, "post", post_qui_echoue)

    with caplog.at_level(logging.WARNING), Surveillance(URL) as veille:
        veille.ajouter("collecte #1")
    # Aucune exception n'est sortie du bloc, et la panne est dite.
    assert "non transmis" in caplog.text


def test_un_identifiant_refuse_est_signale_sans_lever(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Une URL fausse rend 400 chez healthchecks.io : il faut le dire, pas planter.

    Mesure du 02/12/2026 contre le vrai service : un identifiant inexistant repond
    **400**, un identifiant valide **200 OK**. Sans ce journal, une URL mal recopiee
    donnerait une surveillance silencieusement inerte -- le pire des deux mondes.
    """

    def post_refuse(url: str, **kwargs: object) -> httpx.Response:
        return httpx.Response(400, text="not found", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post_refuse)

    with caplog.at_level(logging.WARNING), Surveillance(URL):
        pass
    assert "HTTP 400" in caplog.text
    assert "probablement faux" in caplog.text


def test_l_url_n_apparait_jamais_dans_les_journaux(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """**Regle 2.** L'URL est une capacite : qui la detient peut faire taire l'alerte.

    On n'en journalise que l'hote. Le test couvre les deux chemins qui journalisent --
    la panne reseau et le refus -- parce que c'est en ajoutant un message qu'on laisse
    fuiter une URL, pas en relisant celui qui existe.
    """
    secret = "11111111-2222-3333-4444-555555555555"

    def post_qui_echoue(url: str, **kwargs: object) -> httpx.Response:
        raise httpx.ConnectError("boum")

    def post_refuse(url: str, **kwargs: object) -> httpx.Response:
        return httpx.Response(400, request=httpx.Request("POST", url))

    for faux_post in (post_qui_echoue, post_refuse):
        caplog.clear()
        monkeypatch.setattr(httpx, "post", faux_post)
        with caplog.at_level(logging.WARNING), Surveillance(URL):
            pass
        assert caplog.text, "ce chemin doit journaliser quelque chose"
        assert secret not in caplog.text, caplog.text
        assert URL not in caplog.text, caplog.text
        # Et l'hote, lui, doit bien etre la : sinon le message est inexploitable.
        assert "hc-ping.example" in caplog.text


def test_le_resume_est_borne(envois: list[httpx.Request]) -> None:
    """Un resume sans borne finirait par depasser la limite du service (100 000 o).

    On s'arrete bien avant, a ce qui reste lisible dans une alerte.
    """
    with Surveillance(URL) as veille:
        for i in range(5_000):
            veille.ajouter(f"ligne {i} de remplissage")

    assert len(envois[-1].content) <= 10_000
