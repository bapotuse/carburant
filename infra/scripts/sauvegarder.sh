#!/usr/bin/env bash
# Sauvegarde de la base de production, executee SUR LE VPS.
#
# Jamais lance a la main : .github/workflows/sauvegarde.yml le copie et l'execute
# par ssh. Trois modes, parce que la premiere chose a faire avec une sauvegarde est
# de savoir ce qu'elle coute, et la seconde de la restaurer pour de vrai.
#
#   mesurer            n'ecrit rien. Taille du dump, duree, place disponible.
#   sauvegarder        ecrit le dump, puis applique la rotation.
#   restaurer-a-blanc  rejoue la derniere sauvegarde dans une base temporaire,
#                      compte ses lignes, et la supprime.
#   agrandir           etend le systeme de fichiers racine au disque reellement
#                      attache. A lancer APRES avoir agrandi le volume dans la
#                      console Oracle : la console change la taille du disque, elle
#                      ne touche pas a la partition ni au volume logique.
#   essai-minuterie    declenche la minuterie systemd a la main et montre ce qu'elle
#                      a fait. Une minuterie qui n'a jamais sonne ne prouve rien.
#
# Le format est `custom` (-Fc) : compresse, et surtout restaurable **table par
# table**. Un dump SQL en clair de 64 millions de lignes ne se restaure qu'en entier.
set -euo pipefail

RACINE=/opt/carburant
DEPOT=/var/sauvegardes/carburant

# **7 et 4, enfin : les chiffres de la spec.** Ils avaient ete rabotes deux fois,
# et jamais par choix -- a 4+2 le 01/12 parce que le disque de 30 Go n'en laissait
# que 5,0 libres, puis a 2+1 le 02/12 apres l'avoir rempli a 100 %. Baptiste a
# agrandi le volume a 200 Go le 02/12 : `/` fait 183 Go et en laisse 157. La
# rotation de la spec demande 11 dumps a 505 Mo, soit **5,6 Go** -- 3,5 % du disque.
#
# L'historique court restait assume parce que ces donnees sont **reproductibles**
# (`etl backfill` reconstruit les vingt ans en 3 h 20). Il n'y a plus de raison de
# s'en contenter : une semaine de sauvegardes quotidiennes et un mois d'hebdomadaires
# couvrent un defaut qu'on ne remarque pas le jour meme -- ce qui est le cas le plus
# courant, et celui que 2+1 ne couvrait pas.
QUOTIDIENNES=7
HEBDOMADAIRES=4

# En dessous, on ne sauvegarde pas : un disque plein arrete Postgres, et une
# sauvegarde qui met la production a terre est pire que pas de sauvegarde.
#
# **1500 Mo etait trop bas, c'est 2000.** Le 02/12/2026 le disque est passe a 100 % :
# la sauvegarde s'etait arretee a temps, mais la restauration a blanc, elle, a rempli
# les 3,5 Go restants. Le garde-fou ne protege que ce qu'il surveille. Le seuil est
# garde tel quel apres l'agrandissement : il ne coute rien, et un disque de 183 Go
# peut se remplir aussi, plus lentement.
MARGE_MINIMALE_MO=2000

# La restauration, elle, demande **autant de place que la base**. Un chiffre fixe
# s'est trompe deux fois : 2500 Mo autorisait une restauration qui en demandait
# 8 500, et le meme 2500 serait devenu derisoire sur un disque de 183 Go. On lit donc
# la taille reelle de la base et on exige 20 % de plus -- la seule formulation qui
# reste juste quand la base grossit ou que le disque change.
marge_restauration_mo() {
  local base_mo
  base_mo=$(compose exec -T db psql -U "$UTILISATEUR" -d "$BASE" -tAc \
    "SELECT (pg_database_size('$BASE') / 1048576)::bigint" | tr -d '\r')
  echo $(( ${base_mo:-8500} * 12 / 10 ))
}

