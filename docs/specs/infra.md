# Spécification — infrastructure et production

## Local
- Docker Compose : `db` (PostgreSQL ≥ 16 + PostGIS, dernière version majeure disponible pour l'architecture cible), `etl`, `api`, `web`, plus `caddy` en production. Healthcheck sur chaque service, utilisateurs non-root, base jamais exposée hors du réseau Docker.
- Noms de projet, réseaux et volumes préfixés : le VPS hébergera aussi d'autres projets de Baptiste (un projet de mini-jeux est prévu). Ne suppose jamais que le projet est seul sur la machine.

## VPS Oracle Cloud (Free Tier, créé en novembre 2026, encore vide)

**[23/11/2026] Ce qu'on sait :** `opc@144.24.195.97`. L'utilisateur `opc` signifie que
l'instance tourne sous **Oracle Linux**, pas Ubuntu : le pare-feu local est `firewalld`
(et non les règles iptables des images Ubuntu d'Oracle), et le gestionnaire de paquets
est `dnf`. Architecture et ressources encore inconnues (voir `docs/a-verifier.md`).
- Vérifie d'abord l'architecture (`uname -m` : aarch64 sur une instance Ampere A1) et les ressources (`free -h`, `df -h`). **[23/11/2026]** Ces valeurs sont inconnues à ce jour : voir `docs/a-verifier.md` ligne 9. Elles déterminent l'image PostGIS, les réglages Postgres et la nécessité d'un swap. **Prévoir ≈ 7 Go pour la base** si l'historique complet est chargé (6,5 Go mesurés pour 64 M de lignes). Adapte-toi : images multi-architecture (buildx amd64 + arm64) construites en CI et publiées sur GHCR ; si la RAM est faible (instance micro), swap, réglages Postgres réduits et aucun build sur le VPS.
- **[corrigé 23/11/2026] Vérifié : `postgis/postgis` n'a toujours aucune image arm64**, y compris sur les tags poussés le jour même (`18-3.7`, `17-3.7`, `latest` : `linux/amd64` seulement).
  → **Local (amd64) : `postgis/postgis:18-3.7`** — testé en fonctionnement, PostgreSQL 18.7, `COPY` de 5 297 799 lignes en 14 s, `ST_DWithin` 10 km + dernier prix par station en 13,7 ms.
  → **Production : décider après `uname -m`.** Si aarch64 (Ampere A1) : **`imresamu/postgis:18-3.6-alpine`** (multi-arch amd64 + arm64, maintenu par le mainteneur des images PostGIS officielles, reconstruit quotidiennement). Dans ce cas **aligner PostGIS sur 3.6 en local aussi**, pour ne pas avoir un écart de version entre développement et production.
  → Repli si besoin : `postgres:18` officiel (multi-arch) + paquet PostGIS installé dans une image maison. Choix final noté dans decisions.md au Jalon 1.
- Réseau : ouvrir 80 et 443 à deux niveaux. D'une part la liste de sécurité (ou le NSG) du VCN dans la console Oracle : action de Baptiste, à guider. D'autre part le pare-feu de l'instance : les images Ubuntu d'Oracle embarquent des règles iptables restrictives. SSH par clé uniquement.
- **[corrigé 23/11/2026] Le déploiement ne part pas de la session Claude, mais de GitHub Actions.**
  Constaté : la session tourne dans un conteneur dont la sortie réseau passe par un proxy
  qui ne gère que HTTPS. SSH est du TCP brut sur le port 22 : il est refusé
  (`ConnectionRefusedError`), et l'IP du VPS n'est de toute façon joignable ni en HTTP ni
  en HTTPS depuis ce conteneur. Aucun réglage ne change cela : c'est une limite de
  l'environnement, pas de la configuration du VPS.
  → **`make deploy` déclenche le workflow de déploiement** (`gh workflow run deploy.yml`),
  qui s'exécute sur un runner GitHub, lequel a un accès réseau sans restriction. C'est le
  runner qui ouvre la connexion ssh vers le VPS, avec une clé de déploiement rangée dans
  les secrets du dépôt. Baptiste n'a donc jamais à coller de clé privée dans la
  conversation, et la session Claude ne détient aucun accès au VPS.
  → Corollaire : `uname -m`, `free -h` et `df -h` sont lus par la **première exécution du
  workflow**, qui les affiche dans son journal. C'est de là que viendra le choix de
  l'image PostGIS (amd64 ou arm64).

## Caddy
Reverse proxy partagé (un bloc par site, pour accueillir les autres projets), HTTPS automatique (il faut un nom de domaine qui pointe vers l'IP ; sans domaine, propose un sous-domaine gratuit type DuckDNS), compression, en-têtes de sécurité (CSP compatible avec MapLibre et ses workers), cache long des assets versionnés. Routes : site, API, `/mcp` pour le serveur MCP HTTP.

**[corrigé 24/11/2026] La CSP n'est pas posée par Caddy pour le site.** Mesuré : Nuxt émet
deux scripts **en ligne** dans chaque page (carte d'import, configuration publique). Une
politique `script-src 'self'` posée par le proxy les bloque, et le site reste une page statique
où plus rien ne répond. Le site pose donc sa propre politique, avec un **nonce par requête**
(`web/server/plugins/csp.ts`). Caddy pose les autres en-têtes de sécurité pour tout le monde,
et une CSP distincte pour l'API, plus permissive parce que Swagger UI charge ses fichiers
depuis jsdelivr. Deux en-têtes CSP sur une même réponse ne s'additionnent pas : le navigateur
applique l'intersection.

**[précisé 24/11/2026]** Pas de directive `email` : une variable d'environnement vide produit
un `email` sans argument et Caddy redémarre en boucle. Et pas de `Cache-Control` ajouté sur
`/_nuxt/*` : Nitro l'envoie déjà. Le Caddyfile est validé et vérifié en format par la CI.

## CI/CD (GitHub Actions)
- À chaque push et PR : lint, typage, tests Python (avec un service PostGIS), tests front, Playwright, Lighthouse CI en profil mobile, vérification que le client API généré est à jour.
- Sur `main` : build des images multi-architecture, publication sur GHCR.
- Déploiement : `make deploy` (ssh, `docker compose pull && docker compose up -d`, migrations, smoke test). Automatisable via Actions si Baptiste ajoute la clé de déploiement aux secrets du dépôt (à guider).
- Compte GitHub de Baptiste : `bapotuse`. Création du dépôt avec `gh` si Baptiste a fait `gh auth login` (à guider), sinon création manuelle guidée.

## Exploitation
- ETL planifié toutes les 15 min dans le conteneur etl. **[précisé 24/11/2026]** supercronic
  0.2.51, binaire vérifié par empreinte dans l'image, table dans `infra/cron/carburant.cron`,
  aux minutes 2, 17, 32 et 47 (à l'heure ronde, tout le monde interroge la même source en même
  temps). Planification **en production seulement** : en développement la collecte reste à la
  demande (`make etl`).
- Sauvegardes : `pg_dump` quotidien compressé, rotation ~~7 quotidiennes + 4 hebdomadaires~~ ~~4 quotidiennes + 2 hebdomadaires~~ **[corrigé deux fois, 01 et 02/12/2026] 2 quotidiennes + 1 hebdomadaire**, copie hors du VPS (destination à choisir en cadrage), procédure de restauration écrite et exécutée une fois pour de vrai.
  - **Mesuré sur le VPS le 01/12/2026** : disque de 30 Go dont **5,0 Go libres** (la base en occupe 8,5 à elle seule), dump de **507 Mo en 182 s**. La rotation prévue demanderait 5,6 Go : elle ne tient pas. Celle retenue en demande 3,0 et laisse 2 Go de marge, et le script refuse de sauvegarder sous 1,5 Go libre — un disque plein arrête Postgres, et une sauvegarde qui met la production à terre est pire que pas de sauvegarde.
  - **Seconde correction, après incident.** Le 02/12 le disque est monté à **100 %** : la restauration à blanc, qui recréait la base entière, a rempli les 3,5 Go restants, et `docker exec` lui-même ne pouvait plus créer un fichier temporaire. Une base d'essai de ~2,5 Go est restée en place. Remis d'aplomb à 88 % (3,8 Go libres) par le mode `nettoyer`. Avec un dump à 505 Mo, une rotation 4+2 accumulerait 3,0 Go et n'en laisserait que 0,8 — la marge qui vient de ne pas suffire. D'où **2+1**, soit 1,5 Go, et un refus de sauvegarder sous **2,0 Go** libres.
  - Le compromis est acceptable parce que **ces données sont reproductibles** : `etl backfill` reconstruit les vingt ans depuis les archives publiques en 3 h 20. La sauvegarde épargne ces 3 h 20 ; elle n'est la seule copie de rien.
  - **La copie hors du VPS reste à décider avec Baptiste** : l'espace objet d'Oracle Cloud (20 Go gratuits sur son compte) est le candidat évident, et il demande une action de sa part.
- Monitoring minimal : `/v1/sante` ; logs JSON sur stdout ; alerte si la collecte échoue ou si les données vieillissent, via un « dead man's switch » ; surveillance de disponibilité de la page d'accueil par le même moyen.
  - **[tranché 01/12/2026]** Pas healthchecks.io, qui demande un compte : le workflow `surveillance.yml` interroge le site **depuis GitHub** toutes les demi-heures et ouvre une issue. Baptiste reçoit une notification GitHub, le seul canal dont il dispose déjà. Depuis l'extérieur, et c'est le point : un mail envoyé par le serveur lui-même ne partirait pas s'il tombait.
  - Quatre vérifications, chacune attrapant une panne que les autres laissent passer : l'accueil répond **et contient son titre** (une page blanche répond 200) ; `/v1/sante` dit `ok`, ce qui bascule seul si la collecte s'arrête plus d'une heure ; `/v1/meta` annonce plus de 5 000 stations (une base vide répond 200) ; le certificat expire dans plus de dix jours.
  - Une seule issue ouverte à la fois, les suivantes commentent, et le premier passage au vert la referme.
- Sécurité : mises à jour de sécurité automatiques (unattended-upgrades), secrets dans un `.env` sur le VPS (droits 600), aucun port d'administration exposé.

## README final
Captures mobiles ; GIF de démo du MCP (Baptiste l'enregistre depuis son client : prépare-lui un script pas à pas) ; schéma d'architecture Mermaid ; section « Choix techniques et compromis » ; lancement en une commande ; liens vers le site et la documentation OpenAPI.
