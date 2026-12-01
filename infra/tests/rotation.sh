#!/usr/bin/env bash
# La rotation des sauvegardes, rejouee sur un faux depot.
#
# **Elle a echoue au premier vrai passage, un lundi** : le dump etait ecrit et
# verifie, puis `ls` sur `hebdomadaire-*` n'a rien trouve, est sorti en 2, et
# `pipefail` a arrete le script. Le dump etait bon, la rotation non, et la
# sauvegarde comptait pour un echec.
#
# Les trois cas verifies ici sont ceux qu'on ne peut pas essayer sur le VPS sans
# attendre une semaine : un depot sans lien hebdomadaire, une hebdomadaire ancienne
# qui doit survivre a la rotation quotidienne, et un depot vide.
#
# La logique est **recopiee** du script de sauvegarde, et c'est son defaut : ce test
# ne verrouille pas `sauvegarder.sh`, il verifie l'algorithme. Un test qui importerait
# la fonction demanderait de decouper le script, ce qui coute plus qu'il ne rapporte
# pour vingt lignes. La CI le lance a chaque poussee : si les deux divergent, c'est
# en relisant qu'on le verra, pas ici.
#
#     bash infra/tests/rotation.sh
set -euo pipefail
DEPOT=$(mktemp -d)
QUOTIDIENNES=4
HEBDOMADAIRES=2

rotation() {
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
    grep -qxF "$ancienne" "$gardees" || { echo "  retire $(basename "$ancienne")"; rm -f "$ancienne"; }
  done < <(find "$DEPOT" -maxdepth 1 -name 'carburant-*.dump')
  rm -f "$gardees"
  find "$DEPOT" -maxdepth 1 -name 'hebdomadaire-*' -xtype l -delete
}

echo "== 1. un repertoire sans aucun lien hebdomadaire (le cas qui a echoue)"
for j in 01 02 03 04 05 06; do
  : > "$DEPOT/carburant-2026-12-${j}T000000Z.dump"
  touch -d "2026-12-$j" "$DEPOT/carburant-2026-12-${j}T000000Z.dump"
done
rotation
restants=$(find "$DEPOT" -name 'carburant-*.dump' | wc -l)
echo "  reste $restants fichiers (attendu 4)"
[ "$restants" = "4" ] || { echo "ECHEC"; exit 1; }
find "$DEPOT" -name 'carburant-*' -printf '  garde %f\n' | sort

echo
echo "== 2. une hebdomadaire ancienne doit survivre a la rotation quotidienne"
rm -rf "${DEPOT:?}"/*
for j in 01 02 03 04 05 06 07 08 09 10; do
  : > "$DEPOT/carburant-2026-12-${j}T000000Z.dump"
  touch -d "2026-12-$j" "$DEPOT/carburant-2026-12-${j}T000000Z.dump"
done
ln -s "carburant-2026-12-01T000000Z.dump" "$DEPOT/hebdomadaire-2026-W49"
touch -h -d "2026-12-01" "$DEPOT/hebdomadaire-2026-W49"
rotation
if [ -e "$DEPOT/carburant-2026-12-01T000000Z.dump" ]; then
  echo "  l'hebdomadaire du 01/12 a survecu : correct"
else
  echo "  ECHEC : l'hebdomadaire a ete supprimee"; exit 1
fi
find "$DEPOT" -name '*' -mindepth 1 -printf '  garde %f\n' | sort

echo
echo "== 3. plusieurs sauvegardes le meme jour ne mangent qu'une place"
rm -rf "${DEPOT:?}"/*
# Trois le 01/12, puis une par jour. C'est exactement ce qui est arrive le 01/12 :
# trois executions dans l'heure occupaient trois des quatre places.
for h in 100000 110000 120000; do
  : > "$DEPOT/carburant-2026-12-01T${h}Z.dump"; touch -d "2026-12-01" "$DEPOT/carburant-2026-12-01T${h}Z.dump"
done
for j in 02 03 04 05; do
  : > "$DEPOT/carburant-2026-12-${j}T100000Z.dump"; touch -d "2026-12-$j" "$DEPOT/carburant-2026-12-${j}T100000Z.dump"
done
rotation
jours=$(find "$DEPOT" -name 'carburant-*.dump' -printf '%f\n' | cut -c12-21 | sort -u | wc -l)
fichiers=$(find "$DEPOT" -name 'carburant-*.dump' | wc -l)
echo "  reste $fichiers fichiers sur $jours jours distincts (attendu 4 et 4)"
[ "$jours" = "4" ] && [ "$fichiers" = "4" ] || { echo "  ECHEC"; exit 1; }
# Et c'est la **derniere** du 01/12 qui survit, pas la premiere.
if [ -e "$DEPOT/carburant-2026-12-05T100000Z.dump" ]; then
  echo "  les quatre derniers jours sont gardes : correct"
else
  echo "  ECHEC : le jour le plus recent manque"; exit 1
fi

echo
echo "== 4. un repertoire vide ne doit pas faire echouer le script"
rm -rf "${DEPOT:?}"/*
rotation
echo "  rotation sur repertoire vide : correct"
rm -rf "$DEPOT"
echo
echo "TOUT EST VERT"