# **Sourcable sans rien faire.** `infra/tests/rotation.sh` charge ce fichier pour
# eprouver la vraie `rotation_des_dumps` avec les vraies constantes. Il recopiait
# auparavant les deux, et passait donc quoi que fasse ce script -- il a continue
# d'annoncer « attendu 2 et 2 » apres le passage a 7+4. Un test qui recopie ce
# qu'il surveille ne surveille rien.
#
# **Trois facons d'arriver ici, et la premiere compte le plus.**
#
#   1. Par l'entree standard : `ssh vps "sudo bash -s -- sauvegarder" < ce-fichier`,
#      ce que fait le workflow depuis le 02/12 -- un nettoyage qui ne peut pas
#      s'installer parce que le disque est plein ne sert a rien. Dans ce cas bash
#      **ne pose pas** `BASH_SOURCE`, et `$0` vaut « bash ».
#   2. Execute normalement : `bash sauvegarder.sh action`. `BASH_SOURCE[0]` et `$0`
#      sont tous deux le chemin du fichier.
#   3. Source par les tests : `BASH_SOURCE[0]` est le chemin, `$0` celui de
#      l'appelant.
#
# Donc « source » veut dire : `BASH_SOURCE[0]` est pose **et** differe de `$0`.
# Tester la seule egalite ne marche pas, et c'est l'erreur commise : sous `set -u`,
# lire `BASH_SOURCE[0]` quand il n'existe pas tue le script. La sauvegarde du
# 02/12 16 h 50 est morte sur « BASH_SOURCE[0]: unbound variable », et le cas 5 de
# `infra/tests/rotation.sh` existe pour que cela ne se reproduise pas.
if [ -n "${BASH_SOURCE[0]:-}" ] && [ "${BASH_SOURCE[0]}" != "${0}" ]; then
  SOURCE_POUR_TEST=1
else
  SOURCE_POUR_TEST=0
fi

if [ "$SOURCE_POUR_TEST" = 0 ]; then
  cd "$RACINE"
fi
compose() { docker compose -f compose.prod.yaml "$@"; }
titre() { printf '\n\033[1m== %s\033[0m\n' "$1"; }

# Les identifiants viennent du .env du VPS, jamais d'une valeur ecrite ici.
#
# **On le lit, on ne l'execute pas.** `set -a && . .env` paraissait plus court, mais
# un `.env` n'est pas du shell : la ligne
# `ETL_USER_AGENT=carburant/0.1 (+https://github.com/...)` contient des parentheses
# non protegees, et le chargement s'arretait dessus en laissant `set -a` actif et la
# moitie des variables absentes. Vu le 02/12/2026, quand le mode `nettoyer` est sorti
# en 128 sans rien faire. Lire deux cles ne demande pas d'interprete.
lire_cle() {
  local cle="$1" defaut="$2" valeur
  valeur=$(sed -n "s/^${cle}=//p" "$RACINE/.env" | tail -1 | tr -d '\r')
  # Les guillemets eventuels autour de la valeur ne font pas partie de la valeur.
  valeur="${valeur%\"}"
  valeur="${valeur#\"}"
  valeur="${valeur%\'}"
  valeur="${valeur#\'}"
  printf '%s' "${valeur:-$defaut}"
}
if [ "$SOURCE_POUR_TEST" = 0 ]; then
  UTILISATEUR=$(lire_cle POSTGRES_USER carburant)
  BASE=$(lire_cle POSTGRES_DB carburant)
fi

place_libre_mo() { df -Pm "$1" | awk 'NR==2 {print $4}'; }

