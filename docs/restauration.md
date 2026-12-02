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

## 1 bis. Ce que le disque permet, et ce qu'il ne permet pas

**Mesuré le 02/12/2026** (action `mesurer` du workflow **Sauvegarde**) :

```
sda                  50G
├─sda1              100M vfat        /boot/efi
├─sda2                2G xfs         /boot
└─sda3             44.5G LVM2_member
  ├─ocivolume-root 29.5G xfs         /            → 27 Go utilisés, 3,3 libres (90 %)
  └─ocivolume-oled   15G xfs         /var/oled    → 388 Mo utilisés (3 %)
```

La base occupe 8,5 Go et Docker 12. Une restauration complète demande autant de
place que la base elle-même : **elle ne tient pas**. La tentative a échoué sur
« No space left on device » au milieu des partitions de 2019.

Deux choses que cette mesure a apprises :

- **Le disque fait 50 Go, pas 30.** Le volume logique monté sur `/` n'en prend que
  29,5 ; `/var/oled` — le volume de diagnostic de l'image Oracle Linux — en
  immobilise **15 pour 388 Mo utilisés**. Il est en XFS, qui **ne se réduit pas** :
  le récupérer veut dire supprimer le volume, pas le rétrécir.
- **Oracle offre 200 Go, boot et block confondus** ([documentation Always Free,
  consultée le 02/12/2026](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)) :
  « 200 GB total of combined boot volume and block volume Always Free Block Volume
  storage in the home region ». Agrandir ce disque **ne coûte rien**, à condition
  qu'aucun autre volume du compte ne consomme déjà ces 200 Go.

Conséquences, à connaître avant d'en avoir besoin :

- **L'essai automatique ne restaure qu'une partie** — le schéma en entier, puis les
  données de `dim_station`, `agregat_prix_jour` et `meta.execution_etl`. Il prouve
  que le dump se relit et que PostGIS suit. Il ne prouve pas qu'une restauration
  complète passerait.
- **Pour une vraie restauration complète**, il faut d'abord faire de la place :
  agrandir le volume dans la console Oracle Cloud puis lancer `sudo
  /usr/libexec/oci-growfs` sur le VPS, ou restaurer sur une autre machine. La
  section 3 suppose cette place disponible.
- **Ou bien** ne pas restaurer du tout et reconstruire depuis les archives
  publiques (section 4) : trois heures vingt, et aucune place supplémentaire
  nécessaire puisque la base est remplie au fur et à mesure.

## 2. Vérifier qu'une sauvegarde existe et se relit

Depuis GitHub, sans ouvrir de terminal : onglet **Actions** → **Sauvegarde** → **Run
workflow** → action **`restaurer-a-blanc`**.

Cela rejoue la dernière sauvegarde **dans une base temporaire**, jamais dans la base
de production, compte ce qu'on y retrouve, interroge PostGIS autour du Prado, puis
supprime la base temporaire. Le journal du workflow montre les comptes.

C'est ce qu'il faut lancer **avant** toute migration risquée, et de temps en temps
sans raison : une sauvegarde qu'on n'a jamais restaurée n'est pas une sauvegarde,
c'est un fichier.

---

## 3. Restaurer pour de vrai

> **Opération destructive.** Elle remplace la base de production. Elle demande un
> accès ssh au VPS, dix minutes, et **autant de place libre que la base occupe** —
> voir la section 1 bis : ce n'est pas le cas aujourd'hui. Faites la section 2
> d'abord.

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
