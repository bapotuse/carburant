<script setup lang="ts">
/**
 * Méthodologie : d'où viennent les données, ce qu'elles ne disent pas, sous quelles
 * licences elles sont réutilisées.
 *
 * **Cette page n'est pas une page « à propos » de politesse.** C'est celle qui dit
 * les limites : le flux officiel ne porte pas le nom des stations, un prix peut
 * dater, une moyenne écarte des valeurs. Un site de données qui ne publie pas ses
 * limites demande qu'on lui fasse confiance sans rien donner en échange.
 *
 * Les chiffres et les sources viennent de `/v1/meta`, pas d'une liste recopiée :
 * une source ajoutée à l'API apparaît ici sans que personne y pense, et une
 * attribution obligatoire ne peut pas disparaître d'un remaniement du front.
 */
import { type Meta, meta as lireMeta } from '../composables/api'
import { dateEtHeure, entier, ordreDeGrandeur } from '../composables/formats'

const { data: etat } = await useAsyncData<Meta | null>('meta-a-propos', async () => {
  try {
    return await lireMeta()
  } catch {
    // La page reste lisible sans les chiffres : elle est d'abord du texte.
    return null
  }
})

/**
 * `derniere_collecte` est nulle tant qu'aucune collecte n'a abouti — sur une base
 * neuve, par exemple. La page le dit au lieu d'afficher une date inventée.
 */
const collecte = computed(() => {
  const quand = etat.value?.derniere_collecte
  return quand ? new Date(quand) : null
})

const DEPOT = 'https://github.com/bapotuse/carburant'

useHead({
  title: 'Méthodologie — Carburant',
  meta: [
    {
      name: 'description',
      content:
        "D'où viennent les prix affichés, à quelle fréquence ils sont collectés, ce " +
        'que les données ne disent pas, et sous quelles licences elles sont réutilisées.',
    },
  ],
})
</script>

<template>
  <main id="principal" class="propos">
    <h1>Méthodologie</h1>
    <p class="propos__intro">
      D'où viennent les prix, à quel rythme ils arrivent, et ce qu'ils ne disent pas.
    </p>

    <section aria-labelledby="titre-chiffres">
      <h2 id="titre-chiffres">L'état des données</h2>
      <dl v-if="etat" class="propos__chiffres">
        <div>
          <dt>Dernière collecte</dt>
          <dd>
            <time v-if="collecte" :datetime="etat.derniere_collecte ?? undefined">{{
              dateEtHeure(collecte)
            }}</time>
            <template v-else>aucune collecte aboutie</template>
          </dd>
        </div>
        <div>
          <dt>Stations suivies</dt>
          <dd>{{ entier(etat.stations_actives) }}</dd>
        </div>
        <div>
          <dt>Changements de prix</dt>
          <!-- « environ » n'est pas une coquetterie : le compte vient de l'estimation
               du planificateur de PostgreSQL. Compter vraiment 64 millions de lignes
               à chaque appel a déjà mis le site hors ligne une fois. -->
          <!-- « environ 4 824 711 » s'annule lui-même : sept chiffres significatifs
               derrière un « environ », pour un compte qui vient d'une estimation du
               planificateur de PostgreSQL. -->
          <dd class="propos__approx">environ {{ ordreDeGrandeur(etat.prix_connus_environ) }}</dd>
        </div>
        <div>
          <dt>Rythme</dt>
          <dd>toutes les 15 minutes</dd>
        </div>
      </dl>
      <p v-else class="propos__note">Les chiffres du jour ne sont pas joignables en ce moment.</p>
      <p v-if="etat" class="propos__note">{{ etat.couverture }}</p>
    </section>

    <section aria-labelledby="titre-limites">
      <h2 id="titre-limites">Ce que ces données ne disent pas</h2>
      <ul class="propos__limites">
        <li>
          <strong>Un prix affiché est le dernier prix publié par la station</strong>, pas le prix à
          la pompe à l'instant où vous lisez. C'est pour cela que chaque prix porte sa date, sans
          exception.
        </li>
        <li>
          <strong>Une recherche écarte les prix de plus de 30 jours.</strong> Une station qui ne
          publie plus disparaît des résultats plutôt que d'afficher un prix périmé. Sa fiche, elle,
          montre ce prix avec sa date : une fiche ne cache rien, une recherche filtre.
        </li>
        <li>
          <strong>Les moyennes écartent les prix atypiques</strong> — une saisie à 1,99 € pour de
          l'E85, un prix à 0 €. Le nombre de valeurs écartées est affiché à côté de chaque moyenne.
        </li>
        <li>
          <strong>Le flux officiel ne contient pas le nom des stations.</strong> Les enseignes
          viennent d'OpenStreetMap et couvrent 99,4 % des stations (mesure du 26 novembre 2026).
          Sans enseigne connue, une station s'affiche par son adresse.
        </li>
        <li>
          <strong>Le CO₂ affiché est celui du carburant</strong>, combustion et production
          comprises, telles que l'ADEME les publie. Il ne comprend ni la fabrication du véhicule, ni
          son entretien, et une comparaison entre carburants se fait à volume égal, pas à distance
          égale.
        </li>
        <li>
          <strong>Aucune donnée d'outre-mer.</strong> Le flux officiel couvre la France
          métropolitaine et la Corse, et rien d'autre.
        </li>
      </ul>
    </section>

    <section v-if="etat?.sources?.length" aria-labelledby="titre-sources">
      <h2 id="titre-sources">Sources et licences</h2>
      <ul class="propos__sources">
        <li v-for="source in etat.sources" :key="source.url">
          <a :href="source.url" rel="noopener">{{ source.nom }}</a>
          <span class="propos__licence">{{ source.licence }} — {{ source.attribution }}</span>
        </li>
      </ul>
      <p class="propos__note">
        Les fonds de carte sont servis par OpenFreeMap à partir des données d'OpenStreetMap, sous
        licence ODbL.
      </p>
    </section>

    <section aria-labelledby="titre-code">
      <h2 id="titre-code">Le code</h2>
      <p>
        Le site, l'API, le pipeline de collecte et le serveur MCP sont ouverts&nbsp;:
        <a :href="DEPOT" rel="noopener">{{ DEPOT.replace('https://', '') }}</a>.
      </p>
      <p class="propos__note">
        L'API est documentée et interrogeable&nbsp;:
        <a href="/docs" rel="noopener">/docs</a>. Un assistant peut aussi interroger le service
        directement par son connecteur MCP.
      </p>
    </section>

    <PiedDePage />
  </main>
