# Avancement

## Prochaine action
**Le Jalon 5 est termine, critere de sortie compris.** Le **Jalon 6** commence :
sauvegardes et restauration testee pour de vrai, alerte sur echec de collecte ou
donnees trop vieilles, README final, `comprendre-le-projet.md` complet.

Le critere de sortie, mesure le 01/12 :

| page | perf | a11y | bonnes pratiques | seo | CLS |
|---|---|---|---|---|---|
| `/` | 98 | 100 | 96 | 100 | 0,090 |
| `/tendances` | 100 | 100 | 96 | 100 | 0,000 |
| `/empreinte` | 100 | 100 | 100 | 100 | 0,000 |
| `/comprendre-le-prix` | 100 | 100 | 100 | 100 | 0,000 |
| `/a-propos` | 100 | 100 | 100 | 100 | 0,000 |

`/carte` n'y figure pas : son score de performance dirait surtout le poids d'une
carte vectorielle. Elle est tenue par son budget JS -- **90 Ko bloquants**, comme
l'accueil -- et par ses tests d'accessibilite.

**Aucune violation axe** sur les huit pages, sur une fiche station et sur l'accueil
charge, en WCAG 2.2 AA, sur les trois appareils.

**Tout le reste du Jalon 5 est fait le 01/12.** Les deux validations de gout ont ete
tranchees par Baptiste (« ok ») : la carte s'ouvre **sur la liste** (option A) et
l'objet 3D est la **jauge E -> F** (R1).

- **La jauge d'autonomie est sur la carte** : le panneau change de route plutot que
  de tri -- `/v1/stations/meilleure`, classement par cout reel detour compris,
  hypotheses affichees -- et le cadran 3D se pose par-dessus le cadran SVG, qui lui
  sert de repli.
- **La composition du prix est en production** : `etl fiscalite` a tourne sur le VPS
  le 01/12 et a charge les trois carburants (sp95 0,6902, gazole 0,6075, gplc 0,1154
  EUR/L d'accise). La page `/comprendre-le-prix` n'affiche plus « pas disponible », et
  un test l'exige desormais a chaque deploiement (`COMPOSITION_ATTENDUE`).
- **Huit anecdotes editoriales**, chacune avec sa source et l'extrait qui la justifie,
  dans `data/anecdotes.yaml`.
- **Les textes de l'OpenAPI et des six outils MCP portent leurs accents.**

**Ce que je me suis trompe en chemin, et qui vaut d'etre retenu** : j'ai affirme que
la France ne publiait aucun tarif d'accise GPL. C'etait faux. Le diagnostic
n'affichait que 16 des 46 lignes du bloc francais, et le chargement reel sur le VPS a
sorti la valeur. Corrige dans le code et sur la page.

Avant d'ecrire du Vue : relire `docs/specs/web.md` et `docs/anti-patterns-ia.md`.

Trois choses notees en chemin, a reprendre au bon moment :

- `/v1/anecdotes/du-jour` met **1,1 s** : l'effet du jour de la semaine se recalcule
  sur 7 299 jours a chaque appel. Si l'accueil l'affiche cote serveur, il faut une
  table calculee par l'ETL.
- **Les trois tests de l'accueil qui saisissent une adresse passent de nouveau ici**
  (01/12) : le geocodeur de l'IGN repond depuis ce conteneur. Ils avaient echoue
  plusieurs jours durant, le proxy sortant n'ecoutant que sur la boucle locale de
  l'hote. Si l'echec revient, c'est cette cause-la : ne pas les desactiver pour faire
  vert, ils tournent contre la production a chaque deploiement.

Rappel pour la reprise : lire `docs/reconnaissance.md` avant de toucher aux seuils, et
`docs/decisions.md` avant de refaire un choix deja tranche.

**Les Jalons 2, 3 et 4 sont termines.**

- **J2** : l'historique complet est en base sur le VPS, **64 062 124 changements de
  prix** du 01/01/2007 au 26/11/2026, **242 partitions**, partition DEFAULT a
  **0 ligne**, **3 836 872 lignes d'agregat** sur **7 299 jours**, base a **8 477 Mo**.
  3 h 20 de bout en bout. Les **huit** controles qualite d'alors etaient au vert en
  production ; le neuvieme, `aucun_agregat_futur`, a ete ajoute le 28/11 et n'a
  tourne que **sur la base locale** -- a verifier en production a la prochaine
  execution de `etl qualite`.
- **J3** : onze routes, contrat audite (34 schemas, aucun manque), p95 de
  `/v1/stations/proches` a **33,5 ms** sur le VPS pour un budget de 300 ms.
- **J4** : six outils MCP, les deux transports, connecteur distant en ligne sur
  <https://carburant.144-24-195-97.sslip.io/mcp>, verifie apres chaque deploiement par
  **deux clients independants** -- celui du SDK officiel et MCP Inspector.

**L'amorcage a casse trois choses, et c'est la partie interessante.** Les trois
auraient ete invisibles sans l'avoir fait tourner en vrai.

1. **Le site est tombe.** `/v1/meta` faisait un `count(*) FROM marts.fact_prix`,
   inoffensif sur 33 000 lignes au Jalon 1, mortel sur 64 millions. Or `/v1/meta` est
   la sonde de vivacite du conteneur, avec quatre secondes de budget. Chronometre
   depuis : **3,96 s** sur une machine au repos -- donc au-dela des quatre secondes des
   que le VPS travaille, c'est-a-dire pendant un deploiement. Remplace par la somme de
   `pg_class.reltuples`, **12,7 ms**, et le champ s'appelle `prix_connus_environ` pour
   que personne ne le presente comme exact.
2. **Les recherches traversaient vingt ans.** Trouve en lisant le plan d'execution, pas
   en attendant la panne. Corrige par une borne basse sur `maj`, placee un jour avant
   le seuil de peremption -- donc sans changer aucun resultat. Meme correction appliquee
   a `marts.prix_courant`, qui faisait passer `/v1/anecdotes/du-jour` de **28,7 s avec
   dix-neuf delais depasses sur vingt** a **1,1 s sans aucun echec**, et les controles
   qualite de huit minutes et demie a moins d'une minute.
3. **Des agregats portaient des jours a venir.** L'amorcage demandait « l'annee 2026 »
   en novembre, et le calcul en masse etendait le dernier prix connu jusqu'au
   25 decembre. L'anecdote du departement le moins cher de la semaine portait donc sur
   sept jours a venir : sept copies du meme instantane. Trouve en lisant la reponse en
   production une fois qu'elle etait assez rapide pour etre lisible. La base se repare
   maintenant d'elle-meme a chaque collecte, et un neuvieme controle qualite pose la
   question -- aucun ne la posait pour les agregats.

**Trois outils tiers ont trouve ce que mes tests ne voyaient pas** : le plan
d'execution de PostgreSQL, la lecture du SDK MCP installe (cinq ecarts avec ma memoire,
dont une protection anti-reliage DNS qui aurait fait refuser toutes les requetes), et
MCP Inspector, qui passe `zone=13` en entier la ou tous mes tests passaient des chaines.

**Deux de mes propres tests passaient pour de mauvaises raisons** et ont ete reecrits
sur la vraie propriete : celui du dossier `mcp/` comparait une chaine vide et passait
**grace** au defaut qu'il surveillait ; celui de la fenetre glissante attendait le
retour du budget a la bascule exacte, ou la fenetre precedente compte encore
entierement.

**Et l'anecdote historique fonctionne, sur vingt ans de vraies donnees** : le
**dimanche** est le jour le moins cher, de **0,065 centime par litre** sur
1 041 semaines -- trois centimes sur un plein de 50 litres. La bonne reponse a « quel
jour faire le plein ? » est donc « n'importe lequel ». C'est une anecdote plus honnete
que celle qu'une moyenne brute aurait fabriquee : sans retrait de la tendance de fond,
le calcul designait un gagnant avec 0,4 centime d'ecart, tire de la seule hausse des
prix sur la periode.

**Le site est en ligne** : <https://carburant.144-24-195-97.sslip.io>, en HTTPS.

## En attente de Baptiste

| # | Action | Débloque | Statut |
|---|---|---|---|
| 1 | Dépôt GitHub + application Claude installée dessus | J0-12, J0-14 | ✅ fait le 23/11/2026 |
| 2 | IP et utilisateur du VPS | Jalon 1 : déploiement | ✅ `opc@144.24.195.97` (Oracle Linux) |
| 3 | Ports 80 et 443 dans la *security list* du VCN Oracle | mise en ligne | ✅ fait le 25/11/2026 |
| 4 | Nom de domaine | mise en ligne | ✅ `carburant.144-24-195-97.sslip.io`, gratuit et sans inscription. Un vrai `.fr` reste possible plus tard : une ligne à changer |
| 5 | Trois secrets GitHub `VPS_HOST`, `VPS_USER`, `VPS_CLE_PRIVEE` | mise en ligne | ✅ fait le 25/11/2026 |
| 8 | **Ouvrir le site sur son iPhone** et essayer « Ma position » | confiance dans le parcours mobile réel | ✅ **« Ma position » marche sur son iPhone**, confirmé le 02/12/2026. C'est WebKit, que nos tests ne couvrent pas : les captures `iphone-se` tournent sur Chromium aux métriques de l'iPhone SE. Depuis, **six tests WebKit** le reconduisent à chaque déploiement (`make ios`). Restent deux gestes à essayer sur `/carte` (glisser la carte au doigt, tirer la feuille au pouce) |
| 6 | ~~Compte healthchecks.io~~ | Jalon 6 : alertes | ↩️ **redevenu nécessaire** le 02/12 : voir la ligne 12. La mesure a tranché contre ma décision du 01/12 |
| 10 | **Copie des sauvegardes hors du VPS** — un compartiment Oracle Object Storage et une clé d'accès S3, puis deux secrets GitHub | la sauvegarde survit à la perte du VPS | ⏳ demandé le 02/12. **Gratuit, vérifié** : 20 Go et 50 000 requêtes/mois en Always Free. Le code d'envoi **n'est pas écrit** : coder contre une API qu'on ne peut pas essayer est interdit par `CLAUDE.md`. Il le sera dès que la clé existera |
| 11 | **Agrandir le disque du VPS** | une restauration complète, et une rotation de sauvegardes digne de ce nom | ✅ **fait le 02/12/2026** : volume porté à **200 Go** dans la console, puis action `agrandir` du workflow *Sauvegarde* (`oci-growfs`). `/` passe de 30 Go à **183**, dont **156 libres** — 15 % au lieu de 86 %, en une seconde, sans redémarrage ni coupure. Gratuit : Oracle donne 200 Go de Block Volume |
| 12 | **Compte healthchecks.io** (gratuit, sans carte) | une alerte dont le réveil sonne vraiment | ✅ **créé le 02/12**, URL de ping fournie. Le code est écrit, testé et poussé : la collecte annonce `/start`, puis `/0` ou `/fail` avec le résumé de l'exécution. **Reste une action** : ligne 13 |
| 13 | **Secret GitHub `HEALTHCHECK_URL`** | le signal part depuis la production | ⏳ demandé le 02/12. L'URL a traversé la conversation : la régénérer sur healthchecks.io et coller la **nouvelle** directement dans le secret, jamais dans le chat |
| 7 | Compte PyPI + 2FA | publier le paquet MCP sous son nom court | 🔜 utile, pas bloquant : `uvx` marche deja depuis le dépôt git |
| 9 | **[VALIDATION] Nom du paquet MCP** | — | ✅ **`prix-carburant-mcp`**, validé le 28/11/2026 (« ok » sur la recommandation) |

**Validation de goût encore ouverte** : la paire typographique. La **paire B**
(Newsreader + Source Sans 3) est appliquée par défaut faute d'objection ; les paires A
et C restent déclarées et visibles sur `/planche-de-style`. En changer coûte trois
lignes dans `web/app/styles/tokens.css` plus le préchargement dans `nuxt.config.ts`.

**Rien de tout cela ne bloque le Jalon 5**, qui commence maintenant.

## Jalons
Chaque jalon se termine par : critère de sortie vérifié, bilan à Baptiste, mise à jour de comprendre-le-projet.md.

### J0 — Socle

Dans l'ordre. Chaque tâche a sa commande de vérification ; une tâche n'est cochée que si la
commande a été lancée et son résultat observé (`CLAUDE.md` § « Terminé = observé »).

Légende : ✅ fait et vérifié · ⏳ écrit, en attente d'une action de Baptiste ·
🎨 en attente de validation de goût.