# La rotation, a part : `nettoyer` s'en sert aussi, et il doit pouvoir la lancer
# **sans Docker** -- a 100 % de disque, `docker exec` lui-meme echoue.
rotation_des_dumps() {
  # `find` et non `ls` sur un motif : un glob sans correspondance fait sortir `ls`
  # en 2, et avec `pipefail` le script s'arrete. C'est ce qui est arrive au premier
  # vrai passage -- le dump etait ecrit et verifie, et la rotation a echoue parce
  # qu'aucun lien hebdomadaire n'existait encore, un lundi.
  #
  # **On garde N jours, pas N fichiers.** Trois executions dans la meme heure, le
  # 01/12, ont occupe trois des quatre places : il restait un seul jour d'historique
  # pour 1,5 Go. « Quotidiennes » veut dire des jours differents. On ne retient donc
  # que la derniere de chaque journee, et les N dernieres journees.
  local gardees
  gardees=$(mktemp)
  find "$DEPOT" -maxdepth 1 -name 'carburant-*.dump' -printf '%f\n' \
    | sort -r \
    | awk -F'carburant-' '{jour = substr($2, 1, 10); if (!(jour in vu)) { vu[jour] = 1; print }}' \
    | head -n "$QUOTIDIENNES" \
    | while read -r nom; do echo "$DEPOT/$nom"; done >> "$gardees"
  find "$DEPOT" -maxdepth 1 -name 'hebdomadaire-*' -type l -printf '%T@ %p\n' \
    | sort -rn | head -n "$HEBDOMADAIRES" | cut -d' ' -f2- \
    | while read -r lien; do readlink -f "$lien"; done >> "$gardees"

  while IFS= read -r ancienne; do
    if ! grep -qxF "$ancienne" "$gardees"; then
      echo "on retire $(basename "$ancienne")"
      rm -f "$ancienne"
    fi
  done < <(find "$DEPOT" -maxdepth 1 -name 'carburant-*.dump')
  rm -f "$gardees"

  # Les liens hebdomadaires qui ne pointent plus nulle part.
  find "$DEPOT" -maxdepth 1 -name 'hebdomadaire-*' -xtype l -delete
}

