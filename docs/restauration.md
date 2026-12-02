# Restaurer la base

Que faire si la base de production est perdue, corrompue, ou si une migration a mal
tourné. **Lire la section 1 avant de toucher à quoi que ce soit.**

---

## 1. D'abord : est-ce qu'il faut vraiment restaurer ?

Ces données sont **reproductibles**. Tout ce que contient la base vient de sources
publiques, et le pipeline sait les recharger seul :

| Situation | Ce qu'il faut faire | Durée |
|---|---|---|
| La base est vide ou perdue | `etl backfill` puis `etl run` | ≈ 3 h 20 |
| Les prix du jour manquent | `etl run` | ≈ 1 min |
| Une migration a mal tourné | restaurer (section 3) | ≈ 10 min |
| Un bug a écrit de fausses valeurs | restaurer (section 3) | ≈ 10 min |

La restauration sert donc à **gagner trois heures**, et à revenir à un état connu
quand on ne sait pas d'où vient le problème. Elle n'est la seule copie de rien, et
c'est voulu : voir `docs/specs/infra.md` § sauvegardes.

**Ne restaurez pas par réflexe.** Si la cause n'est pas comprise, une restauration la
réintroduira à la prochaine exécution.

---

## 1 bis. Ce que le disque permet

**Mesuré le 02/12/2026**, après que Baptiste a porté le volume de 50 à 200 Go
dans la console Oracle Cloud :

```
sda                 200G
├─sda1              100M vfat        /boot/efi
├─sda2                2G xfs         /boot
└─sda3            197.9G LVM2_member
  ├─ocivolume-root 182.9G xfs        /            → 27 Go utilisés, 156 libres (15 %)
  └─ocivolume-oled    15G xfs        /var/oled    → 388 Mo utilisés (3 %)
```

**Une restauration complète tient donc largement** : la base occupe 8,5 Go et il
en reste 156 de libres. C'est l'inverse de la situation de la veille, et cela a
fait tomber trois contraintes qui n'étaient pas des choix :

| | avant (30 Go, 3,3 libres) | maintenant (183 Go, 156 libres) |
|---|---|---|
| Rotation | 2 quotidiennes + 1 hebdomadaire | **7 + 4**, les chiffres de la spec |
| Essai de restauration | le schéma, puis 6 tables | **toute la base** |
| Refus de restaurer | sous 2,5 Go (chiffre fixe, et faux) | **sous la taille de la base + 20 %** |

Deux choses apprises au passage, qui resserviront :

- **Le disque faisait 50 Go et non 30**, et 3,4 Gio n'étaient même pas
  partitionnés. Seul `parted … print free` le montrait : ni `df`, ni `lsblk`, ni
  `vgs` ne voient la place située au-delà de la dernière partition.
- **Agrandir le volume dans la console ne suffit pas.** La console change la taille
  du disque ; la partition, le groupe LVM et le système de fichiers gardent la
  leur, et `df` affiche exactement la même chose qu'avant. Il faut ensuite lancer
  l'action **`agrandir`** du workflow *Sauvegarde* (elle appelle `oci-growfs`, qui
  ne fait que grandir). Chez nous : 30 Go → 183 Go en une seconde, sans redémarrage
  et sans coupure du site.
  `/var/oled` — le volume de diagnostic de l'image Oracle Linux — immobilise
  toujours 15 Go pour 388 Mo utilisés. On le laisse : il est en XFS, qui ne se
  réduit pas, et la place ne manque plus.

## 2. Vérifier qu'une sauvegarde existe et se relit

Depuis GitHub, sans ouvrir de terminal : onglet **Actions** → **Sauvegarde** → **Run
workflow** → action **`restaurer-a-blanc`**.

Cela rejoue **l'intégralité** de la dernière sauvegarde dans une base temporaire —
jamais dans la base de production —, compte ce qu'on y retrouve, interroge PostGIS
autour du Prado, puis supprime la base temporaire. Le journal du workflow montre
les comptes et la durée.

Comptez du temps : ce sont 64 millions de lignes, 243 partitions et tous leurs
index à reconstruire, sur un processeur partagé. La durée réelle est notée dans
`docs/avancement.md` à chaque exécution.

C'est ce qu'il faut lancer **avant** toute migration risquée, et de temps en temps
sans raison : une sauvegarde qu'on n'a jamais restaurée n'est pas une sauvegarde,
c'est un fichier.

---

## 3. Restaurer pour de vrai

> **Opération destructive.** Elle remplace la base de production. Elle demande un
> accès ssh au VPS et **autant de place libre que la base occupe** — depuis
> l'agrandissement du volume, c'est le cas avec une large marge (section 1 bis).
> Faites quand même la section 2 d'abord : restaurer depuis une sauvegarde qu'on
> n'a jamais relue, c'est découvrir son état au pire moment.

### 3.1 Se connecter et regarder ce qu'on a

```bash
ssh opc@144.24.195.97
```

```bash
sudo ls -lh /var/sauvegardes/carburant/
```

Les fichiers sont nommés `carburant-AAAA-MM-JJTHHMMSSZ.dump`, en **heure UTC**. Les
liens `hebdomadaire-AAAA-Wnn` désignent celle du dimanche de cette semaine-là.

### 3.2 Arrêter ce qui écrit dans la base

