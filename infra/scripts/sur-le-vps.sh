#!/usr/bin/env bash
# Deploiement, execute SUR LE VPS.
#
# Ce script n'est jamais lance a la main : le workflow .github/workflows/
# deploiement.yml le copie sur le VPS et l'execute par ssh, juste apres
# preparer-le-vps.sh qui a installe Docker et ecrit /opt/carburant/.env.
#
# Il est idempotent : le rejouer sur une machine deja a jour ne casse rien.
set -euo pipefail

RACINE=/opt/carburant
cd "$RACINE"

# `sudo` systematiquement, et non l'appartenance au groupe `docker`. Celle-ci n'est
# lue qu'a l'ouverture de session : elle depend donc de l'ordre des connexions ssh
# d'un deploiement a l'autre, ce qui est exactement le genre de dependance qui casse
# une fois sur dix. Et le groupe `docker` equivaut de toute facon a root.
compose() { sudo docker compose -f compose.prod.yaml "$@"; }

titre() { printf '\n\033[1m== %s\033[0m\n' "$1"; }

titre "La machine"
# Releve a chaque deploiement : c'est ce qui decide de l'image PostGIS, des reglages
# de Postgres et de la necessite d'un swap. Voir docs/specs/infra.md.
echo "architecture : $(uname -m)"
echo "noyau        : $(uname -r)"
free -h || true
df -h "$RACINE" || true
sudo docker --version
sudo docker compose version

titre "Verification de la configuration"
test -f .env || { echo "Il manque $RACINE/.env : preparer-le-vps.sh a-t-il tourne ?" >&2; exit 1; }
# Droits 600 : le fichier porte le mot de passe de la base.
chmod 600 .env
compose config --quiet
echo "compose.prod.yaml et .env sont lisibles et coherents."

titre "Recuperation des images"
compose pull --quiet

titre "Base de donnees"
compose up -d --wait db

titre "Migrations"
# `run --rm` et non `exec` : le conteneur etl tourne en planificateur, et on ne veut
# pas d'une migration qui depende de son bon demarrage.
compose run --rm --no-deps etl etl migrate

titre "Facteurs d emission"
# Les facteurs de la Base Carbone ne changent qu'une fois par an, mais ils doivent
# bien etre charges une premiere fois : l'audit du 26/11/2026 a trouve la table vide
# partout. Cinq requetes a l'ADEME par deploiement, c'est negligeable.
#
# Un echec ici n'arrete pas le deploiement : les facteurs sont une donnee de
# reference, pas le chemin critique du site. Mais il se voit dans le journal.
if compose run --rm --no-deps etl etl facteurs; then
    echo "Facteurs d emission a jour."
else
    echo "::warning::Les facteurs d emission n ont pas pu etre recuperes. Le site reste servi ; relancer \`etl facteurs\` plus tard."
fi

titre "Demarrage de la pile"
# `--wait` attend que les healthchecks passent au vert, et echoue sinon : sans cela,
# un deploiement casse se terminerait en « succes ».
#
# En cas d echec, on dit **pourquoi** avant de sortir. Sans ces lignes, le journal
# du deploiement s arrete sur « container carburant_api is unhealthy » et il faut
# deviner : le 28/11/2026 la cause etait un `count(*)` sur 64 millions de lignes qui
# depassait les quatre secondes du healthcheck, et rien dans le journal ne le disait.
if ! compose up -d --wait --remove-orphans; then
    echo "::group::Pourquoi un conteneur est malade"
    for service in api web db caddy; do
        nom="carburant_${service}"
        echo "--- $nom : etat et dernieres sondes"
        sudo docker inspect "$nom" \
            --format '{{.State.Status}} / {{if .State.Health}}{{.State.Health.Status}}{{else}}pas de sonde{{end}}' \
            2>/dev/null || echo "conteneur absent"
        # Le journal de la sonde porte la sortie et le code de chaque tentative :
        # c est la seule trace de ce que le healthcheck a reellement obtenu.
        sudo docker inspect "$nom" --format '{{range .State.Health.Log}}sortie={{.ExitCode}} {{.Output}}{{end}}' \
            2>/dev/null | head -20 || true
        echo "--- $nom : 40 dernieres lignes"
        sudo docker logs --tail 40 "$nom" 2>&1 || true
    done
    echo "::endgroup::"
    exit 1
fi

titre "Verification"
# Depuis l'interieur du reseau Docker : a ce stade le DNS public ne pointe peut-etre
# pas encore sur la machine, et on veut savoir si la pile elle-meme repond.
sante=$(compose exec -T web node -e "
fetch('http://api:8000/v1/sante')
  .then(async (r) => { console.log(r.status, (await r.text()).slice(0, 300)) })
  .catch((e) => { console.log('injoignable', e.message); process.exit(1) })
")
echo "/v1/sante -> $sante"

accueil=$(compose exec -T caddy wget -qO- --server-response http://localhost/ 2>&1 | head -1 || true)
echo "Caddy -> ${accueil:-pas de reponse}"

titre "Journal de Caddy"
# L'obtention du certificat se joue ici : une erreur ACME n'apparait nulle part
# ailleurs, et de l'exterieur elle ressemble a une panne TLS incomprehensible.
compose logs --since 3m --no-log-prefix caddy 2>&1 | tail -25

titre "Etat final"
compose ps --format 'table {{.Service}}\t{{.Status}}'

titre "Menage"
# Les images remplacees s'accumulent vite sur un disque de VPS. On ne touche ni aux
# volumes ni aux conteneurs : uniquement aux images qui ne servent plus.
sudo docker image prune -f >/dev/null
echo "Images inutilisees supprimees."

titre "Sauvegarde planifiee"
# **La planification de GitHub ne tient pas ses rendez-vous, et c'est mesure.**
#
# `sauvegarde.yml` demandait une sauvegarde quotidienne a 3 h 41 UTC depuis le
# 01/12/2026 23 h 31. Le 02/12 a 17 h, le depot entier comptait **un seul run
# planifie** -- celui de `fiscalite.yml`, parti **20 heures apres** son heure. Les
# evenements `schedule` de GitHub sont « au mieux » : retardes, et parfois sautes.
# Toutes les sauvegardes faites jusqu'ici l'avaient ete a la main.
#
# La collecte, elle, tourne toutes les quinze minutes depuis une semaine, par
# supercronic **dans le VPS**. La sauvegarde rejoint donc la machine, sous systemd.
# Elle n'a de toute facon rien a faire ailleurs : c'est une operation locale.
#
# `Persistent=true` n'est pas decoratif : apres une machine eteinte ou un
# redemarrage pendant le creneau, systemd rattrape la sauvegarde manquee au
# demarrage. C'est precisement ce que cron -- et le planificateur de GitHub -- ne
# savent pas faire.
sudo tee /etc/systemd/system/carburant-sauvegarde.service > /dev/null <<'UNITE'
[Unit]
Description=Sauvegarde de la base Carburant
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
ExecStart=/bin/bash /opt/carburant/sauvegarder.sh sauvegarder
UNITE

sudo tee /etc/systemd/system/carburant-sauvegarde.timer > /dev/null <<'MINUTERIE'
[Unit]
Description=Sauvegarde quotidienne de la base Carburant

[Timer]
OnCalendar=*-*-* 03:41:00
Persistent=true

[Install]
WantedBy=timers.target
MINUTERIE

sudo systemctl daemon-reload
sudo systemctl enable --now carburant-sauvegarde.timer
sudo systemctl list-timers carburant-sauvegarde.timer --no-pager