</template>

<style scoped>
.propos {
  display: grid;
  gap: var(--e-8);
  align-content: start;
  max-inline-size: 40rem;
  margin-inline: auto;
  padding: var(--e-8) var(--gouttiere) var(--e-12);
}

h1 {
  margin: 0;
  font-family: var(--police-titre);
  font-size: var(--t-2xl);
  font-weight: 500;
  line-height: var(--interligne-titre);
}

h2 {
  margin: 0 0 var(--e-4);
  font-family: var(--police-titre);
  font-size: var(--t-l);
  font-weight: 500;
}

.propos__intro {
  margin: calc(var(--e-8) * -1 + var(--e-3)) 0 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
}

p {
  margin: 0 0 var(--e-3);
  max-inline-size: var(--mesure);
  line-height: var(--interligne-texte);
}

.propos__chiffres {
  display: grid;
  gap: var(--e-3);
  margin: 0 0 var(--e-4);
}

.propos__chiffres > div {
  display: flex;
  justify-content: space-between;
  gap: var(--e-4);
  padding-block-end: var(--e-2);
  border-block-end: 1px solid var(--ligne);
}

.propos__chiffres dt {
  color: var(--encre-2);
  font-size: var(--t-s);
}

.propos__chiffres dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
  text-align: end;
}

/* « environ » et son nombre restent sur la même ligne : séparés, ils se lisent
   comme deux informations. */
.propos__approx {
  white-space: nowrap;
}

.propos__limites {
  display: grid;
  gap: var(--e-4);
  margin: 0;
  padding: 0;
  list-style: none;
  max-inline-size: var(--mesure);
}

.propos__limites li {
  /* Un filet à gauche plutôt qu'une puce : chaque limite est une affirmation, pas un
     élément de liste à puces décoratif. */
  border-inline-start: 2px solid var(--ligne);
  padding-inline-start: var(--e-3);
  line-height: var(--interligne-texte);
}

.propos__sources {
  display: grid;
  gap: var(--e-3);
  margin: 0 0 var(--e-3);
  padding: 0;
  list-style: none;
}

.propos__sources li {
  display: grid;
  gap: var(--e-1);
}

.propos__licence {
  color: var(--encre-2);
  font-size: var(--t-xs);
}

.propos__note {
  margin: 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
  font-size: var(--t-s);
  line-height: 1.5;
}

a {
  color: var(--terracotta-texte);
}
</style>