Le collecteur tourne toutes les quinze minutes : s'il écrit pendant la restauration,
le résultat est un mélange des deux états.

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml stop etl api web mcp
```

### 3.3 Mettre l'état actuel de côté

Même abîmé, l'état actuel peut contenir quelque chose qui manque à la sauvegarde.
Le renommer coûte une seconde et ne peut rien casser.

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml exec -T db \
  psql -U carburant -d postgres -c \
  "ALTER DATABASE carburant RENAME TO carburant_avant_restauration;"
```

Si la commande échoue en disant que la base est utilisée, c'est qu'un conteneur y est
encore connecté : reprenez l'étape 3.2.

### 3.4 Restaurer

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml exec -T db \
  psql -U carburant -d postgres -c "CREATE DATABASE carburant;"
```

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml exec -T db \
  pg_restore -U carburant -d carburant --no-owner \
  < /var/sauvegardes/carburant/LE_FICHIER_CHOISI.dump
```

Remplacez `LE_FICHIER_CHOISI.dump` par le nom relevé à l'étape 3.1. Comptez quelques
minutes : la restauration est **séquentielle**, et elle le reste. Cette page portait
d'abord un `--jobs 2`, et la commande échouait — « parallel restore from standard
input is not supported ». C'est la première exécution réelle qui l'a montré, pas la
relecture.

`pg_restore` affiche des avertissements sur les extensions et les propriétaires :
c'est normal avec `--no-owner`, et ce ne sont pas des erreurs.

### 3.5 Vérifier avant de rouvrir

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml exec -T db \
  psql -U carburant -d carburant -c "
    SELECT 'stations', count(*) FROM marts.dim_station
    UNION ALL SELECT 'agregats', count(*) FROM marts.agregat_prix_jour
    UNION ALL SELECT 'executions', count(*) FROM meta.execution_etl;
    SELECT count(*) AS autour_du_prado FROM marts.dim_station
     WHERE ST_DWithin(geom, ST_MakePoint(5.3846, 43.2726)::geography, 10000);"
```

Attendu : de l'ordre de **9 800 stations**, des millions d'agrégats, et une
cinquantaine de stations autour du Prado. La dernière requête est la plus
importante : elle prouve que **PostGIS et les index ont suivi**, ce qu'un comptage
ne dit pas.

### 3.6 Rouvrir

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml up -d --wait
```

Puis, depuis n'importe où :

```bash
curl -s https://carburant.144-24-195-97.sslip.io/v1/sante
```

`statut` doit valoir `ok`. S'il vaut `degrade` avec `age_derniere_collecte_minutes`
élevé, c'est normal : la sauvegarde date, et la prochaine collecte (dans un quart
d'heure au plus) remettra le compteur à zéro. Pour ne pas attendre :

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml run --rm etl etl run
```

### 3.7 Faire le ménage, plus tard

Une fois certain que tout va bien — **pas le jour même** :

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml exec -T db \
  psql -U carburant -d postgres -c "DROP DATABASE carburant_avant_restauration;"
```

Tant qu'elle existe, elle occupe de la place, et le disque est à 84 %. Mais une base
de secours encombrante vaut mieux qu'une base de secours supprimée trop tôt.

---

## 4. Si la sauvegarde elle-même est illisible

Ce cas est improbable — chaque dump est relu par `pg_restore --list` avant de prendre
son nom définitif, et un dump interrompu reste en `.partiel`. Mais s'il arrive :

1. Essayez la précédente (étape 3.1, le fichier d'avant).
2. Sinon, reconstruisez depuis les sources publiques :

Depuis GitHub, sans terminal : onglet **Actions** → **Amorçage de l'historique** → **Run workflow**,
avec `annee_debut` = `2007` et `annee_fin` = l'année en cours. C'est exactement ce
qu'a fait l'amorçage du 26 novembre, et il est **idempotent** : relancer une année
déjà chargée n'ajoute aucune ligne, et une coupure se reprend à l'année interrompue.

Trois heures vingt, et on retrouve les mêmes vingt années.

En ligne de commande, si besoin — une année à la fois, `--annee` ne prend pas
d'intervalle :

```bash
cd /opt/carburant && sudo docker compose -f compose.prod.yaml run --rm etl etl migrate
```

```bash
cd /opt/carburant && for a in $(seq 2007 "$(date +%Y)"); do   sudo docker compose -f compose.prod.yaml run --rm etl etl backfill --annee "$a"; done
```

---

## 5. Ce qui n'est pas sauvegardé, et pourquoi

| | |
|---|---|
| Le code | il est dans git, et c'est git la sauvegarde |
| Les images Docker | reconstruites par la CI à chaque poussée sur `main` |
| Le `.env` du VPS | il contient des secrets ; il ne doit **pas** être dans un dump. Ses valeurs sont dans les secrets GitHub et dans `.env.example` pour la forme |
| Les certificats | Caddy les redemande seul à Let's Encrypt |
| Les fichiers bruts téléchargés | `data/raw/`, purgé à chaque collecte, retéléchargeable |

La seule chose irremplaçable serait donc le `.env`. **Si Baptiste perd le VPS en
entier**, il faut le réécrire : `infra/scripts/preparer-le-vps.sh` le reconstruit à
partir des secrets GitHub, et le déploiement reprend seul.
