#!/usr/bin/env bash
# La rotation des sauvegardes, rejouee sur un faux depot.
#
# **Elle a echoue au premier vrai passage, un lundi** : le dump etait ecrit et
# verifie, puis `ls` sur `hebdomadaire-*` n'a rien trouve, est sorti en 2, et
# `pipefail` a arrete le script. Le dump etait bon, la rotation non, et la
# sauvegarde comptait pour un echec.
#
# Les cas verifies ici sont ceux qu'on ne peut pas essayer sur le VPS sans attendre
# une semaine : un depot sans lien hebdomadaire, une hebdomadaire ancienne qui doit
# survivre a la rotation quotidienne, plusieurs sauvegardes le meme jour, un depot
# vide.
#
# **Ce test chargeait une copie de la logique, et c'etait son defaut** -- il le
# disait lui-meme. Le 02/12/2026 la rotation est passee de 2+1 a 7+4 dans
# `sauvegarder.sh` et ce test a continue d'annoncer « attendu 2 et 2 » sans broncher :
# un test qui recopie ce qu'il surveille ne surveille rien. Il **charge** desormais
# le vrai script et appelle sa vraie `rotation_des_dumps`, avec ses vraies
# constantes, et les attendus sont calcules a partir d'elles.
#
#     bash infra/tests/rotation.sh
set -euo pipefail

ICI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

# Le script est ecrit pour tourner sur le VPS : sans ce garde il ferait `cd` dans
# /opt/carburant et lirait le .env de production. Il est sourcable depuis le
# 02/12 et ne fait rien a l'import.
# shellcheck source=../scripts/sauvegarder.sh
. "$ICI/../scripts/sauvegarder.sh"

# Les constantes viennent du script, elles ne sont pas recopiees ici.
echo "rotation lue dans sauvegarder.sh : ${QUOTIDIENNES} quotidiennes + ${HEBDOMADAIRES} hebdomadaires"

# **Ce controle n'est pas decoratif.** Si un remaniement rendait le script non
# sourcable, ou renommait la fonction, le `.` ci-dessus echouerait -- mais si
# quelqu'un redefinissait les constantes *ici* pour « faire passer » le test, plus
# rien ne le dirait. On exige donc que les deux existent et soient plausibles.
for nom in QUOTIDIENNES HEBDOMADAIRES; do
  valeur=${!nom:-}
  if ! [[ "$valeur" =~ ^[1-9][0-9]*$ ]]; then
    echo "ECHEC : $nom vaut « $valeur » ; le script n'a pas ete charge correctement." >&2
    exit 1
  fi
done
if ! declare -F rotation_des_dumps > /dev/null; then
  echo "ECHEC : rotation_des_dumps n'a pas ete chargee depuis sauvegarder.sh." >&2
  exit 1
fi

# Le depot est redirige vers un repertoire jetable. `rotation_des_dumps` lit
# `$DEPOT` au moment de l'appel : l'ecraser apres le chargement suffit.
DEPOT=$(mktemp -d)
trap 'rm -rf "$DEPOT"' EXIT

# Pose N dumps, un par jour, en remontant depuis le 2026-12-01.
pose_des_jours() {
  local n=$1 i
  for ((i = 1; i <= n; i++)); do
    local jour
    jour=$(printf '2026-12-%02d' "$i")
    : > "$DEPOT/carburant-${jour}T000000Z.dump"
    touch -d "$jour" "$DEPOT/carburant-${jour}T000000Z.dump"
  done
}

compte_dumps() { find "$DEPOT" -maxdepth 1 -name 'carburant-*.dump' | wc -l; }

echo
echo "== 1. un repertoire sans aucun lien hebdomadaire (le cas qui a echoue)"
# Deux jours de plus que la rotation n'en garde : il doit en rester exactement
# QUOTIDIENNES, et la rotation ne doit pas sortir en erreur faute de lien.
pose_des_jours $((QUOTIDIENNES + 2))
rotation_des_dumps
restants=$(compte_dumps)
echo "  reste $restants fichiers (attendu $QUOTIDIENNES)"
[ "$restants" = "$QUOTIDIENNES" ] || { echo "  ECHEC"; exit 1; }