nettoyer() {
  # **La place d'abord.** Quand le disque est plein, tout le reste ment : scp
  # echoue, Postgres refuse d'ecrire, et les messages d'erreur parlent d'autre
  # chose. C'est ce qui a coute trois executions le 02/12/2026.
  titre "La place, avant toute chose"
  df -h /
  echo "libre : $(place_libre_mo /) Mo"

  titre "Les dumps"
  ls -lh "$DEPOT" 2>/dev/null || echo "aucun depot"

  # **Liberer de la place avant de parler a Docker.** A 100 %, `docker exec` lui-meme
  # echoue : « OCI runtime exec failed: no space left on device ». On ne peut donc
  # meme pas interroger Postgres. Ce que fait cette etape n'est pas une decision
  # nouvelle, c'est la rotation deja en place, appliquee sans Docker : on ne garde
  # que la derniere sauvegarde de chaque journee, et les restes `.partiel` s'en vont.
  titre "Rotation des dumps, sans Docker"
  rm -f "$DEPOT"/*.partiel 2>/dev/null || true
  rotation_des_dumps
  echo "libre : $(place_libre_mo /) Mo"

  titre "Les bases d'essai restees en place"
  # Une restauration a blanc interrompue peut laisser sa base temporaire : elle
  # occupe alors plusieurs gigaoctets sur un disque deja juste, et un disque plein
  # arrete Postgres. Arrive le 02/12/2026, quand la restauration a manque de place.
  echo "utilisateur : $UTILISATEUR | base : $BASE"
  local restes code
  # `|| code=$?` : sans cela, `set -e` arrete le script sur l'echec de la requete
  # **sans rien dire**, et on lit un code de sortie sans savoir d'ou il vient. C'est
  # ce qui est arrive deux fois de suite le 02/12.
  code=0
  restes=$(compose exec -T db psql -U "$UTILISATEUR" -d postgres -tAc \
    "SELECT datname FROM pg_database WHERE datname LIKE 'essai_restauration_%'" 2>&1) || code=$?
  if [ "$code" -ne 0 ]; then
    echo "la requete a echoue (code $code) :" >&2
    echo "$restes" >&2
    exit "$code"
  fi
  restes=$(printf '%s' "$restes" | tr -d '\r')
  if [ -z "$restes" ]; then
    echo "aucune."
  else
    echo "$restes" | while read -r nom; do
      [ -n "$nom" ] || continue
      echo "on supprime $nom"
      compose exec -T db psql -U "$UTILISATEUR" -d postgres \
        -c "DROP DATABASE IF EXISTS $nom WITH (FORCE);"
    done
  fi

  titre "La place"
  df -hT / "$DEPOT" 2>/dev/null || df -hT /
  compose exec -T db psql -U "$UTILISATEUR" -d postgres -c \
    "SELECT datname, pg_size_pretty(pg_database_size(datname)) FROM pg_database ORDER BY pg_database_size(datname) DESC;"
}

# Agrandir le volume dans la console Oracle ne suffit pas : le disque grandit, mais
# la partition, le groupe LVM et le systeme de fichiers gardent leur taille. Tant que
# cette commande n'a pas tourne, `df` affiche exactement la meme chose qu'avant et on
# croit que l'agrandissement a echoue.
#
# `oci-growfs` est fourni par les utilitaires OCI, presents dans l'image Oracle
# Linux. Il ne fait que grandir : s'il n'y a rien a prendre, il le dit et sort.
# Procedure officielle : docs.oracle.com, « Extending the Partition for a Boot
# Volume » -- « extend the root partition and then grow the file system using the
# oci-growfs operation ».
agrandir() {
  titre "Avant"
  lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS 2>/dev/null || true
  df -hT / 2>/dev/null || true

  titre "Extension"
  if [ ! -x /usr/libexec/oci-growfs ]; then
    echo "oci-growfs absent : installer le paquet oci-utils." >&2
    exit 1
  fi
  /usr/libexec/oci-growfs -y

  titre "Apres"
  lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS 2>/dev/null || true
  df -hT / 2>/dev/null || true
  echo "libre sur / : $(place_libre_mo /) Mo"
  echo
  echo "Si la taille n'a pas bouge : le volume n'a pas ete agrandi dans la console,"
  echo "ou l'agrandissement est encore en cours (etat PROVISIONING)."
}

mesurer() {
  titre "Le disque, en detail"
  # Pas seulement `df` : les images Oracle Linux posent un LVM, et le volume logique
  # n'occupe pas toujours tout le disque. S'il reste de la place non allouee dans le
  # groupe, on peut agrandir sans rien payer ni rien deplacer. C'est la premiere
  # chose a savoir avant de parler de stockage objet a Baptiste.
  lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS 2>/dev/null || true
  echo
  vgs 2>/dev/null || echo "pas de LVM"
  echo
  lvs 2>/dev/null || true
  echo
  # La place non partitionnee ne se voit nulle part ailleurs : ni dans `df`, ni dans
  # `lsblk`, ni dans `vgs`. Si le disque est plus grand que la somme des partitions,
  # `agrandir` la recupere sans que personne n'ait rien a payer.
  parted -s /dev/sda unit GiB print free 2>/dev/null || true

  titre "La place"
  df -hT / "$DEPOT" 2>/dev/null || df -hT /
  echo "base : $(compose exec -T db psql -U "$UTILISATEUR" -d "$BASE" -tAc \
    "select pg_size_pretty(pg_database_size('$BASE'))")"

  titre "Qui occupe la place"
  # `df` dit combien il reste, jamais a cause de quoi. Sans cette liste, l'incident
  # du 02/12 s'est diagnostique trois fois a cote. On regarde aussi les autres
  # systemes de fichiers : l'image Oracle Linux pose un volume `/var/oled` de 15 Go
  # pour ses diagnostics, qui est pris sur le meme disque de 50 Go et qu'on oublie
  # en ne lisant que la ligne de `/`.
  df -hT -x tmpfs -x devtmpfs -x overlay 2>/dev/null || true
  echo
  du -shx /var/lib/docker "$DEPOT" "$RACINE" /var/log /var/oled 2>/dev/null \
    | sort -rh || true
  echo
  # `/var/lib/docker` melange les images et le volume de la base : sans cette
  # ventilation on croit a des images qui s'accumulent la ou c'est la base qui
  # grossit, et on va nettoyer au mauvais endroit.
  docker system df 2>/dev/null || true
  echo
  ls -lh "$DEPOT" 2>/dev/null || echo "aucune sauvegarde"

  titre "Ce que pese un dump"
  # Ecrit dans le vide : on mesure sans avoir besoin de la place pour le garder.
  local debut fin octets
  debut=$(date +%s)
  octets=$(compose exec -T db pg_dump -U "$UTILISATEUR" -d "$BASE" -Fc -Z 6 | wc -c)
  fin=$(date +%s)
  echo "dump : $(numfmt --to=iec "$octets") en $((fin - debut)) s"
  local total=$(( (QUOTIDIENNES + HEBDOMADAIRES) * octets / 1048576 ))
  echo "rotation ${QUOTIDIENNES}+${HEBDOMADAIRES} : ${total} Mo"
  echo "libre sur / : $(place_libre_mo /) Mo"
  if [ "$total" -gt "$(place_libre_mo /)" ]; then
    echo "ATTENTION : la rotation prevue ne tient pas sur ce disque."
  fi
}

sauvegarder() {
  mkdir -p "$DEPOT"

  # Les restes d'une execution interrompue : ils occupent la place et ne servent a
  # rien, la rotation ne les connait pas. Le workflow annule du 01/12 en a laisse un.
  if compgen -G "$DEPOT"/*.partiel > /dev/null; then
    titre "On retire les dumps interrompus"
    ls -lh "$DEPOT"/*.partiel
    rm -f "$DEPOT"/*.partiel
  fi

  titre "La place avant"
  local libre
  libre=$(place_libre_mo "$DEPOT")
  echo "libre : ${libre} Mo"
  if [ "$libre" -lt "$MARGE_MINIMALE_MO" ]; then
    echo "moins de ${MARGE_MINIMALE_MO} Mo libres : on ne sauvegarde pas." >&2
    echo "La production passe avant la sauvegarde : un disque plein arrete Postgres." >&2
    ls -lh "$DEPOT" 2>/dev/null || true
    exit 1
  fi

  local horodatage fichier octets debut fin
  horodatage=$(date -u +%Y-%m-%dT%H%M%SZ)
  fichier="$DEPOT/carburant-$horodatage.dump"

  titre "Sauvegarde"
  debut=$(date +%s)
  # Dans un fichier temporaire d'abord : un dump interrompu ne doit jamais porter
  # le nom d'une sauvegarde valide, sinon la rotation finirait par ne garder que
  # des fichiers tronques.
  compose exec -T db pg_dump -U "$UTILISATEUR" -d "$BASE" -Fc -Z 6 > "$fichier.partiel"
  fin=$(date +%s)

  # Et on verifie qu'il se relit avant de lui donner son nom definitif.
  #
  # Dans le conteneur de la base, qui a deja `pg_restore`, et en lui **donnant le
  # dump sur l'entree standard**. La premiere version lancait un `docker run -i`
  # separe : `-i` garde l'entree standard ouverte, pg_restore lisait son fichier en
  # argument sans jamais la fermer, et le pas restait bloque indefiniment. Vu sur le
  # VPS, workflow annule au bout de dix minutes pour un dump de trois.
  if ! compose exec -T db pg_restore --list < "$fichier.partiel" > /dev/null; then
    echo "le dump ne se relit pas : on le jette." >&2
    rm -f "$fichier.partiel"
    exit 1
  fi
  mv "$fichier.partiel" "$fichier"
  octets=$(stat -c %s "$fichier")
  echo "$(basename "$fichier") : $(numfmt --to=iec "$octets") en $((fin - debut)) s"

  titre "Rotation"
  # Les hebdomadaires sont celles du dimanche : on les marque plutot que d'en faire
  # une copie, pour ne pas doubler la place occupee.
  if [ "$(date -u +%u)" = "7" ]; then
    ln -sf "$(basename "$fichier")" "$DEPOT/hebdomadaire-$(date -u +%G-W%V)"
  fi

  rotation_des_dumps

  titre "Ce qui reste"
  ls -lh "$DEPOT"
  df -h "$DEPOT"
}

# **Ce que ce decoupage a appris, et pourquoi il n'existe plus.**
#
# Pendant une journee, l'essai ne restaurait que six tables : la base entiere --
# 8,5 Go -- ne tenait pas dans les 3,5 Go qui restaient sur un disque de 30. Le
# volume est passe a 200 Go le 02/12 et l'essai rejoue desormais tout. Les trois
# pieges rencontres en chemin valent d'etre gardes, parce qu'ils se reposeront a
# quiconque voudra restaurer une partie d'un dump :
#
# 1. **`pg_restore --table` filtre sur le nom seul.** `marts.dim_station` ne
#    correspond a rien : le premier essai a restaure le schema avec ses 243
#    partitions et **zero ligne**, en cinq secondes, et s'est declare content. Le
#    schema se filtre separement, avec `--schema`.
# 2. **`--data-only` charge dans l'ordre de l'archive, pas des dependances.**
#    `agregat_prix_jour` y precede `dim_carburant` qu'elle reference : la cle
#    etrangere echoue meme quand les deux tables sont demandees ensemble. Il fallait
#    deux invocations -- ou `--disable-triggers`, qui exige d'etre superutilisateur.
# 3. **Un essai qui ne compte pas ses lignes ne prouve rien.** D'ou le refus
#    au-dessous de mille stations, qui est reste.

restaurer_a_blanc() {
  local derniere temporaire
  derniere=$(ls -1t "$DEPOT"/carburant-*.dump 2>/dev/null | head -1)
  if [ -z "$derniere" ]; then
    echo "aucune sauvegarde a restaurer." >&2
    exit 1
  fi
  temporaire="essai_restauration_$(date -u +%s)"

  titre "Restauration a blanc de $(basename "$derniere")"
  local libre exige
  libre=$(place_libre_mo /)
  exige=$(marge_restauration_mo)
  echo "libre : ${libre} Mo ; exige : ${exige} Mo (taille de la base + 20 %)"
  if [ "$libre" -lt "$exige" ]; then
    echo "moins de ${exige} Mo libres : on ne restaure pas." >&2
    echo "Une restauration qui remplit le disque arrete Postgres, et c'est arrive" >&2
    echo "le 02/12/2026. Faire de la place d'abord : \`nettoyer\`, ou agrandir le" >&2
    echo "volume dans la console Oracle puis lancer \`agrandir\`." >&2
    exit 1
  fi
  # Une base **temporaire**, jamais la base de production : une restauration qui
  # ecrase ce qu'elle est censee proteger est le scenario qu'on veut eviter.
  compose exec -T db psql -U "$UTILISATEUR" -d postgres -c "CREATE DATABASE $temporaire;"
  # shellcheck disable=SC2064
  # `WITH (FORCE)` : une restauration interrompue laisse parfois une connexion
  # ouverte, et un `DROP DATABASE` ordinaire echoue alors en silence -- la base
  # d'essai reste, avec ses gigaoctets, sur un disque deja juste.
  trap "compose exec -T db psql -U '$UTILISATEUR' -d postgres -c 'DROP DATABASE IF EXISTS $temporaire WITH (FORCE);' || true" EXIT

  echo "place libre avant : $(place_libre_mo /) Mo"
  local debut fin
  debut=$(date +%s)
  # **Pas de `--jobs`.** Un restore parallele ne sait pas lire l'entree standard --
  # « parallel restore from standard input is not supported » -- et le dump est sur
  # l'hote, pas dans le conteneur.
  #
  # **Tout, en une seule passe.** C'est la troisieme version de ce pas, et la
  # premiere qui prouve ce qu'elle est censee prouver.
  #
  # La deuxieme restaurait le schema puis les donnees de six tables, parce que la
  # base entiere -- 8,5 Go -- ne tenait pas dans les 3,5 Go qui restaient. Elle
  # montrait que le dump se relisait ; elle ne montrait pas qu'une restauration
  # complete passerait, et la procedure le disait noir sur blanc. Depuis
  # l'agrandissement du volume a 200 Go, `/` en laisse 157 : le decoupage en tables
  # n'a plus de raison d'etre, et c'est **l'integralite** de la sauvegarde qui est
  # rejouee -- les 64 millions de changements de prix, leurs 243 partitions et tous
  # les index.
  #
  # Du meme coup disparaissent les deux contournements que le decoupage imposait :
  # l'ordre des cles etrangeres en deux invocations, et `--table`, qui ne sait pas
  # qualifier un schema et aurait pris une table homonyme dans un autre.
  compose exec -T db pg_restore -U "$UTILISATEUR" -d "$temporaire" --no-owner \
    < "$derniere"
  fin=$(date +%s)
  echo "restauree en $((fin - debut)) s"
  echo "place libre apres : $(place_libre_mo /) Mo"

  titre "Ce qu'on retrouve"
  # **On exige des lignes.** Le premier essai a restaure le schema et rien d'autre,
  # et s'est declare content : un essai de restauration qui ne verifie pas qu'il a
  # restaure quelque chose ne vaut pas mieux que pas d'essai.
  local stations
  stations=$(compose exec -T db psql -U "$UTILISATEUR" -d "$temporaire" -tAc \
    "SELECT count(*) FROM marts.dim_station" | tr -d '\r')
  if [ "${stations:-0}" -lt 1000 ]; then
    echo "seulement ${stations:-0} stations restaurees : la sauvegarde est suspecte." >&2
    exit 1
  fi

  # **Et on compte les prix, qui sont la raison d'etre de la sauvegarde.**
  #
  # La premiere version de cette verification comptait les stations, les agregats et
  # les partitions -- tout sauf `fact_prix`, parce que l'essai d'alors ne restaurait
  # pas ses donnees. Elle a survecu au passage a la restauration complete, et aurait
  # donc declare « reussie » une restauration ou les 64 millions de changements de
  # prix manquaient : les 243 partitions existaient, vides, et rien ne s'en
  # plaignait. C'est exactement le defaut du tout premier essai, un cran plus haut.
  #
  # Un vrai `count(*)` sur 64 millions de lignes, pas une estimation : `reltuples`
  # vaut -1 sur une table que personne n'a encore analysee, ce qui est le cas d'une
  # base qui vient d'etre restauree. Compte une trentaine de secondes.
  local prix
  prix=$(compose exec -T db psql -U "$UTILISATEUR" -d "$temporaire" -tAc \
    "SELECT count(*) FROM marts.fact_prix" | tr -d '\r')
  echo "changements de prix restaures : ${prix:-0}"
  if [ "${prix:-0}" -lt 50000000 ]; then
    echo "seulement ${prix:-0} changements de prix : la restauration est incomplete." >&2
    echo "La base de production en compte plus de 64 millions. Une sauvegarde qui" >&2
    echo "ne les rend pas ne protege rien." >&2
    exit 1
  fi

  compose exec -T db psql -U "$UTILISATEUR" -d "$temporaire" -c "
    SELECT 'stations' AS objet, count(*)::text AS valeur FROM marts.dim_station
    UNION ALL SELECT 'carburants', count(*)::text FROM marts.dim_carburant
    UNION ALL SELECT 'agregats', count(*)::text FROM marts.agregat_prix_jour
    UNION ALL SELECT 'facteurs CO2', count(*)::text FROM marts.ref_facteur_emission
    UNION ALL SELECT 'executions', count(*)::text FROM meta.execution_etl
    UNION ALL SELECT 'partitions de fact_prix', count(*)::text FROM pg_inherits
                      WHERE inhparent = 'marts.fact_prix'::regclass;"

  # Une base restauree doit aussi **repondre** : un comptage ne prouve pas que les
  # index et PostGIS ont suivi.
  # `geom`, pas `geo` : le premier essai a sorti « column "geo" does not exist », et
  # la procedure ecrite donnait la meme requete fausse a Baptiste.
  compose exec -T db psql -U "$UTILISATEUR" -d "$temporaire" -c "
    SELECT count(*) AS stations_autour_du_prado
      FROM marts.dim_station
     WHERE ST_DWithin(geom, ST_MakePoint(5.3846, 43.2726)::geography, 10000);"
}

# La minuterie, eprouvee pour de vrai.
#
# Le deploiement installe `carburant-sauvegarde.timer` et `systemctl list-timers`
# montre qu'elle est armee. Cela ne prouve pas qu'elle **fonctionne** : le service
# tourne sous systemd, en root, avec l'environnement de systemd -- pas celui d'une
# session ssh. Un `docker` absent du PATH, un `WorkingDirectory` manquant ou un
# `.env` illisible ne se verraient qu'au premier rendez-vous, a 3 h 41, en silence.
#
# C'est la lecon du 01/12/2026, ou l'alerte etait en place depuis une heure et
# n'aurait rien notifie : **ce qui n'a jamais sonne n'est pas verifie**. On declenche
# donc le service a la main, on attend qu'il finisse, et on montre son verdict.
essai_minuterie() {
  titre "Le fichier que systemd va executer"
  # Pas celui-ci : systemd lance `/opt/carburant/sauvegarder.sh`, installe par le
  # dernier deploiement. Les deux peuvent diverger, et c'est arrive -- le premier
  # essai est mort sur « line 505: ce: command not found » alors que le fichier du
  # depot en comptait 504. On regarde donc ce qui est vraiment la.
  local installe=/opt/carburant/sauvegarder.sh
  if [ ! -f "$installe" ]; then
    echo "$installe est absent : le deploiement ne l'a pas installe." >&2
    exit 1
  fi
  echo "lignes   : $(wc -l < "$installe")"
  echo "empreinte: $(md5sum "$installe" | cut -d' ' -f1)"
  echo "date     : $(date -r "$installe" -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "syntaxe  : $(bash -n "$installe" 2>&1 && echo 'correcte')"
  echo "--- vingt dernieres lignes ---"
  tail -20 "$installe" | cat -A | sed 's/\$$//'

  titre "Etat de la minuterie"
  systemctl list-timers carburant-sauvegarde.timer --all --no-pager

  titre "Declenchement a la main"
  # `--wait` rend la main quand le service a fini, et propage son code de sortie :
  # sans lui on verrait « started » et rien de plus.
  if systemctl start --wait carburant-sauvegarde.service; then
    echo "le service a rendu la main sans erreur."
  else
    echo "LE SERVICE A ECHOUE." >&2
  fi

  titre "Verdict de systemd"
  systemctl status carburant-sauvegarde.service --no-pager -l || true

  titre "Ce que le service a ecrit"
  journalctl -u carburant-sauvegarde.service -n 40 --no-pager

  # Le code de sortie du dernier passage, tel que systemd l'a retenu.
  local resultat
  resultat=$(systemctl show carburant-sauvegarde.service -p Result --value)
  echo
  echo "Result=$resultat"
  if [ "$resultat" != "success" ]; then
    echo "La minuterie ne sauvegarderait pas a 3 h 41." >&2
    exit 1
  fi
}

# Sourcé par les tests : on ne lance rien.
if [ "$SOURCE_POUR_TEST" = 1 ]; then
  return 0
fi

case "${1:-sauvegarder}" in
  nettoyer) nettoyer ;;
  mesurer) mesurer ;;
  sauvegarder) sauvegarder ;;
  restaurer-a-blanc) restaurer_a_blanc ;;
  agrandir) agrandir ;;
  essai-minuterie) essai_minuterie ;;
  *) echo "usage: $0 {nettoyer|mesurer|sauvegarder|restaurer-a-blanc|agrandir|essai-minuterie}" >&2
     exit 2 ;;
esac