| # | Tâche | Commande de vérification |
|---|---|---|
| J0-1 ✅ | Arborescence `etl/ api/ web/ mcp/ infra/ docs/ data/`, `.gitignore` (dont `.env`, `data/raw/`, `node_modules/`, `.venv/`), `.env.example` | `test -d etl -a -d api -a -d web -a -d mcp -a -d infra && git check-ignore -v .env` |
| J0-2 ✅ | Workspace uv : `pyproject.toml` racine avec `[tool.uv.workspace]`, membres `etl`, `api`, `mcp` ; `requires-python = ">=3.14"` | `uv sync && uv run python -c "import sys; assert sys.version_info[:2]==(3,14), sys.version"` |
| J0-3 ✅ | `web/` en pnpm : Nuxt 4.6.4, Vue 3, TypeScript strict, **sans** librairie de composants ni Tailwind | `cd web && pnpm install && pnpm build && grep -c '"@nuxt/ui"\|tailwind' package.json` → 0 |
| J0-4 ✅ | Docker Compose : `db` (PostGIS), `etl`, `api`, `web`. Healthcheck par service, utilisateurs non-root, `db` non exposée hors du réseau Docker, noms de projet/réseaux/volumes **préfixés `carburant_`** | `docker compose config --quiet && docker compose ps --format '{{.Service}} {{.Health}}'` → tous `healthy` |
| J0-5 ✅ | Migration 001 : schémas `raw`, `staging`, `marts`, `meta` + `CREATE EXTENSION postgis`. Outil de migration : choix noté dans `decisions.md` | `make migrate && docker compose exec -T db psql -U carburant -tAc "select string_agg(nspname,',' order by nspname) from pg_namespace where nspname in ('raw','staging','marts','meta')"` → `marts,meta,raw,staging` |
| J0-6 ✅ | Makefile : `up`, `down`, `etl`, `test`, `check`, `captures`, `deploy`, `migrate`, `logs` | `make -n up down etl test check captures deploy migrate logs` (aucune cible manquante) |
| J0-7 ✅ | Lint / format / typage Python : ruff (lint + format), mypy **strict** | `uv run ruff check . && uv run ruff format --check . && uv run mypy --strict etl api mcp` |
| J0-8 ✅ | Lint / format / typage front : eslint 10, prettier, `vue-tsc --noEmit` | `cd web && pnpm lint && pnpm format:check && pnpm typecheck` |
| J0-9 ✅ | `pre-commit` pour les deux côtés (ruff, mypy, eslint, prettier, détection de secrets) | `pre-commit run --all-files` |
| J0-10 ✅ | Un test par brique, qui échoue si la brique est cassée : helper de format français (`1,879 €`, `23 nov.`, espaces insécables) côté Python, un test Vitest, un test Playwright de démarrage | `make test` |
| J0-11 ✅ | `make check` = lint + format + typage + tests, des deux côtés, en une commande | `make check` → sortie 0 |
| J0-12 ✅ | CI GitHub Actions : lint, typage, tests Python avec un service PostGIS, tests front, sur push et PR | `gh run list --limit 1` → `success` (après J0-14) |
| J0-13 ✅ | README squelette : schéma d'architecture Mermaid, lancement en une commande, liens | `grep -q '```mermaid' README.md && grep -q 'make up' README.md` |
| J0-14 ✅ | Dépôt distant `bapotuse/carburant` créé, `main` poussée, CI verte | `git push -u origin main && gh run watch` |
| J0-15 🎨 | **[VALIDATION]** Planche de style : page statique rendant 2 ou 3 paires typographiques × palette claire et sombre × prix façon totem × jauge × ticket de caisse. Valeurs d'exemple **étiquetées comme telles**. Un test automatisé vérifie le contraste de chaque paire de tokens réellement utilisée | `make captures` puis ouverture des captures de `docs/captures/J0/` (iPhone SE 375×667, Pixel 7, bureau 1440×900, thèmes clair et sombre) et comparaison à `docs/anti-patterns-ia.md` |

Notes d'exécution :

- **J0-5** : les partitions de `fact_prix` ne sont pas créées au J0 (c'est du J1), mais la migration
  pose déjà la contrainte de bornes **en UTC** et la partition DEFAULT, à cause du piège mesuré
  (`docs/reconnaissance.md` § 2.5).
- **J0-3** : `@tresjs/nuxt` est explicitement **exclu** (il tire `@nuxt/ui`, interdit). La 3D
  arrivera via `@tresjs/core` + `three`, au J5.
- **J0-12 / J0-14** : dépendent d'une action de Baptiste (`gh auth login` ou création manuelle du
  dépôt). Tout le reste du J0 se fait sans lui.
- **J0-15** est le seul arrêt du jalon. Les tâches J0-1 à J0-14 s'enchaînent sans feu vert.

Sortie : `make up && make check` vert sur une machine propre ; CI verte sur GitHub ; captures de la
planche de style produites et relues.

**Constaté le 23/11/2026 :**

