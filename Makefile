# Carburant -- commandes du projet.
#
# Toutes les cibles s'executent depuis la racine du depot. `make aide` liste tout.

SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := aide

COMPOSE := docker compose
UV := uv run
PNPM := cd web && pnpm

# Jalon courant : destination des captures. `make captures JALON=J1` pour en changer.
JALON ?= J0

.PHONY: aide up build down logs migrate etl test check captures deploy \
        lint format typage test-python test-front openapi client-api anecdotes purger captures-brutes

aide: ## Liste les commandes disponibles
	@grep -hE '^[a-z][a-zA-Z0-9_-]*:.*##' $(MAKEFILE_LIST) \
		| sed 's/:.*##/\t/' \
		| awk -F'\t' '{printf "  \033[1m%-14s\033[0m %s\n", $$1, $$2}'

# ----------------------------------------------------------------- cycle de vie
up: ## Demarre la pile locale et applique les migrations
	@test -f .env || { echo "Pas de .env : cp .env.example .env puis completer." >&2; exit 1; }
	# La base d'abord, puis les migrations, puis le reste : sur une base vierge,
	# `/v1/sante` interroge `meta.execution_etl`, qui n'existe qu'une fois les
	# migrations passees. Tout demarrer d'un coup ferait echouer le healthcheck de
	# l'API sur une machine propre.
	$(COMPOSE) up -d --wait db
	$(MAKE) --no-print-directory migrate
	$(COMPOSE) up -d --wait
	@echo
	@echo "  API    http://localhost:$${API_PORT:-8000}/docs"
	@echo "  Site   http://localhost:$${WEB_PORT:-3000}"

build: ## Reconstruit les images (compose les construit deja si elles manquent)
	$(COMPOSE) build

down: ## Arrete la pile (les volumes sont conserves)
	$(COMPOSE) down

logs: ## Suit les journaux de tous les services
	$(COMPOSE) logs -f --tail=100

purger: ## Arrete la pile et efface les volumes -- DESTRUCTIF, demande confirmation
	@printf 'Effacer les volumes carburant_donnees_db et carburant_donnees_brutes ? [tapez oui] '
	@read -r reponse; test "$$reponse" = "oui" || { echo "Annule."; exit 1; }
	$(COMPOSE) down -v

migrate: ## Applique les migrations SQL non encore appliquees
	$(COMPOSE) run --rm etl etl migrate

# ----------------------------------------------------------------- ETL
etl: ## Lance une collecte complete (extract, transform, load, qualite)
	$(COMPOSE) run --rm etl etl run

# ----------------------------------------------------------------- qualite
check: lint format typage test ## Lint, formatage, typage et tests : la porte de sortie
	@echo "make check : tout est vert."

lint: ## Lint Python et front
	$(UV) ruff check .
	$(PNPM) lint

format: ## Verifie le formatage (ne modifie rien)
	$(UV) ruff format --check .
	$(PNPM) format:check

typage: ## Typage Python strict et front
	@# Un paquet a la fois, et ce n'est pas un detail : `etl/tests` et `mcp/tests`
	@# portent tous deux un `__init__.py` -- necessaire pour que pytest ne confonde
	@# pas leurs deux `test_carburants.py`, et pour que `mcp/` ne masque pas le SDK.
	@# Vus ensemble, mypy les nomme tous deux « tests » et refuse de continuer.
	$(UV) mypy --strict etl
	$(UV) mypy --strict api
	$(UV) mypy --strict mcp
	$(PNPM) typecheck

test: test-python test-front ## Toute la suite de tests

test-python: ## Tests Python
	$(UV) pytest

test-front: ## Tests unitaires du front
	$(PNPM) test

captures: ## Produit les captures mobiles dans docs/captures/$(JALON)/
	$(PNPM) build
	JALON=$(JALON) $(MAKE) --no-print-directory captures-brutes
	$(UV) python infra/scripts/compresser_captures.py docs/captures/$(JALON)

captures-brutes:
	cd web && JALON=$(JALON) pnpm captures

# --------------------------------------------------------------------------- iOS
ios: ## Joue le parcours dans WebKit, le moteur de Safari
	@# Les 183 captures tournent sur Chromium aux dimensions de l'iPhone SE : la
	@# mise en page y est juste, le moteur n'est pas le bon. Cette suite-la tourne
	@# sur WebKit, et verifie ce que seul WebKit peut dire -- zoom au focus des
	@# champs, safe-area-inset, absence de navigator.vibrate, geolocalisation.
	@#
	@# WebKit n'est pas dans l'image de base : `pnpm exec playwright install webkit`
	@# le pose, et il faut ses bibliotheques systeme (`install-deps webkit`).
	@#
	@# Le conteneur `web` est arrete le temps de la suite : il occupe le port 3000,
	@# qui est le seul que `API_ORIGINES_AUTORISEES` autorise.
	$(PNPM) build
	-$(COMPOSE) stop web
	cd web && pnpm ios; etat=$$?; cd .. ; $(COMPOSE) start web || true; exit $$etat

# ----------------------------------------------------------------- contrat d'API
openapi: ## Ecrit le schema OpenAPI dans web/openapi.json
	@# Le saut de ligne final n'est pas cosmetique : `end-of-file-fixer` de
	@# pre-commit l'ajoute au fichier commite. Sans lui ici, le job `contrat` de la
	@# CI regenererait un fichier different du depot a ce seul octet pres.
	$(UV) python -c "import json,sys; from carburant_api.app import app; \
		json.dump(app.openapi(), sys.stdout, ensure_ascii=False, indent=2, sort_keys=True); \
		sys.stdout.write(chr(10))" \
		> web/openapi.json
	@echo "web/openapi.json ecrit."

client-api: openapi ## Regenere le client TypeScript depuis l'OpenAPI
	$(PNPM) generer-client

anecdotes: ## Regenere web/app/donnees/anecdotes.ts depuis data/anecdotes.yaml
	$(UV) python infra/scripts/generer_anecdotes.py

# ----------------------------------------------------------------- deploiement
deploy: ## Deploie sur le VPS (images GHCR, migrations, smoke test)
	./infra/scripts/deployer.sh