echo
echo "== 2. une hebdomadaire ancienne doit survivre a la rotation quotidienne"
rm -rf "${DEPOT:?}"/*
# Le plus ancien jour est hors de la fenetre quotidienne : seul le lien le sauve.
pose_des_jours $((QUOTIDIENNES + 3))
ln -s "carburant-2026-12-01T000000Z.dump" "$DEPOT/hebdomadaire-2026-W49"
touch -h -d "2026-12-01" "$DEPOT/hebdomadaire-2026-W49"
rotation_des_dumps
if [ -e "$DEPOT/carburant-2026-12-01T000000Z.dump" ]; then
  echo "  l'hebdomadaire du 01/12 a survecu : correct"
else
  echo "  ECHEC : l'hebdomadaire a ete supprimee"
  exit 1
fi

echo
echo "== 3. plusieurs sauvegardes le meme jour ne mangent qu'une place"
rm -rf "${DEPOT:?}"/*
# Trois le 01/12, puis une par jour. C'est exactement ce qui est arrive le 01/12 :
# trois executions dans l'heure occupaient trois des quatre places d'alors.
for h in 100000 110000 120000; do
  : > "$DEPOT/carburant-2026-12-01T${h}Z.dump"
  touch -d "2026-12-01" "$DEPOT/carburant-2026-12-01T${h}Z.dump"
done
for ((i = 2; i <= QUOTIDIENNES + 2; i++)); do
  jour=$(printf '2026-12-%02d' "$i")
  : > "$DEPOT/carburant-${jour}T100000Z.dump"
  touch -d "$jour" "$DEPOT/carburant-${jour}T100000Z.dump"
done
rotation_des_dumps
jours=$(find "$DEPOT" -maxdepth 1 -name 'carburant-*.dump' -printf '%f\n' \
  | cut -c12-21 | sort -u | wc -l)
fichiers=$(compte_dumps)
echo "  reste $fichiers fichiers sur $jours jours distincts (attendu $QUOTIDIENNES et $QUOTIDIENNES)"
[ "$jours" = "$QUOTIDIENNES" ] && [ "$fichiers" = "$QUOTIDIENNES" ] || {
  echo "  ECHEC"
  exit 1
}
# Et c'est le jour le plus **recent** qui survit, pas le plus ancien.
dernier=$(printf '2026-12-%02d' $((QUOTIDIENNES + 2)))
if [ -e "$DEPOT/carburant-${dernier}T100000Z.dump" ]; then
  echo "  les derniers jours sont gardes : correct"
else
  echo "  ECHEC : le jour le plus recent manque"
  exit 1
fi

echo
echo "== 4. un repertoire vide ne doit pas faire echouer le script"
rm -rf "${DEPOT:?}"/*
rotation_des_dumps
echo "  rotation sur repertoire vide : correct"

echo
echo "== 5. le script doit survivre a son arrivee par l'entree standard"
# **Le defaut de 16 h 50, le 02/12.** Le workflow envoie le script par l'entree
# standard (`ssh vps "sudo bash -s -- sauvegarder" < ce-fichier`) : bash ne pose
# alors pas `BASH_SOURCE`, et le garde « sourcable » ecrit une heure plus tot le
# lisait sous `set -u`. La sauvegarde est morte sur « BASH_SOURCE[0]: unbound
# variable » avant d'avoir rien fait -- et seule une vraie execution pouvait le
# montrer : le script se comporte correctement quand on le lance par son chemin.
#
# On rejoue donc ce mode d'invocation. Hors du VPS, le script echoue ensuite sur
# `cd /opt/carburant`, ce qui est **la bonne reponse** : cela prouve qu'il a pris
# le chemin d'execution. Ce que le test refuse, c'est de mourir avant.
sortie=$(bash -s -- action-inconnue < "$ICI/../scripts/sauvegarder.sh" 2>&1 || true)
if grep -q 'unbound variable' <<< "$sortie"; then
  echo "  ECHEC : le script meurt sur une variable non definie quand il arrive par stdin" >&2
  echo "$sortie" | sed 's/^/    /' >&2
  exit 1
fi
# Preuve positive qu'il est bien alle jusqu'au chemin d'execution, et n'a pas
# simplement rendu la main en se croyant source.
if ! grep -q '/opt/carburant' <<< "$sortie"; then
  echo "  ECHEC : le script n'a pas pris le chemin d'execution." >&2
  echo "$sortie" | sed 's/^/    /' >&2
  exit 1
fi
echo "  arrive par stdin, il prend le chemin d'execution : correct"

echo
echo "TOUT EST VERT"