- `make up` **sur une base vierge** → `db`, `api`, `web` sains ; migration 001
  appliquee ; PostGIS 3.7.0 ; les quatre schemas crees ; `/v1/sante` repond **200**
  base allumee, **503** base eteinte (verifie en l'arretant), et **503 avec
  `schema_pret: false`** si les migrations ne sont pas passees ; `/docs` repond 200 ;
  le site rend « Où faire le plein ? ».
- `make migrate` relance → « Base a jour : aucune migration a appliquer ». Et si un
  fichier deja applique est modifie, le script s'arrete en le disant plutot que de
  laisser deux bases diverger.
- `make check` → lint, formatage, typage strict et **221 tests** (112 Python + 109 front)
  au vert.
- `make captures` → 30 captures sur 3 appareils × 2 themes, compressees de 28,4 Mo a
  6,1 Mo, dans `docs/captures/J0/`, relues contre `docs/anti-patterns-ia.md`.
- `pre-commit run --all-files` → 14 hooks au vert.
- **CI GitHub verte** sur les 3 jobs (Python avec service PostGIS, front, pre-commit) :
  https://github.com/bapotuse/carburant/actions/runs/45232820226
- **Non verifie** : le comportement reel sur iOS (voir `docs/a-verifier.md`, ligne 15).

### J1 — Tranche verticale en ligne
- [x] ETL minimal : extract (export du flux v2) → raw → staging → `dim_station` + `fact_prix` (grain = changement de prix, idempotent) — 24/11/2026
- [x] API : `/v1/stations/proches`, `/v1/geocode`, `/v1/sante` — 24/11/2026, p95 18,7 ms
- [x] Web : accueil mobile (adresse ou position → liste triée par prix, prix façon totem) — 24/11/2026, captures dans `docs/captures/J1/`
- [x] Déploiement sur le VPS, Caddy, HTTPS, collecte planifiée — **en ligne le
      25/11/2026** sur <https://carburant.144-24-195-97.sslip.io>

Sortie : depuis un téléphone, l'URL publique → « le Prado, Marseille » → stations réelles avec prix et fraîcheur ; deux exécutions successives de l'ETL ne créent aucun doublon.
**Atteinte et constatée le 25/11/2026**, le parcours étant rejoué contre la production
par le déploiement lui-même. Reste le test sur l'iPhone réel de Baptiste.

### J2 — ETL complet
- [x] Toutes les règles de transformation (normalisation, aberrants, fraîcheur, ruptures, déduplication), testées — 26/11/2026, la règle des prix atypiques désormais branchée et en SQL
- [x] Partitionnement mensuel, création automatique des partitions — 27 partitions sur l'amorçage, DEFAULT vide
- [x] ~~`snapshot_prix_jour`~~ `marts.agregat_prix_jour` et vues agrégées — 26/11/2026, grain revu et spec corrigée
- [x] `ref_facteur_emission` depuis l'API ADEME, versionnée — 26/11/2026, `etl facteurs`
- [x] Enseignes via OpenStreetMap, taux de correspondance mesuré — 26/11/2026, **99,4 %** sur le VPS (9 761 par identifiant officiel, 8 par distance, 59 sans)
- [x] Amorçage de l'historique depuis les archives, en streaming — **fait sur le VPS le 26/11/2026** : 64 062 124 prix, 2007 → 2026 (20 ans), 242 partitions, DEFAULT vide, 8 477 Mo, 3 h 20
- [x] Contrôles qualité à chaque exécution, journal `meta.execution_etl` — 26/11/2026, huit contrôles
- [x] Revue `revue-donnees` sans écart bloquant — 26/11/2026, **aucun écart bloquant**, cinq défauts réels corrigés
- [x] Proposition dbt dans le bilan — `docs/proposition-dbt.md`

Sortie : tests verts ; rapport qualité de la dernière exécution ; volumes réels notés.
**Atteinte le 26/11/2026** : huit contrôles au vert après amorçage (1,38 % de prix
atypiques sur 27 556 prix frais, seuil 5 %), volumes réels ci-dessus, et l'année 2026
a signalé 44 843 prix **déjà connus** — ceux que le collecteur courant avait déjà
chargés. L'idempotence est donc vérifiée sur un recouvrement réel, pas seulement sur
une relance à l'identique.

### J3 — API complète
- [x] Tous les endpoints, OpenAPI documentée, client TypeScript généré — 28/11/2026,
      onze routes ; un job CI `contrat` regénère le client et exige que rien ne bouge
- [x] « Meilleure station » avec tests unitaires, de propriétés et d'intégration — 26/11/2026
- [x] Cache, rate limiting, CORS, erreurs problem+json — 28/11/2026, fenêtre glissante
      à 120 requêtes par minute et par adresse
- [x] p95 mesuré sur le VPS, après l'amorçage — 28/11/2026, **33,5 ms** pour un budget
      de 300 ms, sur les 64 millions de lignes ; workflow `performance.yml`

Les routes : `/v1/sante`, `/v1/meta`, `/v1/geocode`, `/v1/stations/proches`,
`/v1/stations/meilleure`, `/v1/stations/{id}`, `/v1/stations/{id}/historique`,
`/v1/tendances`, `/v1/empreinte`, `/v1/empreinte/comparaison`,
`/v1/anecdotes/du-jour`.

Sortie : `/docs` lisible et complet ; tests verts ; p95 < 300 ms sur le VPS pour `/stations/proches`.
**Atteinte le 28/11/2026.** Contrat audité route par route : onze routes, toutes avec
résumé, description et paramètres documentés, 34 schémas, aucun manque — et deux trous
comblés au passage (le 429 n'était déclaré nulle part, le 503 des routes d'empreinte non
plus). Temps mesurés **dans le conteneur de l'API sur le VPS**, 20 tours sur 10 villes :

| Route | médiane | p95 |
|---|---|---|
| `/v1/stations/proches` | 25,3 ms | **33,5 ms** |
| `/v1/stations/meilleure` | 11,4 ms | 42,1 ms |
| `/v1/stations/{id}` | 21,3 ms | 26,3 ms |
| `/v1/stations/{id}/historique` | 23,6 ms | 28,5 ms |
| `/v1/tendances` | 7,9 ms | 14,8 ms |
| `/v1/meta` | 4,1 ms | 6,6 ms |
| `/v1/sante` | 2,6 ms | 3,5 ms |
| `/v1/anecdotes/du-jour` | 1 118 ms | 1 287 ms |

Les anecdotes restent la route lente : **1,1 s**, contre 28,7 s avant correction. Elle
est en cache un quart d'heure, ce qui suffit pour l'instant, mais l'effet du jour de la
semaine se recalcule sur 7 299 jours à chaque appel. À déplacer dans une table calculée
par l'ETL si l'accueil l'affiche côté serveur (Jalon 5).

À travers Caddy depuis un runner GitHub : 158,8 ms de médiane pour `/stations/proches`,
liaison internet comprise. Ce chiffre-là n'est pas une propriété du code.

### J4 — Serveur MCP
- [x] **[VALIDATION]** Nom du package — **`prix-carburant-mcp`**, validé le 28/11/2026
- [x] Package, tools, transport stdio, transport Streamable HTTP déployé — 28/11/2026,
      six outils, les deux transports, route `/mcp` derrière Caddy
- [x] Tests en mémoire — 28/11/2026, 21 tests passant par le vrai protocole
- [x] Smoke test MCP Inspector en mode CLI — 28/11/2026, branché sur le déploiement ;
      il a trouvé un défaut que nos tests ne voyaient pas (`zone=13` en entier)
- [x] README avec 5 conversations réelles — 28/11/2026, sorties copiées de la production
- [x] Essai de bout en bout contre la production, avec le client MCP officiel —
      28/11/2026, job « Le connecteur MCP distant » vert

Sortie : `uvx …` fonctionne depuis une machine propre ; la question du Prado obtient une réponse juste via un vrai client MCP, en local et en distant.
**Atteinte le 28/11/2026.** Deux clients indépendants
interrogent le connecteur distant après chaque déploiement : le client officiel du SDK
et MCP Inspector en mode CLI. La question du cadrage, « je suis au Prado à Marseille »,
obtient bien une **demande de précision** — cinq candidats, dont l'avenue du Prado en
13006 et en 13008. Un succès serait ici un échec.
`uvx` fonctionne depuis le dépôt git ; depuis PyPI, il faut le compte de Baptiste.

### J5 — Site complet
- [x] 🎨 **[VALIDATION]** Maquettes mobiles de l'accueil et de la carte — **validées**
      le 01/12/2026 (« ok ») : la carte s'ouvre sur la liste, option A.
- [x] **Toutes les pages** — 29/11/2026. Captures dans `docs/captures/J5/`.
  - [x] **Fiche station** — `/station/{id}` : prix par carburant en totem avec leur
        date, historique en courbe SVG sans librairie, services, horaires, trois
        liens d'itinéraire.
  - [x] **Carte** — `/carte` : MapLibre en couche de cercles colorés par le prix,
        feuille glissante repliable au clic, au clavier et par Échap, style recoloré
        à la palette **en clair et en sombre**, panneau fixe au-delà de 60rem.
        Fonctionne sans WebGL, un test le vérifie.
  - [x] **Navigation basse** — quatre mots, pas de pictogrammes, hauteur réservée
        par un token pour que les barres collantes s'appuient dessus.
  - [x] **Tendances** — `/tendances` : série journalière par carburant, période et
        découpage (France, autoroute, hors autoroute, **département**, liste servie
        par la nouvelle route `/v1/departements`).
  - [x] **Empreinte carbone** — `/empreinte` : le chiffre d'un plein, les six
        carburants comparés, et la provenance complète du facteur ADEME.
  - [x] **Comprendre le prix** — `/comprendre-le-prix` : produit, accise, TVA, à
        partir du bulletin pétrolier de la Commission européenne.
  - [x] **Méthodologie** — `/a-propos` : sources et licences lues dans `/v1/meta`,
        et **six limites** écrites noir sur blanc.
  - [x] **404, erreur, hors ligne** — `app/error.vue` et `/hors-ligne`.
- [x] **Détails « univers carburant »** — prix façon totem, pastilles EN 16942,
      ticket de caisse, marquage au sol en séparateur, badge « numéro de pompe »,
      indicateur de fraîcheur en jauge. Le tampon « automate 24 h/24 » a été ajouté
      puis **retiré** : la fiche le disait déjà dans ses horaires.
- [x] **[VALIDATION] Objet 3D** — trois croquis soumis (`docs/croquis/objets-3d.png`),
      **R1 retenu** le 01/12/2026 : la jauge E → F dont l'aiguille suit l'autonomie.
- [x] **3D avec repli** — `JaugeAutonomie3D.client.vue`, géométrie calculée, rendu à
      la demande, chargée après le LCP et seulement à l'écran. Son repli est le cadran
      SVG, pas une image : plus léger, accessible, et il suit la valeur saisie.
- [x] **PWA et mode hors ligne** — 29/11/2026, manifeste, icônes produites par
      script, service worker écrit à la main. Aucune réponse d'API en cache.
- [x] **Anecdotes calculées** — 29/11/2026, les chiffres du jour sur l'accueil,
      chargés après la page.
- [x] **Anecdotes éditoriales** — 01/12/2026, huit anecdotes dans
      `data/anecdotes.yaml`, chacune avec le titre de la page, son URL, la date de
      consultation et **l'extrait qui la justifie**. Lues sur deux pages de
      vie-publique.fr. Le module TypeScript est généré et vérifié en CI ; les extraits
      ne traversent pas jusqu'au navigateur.
- [x] **Revue `revue-design`** — 01/12/2026, menée par un relecteur qui n'avait pas
      écrit les pages. **Un seul « enfreint » en A/B/C** (C1, l'accueil), deux
      bloquants d'usage, sept importants, quatorze détails. Tous corrigés sauf ceux
      qui ne se tranchent pas sur capture — le glissement de la carte au doigt et le
      comportement réel de la feuille au pouce, à vérifier sur l'iPhone de Baptiste.

Sortie : Lighthouse mobile ≥ 90 dans les 4 catégories sur chaque page (CI) ; aucune violation axe ; parcours Playwright principaux verts sur iPhone SE, Pixel 7 et bureau ; captures dans `docs/captures/J5/`.
**Atteinte le 01/12/2026.** Lighthouse CI sur cinq pages, trois passages chacune :
toutes ≥ 90 dans les quatre catégories, CLS ≤ 0,090 partout. `@axe-core/playwright`
sur huit pages + une fiche + l'accueil chargé, en WCAG 2.2 AA : aucune violation.
**216 contrôles Playwright** au vert sur trois appareils.
Deux défauts réels trouvés par ces mesures, invisibles à la relecture : un bouton à
**4,03:1** là où il faut 4,5, et la **police de texte non préchargée**, qui faisait
refluer tout le texte chez un visiteur au cache froid — jamais chez nous.

### J6 — Production et présentation
- [x] **Sauvegardes, restauration testée pour de vrai** — 02/12/2026. Une
      sauvegarde réelle sur le VPS (**505 Mo**), et une **restauration à blanc
      réussie** : le dump rejoué dans une base temporaire en **191 s**, 19 026
      stations, 3 822 791 agrégats, 6 facteurs CO2, 243 partitions — et surtout
      **189 stations retrouvées autour du Prado par PostGIS**, ce qu'un comptage de
      lignes ne prouve pas. Rotation ramenée de 7+4 à **2+1** après l'incident du
      disque plein : ce sont les mesures qui ont fixé le chiffre, pas la spec.
      Procédure dans [`docs/restauration.md`](restauration.md).
      **Complété le 02/12 après l'agrandissement du disque** : l'essai rejoue
      désormais **toute** la base — 8,8 Go, **627 s**, 19 026 stations, 3 823 379
      agrégats, 243 partitions, **189 stations retrouvées autour du Prado par
      PostGIS** — et la rotation revient aux **7+4** de la spec. La sauvegarde
      quotidienne est passée **sous systemd sur le VPS** (la planification de GitHub
      n'avait jamais tenu un seul de ses rendez-vous), et elle a été **fait sonner
      pour de vrai** : `status=0/SUCCESS`, dump de 506 Mo, rotation appliquée.
- [ ] **Alerte en cas d'échec de collecte ou de données trop vieilles** — le bon
      mécanisme est en place depuis le 02/12 : **la collecte annonce qu'elle a
      réussi**, et c'est l'absence d'annonce qui alerte (`etl/src/carburant_etl/
      surveillance.py`). Une machine éteinte, un conteneur mort, une base qui refuse
      d'écrire : rien de tout cela ne peut envoyer un signal. *Reste* : le secret
      GitHub `HEALTHCHECK_URL` (ligne 13 du tableau d'attente), puis constater le
      premier signal réel depuis la production.
      **Pourquoi il a fallu en changer** — le sondage depuis GitHub était écrit et
      fonctionnel, **mais son réveil ne sonnait pas**. `surveillance.yml` fait les
      cinq vérifications voulues et ouvre bien une issue (vérifié le 01/12 en forçant
      le chemin d'échec, issue #1 ouverte puis refermée seule). Seulement : mesuré le
      02/12, **la planification de GitHub n'a jamais déclenché ce workflow** — zéro
      run `schedule` en 17 heures sur un `*/30`, et **un seul** événement planifié
      dans tout le dépôt depuis sa création, parti 20 heures après son heure. Le
      01/12 j'avais vérifié que l'alerte *sonne*, pas que le *réveil* sonne.
      `surveillance.yml` reste en filet : il vérifie le certificat et le contenu de
      la page, ce qu'un signal poussé ne peut pas dire. Il n'est plus le surveillant.
- [x] **README final** — 01/12/2026. Il annonçait encore « Jalon 0, aucune donnée
      réelle » : corrigé, avec les chiffres mesurés, six captures réelles et les
      compromis qui ont coûté une panne.
- [x] **comprendre-le-projet.md complet** — 01/12/2026, **25 questions** de recruteur,
      dont une sur une erreur que j'ai faite.
- [x] **Agrandir le disque du VPS** — 02/12/2026. Baptiste a porté le volume à
      **200 Go** dans sa console ; l'action `agrandir` (`oci-growfs`) a étendu la
      partition, le LVM et le système de fichiers en une seconde, sans redémarrage ni
      coupure. `/` passe de 30 Go à **183**, dont **156 libres** — 15 % au lieu de
      86 %. Gratuit : Oracle donne 200 Go de Block Volume, boot et block confondus.
- [ ] Copie des sauvegardes **hors du VPS** — demande une décision de Baptiste.
      Chiffres vérifiés sur la documentation officielle d'Oracle le 02/12 :
      **20 Go** d'Object Storage et **50 000 requêtes par mois** en Always Free.

Sortie : Baptiste peut présenter le projet avec l'URL, le dépôt et le document de compréhension.

## Journal

- **2026-12-02 (alerte) — la collecte annonce qu'elle a reussi, et c'est l'absence
  d'annonce qui alerte.**
  Baptiste a cree sa verification healthchecks.io. Le surveillant change de sens :
  au lieu d'interroger le site, la collecte **pousse** un signal. Une machine
  eteinte, un conteneur mort, une base qui refuse d'ecrire, un reseau coupe -- rien
  de tout cela ne peut envoyer un signal, donc tout cela declenche l'alerte. C'est
  ce que `docs/specs/infra.md` demandait depuis le cadrage.
  **Et `healthcheck_url` dormait dans la configuration depuis le Jalon 0** : lu dans
  l'environnement, utilise nulle part. Troisieme fois que ce motif apparait, apres la
  regle des prix atypiques et le test du dossier `mcp/`. Le chercher avant d'ecrire a
  epargne un doublon.
  **Verifie par de vraies requetes avant d'ecrire une ligne** : `/start`, le succes,
  `/fail` et `/0` repondent 200 OK, et un identifiant inexistant repond **400** --
  donc une URL mal recopiee se remarque au lieu d'etre avalee.
  **Trois regles, chacune verrouillee par un test qui echoue contre son defaut.**
  1. **Ne jamais faire echouer la collecte.** Demontre en vrai, et pas seulement en
     test : `hc-ping.com` n'est pas resoluble depuis le conteneur de l'ETL dans cet
     environnement, et la collecte #43 a charge ses 9 831 stations malgre les deux
     signaux perdus.
  2. **Ne jamais journaliser l'URL.** C'est une **capacite** : qui la detient ne lit
     rien, mais peut envoyer de faux signaux et donc **faire taire** l'alerte. Seul
     l'hote sort. Et j'ai failli la laisser fuiter : la premiere version du message
     de `preparer-le-vps.sh` affichait `${URL#*//}`, qui ne retire que le schema --
     l'identifiant partait en entier dans le journal du deploiement.
  3. **Dire ce qui s'est passe.** Le resume de l'execution voyage avec le signal, donc
     l'alerte porte la derniere sortie reelle au lieu de « aucun signal recu ». Et le
     **succes** est journalise : sans cela, « aucun avertissement » ne distingue pas
     « signal transmis » de « aucune URL configuree » -- le cas dangereux, puisqu'on
     se croit couvert.
  **Un piege d'arithmetique du surveillant** : un echec qualite bloquant fait sortir
  l'ETL en 1 **sans lever**. Sans `marquer_echec`, le gestionnaire de contexte
  annoncerait une reussite, et une collecte qui charge des donnees fausses passerait
  pour bonne.
  **Et une erreur de methode a corriger chez moi** : en verifiant qu'un test echoue
  contre son defaut, mon remplacement de texte n'a rien trouve -- `ruff format` avait
  reformate le fichier entre-temps -- et le script a reecrit le contenu inchange en
  silence. Les huit tests passaient donc « contre le defaut », ce qui ne prouvait
  rien. Toute injection de defaut porte desormais une assertion.
  `make check` vert : 339 tests Python, 161 front.

- **2026-12-02 (disque) — 200 Go, et quatre defauts que seule l'execution a montres.**
  Baptiste a porte le volume de 50 a 200 Go. `oci-growfs` a etendu la partition, le
  LVM et le systeme de fichiers **en une seconde**, sans redemarrage ni coupure :
  `/` passe de 30 Go a **183**, dont **156 libres** -- 15 % au lieu de 86 %. Les
  3,40 Gio non partitionnes ont ete ramasses au passage.
  **Trois compromis tombent, et aucun n'etait un choix.** La rotation revient aux
  **7+4** de la spec (rabotee a 4+2 puis a 2+1 par manque de place). Le seuil de
  refus de restaurer, fixe a 2 500 Mo, devient **calcule** -- la taille reelle de la
  base plus 20 % : le chiffre fixe s'etait trompe deux fois, il autorisait une
  restauration qui demandait 8 500 Mo et serait devenu derisoire sur 183 Go. Et
  l'essai de restauration rejoue **toute** la base : **627 s**, 8,8 Go, 19 026
  stations, 3 823 379 agregats, 243 partitions, 189 stations retrouvees autour du
  Prado par PostGIS.
  **Le test de rotation ne testait rien**, et son propre docstring l'admettait : il
  recopiait la logique et les constantes, donc il a continue d'annoncer « attendu 2
  et 2 » apres le passage a 7+4. Il **charge** desormais le vrai script et appelle sa
  vraie fonction. Verifie en cassant la rotation : sortie 1, « reste 2 fichiers
  (attendu 7) ».
  **Et la planification de GitHub ne tient pas ses rendez-vous.** Mesure : le depot
  entier comptait **un seul** evenement `schedule` depuis sa creation, parti
  **20 heures apres** son heure. La sauvegarde quotidienne de 3 h 41 n'avait jamais
  tourne -- toutes celles faites jusqu'ici l'avaient ete a la main -- et la
  surveillance n'avait **jamais** tourne d'elle-meme en dix-sept heures. La
  sauvegarde passe donc **sous systemd sur le VPS**, avec `Persistent=true` pour
  rattraper un rendez-vous manque ; c'est de toute facon une operation locale. La
  surveillance doit rester a l'exterieur : sa case est **decochee** et un compte
  healthchecks.io est demande a Baptiste. Le 01/12 j'avais verifie que l'alerte
  sonne ; pas que le reveil sonne.
  **Quatre defauts trouves en faisant tourner, aucun par relecture.**
  1. Rendre le script sourcable pour les tests a **tue la sauvegarde** : il arrive
     par l'entree standard (`bash -s`), ou `BASH_SOURCE` n'existe pas, et `set -u`
     a fait le reste. « Source » veut dire : `BASH_SOURCE[0]` pose **et** different
     de `$0`. Cas 5 des tests ajoute, verifie en remettant le defaut.
  2. **Un deploiement a ecrase le script pendant que systemd l'executait.** `scp`
     tronque et reecrit sur place, et bash lit un script au fil de l'eau : le dump
     etait ecrit, la rotation faite, puis mort sur « line 505: ce: command not
     found » -- un fragment du nouveau fichier, dans un fichier qui n'en comptait
     que 504. La date du fichier installe tombe en plein dans l'execution. On depose
     a cote et on renomme : `mv` est atomique.
  3. **La verification de l'essai ne comptait pas les prix.** Elle comptait stations,
     agregats et partitions -- tout sauf `fact_prix`, parce que l'essai d'avant ne
     restaurait pas ses donnees. Elle aurait declare « reussie » une restauration ou
     les 64 millions de changements manquaient, avec 243 partitions vides.
  4. **La minuterie a ete faite sonner**, et pas seulement armee : action
     `essai-minuterie`. `status=0/SUCCESS` au second essai -- le premier etant le
     defaut 2.
  **Et un bruit refuse puis tolere avec ses preuves** : la suite Safari a echoue une
  fois en production sur « ResizeObserver loop completed with undelivered
  notifications ». Avant de le faire taire : notre code n'en cree aucun (le seul est
  celui de MapLibre), il n'apparait jamais en local sur quatre essais, et il est
  apparu une fois par l'internet. Tolere sur la carte seule, et **inscrit dans le
  rapport** au lieu d'etre avale.
  Trois fragilites d'outillage notees dans `docs/a-verifier.md` : un SIGILL dans la
  construction arm64 emulee, un 401 de GHCR, et le filtre `?head_sha=` du proxy qui
  rend une liste vide au lieu d'une erreur.

- **2026-12-02 (Safari) — le site tourne enfin sur le moteur de l'appareil reel.**
  Baptiste a confirme « Ma position » a la main. Une verification qu'une personne
  doit rejouer n'est pas une verification : **six tests la reconduisent**, dans
  **WebKit**, apres chaque deploiement -- `make ios` en local, job « Le site dans
  Safari » contre la production. Verts au premier essai sur le runner, 20,4 s.
  **Quatre de ces tests ne peuvent rien dire sur Chromium**, et c'est tout
  l'interet : le zoom au focus des champs, `env(safe-area-inset-*)`, l'absence de
  `navigator.vibrate`, et la politique de geolocalisation d'iOS. Les 183 captures
  tournent sur Chromium aux dimensions de l'iPhone SE : la mise en page y est
  juste, le moteur n'est pas le bon.
  **Les deux tests specifiques sont verifies en remettant leur defaut**, parce
  qu'un test qui n'echoue pas contre le defaut qu'il surveille ne prouve rien.
  Premiere tentative : retirer le `max(1rem, ...)` de la police du champ. Elle n'a
  rien prouve -- `--t-m` vaut **17 px**, donc au-dessus du seuil de zoom d'iOS. Le
  defaut a ete provoque pour de vrai, a 15 px : « Safari zoomera au focus de :
  search a 15 px ». Et retirer `safe-area-inset` des quatre fichiers qui s'en
  servent fait echouer l'autre.
  **Le job tourne contre la production et pas en local, pour une raison precise** :
  iOS n'accorde la geolocalisation qu'a une origine securisee. `127.0.0.1` en est
  une par convention, `https://` en est une pour de vrai. La production n'est de
  toute facon pas joignable depuis la session : son nom porte une adresse IP, que
  la politique reseau refuse d'autoriser comme service public -- ce qui explique
  pourquoi tous les diagnostics de production passent par un runner GitHub.
  **Deux de mes erreurs en chemin.** J'ai servi la previsualisation sur le port
  3100 pour eviter le conteneur `web` : les trois tests qui ont besoin de donnees
  ont echoue, non pas a cause de Safari mais parce que `API_ORIGINES_AUTORISEES` ne
  liste que le 3000 -- le navigateur refusait chaque reponse de l'API. Diagnostic
  fait en lisant les requetes echouees. Et mon premier test de la carte attendait
  des stations sans cliquer « Ma position » : **le site avait raison**, la carte ne
  geolocalise pas toute seule, c'est delibere.
  **WebGL repond dans WebKit** : la carte s'y dessine, elle ne tombe pas sur son
  repli. Note dans le rapport du test plutot qu'affirme.
  **Et un hook a rattrape une betise** : mon `git add -A` a ramasse les 5 Mo de
  WebKit tombes dans le depot. `check-added-large-files` a arrete le commit ;
  `.cache/` est desormais ignore.
  **Reste sur iOS** : les deux gestes que seul un doigt peut juger -- glisser la
  carte, tirer la feuille au pouce.

- **2026-12-02 (iPhone) — « Ma position » marche sur l'iPhone de Baptiste.**
  C'est la seule verification que personne d'autre ne pouvait faire, ouverte depuis
  le 25/11. Elle porte sur **WebKit**, que nos tests ne couvrent pas : le profil
  `iphone-se` de Playwright est un Chromium aux dimensions de l'iPhone SE, pas un
  Safari. La politique de geolocalisation d'iOS -- origine securisee exigee, geste
  utilisateur exige, invite systeme -- etait donc le point le plus incertain du
  parcours principal, et c'est celui qui vient de passer.
  **Ce qui reste non couvert sur iOS** : le zoom au focus des champs,
  `safe-area-inset-*`, l'absence de `navigator.vibrate`, et les deux gestes que la
  revue de design n'a pas pu trancher sur capture -- le glissement de la carte au
  doigt et le tirage de la feuille au pouce. Note dans `docs/a-verifier.md`, point
  15, qui passe de « non couvert » a « partiellement leve ».

- **2026-12-02 (fin) — « Qu'est-ce qui est gratuit ? », et le disque faisait 50 Go.**
  Baptiste a pose la bonne question devant mes deux propositions de copie hors du
  VPS. J'avais ecrit « 20 Go gratuits » de memoire. Deux mesures plus tard, la
  reponse est plus interessante que prevu.
  **Le VPS a 50 Go de disque, pas 30.** Le volume logique monte sur `/` n'en prend
  que 29,5. Le reste est `/var/oled`, le volume de diagnostic de l'image Oracle
  Linux : **15 Go immobilises pour 388 Mo utilises**. Je l'avais sous les yeux depuis
  une semaine en ne lisant que la ligne de `df /`. Il est en XFS, qui **ne se reduit
  pas** : le recuperer voudrait dire supprimer le volume, donc une operation
  destructive pour trois fois moins de place qu'en agrandissant.
  **Et Oracle offre 200 Go, boot et block confondus**, dans la region d'origine --
  lu sur la page Always Free officielle, apres avoir constate que les resultats de
  recherche n'etaient que des blogs tiers et ajoute `docs.oracle.com` a la politique
  reseau. Le VPS en utilise 50. Agrandir ne coute rien, ne detruit rien, et c'est la
  **seule** option qui rende une restauration complete possible : 3,3 Go libres ne
  le permettent pas, et c'est exactement ce qui a fait echouer l'essai d'hier.
  **La copie hors du VPS reste l'Object Storage** : 20 Go et 50 000 requetes par
  mois, soit une quarantaine de dumps et tres largement un envoi par jour. Les cinq
  sauvegardes de volume Always Free sont gratuites elles aussi, mais ce sont des
  instantanes du disque entier : on n'en extrait pas une table.
  **Les quotas sont par compte, et je ne vois pas sa console.** Un volume orphelin
  d'une instance supprimee consommerait ces 200 Go sans que rien ici ne le montre.
  C'est dit dans la question plutot que suppose.
  **Et 3,40 Gio du disque actuel ne sont pas partitionnes.** `parted` le dit, et
  c'est le seul outil qui le disait : ni `df`, ni `lsblk`, ni `vgs` ne montrent la
  place situee au-dela de la derniere partition. Les partitions s'arretent a
  46,6 Gio sur un disque de 50. Cette place est deja payee et n'a jamais servi :
  la recuperer ferait passer la place libre de 3,4 a 6,8 Go, sans toucher au
  compte de Baptiste. Nouvelle action `agrandir` dans le workflow de sauvegarde,
  qui appelle `oci-growfs` -- l'outil d'Oracle, qui ne fait que grandir.
  **Un faux soupcon, verifie avant d'etre annonce** : `/var/lib/docker` pese 12 Go et
  la place libre baissait a chaque poussee ; j'ai cru a des images qui
  s'accumulaient. Le deploiement les nettoie deja (`docker image prune`), et ces
  12 Go contiennent surtout le volume de la base. La mesure ventile desormais les
  deux, parce que cette confusion-la menait a nettoyer au mauvais endroit.
  **Et la case des sauvegardes est cochee** : la restauration a blanc est passee le
  01/12 a 23 h 48 -- dump relu en 191 s, 19 026 stations, 3 822 791 agregats, 243
  partitions, et **189 stations retrouvees autour du Prado par PostGIS**. C'est cette
  derniere ligne qui compte : compter des lignes ne dit pas que les index ont suivi.


- **2026-12-02 (suite) — Le disque du VPS est monte a 100 %, et c'est ma restauration
  a blanc qui l'a rempli.**
  Elle recreait la base entiere : **8,5 Go sur un disque qui en avait 3,5 de
  libres**. Erreur de conception, pas d'execution -- restaurer une base demande
  autant de place que la base.
  **A 100 %, tout le reste ment.** `scp` ne pouvait plus ecrire 10 Ko, et avait
  ecrit au passage precedent un script **tronque** que bash a execute jusqu'a
  l'erreur de syntaxe ; `docker exec` lui-meme echouait -- « OCI runtime exec
  failed: no space left on device ». Trois executions sorties en 128 sans un mot,
  chacune diagnostiquee a cote, avant que le mode de nettoyage ne soit rendu bavard
  et n'affiche enfin la place **en premier**.
  **Le site, lui, a repondu tout du long** : la surveillance est restee verte, ce qui
  est a la fois rassurant et le probleme -- rien ne disait que le disque etait plein.
  **Remis d'aplomb a 88 %, 3,8 Go libres** : deux dumps du meme jour retires par la
  rotation (ce qu'elle aurait fait seule a 3 h 41) et une base d'essai de ~2,5 Go
  supprimee.
  **Cinq choses changent, toutes tirees de la mesure :** le script passe par
  l'**entree standard** et ne s'installe plus sur le VPS -- un nettoyage qui ne peut
  pas s'installer parce que le disque est plein ne sert a rien ; la rotation tombe a
  **2+1**, parce que 4+2 accumulerait 3,0 Go et n'en laisserait que 0,8, exactement
  la marge qui vient de ne pas suffire ; le refus de sauvegarder passe a 2,0 Go ; un
  **refus de restaurer sous 2,5 Go** apparait, garde-fou qui n'existait pas -- le
  seuil ne protegeait que la sauvegarde, et c'est la restauration qui a rempli le
  disque ; et la surveillance regarde l'**age de la derniere collecte**, qui grimpe
  bien avant que la sonde ne bascule.
  **Et le `.env` n'etait pas du shell.** `set -a && . .env` s'arretait sur
  `ETL_USER_AGENT=carburant/0.1 (+https://...)`, parentheses non protegees, en
  laissant `set -a` actif et la moitie des variables absentes. On lit les deux cles
  necessaires au lieu d'executer le fichier -- ce qui est aussi plus sur.
  **La restauration a blanc ne restaure plus toute la base** : le schema en entier,
  puis les donnees de trois tables. Elle prouve que le dump se relit et que PostGIS
  suit ; elle ne prouve pas qu'une restauration complete tiendrait ici, et la
  procedure le dit noir sur blanc avec ce qu'il faut faire a la place.

- **2026-12-02 — Un defaut de production trouve par hasard a 23 h 51 UTC.**
  Deux tests d'integration ont echoue en CI alors qu'ils passaient toute la journee.
  Ce n'est pas le hasard, c'est l'heure. `jours_a_calculer` lisait
  `max(maj)::date`, donc **dans le fuseau de la session** -- UTC en pratique -- quand
  tout le reste du calcul raisonne en heure francaise. Entre minuit et 1 h a Paris
  (deux heures en ete), la date UTC est encore celle de la veille : **le jour
  francais en cours n'etait pas calcule du tout**.
  **Et la portee a ete mesuree, pas supposee** -- parce que ma premiere redaction
  disait « les prix de cette heure-la n'entraient dans aucun agregat », ce qui est
  faux. Avec le defaut en place : une collecte a 00 h 30 Paris laisse **0 agregat**
  pour ce jour, la collecte suivante en produit **8**, les prix de 00 h 30 compris.
  Rien n'est perdu ; c'est l'agregat du jour courant -- et avec lui les anecdotes du
  jour -- qui manquait pendant au plus une heure chaque nuit, depuis le Jalon 2.
  **Le premier test ecrit pour le verrouiller ne prouvait rien** : il placait le prix
  a 00 h 30 heure de Paris, mais l'horodatage atterrissait a 00 h 30 UTC, ou les deux
  dates coincident -- il passait avec le defaut en place. Reecrit a 23 h 30 UTC,
  c'est-a-dire exactement la tranche ou les deux divergent, et verifie en remettant
  le defaut. Il ne depend pas de l'heure a laquelle la suite tourne, sans quoi ce
  defaut ne serait attrape qu'une heure par nuit.
  **140 tests d'integration** au vert contre un vrai PostGIS.

- **2026-12-01 (fin) — Jalon 6 : sauvegardes, alerte, et deux pannes trouvees en
  faisant sonner les choses pour de vrai.**
  **L'alerte n'a jamais sonne n'est pas une alerte.** Un mode d'essai force le
  chemin d'echec du workflow de surveillance. Au premier essai : rien. Le job ne
  fait pas de `checkout` -- il ne fait que des requetes HTTP -- et `gh issue`
  cherchait un depot git dans le repertoire courant. **L'alerte etait en place
  depuis une heure et n'aurait rien notifie.** Corrige par `--repo`, et le cycle
  complet est verifie : l'issue #1 s'est ouverte a l'essai, et la verification
  normale suivante l'a refermee toute seule.
  **La surveillance remplace healthchecks.io**, qui demandait un compte a Baptiste.
  Quatre verifications, toutes les demi-heures, **depuis l'exterieur** : l'accueil
  repond *et contient son titre* (une page blanche repond 200), `/v1/sante` dit
  `ok`, `/v1/meta` annonce plus de 5 000 stations (une base vide repond 200), et le
  certificat expire dans plus de dix jours.
  **La rotation de la spec ne tenait pas sur le disque.** Mesure avant d'ecrire, en
  envoyant un dump dans le vide : 30 Go de disque dont **5,0 libres** -- la base en
  occupe 8,5 -- et un dump de **507 Mo en 182 s**. Les 7+4 prevues demandaient
  5,6 Go. Ramenees a **4+2**, avec un refus de sauvegarder sous 1,5 Go libre : un
  disque plein arrete Postgres, et une sauvegarde qui met la production a terre est
  pire que pas de sauvegarde. Le compromis tient parce que ces donnees sont
  **reproductibles** -- `etl backfill` les reconstruit en 3 h 20.
  **Deux pannes du script, les deux au premier vrai passage.** La verification du
  dump lancait un `docker run -i` : `-i` garde l'entree standard ouverte,
  `pg_restore --list` lisait son fichier en argument sans jamais la fermer, et le
  pas est reste bloque dix minutes pour un dump de trois. Puis la rotation a echoue
  un lundi : `ls` sur `hebdomadaire-*` n'a rien trouve, est sorti en 2, et
  `pipefail` a arrete le script -- le dump etait bon, la sauvegarde comptait pour un
  echec. La rotation est desormais **eprouvee en CI** sur les trois cas qu'on ne
  peut pas essayer sur le VPS sans attendre une semaine.
  **La procedure de restauration** est ecrite, et elle commence par la question
  qu'on ne se pose pas assez : faut-il vraiment restaurer ? La verification finale
  n'est pas un comptage mais une requete PostGIS autour du Prado -- compter des
  lignes ne dit pas que les index ont suivi.
  **Le README annoncait encore « Jalon 0, aucune donnee reelle »**, une semaine apres
  la mise en ligne. Corrige, avec les chiffres mesures et six captures reelles.
  **`comprendre-le-projet.md`** passe a vingt-cinq questions, dont une sur une erreur
  que j'ai faite -- un entretien se passe mieux quand on sait en raconter une.

- **2026-12-01 (suite) — Le Jalon 5 est fini, et je me suis trompe une fois.**
  Baptiste a tranche les deux validations d'un « ok » : la carte s'ouvre **sur la
  liste**, et l'objet 3D est la **jauge E -> F**.
  **La jauge d'autonomie change de route, pas de tri.** « J'ai 20 km d'autonomie, ou
  faire le plein ? » n'a pas la meme reponse que « ou est le moins cher ? » : la
  station la moins chere ne l'est plus des qu'il faut bruler du carburant pour
  l'atteindre. Le panneau appelle `/v1/stations/meilleure`, affiche le cout reel en
  heros et **dit ses hypotheses** -- plein de 40 L, 7 L aux 100, aller-retour, 80 %
  de l'autonomie annoncee seulement.
  **Les deux routes servent des formes differentes**, et un transtypage aurait donne
  une carte sans un seul point : `enseigne` y est un texte et non un objet, il n'y a
  pas de tableau `prix`. La carte ne demande donc plus `Station[]` mais les quatre
  champs dont elle a besoin, et chaque route s'y ramene.
  **Le cadran 3D, et trois defauts vus sur la capture.** Le cadran plat
  transparaissait dessous et on lisait deux aiguilles ; l'arc 3D etait plein quel que
  soit le niveau ; et le boitier en `--surface` sur un cadran en `--fond` n'avait pas
  de bord visible. Son repli n'est **pas** une image rendue comme le prevoyait la
  spec, mais le cadran SVG qui existait deja : plus leger, annonce par les lecteurs
  d'ecran, et il suit la valeur. Spec corrigee.
  **Le budget JS comptait les `rel="prefetch"` comme du bloquant** -- le defaut meme
  qu'il avait ete ecrit pour corriger, d'un cran plus fin. Un prefetch part a
  l'inactivite et peut ne jamais partir. Mesure corrigee : la carte **bloque sur
  90 Ko**, comme l'accueil, et prefetche 582 Ko. Elle a donc enfin un plafond.
  **`etl fiscalite` a echoue sur les vraies donnees, et c'est la partie
  interessante.** Les feuilles « VAT » et « Excise duties » ne sont pas « un pays par
  ligne » : ce sont des **historiques groupes par pays**, ou le code du pays n'est
  porte que par la premiere ligne du bloc et ou chaque ligne ne remplit que les
  produits dont le tarif a change ce jour-la. Le lecteur prenait la premiere ligne du
  bloc francais -- datee du 01/08/2026, et qui ne porte que le fioul domestique.
  Diagnostic fait depuis un runner GitHub, l'hote etant injoignable d'ici.
  **Et j'en ai tire une conclusion fausse** : que la France ne publiait aucun tarif
  d'accise GPL. Le diagnostic n'affichait que 16 des 46 lignes du bloc. Le chargement
  reel sur le VPS a sorti les trois carburants, GPL compris, a 0,1154 EUR/L. Le
  docstring et la page disaient le contraire ; corriges. Le garde-fou reste : une
  colonne qui cesserait d'etre renseignee fait sortir son carburant avec un
  avertissement, au lieu de faire echouer tout le chargement.
  **La fixture des tests etait d'accord avec le code qui la lisait**, et ne prouvait
  rien. Reecrite a la forme reelle : huit tests echouent contre le code fautif,
  verifie en le remettant, et un neuvieme verrouille l'independance a l'ordre des
  lignes -- sans lui, « prendre la premiere ligne non vide » passerait, les deux
  coincidant dans le sens ou le classeur est ecrit.
  **La page a vecu trois jours en « pas disponible » sans qu'aucun deploiement ne
  s'en plaigne** : le test branchait sur la presence des donnees et passait par
  l'autre cote. Il tourne desormais contre la production a chaque deploiement, avec
  `COMPOSITION_ATTENDUE`, et echoue si la page ne montre plus rien.
  **Les accents.** Les textes du site avaient ete corriges le 29/11 ; ceux de
  l'OpenAPI et des six outils MCP etaient restes. Ils sont lus par un recruteur dans
  `/docs` et surtout par un modele, qui restitue ce qu'on lui donne. Rien du contrat
  n'a bouge, verifie en comparant structure et enumerations. Trois degats trouves en
  relisant le diff, aucun par le lint : un chemin `docs/a-verifier.md` accentue dans
  un commentaire, un argument nomme `reference=` accentue dans un doctest, et
  `configurer` touche par un remplacement sans limite de mot.
  **Huit anecdotes editoriales**, lues sur deux pages de vie-publique.fr, chacune
  avec le titre, l'URL, la date de consultation et **l'extrait qui la justifie**. La
  plus utile explique nos propres donnees : une station qui vend plus de 500 m3 par
  an **doit** declarer ses prix, sous peine d'amende -- voila pourquoi il manque de
  toutes petites stations, et seulement celles-la. Le module TypeScript est genere
  depuis le YAML et verifie en CI ; les extraits ne traversent pas jusqu'au
  navigateur, et un test l'exige.
  **Un badge « Automate 24 h/24 » a ete ajoute puis retire** : la fiche le disait
  deja dans ses horaires, et la classe choisie etait celle de ces phrases-la, qui
  sont devenues des tampons en petites capitales. Le test est garde, reecrit sur la
  vraie propriete -- la station le dit **une seule fois**.
  `make check` vert, **183 captures** au vert, zero refus du limiteur.

- **2026-12-01 — Les deux validations partent, et trois defauts des captures
  elles-memes.**
  La serie du Jalon 5 est complete : **165 captures au vert**, zero refus du
  limiteur de debit, et les trois parcours de saisie d'adresse qui echouaient depuis
  une semaine passent de nouveau -- le geocodeur de l'IGN repond desormais depuis ce
  conteneur.
  **Trois defauts etaient dans l'outillage de capture, pas dans le site.**
  `sansNavigationFixe()` avait ete ecrit pour la fiche station, recopie pour la
  planche de style, et **oublie pour l'accueil** : ses deux captures pleine page
  montraient la barre de recherche collante et la navigation fixe posees au milieu du
  document, par-dessus la liste des stations. Factorise avec `dossier()`, recopie lui
  dans huit fichiers, dans `tests/captures/outils.ts`.
  En le factorisant, un second defaut est apparu : le defaut de `JALON` divergeait
  entre les fichiers -- J0, J1, J5 -- donc une execution lancee sans la variable
  dispersait une meme serie dans trois repertoires, en silence. Unifie a `courant/`,
  ignore par git : un repertoire separe se remarque, un melange non.
  Et un troisieme, cause par la correction elle-meme : le masque cachait aussi la
  liste des candidats du geocodeur, qui vit dans la barre collante. Les trois tests
  de l'accueil ont echoue au premier essai. La capture des suggestions devient une
  capture d'ecran -- ce qu'un telephone montre de toute facon.
  **La carte n'avait qu'une maquette, et c'etait la mauvaise.** Elle montrait la
  feuille depliee, qui occupe 85 dvh : on y consultait la carte par un judas de
  200 px. L'etat replie, le seul ou la carte occupe l'ecran, est desormais capture la
  ou le test prouve deja que la feuille se replie.
  **Le script de compression annoncait un gain faux** : il sommait tous les WebP du
  repertoire apres coup au lieu des seuls fichiers produits. Sur une relance
  partielle, cinq PNG compares a la serie entiere donnaient « -186 % de moins ».
  **Les deux validations de gout sont parties ensemble** : maquettes mobiles de
  l'accueil et de la carte, et choix de l'objet 3D parmi trois croquis.

- **2026-11-29 (suite) — Jalon 5 : toutes les pages, la PWA, et la composition d'un
  litre.**
  **Navigation basse** (quatre mots, pas de pictogrammes), **tendances**,
  **empreinte carbone**, **methodologie**, **comprendre le prix**, **404 / erreur /
  hors ligne**, et les **chiffres du jour** sur l'accueil.
  **Une route d'API en plus**, `/v1/departements` : la page des tendances propose un
  decoupage par departement, et la liste est **lue dans les stations** plutot que
  recopiee a la main. Une table de 101 lignes divergerait du jour ou le flux
  changerait, et proposerait un decoupage sans donnee derriere -- ou en cacherait un.
  **« Comprendre le prix » a demande une source, et c'est la partie interessante.**
  Il faut quatre chiffres pour decomposer un litre : prix TTC, prix hors taxes, taux
  de TVA, tarif d'accise. Legifrance porte le tarif mais repond **403 aux robots** --
  verifie depuis un runner GitHub, donc ce n'est pas la politique reseau de
  l'environnement. Le **bulletin petrolier hebdomadaire de la Commission europeenne**
  porte les quatre, par Etat membre, dans un seul classeur de sept feuilles.
  `etl fiscalite` le telecharge, en tire la France et historise une ligne par
  semaine. Le lecteur de `.xlsx` tient dans la bibliotheque standard : un xlsx est un
  zip de XML. Les colonnes sont retrouvees **par leur nom**, parce que certains pays
  ont une colonne de taux de change en plus qui decale tout ce qui suit.
  Deux pieges d'arithmetique, verrouilles par des tests : la **TVA porte sur le prix
  accise comprise** (l'appliquer au prix hors taxes coute douze centimes sur un gazole
  a 1,75 EUR), et les prix du bulletin sont **pour 1 000 litres** -- un oubli de
  division donnerait un gazole a 1 750 EUR le litre, ce qu'aucun test de forme ne
  verrait. Et un garde-fou : la part « produit » est obtenue par difference pour que
  les trois parts retombent exactement sur le prix affiche, puis **comparee** au prix
  hors taxes publie ; au-dela d'un centime d'ecart, l'ETL refuse de charger.
  **La PWA est ecrite a la main**, soixante lignes contre une dependance et un
  generateur. Le cache ne contient **aucune reponse d'API** : les pages etant rendues
  cote serveur, une page en cache porte ses prix *et leurs dates*. Deux defauts
  trouves en coupant le reseau pour de vrai -- la page hors ligne restait **blanche**
  faute de ses propres modules (`NUXT_E1005`), et `caches.match` ne retrouvait rien
  parce que Nitro repond avec un en-tete `Vary`.
  **Un defaut d'hydratation sur les trois pages de contenu**, attrape par le test qui
  surveille la console : le message d'erreur etait pose dans un `ref` depuis le
  gestionnaire de `useAsyncData`, et seul ce que le gestionnaire **renvoie** voyage du
  serveur au navigateur. La page rendue disait « indisponible », le navigateur
  affichait autre chose.
  **Le lien d'evitement ne menait nulle part** sur la carte et la fiche : ni l'une ni
  l'autre n'avait de repere `main`. Un test parcourt desormais chaque page et active
  vraiment le lien au clavier.
  **Le budget JS de la CI mesurait la mauvaise chose.** Il additionnait tout
  `.output/public/_nuxt` et est passe de 78 a **557 Ko** le jour ou la carte est
  arrivee, sans que l'accueil ait grossi d'un octet : MapLibre ne part qu'a
  l'ouverture de la carte. Il mesure maintenant **page par page**, sur le site rendu :
  accueil **88 Ko** pour 100, tendances 86, empreinte 84, composition 84, et la carte
  538 Ko, assumes et affiches sans plafond.
  **Le controle du connecteur MCP a echoue une fois sans rien dire** : le SDK efface a
  dessein le message des exceptions inattendues. Le job affiche desormais les journaux
  du conteneur en cas d'echec. La cause n'est pas encore connue.
  Deux captures d'accueil au lieu d'une : la pleine page posait la barre collante et
  la navigation fixe **au milieu du document**, par-dessus le texte -- une maquette
  que personne ne verra jamais.

- **2026-11-29 — Jalon 5 : la carte, et quatre defauts vus sur les captures.**
  `/carte` : MapLibre en **couche GeoJSON** et non en marqueurs -- cinquante marqueurs
  sont cinquante elements a repositionner a chaque image, une couche de cercles est
  dessinee par le GPU --, la liste en feuille glissante dans la zone du pouce, le choix
  du carburant extrait en composant partage avec l'accueil. La page **fonctionne sans
  MapLibre** : un test coupe WebGL et exige que la liste reponde quand meme.
  **Deux styles de carte, produits par le meme script.** Une carte creme dans une page
  en theme sombre fait une lampe-torche au milieu de la nuit, et c'est la premiere
  chose que montrait la capture. `recolorer-carte.py` part du style publie
  d'OpenFreeMap et n'en remplace que les couleurs, selon une table explicite
  parametree par une palette ; il echoue si l'amont en introduit une qu'il ne connait
  pas. Un test relit les deux fichiers produits **et** `tokens.css` : aucune couleur de
  l'amont ne traverse, et changer un token sans relancer le script fait echouer la
  suite. Verifie dans les deux sens en reintroduisant chaque defaut. Le docstring du
  script annoncait ce test depuis sa premiere ligne : il n'existait pas.
  **Quatre defauts trouves en regardant les captures, aucun par relecture.**
  Les cinquante stations sortaient de la **meme couleur** en theme sombre : les couches
  sont posees au chargement du style, qui arrive parfois avant la reponse de l'API, et
  l'echelle restait figee sur ses bornes par defaut. La capture en theme clair, gagnee
  par la course, etait juste -- une seule des deux disait la verite.
  Les couches **disparaissaient** au changement de theme : `load` n'arrive qu'une fois,
  c'est `style.load` qu'il faut, emis aussi apres un `setStyle` et apres une perte de
  contexte WebGL.
  Le « + » et le « - » du zoom sont des SVG sombres, soit **1,4:1** sur le fond sombre
  de la palette, la ou un controle doit atteindre 3:1.
  Et sur un ecran de 1440 px, la colonne de 40rem centree laissait les deux tiers de la
  page vides en coupant la liste au milieu d'une station : au-dela de 60rem, la feuille
  devient un panneau fixe a gauche. Le test de la feuille verifie desormais la
  propriete de **chaque** mise en page au lieu d'etre saute sur l'une des deux.
  **Le lien d'evitement ne menait nulle part sur deux pages.** `app.vue` pose « Aller
  au contenu » vers `#principal` partout, mais ni la carte ni la fiche n'avaient de
  repere `main` : Tab presentait le lien, on l'activait, rien ne bougeait. Un test
  parcourt chaque page, active vraiment le lien au clavier et exige un seul repere
  principal.
  **Les captures attendent un signal, pas un delai** : le composant pose
  `data-carte="prete"` sur l'evenement `idle` de MapLibre. Sans lui, la capture en
  theme sombre photographiait un rectangle vide.
  `make check` vert (295 tests Python + 137 front), 129 tests d'integration contre une
  vraie base PostGIS, 75 parcours Playwright sur trois appareils. Les **neuf** echecs
  restants sont les trois tests de l'accueil qui saisissent une adresse, sur trois
  appareils : le conteneur de l'API ne peut pas joindre le geocodeur de l'IGN depuis
  cet environnement. Ils tournent contre la production a chaque deploiement. L'accueil
  a quand meme ete verifie ici apres l'extraction du composant, par « Ma position » :
  six pastilles, cibles a 44 px, aucun debordement, changer de carburant change les
  prix, console vide.

- **2026-11-28 (suite) — Jalon 3 termine, serveur MCP, et trois pannes causees par le
  succes de l'amorcage.**
  **Le Jalon 3 est clos** : onze routes, contrat audite route par route (34 schemas,
  aucun manque), et le critere de sortie mesure **sur le VPS, dans le conteneur de
  l'API** -- p95 de `/v1/stations/proches` a **33,5 ms** pour un budget de 300 ms, sur
  64 millions de lignes. Deux trous du contrat combles au passage : le 429 n'etait
  declare nulle part, et la liste des exemptions est **lue** dans le middleware plutot
  que recopiee, pour que `/v1/sante` n'annonce pas un refus qui ne peut pas arriver.
  **`/v1/anecdotes/du-jour`**, avec les quatre anecdotes de la spec et leurs seuils.
  Sous son seuil, une anecdote n'est pas approximee : elle sort dans `indisponibles`
  avec sa raison et sa mesure. La quatrieme -- le jour de la semaine le moins cher --
  demande de **retirer la tendance de fond** : le gazole est passe de 1,07 EUR a
  1,86 EUR en vingt ans, et une moyenne brute mesurerait cette hausse. Verifie en
  remettant la version naive : elle designe un gagnant avec 0,4 centime d'ecart tire de
  la seule tendance. Resultat reel sur vingt ans : le dimanche, de 0,065 centime par
  litre sur 1 041 semaines. Trois centimes sur un plein.
  **La limitation de debit**, fenetre glissante approchee a 120 requetes par minute et
  par adresse. Une fenetre fixe laisserait passer le double a cheval sur sa frontiere ;
  un test le verifie en injectant le temps. Memoire bornee a 20 000 adresses, sans quoi
  des adresses tournantes feraient du limiteur lui-meme le vecteur de deni de service.
  **Le serveur MCP**, ses six outils, ses deux transports, et sa route `/mcp` derriere
  Caddy. Vingt-et-un tests passent par le **vrai protocole** dans une session en
  memoire, avec des reponses d'API reellement capturees : une forme devinee se met
  d'accord avec le code qui la consomme et ne prouve rien. Le transport HTTP a tourne
  pour de vrai, client MCP officiel connecte dessus, protocole 2025-11-25 negocie.
  Quatre details que ma memoire du SDK aurait fait rater : `FastMCP` s'appelle
  `MCPServer`, `ToolAnnotations` et les resultats d'appel sont en `snake_case`, et
  seules les `ToolError` transmettent leur message -- nos messages ecrits pour un modele
  auraient ete remplaces par « Error executing tool ». Un cinquieme, trouve en lisant
  `transport_security` : la protection contre le reliage DNS est active par defaut avec
  une liste d'hotes **vide**, donc le serveur deploye aurait refuse toutes les requetes
  en se contentant d'un avertissement dans ses journaux.
  **Trois pannes causees par l'amorcage, aucune trouvee par relecture.**
  La premiere a mis le site hors ligne : `count(*)` sur 64 millions de lignes dans
  `/v1/meta`, qui est la sonde de vivacite du conteneur. Chronometre depuis a **3,96 s**
  au repos pour quatre secondes de budget, ce qui explique son intermittence -- la sonde
  ne tombe que quand la machine travaille, c'est-a-dire pendant un deploiement.
  La deuxieme, trouvee en lisant le plan d'execution avant qu'elle ne tombe : les
  recherches faisaient un parcours d'index par station **et par partition**, 242 apres
  l'amorcage. Corrigee par une borne basse sur `maj`, placee un jour avant le seuil de
  peremption donc sans changer aucun resultat. La meme correction sur
  `marts.prix_courant` a fait passer les anecdotes de **28,7 s avec dix-neuf delais
  depasses sur vingt** a **1,1 s sans aucun echec**.
  La troisieme, trouvee en lisant la reponse en production une fois qu'elle etait assez
  rapide pour etre lisible : des agregats dates du **25 decembre** alors qu'on etait le
  28 novembre. L'amorcage demandait « l'annee 2026 » en novembre et le calcul en masse
  extrapolait le dernier prix connu sur trente jours. L'anecdote du departement le moins
  cher de la semaine portait donc sur sept jours a venir. La base se repare desormais
  d'elle-meme a chaque collecte, et un neuvieme controle qualite pose la question :
  `aucune_date_future` surveillait `fact_prix` depuis le Jalon 2, rien ne surveillait
  les agregats.
  **Deux de mes tests passaient pour de mauvaises raisons.** Celui du dossier `mcp/`
  verifiait que `mcp.__file__` ne contenait pas « carburant » -- or `__file__` vaut
  `None` pour un paquet-espace de noms, ce qu'etait justement `mcp` quand le dossier du
  projet le masquait : le test comparait une chaine vide et passait **grace** au defaut
  qu'il surveillait. Celui de la fenetre glissante attendait le retour du budget a la
  bascule exacte de fenetre. Les deux reecrits sur la vraie propriete.
  **Un piege d'outillage, une demi-heure perdue, et une regle en plus.** Sans
  `mcp/tests/__init__.py`, pytest nomme les modules de test `mcp.tests.test_...`,
  importe `mcp` comme paquet-espace de noms depuis la racine du depot et masque le SDK
  pour toute la session -- « No module named 'mcp.server' » alors que
  `python -c "import mcp.server"` fonctionne. Le layout `src/` que la spec exigeait ne
  suffisait pas. Consequence : `mypy` tourne un paquet a la fois, `etl/tests` et
  `mcp/tests` ayant chacun un module nomme « tests ».
  **293 tests unitaires et 128 d'integration** contre une vraie base PostGIS.

- **2026-11-28 — Jalon 3 : l'API complete, et deux pannes causees par le succes de
  l'amorcage.**
  **L'historique est en base sur le VPS** : 64 062 124 changements de prix de 2007 a
  2026, 242 partitions, DEFAULT vide, 3 836 872 lignes d'agregat sur 7 299 jours,
  8 477 Mo, 3 h 20 de bout en bout, huit controles au vert. Le nombre de lignes estime
  au cadrage etait juste a 0,1 % pres. La duree, non : 2,7 fois plus longue, parce que
  les 45 s par million avaient ete chronometrees ici et non sur l'Ampere a CPU partage
  du VPS, qui tient 123 s par million. **Une duree mesuree sur la machine de
  developpement ne se transporte pas sur le VPS.**
  **Puis l'amorcage a mis le site hors ligne.** `/v1/meta` faisait un `count(*)` sur
  `marts.fact_prix`. Ecrite au Jalon 1 sur une table de 33 000 lignes, la requete etait
  instantanee ; sur 64 millions de lignes et 8 Go elle demande une trentaine de
  secondes. Or `/v1/meta` est la **sonde de vivacite** du conteneur, avec quatre
  secondes de budget : la sonde a echoue, Docker a declare l'API malade,
  `docker compose up --wait` a echoue, et le conteneur web n'a pas demarre faute de sa
  dependance. Un chargement de donnees reussi a casse la production, par une ligne que
  personne n'avait touchee depuis quatre jours.
  Remplace par la somme de `pg_class.reltuples` sur les partitions, avec un
  `greatest(..., 0)` qui n'est pas decoratif : depuis PostgreSQL 14, `reltuples` vaut
  **-1** sur une table jamais analysee, donc une partition neuve retrancherait une
  unite au total. Le champ s'appelle desormais `prix_connus_environ`, pour que ni le
  front ni le serveur MCP ne le presentent comme exact.
  **Le test qui verrouille cela ne mesure pas un temps, il lit un plan** : il exige que
  `fact_prix` soit absent du `EXPLAIN`. Mesurer un temps n'aurait rien prouve -- sur la
  base de test, compter trente lignes est instantane, et c'est precisement pourquoi le
  defaut a traverse deux jalons. Verifie en remettant le `count(*)` : le test echoue.
  **Le deploiement explique maintenant ses echecs** : etat, journal de la sonde (sortie
  et code de chaque tentative) et dernieres lignes des quatre conteneurs. Jusqu'ici il
  s'arretait sur « container carburant_api is unhealthy ».
  **La seconde panne n'a pas eu lieu, parce que j'ai lu le plan avant.**
  `/v1/stations/proches` et `/v1/stations/meilleure` prenaient le dernier prix par
  `DISTINCT ON` sans borne de date : un parcours d'index par station candidate **et par
  partition**, puis un tri de vingt ans de changements pour en garder un. Corrige par
  une borne basse sur `maj`, placee un jour **avant** le seuil de peremption, donc sans
  changer aucun resultat -- les recherches ecartaient deja les prix perimes. Elagage
  mesure : douze sous-plans retires sur seize partitions locales, trois retenues.
  Le seuil de peremption devient une fonction SQL que la classe de fraicheur et
  l'horizon lisent tous deux, avec un test qui interroge la base : a l'horizon exact un
  prix doit **deja** etre perime, un jour plus tard il doit encore etre exploitable.
  Le test d'elagage cree une vraie partition de janvier 2024 et exige qu'elle soit
  absente du plan : compter les partitions n'aurait rien prouve, le jeu d'essai n'en
  cree que trois.
  **Cote fonctionnalites** : `/v1/anecdotes/du-jour` avec ses quatre anecdotes et leurs
  seuils, la limitation de debit, et le verrouillage du contrat d'API en CI.
  Pour les anecdotes, la regle de la spec est reprise telle quelle : une anecdote sous
  son seuil n'est pas approximee, elle sort dans `indisponibles` avec sa raison et sa
  mesure. La quatrieme -- le jour de la semaine historiquement le moins cher -- demande
  de **retirer la tendance de fond** : le gazole est passe de 1,07 EUR a 1,86 EUR en
  vingt ans, et une moyenne brute par jour de la semaine mesurerait cette hausse. Le
  test plante une tendance pure sur 800 jours, volontairement pas un nombre entier de
  semaines, et exige deux choses : que la moyenne brute s'y trompe (sinon le test ne
  prouverait rien) et que la methode retenue rende sept ecarts nuls. Verifie en
  remettant la version naive : elle designe un gagnant avec 0,004 EUR/L d'ecart tire de
  la seule tendance.
  La limitation de debit est une fenetre glissante approchee, 120 requetes par minute
  et par adresse : une fenetre fixe laisserait passer le double a cheval sur sa
  frontiere, ce qu'un test verifie en injectant le temps. Memoire bornee a 20 000
  adresses, sans quoi des adresses tournantes feraient du limiteur lui-meme le vecteur
  de deni de service. CORS reste **au-dessus** de la limitation : Starlette enveloppe
  les middlewares a l'envers, et un 429 sans en-tetes CORS s'afficherait comme une
  erreur reseau.
  **Le docstring de `app.py` affirmait depuis le Jalon 1 que la CI verifiait que le
  client TypeScript etait a jour. C'etait faux.** Nouveau job `contrat` : il regenere
  l'OpenAPI et le client, et exige que rien ne bouge. En le branchant, un piege que
  seul le fait de commiter a revele : `end-of-file-fixer` ajoutait un saut de ligne
  final que `make openapi` n'ecrivait pas, et la CI aurait echoue sur ce seul octet.
  **Trois de mes tests etaient faux et ont ete corriges, pas desactives** : la fenetre
  glissante attendait le retour du budget a la bascule exacte, ou la fenetre precedente
  compte encore entierement ; le test d'elagage passait sans rien prouver ; et le test
  de plan de `/v1/meta` a du etre verifie en remettant le defaut.
  **236 tests** unitaires et **53 d'integration** contre une vraie base PostGIS.

- **2026-11-26 (suite) — Jalon 2 : enseignes, audit independant, dbt.**
  **Les enseignes, et une correction de plan.** La specification prevoyait un
  rapprochement spatial avec OpenStreetMap. En interrogeant vraiment Overpass, on
  trouve mieux : **80,5 % des 12 613 points `amenity=fuel` de France portent
  `ref:FR:prix-carburants`**, l'identifiant du flux que nous collectons. Le
  rapprochement est donc une jointure sur cle, et la geographie ne sert que de filet.
  Resultat mesure sur le VPS : **99,4 % de couverture** -- 9 761 stations par
  identifiant, 8 par distance, 59 sans enseigne.
  Second apport : `brand:wikidata` unifie les variantes de marque (TotalEnergies
  1 209 + Total 1 078 + Total Access 405 = Q154037, 2 674). Le classement par
  enseigne se construit dessus ; sur le libelle, Total serait compte trois fois.
  **Overpass est injoignable depuis l'environnement de developpement** (le tunnel se
  ferme en cours d'echange). Plutot que de coder a l'aveugle contre une API, ce que
  `CLAUDE.md` interdit, la reconnaissance a ete faite depuis un runner GitHub, puis
  le rapprochement tourne sur le VPS par un workflow manuel.
  **L'audit independant** (`revue-donnees`), lance sur un relecteur qui n'avait pas
  ecrit le pipeline : tirage de stations compare au fichier brut, recalcul des
  agregats par ses propres requetes, verification des facteurs CO2 en ligne, trois
  relances de l'ETL, 4 060 cas tires au sort sur la regle des atypiques.
  **Aucun ecart bloquant**, et il a confirme le fuseau horaire de bout en bout,
  archives comprises, ainsi que la reconciliation brut / base au chiffre exact.
  Mais **cinq defauts reels**, tous corriges : une fenetre de peremption a 31 jours
  au lieu de 30 dans le calcul en masse (23 prix d'ecart sur le seul 15 mars 2007) ;
  une divergence SQL/Python pile au seuil, due aux flottants ; l'amorcage qui ne
  laissait aucune trace dans `meta.execution_etl` ; seuls les controles en echec
  consignes ; un seul jour d'agregat rafraichi apres une collecte.
  **Le test cense verrouiller la fenetre avait d'abord ete ecrit faux** : il prenait
  une date a vingt-neuf jours de la cible et passait donc avec le bug en place.
  Verifie en remettant le bug. Un test qui n'echoue pas contre le code fautif ne
  prouve rien.
  Deux arbitrages ecrits plutot que laisses en contradiction : les prix « anciens »
  entrent dans les agregats (effet mesure : 1,1 a 1,3 centime) et restent exclus des
  classements ; et `exclus` ne compte que les atypiques, ce que son commentaire
  pretendait elargir.
  **Proposition dbt** : `docs/proposition-dbt.md`. Non pour l'ingestion, a reevaluer
  pour la couche d'agregats apres le Jalon 3, avec trois criteres de declenchement.
  Attribution ODbL d'OpenStreetMap et de l'ADEME declarees dans `/v1/meta`, avec un
  test : une obligation de licence ne doit pas pouvoir disparaitre d'un remaniement.
  **297 tests** : 210 unitaires, 80 d'integration, 7 contre les vraies sources.

- **2026-11-26 — Jalon 2 : qualite, agregats, ADEME, amorcage.** Cinq des neuf cases
  du jalon, en trois tranches commitees separement.
  **Les controles qualite**, ecrits en SQL, chacun rendant un verdict et une mesure
  lisible. Deux niveaux, bloquant et avertissement, et un controle en echec ne rejette
  jamais les donnees chargees : c'est l'execution qu'on marque.
  **La regle des prix atypiques** existait en Python depuis le Jalon 0 **sans etre
  branchee nulle part**. Elle vit maintenant en SQL a cote de la donnee, comme la
  fraicheur, avec un test qui verifie que les deux implementations partagent leurs
  constantes et jugent pareil aux bornes. Mesure sur les vraies donnees : **1,21 %**
  de prix atypiques, pile dans la fourchette de la reconnaissance.
  **Les agregats journaliers.** La spec prevoyait un instantane de grain station x
  carburant x jour : chiffre fait avant d'ecrire, **plus de 400 millions de lignes**
  pour un budget de 6,5 Go, et redondant avec `fact_prix`. Remplace par un agregat sur
  les prix **en vigueur**, en format long. Spec corrigee.
  **Les facteurs d'emission de l'ADEME**, historises sans jamais de mise a jour en
  place. Verifies par requete reelle avant d'ecrire une ligne : les noms de champs
  portent les accents, ce que la spec n'avait pas vu, et une requete sans accents
  renvoie une page d'erreur au lieu d'une erreur JSON.
  **L'amorcage de l'historique**, en streaming. Charge en vrai pour les deux eres
  d'unite : 2007 (862 528 prix, mediane gazole 1,075 EUR) et 2022 (5 043 144 prix,
  1,862 EUR). Rejoue : zero ligne. Partition DEFAULT vide sur 27 partitions. Un prix
  relu en heure de Paris redonne exactement l'horodatage du XML.
  **Trois defauts trouves en faisant tourner** : le controle des prix atypiques
  depassait 25 secondes, la reference departementale etant reevaluee par paquets de
  lignes (materialisee : 0,84 s) ; le parseur d'archives attrapait `KeyError` la ou la
  normalisation leve `CarburantInconnu`, donc un nom de carburant inattendu aurait
  fait planter tout l'amorcage ; et deux de mes tests etaient faux.
  **Volumetrie corrigee par mesure** : 120,2 octets par ligne contre 102 estimes, soit
  **7,7 Go** pour l'historique complet et **50 minutes** de chargement.
  Nouvelles commandes : `etl qualite`, `etl refresh`, `etl facteurs`, `etl backfill`.

- **2026-11-25 — Le Jalon 1 est en ligne.**
  <https://carburant.144-24-195-97.sslip.io>, en HTTPS, certificat Let's Encrypt
  obtenu au premier essai. Le deploiement part d'un runner GitHub, installe Docker
  sur le VPS, ecrit sa configuration, tire les images multi-architecture depuis GHCR,
  applique les migrations, demarre la pile et **rejoue le parcours Playwright contre
  le site en ligne**.
  **La machine est enfin connue** : Ampere aarch64, Oracle Linux 9.8, 10 Go de RAM,
  4 Go de swap deja present, 17 Go de disque libre. PostGIS est desormais la meme
  image partout (imresamu/postgis:18-3.6-alpine, multi-architecture) : ecrire du SQL
  contre 3.7 pour le deployer sur 3.6 etait un piege gratuit.
  **Sept obstacles, tous diagnostiques par les journaux du deploiement :**
  `/opt` appartient a root et `opc` ne pouvait pas y creer le repertoire ;
  **`ssh-keyscan` faisait bannir le runner par fail2ban** -- il ouvre une connexion
  par type de cle et les referme avant authentification, ce que fail2ban compte comme
  un echec, et les connexions suivantes etaient jetees sans reponse, ce qui ressemblait
  a une panne reseau (confirme en lisant la liste des bannis : une adresse Azure y
  figurait) ; **nginx occupait le port 80** -- le VPS n'etait pas vide, le projet de
  mini-jeux de Baptiste y tournait, decision prise avec lui de passer a Caddy seul ;
  le certificat n'etait pas encore delivre quand l'essai depuis l'exterieur est passe.
  **Verifie sur le site en ligne**, pas en local : 20 stations reelles autour du Prado,
  triees par prix, chacune avec sa date ; aucune erreur de console ; `/v1/sante` au
  vert ; et surtout les prix **bougent** -- 1,975 € « il y a 2 heures » la ou la veille
  on lisait 1,990 € « il y a 23 heures ». Le collecteur tourne tout seul toutes les
  quinze minutes.
  Captures du site en ligne dans `docs/captures/production/`.
  Reste a Baptiste le seul test que personne d'autre ne peut faire : son iPhone.

- **2026-11-24 — Jalon 1, etape 6 : le deploiement.** Pile de production autonome
  (`compose.prod.yaml`) avec Caddy en reverse proxy, workflow GitHub Actions qui
  construit et publie les images **multi-architecture** sur GHCR puis deploie par ssh
  depuis le runner, `make deploy` pour declencher la chose a la main, et collecte
  planifiee par supercronic.
  **Images verifiees publiees en amd64 et arm64** pour les trois briques : le VPS ne
  construira rien, quelle que soit son architecture (toujours inconnue a ce jour).
  **La pile de production a reellement tourne ici** : cinq conteneurs sains, accueil
  rendu cote serveur avec les 9 825 stations, parcours complet joue dans un navigateur
  a travers Caddy — adresse ambigue, cinq candidats, 20 stations avec prix et dates —
  et **aucune erreur de console**.
  **Trois defauts trouves par cet essai, aucun par relecture :**
  la politique de securite du contenu posee par Caddy bloquait les deux scripts en
  ligne de Nuxt (carte d'import, configuration publique) ; la page s'affichait
  parfaitement, rendue cote serveur, mais plus rien ne repondait. Le site pose
  desormais sa propre politique avec un **nonce par requete**, et un test Playwright
  surveille la console pendant tout le parcours, parce qu'aucune autre assertion ne
  voit la difference tant qu'on ne touche pas aux boutons.
  La meme politique laissait `/docs` en page blanche : Swagger UI charge son script,
  sa feuille et sa police depuis jsdelivr. L'API a donc sa propre politique.
  Enfin, une variable d'environnement vide produisait un `email` sans argument dans le
  Caddyfile et Caddy redemarrait en boucle : le defaut d'un placeholder ne s'applique
  qu'a une variable **absente**, pas vide. La directive est supprimee.
  Deux details au passage : le schema OpenAPI est servi sous `/v1/openapi.json` et non
  a la racine, et Nitro envoyait deja le `Cache-Control` des fichiers versionnes, que
  Caddy redeclarait en double.
  Nouveau job CI « Infra » : coherence des deux piles **a partir du seul
  `.env.example`**, Caddyfile valide et bien formate, table cron valide, empreinte de
  supercronic identique a celle du Dockerfile. CI verte sur 4 jobs ; workflow de
  deploiement vert, avec l'etape de deploiement **sautee sans echec** faute de secrets.

- **2026-11-24 — Jalon 1, etape 5 : l'accueil mobile, verifie.** La page avait ete
  ecrite la veille sans jamais tourner. Elle tourne maintenant contre la vraie API et
  la vraie base : « le Prado, Marseille » est annonce comme ambigu, les cinq candidats
  sont proposes, et le choix d'un candidat sort 20 stations reelles triees par prix,
  chacune avec sa date et sa distance.
  Test obligatoire de `CLAUDE.md` ecrit : le parcours « chercher depuis un telephone »,
  sur iPhone SE, Pixel 7 et bureau. Il verifie aussi que le tri est croissant, que
  chaque station porte une date, que changer de carburant relance vraiment la recherche
  (les prix changent), qu'aucune cible n'est sous 44 px, qu'il n'y a pas de defilement
  horizontal et que la geolocalisation n'est demandee qu'au clic.
  **Quatre defauts trouves par ces tests, aucun par relecture :** l'accueil debordait
  de 191 px a 375 px de large (regle UA `min-inline-size: min-content` sur les
  `fieldset`, qui l'emporte sur `overflow-x: auto`) ; les boutons radio masques,
  absolus sans bloc conteneur local, se positionnaient par rapport a la barre collante
  et ajoutaient 125 px de defilement horizontal ; `overflow-y: auto` sur le `main`
  rognait le filet terracotta de la station la moins chere ; les liens de paire de la
  planche de style mesuraient 42,75 px de large pour 44 exiges.
  **Trois corrections nees de la relecture des captures :** le titre des resultats ne
  porte plus que le lieu (« Gazole pres de Avenue du prado » n'est pas du francais, et
  aucune elision ne tient sur des libelles de geocodeur) ; le site n'affiche plus le
  champ technique `raison` (« le meilleur candidat ne marque que 0,608 ») ; la croix
  d'effacement native du champ, bleue dans Chrome, est redessinee a l'encre du site, et
  une recherche sans resultat le dit au lieu de rester muette.
  **Deux pieges d'outillage corriges :** Playwright reutilisait un serveur lance avant
  le build et capturait donc un site perime ; et il reclame le Chromium 1255 quand
  l'image fournit le 1243, ce qui faisait echouer tous les tests.
  33 captures, 35,3 Mo compresses a 7,3 Mo. `make check` : 281 tests verts.

- **2026-11-24 — Jalon 1, étape 4 : l'API.** `/v1/stations/proches` (tri par prix ou
  distance, filtre carburant, pagination), `/v1/geocode` (proxy Géoplateforme, cache
  24 h, limitation de débit sortante, **règle d'ambiguïté**), `/v1/meta`, erreurs
  `application/problem+json`, `ETag` et `Cache-Control`.
  **Mesuré sur les vraies données** : p95 **18,7 ms** sur 200 requêtes dans dix villes
  de France, médiane 10,4 ms, max 65,5 ms. Cible : 300 ms.
  La règle d'ambiguïté du géocodage est **vérifiée contre le vrai service IGN** : les
  quatre verdicts de la reconnaissance tiennent toujours.
  **Défaut grave trouvé en regardant `/v1/meta`** : il annonçait qu'aucune collecte
  n'avait jamais réussi alors que les données étaient bien chargées. Cause — en mode
  non-autocommit, psycopg ouvre une transaction dès le premier `SELECT` ; le contrôle
  de la partition DEFAULT, placé entre le chargement et la clôture de l'exécution,
  transformait les blocs suivants en simples points de reprise, et le `close()`
  annulait la clôture. Corrigé en `autocommit=True` avec transactions explicites, et
  verrouillé par un test de non-régression.
  Deux autres défauts trouvés par des tests : `count(DISTINCT …) OVER ()` n'existe pas
  dans PostgreSQL, et comparer deux scores de géocodage en flottants bruts bascule du
  mauvais côté de la borne (`0,95 − 0,90` vaut `0,04999…`).
  **326 tests** : 172 unitaires Python, 109 front, 39 d'intégration, 6 contre les
  vraies sources.

- **2026-11-24 — Jalon 1, étape 3 : le modèle d'exposition.** `marts.dim_station`
  (geography + index GiST, autoroute dérivée de `pop`, SCD de type 1),
  `marts.fact_prix` partitionnée par mois avec le grain « un changement de prix »,
  `marts.rupture` pour l'état courant, `marts.dim_carburant`.
  **Critère de sortie du jalon atteint** : deux exécutions successives sur les vraies
  données donnent **0 prix inséré et 33 153 déjà connus** au second passage, et
  9 825 stations mises à jour en place. Partition DEFAULT : **0 ligne**.
  Chargé en vrai : 9 825 stations, 33 153 changements de prix, 22 186 ruptures,
  **15 partitions** de juillet 2025 à décembre 2026.
  Requête « stations proches » mesurée à **11 ms** : les cinq gazoles les moins chers
  autour du Prado sortent avec leur adresse, leur prix et l'heure de mise à jour.
  **Écart avec la spec corrigé** : « partitions du mois courant et du suivant » était
  insuffisant — `maj` est une date de changement qui remonte à plus d'un an, et deux
  mois de partitions auraient mis plus de mille lignes dans la partition DEFAULT.
  **Défauts trouvés par les tests** : PostgreSQL refuse les paramètres liés dans du
  DDL, et refuse `RETURNING (xmax = 0)` dans une CTE. Deux de mes tests étaient faux
  (deux prix du même carburant dans une seule collecte, ce que le flux ne produit
  jamais) : corrigés, pas désactivés.

- **2026-11-24 — Jalon 1, étapes 1 et 2.** Téléchargement du flux (réessais, empreinte
  dans le nom de fichier, purge), validation pydantic à la frontière raw → staging,
  aplatissement au format long, chargement par `COPY`, migrations en Python,
  commande `etl run` complète avec journal dans `meta.execution_etl`.
  **Vérifié sur les vraies données** : 9 825 stations, 55 339 lignes de prix
  (33 153 prix + 22 186 ruptures), **5 rejets** — tous des prix E85 à 1,99 €, soit
  exactement les erreurs de saisie que la reconnaissance avait identifiées.
  Chaîne complète constatée : `make up` sur base vierge → `etl run` → `/v1/sante`
  annonce « il y a 0 minute ». Médianes en base conformes à la reconnaissance
  (gazole 2,099, E85 0,869, GPLc 1,075).
  **Défauts trouvés par des tests, pas par relecture** : deux collectes dans la même
  seconde s'écrasaient (l'empreinte est désormais dans le nom) ; les fichiers de
  migration ouvraient leur propre transaction et cassaient celle du lanceur ; le
  répertoire des migrations déduit d'un nombre de dossiers parents échouait en
  silence dans l'image ; le pool HTTP réessayait sur une connexion morte.
  269 tests verts (160 Python + 109 front), plus 11 tests d'intégration contre une
  vraie base PostGIS et 2 tests contre la vraie source.

- **2026-11-23 — Jalon 0, socle.** Monorepo complet : workspace uv (Python 3.14,
  3 paquets), front Nuxt 4.6.4 en pnpm (Node 26), Docker Compose a 5 services avec
  healthchecks et volumes prefixes, migration 001 (schemas raw/staging/marts/meta +
  PostGIS + `meta.execution_etl`), Makefile, ruff + mypy strict, eslint + prettier +
  vue-tsc, pre-commit (14 hooks dont gitleaks), CI GitHub Actions a 3 jobs, README avec
  schema Mermaid, `docs/comprendre-le-projet.md`.
  Code reel ecrit, teste : normalisation des carburants, lecture des horodatages avec
  le piege du fuseau, classement de fraicheur, detection d'aberrants avec plancher de
  MAD, formateurs francais (Python et `Intl`), `/v1/sante` qui interroge vraiment la
  base, composants PrixTotem / PastilleCarburant / JaugeAutonomie / TicketPlein, et la
  planche de style.
  **Verifie** : `make up` (db/api/web sains, migration appliquee, 200 puis 503 en
  coupant la base, puis 200 au redemarrage), `make check` (221 tests), `make captures`
  (30 captures, 3 appareils × 2 themes, compressees de 28,4 a 6,1 Mo), `pre-commit
  --all-files`. JS client mesure : **77,7 Ko gzip** pour tout le site, budget 100 Ko.
  **Corrections nees de tests qui ont echoue** : `--fraicheur-perime` etait a 3,4:1 au
  lieu de 4,5:1 ; `role="text"` n'existe pas en ARIA ; Fraunces n'a pas de chiffres
  tabulaires et est eliminee ; TypeScript 7 casse `typescript-eslint` ; PostgreSQL 18+
  a change de point de montage ; `corepack` a disparu de Node 26.
  **Non fait** : push et CI (en attente du depot distant), validation de la planche de
  style (en attente de Baptiste).

- **2026-11-23 — Session de cadrage.** Spécification persistée en 8 fichiers et commitée (`docs:
  spécification initiale`). Reconnaissance par vraies requêtes sur les 4 sources : flux v2
  (export complet, 9 826 stations, 47 champs), source amont roulez-eco (XML ISO-8859-1), archives
  annuelles (16 années téléchargées, 2007 à 2026), Base Carbone ADEME, géocodage Géoplateforme,
  tuiles OpenFreeMap. 5 hôtes ajoutés à la politique réseau de l'environnement.
  **Vérifié par mesure** : fuseau horaire du flux = heure locale Paris malgré le suffixe `+00:00`
  (r = 0,9987 entre les profils horaires de janvier et juillet sur 5,3 M d'horodatages) ;
  5 297 799 changements de prix en 2025 ; chargement réel dans PostgreSQL 18.7 + PostGIS
  (`COPY` 14,0 s, 307 Mo de données + 232 Mo d'index pour un an, requête `ST_DWithin` 10 km +
  dernier prix par station en 13,7 ms) ; `postgis/postgis` toujours sans image arm64 ; API ADEME
  migrée sur Data Fair (l'ancienne répond 410) ; mapping des 6 carburants vers 5 éléments ADEME,
  ordres de grandeur de la spec confirmés à moins de 2,2 % près ; règle de prix aberrants de la spec
  recalibrée (plancher de MAD à 0,05 €). Rédigé `reconnaissance.md`, `anti-patterns-ia.md`
  (96 signes), `propositions-design.md`, `decisions.md` (28 décisions), `a-verifier.md` (14 points),
  détail du Jalon 0 (15 tâches avec commande de vérification).
  **Aucun code applicatif écrit**, conformément à la consigne de cadrage.
